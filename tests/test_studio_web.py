"""voice_os.studio.web (the console app's routes, their refusals) and voice_os.studio.cli (``voice-os studio``).

The home folder, the state folder and the projects are under tmp_path; the analyse route is given that home."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from tests.studio_fixtures import EVIL, PROJECT, write
from voice_os.studio import cli, store, web


@pytest.fixture(autouse=True)
def _no_user_git_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """git, when the code under test runs it, reads no user or system configuration."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)


@pytest.fixture()
def homes(tmp_path: Path) -> tuple[Path, Path, Path]:
    home = tmp_path / "home"
    project = write(home / "code" / "demo", PROJECT)
    write(tmp_path / "outside" / "elsewhere", {"x.py": ""})
    return home, tmp_path / "state", project


def _studio(homes: tuple[Path, Path, Path]) -> dict[str, web.Handler]:
    home, state, project = homes
    return web.Studio(state, home, known=lambda: [("demo", project)]).routes()


def _json(response: tuple[int, str, bytes]) -> dict[str, object]:
    status, kind, body = response
    assert kind == web.JSON, (status, body[:200])
    found = json.loads(body)
    assert isinstance(found, dict)
    return found


def test_the_app_contract() -> None:
    assert web.NAME == "studio" and web.TITLE
    assert set(web.ROUTES) == {"projects", "analyze", "versions", "design", "diff", "svg", "mermaid"}
    assert {path.name for path in web.STATIC.iterdir()} >= {"index.html", "studio.js", "studio.css"}
    page = (web.STATIC / "index.html").read_text(encoding="utf-8")
    assert '<script src="studio.js"></script>' in page and page.count("<script") == 1
    assert "on" + "click=" not in page and "style=" not in page
    script = (web.STATIC / "studio.js").read_text(encoding="utf-8")
    assert "innerHTML" not in script and "X-Console-Token" in script and "/apps/theater/?" in script


def test_projects_lists_known_and_analysed(homes: tuple[Path, Path, Path]) -> None:
    routes = _studio(homes)
    found = _json(routes["projects"]({}))
    projects = found["projects"]
    assert isinstance(projects, list) and projects[0]["known"] and not projects[0]["analysed"]


@pytest.mark.parametrize("path,status", [
    ("", 400), ("relative/path", 400), ("/nonexistent/place", 404), ("HOME", 403), ("OUTSIDE", 403),
    ("LINK", 403), ("FILE", 400),
])
def test_analyze_refuses(homes: tuple[Path, Path, Path], path: str, status: int) -> None:
    home, _, project = homes
    os.symlink(home.parent / "outside" / "elsewhere", home / "link")
    named = {"HOME": str(home), "OUTSIDE": str(home.parent / "outside" / "elsewhere"), "LINK": str(home / "link"),
             "FILE": str(project / "README.md")}
    code, _, body = _studio(homes)["analyze"]({"path": named.get(path, path)})
    assert code == status, body
    assert "error" in json.loads(body)


@pytest.mark.parametrize("history", ["0", "21", "abc", "-1"])
def test_analyze_refuses_a_bad_history(homes: tuple[Path, Path, Path], history: str) -> None:
    code, _, _ = _studio(homes)["analyze"]({"path": str(homes[2]), "history": history})
    assert code == 400


