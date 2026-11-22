"""Static architecture inventory of src/voice_os (WS01): modules, the import graph and its cycles, entry points,
and the call sites that start processes, send signals, open sockets or write files.

    /home/ahmad/Desktop/OS/.venv/bin/python scripts/arch_inventory.py           # writes docs/aios/ARCH_INVENTORY.{json,md}
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/arch_inventory.py --check   # exit 1 when either file is stale
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/arch_inventory.py --groups docs/aios/WS10_PROPOSED_PACKAGES.json

It reads the source with ``ast`` only: it imports nothing from voice_os, runs no code and opens no connection.
Edges are eager (run at import time), lazy (an import inside a function), dynamic (a string constant that names a
module, as voice_os.packs.MODULES and voice_os.console.apps.APPS do for importlib) or typing (under
``if TYPE_CHECKING:``, listed but never an edge of a cycle). Cycles are the strongly connected components (Tarjan
1972, "Depth-first search and linear graph algorithms") of three graphs: eager edges; eager and lazy; eager, lazy and
dynamic. The effect scan
matches call names, so it is static and incomplete: a call through a variable, ``getattr``, or a helper defined in
another module is not seen, and a method match (``.kill()``, ``.write_text()``) can be another object's method.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "voice_os"
EAGER, LAZY, DYNAMIC, TYPING = "eager", "lazy", "dynamic", "typing"
GRAPHS = {"cycles_eager": {EAGER}, "cycles_lazy": {EAGER, LAZY}, "cycles_all": {EAGER, LAZY, DYNAMIC}}
CATEGORIES = ("subprocess", "signal", "network", "file_write")

# Canonical dotted call names per effect category (after the module's import aliases are resolved).
CALLS: dict[str, frozenset[str]] = {
    "subprocess": frozenset({
        "subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_call", "subprocess.check_output",
        "subprocess.getoutput", "subprocess.getstatusoutput", "os.system", "os.popen", "os.execv", "os.execve",
        "os.execvp", "os.execvpe", "os.execl", "os.execlp", "os.spawnv", "os.spawnvp", "os.posix_spawn",
        "os.posix_spawnp", "os.fork", "asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell"}),
    "signal": frozenset({"os.kill", "os.killpg", "signal.pthread_kill", "signal.pidfd_send_signal"}),
    "network": frozenset({
        "socket.socket", "socket.create_connection", "socket.create_server", "urllib.request.urlopen",
        "urllib.request.build_opener", "http.client.HTTPConnection", "http.client.HTTPSConnection",
        "http.server.HTTPServer", "http.server.ThreadingHTTPServer", "socketserver.TCPServer",
        "socketserver.ThreadingTCPServer", "anthropic.Anthropic", "webbrowser.open", "webbrowser.open_new_tab"}),
    "file_write": frozenset({
        "os.replace", "os.rename", "os.remove", "os.unlink", "os.makedirs", "os.mkdir", "os.rmdir", "os.chmod",
        "os.symlink", "os.link", "os.truncate", "os.ftruncate", "os.write", "shutil.move", "shutil.copy",
        "shutil.copy2", "shutil.copyfile", "shutil.copytree", "shutil.rmtree", "tempfile.mkstemp",
        "tempfile.mkdtemp", "tempfile.NamedTemporaryFile", "tempfile.TemporaryDirectory", "sqlite3.connect"}),
}
# Method names matched on any receiver that is not one of these modules ("method" in the output: the receiver's
# type is not known, so a match can be another object's method).
METHODS: dict[str, frozenset[str]] = {
    "signal": frozenset({"send_signal", "terminate", "kill"}),
    "file_write": frozenset({"write_text", "write_bytes", "unlink", "mkdir", "touch", "rmdir", "symlink_to",
                             "hardlink_to", "rename"}),
}
MODULE_RECEIVERS = frozenset({"os", "shutil", "subprocess", "signal", "socket"})
# The repository's own private-file writers (voice_os.paths), matched by their last name.
HELPERS = frozenset({"write_private", "append_private", "open_private", "set_aside", "private_dir"})
OPENERS = frozenset({"open", "io.open", "builtins.open", "os.fdopen"})
WRITE_MODES = frozenset("wax+")
WRITE_FLAGS = frozenset({"O_WRONLY", "O_RDWR", "O_CREAT", "O_APPEND", "O_TRUNC"})
SERVER_BASES = frozenset({"HTTPServer", "ThreadingHTTPServer", "TCPServer", "ThreadingTCPServer"})


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    kind: str
    line: int


@dataclass(frozen=True, order=True)
class Hit:
    category: str
    call: str
    line: int
    how: str


@dataclass
class Module:
    name: str
    path: str
    lines: int
    classes: list[str]
    functions: list[str]
    edges: list[Edge]
    hits: list[Hit]
    main_block: bool
    servers: list[int]
    subcommands: list[tuple[str, int]]
    imported_by: list[str] = field(default_factory=list)


@dataclass
class Cycle:
    modules: list[str]
    edges: list[tuple[str, str, str]]
    mutual_pairs: list[tuple[str, str]]


@dataclass
class Groups:
    edges: dict[tuple[str, str, str], int]
    unassigned: list[str]
    unknown: list[str]
    cycles: dict[str, list[list[str]]]


@dataclass
class Inventory:
    modules: dict[str, Module]
    cycles: dict[str, list[Cycle]]
    console_scripts: dict[str, str]
    groups: Groups | None


def module_name(path: Path, src: Path) -> str:
    parts = list(path.relative_to(src.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _dotted(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = _dotted(node.value)
        return f"{inner}.{node.attr}" if inner else None
    return None


def _is_type_checking(test: ast.expr) -> bool:
    return _dotted(test) in {"TYPE_CHECKING", "typing.TYPE_CHECKING"}


def _writes(node: ast.Call) -> bool:
    """open() with a constant mode that writes, appends, creates or updates."""
    mode: ast.expr | None = node.args[1] if len(node.args) > 1 else None
    for keyword in node.keywords:
        if keyword.arg == "mode":
            mode = keyword.value
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and bool(WRITE_MODES & set(mode.value))


def _write_flags(node: ast.Call) -> bool:
    """os.open() whose flags name a writing flag."""
    if len(node.args) < 2:
        return False
    names = {item.attr if isinstance(item, ast.Attribute) else item.id
             for item in ast.walk(node.args[1]) if isinstance(item, (ast.Attribute, ast.Name))}
    return bool(names & WRITE_FLAGS)


class Scanner:
    """One module's imports (with their kind), import aliases, matched calls and markers."""

    def __init__(self, name: str, is_package: bool, known: set[str]) -> None:
        self.name, self.known = name, known
        self.package = name if is_package else name.rpartition(".")[0]
        self.aliases: dict[str, str] = {}
        self.edges: set[Edge] = set()
        self.hits: set[Hit] = set()
        self.servers: set[int] = set()
        self.subcommands: list[tuple[str, int]] = []
        self.main_block = False

    def _import(self, node: ast.Import | ast.ImportFrom, kind: str) -> None:
        targets: list[str] = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                head = alias.name.split(".")[0]
                self.aliases[alias.asname or head] = alias.name if alias.asname else head
                parts = alias.name.split(".")
                while parts and ".".join(parts) not in self.known:
                    parts.pop()
                if parts:
                    targets.append(".".join(parts))
        else:
            base = node.module or ""
            if node.level:
                anchor = self.package.split(".")[: len(self.package.split(".")) - (node.level - 1)]
                base = ".".join([*anchor, base] if base else anchor)
            for alias in node.names:
                self.aliases[alias.asname or alias.name] = f"{base}.{alias.name}"
            if base == PACKAGE or base.startswith(PACKAGE + "."):
                # A name that is a submodule is an import of that module; any other name is the module's attribute.
                subs = [f"{base}.{alias.name}" for alias in node.names if f"{base}.{alias.name}" in self.known]
                targets = subs + ([base] if len(subs) < len(node.names) and base in self.known else [])
        for target in targets:
            if target != self.name:
                self.edges.add(Edge(self.name, target, kind, node.lineno))

    def _canonical(self, dotted: str) -> str:
        head, _, rest = dotted.partition(".")
        base = self.aliases.get(head, head)
        return f"{base}.{rest}" if rest else base

    def _call(self, node: ast.Call) -> None:
        dotted = _dotted(node.func)
        if dotted is not None:
            name = self._canonical(dotted)
            last = name.rpartition(".")[2]
            for category, names in CALLS.items():
                if name in names:
                    self.hits.add(Hit(category, name, node.lineno, "call"))
            if last in HELPERS:
                self.hits.add(Hit("file_write", name.removeprefix(PACKAGE + "."), node.lineno, "helper"))
            if name in OPENERS and _writes(node):
                self.hits.add(Hit("file_write", f"{name}(write mode)", node.lineno, "call"))
            if name == "os.open" and _write_flags(node):
                self.hits.add(Hit("file_write", "os.open(write flags)", node.lineno, "call"))
            if last in SERVER_BASES:
                self.servers.add(node.lineno)
        if isinstance(node.func, ast.Attribute):
            receiver = _dotted(node.func.value)
            if receiver is None or self._canonical(receiver).split(".")[0] not in MODULE_RECEIVERS:
                for category, names in METHODS.items():
                    if node.func.attr in names:
                        self.hits.add(Hit(category, f".{node.func.attr}()", node.lineno, "method"))
            first = node.args[0] if node.args else None
            if node.func.attr == "add_parser" and isinstance(first, ast.Constant) and isinstance(first.value, str):
                self.subcommands.append((first.value, node.lineno))

    def visit(self, node: ast.AST, kind: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.If) and _is_type_checking(child.test):
                for item in child.body:
                    self.visit(ast.Module(body=[item], type_ignores=[]), TYPING)
                for item in child.orelse:
                    self.visit(ast.Module(body=[item], type_ignores=[]), kind)
                continue
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                self._import(child, kind)
            elif isinstance(child, ast.Call):
                self._call(child)
            elif isinstance(child, ast.Constant) and isinstance(child.value, str) and "." in child.value \
                    and child.value in self.known and child.value != self.name:
                self.edges.add(Edge(self.name, child.value, DYNAMIC, child.lineno))
            elif isinstance(child, ast.If) and isinstance(child.test, ast.Compare) \
                    and _dotted(child.test.left) == "__name__":
                self.main_block = True
            elif isinstance(child, ast.ClassDef) and any(
                    (_dotted(base) or "").rpartition(".")[2] in SERVER_BASES for base in child.bases):
                self.servers.add(child.lineno)
            inner = LAZY if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) \
                and kind == EAGER else kind
            self.visit(child, inner)


