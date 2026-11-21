"""voice_os.studio.history: versions read from a git history made in the test (fixed identity and dates, HOME and
git's global configuration pointed away from the user's), never from a checkout: the working tree and the index are
the same bytes after the analysis."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from tests.studio_fixtures import commit, git, write
from voice_os.studio import store
from voice_os.studio.analyze import ProjectRef
from voice_os.studio.history import analyse, sample


@pytest.fixture()
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME is tmp_path and git reads no global or system configuration, for the code under test too."""
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    return tmp_path


def _repo(home: Path) -> Path:
    root = home / "repo"
    root.mkdir()
    git(root, home, "init", "-q")
    write(root, {"pkg/__init__.py": "", "pkg/core.py": '"""Core."""\n'})
    commit(root, home, "start the package", "2026-01-01T10:00:00+00:00")
    write(root, {"pkg/store.py": "from pkg import core\n\n\nclass Store:\n    pass\n"})
    commit(root, home, "add the store", "2026-01-02T10:00:00+00:00")
    write(root, {"pkg/cli.py": "from pkg.store import Store\n\n\ndef main():\n    Store()\n",
                 "pyproject.toml": '[project]\nname = "pkg"\n[project.scripts]\npkg = "pkg.cli:main"\n'})
    commit(root, home, "add a command line", "2026-01-03T10:00:00+00:00")
    (root / "pkg" / "core.py").unlink()
    write(root, {"pkg/store.py": "class Store:\n    pass\n", "web/app.js": "import './x.js'\n", "web/x.js": ""})
    commit(root, home, "drop core, add a web app", "2026-01-04T10:00:00+00:00")
    return root


def _fingerprint(root: Path) -> dict[str, str]:
    found = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            found[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest() + str(
                path.stat().st_mtime_ns)
    return found


def test_sample_spreads_evenly_and_keeps_both_ends() -> None:
    commits = [f"c{number}" for number in range(10)]
    assert sample(commits, 4) == ["c0", "c3", "c6", "c9"]
    assert sample(commits, 1) == ["c9"]
    assert sample(commits, 20) == commits
    assert sample([], 3) == []


def test_history_of_a_repository(isolated: Path) -> None:
    root = _repo(isolated)
    before = _fingerprint(root)
    project = ProjectRef("repo", store.slug(root), str(root))
    done = analyse(root, project, 3)
    assert done.git and _fingerprint(root) == before
    versions = [snapshot["version"] for snapshot in done.snapshots]
    assert [version["subject"] for version in versions] == ["start the package", "add a command line",
                                                            "drop core, add a web app"]
    assert [version["index"] for version in versions] == [0, 1, 2] and {v["of"] for v in versions} == {3}
    assert versions[0]["author"] == "Ada Tester" and versions[0]["date"].startswith("2026-01-01")
    assert "the working tree is the same as HEAD: no WORKTREE version" in done.notes
    first, last = done.snapshots[0], done.snapshots[-1]
    assert {item["id"] for item in first["modules"]} == {"pkg", "pkg.core"}
    assert {"pkg.cli", "pkg.store", "web/app", "web/x"} <= {item["id"] for item in last["modules"]}
    assert "pkg.core" not in {item["id"] for item in last["modules"]}
    assert any(entry["id"] == "pkg.cli:main" for entry in last["entrypoints"])
    found = store.diff(first, last)
    assert "pkg.core" in found["modules"]["removed"] and "pkg.cli" in found["modules"]["added"]
    assert "web" in found["components"]["added"]


def test_uncommitted_changes_add_a_worktree_version(isolated: Path) -> None:
    root = _repo(isolated)
    write(root, {"pkg/extra.py": "from pkg import store\n"})
    index_before = (root / ".git" / "index").read_bytes()
    done = analyse(root, ProjectRef("repo", store.slug(root), str(root)), 2)
    assert (root / ".git" / "index").read_bytes() == index_before
    versions = [snapshot["version"] for snapshot in done.snapshots]
    assert [version["commit"] for version in versions][-1] == "WORKTREE"
    assert len(versions) == 3 and versions[-1]["index"] == 2
    assert "pkg.extra" in {item["id"] for item in done.snapshots[-1]["modules"]}
    assert done.snapshots[-1]["analysis"]["source"] == "worktree"


def test_a_subfolder_has_its_own_history(isolated: Path) -> None:
    root = _repo(isolated)
    done = analyse(root / "pkg", ProjectRef("pkg", "pkg-x", str(root / "pkg")), 8)
    commits = [snapshot["version"]["commit"] for snapshot in done.snapshots]
    assert len(commits) == 4 and "WORKTREE" not in commits
    assert all(not module["path"].startswith("pkg/") for module in done.snapshots[-1]["modules"])


def test_a_folder_without_git_is_one_version(isolated: Path) -> None:
    root = write(isolated / "plain", {"a.py": "import b\n", "b.py": ""})
    done = analyse(root, ProjectRef("plain", "plain-x", str(root)), 8)
    assert not done.git and [snapshot["version"]["commit"] for snapshot in done.snapshots] == ["WORKTREE"]


def test_saved_history_is_ordered_oldest_first(isolated: Path) -> None:
    root = _repo(isolated)
    done = analyse(root, ProjectRef("repo", store.slug(root), str(root)), 4)
    index = store.save(isolated / "state", done.snapshots)
    dates = [entry["date"] for entry in index["versions"]]
    assert dates == sorted(dates) and len(dates) == 4
    for entry in index["versions"]:
        assert (isolated / "state" / "studio" / store.slug(root) / entry["file"]).is_file()
        assert entry["file"] == f"{entry['commit']}.json"
