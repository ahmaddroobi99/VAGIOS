"""Findings of the architecture and reliability review of 2026-11-25 that fit no other test file (batch
review-fixes-reliability). Read only: the sources are parsed and modules imported; nothing is run."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"


def _imports(module: str) -> list[tuple[str, str]]:
    """Every (module, name) ``module``.py imports from voice_os, at any depth (inside a function too)."""
    tree = ast.parse((SRC / f"{module}.py").read_text(encoding="utf-8"))
    found: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("voice_os"):
            found.extend((node.module or "", alias.name) for alias in node.names)
        elif isinstance(node, ast.Import):
            found.extend((alias.name, "") for alias in node.names if alias.name.startswith("voice_os"))
    return found


class FilesAndDevtoolsTests(unittest.TestCase):
    """R6: voice_os.files imported voice_os.devtools inside a function (explain_report) while devtools imported five
    private helpers of files at its top: a dependency in both directions, hidden by the lazy import."""

    def test_files_does_not_import_devtools_at_any_depth(self) -> None:
        # Before this fix: ('voice_os.devtools', 'declared_in'), ('voice_os.devtools', 'declared_tests'), ...
        self.assertEqual([item for item in _imports("files") if "devtools" in item[0] or item[1] == "devtools"], [])

    def test_devtools_uses_only_public_names_of_files(self) -> None:
        names = [name for module, name in _imports("devtools") if module == "voice_os.files"]
        self.assertTrue(names)
        # Before this fix: _confined_file, _dependencies, _inside_file, _safe_text, _safe_text_from_file.
        self.assertEqual([name for name in names if name.startswith("_")], [])

    def test_the_names_other_modules_take_from_devtools_are_still_there(self) -> None:
        from voice_os import devtools, files

        # voice_os.patches and the tests ask devtools for what a project declares; it is read in files now.
        self.assertIs(devtools.declared_tests, files.declared_tests)
        self.assertIs(devtools.TestCommand, files.TestCommand)


if __name__ == "__main__":
    unittest.main()
