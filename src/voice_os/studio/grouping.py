"""Components from modules: the boxes of the architecture diagram.

The rule, in order:

1. **Containers.** A Python module belongs to its package, cut at depth two (``voice_os.studio.layout`` →
   ``voice_os.studio``; ``voice_os.runtime`` → ``voice_os``). A module outside any package belongs to its folder
   (``tests``, ``scripts``, ``spikes``; the project's top folder is ``root``). A JavaScript or TypeScript module
   belongs to its top folder. Folders named test/tests/spec are one ``tests`` component; scripts/bin/tools are
   ``scripts``.
2. **Flat packages are split** when a container holds more than ``FLAT_LIMIT`` modules, so a diagram stays readable:
   a. *foundation*: leaf hubs, modules that at least ``max(6, n/10)`` modules of the container import and that
      import none of them, form one group (they would otherwise glue every community together; a hub that imports
      a module of the container is the centre of its own cluster and stays in it);
   b. *name-prefix families* seed the communities: two modules are one family when one's stem (its name before any
      '_', without a plural 's'/'es') is at least three letters and begins the other's name (``files`` with
      ``fileops`` and ``filejournal``; ``agent`` with ``agentjobs``);
   c. *dependency communities*: greedy modularity agglomeration (Clauset, Newman and Moore 2004; voice_os.studio.graph)
      over the undirected import graph of the remaining modules (weight 1 per import direction), starting from the
      families, each community at most ``max(8, n/7)`` modules;
   d. a module left alone joins the community it has the most imports with; one with no import at all joins a
      ``standalone`` group; while there are more than ``MAX_GROUPS`` groups the smallest joins its best-connected
      neighbour.
   A group is named after its family's stem when the family is at least 40% of it, else after its member with the
   most imports inside the group. Its id is ``<container>/<name>``.
3. **Files that are not modules** join the code component whose folder holds them; the rest are grouped by top
   folder as ``docs`` (prose) or ``config`` (everything else), and the top folder's loose files as ``root``.
"""

from __future__ import annotations

import math
import posixpath
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field

from voice_os.studio.graph import Partition, communities
from voice_os.studio.pyfacts import FileFacts
from voice_os.studio.resolve import Module

FLAT_LIMIT = 20
MAX_GROUPS = 22
TEST_DIRS = frozenset({"test", "tests", "testing", "spec", "specs", "__tests__"})
SCRIPT_DIRS = frozenset({"scripts", "script", "bin", "tools"})
DOC_DIRS = frozenset({"docs", "doc", "documentation", "notes"})
CONFIG_DIRS = frozenset({"config", "conf", "configs", "etc", "settings", "deploy", ".github", "ci"})
PROSE = frozenset({"markdown", "restructuredtext", "pdf", "image"})


@dataclass
class Group:
    id: str
    name: str
    kind: str
    path: str
    members: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    rule: str = "package"


def container_hint(path: str) -> str:
    """"tests" for a path under a test folder or a fixtures folder, else ''."""
    return "tests" if any(part in TEST_DIRS or part == "fixtures" for part in path.split("/")[:-1]) else ""


def _top(path: str) -> str:
    return path.split("/", 1)[0] if "/" in path else ""


def container_of(module: Module) -> tuple[str, str, str]:
    """(container id, kind, folder) of one module."""
    top = _top(module.path)
    if top in TEST_DIRS:
        return "tests", "tests", top
    if module.language != "python":
        return top or "root", "app", top
    if module.base:
        folder = module.base.split(".")[0]
        if folder in DOC_DIRS:
            return folder, "docs", top
        if folder in SCRIPT_DIRS or not module.package:
            return folder, "scripts", top
    if module.package:
        parts = module.package.split(".")
        name = ".".join(parts[:2])
        return name, "package", ""
    folder = module.base.split(".")[0] if module.base else "root"
    return folder, "docs" if folder in DOC_DIRS else "scripts", top


def stem(name: str) -> str:
    """A module name's stem for families: before any '_', without a plural ending."""
    word = name.split("_")[0]
    if word.endswith(("ches", "shes", "xes", "sses")):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def families(names: Mapping[str, str]) -> list[set[str]]:
    """Name-prefix families among modules (id → short name): union of every pair where one's stem (≥ 3 letters)
    begins the other's name."""
    parent = {module: module for module in names}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    ordered = sorted(names)
    for left in ordered:
        root = stem(names[left])
        if len(root) < 3:
            continue
        for right in ordered:
            if right != left and names[right].startswith(root):
                a, b = find(left), find(right)
                if a != b:
                    parent[max(a, b)] = min(a, b)
    found: dict[str, set[str]] = {}
    for module in ordered:
        found.setdefault(find(module), set()).add(module)
    return [members for members in found.values() if len(members) > 1]


