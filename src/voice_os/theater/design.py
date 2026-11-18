"""STUDIO's DesignSnapshot files (``aios.design/1``, docs/aios/GENERAL_OS_DESIGN.md §4) as the Theater reads them.

The contract is files only: ``<state>/studio/<slug>/<commit>.json`` and ``<state>/studio/<slug>/index.json``
(``aios.design-index/1``, versions oldest to newest). Snapshot content is untrusted data: every field is coerced to
the type the Theater uses (a missing or malformed field becomes empty, never an exception deep inside a scene), slugs
and version names are checked against a closed pattern before they become a path, and an index's ``file`` entry must
be a plain file name inside the project's own folder.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "aios.design/1"
INDEX_SCHEMA = "aios.design-index/1"
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,94}\.json$")
MAX_BYTES = 64 * 1024 * 1024
MAX_VERSIONS = 40


class DesignError(ValueError):
    """A snapshot or index that cannot be used: missing, too large, not JSON, the wrong schema, or a bad name."""


@dataclass(frozen=True)
class Component:
    id: str
    name: str
    kind: str
    path: str
    files: int
    lines: int
    layer: int
    summary: str


@dataclass(frozen=True)
class Module:
    id: str
    path: str
    component: str
    lines: int
    imports: tuple[str, ...]
    classes: tuple[str, ...]
    functions: tuple[str, ...]
    doc: str


@dataclass(frozen=True)
class ClassInfo:
    id: str
    module: str
    name: str
    methods: tuple[str, ...]


@dataclass(frozen=True)
class Step:
    source: str
    target: str
    call: str


@dataclass(frozen=True)
class Sequence_:
    title: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Version:
    commit: str
    short: str
    date: str
    subject: str
    index: int
    of: int


@dataclass(frozen=True)
class Design:
    """The parts of one DesignSnapshot the Theater uses."""

    name: str
    slug: str
    root: str
    version: Version
    languages: dict[str, int]
    stats: dict[str, int]
    components: tuple[Component, ...]
    dependencies: tuple[tuple[str, str, int], ...]
    modules: tuple[Module, ...]
    classes: tuple[ClassInfo, ...]
    sequences: tuple[Sequence_, ...]
    entrypoints: tuple[str, ...]
    external: int
    cycles: int

    def size(self) -> int:
        """Lines of the version: the snapshot's own count, else the sum over its components."""
        return self.stats.get("lines") or sum(component.lines for component in self.components)


@dataclass(frozen=True)
class Point:
    """One version's size, for the lifecycle fit."""

    commit: str
    short: str
    when: datetime
    lines: int
    modules: int
    components: int


def _text(value: object, limit: int = 400) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _number(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float) and value == value:
        return max(0, int(value))
    return 0


def _items(value: object, limit: int = 5000) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value[:limit] if isinstance(item, Mapping)]


def _strings(value: object, limit: int = 200) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item[:200] for item in value[:limit] if isinstance(item, str))


def read_json(path: Path) -> dict[str, Any]:
    """The JSON object in ``path`` (at most MAX_BYTES); DesignError otherwise."""
    try:
        if not path.is_file():
            raise DesignError(f"{path.name} is not there")
        if path.stat().st_size > MAX_BYTES:
            raise DesignError(f"{path.name} is larger than {MAX_BYTES // (1024 * 1024)} MiB")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DesignError(f"{path.name} cannot be read as JSON: {error}") from error
    if not isinstance(data, dict):
        raise DesignError(f"{path.name} does not hold a JSON object")
    return data


def parse_design(data: Mapping[str, Any]) -> Design:
    """A Design from a DesignSnapshot object, every field coerced (DesignError when the schema is not aios.design/1)."""
    if data.get("schema") != SCHEMA:
        raise DesignError(f"not a design snapshot: schema {str(data.get('schema'))[:40]!r}, expected {SCHEMA!r}")
    project = data.get("project") if isinstance(data.get("project"), Mapping) else {}
    version = data.get("version") if isinstance(data.get("version"), Mapping) else {}
    assert isinstance(project, Mapping) and isinstance(version, Mapping)
    commit = _text(version.get("commit"), 64) or "now"
    slug = _text(project.get("slug"), 80)
    if not SLUG.match(slug):
        raise DesignError(f"the snapshot's project slug {slug!r} is not a plain name")
    components = tuple(Component(
        id=_text(item.get("id"), 200), name=_text(item.get("name"), 120) or _text(item.get("id"), 120),
        kind=_text(item.get("kind"), 20) or "module", path=_text(item.get("path"), 300),
        files=_number(item.get("files")), lines=_number(item.get("lines")), layer=_number(item.get("layer")),
        summary=_text(item.get("summary"), 300)) for item in _items(data.get("components")))
    modules = tuple(Module(
        id=_text(item.get("id"), 200), path=_text(item.get("path"), 300), component=_text(item.get("component"), 200),
        lines=_number(item.get("lines")), imports=_strings(item.get("imports")), classes=_strings(item.get("classes")),
        functions=_strings(item.get("functions")), doc=_text(item.get("doc"), 300))
        for item in _items(data.get("modules")))
    classes = tuple(ClassInfo(
        id=_text(item.get("id"), 200), module=_text(item.get("module"), 200), name=_text(item.get("name"), 120),
        methods=_strings(item.get("methods"))) for item in _items(data.get("classes")))
    sequences = []
    for item in _items(data.get("sequences"), 50):
        steps = tuple(Step(_text(step.get("from"), 200), _text(step.get("to"), 200), _text(step.get("call"), 120))
                      for step in _items(item.get("steps"), 40))
        sequences.append(Sequence_(_text(item.get("title"), 120), steps))
    stats_raw = data.get("stats") if isinstance(data.get("stats"), Mapping) else {}
    languages_raw = data.get("languages") if isinstance(data.get("languages"), Mapping) else {}
    assert isinstance(stats_raw, Mapping) and isinstance(languages_raw, Mapping)
    return Design(
        name=_text(project.get("name"), 120) or slug, slug=slug, root=_text(project.get("root"), 1000),
        version=Version(commit=commit, short=_text(version.get("short"), 16) or commit[:7],
                        date=_text(version.get("date"), 40), subject=_text(version.get("subject"), 200),
                        index=_number(version.get("index")), of=max(1, _number(version.get("of")))),
        languages={str(key)[:40]: _number(value) for key, value in list(languages_raw.items())[:40]},
        stats={str(key)[:40]: _number(value) for key, value in list(stats_raw.items())[:40]},
        components=components,
        dependencies=tuple((_text(item.get("from"), 200), _text(item.get("to"), 200), _number(item.get("weight")) or 1)
                           for item in _items(data.get("dependencies"), 20000)),
        modules=modules, classes=classes, sequences=tuple(sequences),
        entrypoints=tuple(_text(item.get("id"), 200) for item in _items(data.get("entrypoints"), 50)),
        external=len(_items(data.get("external"), 1000)),
        cycles=len(data["cycles"]) if isinstance(data.get("cycles"), list) else 0)


