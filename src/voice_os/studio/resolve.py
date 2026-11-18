"""Names in a project: which module a file is, which module an import means, what a name in a module is bound to.

Module names follow Python's own rule: a folder is a package when it holds ``__init__.py``; a file's dotted name is
its package chain plus its stem. A file outside any package is named by its folder, so ``tests/test_x.py`` is
``tests.test_x`` and ``scripts/gate.py`` is ``scripts.gate`` (a leading ``src`` or ``lib`` folder is not part of a
name: ``src/voice_os/runtime.py`` is ``voice_os.runtime``). JavaScript and TypeScript modules are named by their path
without the extension.

An import is resolved against the modules that exist (``from a import b`` is the submodule ``a.b`` when there is one,
else ``a``; ``import a.b.c`` is the longest existing prefix); a relative import climbs ``level - 1`` packages; a
module outside a package also finds its folder's siblings (``import faults`` in ``tests/`` is ``tests.faults``).
What resolves to no module of the project is external.
"""

from __future__ import annotations

import posixpath
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from voice_os.studio.pyfacts import FileFacts, PyFunction, RawImport

SOURCE_ROOTS = frozenset({"src", "lib"})
JS_SUFFIXES = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx")


@dataclass(frozen=True)
class Module:
    """One module: its dotted ``id``, file ``path``, the ``package`` it is in ('' for none), the folder ``base`` it
    is named from (the dotted prefix of a module outside a package: 'tests', 'scripts'; '' otherwise), and whether
    it is a package's ``__init__``."""

    id: str
    path: str
    language: str
    package: str
    base: str
    is_package: bool = False


def module_table(facts: Mapping[str, FileFacts], root_name: str = "") -> dict[str, Module]:
    """Every Python, JavaScript and TypeScript module in ``facts`` (path → facts), by id."""
    paths = sorted(facts)
    packages = {posixpath.dirname(path) for path in paths if PurePosixPath(path).name == "__init__.py"}
    table: dict[str, Module] = {}
    for path in paths:
        info = facts[path]
        if info.language == "python" and path.endswith(".py"):
            module = _python_module(path, packages, root_name)
        elif info.language in {"javascript", "typescript"} and not path.endswith(".d.ts"):
            module = Module(path.rsplit(".", 1)[0], path, info.language, "", posixpath.dirname(path))
        else:
            continue
        if module.id in table or not module.id:
            module = Module(path.replace("/", "."), path, module.language, module.package, module.base,
                            module.is_package)
        table[module.id] = module
    return table


def _python_module(path: str, packages: set[str], root_name: str) -> Module:
    parts = path.split("/")
    folders, stem = parts[:-1], parts[-1][:-3]
    cut = len(folders)
    while cut > 0 and "/".join(folders[:cut]) in packages:
        cut -= 1
    chain = folders[cut:]
    base = folders[:cut]
    if not base and "" in packages and root_name:
        chain = [root_name, *chain]
    if base and base[0] in SOURCE_ROOTS and len(base) == 1:
        base = []
    prefix = ".".join(base)
    is_package = stem == "__init__"
    package = ".".join([*([prefix] if prefix else []), *chain]) if chain else ""
    dotted = ".".join(part for part in (package or prefix, "" if is_package else stem) if part)
    return Module(dotted, path, "python", package, prefix, is_package)


