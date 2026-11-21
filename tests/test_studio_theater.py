"""The Studio and the Theater end to end, through their own routes (review of fb898c3: no test joined them; the Theater
was tested only on hand-made snapshots).

A small project with two commits is analysed by the Studio's ``analyze`` route; the Theater's ``generate`` route makes
an episode of the older version from the snapshot the Studio wrote; the episode's editor shows that version's real
file text, read from git, and is kept as a memory the ``memories`` route lists.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from voice_os.studio import web as studio_web
from voice_os.theater import web as theater_web

IDENTITY = {"GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "T",
            "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def _git(root: Path, home: Path, *args: str, when: str) -> str:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(IDENTITY, HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=env, check=True)
    return done.stdout.strip()


def _call(routes: dict[str, object], name: str, **query: str) -> dict[str, object]:
    handler = routes[name]
    assert callable(handler)
    status, kind, body = handler(query)
    assert status == 200, body
    assert kind.startswith("application/json")
    loaded = json.loads(body)
    assert isinstance(loaded, dict)
    return loaded


def test_a_studio_version_plays_in_the_theater_with_its_own_files(tmp_path: Path) -> None:
    home, state = tmp_path / "home", tmp_path / "state"
    project = home / "robotarm"
    (project / "arm").mkdir(parents=True)
    _git(project, home, "init", "-q", "-b", "main", when="1700000000 +0000")
    (project / "arm" / "__init__.py").write_text('"""A small robot arm."""\n', encoding="utf-8")
    (project / "arm" / "joints.py").write_text(
        '"""Joint limits."""\n\n\nclass Joint:\n    def limit(self) -> float:\n        return 1.5  # OLD-VERSION\n',
        encoding="utf-8")
    (project / "arm" / "__main__.py").write_text(
        "from arm.joints import Joint\n\n\ndef main() -> None:\n    print(Joint().limit())\n", encoding="utf-8")
    _git(project, home, "add", "-A", when="1700000000 +0000")
    _git(project, home, "commit", "-q", "-m", "first arm", when="1700000000 +0000")
    old = _git(project, home, "rev-parse", "HEAD", when="1700000000 +0000")
    (project / "arm" / "joints.py").write_text(
        '"""Joint limits."""\n\n\nclass Joint:\n    def limit(self) -> float:\n        return 2.5  # NEW-VERSION\n',
        encoding="utf-8")
    _git(project, home, "commit", "-q", "-am", "wider joints", when="1700100000 +0000")

    studio = studio_web.Studio(state, home).routes()
    index = _call(studio, "analyze", path=str(project), history="2")
    versions = index["versions"]
    assert isinstance(versions, list) and [entry["commit"] for entry in versions][0] == old
    slug = str(index["project"]["slug"])  # type: ignore[index]

    theater = theater_web.routes_for(state)
    made = _call(theater, "generate", project=slug, version=old, persona="coding", seed="3")
    episode = made["episode"]
    assert isinstance(episode, dict)
    assert episode["version"]["commit"] == old  # type: ignore[index]
    assert episode["source"] == "git"
    shown = "\n".join(line for event in episode["events"] for line in event.get("lines", []))  # type: ignore[union-attr]
    assert "OLD-VERSION" in shown
    assert "NEW-VERSION" not in shown
    listed = _call(theater, "memories")
    assert [entry["id"] for entry in listed["memories"]] == [episode["id"]]  # type: ignore[index]


def test_a_project_in_a_repository_subfolder_shows_its_real_files(tmp_path: Path) -> None:
    # Review of fb898c3 (M2) and its re-check: the Theater read <commit>:<path> from the repository's top while the
    # listing was relative to the sub-folder, so every excerpt was synthesised.
    home, state = tmp_path / "home", tmp_path / "state"
    repo = home / "monorepo"
    project = repo / "services" / "gripper"
    (project / "grip").mkdir(parents=True)
    _git(repo, home, "init", "-q", "-b", "main", when="1700000000 +0000")
    (project / "grip" / "__init__.py").write_text('"""Gripper."""\n', encoding="utf-8")
    (project / "grip" / "force.py").write_text("def force() -> float:\n    return 3.0  # SUBFOLDER-TEXT\n",
                                               encoding="utf-8")
    (repo / "README.md").write_text("monorepo\n", encoding="utf-8")
    _git(repo, home, "add", "-A", when="1700000000 +0000")
    _git(repo, home, "commit", "-q", "-m", "gripper", when="1700000000 +0000")

    index = _call(studio_web.Studio(state, home).routes(), "analyze", path=str(project), history="1")
    slug = str(index["project"]["slug"])  # type: ignore[index]
    commit = str(index["versions"][-1]["commit"])  # type: ignore[index]
    episode = _call(theater_web.routes_for(state), "generate", project=slug, version=commit, persona="coding",
                    seed="5")["episode"]
    assert isinstance(episode, dict) and episode["source"] == "git"
    shown = "\n".join(line for event in episode["events"] for line in event.get("lines", []))  # type: ignore[union-attr]
    assert "SUBFOLDER-TEXT" in shown