def load_design(path: Path) -> Design:
    return parse_design(read_json(path))


def project_dir(state: Path, slug: str) -> Path:
    if not SLUG.match(slug):
        raise DesignError(f"{slug[:80]!r} is not a project slug (lower-case letters, digits, '.', '_' and '-')")
    return state / "studio" / slug


def load_index(state: Path, slug: str) -> dict[str, Any]:
    folder = project_dir(state, slug)
    data = read_json(folder / "index.json")
    if data.get("schema") != INDEX_SCHEMA:
        raise DesignError(f"{slug}/index.json is not {INDEX_SCHEMA}")
    return data


def index_versions(index: Mapping[str, Any]) -> list[dict[str, str]]:
    """The index's versions, oldest first, with only well-formed commits and file names."""
    found = []
    for item in _items(index.get("versions"), 10000):
        commit, name = _text(item.get("commit"), 64), _text(item.get("file"), 100)
        if VERSION.match(commit) and FILE_NAME.match(name):
            found.append({"commit": commit, "short": _text(item.get("short"), 16) or commit[:7],
                          "date": _text(item.get("date"), 40), "subject": _text(item.get("subject"), 200),
                          "file": name})
    return found


def find_version(versions: Sequence[Mapping[str, str]], version: str) -> Mapping[str, str]:
    """The version named by a full commit, a prefix of at least 4 characters, or "" / "latest" for the newest."""
    if not versions:
        raise DesignError("the project has no versions")
    if version in ("", "latest"):
        return versions[-1]
    if not VERSION.match(version):
        raise DesignError(f"{version[:64]!r} is not a version name")
    exact = [item for item in versions if item["commit"] == version or item["short"] == version]
    if exact:
        return exact[-1]
    prefixed = [item for item in versions if len(version) >= 4 and item["commit"].startswith(version)]
    if len(prefixed) == 1:
        return prefixed[0]
    raise DesignError(f"no single version {version!r} in the project's index")


def design_path(state: Path, slug: str, version: str = "") -> Path:
    """The snapshot file of ``version`` (see find_version) of project ``slug``."""
    chosen = find_version(index_versions(load_index(state, slug)), version)
    return project_dir(state, slug) / chosen["file"]


def when(text: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(text.strip())
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def point_of(design: Design) -> Point | None:
    moment = when(design.version.date)
    if moment is None:
        return None
    modules = design.stats.get("modules") or len(design.modules)
    return Point(design.version.commit, design.version.short, moment, design.size(), modules, len(design.components))


def history(folder: Path, upto: str | None = None, limit: int = MAX_VERSIONS) -> list[Point]:
    """Sizes of the versions in ``folder``'s index, oldest first, up to and including commit ``upto`` (all when None),
    at most ``limit`` of them spread evenly over the history (the first and the last kept). A version whose snapshot
    is missing or unreadable is left out."""
    try:
        data = read_json(folder / "index.json")
    except DesignError:
        return []
    if data.get("schema") != INDEX_SCHEMA:
        return []
    versions = index_versions(data)
    if upto is not None:
        stop = next((number for number, item in enumerate(versions) if item["commit"] == upto), None)
        if stop is not None:
            versions = versions[:stop + 1]
    if len(versions) > limit:
        step = (len(versions) - 1) / (limit - 1)
        versions = [versions[round(number * step)] for number in range(limit)]
    points = []
    for item in versions:
        try:
            point = point_of(load_design(folder / item["file"]))
        except DesignError:
            continue
        if point is not None:
            points.append(point)
    return points
