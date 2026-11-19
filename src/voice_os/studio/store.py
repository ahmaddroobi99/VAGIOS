"""Snapshots on disk, and the difference between two of them.

Layout (THEATER reads it; keep it exactly): ``<state>/studio/<slug>/<commit>.json`` holds one DesignSnapshot per
version (the working tree as ``WORKTREE.json``) and ``<state>/studio/<slug>/index.json`` is
``{"schema": "aios.design-index/1", "project": {"name", "slug", "root"}, "versions": [{"commit", "short", "date",
"subject", "author", "index", "file"}, …]}`` ordered oldest to newest; each version entry also carries ``files``,
``lines``, ``modules``, ``components``, ``classes`` (sizes for a sparkline). ``<state>`` is a parameter (Voice OS's
state folder by default, a temporary folder in tests). Files are written whole (temporary file, fsync, rename) with
mode 600 in folders made 700 (voice_os.paths). A slug or a commit that does not match its pattern is never turned into
a path.

``diff(a, b)`` compares two snapshots by id: components, modules, classes and external dependencies added and removed;
component dependencies added, removed and re-weighted; modules that moved between components; size changes; the
stats before and after.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from voice_os.paths import write_private

INDEX_SCHEMA = "aios.design-index/1"
DIFF_SCHEMA = "aios.design-diff/1"
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")
COMMIT = re.compile(r"[0-9a-f]{7,64}|WORKTREE")
MAX_LIST = 200


def slug(root: Path) -> str:
    """A stable folder name for a project: its folder name in lower case, and six hex digits of its path's SHA-1."""
    name = re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-")[:40] or "project"
    return f"{name}-{hashlib.sha1(str(root).encode('utf-8', 'surrogateescape')).hexdigest()[:6]}"


def project_dir(state: Path, name: str) -> Path:
    if not SLUG.fullmatch(name):
        raise ValueError(f"not a project slug: {name[:40]!r}")
    return state / "studio" / name


def snapshot_path(state: Path, name: str, commit: str) -> Path:
    if not COMMIT.fullmatch(commit):
        raise ValueError(f"not a version: {commit[:40]!r}")
    return project_dir(state, name) / f"{commit}.json"


