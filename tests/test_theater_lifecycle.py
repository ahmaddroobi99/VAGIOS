"""The Theater's five-year lifecycle: 20 quarters on three tracks, extrapolated by least squares and labelled a
projection; and the DesignSnapshot reader it stands on (files only, names checked)."""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tests.theater_fixture import FIXTURE, NEWEST, OLDEST, SLUG, make_state
from voice_os.theater.design import (DesignError, Point, design_path, find_version, history, index_versions,
                                     load_design, parse_design, project_dir)
from voice_os.theater.lifecycle import (MAX_QUARTERLY, PLAN, PRIOR_QUARTERLY, QUARTERS, TRACKS, least_squares,
                                        project)


def test_least_squares_recovers_a_line_and_its_fit() -> None:
    xs = [0.0, 10.0, 20.0, 30.0]
    ys = [1.0 + 0.5 * x for x in xs]
    slope, intercept, r2 = least_squares(xs, ys) or (0.0, 0.0, 0.0)
    assert math.isclose(slope, 0.5) and math.isclose(intercept, 1.0) and math.isclose(r2, 1.0)
    assert least_squares([5.0], [1.0]) is None
    assert least_squares([1.0, 1.2], [1.0, 2.0]) is None  # under a day apart: no rate


def test_the_projection_has_20_quarters_on_three_tracks_and_says_it_is_one() -> None:
    design = load_design(FIXTURE / f"{NEWEST}.json")
    life = project(design, history(FIXTURE))
    assert life["kind"] == "projection" and life["label"] == "Projection"
    assert "projection" in life["note"].lower() and "not facts" in life["note"]
    assert life["tracks"] == list(TRACKS) == ["software", "hardware", "operations"]
    assert len(life["quarters"]) == QUARTERS == 20
    assert [q["label"] for q in life["quarters"][:5]] == ["Y1 Q1", "Y1 Q2", "Y1 Q3", "Y1 Q4", "Y2 Q1"]
    for quarter in life["quarters"]:
        assert set(quarter["tracks"]) == set(TRACKS) and set(quarter["staff"]) == set(TRACKS)
        assert all(quarter["staff"][track] >= 1 for track in TRACKS)
    names = {item["name"] for item in life["milestones"]}
    assert {"discovery", "prototype", "MVP", "beta", "1.0", "scale", "hardware pilot", "certification",
            "fleet operations", "maintenance"} <= names


def test_the_fit_uses_every_version_and_marks_the_observed_quarter() -> None:
    life = project(load_design(FIXTURE / f"{NEWEST}.json"), history(FIXTURE))
    fit = life["fit"]
    assert fit["points"] == 3 and fit["prior"] is False and 0 <= fit["r2"] <= 1
    # Three weeks of a young repository grow faster than any product: the rate is clamped and says so.
    assert fit["clamped"] is True and fit["rate_per_quarter"] == MAX_QUARTERLY
    first = life["quarters"][0]
    assert first["observed"] is True and first["version"] == NEWEST[:7]
    assert first["size"]["lines"] == 122310
    assert all(not quarter["observed"] for quarter in life["quarters"][1:])
    sizes = [quarter["size"]["lines"] for quarter in life["quarters"]]
    assert sizes == sorted(sizes) and sizes[-1] <= fit["capacity_lines"]


def test_one_version_uses_the_prior_rate() -> None:
    life = project(load_design(FIXTURE / f"{OLDEST}.json"), [])
    assert life["fit"]["points"] == 1 and life["fit"]["prior"] is True
    assert life["fit"]["rate_per_quarter"] == PRIOR_QUARTERLY and life["fit"]["r2"] is None


def test_a_slow_history_is_fitted_not_clamped() -> None:
    design = load_design(FIXTURE / f"{NEWEST}.json")
    end = datetime.fromisoformat(design.version.date)
    # Six versions a quarter apart, growing 10 % a quarter, the design's own version last.
    points = [Point(NEWEST if n == 5 else f"c{n}", f"c{n}", end - timedelta(days=91.3125 * (5 - n)),
                    round(design.size() / 1.1 ** (5 - n)), 10, 5) for n in range(6)]
    life = project(design, points)
    assert life["fit"]["clamped"] is False
    assert math.isclose(life["fit"]["fitted_rate_per_quarter"], 0.1, rel_tol=0.02)


def test_every_quarter_has_a_phase_from_the_plan() -> None:
    life = project(load_design(FIXTURE / f"{NEWEST}.json"), history(FIXTURE))
    for track in TRACKS:
        phases = {phase for _, _, phase, _ in PLAN[track]}
        assert {quarter["tracks"][track]["phase"] for quarter in life["quarters"]} == phases


def test_the_index_resolves_versions_and_refuses_bad_names(tmp_path: Path) -> None:
    state = make_state(tmp_path)
    assert design_path(state, SLUG).name == f"{NEWEST}.json"
    assert design_path(state, SLUG, OLDEST[:7]).name == f"{OLDEST}.json"
    assert design_path(state, SLUG, "latest").name == f"{NEWEST}.json"
    for bad in ("../etc", "a/b", "", "x" * 100):
        with pytest.raises(DesignError):
            design_path(state, bad)
    with pytest.raises(DesignError):
        design_path(state, SLUG, "../../secret")
    with pytest.raises(DesignError):
        find_version(index_versions(json.loads((FIXTURE / "index.json").read_text())), "ffffffff")
    assert project_dir(state, SLUG) == state / "studio" / SLUG


def test_an_index_entry_naming_a_path_outside_its_folder_is_dropped() -> None:
    index = {"versions": [{"commit": "abc1234", "file": "../../x.json"}, {"commit": "def5678", "file": "def5678.json"},
                          {"commit": "../up", "file": "up.json"}]}
    assert [item["commit"] for item in index_versions(index)] == ["def5678"]


def test_a_snapshot_is_coerced_not_trusted() -> None:
    with pytest.raises(DesignError):
        parse_design({"schema": "something/1"})
    design = parse_design({"schema": "aios.design/1", "project": {"slug": "p", "name": 7},
                           "components": [{"id": "a", "lines": "many"}, "not an object"], "modules": "nope"})
    assert design.name == "p" and design.components[0].lines == 0 and design.modules == ()
    with pytest.raises(DesignError):
        parse_design({"schema": "aios.design/1", "project": {"slug": "../evil"}})
