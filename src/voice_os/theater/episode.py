"""The ``aios.episode/1`` timeline: about sixty minutes of a developer agent at a fictional company's desk.

Generation is deterministic: one ``random.Random`` seeded with the text "<slug>|<commit>|<persona>|<seed>|<quarter>"
(Python's string seeding hashes it with SHA-512, so it is the same on every run and machine), and no clock, no
model and no network. The persona changes the mix: each has a plan of scenes with relative weights (PLANS), every
scene kind of SCENE_KINDS appears in every plan, and the weights are jittered by ±12 % and scaled to DURATION
seconds. :class:`voice_os.theater.scenes.Director` fills each scene with events; when the scenes overrun, every time
is scaled by one factor so the episode still ends at DURATION (largest-remainder style proportional fitting).

Schema (one JSON object):
    schema, id, simulated (always true: every person, company and run in it is invented; an episode kept before the
    field existed reads as simulated too, voice_os.theater.store), title, seed,
    persona {kind, id, name, role, title, initials, color}, project {name, slug},
    version {commit, short, date, subject, index, of}, company {...}, quarter (1..20), lifecycle (aios.lifecycle/1),
    duration (seconds), clock {start, end: story minutes after midnight; a working day told in one hour},
    screen (geometry), source (git, worktree or synthesised), panes (system settings), focus {path, test, issue,
    commit}, scenes [{id, kind, title, t, end}],
    events [{i, t, d, scene, app, action, target, caption, ...fields of the action}].
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from typing import Any

from voice_os.theater import story
from voice_os.theater.company import make_company, persona_of
from voice_os.theater.design import Design, Point
from voice_os.theater.lifecycle import QUARTERS, project
from voice_os.theater.scenes import Director
from voice_os.theater.screen import screen_json
from voice_os.theater.source import ProjectSource

SCHEMA = "aios.episode/1"
DURATION = 3600
PERSONAS = ("coding", "general", "staff")
SCENE_KINDS = ("files", "browser", "editor", "extensions", "editor_settings", "terminal", "chat", "system_settings",
               "commit", "dashboard")
PLANS: dict[str, tuple[tuple[str, float], ...]] = {
    "coding": (("arrival", 0.8), ("chat", 2.0), ("browser", 3.5), ("files", 3.0), ("editor", 6.0),
               ("extensions", 3.0), ("editor", 7.5), ("terminal", 3.5), ("editor", 4.0), ("terminal", 3.5),
               ("editor_settings", 2.5), ("chat", 2.5), ("browser", 2.5), ("system_settings", 2.2), ("commit", 3.0),
               ("dashboard", 3.0), ("wrapup", 1.0)),
    "general": (("arrival", 0.8), ("chat", 3.0), ("browser", 6.0), ("files", 3.0), ("editor", 7.0),
                ("browser", 4.0), ("extensions", 2.5), ("editor_settings", 2.0), ("chat", 3.0), ("dashboard", 4.5),
                ("terminal", 2.0), ("editor", 3.5), ("system_settings", 2.2), ("commit", 2.5), ("dashboard", 2.0),
                ("chat", 2.0), ("wrapup", 1.0)),
    "staff": (("arrival", 0.8), ("chat", 3.0), ("dashboard", 4.0), ("terminal", 3.0), ("browser", 4.0),
              ("files", 2.5), ("editor", 5.5), ("extensions", 2.5), ("terminal", 3.0), ("chat", 2.5),
              ("editor", 3.0), ("terminal", 2.5), ("editor_settings", 2.0), ("system_settings", 2.2),
              ("commit", 2.5), ("dashboard", 3.0), ("wrapup", 1.0)),
}
TITLES = {"arrival": "Arrival", "files": "Files", "browser": "Browser", "editor": "Code",
          "extensions": "Extensions", "editor_settings": "Editor settings", "terminal": "Terminal", "chat": "Crew chat",
          "system_settings": "System settings", "commit": "Commit", "dashboard": "Lifecycle", "wrapup": "Evening"}


class EpisodeError(ValueError):
    """A persona, seed or quarter outside what the generator takes."""


def episode_id(slug: str, commit: str, persona: str, seed: int, quarter: int | None) -> str:
    material = f"{slug}|{commit}|{persona}|{seed}|{quarter or 0}".encode()
    return "ep-" + hashlib.sha256(material).hexdigest()[:12]


def budgets(persona: str, rng: random.Random) -> list[tuple[str, float]]:
    weights = [(kind, weight * rng.uniform(0.88, 1.12)) for kind, weight in PLANS[persona]]
    total = sum(weight for _, weight in weights)
    return [(kind, DURATION * weight / total) for kind, weight in weights]


def _fit(director: Director) -> None:
    """Scale every time so the last event ends by DURATION − 1 (the scenes overran their budgets)."""
    end = max([event["t"] + event["d"] for event in director.events] + [scene["end"] for scene in director.scenes])
    if end <= DURATION:
        if director.scenes:
            director.scenes[-1]["end"] = DURATION
    else:
        factor = (DURATION - 1) / end
        for event in director.events:
            event["t"] = round(event["t"] * factor, 2)
            event["d"] = round(event["d"] * factor, 2)
        for scene in director.scenes:
            scene["t"] = round(scene["t"] * factor, 2)
            scene["end"] = round(scene["end"] * factor, 2)
        director.scenes[-1]["end"] = DURATION
    last = director.events[-1] if director.events else None
    if last is not None and last["action"] == "end":
        last["d"] = round(max(last["d"], DURATION - last["t"]), 2)  # the closing shot runs to the end


def generate(design: Design, points: Sequence[Point] = (), persona: str = "coding", seed: int = 1,
             quarter: int | None = None) -> dict[str, Any]:
    """The episode for ``design``, with ``points`` (the versions' sizes, oldest first) for the lifecycle."""
    if persona not in PERSONAS:
        raise EpisodeError(f"persona must be one of {', '.join(PERSONAS)}")
    if not 0 <= seed < 2 ** 63:
        raise EpisodeError("seed must be a whole number from 0")
    if quarter is not None and not 1 <= quarter <= QUARTERS:
        raise EpisodeError(f"quarter must be from 1 to {QUARTERS}")
    rng = random.Random(f"{design.slug}|{design.version.commit}|{persona}|{seed}|{quarter or 0}")
    company = make_company(design, random.Random(f"company|{design.slug}|{seed}"))
    lifecycle = project(design, points)
    chosen = quarter or int(lifecycle["current"])
    row = lifecycle["quarters"][chosen - 1]
    person = persona_of(company, persona, rng)
    source = ProjectSource(design)
    listing = source.listing()
    plot = story.make_plot(design, company, person, row, rng, listing)
    plot.notes["milestones"] = [item for item in lifecycle["milestones"] if item["quarter"] > chosen][:12]
    director = Director(plot, source, rng)
    director.run(budgets(persona, rng), TITLES)
    _fit(director)
    for number, event in enumerate(director.events):
        event["i"] = number
    start = 8 * 60 + 20 + rng.randint(0, 25)
    version = design.version
    return {
        "schema": SCHEMA, "id": episode_id(design.slug, version.commit, persona, seed, quarter),
        "simulated": True,  # the directive's label (WS09-D3): nothing in an episode happened
        "title": f"{person.name} at {company.name}: {plot.issue_key}",
        "subtitle": plot.issue_title, "seed": seed,
        "persona": {"kind": persona, "id": person.id, "name": person.name, "role": person.role,
                    "title": person.title, "initials": person.initials, "color": person.color},
        "project": {"name": design.name, "slug": design.slug},
        "version": {"commit": version.commit, "short": version.short, "date": version.date,
                    "subject": version.subject, "index": version.index, "of": version.of},
        "company": company.to_json(), "quarter": chosen, "lifecycle": lifecycle, "duration": DURATION,
        "clock": {"start": start, "end": start + 600, "note": "a working day told in one hour"},
        "screen": screen_json(), "source": source.mode,
        "panes": [{"id": pane["id"], "title": pane["title"]} for pane in story.system_panes()],
        "focus": {"path": plot.focus.path, "test": plot.test_path, "issue": plot.issue_key,
                  "commit": director.committed},
        "scenes": director.scenes, "events": director.events,
    }
