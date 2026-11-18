"""One DesignSnapshot (``aios.design/1``, docs/aios/GENERAL_OS_DESIGN.md §4) from the files of one version.

The steps: name every module (voice_os.studio.resolve), resolve its imports to project modules (typing-only imports
are left out; imports inside a function are kept and marked lazy), group the modules into components
(voice_os.studio.grouping), weigh each component dependency by the number of module pairs that import across it,
and layer the components by longest path after Tarjan's SCC condensation (voice_os.studio.graph) over the eager
(module-level) imports: a lazy import is how Python code breaks an import cycle, so it is drawn but does not
constrain the layers. Then the classes (bases resolved to project classes where the import says which), the entry
points (console scripts of ``pyproject.toml`` and ``package.json``, ``__main__`` modules, main blocks, ``scripts/``,
web pages), the call sequences from them (voice_os.studio.sequences), the external dependencies (manifests, plus
third-party imports no manifest names) and the dependency cycles between modules.

Every key of the contract is kept; added keys: components ``members``, ``modules``, ``classes``, ``rule``,
``entry``; dependencies ``eager``; modules ``language``, ``lazy``, ``tests``, ``error``; classes ``line``,
``fields``, ``doc``, ``inherits``, ``uses``; entrypoints ``name``, ``module``, ``function``; sequences
``participants`` and steps ``caller``, ``callee``, ``depth``, ``from_component``, ``to_component``; externals
``dev``, ``imported``; and ``import_cycles`` (eager imports only) and ``analysis``.
"""

from __future__ import annotations

import posixpath
import sys
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from voice_os.studio import grouping, sequences
from voice_os.studio.graph import cycles, longest_path_layers
from voice_os.studio.pyfacts import FileFacts, Manifest
from voice_os.studio.resolve import Module, Resolver, external_name, module_table

SCHEMA = "aios.design/1"
WORKTREE = "WORKTREE"


@dataclass(frozen=True)
class ProjectRef:
    name: str
    slug: str
    root: str


@dataclass(frozen=True)
class VersionRef:
    commit: str
    short: str
    date: str
    subject: str
    author: str
    index: int = 0
    of: int = 1


@dataclass
class Imports:
    """Module-level import edges of one version: eager and lazy (module pair → import statements), and the
    third-party names each module imports."""

    eager: Counter[tuple[str, str]] = field(default_factory=Counter)
    lazy: Counter[tuple[str, str]] = field(default_factory=Counter)
    external: dict[str, set[str]] = field(default_factory=dict)

    def edges(self) -> set[tuple[str, str]]:
        return set(self.eager) | set(self.lazy)


def resolve_imports(table: Mapping[str, Module], facts: Mapping[str, FileFacts], resolver: Resolver) -> Imports:
    found = Imports()
    for module in table.values():
        info = facts[module.path]
        if info.python is not None:
            for raw in info.python.imports:
                if raw.typing:
                    continue
                targets = resolver.python_targets(module, raw)
                if not targets:
                    name = external_name(raw)
                    if name and name not in sys.stdlib_module_names and name != "__future__":
                        found.external.setdefault(name, set()).add(module.id)
                for target in targets:
                    (found.lazy if raw.lazy else found.eager)[(module.id, target)] += 1
        for specifier in info.js_imports:
            hit = resolver.js_target(module, specifier)
            if hit is not None:
                found.eager[(module.id, hit)] += 1
            elif not specifier.startswith((".", "/")):
                parts = specifier.split("/")
                package = "/".join(parts[:2]) if specifier.startswith("@") else parts[0]
                found.external.setdefault(package.removeprefix("node:"), set()).add(module.id)
    for pair in list(found.lazy):
        if pair in found.eager:
            del found.lazy[pair]
    return found


def _normal(name: str) -> str:
    return name.lower().replace("-", "_").replace(".", "_")


def _manifests(facts: Mapping[str, FileFacts]) -> list[tuple[str, Manifest]]:
    """Manifests at the top folder or one folder down (not in tests or fixtures), shallowest first."""
    found = [(path, info.manifest) for path, info in facts.items() if info.manifest is not None
             and path.count("/") <= 1 and grouping.container_hint(path) != "tests"]
    return sorted(found, key=lambda item: (item[0].count("/"), item[0]))


