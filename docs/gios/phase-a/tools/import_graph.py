"""Import graph of the voice_os package, read from source with ``ast`` (nothing is imported or run).

Usage (from the repository root):

    python -I docs/gios/phase-a/tools/import_graph.py [--src src/voice_os] [--tests tests] [--json OUT]

Prints a Markdown report. Each (importer, imported) pair is one edge, put in exactly one class:

- module: an import executed when the importer loads (module body, class body, ``try``, ``if``);
- deferred: an import only inside a function or lambda body (runs when the function is called);
- typing: an import only under ``if TYPE_CHECKING:`` (never runs);
- dynamic: a pack module that ``voice_os.packs`` loads with ``importlib`` from its ``MODULES`` tuple
  (read from the source, not imported).

``from . import x``, ``from .x import y``, ``from voice_os import x`` and ``import voice_os.x`` all resolve to
``x``. Strongly connected components are found with Tarjan's algorithm (Tarjan 1972, "Depth-first search and
linear graph algorithms", SIAM J. Comput. 1(2)), for runtime edge sets of increasing size.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import defaultdict
from pathlib import Path

PKG = "voice_os"
Graph = dict[str, set[str]]


def _targets(node: ast.Import | ast.ImportFrom, modules: set[str]) -> list[str]:
    out: list[str] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            parts = alias.name.split(".")
            if parts[0] == PKG and len(parts) > 1 and parts[1] in modules:
                out.append(parts[1])
        return out
    parts = node.module.split(".") if node.module else []
    if node.level == 0 and (not parts or parts[0] != PKG):
        return out
    rest = parts if node.level >= 1 else parts[1:]
    if rest and rest[0] in modules:
        out.append(rest[0])
    elif not rest:
        out.extend(alias.name for alias in node.names if alias.name in modules)
    return out


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def scan(path: Path, modules: set[str]) -> tuple[set[str], set[str], set[str]]:
    """Return (module-level, deferred-only, typing-only) targets of one file."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    top: set[str] = set()
    deferred: set[str] = set()
    typing: set[str] = set()

    def walk(node: ast.AST, in_func: bool, in_typing: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                found = _targets(child, modules)
                (typing if in_typing else deferred if in_func else top).update(found)
                continue
            func = in_func or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if isinstance(child, ast.If) and _is_type_checking(child.test):
                for stmt in child.body:
                    walk(ast.Module(body=[stmt], type_ignores=[]), func, True)
                for stmt in child.orelse:
                    walk(ast.Module(body=[stmt], type_ignores=[]), func, in_typing)
                continue
            walk(child, func, in_typing)

    walk(tree, False, False)
    deferred -= top
    typing -= top | deferred
    return top, deferred, typing


def dynamic_packs(path: Path, modules: set[str]) -> set[str]:
    """Module names in the string tuple assigned to ``MODULES`` in voice_os/packs.py."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        value: ast.expr | None = None
        name = ""
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name, value = node.target.id, node.value
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name, value = node.targets[0].id, node.value
        if name == "MODULES" and value is not None:
            found = {c.value.split(".")[-1] for c in ast.walk(value)
                     if isinstance(c, ast.Constant) and isinstance(c.value, str)}
            return found & modules
    return set()


def tarjan(graph: Graph) -> list[list[str]]:
    """Strongly connected components with more than one member (or a self-loop), largest first."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on: set[str] = set()
    sccs: list[list[str]] = []
    counter = [0]
    sys.setrecursionlimit(10000)

    def strong(v: str) -> None:
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(graph.get(v, set())):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp: list[str] = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1 or v in graph.get(v, set()):
                sccs.append(sorted(comp))

    for v in sorted(graph):
        if v not in index:
            strong(v)
    return sorted(sccs, key=lambda c: (-len(c), c))


def _union(*graphs: Graph) -> Graph:
    keys = set().union(*graphs)
    return {k: set().union(*(g.get(k, set()) for g in graphs)) for k in keys}


def _sccs(title: str, comps: list[list[str]]) -> None:
    print(f"\n## Strongly connected components, {title}\n")
    if not comps:
        print("None: this graph is acyclic.")
    for comp in comps:
        print(f"- ({len(comp)}) " + ", ".join(comp))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="src/voice_os")
    ap.add_argument("--tests", default="tests")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    src = Path(args.src)
    files = sorted(src.glob("*.py"))
    modules = {p.stem for p in files}
    top: Graph = {}
    lazy: Graph = {}
    typ: Graph = {}
    lines: dict[str, int] = {}
    for p in files:
        t, d, y = scan(p, modules)
        top[p.stem], lazy[p.stem], typ[p.stem] = t - {p.stem}, d - {p.stem}, y - {p.stem}
        with p.open(encoding="utf-8") as fh:
            lines[p.stem] = sum(1 for _ in fh)
    dyn: Graph = {m: set() for m in modules}
    if (src / "packs.py").exists():
        dyn["packs"] = dynamic_packs(src / "packs.py", modules) - top["packs"] - lazy["packs"]
    runtime_static = _union(top, lazy)
    runtime_all = _union(runtime_static, dyn)
    fan_in: Graph = defaultdict(set)
    for m, targets in runtime_all.items():
        for target in targets:
            fan_in[target].add(m)
    tests_of: Graph = defaultdict(set)
    test_files = sorted(Path(args.tests).glob("*.py"))
    for p in test_files:
        tt, td, ty = scan(p, modules)
        for m in tt | td | ty:
            tests_of[m].add(p.name)

    count = {name: sum(len(v) for v in g.values())
             for name, g in (("module", top), ("deferred", lazy), ("typing", typ), ("dynamic", dyn))}
    print(f"# voice_os import graph ({len(modules)} modules, {sum(lines.values())} lines)\n")
    print("Edges: " + ", ".join(f"{v} {k}" for k, v in count.items())
          + f"; {sum(count.values())} total. Test files scanned: {len(test_files)}.\n")
    print("Pack modules loaded dynamically by packs.packs(): " + ", ".join(sorted(dyn["packs"])))
    scc_top = tarjan(top)
    scc_static = tarjan(runtime_static)
    scc_all = tarjan(runtime_all)
    _sccs("module-level imports only", scc_top)
    _sccs("module-level + deferred imports", scc_static)
    _sccs("module-level + deferred + dynamic (packs.MODULES)", scc_all)
    typing_cycles = [c for c in tarjan(_union(top, typ)) if c not in scc_top]
    _sccs("added only by TYPE_CHECKING imports (to module-level)", typing_cycles)

    print("\n## Hubs: top 20 by fan-in (modules importing it, runtime edges)\n")
    print("| module | lines | fan-in | fan-out | test files importing it |")
    print("|---|---:|---:|---:|---:|")
    for m in sorted(modules, key=lambda m: (-len(fan_in[m]), m))[:20]:
        print(f"| {m} | {lines[m]} | {len(fan_in[m])} | {len(runtime_all[m])} | {len(tests_of[m])} |")
    print("\n## Hubs: top 20 by fan-out (module + deferred [+ dynamic])\n")
    print("| module | lines | fan-out | fan-in |")
    print("|---|---:|---|---:|")
    for m in sorted(modules, key=lambda m: (-len(runtime_all[m]), m))[:20]:
        extra = f" + {len(dyn[m])}" if dyn[m] else ""
        print(f"| {m} | {lines[m]} | {len(top[m])} + {len(lazy[m])}{extra} | {len(fan_in[m])} |")
    print("\n## Every module\n")
    print("| module | lines | imports (module level) | imports (deferred only) | typing only | imported by | tests |")
    print("|---|---:|---|---|---|---:|---:|")
    for m in sorted(modules):
        print(f"| {m} | {lines[m]} | {', '.join(sorted(top[m])) or '-'} | "
              f"{', '.join(sorted(lazy[m] | dyn[m])) or '-'}{' (dynamic: packs.MODULES)' if dyn[m] else ''} | "
              f"{', '.join(sorted(typ[m])) or '-'} | {len(fan_in[m])} | {len(tests_of[m])} |")
    untested = sorted(m for m in modules if not tests_of[m])
    print(f"\n## Modules no test file imports directly ({len(untested)})\n")
    print(", ".join(untested) or "none")
    print("\n(Direct import only: a test may still exercise such a module through an importer.)")
    if args.json:
        Path(args.json).write_text(json.dumps({
            "lines": lines,
            "module": {k: sorted(v) for k, v in top.items()},
            "deferred": {k: sorted(v) for k, v in lazy.items()},
            "typing": {k: sorted(v) for k, v in typ.items() if v},
            "dynamic": {k: sorted(v) for k, v in dyn.items() if v},
            "fan_in": {k: sorted(v) for k, v in fan_in.items()},
            "tests_of": {k: sorted(v) for k, v in tests_of.items()},
            "scc_module": scc_top,
            "scc_module_deferred": scc_static,
            "scc_all": scc_all,
        }, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
