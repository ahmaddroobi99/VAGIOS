"""What one file declares, read from its text alone, so the result can be cached by the file's content and path.

Python is parsed with ``ast`` (never imported or run): imports (with their relative level, whether they sit inside a
function, and whether they are under ``if TYPE_CHECKING:``), classes (bases as written, methods, annotated fields),
top-level functions, the module docstring, the ``if __name__ == "__main__":`` block, and for every function, method
and main block the calls it makes as dotted chains (``run_panel``, ``self.speak``, ``speech.say``) in source order,
for voice_os.studio.sequences. JavaScript and TypeScript imports (``import … from``, ``export … from``,
``require(…)``, ``import(…)``) are found by regular expression. Manifests (``pyproject.toml``, ``requirements*.txt``,
``package.json``) give the external dependencies and the console scripts.

A file that does not parse is kept with its error and its line count; nothing in it is trusted or executed.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

MAX_CALLS = 80
MAX_FIELDS = 40
DOC_CHARS = 200

LANGUAGES = {
    ".py": "python", ".pyi": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".jsx": "javascript", ".ts": "typescript", ".tsx": "typescript", ".md": "markdown", ".rst": "restructuredtext",
    ".txt": "text", ".json": "json", ".toml": "toml", ".yaml": "yaml", ".yml": "yaml", ".ini": "ini",
    ".cfg": "ini", ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".html": "html", ".htm": "html",
    ".css": "css", ".scss": "css", ".svg": "svg", ".xml": "xml", ".c": "c", ".h": "c", ".cc": "cpp",
    ".cpp": "cpp", ".hpp": "cpp", ".rs": "rust", ".go": "go", ".java": "java", ".kt": "kotlin", ".rb": "ruby",
    ".php": "php", ".cs": "csharp", ".swift": "swift", ".sql": "sql", ".tsv": "tsv", ".csv": "csv",
    ".lua": "lua", ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image", ".ico": "image",
    ".webp": "image", ".pdf": "pdf",
}
SCRIPT_LANGUAGES = frozenset({"javascript", "typescript"})


def language(path: str) -> str:
    """The language of a file by its extension (or its name, for a few well-known ones); "other" when unknown."""
    name = PurePosixPath(path).name
    if name in {"Makefile", "Dockerfile", "Containerfile"}:
        return name.lower()
    return LANGUAGES.get(PurePosixPath(name).suffix.lower(), "other")


@dataclass(frozen=True)
class RawImport:
    """One imported module as written: ``module`` ('' for ``from . import x``), the imported ``names`` (empty for
    ``import m``), the relative ``level``, ``alias`` (for ``import a.b as c``), and whether it is lazy (inside a
    function) or for type checking only."""

    module: str
    names: tuple[str, ...] = ()
    level: int = 0
    alias: str = ""
    lazy: bool = False
    typing: bool = False


@dataclass(frozen=True)
class PyFunction:
    """A function, a method (``Class.method``) or the main block (``<main>``): its calls and its own imports."""

    name: str
    line: int
    calls: tuple[str, ...]
    imports: tuple[RawImport, ...] = ()


@dataclass(frozen=True)
class PyClass:
    name: str
    line: int
    bases: tuple[str, ...]
    methods: tuple[str, ...]
    fields: tuple[str, ...]
    field_types: tuple[str, ...]
    doc: str


@dataclass(frozen=True)
class PyModule:
    doc: str = ""
    imports: tuple[RawImport, ...] = ()
    classes: tuple[PyClass, ...] = ()
    functions: tuple[str, ...] = ()
    bodies: tuple[PyFunction, ...] = ()
    has_main: bool = False
    tests: int = 0
    defs: int = 0
    error: str = ""


@dataclass(frozen=True)
class External:
    name: str
    version: str
    source: str
    dev: bool = False


@dataclass(frozen=True)
class Manifest:
    """What a project manifest declares: external dependencies, console scripts (name → "module:function") and the
    project's own name."""

    externals: tuple[External, ...] = ()
    scripts: tuple[tuple[str, str], ...] = ()
    name: str = ""
    main: str = ""


@dataclass(frozen=True)
class FileFacts:
    language: str
    lines: int
    binary: bool = False
    python: PyModule | None = None
    js_imports: tuple[str, ...] = ()
    manifest: Manifest | None = None
    doc: str = ""
    size: int = 0
    notes: tuple[str, ...] = field(default_factory=tuple)


def file_facts(path: str, data: bytes) -> FileFacts:
    """The facts of the file at ``path`` (relative, '/'-separated) with content ``data``."""
    kind = language(path)
    if b"\0" in data[:8192]:
        return FileFacts(kind, 0, binary=True, size=len(data))
    text = data.decode("utf-8", "replace")
    lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    name = PurePosixPath(path).name
    manifest = _manifest(name, text)
    if kind == "python":
        return FileFacts(kind, lines, python=python_facts(text), manifest=manifest, size=len(data))
    if kind in SCRIPT_LANGUAGES:
        return FileFacts(kind, lines, js_imports=js_imports(text), manifest=manifest, size=len(data))
    doc = _markdown_title(text) if kind == "markdown" else ""
    return FileFacts(kind, lines, manifest=manifest, doc=doc, size=len(data))