def test_analyze_then_every_read_route(homes: tuple[Path, Path, Path]) -> None:
    home, state, project = homes
    routes = _studio(homes)
    index = _json(routes["analyze"]({"path": str(project), "history": "3"}))
    slug = store.slug(project.resolve())
    assert index["project"] == {"name": "demo", "slug": slug, "root": str(project.resolve())}
    assert (state / "studio" / slug / "index.json").is_file()
    projects = _json(routes["projects"]({}))["projects"]
    assert isinstance(projects, list) and projects[0]["analysed"] and projects[0]["versions"] == 1
    assert _json(routes["versions"]({"project": slug}))["schema"] == "aios.design-index/1"
    design = _json(routes["design"]({"project": slug, "version": "latest"}))
    assert design["schema"] == "aios.design/1"
    assert _json(routes["design"]({"project": slug, "version": "WORKTREE"}))["version"] == design["version"]
    assert _json(routes["diff"]({"project": slug, "a": "WORKTREE", "b": "WORKTREE"}))["schema"] == \
        "aios.design-diff/1"
    sequence = design["sequences"][0]["id"]  # type: ignore[index]
    for query in ({"kind": "architecture"}, {"kind": "architecture", "reduce": "0"},
                  {"kind": "dependencies", "component": "demo"}, {"kind": "classes", "component": "demo"},
                  {"kind": "classes", "component": "demo", "module": "demo.util"},
                  {"kind": "sequence", "sequence": sequence}, {"kind": "diff", "a": "WORKTREE", "b": "WORKTREE"}):
        status, kind, body = routes["svg"]({"project": slug, **query})
        assert status == 200 and kind == web.SVG, body[:300]
        ET.fromstring(body)
        assert b"<script" not in body
    status, kind, body = routes["mermaid"]({"project": slug, "kind": "classes", "component": "demo"})
    assert status == 200 and kind == web.TEXT and body.startswith(b"classDiagram")
    weird = routes["svg"]({"project": slug, "kind": "classes", "component": "demo", "module": "demo.util"})[2]
    assert EVIL.split("<")[0].encode() in weird and b"<script>alert" not in weird


@pytest.mark.parametrize("route,query,status", [
    ("versions", {"project": "../x"}, 400), ("versions", {"project": "nothing-here"}, 404),
    ("design", {"version": "../../etc/passwd"}, 400), ("design", {"version": "0123456789abc"}, 404),
    ("svg", {"kind": "pie"}, 400), ("svg", {"kind": "dependencies", "component": "nope"}, 404),
    ("svg", {"kind": "sequence", "sequence": "seq-404"}, 404), ("mermaid", {"kind": "diff"}, 400),
])
def test_read_routes_refuse(homes: tuple[Path, Path, Path], route: str, query: dict[str, str], status: int) -> None:
    routes = _studio(homes)
    routes["analyze"]({"path": str(homes[2]), "history": "1"})
    slug = store.slug(homes[2].resolve())
    code, kind, body = routes[route]({"project": slug, **query})
    assert (code, kind) == (status, web.JSON), body[:200]


def test_one_analysis_at_a_time(homes: tuple[Path, Path, Path]) -> None:
    home, state, project = homes
    studio = web.Studio(state, home, known=lambda: [])
    studio._busy.acquire()
    try:
        code, _, _ = studio.routes()["analyze"]({"path": str(project)})
    finally:
        studio._busy.release()
    assert code == 409


def test_cli_writes_snapshots_and_a_self_contained_report(homes: tuple[Path, Path, Path], tmp_path: Path,
                                                          capsys: pytest.CaptureFixture[str]) -> None:
    _, state, project = homes
    out = tmp_path / "out"
    code = cli.main([str(project), "--history", "2", "--state", str(state), "--out", str(out)])
    assert code == 0
    printed = capsys.readouterr().out
    assert "Report:" in printed and "1 versions" in printed
    page = (out / "report.html").read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>") and "<svg" in page and "<script" not in page
    assert "&lt;script&gt;" in page and "<h2>Classes of demo</h2>" in page
    assert (state / "studio" / store.slug(project.resolve()) / "WORKTREE.json").is_file()
    assert cli.main([str(tmp_path / "missing")]) == 2
    assert cli.main([str(project), "--history", "0", "--state", str(state)]) == 2


def test_voice_os_studio_subcommand_uses_the_cli(homes: tuple[Path, Path, Path], tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    from voice_os.__main__ import main

    _, state, project = homes
    monkeypatch.setattr(cli, "STATE", state)
    assert main(["studio", str(project), "--history", "1", "--out", str(tmp_path / "report")]) == 0
    assert (tmp_path / "report" / "report.html").is_file()
