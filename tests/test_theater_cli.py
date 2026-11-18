"""voice-os theater: an episode from a design snapshot, kept as a memory and exported as one self-contained HTML
player whose embedded episode cannot break out of its element."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.theater_fixture import FIXTURE, HOSTILE, NEWEST, SLUG, make_state, repo_snapshot, scratch_repo
from voice_os.__main__ import main
from voice_os.theater.export import embed_json, render
from voice_os.theater.store import Memories

DATA = re.compile(r'<script type="application/json" id="episode-data">(.*?)</script>', re.DOTALL)


def test_the_cli_keeps_a_memory_and_writes_the_player(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    state = make_state(tmp_path)
    assert main(["theater", "--project-slug", SLUG, "--persona", "general", "--seed", "3", "--state", str(state)]) == 0
    out = capsys.readouterr().out
    memories = Memories(state).list()
    assert len(memories) == 1 and memories[0]["id"] in out
    export = state / "theater" / "exports" / f"{memories[0]['id']}.html"
    assert export.is_file() and str(export) in out
    page = export.read_text(encoding="utf-8")
    assert '<link rel="stylesheet"' not in page and '<script src=' not in page  # self-contained
    episode = json.loads(DATA.search(page).group(1))  # type: ignore[union-attr]
    assert episode["id"] == memories[0]["id"] and episode["persona"]["kind"] == "general"
    assert main(["theater", "--list", "--state", str(state)]) == 0
    assert memories[0]["id"] in capsys.readouterr().out
    assert main(["theater", "--delete", memories[0]["id"], "--state", str(state)]) == 0
    assert Memories(state).list() == []
    assert main(["theater", "--delete", "ep-000000000000", "--state", str(state)]) == 1


def test_the_cli_takes_a_snapshot_file_and_its_history(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    state = tmp_path / "state"
    out_dir = tmp_path / "out"
    assert main(["theater", "--design", str(FIXTURE / f"{NEWEST}.json"), "--seed", "9", "--state", str(state),
                 "--out", str(out_dir)]) == 0
    capsys.readouterr()
    exported = list(out_dir.glob("ep-*.html"))
    assert len(exported) == 1
    episode = json.loads(DATA.search(exported[0].read_text(encoding="utf-8")).group(1))  # type: ignore[union-attr]
    assert episode["lifecycle"]["fit"]["points"] == 3  # index.json beside the snapshot gave the history


def test_the_cli_reports_bad_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    state = make_state(tmp_path)
    assert main(["theater", "--project-slug", "../../etc", "--state", str(state)]) == 1
    assert main(["theater", "--design", str(tmp_path / "missing.json"), "--state", str(state)]) == 1
    assert main(["theater", "--state", str(state)]) == 2
    assert "theater:" in capsys.readouterr().out


def test_file_excerpts_are_escaped_in_the_exported_html(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, commit = scratch_repo(tmp_path)
    snapshot = repo_snapshot(tmp_path, repo, commit)
    state = tmp_path / "state"
    assert main(["theater", "--design", str(snapshot), "--state", str(state)]) == 0
    capsys.readouterr()
    page = next((state / "theater" / "exports").glob("ep-*.html")).read_text(encoding="utf-8")
    assert '</script><script>alert("x")' not in page and "<img src=x" not in page
    assert "\u2028" not in page
    assert page.count("</script>") == 2  # the data element's own and the player's: nothing else ends a script
    episode = json.loads(DATA.search(page).group(1))  # type: ignore[union-attr]
    texts = [line for event in episode["events"] for line in event.get("lines", []) if isinstance(line, str)]
    assert any(HOSTILE.splitlines()[0] in line for line in texts)  # the text survives, as data


def test_embedding_is_json_safe_inside_a_script_element() -> None:
    text = embed_json({"a": HOSTILE, "b": "<!-- x --> & </SCRIPT>"})
    assert "<" not in text and ">" not in text and "&" not in text and "\u2028" not in text
    assert json.loads(text) == {"a": HOSTILE, "b": "<!-- x --> & </SCRIPT>"}


def test_the_page_title_is_escaped() -> None:
    page = render({"id": "ep-000000000000", "title": "<b>Fathom</b> & co", "schema": "aios.episode/1", "events": []})
    assert "<title>&lt;b&gt;Fathom&lt;/b&gt; &amp; co · Theater</title>" in page
