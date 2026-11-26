"""Every test cited as evidence still exists (detailed-b DOD-6 and DEL-4, aios-spec AIOS-L3, detailed-a DEV-013).

The requirement tables under docs/aios/requirements/ cite tests as ``tests/<file>.py::<Class>::<test>``. After one
citation, ``::name`` continues the same file and class (it may also name another class of that file, as in
"``tests/test_ws_persistence.py::ForgetTests`` and ``::RetentionTests``"), and ``::Class::test`` continues the same
file. A VERIFIED row is only as good as its citations, so this reads every VERIFIED row and looks each citation up by
its syntax tree: the class (or a module-level test function), then the method, inherited from a base class of the same
file included. A renamed or deleted test then fails here instead of leaving a row that points at nothing. The cited
tests are not run.

The tables are written on branch docs/requirements-final; while a tree does not have them the table test says so and is
skipped. The checker itself is tested on rows written here, so it is never only skipped.
"""

from __future__ import annotations

import ast
import re
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "docs" / "aios" / "requirements"

# A full citation (file, then an optional class or function, then an optional method), or a continuation of the one
# before it. A continuation is "::" not preceded by a name or a path, so "contracts.py::Foo" is never one.
CITATION = re.compile(r"(?<![\w/.-])(tests/(?:[\w-]+/)*test_\w+\.py)(?:::(\w+))?(?:::(\w+))?"
                      r"|(?<![\w/.:])::(\w+)(?:::(\w+))?")


@dataclass(frozen=True)
class Citation:
    """One cited test: ``path`` relative to the repository, ``owner`` a class or a module-level function (or empty),
    ``name`` a method (or empty). ``either`` marks a ``::name`` continuation, which may be a method of ``owner`` or
    another class or module-level test function of the file."""

    path: str
    owner: str
    name: str
    either: bool = False

    def __str__(self) -> str:
        return "::".join(part for part in (self.path, self.owner, self.name) if part)


def cells(line: str) -> list[str]:
    return [cell.strip().strip("*").strip() for cell in line.strip().strip("|").split("|")]


def verified_rows(text: str) -> list[tuple[int, str]]:
    """The table rows (line number, text) whose status cell says VERIFIED."""
    return [(number, line) for number, line in enumerate(text.splitlines(), 1)
            if line.lstrip().startswith("|") and "VERIFIED" in cells(line)]


def citations(row: str) -> list[Citation]:
    """The tests one row cites, continuations resolved against the citation before them in the same row."""
    found: list[Citation] = []
    last: Citation | None = None
    for match in CITATION.finditer(row):
        path, owner, name, more, method = match.groups()
        if path is not None:
            last = Citation(path, owner or "", name or "")
        elif last is None:
            continue
        elif method is not None:
            last = Citation(last.path, more, method)
        elif last.owner:
            last = Citation(last.path, last.owner, more, either=True)
        else:
            last = Citation(last.path, more, "")
        found.append(last)
    return found