def _entry(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    version = snapshot["version"]
    stats = snapshot.get("stats", {})
    return {"commit": version["commit"], "short": version["short"], "date": version["date"],
            "subject": version["subject"], "author": version["author"], "index": version["index"],
            "file": f"{version['commit']}.json", "files": stats.get("files", 0), "lines": stats.get("lines", 0),
            "modules": stats.get("modules", 0), "components": len(snapshot.get("components", [])),
            "classes": stats.get("classes", 0)}


def save(state: Path, snapshots: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Write every snapshot and the index of exactly these versions (oldest first); returns the index."""
    ordered = sorted(snapshots, key=lambda item: int(item["version"]["index"]))
    if not ordered:
        raise ValueError("no snapshot to save")
    project = dict(ordered[0]["project"])
    for snapshot in ordered:
        path = snapshot_path(state, str(project["slug"]), str(snapshot["version"]["commit"]))
        write_private(path, json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")))
    index = {"schema": INDEX_SCHEMA, "project": {"name": project["name"], "slug": project["slug"],
                                                 "root": project["root"]},
             "versions": [_entry(snapshot) for snapshot in ordered]}
    write_private(project_dir(state, str(project["slug"])) / "index.json",
                  json.dumps(index, ensure_ascii=False, indent=1))
    return index


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return loaded if isinstance(loaded, dict) else None


def load_index(state: Path, name: str) -> dict[str, Any] | None:
    found = _read_json(project_dir(state, name) / "index.json")
    if found is None or found.get("schema") != INDEX_SCHEMA:
        return None
    return found


def load_snapshot(state: Path, name: str, commit: str) -> dict[str, Any] | None:
    """The snapshot of ``commit`` (or the newest one for "latest"), or None."""
    if commit == "latest":
        index = load_index(state, name)
        if not index or not index.get("versions"):
            return None
        commit = str(index["versions"][-1]["commit"])
    found = _read_json(snapshot_path(state, name, commit))
    return found if found is not None and found.get("schema") == "aios.design/1" else None


def projects(state: Path) -> list[dict[str, Any]]:
    """Every analysed project: name, slug, root, how many versions, the newest version's date."""
    folder = state / "studio"
    found: list[dict[str, Any]] = []
    try:
        names = sorted(entry.name for entry in folder.iterdir() if entry.is_dir() and not entry.is_symlink())
    except OSError:
        return []
    for name in names:
        if not SLUG.fullmatch(name):
            continue
        index = load_index(state, name)
        if index is None:
            continue
        versions = index.get("versions", [])
        found.append({**index["project"], "versions": len(versions),
                      "newest": versions[-1]["date"] if versions else ""})
    return found


# ------------------------------------------------------------------------------------------------------------ diff


def _ids(items: Iterable[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    return {str(item["id"]): item for item in items}


def _version(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    version = snapshot.get("version", {})
    return {key: version.get(key, "") for key in ("commit", "short", "date", "subject", "index")}


def _added_removed(before: Iterable[str], after: Iterable[str]) -> tuple[list[str], list[str]]:
    old, new = set(before), set(after)
    return sorted(new - old)[:MAX_LIST], sorted(old - new)[:MAX_LIST]


def _by_delta(item: Mapping[str, Any]) -> tuple[int, str]:
    return -abs(int(item["delta"])), str(item["id"])


def diff(a: Mapping[str, Any], b: Mapping[str, Any]) -> dict[str, Any]:
    """What changed from snapshot ``a`` to snapshot ``b``."""
    old_components, new_components = _ids(a.get("components", [])), _ids(b.get("components", []))
    added, removed = _added_removed(old_components, new_components)
    resized = sorted(({"id": key, "before": int(old_components[key].get("lines", 0)),
                       "after": int(new_components[key].get("lines", 0)),
                       "delta": int(new_components[key].get("lines", 0)) - int(old_components[key].get("lines", 0)),
                       "modules_before": int(old_components[key].get("modules", 0)),
                       "modules_after": int(new_components[key].get("modules", 0))}
                      for key in old_components.keys() & new_components.keys()
                      if old_components[key].get("lines") != new_components[key].get("lines")
                      or old_components[key].get("modules") != new_components[key].get("modules")),
                     key=_by_delta)
    old_modules, new_modules = _ids(a.get("modules", [])), _ids(b.get("modules", []))
    modules_added, modules_removed = _added_removed(old_modules, new_modules)
    modules_changed = sorted(({"id": key, "before": int(old_modules[key].get("lines", 0)),
                               "after": int(new_modules[key].get("lines", 0)),
                               "delta": int(new_modules[key].get("lines", 0)) - int(old_modules[key].get("lines", 0))}
                              for key in old_modules.keys() & new_modules.keys()
                              if old_modules[key].get("lines") != new_modules[key].get("lines")),
                             key=_by_delta)
    moved = sorted(({"id": key, "from": str(old_modules[key].get("component")),
                     "to": str(new_modules[key].get("component"))}
                    for key in old_modules.keys() & new_modules.keys()
                    if old_modules[key].get("component") != new_modules[key].get("component")),
                   key=lambda item: item["id"])
    old_deps = {(str(dep["from"]), str(dep["to"])): int(dep.get("weight", 1)) for dep in a.get("dependencies", [])}
    new_deps = {(str(dep["from"]), str(dep["to"])): int(dep.get("weight", 1)) for dep in b.get("dependencies", [])}
    old_imports = {(str(module["id"]), str(target)) for module in a.get("modules", [])
                   for target in module.get("imports", [])}
    new_imports = {(str(module["id"]), str(target)) for module in b.get("modules", [])
                   for target in module.get("imports", [])}
    old_classes = {str(item["id"]) for item in a.get("classes", [])}
    new_classes = {str(item["id"]) for item in b.get("classes", [])}
    classes_added, classes_removed = _added_removed(old_classes, new_classes)
    externals_added, externals_removed = _added_removed((str(item["name"]) for item in a.get("external", [])),
                                                        (str(item["name"]) for item in b.get("external", [])))
    stats = {key: {"before": a.get("stats", {}).get(key, 0), "after": b.get("stats", {}).get(key, 0),
                   "delta": b.get("stats", {}).get(key, 0) - a.get("stats", {}).get(key, 0)}
             for key in sorted(set(a.get("stats", {})) | set(b.get("stats", {})))}
    return {
        "schema": DIFF_SCHEMA,
        "a": _version(a), "b": _version(b),
        "stats": stats,
        "components": {"added": added, "removed": removed, "changed": resized[:MAX_LIST]},
        "modules": {"added": modules_added, "removed": modules_removed, "changed": modules_changed[:MAX_LIST],
                    "moved": moved[:MAX_LIST]},
        "dependencies": {
            "added": [{"from": x, "to": y, "weight": w} for (x, y), w in sorted(new_deps.items())
                      if (x, y) not in old_deps][:MAX_LIST],
            "removed": [{"from": x, "to": y, "weight": w} for (x, y), w in sorted(old_deps.items())
                        if (x, y) not in new_deps][:MAX_LIST],
            "changed": [{"from": x, "to": y, "before": old_deps[(x, y)], "after": w}
                        for (x, y), w in sorted(new_deps.items())
                        if (x, y) in old_deps and old_deps[(x, y)] != w][:MAX_LIST],
        },
        "imports": {"added": len(new_imports - old_imports), "removed": len(old_imports - new_imports)},
        "classes": {"added": classes_added, "removed": classes_removed},
        "external": {"added": externals_added, "removed": externals_removed},
    }
