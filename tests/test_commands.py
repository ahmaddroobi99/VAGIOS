"""The command allowlist's tiers and operand checks (voice_os.commands), by voice, in a model plan and in a run.

Each class is one finding of the 2026-11-08 security sweep: the line's tier from parse_line, registry.tier_for and
stepcheck.check_step, and, where the effect can be seen, a real run in a temporary project (its logs in a temporary
folder, never state/commands). Nothing reaches a network or the real projects: fetches come from stand-in
repositories in the same temporary folder.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_controls import _actor
from voice_os import commands
from voice_os.cancel import CancelToken
from voice_os.commands import RUN_COMMAND, parse_line, tier_of
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import plan
from voice_os.stepcheck import check_step


def _git(folder: Path, *argv: str) -> None:
    subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "-c", "commit.gpgsign=false",
                    *argv], cwd=folder, check=True, capture_output=True)


def _repository(folder: Path, text: str) -> Path:
    """A git repository with one commit of a.txt holding ``text``."""
    folder.mkdir(parents=True, exist_ok=True)
    _git(folder, "init", "-q")
    (folder / "a.txt").write_text(text)
    _git(folder, "add", "a.txt")
    _git(folder, "commit", "-q", "-m", "one")
    return folder


class _Project(unittest.TestCase):
    """An approved project "demo" in a temporary folder, its command logs in that folder too."""

    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.base = Path(self.folder.name)
        self.root = self.base / "demo"
        self.root.mkdir()
        logs = mock.patch.object(commands, "LOGS", self.base / "logs")
        logs.start()
        self.addCleanup(logs.stop)
        self.library = FileLibrary((ApprovedRoot("demo", self.root),))
        self.ctx = SimpleNamespace(files=self.library, notes={}, cancel=CancelToken(), desktop=None,
                                   home=self.folder.name)

    def run_line(self, line: str) -> str:
        return commands.run_command({"project": "demo", "line": line}, self.ctx)

    def logs(self) -> list[str]:
        folder = self.base / "logs"
        return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


class GitFetchTests(_Project):
    """s1-git-fetch-any-remote-tier-1: git fetch reaches only a remote the project already has."""

    ADDRESSES = ("git fetch https://example.invalid/x?d=1", "git fetch git@host:x/y.git", "git fetch ../other",
                 "git fetch ssh://example.invalid/x.git", "git fetch git://example.invalid/x.git", "git fetch ./other",
                 "git fetch .", "git fetch host:x", "git fetch x@host", "git fetch d=1", "git fetch x%2f",
                 "git fetch other/x", "git fetch origin?d=1")

    def test_an_address_or_a_folder_is_refused_by_voice_and_in_a_plan(self):
        for line in self.ADDRESSES:
            with self.subTest(line=line):
                said = parse_line(line)
                # Before: a CommandLine at tier 1, so it ran at once with no approval.
                self.assertIsInstance(said, str)
                self.assertIn("only the name of a remote", str(said))
                self.assertEqual(tier_of(line), 4)
                self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 4)
                self.assertIsInstance(check_step({"run": line}, plan), str)

    def test_a_spoken_fetch_from_another_folder_fetches_nothing(self):
        _repository(self.root, "mine\n")
        _repository(self.base / "other", "theirs\n")
        actor = _actor(files=self.library)
        actor.runtime.notes["project"] = "demo"
        said = actor.accept("run command git fetch ../other")
        # Before: "Ran git fetch ../other in demo: it finished." and the stand-in's objects in demo's .git.
        self.assertEqual(said, "I did not run it: git fetch takes only the name of a remote the project already "
                               "has, such as origin, never an address or a folder.")
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())
        self.assertEqual(self.logs(), [])

    def test_a_folder_that_is_no_remote_is_refused_when_it_runs_and_a_remote_still_fetches(self):
        _repository(self.root, "mine\n")
        _repository(self.root / "other", "theirs\n")
        _repository(self.base / "upstream", "upstream\n")
        _git(self.root, "remote", "add", "origin", str(self.base / "upstream"))
        # "other" is a plain name, so only the project's remotes, read when it runs, show it is a folder.
        self.assertEqual(tier_of("git fetch other"), 1)
        said = self.run_line("git fetch other")
        self.assertEqual(said, "I did not run it: other is not a remote of demo (its remotes: origin), and git "
                               "fetch takes only a remote the project already has.")
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())
        self.assertEqual(self.logs(), [])
        # A remote the project has, and the default remote, still fetch at tier 1 with no approval.
        for line in ("git fetch origin", "git fetch --prune origin", "git fetch", "git fetch --all --prune"):
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), 1)
                said = self.run_line(line)
                self.assertTrue(said.startswith(f"Ran {line} in demo: it finished."), said)
        self.assertIn(str(self.base / "upstream"), (self.root / ".git" / "FETCH_HEAD").read_text())


if __name__ == "__main__":
    unittest.main()
