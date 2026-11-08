"""Cross-area safety scenarios from the Phase 7 lead's list, each through what the person says and what is pressed.

C (REQ-P7-002): an unverified submission is said unconfirmed, recorded unverified (UNKNOWN), and never retried. The
fakes are tests/test_send_verification.py's: a chat page too busy to show its box after Enter, and Claude Code in a
terminal whose screen does not move after it. Nothing here touches the real desktop.
"""

from __future__ import annotations

import unittest

from tests.test_send_verification import BusyDesk, StalledScreen, _agent, _chat
from voice_os.contracts import Outcome, classify, result_from_records


class UnverifiedSubmissionTests(unittest.TestCase):
    def test_c_an_unverified_send_is_unconfirmed_and_nothing_presses_enter_again(self):
        page = BusyDesk()
        _box, page_actor = _chat(page, sends=False)
        terminal, terminal_actor = _agent(StalledScreen)
        for name, desk, actor in (("chat page", page, page_actor), ("terminal agent", terminal, terminal_actor)):
            with self.subTest(name):
                # Approve submit stays required: send it and a plain approve press nothing.
                self.assertIn("approve submit", actor.accept("send it"))
                self.assertEqual(actor.accept("approve"), "Say approve submit.")
                self.assertEqual(desk.keys.count("Return"), 0)
                said = actor.accept("approve submit")
                self.assertTrue(said.startswith("I pressed Enter once, but "), said)
                self.assertIn("so I cannot confirm", said)
                self.assertTrue(said.endswith("Dictation is off."), said)
                record = actor.runtime.audit.records[-1]
                self.assertEqual((record["capability"], record["verified"], record["tier"]), ("send_message", False, 3))
                self.assertIs(classify(record), Outcome.UNKNOWN)
                self.assertIs(result_from_records([record], said).outcome, Outcome.UNKNOWN)
                # The same approval again, a new send it with its approval, then stop: Enter is never pressed again.
                for phrase in ("approve submit", "send it", "approve submit", "stop"):
                    actor.accept(phrase)
                self.assertEqual(desk.keys.count("Return"), 1)
                # One wait for approve submit and one run, unknown; nothing else sent and nothing verified.
                sends = [item for item in actor.runtime.audit.records if item.get("capability") == "send_message"]
                self.assertEqual([classify(item) for item in sends], [Outcome.WAITING, Outcome.UNKNOWN])
                self.assertNotIn("Sent.", [item.get("outcome") for item in actor.runtime.audit.records])


if __name__ == "__main__":
    unittest.main()
