"""Read-only developer answers, completed (batch developer-answers, 2026-11-22).

- "what changed in the project" also says what the branch's porcelain header holds: commits not pushed, commits behind
  its upstream (as the local remote-tracking ref says: git fetch never runs) or that it has no upstream, and whether
  the branch is merged into the default branch (detailed-a DEV-012, detailed-b AT-N).
- "explain this project" names the project's declared test command and its framework markers (base SPEC-10.4).
- "apply the change" says its remaining risks, and the patch history keeps them (base SPEC-10.9).
- A proposed change names its project and folder (next-steps SR-10, naming part; the apply question's words are made
  in voice_os/controls.py, outside this batch, and are left as they are).

git runs for real on scratch repositories made in a temp folder; their "remote" is configuration and a local ref only,
so nothing can reach the network. The model is a stand-in; the project's one test runs with this repository's Python.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.gateways import memory_gateway
from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.assistant import Answer
from voice_os.cancel import Cancelled, CancelToken
from voice_os.files import ApprovedRoot, FileLibrary, load_library
from voice_os.runtime import Runtime

CODE = "code com.microsoft.vscode"
# git subcommands that only read; anything else (fetch, pull, push, commit, ...) must never run for these answers.
READ_ONLY_GIT = {"config", "status", "diff", "remote", "for-each-ref", "branch", "rev-parse"}


# The scratch repositories are set up without the person's or the system's git configuration: a commit.gpgsign or
# a hook there broke or changed the setup (the review of 2026-11-25, R10).
_GIT_ALONE = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _git(root: Path, *arguments: str) -> str:
    """Set up a scratch repository (the test's own writes, never the code under test's)."""
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           *arguments], check=True, capture_output=True, text=True, env={**os.environ, **_GIT_ALONE})
    return done.stdout.strip()


def _repository(base: Path) -> Path:
    root = base / "demo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True, env={**os.environ, **_GIT_ALONE})
    (root / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(root, "add", "app.py")
    _git(root, "commit", "-q", "-m", "first")
    return root


def _commit(root: Path, name: str) -> str:
    (root / name).write_text(f"{name}\n", encoding="utf-8")
    _git(root, "add", name)
    _git(root, "commit", "-q", "-m", name)
    return _git(root, "rev-parse", "HEAD")


def _ask_changes(base: Path, root: Path) -> tuple[str, list[list[str]]]:
    """'what changed in the project' with ``root`` in VS Code; the answer and every git command line run."""
    roots = base / "roots.txt"
    roots.write_text(f"demo\t{root}\n", encoding="utf-8")
    desk = Desk()
    desk.add("voice-os voice-os", "Voice OS")
    wid = desk.add(f"{CODE}", "app.py - demo - Visual Studio Code")
    desk.order = [wid, desk.order[0]]
    actor = _actor(desk, files=load_library(roots))
    real = subprocess.run
    seen: list[list[str]] = []

    def recording(argv, *args, **kwargs):
        if isinstance(argv, list) and argv and argv[0] == "git":
            seen.append([str(part) for part in argv])
        return real(argv, *args, **kwargs)

    index = root / ".git" / "index"
    before = os.stat(index).st_mtime_ns
    with mock.patch("subprocess.run", side_effect=recording):
        said = actor.accept("what changed in the project")
    assert os.stat(index).st_mtime_ns == before, "git wrote the index"
    record = actor.runtime.audit.records[-1]
    assert (record["capability"], record["tier"], record["verified"]) == ("project_changes", 0, True), record
    return said, seen


def _subcommand(argv: list[str]) -> tuple[str, list[str]]:
    """The git subcommand of a recorded command line and what follows it (after -C <root> and global options)."""
    rest = argv[1:]
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in {"-C", "-c"} else rest[1:]
    return (rest[0], rest[1:]) if rest else ("", [])


class GitStatusTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.root = _repository(self.base)

    def assert_read_only(self, seen: list[list[str]]) -> None:
        self.assertTrue(seen)
        for argv in seen:
            command, rest = _subcommand(argv)
            self.assertIn(command, READ_ONLY_GIT, argv)
            if command == "branch":
                self.assertIn("--list", rest, argv)
            if command == "remote":
                self.assertEqual(rest, [], argv)

    def test_ahead_and_behind_are_said(self):
        # origin/main holds a commit main lacks, and main holds two origin/main lacks: no fetch, the local ref only.
        _git(self.root, "checkout", "-q", "-b", "elsewhere")
        theirs = _commit(self.root, "theirs.txt")
        _git(self.root, "checkout", "-q", "main")
        _git(self.root, "branch", "-q", "-D", "elsewhere")
        _commit(self.root, "one.txt")
        _commit(self.root, "two.txt")
        _git(self.root, "remote", "add", "origin", str(self.base / "no-such-remote"))
        _git(self.root, "update-ref", "refs/remotes/origin/main", theirs)
        _git(self.root, "config", "branch.main.remote", "origin")
        _git(self.root, "config", "branch.main.merge", "refs/heads/main")
        said, seen = _ask_changes(self.base, self.root)
        self.assertEqual(said, "In demo. On branch main: nothing has changed since the last commit. "
                               "2 commits not pushed to origin/main and 1 behind it, as of the last fetch.")
        self.assert_read_only(seen)

    def test_the_porcelain_header_alone(self):
        from voice_os.codehelp import upstream_line

        cases = {
            ("## main...origin/main [ahead 1]", True): "1 commit not pushed to origin/main, as of the last fetch.",
            ("## main...origin/main [behind 3]", True): "3 commits behind origin/main, as of the last fetch.",
            ("## main...origin/main [ahead 2, behind 1]", True):
                "2 commits not pushed to origin/main and 1 behind it, as of the last fetch.",
            ("## main...origin/main", True): "Up to date with origin/main, as of the last fetch.",
            ("## feat/x...upstream/feat/x [gone]", True):
                "The upstream of feat/x, upstream/feat/x, is gone, so I cannot say whether it is pushed.",
            ("## main", True): "main has no upstream, so I cannot say whether it is pushed.",
            # No remote at all: nothing is said yet (the exact answer pinned by tests/test_codehelp.py is kept).
            ("## main", False): "",
            ("## HEAD (no branch)", True): "",
            ("## No commits yet on main", True): "",
        }
        for (header, remote), expected in cases.items():
            with self.subTest(header=header):
                self.assertEqual(upstream_line(header + "\n M app.py\n", remote), expected)

    def test_no_upstream_is_said(self):
        # A remote is configured (configuration only: nothing is ever fetched from it), and main does not track it.
        _git(self.root, "remote", "add", "origin", str(self.base / "no-such-remote"))
        (self.root / "app.py").write_text("x = 2\n", encoding="utf-8")
        said, seen = _ask_changes(self.base, self.root)
        self.assertEqual(said, "In demo. On branch main: 1 file changed. app.py modified, 1 added and 1 removed. "
                               "main has no upstream, so I cannot say whether it is pushed.")
        self.assert_read_only(seen)

    def test_a_merged_branch_is_said_merged(self):
        _git(self.root, "checkout", "-q", "-b", "feat")
        _commit(self.root, "feature.txt")
        _git(self.root, "checkout", "-q", "main")
        _git(self.root, "merge", "-q", "--ff-only", "feat")
        _git(self.root, "checkout", "-q", "feat")
        said, seen = _ask_changes(self.base, self.root)
        self.assertEqual(said, "In demo. On branch feat: nothing has changed since the last commit. "
                               "feat is merged into main.")
        self.assert_read_only(seen)
        _commit(self.root, "more.txt")
        said, _seen = _ask_changes(self.base, self.root)
        self.assertEqual(said, "In demo. On branch feat: nothing has changed since the last commit. "
                               "feat is not merged into main.")

    def test_the_remote_default_branch_is_preferred_when_known(self):
        # origin/HEAD names origin/main (as a clone has it); feat is in main locally but not in origin/main.
        first = _git(self.root, "rev-parse", "HEAD")
        _git(self.root, "remote", "add", "origin", str(self.base / "no-such-remote"))
        _git(self.root, "update-ref", "refs/remotes/origin/main", first)
        _git(self.root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        _git(self.root, "checkout", "-q", "-b", "feat")
        _commit(self.root, "feature.txt")
        _git(self.root, "checkout", "-q", "main")
        _git(self.root, "merge", "-q", "--ff-only", "feat")
        _git(self.root, "checkout", "-q", "feat")
        said, seen = _ask_changes(self.base, self.root)
        self.assertEqual(said, "In demo. On branch feat: nothing has changed since the last commit. "
                               "feat has no upstream, so I cannot say whether it is pushed. "
                               "feat is not merged into origin/main.")
        self.assert_read_only(seen)

    def test_the_new_reads_run_no_command_the_repository_config_names(self):
        # The repository of tests/test_codehelp.py whose config names a command for fsmonitor, filters, diffs and
        # hooks: the remote listing, the default-branch read and the merged listing leave no marker either.
        from tests.test_codehelp import hostile_repository

        base = Path(tempfile.mkdtemp())
        root, marks = hostile_repository(base)
        quiet = ["-c", "core.hooksPath=/dev/null"]
        _git(root, *quiet, "branch", "feat")
        _git(root, *quiet, "symbolic-ref", "HEAD", "refs/heads/feat")
        _git(root, "config", "remote.origin.url", str(base / "no-such-remote"))
        _git(root, "config", "pager.branch", f"touch {marks / 'pager'}; cat")
        said, seen = _ask_changes(base, root)
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])
        self.assertTrue(said.endswith("feat has no upstream, so I cannot say whether it is pushed. "
                                      "feat is merged into main."), said)
        self.assert_read_only(seen)

    def test_a_column_setting_does_not_hide_a_merged_branch(self):
        # column.ui=always would print the merged branches on one line; the read asks for one per line.
        _git(self.root, "config", "column.ui", "always")
        _git(self.root, "branch", "other")
        _git(self.root, "checkout", "-q", "-b", "feat")
        said, _seen = _ask_changes(self.base, self.root)
        self.assertTrue(said.endswith("feat is merged into main."), said)


def _library(root: Path) -> FileLibrary:
    return FileLibrary((ApprovedRoot(root.name, root.resolve()),))


class ExplainProjectTests(unittest.TestCase):
    def test_the_test_command_and_framework_are_named(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "shop"
            (root / "src" / "shop").mkdir(parents=True)
            (root / "tests").mkdir()
            (root / "README.md").write_text("# Shop\n\nbody-canary\n", encoding="utf-8")
            (root / "requirements.txt").write_text("Django>=4.2\nrequests\n", encoding="utf-8")
            (root / "pyproject.toml").write_text('[project]\nname = "shop"\n\n[tool.pytest.ini_options]\naddopts = "-q"\n',
                                                 encoding="utf-8")
            (root / "src" / "shop" / "__main__.py").write_text('"""Shop entry."""\n', encoding="utf-8")
            (root / "tests" / "test_shop.py").write_text("def test_it():\n    assert True\n", encoding="utf-8")
            (root / ".venv" / "bin").mkdir(parents=True)
            (root / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
            runtime = Runtime(object(), CancelToken(), files=_library(root), gateway=memory_gateway())
            said = runtime.command("explain this project")
            self.assertEqual(
                said,
                "Shop is a Python project. "
                "Entry point src/shop/__main__.py. "
                "Tests are in tests. "
                "The test command is python -m pytest. "
                "Frameworks: Django, pytest. "
                "Dependencies: Django, requests. "
                "Evidence: README.md, src/shop/__main__.py, tests, requirements.txt, pyproject.toml.",
            )
            # The command is said as typed, never with the project's own interpreter path.
            self.assertNotIn(name, said)
            self.assertNotIn("body-canary", said)
            record = runtime.audit.records[-1]
            self.assertEqual((record["capability"], record["tier"], record["verified"]), ("explain_project", 0, True))

    def test_a_javascript_project_names_npm_test_and_its_frameworks(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "web"
            root.mkdir()
            (root / "README.md").write_text("# Web\n", encoding="utf-8")
            (root / "package.json").write_text(json.dumps({
                "scripts": {"test": "jest"}, "dependencies": {"react": "^18.0.0", "left-pad": "1"},
                "devDependencies": {"jest": "^29.0.0"}}), encoding="utf-8")
            runtime = Runtime(object(), CancelToken(), files=_library(root), gateway=memory_gateway())
            said = runtime.command("explain this project")
            self.assertIn(" The test command is npm test. Frameworks: React, Jest. ", said)
            self.assertTrue(said.endswith("Evidence: README.md, package.json."), said)
            self.assertNotIn("left-pad", said)

    def test_a_manifest_that_is_not_readable_names_nothing(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "odd"
            root.mkdir()
            (root / "package.json").write_text("{not json", encoding="utf-8")
            runtime = Runtime(object(), CancelToken(), files=_library(root), gateway=memory_gateway())
            said = runtime.command("explain this project")
            self.assertNotIn("Frameworks", said)
            self.assertNotIn("test command", said)


ORIGINAL = "def total(values):\n    return sum(values)\n"
NEW = 'def total(values):\n    """Add the values."""\n    return sum(values)\n'
BROKEN = "def total(values):\n    return 0\n"
OTHER = "def name():\n    return 'demo'\n"
OTHER_NEW = 'def name():\n    """The name."""\n    return \'demo\'\n'


def _fenced(text: str) -> str:
    return f"Here it is:\n```python\n{text}```\n"


class _PatchProject(unittest.TestCase):
    """A scratch project as tests/test_patches.py makes it, with a second module no test imports."""

    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.root = base / "demo"
        (self.root / "tests").mkdir(parents=True)
        (self.root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
        (self.root / "app.py").write_text(ORIGINAL, encoding="utf-8")
        (self.root / "other.py").write_text(OTHER, encoding="utf-8")
        (self.root / "tests" / "test_app.py").write_text(
            "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n"
            "from app import total\n\ndef test_total():\n    assert total([1, 2]) == 3\n", encoding="utf-8")
        (self.root / ".venv" / "bin").mkdir(parents=True)
        (self.root / ".venv" / "bin" / "python").symlink_to(sys.executable)
        roots = base / "roots.txt"
        roots.write_text(f"demo\t{self.root}\n", encoding="utf-8")
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        self.wid = self.desk.add(CODE, "app.py - demo - Visual Studio Code")
        self.desk.order = [self.wid, self.desk.order[0]]
        self.model = FakeAssistant(answer=Answer(text=_fenced(NEW), model="stub", stop_reason="end_turn"))
        self.patches = Path(tempfile.mkdtemp())
        self.runs = Path(tempfile.mkdtemp())
        for target, folder in (("voice_os.patches.PATCHES", self.patches), ("voice_os.devtools.RUNS", self.runs)):
            patcher = mock.patch(target, folder)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.actor = _actor(self.desk, files=load_library(roots), local_model=self.model)

    def history(self) -> list[dict]:
        lines = (self.patches / "history.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]


class ApplyRiskTests(_PatchProject):
    def test_the_apply_reply_names_failed_tests_and_untested_files(self):
        # A change that breaks the one test: the failing test is named as a remaining risk.
        self.model.answer = Answer(text=_fenced(BROKEN), model="stub", stop_reason="end_turn")
        self.assertTrue(self.actor.accept("propose a change to make total return zero").startswith("Proposed change"))
        self.assertTrue(self.actor.accept("apply the change").startswith("Say approve"))
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Applied the change to app.py"), said)
        self.assertIn("Remaining risks: 1 test fails: tests/test_app.py::test_total.", said)
        self.assertTrue(said.endswith("Say undo the change to put the file back."), said)
        # The history keeps its steps; the risks ride on the "tested" line.
        self.assertEqual([line["event"] for line in self.history()], ["proposed", "applied", "tested"])
        tested = [line for line in self.history() if line["event"] == "tested"]
        self.assertEqual(tested[0]["failed_tests"], ["tests/test_app.py::test_total"])
        self.assertEqual(tested[0]["untested_files"], [])
        self.assertEqual(tested[0]["risks"], "Remaining risks: 1 test fails: tests/test_app.py::test_total.")
        self.assertEqual(self.actor.accept("undo the change"), "Say approve to put the changed file back as it was before the change.")
        self.actor.accept("approve")
        # A change to a module no test imports: the tests pass, and that file is named as untested.
        self.desk.windows[self.wid]["title"] = "other.py - demo - Visual Studio Code"
        self.model.answer = Answer(text=_fenced(OTHER_NEW), model="stub", stop_reason="end_turn")
        self.assertTrue(self.actor.accept("propose a change to add a docstring to name").startswith("Proposed change to other.py"))
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertIn("1 passed", said)
        self.assertIn("Remaining risks: no test imports other.py, so the tests did not check it.", said)
        tested = [line for line in self.history() if line["event"] == "tested"]
        self.assertEqual(tested[-1]["untested_files"], ["other.py"])
        self.assertEqual(tested[-1]["failed_tests"], [])

    def test_a_change_the_tests_cover_and_pass_says_no_risk_was_seen(self):
        self.actor.accept("propose a change to add a docstring to total")
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertIn("1 passed", said)
        self.assertIn("Remaining risks: none the tests show; they passed and import every changed code file.", said)

    def test_a_project_without_tests_says_the_change_is_unchecked(self):
        (self.root / "pyproject.toml").unlink()
        self.actor.accept("propose a change to add a docstring to total")
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertIn("The project declares no tests I know. Remaining risks: no test checked the change.", said)
        risks = [line for line in self.history() if line["event"] == "risks"]
        self.assertEqual(risks[-1]["risks"], "Remaining risks: no test checked the change.")


class UntestedFilesTests(unittest.TestCase):
    def test_each_language_counts_what_its_tests_reach(self):
        from voice_os.devtools import untested_files

        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            files = {
                "src/calc/ops.py": "def add(a, b):\n    return a + b\n",
                "src/calc/fmt.py": "def show(x):\n    return str(x)\n",
                "tests/test_ops.py": "from calc.ops import add\n",
                "web/app.js": "export const a = 1;\n",
                "web/lonely.js": "export const b = 2;\n",
                "web/app.test.js": "import { a } from './app.js';\n",
                "svc/handler.go": "package svc\n",
                "svc/handler_test.go": "package svc\n",
                "cmd/main.go": "package main\n",
                "lib/parse.rs": "pub fn parse() {}\n#[cfg(test)]\nmod tests {}\n",
                "lib/plain.rs": "pub fn plain() {}\n",
                "README.md": "# Demo\n",
                "node_modules/x/test_hidden.py": "import calc.fmt\n",
            }
            for relative, text in files.items():
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                (root / relative).write_text(text, encoding="utf-8")
            changed = sorted(files)
            # Tests in node_modules do not count; a README is not code; a changed test file is not listed.
            self.assertEqual(untested_files(root, changed),
                             ["cmd/main.go", "lib/plain.rs", "src/calc/fmt.py", "web/lonely.js"])

    def _project(self, root: Path, plain: int) -> None:
        """app.py, ``plain`` files that are no tests in a folder read first, and the one test, which imports app."""
        (root / "app.py").write_text("def total(items):\n    return sum(items)\n", encoding="utf-8")
        (root / "assets").mkdir()
        for number in range(plain):
            (root / "assets" / f"note-{number:04}.txt").write_text("x\n", encoding="utf-8")
        (root / "tests").mkdir()
        (root / "tests" / "test_app.py").write_text("from app import total\n", encoding="utf-8")

    def test_the_search_for_tests_ends_after_a_bounded_number_of_files(self):
        from voice_os import devtools

        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            self._project(root, plain=60)
            # Everything fits: the test is found, and app.py is imported by it.
            self.assertEqual(devtools.untested_files(root, ["app.py"]), [])
            looked: list[str] = []
            real = devtools._is_test_file

            def looking(relative: Path) -> bool:
                looked.append(str(relative))
                return real(relative)

            # Before this fix: only test files were counted, so the whole project was walked (63 files looked at).
            with mock.patch.object(devtools, "MAX_FILES_SEEN", 50, create=True), \
                    mock.patch.object(devtools, "_is_test_file", side_effect=looking):
                left = devtools.untested_files(root, ["app.py"])
            # The search ended before tests/: nothing past the bound is looked at, and what the tests reach is
            # under-counted (app.py is named), never invented.
            self.assertEqual(left, ["app.py"])
            self.assertLessEqual(len([name for name in looked if name != "app.py"]), 50)
            self.assertNotIn("tests/test_app.py", looked)

    def test_stop_ends_the_search_for_tests(self):
        from voice_os import devtools

        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            self._project(root, plain=30)
            stopped = CancelToken()
            stopped.cancel()
            # Before this fix: untested_files took no token (TypeError here), and the walk ran to its end after Stop.
            with self.assertRaises(Cancelled):
                devtools.untested_files(root, ["app.py"], stopped)

            class StopsLater:
                """A token that is cancelled when it is looked at the third time."""
                checks = 0

                def check(self) -> None:
                    self.checks += 1
                    if self.checks >= 3:
                        raise Cancelled()

            looked: list[str] = []
            real = devtools._is_test_file

            def looking(relative: Path) -> bool:
                looked.append(str(relative))
                return real(relative)

            token = StopsLater()
            with mock.patch.object(devtools, "_CHECK_EVERY", 10, create=True), \
                    mock.patch.object(devtools, "_is_test_file", side_effect=looking):
                with self.assertRaises(Cancelled):
                    devtools.untested_files(root, ["app.py"], token)
            # Looked at once before the walk and then every 10 files: the third look ends it after 20 files, of 33.
            self.assertLessEqual(len([name for name in looked if name != "app.py"]), 20)

    def test_a_large_test_file_is_read_to_the_limit_not_whole(self):
        from voice_os import files

        with tempfile.TemporaryDirectory() as name:
            big = Path(name) / "test_big.py"
            big.write_text("import app\n" + "# filler line of a very long generated test file\n" * 40_000,
                           encoding="utf-8")
            self.assertGreater(big.stat().st_size, 1_000_000)
            # Before this fix: path.read_bytes()[:64 KiB], the whole file in memory to keep its start.
            with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("the whole file was read")):
                text = files.safe_text_from_file(big)
            self.assertEqual(len(text), 64 * 1024)
            self.assertTrue(text.startswith("import app\n"))


class MachineIndependenceTests(unittest.TestCase):
    """R10 of the review of 2026-11-25: these tests set up real git repositories, and git read the person's own
    configuration for it (~/.gitconfig, /etc/gitconfig): a commit.gpgsign there broke the setup commits."""

    def test_the_scratch_repositories_ignore_the_person_s_git_configuration(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            hostile = base / "gitconfig"
            # Every commit signed by a program that always fails, and another first branch.
            hostile.write_text("[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = false\n[init]\n"
                               "\tdefaultBranch = trunk\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(hostile)}):
                # Before this fix: CalledProcessError, the first commit could not be signed.
                root = _repository(base)
                self.assertEqual(_git(root, "rev-parse", "--abbrev-ref", "HEAD"), "main")
                self.assertEqual(_git(root, "log", "--format=%s"), "first")


class ProposalNamingTests(_PatchProject):
    def test_the_proposal_and_the_apply_question_name_the_project_and_its_folder(self):
        from voice_os.patches import folder_said

        said = self.actor.accept("propose a change to add a docstring to total")
        # The proposal's first words stay as they were; the project and its folder follow the diff's place.
        self.assertTrue(said.startswith("Proposed change to app.py: 1 line added, 0 removed. Nothing is changed yet"), said)
        self.assertIn(f". The file is in the demo project, at {folder_said(self.root.resolve())}. "
                      "Say show the change, apply the change, or discard the change.", said)

    def test_a_folder_under_home_is_said_from_the_home_folder(self):
        from voice_os.patches import folder_said

        self.assertEqual(folder_said(Path.home() / "Projects" / "ClassroomOS"), "~/Projects/ClassroomOS")
        self.assertEqual(folder_said(Path("/srv/code/app")), "/srv/code/app")


if __name__ == "__main__":
    unittest.main()
