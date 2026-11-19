"""The Theater's episodes (aios.episode/1): about an hour, deterministic from a seed, every scene for every persona,
one plain caption per event, invented names only, and real file text read from git without trusting it."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from tests.theater_fixture import BRANDS, FIXTURE, HOSTILE, NEWEST, repo_snapshot, scratch_repo
from voice_os.theater import company, story
from voice_os.theater.design import history, load_design
from voice_os.theater.episode import DURATION, PERSONAS, SCENE_KINDS, EpisodeError, generate
from voice_os.theater.screen import HEIGHT, WIDTH
from voice_os.theater.source import ProjectSource, safe_path

BRAND = re.compile(r"\b(" + "|".join(re.escape(name) for name in BRANDS) + r")\b", re.IGNORECASE)


@pytest.fixture(scope="module")
def episodes() -> dict[str, dict[str, object]]:
    design = load_design(FIXTURE / f"{NEWEST}.json")
    points = history(FIXTURE)
    return {persona: generate(design, points, persona=persona, seed=7) for persona in PERSONAS}


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def test_the_same_seed_gives_the_same_episode_and_another_seed_another() -> None:
    design = load_design(FIXTURE / f"{NEWEST}.json")
    points = history(FIXTURE)
    first = generate(design, points, persona="coding", seed=11)
    again = generate(design, points, persona="coding", seed=11)
    assert json.dumps(first, sort_keys=True) == json.dumps(again, sort_keys=True)
    other = generate(design, points, persona="coding", seed=12)
    assert other["id"] != first["id"] and other["events"] != first["events"]


def test_an_episode_lasts_about_an_hour_with_ordered_events(episodes: dict[str, dict[str, object]]) -> None:
    for persona, episode in episodes.items():
        assert episode["schema"] == "aios.episode/1" and episode["duration"] == DURATION == 3600
        events = episode["events"]
        assert isinstance(events, list) and len(events) > 300, persona
        times = [event["t"] for event in events]
        assert times == sorted(times)
        assert [event["i"] for event in events] == list(range(len(events)))
        assert events[0]["t"] < 5
        assert 3500 <= events[-1]["t"] + events[-1]["d"] <= DURATION
        assert all(event["t"] + event["d"] <= DURATION + 0.01 for event in events)
        scenes = episode["scenes"]
        assert scenes[0]["t"] == 0 and scenes[-1]["end"] == DURATION
        assert all(a["end"] <= b["t"] + 0.01 for a, b in zip(scenes, scenes[1:], strict=False))


def test_every_scene_kind_is_in_every_persona(episodes: dict[str, dict[str, object]]) -> None:
    for persona, episode in episodes.items():
        kinds = {scene["kind"] for scene in episode["scenes"]}
        assert set(SCENE_KINDS) <= kinds, (persona, set(SCENE_KINDS) - kinds)
        actions = {(event["app"], event["action"]) for event in episode["events"]}
        for needed in [("files", "expand"), ("files", "go"), ("browser", "tab_open"), ("browser", "tab_switch"),
                       ("editor", "open_file"), ("editor", "type"), ("editor", "ext_open"), ("editor", "ext_setting"),
                       ("editor", "settings_open"), ("editor", "setting"), ("terminal", "run"),
                       ("terminal", "output"), ("chat", "message"), ("chat", "send"), ("settings", "set"),
                       ("editor", "commit"), ("dashboard", "view"), ("os", "click")]:
            assert needed in actions, (persona, needed)


def test_the_persona_changes_the_mix(episodes: dict[str, dict[str, object]]) -> None:
    def seconds(episode: dict[str, object], kinds: set[str]) -> float:
        return sum(scene["end"] - scene["t"] for scene in episode["scenes"] if scene["kind"] in kinds)
    coding, general, staff = episodes["coding"], episodes["general"], episodes["staff"]
    assert seconds(coding, {"editor"}) > seconds(general, {"editor"}) - 1
    assert seconds(general, {"browser"}) > seconds(coding, {"browser"})
    assert seconds(staff, {"terminal"}) > seconds(general, {"terminal"})
    assert seconds(staff, {"dashboard"}) > seconds(coding, {"dashboard"})
    assert coding["persona"]["kind"] == "coding" and staff["persona"]["id"] in {
        "product", "design", "qa", "sre", "hardware", "security"}


def test_each_event_has_one_plain_caption(episodes: dict[str, dict[str, object]]) -> None:
    for episode in episodes.values():
        for event in episode["events"]:
            caption = event["caption"]
            assert isinstance(caption, str) and caption.strip(), event
            assert "\n" not in caption and len(caption) <= 220, caption


def test_the_pointer_stays_on_the_screen(episodes: dict[str, dict[str, object]]) -> None:
    for episode in episodes.values():
        for event in episode["events"]:
            if event["action"] in ("click", "pointer"):
                assert 0 <= event["x"] <= WIDTH and 0 <= event["y"] <= HEIGHT


def test_the_coding_story_fails_once_then_passes_and_commits(episodes: dict[str, dict[str, object]]) -> None:
    events = episodes["coding"]["events"]
    outputs = [event for event in events if event["app"] == "terminal" and event["action"] == "output"
               and any("passed in" in line or "failed" in line for line in event["lines"])]
    failed = [index for index, event in enumerate(outputs) if any("1 failed" in line for line in event["lines"])]
    assert len(failed) == 1 and any("passed" in line for line in outputs[failed[0] + 1]["lines"])
    replace = next(event for event in events if event["action"] == "replace")
    assert "nothing to report." in replace["old"] and "nothing to report." not in replace["text"]
    commit = next(event for event in events if event["action"] == "commit")
    assert re.match(r"^[a-z]+\([\w.-]+\): ", commit["text"])  # the fixture's newest subject is conventional
    assert episodes["coding"]["focus"]["commit"] == commit["value"]


def test_no_real_brand_is_named(episodes: dict[str, dict[str, object]]) -> None:
    for persona, episode in episodes.items():
        for text in _strings(episode):
            assert not BRAND.search(text), (persona, text)
    pools = [*company.FIRST, *company.SECOND, *company.SUFFIX, *company.GIVEN, *company.FAMILY, *company.CODING_NAMES,
             *company.GENERAL_NAMES, *company.OS_NAMES, *company.TRACKERS, *company.CHAT_NAMES,
             *(item[1] for item in story.EXTENSIONS), *(item[2] for item in story.EXTENSIONS), *story.THEMES]
    for word in pools:
        assert not BRAND.search(word), word


def test_the_company_is_invented_and_in_the_united_states_or_the_g7(episodes: dict[str, dict[str, object]]) -> None:
    for episode in episodes.values():
        firm = episode["company"]
        assert firm["office"]["country"] in {"United States", "Canada", "United Kingdom", "Germany", "France",
                                             "Italy", "Japan"}
        roster = {person["id"]: person for person in firm["roster"]}
        assert {"coding", "general", "product", "design", "qa", "sre", "hardware", "security"} == set(roster)
        assert roster["coding"]["kind"] == "coding" and roster["general"]["kind"] == "general"
        assert firm["product"] == "OS"
    same = {episode["company"]["name"] for episode in episodes.values()}
    assert len(same) == 1  # one company per project and seed, whoever sits at the desk


def test_the_lifecycle_quarter_can_be_chosen() -> None:
    design = load_design(FIXTURE / f"{NEWEST}.json")
    episode = generate(design, history(FIXTURE), persona="staff", seed=3, quarter=11)
    assert episode["quarter"] == 11
    assert episode["lifecycle"]["quarters"][10]["label"] == "Y3 Q3"
    with pytest.raises(EpisodeError):
        generate(design, [], persona="coding", seed=1, quarter=21)
    with pytest.raises(EpisodeError):
        generate(design, [], persona="manager", seed=1)


def test_files_and_excerpts_come_from_git_and_are_kept_as_text(tmp_path: Path) -> None:
    repo, commit = scratch_repo(tmp_path)
    design = load_design(repo_snapshot(tmp_path, repo, commit))
    source = ProjectSource(design)
    assert source.mode == "git"
    assert source.listing() == ["src/voice_os/runtime.py", "tests/test_runtime.py"]
    excerpt = source.excerpt("src/voice_os/runtime.py")
    assert excerpt.source == "git" and HOSTILE.splitlines()[0] in excerpt.lines[0]
    assert source.excerpt("../outside.txt").source == "synthesised"
    assert source.excerpt("src/voice_os/missing.py").source == "synthesised"
    episode = generate(design, [], persona="coding", seed=5)
    assert episode["source"] == "git"
    opened = [event for event in episode["events"] if event["action"] == "open_file"
              and event["target"] == "src/voice_os/runtime.py"]
    assert opened and opened[0]["source"] == "git" and any("</script>" in line for line in opened[0]["lines"])


def test_paths_from_a_snapshot_must_be_plain_and_relative() -> None:
    assert safe_path("src/voice_os/runtime.py")
    for bad in ("/etc/passwd", "../x", "a/../../b", "a\\b", "", "a\0b", "./a"):
        assert not safe_path(bad), bad


def test_the_events_mention_real_folders_and_files(episodes: dict[str, dict[str, object]]) -> None:
    events = episodes["coding"]["events"]
    folders = [event["target"] for event in events if event["action"] == "go"]
    assert "src" in folders and "src/voice_os" in folders
    opened = Counter(event["target"] for event in events if event["action"] == "open_file")
    assert any(path.startswith("src/voice_os/") for path in opened)
