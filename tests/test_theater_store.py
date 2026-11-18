"""The Theater's memories and its console routes: kept episodes listed, loaded and deleted by id, only in the
Theater's own folder; routes that check every argument and answer JSON."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from tests.theater_fixture import FIXTURE, NEWEST, OLDEST, SLUG, make_state
from voice_os.theater import web
from voice_os.theater.design import history, load_design
from voice_os.theater.episode import generate
from voice_os.theater.store import Memories, StoreError


@pytest.fixture(scope="module")
def episode() -> dict[str, object]:
    return generate(load_design(FIXTURE / f"{NEWEST}.json"), history(FIXTURE), persona="general", seed=2)


def test_keep_list_load_delete(tmp_path: Path, episode: dict[str, object]) -> None:
    memories = Memories(tmp_path)
    assert memories.list() == []
    entry = memories.keep(episode)
    path = tmp_path / "theater" / "memories" / f"{episode['id']}.json"
    assert path.is_file() and stat.S_IMODE(path.stat().st_mode) == 0o600
    assert entry["id"] == episode["id"] and entry["persona"] == "general" and entry["project"] == "OS"
    assert entry["version"] == NEWEST[:7] and entry["quarter_label"] == "Y1 Q1" and entry["created"]
    assert memories.list() == [entry]
    assert memories.load(str(episode["id"])) == episode
    memories.keep(episode)  # the same id replaces, never duplicates
    assert len(memories.list()) == 1
    assert memories.delete(str(episode["id"])) is True
    assert not path.exists() and memories.list() == []
    assert memories.delete(str(episode["id"])) is False


def test_ids_are_checked_before_they_become_paths(tmp_path: Path) -> None:
    memories = Memories(tmp_path)
    for bad in ("../../etc/passwd", "ep-123", "ep-ABCDEF123456", "index", "ep-0123456789ab.json", "", "/tmp/x"):
        with pytest.raises(StoreError):
            memories.path_of(bad)
        with pytest.raises(StoreError):
            memories.load(bad)
        with pytest.raises(StoreError):
            memories.delete(bad)


def test_delete_touches_only_its_own_files(tmp_path: Path, episode: dict[str, object]) -> None:
    memories = Memories(tmp_path)
    memories.keep(episode)
    folder = tmp_path / "theater" / "memories"
    outside = tmp_path / "precious.json"
    outside.write_text("keep me", encoding="utf-8")
    link = folder / "ep-0123456789ab.json"
    os.symlink(outside, link)
    with pytest.raises(StoreError):
        memories.load("ep-0123456789ab")
    assert memories.delete("ep-0123456789ab") is False
    assert outside.read_text(encoding="utf-8") == "keep me" and link.is_symlink()
    assert [entry["id"] for entry in memories.list()] == [episode["id"]]


def test_a_lost_index_is_rebuilt_from_the_memories(tmp_path: Path, episode: dict[str, object]) -> None:
    memories = Memories(tmp_path)
    memories.keep(episode)
    index = tmp_path / "theater" / "memories" / "index.json"
    index.write_text("{not json", encoding="utf-8")
    assert [entry["id"] for entry in memories.list()] == [episode["id"]]
    assert json.loads(index.read_text(encoding="utf-8"))["schema"] == "aios.theater-memories/1"


def _json(answer: tuple[int, str, bytes]) -> tuple[int, dict[str, object]]:
    status, kind, body = answer
    assert kind == "application/json; charset=utf-8"
    return status, json.loads(body)


def test_the_console_app_interface() -> None:
    assert web.NAME == "theater" and web.TITLE == "Theater"
    assert (web.STATIC / "index.html").is_file() and (web.STATIC / "player.js").is_file()
    assert {"memories", "episode", "generate", "lifecycle"} <= set(web.ROUTES)
    page = (web.STATIC / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in page and "style=" not in page  # nothing inline: the console's CSP is default-src 'self'
    assert "X-Console-Token" in (web.STATIC / "player.js").read_text(encoding="utf-8")


def test_generate_keeps_a_memory_the_other_routes_read(tmp_path: Path) -> None:
    state = make_state(tmp_path)
    routes = web.routes(state)
    assert _json(routes["memories"]({})) == (200, {"memories": []})
    status, body = _json(routes["generate"]({"project": SLUG, "version": OLDEST[:7], "persona": "staff", "seed": "4"}))
    assert status == 200 and body["episode"]["version"]["commit"] == OLDEST
    memory_id = body["memory"]["id"]
    status, listed = _json(routes["memories"]({}))
    assert [entry["id"] for entry in listed["memories"]] == [memory_id]
    status, loaded = _json(routes["episode"]({"id": memory_id}))
    assert status == 200 and loaded == body["episode"]
    status, life = _json(routes["lifecycle"]({"project": SLUG}))
    assert status == 200 and life["kind"] == "projection" and len(life["quarters"]) == 20
    status, projects = _json(routes["projects"]({}))
    assert projects["projects"][0]["slug"] == SLUG and len(projects["projects"][0]["versions"]) == 3


def test_routes_refuse_bad_arguments_without_a_traceback(tmp_path: Path) -> None:
    routes = web.routes(make_state(tmp_path))
    cases = [("episode", {"id": "../../x"}, 400), ("episode", {"id": "ep-0123456789ab"}, 404),
             ("generate", {"project": SLUG, "persona": "boss"}, 400), ("generate", {"project": SLUG, "seed": "-1"}, 400),
             ("generate", {"project": SLUG, "seed": "1e9"}, 400), ("generate", {"project": SLUG, "quarter": "21"}, 400),
             ("generate", {"project": "../../etc"}, 400), ("generate", {"project": "nothing-here"}, 404),
             ("generate", {"project": SLUG, "version": "deadbeef"}, 400), ("lifecycle", {"project": ""}, 400)]
    for route, query, expected in cases:
        status, body = _json(routes[route](query))
        assert status == expected, (route, query, status, body)
        assert "error" in body and "Traceback" not in str(body["error"])
    assert _json(routes["memories"]({}))[1] == {"memories": []}


def test_a_memory_another_process_wrote_is_listed(tmp_path: Path, episode: dict[str, object]) -> None:
    # Review of fb898c3: the command line and the console writing at once could leave a memory the index misses.
    memories = Memories(tmp_path)
    memories.keep(episode)
    other = dict(episode, id="ep-0123456789ab")
    (memories.folder / "ep-0123456789ab.json").write_text(json.dumps(other), encoding="utf-8")
    listed = {entry["id"] for entry in memories.list()}
    assert listed == {episode["id"], "ep-0123456789ab"}
    index = json.loads((memories.folder / "index.json").read_text(encoding="utf-8"))
    assert {entry["id"] for entry in index["memories"]} == listed
    assert (memories.folder / ".lock").exists() and stat.S_IMODE((memories.folder / ".lock").stat().st_mode) == 0o600


def test_an_unreadable_memory_is_rebuilt_for_once_not_on_every_listing(tmp_path: Path, episode: dict[str, object],
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    # Review re-check of 0139db7: one unreadable memory file made every listing a full rebuild.
    memories = Memories(tmp_path)
    memories.keep(episode)
    (memories.folder / "ep-00000000dead.json").write_text("{not json", encoding="utf-8")
    assert [entry["id"] for entry in memories.list()] == [episode["id"]]
    rebuilds: list[int] = []
    real = Memories._rebuilt

    def counted(self: Memories) -> tuple[list[dict[str, object]], set[str]]:
        rebuilds.append(1)
        return real(self)

    monkeypatch.setattr(Memories, "_rebuilt", counted)
    for _ in range(3):
        assert [entry["id"] for entry in memories.list()] == [episode["id"]]
    assert rebuilds == []


def test_listing_a_fresh_state_creates_nothing(tmp_path: Path) -> None:
    assert Memories(tmp_path).list() == []
    assert not (tmp_path / "theater").exists()