# ------------------------------------------------------------------------------------------------------- Python


def first_line(doc: str | None) -> str:
    """The first sentence-ish line of a docstring, at most DOC_CHARS characters."""
    if not doc:
        return ""
    paragraph = doc.strip().split("\n\n", 1)[0]
    line = " ".join(paragraph.split())
    return line if len(line) <= DOC_CHARS else line[: DOC_CHARS - 1] + "…"


def _chain(node: ast.expr) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _is_type_checking(test: ast.expr) -> bool:
    return _chain(test) in {"TYPE_CHECKING", "typing.TYPE_CHECKING"}


def _is_main_guard(test: ast.expr) -> bool:
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
        return False
    sides = [test.left, test.comparators[0]]
    names = [side for side in sides if isinstance(side, ast.Name) and side.id == "__name__"]
    texts = [side for side in sides if isinstance(side, ast.Constant) and side.value == "__main__"]
    return bool(names and texts)


def _imports_of(node: ast.Import | ast.ImportFrom, lazy: bool, typing: bool) -> list[RawImport]:
    if isinstance(node, ast.Import):
        return [RawImport(alias.name, (), 0, alias.asname or "", lazy, typing) for alias in node.names]
    names = tuple(alias.name for alias in node.names)
    aliases = [RawImport(node.module or "", names, node.level, "", lazy, typing)]
    # "from a import b as c" binds c: keep the binding so calls through c resolve.
    for alias in node.names:
        if alias.asname:
            aliases.append(RawImport(node.module or "", (alias.name,), node.level, alias.asname, lazy, typing))
    return aliases


def _body_facts(name: str, line: int, nodes: list[ast.stmt]) -> PyFunction:
    calls: list[tuple[int, int, str]] = []
    imports: list[RawImport] = []
    for statement in nodes:
        for node in ast.walk(statement):
            if isinstance(node, ast.Call):
                chain = _chain(node.func)
                if chain:
                    calls.append((node.lineno, node.col_offset, chain))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                imports.extend(_imports_of(node, True, False))
    seen: set[str] = set()
    ordered: list[str] = []
    for _, _, chain in sorted(calls):
        if chain not in seen:
            seen.add(chain)
            ordered.append(chain)
        if len(ordered) >= MAX_CALLS:
            break
    return PyFunction(name, line, tuple(ordered), tuple(imports))


def _annotation_names(node: ast.expr | None) -> list[str]:
    if node is None:
        return []
    found: list[str] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            found.append(child.id)
        elif isinstance(child, ast.Attribute):
            found.append(child.attr)
        elif isinstance(child, ast.Constant) and isinstance(child.value, str):
            found.extend(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", child.value))
    return found


def _class_facts(node: ast.ClassDef) -> tuple[PyClass, list[PyFunction]]:
    methods: list[str] = []
    fields: list[str] = []
    types: list[str] = []
    bodies: list[PyFunction] = []
    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(item.name)
            bodies.append(_body_facts(f"{node.name}.{item.name}", item.lineno, item.body))
            if item.name == "__init__":
                for child in ast.walk(item):
                    targets: list[ast.expr] = []
                    if isinstance(child, ast.Assign):
                        targets = list(child.targets)
                    elif isinstance(child, ast.AnnAssign):
                        targets = [child.target]
                        types.extend(_annotation_names(child.annotation))
                    for target in targets:
                        if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                                and target.value.id == "self" and target.attr not in fields):
                            fields.append(target.attr)
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            if item.target.id not in fields:
                fields.append(item.target.id)
            types.extend(_annotation_names(item.annotation))
    bases = tuple(ast.unparse(base) for base in node.bases)
    unique_types = tuple(dict.fromkeys(name for name in types if name[:1].isupper()))
    found = PyClass(node.name, node.lineno, bases, tuple(methods), tuple(fields[:MAX_FIELDS]), unique_types,
                    first_line(ast.get_docstring(node)))
    return found, bodies


class _ImportVisitor(ast.NodeVisitor):
    """Every import in the module, marked lazy inside a function and typing-only under ``if TYPE_CHECKING:``."""

    def __init__(self) -> None:
        self.found: list[RawImport] = []
        self._lazy = 0
        self._typing = 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._lazy += 1
        self.generic_visit(node)
        self._lazy -= 1

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._lazy += 1
        self.generic_visit(node)
        self._lazy -= 1

    def visit_If(self, node: ast.If) -> None:
        if _is_type_checking(node.test):
            self._typing += 1
            for statement in node.body:
                self.visit(statement)
            self._typing -= 1
            for statement in node.orelse:
                self.visit(statement)
            return
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        self.found.extend(_imports_of(node, self._lazy > 0, self._typing > 0))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self.found.extend(_imports_of(node, self._lazy > 0, self._typing > 0))


