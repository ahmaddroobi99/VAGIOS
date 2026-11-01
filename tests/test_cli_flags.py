"""The command line's safety flags reach the actor wherever they are written, and dry runs act on nothing.

Until 2026-11-01 "voice-os --dry-run run …" lost the flag to the run subcommand's own default and acted on the
real desktop. The desktop here is a fake; programs are a stand-in that only records what it was asked to start.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import voice_os.__main__ as cli
from tests.test_dictation import Desk
from voice_os.audit import AuditLog


class FlagTests(unittest.TestCase):
    def test_flags_before_or_after_run_are_kept(self):
        seen: list[dict[str, object]] = []
        original = cli._run
        cli._run = lambda phrase, **flags: seen.append(flags) or 0  # type: ignore[assignment]
        self.addCleanup(setattr, cli, "_run", original)
        for argv in (["--dry-run", "run", "x"], ["run", "--dry-run", "x"], ["--read-only", "run", "x"],
                     ["--profile", "p", "run", "x"], ["run", "x"]):
            cli.main(argv)
        self.assertEqual([(flags["dry_run"], flags["read_only"], flags["profile"]) for flags in seen],
                         [(True, False, None), (True, False, None), (False, True, None), (False, False, "p"),
                          (False, False, None)])


class DryRunTests(unittest.TestCase):
    def test_a_dry_run_of_several_steps_starts_nothing_and_says_so_in_the_log(self):
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        spawned: list[tuple[str, ...]] = []
        audit = AuditLog(Path(tempfile.mkdtemp()) / "audit.jsonl")
        cli.answer_phrase("open firefox and go to github", dry_run=True, desktop=desk, audit=audit,
                          spawn=lambda argv: spawned.append(tuple(argv)))
        self.assertEqual(spawned, [])
        self.assertTrue(audit.records)
        self.assertTrue(all(record.get("dry_run") for record in audit.records if record.get("capability")))
