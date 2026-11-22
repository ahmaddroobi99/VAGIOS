"""WS09 studio (the Master Engineering Directive, 2026-11-21): bounded analysis and a hostile repository.

The studio reads a project's working tree (voice_os.studio.scan.read_tree) within caps and draws its diagrams from
what it read. Here a temporary project (no git repository, so the walk is the scan's own) holds what a hostile
repository may hold: more bytes than the total cap, a FIFO where a source file should be, and file names made of
markup, a newline, a leading dash and bytes that are not UTF-8. Checked: the caps hold and say so, a FIFO is never
opened or waited on, and every drawing stays well-formed SVG with each name only as text. Nothing is run from the
project, and git reads no user or system configuration.
"""

from __future__ import annotations

import os
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from tests.studio_fixtures import PROJECT, write
from voice_os.studio import analyze, diagrams, pyfacts, scan, store
from voice_os.studio.analyze import ProjectRef, VersionRef


@pytest.fixture(autouse=True)
def _no_user_git_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)


def _snapshot(root: Path) -> dict[str, Any]:
    found = scan.read_tree(root)
    facts = {path: pyfacts.file_facts(path, data) for path, data in found.files.items()}
    return analyze.snapshot(ProjectRef(root.name, store.slug(root), str(root)),
                            VersionRef("WORKTREE", "WORKTRE", "2026-01-01T00:00:00+00:00", "subject", "Ada", 0, 1),
                            facts)


def _drawings(snap: dict[str, Any]) -> list[str]:
    drawings = [diagrams.architecture_svg(snap), diagrams.architecture_svg(snap, reduce=False)]
    for component in snap["components"]:
        drawings += [diagrams.dependencies_svg(snap, component["id"]), diagrams.classes_svg(snap, component["id"])]
    return drawings


def test_the_total_size_cap_stops_the_scan_and_says_so(tmp_path: Path) -> None:
    root = write(tmp_path / "proj", {f"m{number}.py": "x = 1\n" * 20 for number in range(6)})  # 120 bytes each
    found = scan.read_tree(root, scan.Limits(total_bytes=250))
    assert len(found.files) == 2
    assert sum(len(data) for data in found.files.values()) <= 250
    assert found.truncated and found.skipped["over the total size"] == 1


def test_a_fifo_in_the_tree_is_skipped_and_never_waited_on(tmp_path: Path) -> None:
    root = write(tmp_path / "proj", {"a.py": "import b\n", "b.py": ""})
    os.mkfifo(root / "c.py")  # a reader that opened it would wait for a writer that never comes
    done: list[scan.Scan] = []
    reader = threading.Thread(target=lambda: done.append(scan.read_tree(root)), daemon=True)
    reader.start()
    reader.join(5)
    assert done, "the scan waited on a FIFO"
    assert set(done[0].files) == {"a.py", "b.py"}
    assert done[0].skipped["not a regular file"] == 1


HOSTILE_NAMES = {
    "src/demo/<script>alert(1)<!--.py": "x = 1\n",
    "src/demo/new\nline.py": "y = 2\n",
    "src/demo/-rf.py": "z = 3\n",
    "src/demo/quote\"&'.py": "w = 4\n",
}


def test_hostile_file_names_stay_text_in_every_drawing(tmp_path: Path) -> None:
    root = write(tmp_path / "demo", {**PROJECT, **HOSTILE_NAMES})
    (root / "src" / "demo" / os.fsdecode(b"caf\xe9.py")).write_text("v = 5\n", encoding="utf-8")  # not UTF-8
    snap = _snapshot(root)
    for drawing in _drawings(snap):
        svg = ET.fromstring(drawing)
        assert svg.tag.endswith("svg")
        assert not any(element.tag.endswith(("script", "style", "foreignObject")) for element in svg.iter())
        assert "<script" not in drawing
        for element in svg.iter():
            for name, value in element.attrib.items():
                assert not name.lower().startswith("on"), (name, value)
                assert not value.strip().lower().startswith("javascript:"), (name, value)