def python_facts(text: str) -> PyModule:
    """The facts of one Python module's source text."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return PyModule(error=f"{type(error).__name__}: {first_line(str(error))}")
    visitor = _ImportVisitor()
    try:
        visitor.visit(tree)
    except RecursionError:
        return PyModule(error="RecursionError: nested too deeply")
    classes: list[PyClass] = []
    functions: list[str] = []
    bodies: list[PyFunction] = []
    has_main = False
    loose: list[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
            bodies.append(_body_facts(node.name, node.lineno, node.body))
        elif isinstance(node, ast.ClassDef):
            found, methods = _class_facts(node)
            classes.append(found)
            bodies.extend(methods)
        elif isinstance(node, ast.If) and _is_main_guard(node.test):
            has_main = True
            bodies.append(_body_facts("<main>", node.lineno, node.body))
        elif isinstance(node, ast.Expr):
            loose.append(node)
    if not has_main and loose:
        bodies.append(_body_facts("<module>", loose[0].lineno, loose))
    defs = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    tests = sum(1 for node in defs if node.name.startswith("test"))
    return PyModule(first_line(ast.get_docstring(tree)), tuple(visitor.found), tuple(classes), tuple(functions),
                    tuple(bodies), has_main, tests, len(defs))


# --------------------------------------------------------------------------------------------------- JavaScript

_JS_IMPORT = re.compile(
    r"""(?:\bimport\s+(?:[\w*{}\s,$]{0,400}?\s+from\s+)?|\bexport\s+[\w*{}\s,$]{0,400}?\s+from\s+"""
    r"""|\brequire\s*\(\s*|\bimport\s*\(\s*)["']([^"'\n]{1,300})["']""")


def js_imports(text: str) -> tuple[str, ...]:
    """The module specifiers a JavaScript or TypeScript file imports, in order, each once."""
    return tuple(dict.fromkeys(match.group(1) for match in _JS_IMPORT.finditer(text)))


# ---------------------------------------------------------------------------------------------------- manifests

_REQUIREMENT = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*([^;#]*)")


def _requirement(text: str, source: str, dev: bool = False) -> External | None:
    match = _REQUIREMENT.match(text)
    if match is None:
        return None
    spec = match.group(2).strip()
    version = spec[2:].strip() if spec.startswith("==") else spec
    return External(match.group(1), version, source, dev)


def _manifest(name: str, text: str) -> Manifest | None:
    try:
        if name == "pyproject.toml":
            return _pyproject(tomllib.loads(text))
        if name.startswith("requirements") and name.endswith(".txt"):
            found = [_requirement(line, name, "dev" in name) for line in text.splitlines()
                     if line.strip() and not line.lstrip().startswith(("#", "-"))]
            return Manifest(tuple(item for item in found if item is not None))
        if name == "package.json":
            loaded = json.loads(text)
            return _package_json(loaded) if isinstance(loaded, dict) else None
    except (tomllib.TOMLDecodeError, ValueError, RecursionError):
        return None
    return None


def _strings(value: Any) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _pyproject(data: dict[str, Any]) -> Manifest:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    assert isinstance(project, dict)
    found: list[External] = []
    for line in _strings(project.get("dependencies")):
        item = _requirement(line, "pyproject.toml")
        if item:
            found.append(item)
    optional = project.get("optional-dependencies")
    if isinstance(optional, dict):
        for lines in optional.values():
            for line in _strings(lines):
                item = _requirement(line, "pyproject.toml", True)
                if item:
                    found.append(item)
    tool = data.get("tool")
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    if isinstance(poetry, dict) and isinstance(poetry.get("dependencies"), dict):
        for name, spec in poetry["dependencies"].items():
            if isinstance(name, str) and name.lower() != "python":
                found.append(External(name, spec if isinstance(spec, str) else "", "pyproject.toml"))
    scripts = project.get("scripts")
    pairs = tuple(sorted((str(key), str(value)) for key, value in scripts.items()
                         if isinstance(value, str))) if isinstance(scripts, dict) else ()
    name = project.get("name")
    return Manifest(tuple(found), pairs, name if isinstance(name, str) else "")


def _package_json(data: dict[str, Any]) -> Manifest:
    found: list[External] = []
    for key, dev in (("dependencies", False), ("devDependencies", True)):
        table = data.get(key)
        if isinstance(table, dict):
            found.extend(External(str(name), str(spec), "package.json", dev) for name, spec in table.items())
    bins = data.get("bin")
    name = data.get("name") if isinstance(data.get("name"), str) else ""
    assert isinstance(name, str)
    scripts: tuple[tuple[str, str], ...] = ()
    if isinstance(bins, str):
        scripts = ((name or "bin", bins),)
    elif isinstance(bins, dict):
        scripts = tuple(sorted((str(key), str(value)) for key, value in bins.items() if isinstance(value, str)))
    main = data.get("main")
    return Manifest(tuple(found), scripts, name, main if isinstance(main, str) else "")


def _markdown_title(text: str) -> str:
    for line in text.splitlines()[:40]:
        if line.startswith("# "):
            return first_line(line[2:])
    return ""