def _externals(facts: Mapping[str, FileFacts], imports: Imports) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, manifest in _manifests(facts):
        for item in manifest.externals:
            if _normal(item.name) in seen:
                continue
            seen.add(_normal(item.name))
            found.append({"name": item.name, "version": item.version, "source": item.source, "dev": item.dev,
                          "imported": 0})
    by_name = {_normal(entry["name"]): entry for entry in found}
    for name, users in sorted(imports.external.items()):
        entry = by_name.get(_normal(name))
        if entry is None:
            entry = {"name": name, "version": "", "source": "imports", "dev": False, "imported": 0}
            by_name[_normal(name)] = entry
            found.append(entry)
        entry["imported"] = len(users)
    return found


def _entrypoints(table: Mapping[str, Module], facts: Mapping[str, FileFacts],
                 kinds: Mapping[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(entry: dict[str, Any]) -> None:
        if entry["id"] not in seen:
            seen.add(entry["id"])
            found.append(entry)

    by_path = {module.path: module for module in table.values()}
    for path, manifest in _manifests(facts):
        folder = posixpath.dirname(path)
        for name, target in manifest.scripts:
            if ":" in target:
                dotted, _, function = target.partition(":")
                dotted, function = dotted.strip(), function.split("[", 1)[0].strip()
                if dotted in table:
                    add({"id": f"{dotted}:{function}", "kind": "cli", "path": table[dotted].path,
                         "name": name, "module": dotted, "function": function})
            else:
                script = posixpath.normpath(posixpath.join(folder, target))
                hit = by_path.get(script)
                add({"id": f"{hit.id if hit else script}:bin", "kind": "cli", "path": script, "name": name,
                     "module": hit.id if hit else "", "function": "<module>" if hit else ""})
        if manifest.main:
            script = posixpath.normpath(posixpath.join(folder, manifest.main))
            hit = by_path.get(script)
            add({"id": f"{hit.id if hit else script}:main", "kind": "main", "path": script,
                 "name": manifest.name or script, "module": hit.id if hit else "",
                 "function": "<module>" if hit else ""})
    ordered = sorted(table.values(), key=lambda module: (not module.id.endswith("__main__"), module.path))
    for module in ordered:
        python = facts[module.path].python
        if python is None or kinds.get(module.id) == "tests":
            continue
        body = "<main>" if python.has_main else ("<module>" if any(item.name == "<module>" for item in
                                                                     python.bodies) else "")
        if module.id.endswith("__main__") and body:
            package = module.id.rsplit(".", 1)[0] if "." in module.id else module.id
            add({"id": f"{module.id}:__main__", "kind": "main", "path": module.path, "name": f"python -m {package}",
                 "module": module.id, "function": body})
        elif kinds.get(module.id) in {"scripts", "docs"} and body:
            add({"id": f"{module.id}:__main__", "kind": "script", "path": module.path, "name": module.path,
                 "module": module.id, "function": body})
        elif python.has_main:
            add({"id": f"{module.id}:__main__", "kind": "main", "path": module.path,
                 "name": f"python -m {module.id}", "module": module.id, "function": "<main>"})
    for path in sorted(facts):
        if posixpath.basename(path) == "index.html" and grouping.container_hint(path) != "tests":
            add({"id": path, "kind": "web", "path": path, "name": path, "module": "", "function": ""})
    return found


def _classes(table: Mapping[str, Module], facts: Mapping[str, FileFacts], resolver: Resolver,
             index: sequences.CallIndex) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for module in sorted(table.values(), key=lambda item: item.id):
        python = facts[module.path].python
        if python is None:
            continue
        for item in python.classes:
            inherits = [f"{hit[0]}.{hit[1]}" for base in item.bases
                        if (hit := index.class_ref(module.id, base.split("[", 1)[0])) is not None]
            uses = [f"{hit[0]}.{hit[1]}" for name in item.field_types
                    if (hit := index.class_ref(module.id, name)) is not None and hit[1] != item.name]
            found.append({"id": f"{module.id}.{item.name}", "module": module.id, "name": item.name,
                          "bases": list(item.bases), "methods": list(item.methods), "line": item.line,
                          "fields": list(item.fields), "doc": item.doc, "inherits": inherits,
                          "uses": sorted(set(uses))})
    return found


def _summary(group: grouping.Group, facts: Mapping[str, FileFacts], table: Mapping[str, Module]) -> str:
    if group.kind == "tests":
        tests = sum(python.tests for path in group.files if (python := facts[path].python) is not None)
        return f"{len(group.files)} files, {tests} tests"
    if group.kind in {"docs", "config"}:
        titles = [facts[path].doc for path in group.files if facts[path].doc]
        names = ", ".join(posixpath.basename(path) for path in group.files[:4])
        return titles[0] if titles else f"{len(group.files)} files: {names}" + ("…" if len(group.files) > 4 else "")
    anchor = next((member for member in group.members if member.rsplit(".", 1)[-1] == group.name), "")
    package = next((member for member in group.members if table[member].is_package), "")
    for candidate in (package, anchor, *group.members):
        python = facts[table[candidate].path].python if candidate else None
        if python is not None and python.doc:
            return python.doc
    return ""


def snapshot(project: ProjectRef, version: VersionRef, facts: Mapping[str, FileFacts], *,
             root_name: str = "", analysis: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The DesignSnapshot of one version from its files' facts (path → FileFacts)."""
    table = module_table(facts, root_name)
    resolver = Resolver(table)
    imports = resolve_imports(table, facts, resolver)
    groups = grouping.build(table, facts, imports.edges(), set(imports.eager))
    component_of = {member: group.id for group in groups for member in group.members}
    kinds = {member: group.kind for group in groups for member in group.members}
    weight: Counter[tuple[str, str]] = Counter()
    eager: Counter[tuple[str, str]] = Counter()
    for a, b in imports.edges():
        pair = (component_of[a], component_of[b])
        if pair[0] != pair[1]:
            weight[pair] += 1
            if (a, b) in imports.eager:
                eager[pair] += 1
    successors: dict[str, set[str]] = {}
    for (a, b) in eager:
        successors.setdefault(a, set()).add(b)
    layers = longest_path_layers([group.id for group in groups], successors)
    index = sequences.CallIndex(table, facts, resolver)
    entrypoints = _entrypoints(table, facts, kinds)
    entry_modules = {entry["module"] for entry in entrypoints if entry["module"]}
    classes = _classes(table, facts, resolver, index)
    module_edges: dict[str, set[str]] = {}
    for a, b in imports.edges():
        module_edges.setdefault(a, set()).add(b)
    eager_edges: dict[str, set[str]] = {}
    for a, b in imports.eager:
        eager_edges.setdefault(a, set()).add(b)
    modules: list[dict[str, Any]] = []
    for module in sorted(table.values(), key=lambda item: item.id):
        info = facts[module.path]
        python = info.python
        targets = sorted(module_edges.get(module.id, set()))
        modules.append({"id": module.id, "path": module.path, "component": component_of[module.id],
                        "lines": info.lines, "imports": targets,
                        "classes": [item.name for item in python.classes] if python else [],
                        "functions": list(python.functions) if python else [], "doc": python.doc if python else "",
                        "language": module.language,
                        "lazy": sorted(target for target in targets if (module.id, target) not in imports.eager),
                        "tests": python.tests if python else 0, "error": python.error if python else ""})
    components: list[dict[str, Any]] = []
    for group in groups:
        component_lines = sum(facts[path].lines for path in group.files)
        components.append({"id": group.id, "name": group.name, "kind": group.kind,
                           "path": group.path or (group.files[0] if len(group.files) == 1 else ""),
                           "files": len(group.files), "lines": component_lines, "layer": layers.get(group.id, 0),
                           "summary": _summary(group, facts, table), "members": list(group.members),
                           "modules": len(group.members),
                           "classes": sum(len(python.classes) for member in group.members
                                          if (python := facts[table[member].path].python) is not None),
                           "rule": group.rule, "entry": any(member in entry_modules for member in group.members)})
    test_kinds = {group.id for group in groups if group.kind == "tests"}
    stats = {"files": len(facts), "lines": sum(info.lines for info in facts.values()), "modules": len(table),
             "classes": len(classes),
             "functions": sum(python.defs for info in facts.values() if (python := info.python) is not None),
             "tests": sum(python.tests for module in table.values()
                          if component_of[module.id] in test_kinds
                          and (python := facts[module.path].python) is not None)}
    found = {
        "schema": SCHEMA,
        "project": {"name": project.name, "slug": project.slug, "root": project.root},
        "version": {"commit": version.commit, "short": version.short, "date": version.date,
                    "subject": version.subject, "author": version.author, "index": version.index, "of": version.of},
        "languages": dict(sorted(Counter(info.language for info in facts.values()).items(),
                                 key=lambda item: (-item[1], item[0]))),
        "stats": stats,
        "components": components,
        "dependencies": [{"from": a, "to": b, "weight": count, "eager": eager.get((a, b), 0)}
                         for (a, b), count in sorted(weight.items())],
        "modules": modules,
        "classes": classes,
        "entrypoints": entrypoints,
        "sequences": sequences.build(entrypoints, table, facts, resolver, component_of),
        "external": _externals(facts, imports),
        "cycles": cycles([module.id for module in table.values()], module_edges),
        "import_cycles": cycles([module.id for module in table.values()], eager_edges),
        "analysis": dict(analysis or {}),
    }
    return found