class Resolver:
    """Import resolution and name bindings over one version's module table."""

    def __init__(self, table: Mapping[str, Module]) -> None:
        self.table = table
        self.by_path = {module.path: module for module in table.values()}
        # A module outside any package, by its bare name, when only one has it (scripts put their folder on sys.path).
        loose: dict[str, list[str]] = {}
        for module in table.values():
            if module.language == "python" and not module.package and module.base:
                loose.setdefault(module.id.rsplit(".", 1)[-1], []).append(module.id)
        self.loose = {name: ids[0] for name, ids in loose.items() if len(ids) == 1}

    def _known(self, name: str) -> bool:
        return name in self.table

    def _longest(self, dotted: str) -> str | None:
        parts = dotted.split(".")
        for cut in range(len(parts), 0, -1):
            candidate = ".".join(parts[:cut])
            if candidate in self.table:
                return candidate
        return None

    def _anchor(self, module: Module, raw: RawImport) -> list[str]:
        """The dotted names an import's ``module`` part may mean, most specific first."""
        if raw.level > 0:
            package = module.id if module.is_package else module.package
            parts = package.split(".") if package else []
            if raw.level - 1 > len(parts):
                return []
            parts = parts[: len(parts) - (raw.level - 1)]
            target = ".".join([*parts, *([raw.module] if raw.module else [])])
            return [target] if target else []
        if not raw.module:
            return []
        found = [raw.module]
        if module.base:
            found.append(f"{module.base}.{raw.module}")
        head, _, rest = raw.module.partition(".")
        sibling = self.loose.get(head)
        if sibling is not None and not self._longest(raw.module):
            found.append(f"{sibling}.{rest}" if rest else sibling)
        return found

    def python_targets(self, module: Module, raw: RawImport) -> set[str]:
        """The project modules one import names (never the importing module itself)."""
        found: set[str] = set()
        for anchor in self._anchor(module, raw):
            if raw.names:
                for name in raw.names:
                    full = f"{anchor}.{name}" if anchor else name
                    if full in self.table:
                        found.add(full)
                    elif anchor in self.table:
                        found.add(anchor)
            else:
                hit = self._longest(anchor)
                if hit:
                    found.add(hit)
            if found:
                break
        found.discard(module.id)
        return found

    def js_target(self, module: Module, specifier: str) -> str | None:
        """The project module a relative JavaScript specifier names, or None (a package, or not found)."""
        if not specifier.startswith((".", "/")):
            return None
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(module.path), specifier))
        if joined.startswith(".."):
            return None
        candidates = [joined, *(joined + suffix for suffix in JS_SUFFIXES),
                      *(f"{joined}/index{suffix}" for suffix in JS_SUFFIXES)]
        for candidate in candidates:
            hit = self.by_path.get(candidate)
            if hit is not None and hit.id != module.id:
                return hit.id
        return None

    def bindings(self, module: Module, imports: Iterable[RawImport]) -> dict[str, str]:
        """What each imported name in ``module`` is bound to, as a dotted project name: a module id
        ('voice_os.panel') or a module attribute ('voice_os.panel.run_panel'). Names bound to something outside the
        project are left out."""
        bound: dict[str, str] = {}
        for raw in imports:
            if raw.typing:
                continue
            anchors = self._anchor(module, raw)
            if not raw.names:
                hit = self._longest(raw.module) if raw.module else None
                if raw.alias and hit == raw.module:
                    bound[raw.alias] = raw.module
                elif not raw.alias and hit:
                    top = raw.module.split(".")[0]
                    bound[top] = top
                continue
            for anchor in anchors:
                if not (anchor in self.table or any(f"{anchor}.{name}" in self.table for name in raw.names)):
                    continue
                for name in raw.names:
                    if name == "*":
                        continue
                    key = raw.alias or name
                    bound[key] = f"{anchor}.{name}" if anchor else name
                break
        return bound

    def split(self, dotted: str) -> tuple[str, str] | None:
        """A dotted project name split into (module id, the rest): 'voice_os.panel.run_panel' is ('voice_os.panel',
        'run_panel'); 'voice_os.panel' is ('voice_os.panel', '')."""
        hit = self._longest(dotted)
        if hit is None:
            return None
        return hit, dotted[len(hit) + 1:] if len(dotted) > len(hit) else ""


def external_name(raw: RawImport) -> str:
    """The top-level distribution-ish name of an absolute import that did not resolve inside the project."""
    return raw.module.split(".")[0] if raw.level == 0 and raw.module else ""


def body_imports(function: PyFunction) -> tuple[RawImport, ...]:
    return function.imports
