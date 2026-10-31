"""What was I doing: the last verified actions from the audit log, after a restart too."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.test_controls import _actor
from tests.test_m1 import Desk
from voice_os.audit import AuditLog
from voice_os.recall import recent_actions, tail_records


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RecallTests(unittest.TestCase):
    def test_newest_first_verified_only_and_repeats_folded(self):
        now = datetime(2026, 10, 31, 9, 0).astimezone()
        records = [
            {"ts": _stamp(now - timedelta(days=1, hours=1)), "goal": "Open YouTube.", "verified": True},
            {"ts": _stamp(now - timedelta(minutes=30)), "goal": "Open ChatGPT.", "verified": True},
            {"ts": _stamp(now - timedelta(minutes=20)), "goal": "Write in ChatGPT.", "verified": False},
            {"ts": _stamp(now - timedelta(minutes=10)), "goal": "Scroll down.", "verified": True},
            {"ts": _stamp(now - timedelta(minutes=9)), "goal": "Scroll down.", "verified": True},
            {"ts": _stamp(now - timedelta(minutes=5)), "goal": "Open GitHub.", "verified": False, "dry_run": True},
        ]
        spoken = recent_actions(records, now)
        self.assertEqual(len(spoken), 3)
        self.assertTrue(spoken[0].endswith("scroll down"))
        self.assertTrue(spoken[1].endswith("open ChatGPT"))
        self.assertTrue(spoken[2].startswith("yesterday at "))

    def test_after_a_restart_the_file_still_answers(self):
        folder = Path(tempfile.mkdtemp())
        path = folder / "audit.jsonl"
        first = AuditLog(path)
        first.append({"goal": "Open Firefox.", "capability": "launch_application", "verified": True, "dry_run": False})
        first.append({"goal": "Maximize the window you were using.", "capability": "window_control", "verified": True})
        actor = _actor(Desk())
        actor.runtime.audit = AuditLog(path)
        said = actor.accept("what was i doing")
        self.assertTrue(said.startswith("Most recent first. At "), said)
        self.assertIn("maximize the window you were using", said)
        self.assertIn("open Firefox", said)
        records = [json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual(records[-1]["capability"], "recall_activity")
        self.assertEqual(len(tail_records(path, [])), 3)

    def test_commands_run_from_the_command_line_are_left_out(self):
        path = Path(tempfile.mkdtemp()) / "audit.jsonl"
        AuditLog(path).append({"goal": "Open YouTube.", "capability": "open_site", "verified": True})
        AuditLog(path, source="command line").append({"goal": "Open Mousepad.", "capability": "launch_application", "verified": True})
        self.assertEqual(json.loads(path.read_text().splitlines()[-1])["source"], "command line")
        actor = _actor(Desk())
        actor.runtime.audit = AuditLog(path)
        said = actor.accept("what was i doing")
        self.assertIn("open YouTube", said)
        self.assertNotIn("Mousepad", said)

    def test_with_nothing_on_record_it_says_so(self):
        actor = _actor(Desk())
        actor.runtime.audit = AuditLog(Path(tempfile.mkdtemp()) / "audit.jsonl")
        self.assertEqual(actor.accept("what was i doing"), "I have no finished actions on record.")


if __name__ == "__main__":
    unittest.main()
