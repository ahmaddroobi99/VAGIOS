"""Static call sequences from a project's entry points: who calls whom, in source order, without running anything.

From each entry point (a console script's function, a ``__main__`` block, a script's main block) a bounded
depth-first walk follows the calls that resolve statically inside the project:

- ``f()`` to a function or class of the same module, or to a name bound by an import (module level, or inside the
  calling function: lazy imports count);
- ``alias.f()`` / ``package.module.f()`` through an imported module, and ``Class.method()``;
- ``self.method()`` inside a class, to that class's method or to one inherited from a base class of the project;
- ``Class()`` as a call of ``Class.__init__``.

A call into another module is one step ``from → to`` (both module ids, with their components); a call inside the
same module is followed without a step of its own, so a step always crosses a module boundary. The walk visits each
function once, goes at most ``MAX_DEPTH`` module hops deep, follows at most ``MAX_FANOUT`` resolved calls of one
function and stops at ``MAX_STEPS`` steps: the result is a readable outline of the control flow, not a trace (calls
through values, callbacks, dynamic dispatch and attributes of objects are not followed).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from voice_os.studio.pyfacts import FileFacts, PyClass, PyFunction
from voice_os.studio.resolve import Module, Resolver

MAX_DEPTH = 3
MAX_STEPS = 40
MAX_FANOUT = 14
MAX_INLINE = 6
MAX_SEQUENCES = 32


@dataclass(frozen=True)
class Target:
    module: str
    function: str
    label: str


class CallIndex:
    """The functions, classes and bindings of every Python module of one version, for call resolution."""

    def __init__(self, table: Mapping[str, Module], facts: Mapping[str, FileFacts], resolver: Resolver) -> None:
        self.resolver = resolver
        self.bodies: dict[str, dict[str, PyFunction]] = {}
        self.classes: dict[str, dict[str, PyClass]] = {}
        self.bound: dict[str, dict[str, str]] = {}
        self.table = table
        for module in table.values():
            python = facts[module.path].python
            if python is None or python.error:
                continue
            self.bodies[module.id] = {body.name: body for body in python.bodies}
            self.classes[module.id] = {item.name: item for item in python.classes}
            eager = [raw for raw in python.imports if not raw.lazy]
            self.bound[module.id] = resolver.bindings(module, eager)

    def _named(self, dotted: str) -> Target | None:
        split = self.resolver.split(dotted)
        if split is None:
            return None
        module, rest = split
        bodies = self.bodies.get(module, {})
        if rest in bodies:
            return Target(module, rest, f"{rest.rsplit('.', 1)[-1]}()")
        if rest in self.classes.get(module, {}):
            return Target(module, f"{rest}.__init__", f"{rest}()")
        if "." in rest:
            head, tail = rest.split(".", 1)
            if head in self.classes.get(module, {}) and f"{head}.{tail}" in bodies:
                return Target(module, f"{head}.{tail}", f"{head}.{tail}()")
        return None

    def method(self, module: str, cls: str, name: str, seen: frozenset[str] = frozenset()) -> Target | None:
        """``cls.name`` in ``module``, or inherited from a base class defined in the project."""
        key = f"{module}.{cls}"
        if key in seen:
            return None
        if f"{cls}.{name}" in self.bodies.get(module, {}):
            return Target(module, f"{cls}.{name}", f"{name}()")
        found = self.classes.get(module, {}).get(cls)
        if found is None:
            return None
        for base in found.bases:
            resolved = self.class_ref(module, base.split("[", 1)[0])
            if resolved is not None:
                hit = self.method(resolved[0], resolved[1], name, seen | {key})
                if hit is not None:
                    return hit
        return None

    def class_ref(self, module: str, written: str) -> tuple[str, str] | None:
        """A class name as written in ``module`` ('Base', 'mod.Base') as (module id, class name) when the project
        defines it."""
        if written in self.classes.get(module, {}):
            return module, written
        head, _, rest = written.partition(".")
        bound = self.bound.get(module, {}).get(head)
        if bound is None:
            return None
        dotted = f"{bound}.{rest}" if rest else bound
        split = self.resolver.split(dotted)
        if split is None:
            return None
        if split[1] in self.classes.get(split[0], {}):
            return split[0], split[1]
        return None

    def resolve(self, module: str, function: str, chain: str, local: Mapping[str, str]) -> Target | None:
        parts = chain.split(".")
        own = self.bodies.get(module, {})
        cls = function.split(".", 1)[0] if "." in function else ""
        if parts[0] == "self" and cls and len(parts) == 2:
            return self.method(module, cls, parts[1])
        if parts[0] in {"self", "cls", "super"}:
            return None
        bound = {**self.bound.get(module, {}), **local}
        if len(parts) == 1:
            name = parts[0]
            if name in own and name != function:
                return Target(module, name, f"{name}()")
            if name in self.classes.get(module, {}):
                return Target(module, f"{name}.__init__", f"{name}()")
            if name in bound:
                return self._named(bound[name])
            return None
        if parts[0] in self.classes.get(module, {}) and chain in own:
            return Target(module, chain, f"{chain}()")
        if parts[0] in bound:
            return self._named(".".join([bound[parts[0]], *parts[1:]]))
        return None


def _walk(index: CallIndex, module: str, function: str, components: Mapping[str, str]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    seen_calls: set[tuple[str, str, str]] = set()
    visited: set[tuple[str, str]] = set()

    def visit(current: str, name: str, depth: int, inline: int) -> None:
        if len(steps) >= MAX_STEPS or (current, name) in visited:
            return
        visited.add((current, name))
        body = index.bodies.get(current, {}).get(name)
        if body is None:
            return
        imported = index.table.get(current)
        local = index.resolver.bindings(imported, body.imports) if imported is not None and body.imports else {}
        followed = 0
        for chain in body.calls:
            if len(steps) >= MAX_STEPS or followed >= MAX_FANOUT:
                return
            target = index.resolve(current, name, chain, local)
            if target is None:
                continue
            followed += 1
            if target.module == current:
                if inline < MAX_INLINE:
                    visit(current, target.function, depth, inline + 1)
                continue
            key = (current, target.module, target.function)
            if key in seen_calls:
                continue
            seen_calls.add(key)
            steps.append({"from": current, "to": target.module, "call": target.label, "note": "",
                          "caller": f"{current}.{name}" if not name.startswith("<") else current,
                          "callee": f"{target.module}.{target.function}", "depth": depth,
                          "from_component": components.get(current, ""),
                          "to_component": components.get(target.module, "")})
            if depth < MAX_DEPTH:
                visit(target.module, target.function, depth + 1, 0)

    visit(module, function, 1, 0)
    return steps


def build(entrypoints: Sequence[Mapping[str, Any]], table: Mapping[str, Module], facts: Mapping[str, FileFacts],
          resolver: Resolver, components: Mapping[str, str]) -> list[dict[str, Any]]:
    """One sequence per entry point that reaches at least one other module, duplicates dropped, at most
    MAX_SEQUENCES."""
    index = CallIndex(table, facts, resolver)
    found: list[dict[str, Any]] = []
    shapes: set[tuple[tuple[str, str, str], ...]] = set()
    for entry in entrypoints:
        module, function = entry.get("module", ""), entry.get("function", "")
        if not module or not function:
            continue
        steps = _walk(index, module, function, components)
        if not steps:
            continue
        shape = tuple((step["from"], step["to"], step["call"]) for step in steps)
        if shape in shapes:
            continue
        shapes.add(shape)
        found.append({"id": f"seq-{len(found) + 1}", "title": entry.get("name") or entry["id"],
                      "entry": entry["id"], "steps": steps,
                      "participants": list(dict.fromkeys([module, *(step["to"] for step in steps)]))})
        if len(found) >= MAX_SEQUENCES:
            break
    return found
