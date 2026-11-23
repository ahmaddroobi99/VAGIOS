"""Read-only developer answers, completed (batch developer-answers, 2026-11-22).

- "what changed in the project" also says what the branch's porcelain header holds: commits not pushed, commits behind
  its upstream (as the local remote-tracking ref says: git fetch never runs) or that it has no upstream, and whether
  the branch is merged into the default branch (detailed-a DEV-012, detailed-b AT-N).

git runs for real on scratch repositories made in a temp folder; their "remote" is configuration and a local ref only,
so nothing can reach the network.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.files import load_library

CODE = "code com.microsoft.vscode"
# git subcommands that only read; anything else (fetch, pull, push, commit, ...) must never run for these answers.
READ_ONLY_GIT = {"config", "status", "diff", "remote", "for-each-ref", "branch", "rev-parse"}


def _git(root: Path, *arguments: str) -> str:
    """Set up a scratch repository (the test's own writes, never the code under test's)."""
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           *arguments], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _repository(base: Path) -> Path:
    root = base / "demo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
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


if __name__ == "__main__":
    unittest.main()