class Module:
    """What one test file defines: its classes with their methods and base names, and its module-level functions."""

    def __init__(self, source: str) -> None:
        tree = ast.parse(source)
        self.classes: dict[str, tuple[set[str], list[str]]] = {}
        self.functions: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = {item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
                bases = [base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else ""
                         for base in node.bases]
                self.classes[node.name] = (methods, bases)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions.add(node.name)

    def has_method(self, owner: str, name: str, seen: frozenset[str] = frozenset()) -> bool:
        if owner not in self.classes or owner in seen:
            return False
        methods, bases = self.classes[owner]
        return name in methods or any(self.has_method(base, name, seen | {owner}) for base in bases)

    def has(self, citation: Citation) -> bool:
        if not citation.owner:
            return True
        if not citation.name:
            return citation.owner in self.classes or citation.owner in self.functions
        if self.has_method(citation.owner, citation.name):
            return True
        return citation.either and (citation.name in self.classes or citation.name in self.functions)


def missing(cited: list[Citation], root: Path = ROOT) -> list[Citation]:
    """The citations that name no file, class, function or method in ``root``."""
    modules: dict[str, Module | None] = {}
    gone: list[Citation] = []
    for citation in cited:
        if citation.path not in modules:
            path = root / citation.path
            modules[citation.path] = Module(path.read_text(encoding="utf-8")) if path.is_file() else None
        module = modules[citation.path]
        if module is None or not module.has(citation):
            gone.append(citation)
    return gone


def table_citations(path: Path) -> list[tuple[str, Citation]]:
    """Each citation of a VERIFIED row of one table, with where it is (file:line)."""
    text = path.read_text(encoding="utf-8")
    return [(f"{path.relative_to(ROOT)}:{number}", citation)
            for number, row in verified_rows(text) for citation in citations(row)]


SAMPLE = """\
| ID | requirement | status | evidence | gap |
|---|---|---|---|---|
| R-1 | kept | VERIFIED | `tests/test_traceability_refs.py::CheckerTests::test_a_citation_that_names_nothing_is_found`, `::test_rows_that_are_not_verified_are_not_read` | — |
| R-2 | renamed | **VERIFIED** | `tests/test_traceability_refs.py::CheckerTests::test_that_was_renamed`; `::CheckerTests` and `::NoSuchClass::test_x` | — |
| R-3 | gone file | VERIFIED | tests/test_no_such_file.py::Tests::test_x | — |
| R-4 | open | PARTIAL | `tests/test_traceability_refs.py::Proposed::test_not_written_yet` | write it |
| R-5 | inherited and functions | VERIFIED | `tests/test_traceability_refs.py::Child::test_from_the_base`, `tests/test_traceability_refs.py::Base`, `tests/test_traceability_refs.py::helper_named_test`, `::other_helper` | — |
"""


class Base:
    """A base whose method a subclass inherits, named by the checker's own test (not a test case: nothing runs)."""

    def test_from_the_base(self) -> None:
        """Never collected: the class is not a TestCase and its name does not start with Test."""


class Child(Base):
    pass


def helper_named_test() -> None:
    """A module-level function a citation may name."""


def other_helper() -> None:
    """A second module-level function, named by a ``::`` continuation after the first."""


class CheckerTests(unittest.TestCase):
    def test_a_citation_that_names_nothing_is_found(self) -> None:
        cited = [citation for _number, row in verified_rows(SAMPLE) for citation in citations(row)]
        self.assertEqual([str(citation) for citation in missing(cited)], [
            "tests/test_traceability_refs.py::CheckerTests::test_that_was_renamed",
            "tests/test_traceability_refs.py::NoSuchClass::test_x",
            "tests/test_no_such_file.py::Tests::test_x",
        ])
        self.assertEqual(len(cited), 10)

    def test_rows_that_are_not_verified_are_not_read(self) -> None:
        self.assertEqual([number for number, _row in verified_rows(SAMPLE)], [3, 4, 5, 7])

    def test_a_continuation_keeps_the_file_and_the_class(self) -> None:
        row = verified_rows(SAMPLE)[0][1]
        self.assertEqual(citations(row)[1], Citation("tests/test_traceability_refs.py", "CheckerTests",
                                                     "test_rows_that_are_not_verified_are_not_read", either=True))


class CitedTestsTests(unittest.TestCase):
    def test_every_test_cited_by_a_verified_row_exists(self) -> None:
        tables = sorted(TABLES.glob("*.md"))
        if not tables:
            self.skipTest(f"{TABLES.relative_to(ROOT)} is not in this tree (it lands with docs/requirements-final)")
        cited = [pair for table in tables for pair in table_citations(table)]
        self.assertGreater(len(cited), 0, "VERIFIED rows were found but no citation was read: the format changed")
        gone = missing([citation for _where, citation in cited])
        stale = [f"{where}: {citation}" for where, citation in cited if citation in gone]
        self.assertEqual(stale, [], "a VERIFIED row cites a test that does not exist; fix the row or the test")


if __name__ == "__main__":
    unittest.main()
