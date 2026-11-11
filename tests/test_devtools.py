"""Running an approved project's declared tests: detection, approval, a real run, and the spoken summary.

The run test starts a real pytest in a scratch project (one passing and one
failing test) with this repository's Python; nothing else is executed.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_controls import _actor
from tests.test_m1 import Desk
from voice_os.devtools import declared_tests, is_runner_file, summarize
from voice_os.files import load_library


def _scratch(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp()) / "demo"
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


class DetectTests(unittest.TestCase):
    def test_only_commands_the_project_declares_and_voice_os_knows(self):
        py = _scratch({"pyproject.toml": "[project]\nname='demo'\n", "tests/test_a.py": ""})
        self.assertEqual(declared_tests(py).argv[1:], ["-m", "pytest", "-q"])
        node = _scratch({"package.json": json.dumps({"scripts": {"test": "jest"}})})
        self.assertEqual(declared_tests(node).argv, ["npm", "test", "--silent"])
        default = _scratch({"package.json": json.dumps({"scripts": {"test": "echo \"Error: no test specified\" && exit 1"}})})
        self.assertIsNone(declared_tests(default))
        self.assertEqual(declared_tests(_scratch({"Cargo.toml": ""})).argv, ["cargo", "test", "--quiet"])
        self.assertEqual(declared_tests(_scratch({"go.mod": ""})).argv, ["go", "test", "./..."])
        self.assertIsNone(declared_tests(_scratch({"Makefile": "test:\n\trm -rf /\n"})))

    def test_runner_files_are_the_ones_test_and_build_commands_run_at_any_depth(self):
        for relative in ("conftest.py", "tests/unit/conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", "tox.ini",
                         "noxfile.py", "setup.py", "setup.cfg", "pyproject.toml", "pkg/pyproject.toml", "package.json",
                         "web/package.json", ".npmrc", "jest.config.js", "vitest.config.mts", "vite.config.ts",
                         "karma.conf.js", "babel.config.json", ".babelrc", ".mocharc.yml", "Makefile", "makefile",
                         "GNUmakefile", "rules.mk", "CMakeLists.txt", "cmake/deps.cmake", "Cargo.toml",
                         "crates/core/Cargo.toml", "build.rs", "crates/core/build.rs", ".cargo/config.toml",
                         ".cargo/config", "rust-toolchain.toml", "rust-toolchain", "go.mod", "go.work"):
            with self.subTest(relative=relative):
                self.assertTrue(is_runner_file(relative))
        for relative in ("app.py", "src/pkg/__init__.py", "tests/test_app.py", "tests/__init__.py", "conftest_helpers.py",
                         "config.toml", "docs/config", "README.md", "package-lock.json", "src/build.py", "main.go",
                         "src/lib.rs", "jest.setup.js", "web/app.config.js", "requirements.txt"):
            with self.subTest(relative=relative):
                self.assertFalse(is_runner_file(relative))

    def test_the_summary_has_counts_and_names_and_withholds_secret_lines(self):
        output = "FAILED tests/test_a.py::test_bad - assert 1 == 2\n=== 1 failed, 3 passed in 0.12s ===\n"
        self.assertEqual(summarize("pytest", output), ("1 failed, 3 passed", ["tests/test_a.py::test_bad"]))
        # This repository's own line, from the headless run of 2026-10-31.
        self.assertEqual(summarize("pytest", "423 passed, 1 warning, 104 subtests passed in 34.65s\n")[0],
                         "423 passed, 1 warning, 104 subtests passed")
        counts, failed = summarize("npm", "  ✕ logs in (5 ms)\n  ✕ token=abc123 leaks\nTests:       2 failed, 9 passed, 11 total\n")
        self.assertEqual(counts, "2 failed, 9 passed, 11 total")
        self.assertEqual(failed, ["logs in (5 ms)", "[withheld]"])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.root = _scratch({
            "pyproject.toml": "[project]\nname='demo'\n",
            "tests/test_demo.py": "def test_good():\n    assert True\n\ndef test_bad():\n    assert 1 == 2\n",
        })
        venv = self.root / ".venv" / "bin"
        venv.mkdir(parents=True)
        (venv / "python").symlink_to(sys.executable)
        roots = self.root.parent / "roots.txt"
        roots.write_text(f"demo\t{self.root}\n", encoding="utf-8")
        self.runs = Path(tempfile.mkdtemp())
        self.actor = _actor(Desk(), files=load_library(roots))

    def test_tests_run_only_after_approve_and_the_failures_are_said(self):
        said = self.actor.accept("run the tests of demo")
        self.assertEqual(said, "Say approve to run the declared tests of demo, which runs its code here.")
        self.assertEqual(list(self.runs.iterdir()), [])
        with patch("voice_os.devtools.RUNS", self.runs):
            said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Tests of demo, "), said)
        self.assertIn("1 failed, 1 passed.", said)
        self.assertIn("Failed: tests/test_demo.py::test_bad.", said)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("run_tests", 2, True))
        self.assertTrue(record["evidence"].startswith("exit 1; 1 failed, 1 passed; log "))
        logs = list(self.runs.iterdir())
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].stat().st_mode & 0o777, 0o600)
        explained = self.actor.accept("which tests failed")
        self.assertIn("Failed: tests/test_demo.py::test_bad.", explained)
        self.assertIn(f"The full output is in {logs[0]}.", explained)

    def test_a_rejected_run_executes_nothing(self):
        self.actor.accept("run the tests of demo")
        self.assertEqual(self.actor.accept("reject"), "Rejected.")
        self.assertEqual(self.actor.accept("which tests failed"), "No tests have run in this session. Say run the tests.")

    def test_an_unapproved_project_is_never_run(self):
        said = self.actor.accept("run the tests of moon base")
        self.assertEqual(said, "moon base is not an approved project. Approved projects are demo.")
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")


if __name__ == "__main__":
    unittest.main()
