"""The Theater as a console app (docs/aios/GENERAL_OS_DESIGN.md §3): ``NAME``, ``TITLE``, ``STATIC`` and ``ROUTES``.

The console serves ``STATIC`` at ``/apps/theater/`` and each route at ``/api/theater/<route>``; a handler takes the
query arguments and returns (status, content type, body). Routes:

- ``memories`` — the kept episodes, newest first.
- ``episode?id=`` — one memory (400 for a malformed id, 404 when it is not there).
- ``generate?project=&version=&persona=&seed=&quarter=`` — an episode from a Studio snapshot, kept as a memory.
- ``lifecycle?project=&version=`` — the five-year projection for a version.
- ``projects`` — the Studio projects with snapshots (slug, name, versions), for the player's picker.

Every argument is checked before use (slug and version patterns, persona from a closed list, whole-number seed and
quarter); errors come back as JSON ``{"error": ...}`` without a traceback. Reading is all these routes do, except
``generate``, which writes one file in the Theater's own memories folder.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from voice_os.paths import STATE
from voice_os.theater.design import (SLUG, DesignError, design_path, history, index_versions, load_design,
                                     load_index)
from voice_os.theater.episode import PERSONAS, EpisodeError, generate
from voice_os.theater.lifecycle import project
from voice_os.theater.store import Memories, StoreError

NAME = "theater"
TITLE = "Theater"
STATIC = Path(__file__).resolve().parent / "static"
JSON = "application/json; charset=utf-8"

Handler = Callable[[Mapping[str, str]], tuple[int, str, bytes]]


def _reply(status: int, data: Any) -> tuple[int, str, bytes]:
    return status, JSON, json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _whole(text: str, name: str, low: int, high: int) -> int:
    if not text.isdigit() or len(text) > 12:
        raise EpisodeError(f"{name} must be a whole number")
    value = int(text)
    if not low <= value <= high:
        raise EpisodeError(f"{name} must be from {low} to {high}")
    return value


def _guarded(handler: Callable[[Mapping[str, str]], tuple[int, Any]]) -> Handler:
    def run(query: Mapping[str, str]) -> tuple[int, str, bytes]:
        try:
            status, data = handler(query)
        except StoreError as error:
            return _reply(404 if str(error).startswith("no memory") else 400, {"error": str(error)})
        except (DesignError, EpisodeError) as error:
            return _reply(404 if "is not there" in str(error) else 400, {"error": str(error)})
        except Exception as error:  # a console route never crashes the console or shows a traceback
            return _reply(500, {"error": f"the Theater could not answer: {type(error).__name__}"})
        return _reply(status, data)
    return run


def routes(state: Path) -> dict[str, Handler]:
    """The Theater's routes over the state folder ``state`` (STATE for the console, a temporary folder in tests)."""
    memories = Memories(state)

    def list_memories(query: Mapping[str, str]) -> tuple[int, Any]:
        return 200, {"memories": memories.list()}

    def episode(query: Mapping[str, str]) -> tuple[int, Any]:
        return 200, memories.load(query.get("id", ""))

    def _design(query: Mapping[str, str]) -> tuple[Any, list[Any]]:
        slug = query.get("project", "")
        path = design_path(state, slug, query.get("version", ""))
        design = load_design(path)
        return design, history(path.parent, upto=design.version.commit)

    def make(query: Mapping[str, str]) -> tuple[int, Any]:
        persona = query.get("persona", "coding") or "coding"
        if persona not in PERSONAS:
            raise EpisodeError(f"persona must be one of {', '.join(PERSONAS)}")
        seed = _whole(query.get("seed", "1") or "1", "seed", 0, 2 ** 31 - 1)
        quarter_text = query.get("quarter", "")
        quarter = _whole(quarter_text, "quarter", 1, 20) if quarter_text else None
        design, points = _design(query)
        made = generate(design, points, persona=persona, seed=seed, quarter=quarter)
        return 200, {"memory": memories.keep(made), "episode": made}

    def lifecycle(query: Mapping[str, str]) -> tuple[int, Any]:
        design, points = _design(query)
        return 200, project(design, points)

    def projects(query: Mapping[str, str]) -> tuple[int, Any]:
        found = []
        folder = state / "studio"
        for child in sorted(folder.iterdir()) if folder.is_dir() else []:
            if not SLUG.match(child.name) or child.is_symlink() or not child.is_dir():
                continue
            try:
                index = load_index(state, child.name)
            except DesignError:
                continue
            info = index.get("project")
            project_info: dict[str, Any] = info if isinstance(info, dict) else {}
            versions = [{key: item[key] for key in ("commit", "short", "date", "subject")}
                        for item in index_versions(index)]
            found.append({"slug": child.name, "name": str(project_info.get("name", child.name))[:120],
                          "versions": versions})
        return 200, {"projects": found}

    return {"memories": _guarded(list_memories), "episode": _guarded(episode), "generate": _guarded(make),
            "lifecycle": _guarded(lifecycle), "projects": _guarded(projects)}


def routes_for(state: Path) -> Mapping[str, Handler]:
    """The Theater's routes over ``state`` (the console's state folder; voice_os.console.apps)."""
    return routes(state)


ROUTES: Mapping[str, Handler] = routes_for(STATE)