def foundation(members: list[str], internal: set[tuple[str, str]]) -> set[str]:
    """Step 2a: leaf hubs: modules at least max(6, n/10) modules of the container import and that import none of
    them (so the foundation is a sink and closes no cycle)."""
    fan_in = Counter(b for _, b in internal)
    fan_out = Counter(a for a, _ in internal)
    floor = max(6, len(members) // 10)
    return {module for module in members if fan_in[module] >= floor and not fan_out[module]}


def split_flat(container: str, members: list[str], edges: set[tuple[str, str]], eager: set[tuple[str, str]],
               lines: Mapping[str, int]) -> list[tuple[str, list[str], str]]:
    """Groups of one large flat container: (name, member ids, rule) each (see the module docstring, step 2)."""
    count = len(members)
    inside = set(members)
    internal = {(a, b) for a, b in edges if a in inside and b in inside and a != b}
    hubs = foundation(members, internal)
    rest = [module for module in members if module not in hubs]
    short = {module: module.rsplit(".", 1)[-1] if module != container else "__init__" for module in rest}
    seeds = families(short)
    weights: dict[tuple[str, str], float] = {}
    for a, b in internal:
        if a in hubs or b in hubs:
            continue
        key = (min(a, b), max(a, b))
        weights[key] = weights.get(key, 0.0) + 1.0
    order: dict[str, set[str]] = {}
    for a, b in eager:
        if a in inside and b in inside and a not in hubs and b not in hubs:
            order.setdefault(a, set()).add(b)
    groups = communities(rest, weights, seeds=seeds, max_size=max(8, math.ceil(count / 8)), order=order)
    neighbours: dict[str, Counter[str]] = {module: Counter() for module in rest}
    for (a, b), weight in weights.items():
        neighbours[a][b] += int(weight)
        neighbours[b][a] += int(weight)
    groups = _absorb(rest, groups, neighbours, order)
    named: list[tuple[str, list[str], str]] = []
    used: set[str] = set()
    for group in groups:
        name, rule = _name(group, short, seeds, neighbours, lines)
        if name in used:
            number = 2
            while f"{name}-{number}" in used:
                number += 1
            name = f"{name}-{number}"
        used.add(name)
        named.append((name, group, rule))
    if hubs:
        named.append(("foundation", sorted(hubs), "foundation"))
    return named


def _absorb(nodes: list[str], groups: list[list[str]], neighbours: Mapping[str, Counter[str]],
            order: Mapping[str, set[str]]) -> list[list[str]]:
    """Step 2d, keeping the quotient acyclic: singletons join their best-connected community, isolated modules a
    standalone group, and the smallest groups merge into their best-connected neighbour until there are at most
    MAX_GROUPS (a merge that would close a cycle is not taken)."""
    partition = Partition(nodes, order, initial=[group for group in groups if len(group) > 1])

    def links(name: str) -> list[tuple[int, str]]:
        score: Counter[str] = Counter()
        for module in partition.groups[name]:
            for other, weight in neighbours[module].items():
                target = partition.label[other]
                if target != name:
                    score[target] += weight
        return sorted(((weight, target) for target, weight in score.items()), key=lambda item: (-item[0], item[1]))

    for name in sorted(name for name, group in partition.groups.items() if len(group) == 1):
        if name not in partition.groups:
            continue
        for _, target in links(name):
            if len(partition.groups[target]) > 1 and partition.allowed(name, target):
                partition.merge(name, target)
                break
    alone = sorted(name for name, group in partition.groups.items() if len(group) == 1 and not links(name))
    for name in alone[1:]:
        partition.merge(partition.label[alone[0]], name)
    while len(partition.groups) > MAX_GROUPS:
        merged = False
        for name in sorted(partition.groups, key=lambda item: (len(partition.groups[item]), item)):
            for _, target in links(name):
                if partition.allowed(name, target):
                    partition.merge(name, target)
                    merged = True
                    break
            if merged:
                break
        if not merged:
            break
    return partition.communities()


def _name(group: list[str], short: Mapping[str, str], seeds: list[set[str]],
          neighbours: Mapping[str, Counter[str]], lines: Mapping[str, int]) -> tuple[str, str]:
    members = set(group)
    for family in sorted(seeds, key=lambda found: (-len(found), sorted(found))):
        inside = family & members
        if len(inside) >= 2 and len(inside) * 5 >= len(members) * 2:
            return min((stem(short[module]) for module in inside), key=lambda text: (len(text), text)), "prefix"
    if all(not neighbours[module] for module in group):
        return "standalone", "standalone"
    anchor = max(sorted(group), key=lambda module: (sum(neighbours[module][other] for other in members),
                                                    lines.get(module, 0)))
    return short[anchor], "community"


def build(table: Mapping[str, Module], facts: Mapping[str, FileFacts], edges: set[tuple[str, str]],
          eager: set[tuple[str, str]] | None = None) -> list[Group]:
    """The components of one version: every module in exactly one group, every file in exactly one group."""
    containers: dict[str, Group] = {}
    for module in sorted(table.values(), key=lambda item: item.id):
        name, kind, folder = container_of(module)
        group = containers.get(name)
        if group is None:
            directory = folder if kind != "package" else _package_dir(module, name)
            group = Group(name, name.rsplit(".", 1)[-1] if kind == "package" else name, kind, directory)
            containers[name] = group
            group.rule = "package" if kind == "package" else "folder"
        group.members.append(module.id)
        group.files.append(module.path)
    lines = {module.id: facts[module.path].lines for module in table.values()}
    result: list[Group] = []
    for name in sorted(containers):
        group = containers[name]
        if group.kind == "docs":
            group.rule = "folder"
        if group.kind == "package" and len(group.members) > FLAT_LIMIT:
            by_id = {module: table[module].path for module in group.members}
            order = edges if eager is None else eager
            for label, members, rule in split_flat(name, group.members, edges, order, lines):
                result.append(Group(f"{name}/{label}", label, "package", group.path, members,
                                    sorted(by_id[member] for member in members), rule))
        else:
            if group.kind == "app" and any(facts[path].language in {"html", "css"} for path in facts
                                           if group.path and path.startswith(group.path + "/")):
                group.kind = "ui"
            result.append(group)
    _attach_files(result, facts, {module.path for module in table.values()})
    for group in result:
        if len(group.members) == 1 and group.kind == "package" and "/" not in group.id:
            group.kind = "module" if not table[group.members[0]].is_package else "package"
    return result


def _package_dir(module: Module, name: str) -> str:
    """The folder of the package ``name`` (a prefix of the module's package), from the module's path."""
    depth = len(module.package.split(".")) - len(name.split(".")) + (0 if module.is_package else 1)
    folder = module.path
    for _ in range(depth + (1 if module.is_package else 0)):
        folder = posixpath.dirname(folder)
    return folder


def _attach_files(groups: list[Group], facts: Mapping[str, FileFacts], module_paths: set[str]) -> None:
    by_id = {group.id: group for group in groups}
    # A split container's folder belongs to its groups together; its loose files go to the first (largest) one.
    owner: dict[str, Group] = {}
    for group in groups:
        if group.path and group.kind not in {"docs", "config"}:
            owner.setdefault(group.path, group)
    loose: dict[str, Group] = {}
    for path in sorted(facts):
        if path in module_paths:
            continue
        folder = posixpath.dirname(path)
        target: Group | None = None
        while folder:
            if folder in owner:
                target = owner[folder]
                break
            folder = posixpath.dirname(folder)
        if target is None:
            top = _top(path)
            key = top or "root"
            if key in by_id and by_id[key].kind not in {"package"}:
                target = by_id[key]
            else:
                target = loose.get(key)
                if target is None:
                    target = Group(key, key, "config", top, rule="folder")
                    loose[key] = target
        target.files.append(path)
    for key, group in sorted(loose.items()):
        languages = Counter(facts[path].language for path in group.files)
        prose = sum(count for language, count in languages.items() if language in PROSE)
        if key in DOC_DIRS or (key != "root" and key not in CONFIG_DIRS and prose * 2 > len(group.files)):
            group.kind = "docs"
        groups.append(group)
    for group in groups:
        group.files.sort()