def scan(src: Path) -> dict[str, Module]:
    files = sorted(path for path in src.rglob("*.py") if "static" not in path.relative_to(src).parts)
    known = {module_name(path, src) for path in files}
    modules: dict[str, Module] = {}
    for path in files:
        name = module_name(path, src)
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        scanner = Scanner(name, path.name == "__init__.py", known)
        scanner.visit(tree, EAGER)
        modules[name] = Module(
            name=name, path=path.relative_to(src.parents[1]).as_posix(), lines=len(text.splitlines()),
            classes=[node.name for node in tree.body if isinstance(node, ast.ClassDef)],
            functions=[node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))],
            edges=sorted(scanner.edges), hits=sorted(scanner.hits), main_block=scanner.main_block,
            servers=sorted(scanner.servers), subcommands=scanner.subcommands)
    for module in modules.values():
        for edge in module.edges:
            if edge.kind != TYPING and edge.source not in modules[edge.target].imported_by:
                modules[edge.target].imported_by.append(edge.source)
    for module in modules.values():
        module.imported_by.sort()
    return modules


def components(nodes: list[str], graph: dict[str, set[str]]) -> list[list[str]]:
    """Tarjan's strongly connected components, iterative; each sorted, the list largest first."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    found: list[list[str]] = []

    def enter(node: str) -> tuple[str, Iterator[str]]:
        index[node] = low[node] = len(index)
        stack.append(node)
        on_stack.add(node)
        return node, iter(sorted(graph.get(node, ())))

    for start in nodes:
        if start in index:
            continue
        work = [enter(start)]
        while work:
            node, children = work[-1]
            child = next(children, None)
            if child is not None:
                if child not in index:
                    work.append(enter(child))
                elif child in on_stack:
                    low[node] = min(low[node], index[child])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                members: list[str] = []
                while not members or members[-1] != node:
                    members.append(stack.pop())
                    on_stack.discard(members[-1])
                found.append(sorted(members))
    return sorted(found, key=lambda members: (-len(members), members))


def cycles(modules: dict[str, Module], kinds: set[str]) -> list[Cycle]:
    graph: dict[str, set[str]] = {}
    for module in modules.values():
        for edge in module.edges:
            if edge.kind in kinds:
                graph.setdefault(edge.source, set()).add(edge.target)
    result: list[Cycle] = []
    for members in components(sorted(modules), graph):
        if len(members) < 2:
            continue
        inside = set(members)
        internal = sorted({(edge.source, edge.target, edge.kind) for name in members
                           for edge in modules[name].edges if edge.kind in kinds and edge.target in inside})
        pairs = sorted({(min(source, target), max(source, target)) for source, target, _ in internal
                        if source in graph.get(target, set())})
        result.append(Cycle(members, internal, pairs))
    return result


def group_graph(modules: dict[str, Module], groups: dict[str, list[str]]) -> Groups:
    """Group-level import counts by kind, the groups' own cycles, and the modules no group names (or that the
    mapping names but the source does not have)."""
    owner = {module if module.startswith(PACKAGE) else f"{PACKAGE}.{module}": group
             for group, members in groups.items() for module in members}
    counts: dict[tuple[str, str, str], int] = {}
    for module in modules.values():
        for edge in module.edges:
            source, target = owner.get(edge.source), owner.get(edge.target)
            if edge.kind != TYPING and source and target and source != target:
                counts[(source, target, edge.kind)] = counts.get((source, target, edge.kind), 0) + 1
    found: dict[str, list[list[str]]] = {}
    for key, kinds in GRAPHS.items():
        graph: dict[str, set[str]] = {}
        for source, target, kind in counts:
            if kind in kinds:
                graph.setdefault(source, set()).add(target)
        found[key] = [members for members in components(sorted(groups), graph) if len(members) > 1]
    return Groups(counts, sorted(set(modules) - set(owner)), sorted(set(owner) - set(modules)), found)


def inventory(src: Path, groups: dict[str, list[str]] | None) -> Inventory:
    modules = scan(src)
    pyproject = tomllib.loads((src.parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = pyproject.get("project", {}).get("scripts", {})
    return Inventory(modules, {key: cycles(modules, kinds) for key, kinds in GRAPHS.items()},
                     {str(key): str(value) for key, value in scripts.items()},
                     group_graph(modules, groups) if groups is not None else None)


def _count(module: Module, kind: str) -> int:
    return sum(1 for edge in module.edges if edge.kind == kind)


def to_json(inv: Inventory) -> dict[str, object]:
    modules = inv.modules.values()
    data: dict[str, object] = {
        "schema": "voice-os.arch-inventory/1",
        "source": f"src/{PACKAGE}",
        "method": "ast only; nothing imported or run; the effect scan is a static name match and incomplete",
        "totals": {"modules": len(inv.modules), "lines": sum(m.lines for m in modules),
                   **{f"edges_{kind}": sum(_count(m, kind) for m in modules)
                      for kind in (EAGER, LAZY, DYNAMIC, TYPING)},
                   **{key: len(found) for key, found in inv.cycles.items()}},
        "modules": {m.name: {
            "path": m.path, "lines": m.lines, "classes": m.classes, "functions": m.functions,
            "imports": [{"module": e.target, "kind": e.kind, "line": e.line} for e in m.edges],
            "imported_by": m.imported_by,
            "effects": [{"category": h.category, "call": h.call, "line": h.line, "how": h.how} for h in m.hits]}
            for m in modules},
        **{key: [{"size": len(c.modules), "modules": c.modules,
                  "edges": [{"from": s, "to": t, "kind": k} for s, t, k in c.edges],
                  "lazy_edges": sum(1 for *_, k in c.edges if k == LAZY),
                  "mutual_pairs": [list(pair) for pair in c.mutual_pairs]} for c in found]
           for key, found in inv.cycles.items()},
        "entry_points": {
            "console_scripts": inv.console_scripts,
            "cli_subcommands": [{"module": m.name, "name": n, "line": line} for m in modules
                                for n, line in m.subcommands],
            "runnable_modules": sorted(m.name for m in modules if m.main_block),
            "main_functions": sorted(m.name for m in modules if "main" in m.functions),
            "http_servers": [{"module": m.name, "lines": m.servers} for m in modules if m.servers]},
        "effect_modules": {category: sorted(m.name for m in modules if any(h.category == category for h in m.hits))
                           for category in CATEGORIES},
    }
    if inv.groups is not None:
        data["groups"] = {
            "edges": [{"from": s, "to": t, "kind": k, "imports": n} for (s, t, k), n in sorted(inv.groups.edges.items())],
            "unassigned": inv.groups.unassigned, "unknown": inv.groups.unknown,
            **inv.groups.cycles}
    return data


def _short(name: str) -> str:
    return name.removeprefix(PACKAGE + ".")


LABELS = {"cycles_eager": "eager imports only", "cycles_lazy": "eager and lazy imports",
          "cycles_all": "eager, lazy and dynamic imports"}


def markdown(inv: Inventory) -> str:
    modules = inv.modules.values()
    out = ["# Architecture inventory (generated)", "",
           "Generated by `scripts/arch_inventory.py` from `src/voice_os` with `ast` only: nothing was imported or "
           "run. Do not edit by hand; rerun the script (`--check` says whether this file is current). The effect "
           "columns are a static name match and incomplete (the script's docstring says how).", "",
           "| Modules | Lines | Eager | Lazy | Dynamic | TYPE_CHECKING | Cycles, eager | Cycles, + lazy "
           "| Cycles, + dynamic |", "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
           f"| {len(inv.modules)} | {sum(m.lines for m in modules)} | "
           + " | ".join(str(sum(_count(m, kind) for m in modules)) for kind in (EAGER, LAZY, DYNAMIC, TYPING))
           + " | " + " | ".join(str(len(inv.cycles[key])) for key in GRAPHS) + " |", "",
           "Eager, lazy, dynamic and TYPE_CHECKING count import edges (module to module, once per import "
           "statement); a lazy edge is an import inside a function, a dynamic one a string naming a module that "
           "importlib loads.", ""]
    for key in reversed(GRAPHS):
        out += [f"## Import cycles over {LABELS[key]}", "",
                "Each is a strongly connected component of more than one module.", ""]
        if not inv.cycles[key]:
            out += ["None.", ""]
        for number, cycle in enumerate(inv.cycles[key], 1):
            late = {kind: [f"{_short(s)} → {_short(t)}" for s, t, k in cycle.edges if k == kind]
                    for kind in (LAZY, DYNAMIC)}
            out += [f"{number}. **{len(cycle.modules)} modules**, {len(cycle.edges)} internal edges "
                    f"({len(late[LAZY])} lazy, {len(late[DYNAMIC])} dynamic): "
                    f"{', '.join(f'`{_short(m)}`' for m in cycle.modules)}."]
            for kind, edges in late.items():
                if edges and len(edges) <= 15:
                    out.append(f"   {kind.capitalize()} edges: {'; '.join(edges)}.")
            if cycle.mutual_pairs:
                out.append("   Mutual imports: " + "; ".join(f"{_short(a)} ↔ {_short(b)}"
                                                           for a, b in cycle.mutual_pairs) + ".")
            out.append("")
    servers = [m for m in modules if m.servers]
    out += ["## Entry points", "",
            "- Console scripts (pyproject): " + (", ".join(f"`{k}` → `{v}`" for k, v in
                                                          inv.console_scripts.items()) or "none") + ".",
            "- CLI subcommands: " + ", ".join(f"`{n}` ({_short(m.name)}:{line})" for m in modules
                                              for n, line in m.subcommands) + ".",
            "- Runnable with `python -m`: " + ", ".join(f"`{m.name}`" for m in modules if m.main_block) + ".",
            "- HTTP servers (a module that constructs or subclasses a server class): "
            + ", ".join(f"`{_short(m.name)}` (lines {', '.join(map(str, m.servers))})" for m in servers) + ".", "",
            "## Modules", "",
            "Imports counts the internal modules it imports (eager, lazy or dynamic); fan-in the modules that import "
            "it. The last four columns count the call sites the static scan matched: process starts; signals (with "
            "`.kill()`, `.terminate()` and `.send_signal()` on any receiver); network; file writes (with the "
            "`paths` helpers, write-mode `open` and `Path` write methods).", "",
            "| Module | Lines | Classes | Functions | Imports | Fan-in | subprocess | signal | network | file_write |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m in sorted(modules, key=lambda item: item.name):
        counts = [sum(1 for hit in m.hits if hit.category == category) for category in CATEGORIES]
        imports = len({edge.target for edge in m.edges if edge.kind != TYPING})
        out.append(f"| `{_short(m.name)}` | {m.lines} | {len(m.classes)} | {len(m.functions)} | {imports} | "
                   f"{len(m.imported_by)} | " + " | ".join(str(count) if count else "" for count in counts) + " |")
    if inv.groups is not None:
        by_pair: dict[tuple[str, str], dict[str, int]] = {}
        for (source, target, kind), number in inv.groups.edges.items():
            by_pair.setdefault((source, target), {})[kind] = number
        out += ["", "## Proposed package groups (--groups)", "",
                "Unassigned modules: " + (", ".join(f"`{_short(m)}`" for m in inv.groups.unassigned) or "none") + ".",
                ""]
        for key in GRAPHS:
            found = inv.groups.cycles[key]
            out += [f"Group cycles over {LABELS[key]}: " + ("; ".join("{" + ", ".join(c) + "}" for c in found)
                                                            or "none") + ".", ""]
        out += ["| From | To | Eager | Lazy | Dynamic |", "|---|---|---:|---:|---:|"]
        out += [f"| {s} | {t} | " + " | ".join(str(kinds.get(kind, "")) for kind in (EAGER, LAZY, DYNAMIC)) + " |"
                for (s, t), kinds in sorted(by_pair.items())]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--src", type=Path, default=ROOT / "src" / PACKAGE)
    parser.add_argument("--json", type=Path, default=ROOT / "docs" / "aios" / "ARCH_INVENTORY.json")
    parser.add_argument("--md", type=Path, default=ROOT / "docs" / "aios" / "ARCH_INVENTORY.md")
    parser.add_argument("--groups", type=Path, help="a JSON file {group: [module, ...]} (keys starting with _ are "
                        "notes): adds the group-level graph")
    parser.add_argument("--check", action="store_true", help="compare with the files instead; exit 1 when stale")
    args = parser.parse_args(argv)
    groups: dict[str, list[str]] | None = None
    if args.groups is not None:
        loaded: dict[str, list[str]] = json.loads(args.groups.read_text(encoding="utf-8"))
        groups = {key: value for key, value in loaded.items() if not key.startswith("_")}
    inv = inventory(args.src, groups)
    rendered = {args.json: json.dumps(to_json(inv), indent=1, ensure_ascii=False) + "\n", args.md: markdown(inv)}
    if args.check:
        stale = [path for path, text in rendered.items()
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        for path in stale:
            print(f"stale: {path}", file=sys.stderr)
        return 1 if stale else 0
    for path, text in rendered.items():
        path.write_text(text, encoding="utf-8")
    print(f"{len(inv.modules)} modules; cycles: " + ", ".join(f"{LABELS[key]} {len(found)}"
                                                          for key, found in inv.cycles.items())
          + f"; wrote {args.json} and {args.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
