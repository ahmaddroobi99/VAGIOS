"""Safety scenarios that cross several parts of Voice OS (Phase 7 lead review, scenarios A-F).

Each test drives the actor the way a spoken session does and looks only at what can be observed: which programs
still run, which windows were closed, what was said and what the audit log records.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_cancel_safety import Launcher, Processes, running
from tests.test_m1 import Desk
from tests.test_send_verification import BusyDesk, StalledScreen, _agent, _chat
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.contracts import Outcome, classify, result_from_records
from voice_os.ptt import Actor


class ClosingDesk(Desk):
    """The test_m1 desk with a stacking order and a close that only records the window it was asked to close."""

    def __init__(self) -> None:
        super().__init__()
        self.closed: list[int] = []

    def stacking(self):
        # The active window last, as the window manager lists it.
        order = [item["id"] for item in self.windows]
        if self.active is not None and self.active.id in order:
            order.remove(self.active.id)
            order.append(self.active.id)
        return order

    def wm_class(self, wid):
        return self._get(wid)["cls"]

    def window_kind(self, _wid):
        return "normal"

    def viewable(self, _wid):
        return True

    def close_window(self, wid):
        self.closed.append(wid)


class CancellationAcrossApprovalAndWindowChange(unittest.TestCase):
    """F, with A: approval, a window change and Stop together (REQ-P7-001.1, 001.2, 001.3, 001.6)."""

    def test_stop_after_a_window_change_runs_nothing_ends_no_app_and_claims_no_success(self):
        processes = Processes(self)
        desk = ClosingDesk()
        launcher = Launcher(processes, desk, ("firefox", "Mozilla Firefox", 1200, 800))
        with tempfile.TemporaryDirectory() as folder:
            actor = Actor(desk, CancelToken(), spawn=launcher, audit=AuditLog(Path(folder) / "audit.jsonl"))
            # A: Firefox was closed, so this starts Firefox itself, with every window and tab it restores.
            self.assertEqual(actor.accept("open firefox"), "Firefox is open.")
            self.assertEqual(launcher.argv, [("firefox",)])
            firefox = launcher.started[0]
            firefox_window = desk.windows[0]["id"]
            asked = actor.accept("close firefox")
            self.assertIn("approve", asked.casefold())
            self.assertIsNotNone(actor.approvals.waiting())
            # The window in front changes while the question waits.
            terminal = desk.add("xfce4-terminal", "Terminal - ahmad@desk", 900, 600)
            desk.activate(terminal)
            # Stop, spoken; then the Stop button, as the panel does it (cancel the token, then halt); then again.
            self.assertEqual(actor.accept("stop"), "Stopped.")
            actor.cancel.cancel()
            actor.halt()
            actor.cancel.cancel()
            actor.halt()
            # The next utterance gets a fresh token, as in the panel.
            actor.use_cancel(CancelToken())
            self.assertIsNone(actor.approvals.waiting())
            self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
            records = actor.runtime.audit.records
        # No stale execution: the waiting close never ran, on Firefox or on the terminal now in front.
        self.assertEqual(desk.closed, [])
        self.assertEqual(launcher.argv, [("firefox",)])
        # No app terminated: the Firefox this task started still runs after the spoken Stop and two Stop presses.
        self.assertTrue(running(firefox), "Stop ended the Firefox the task had started")
        self.assertIn(firefox_window, [item["id"] for item in desk.windows])
        # No false success: nothing in the audit log says a close was approved, ran or was verified.
        closes = [record for record in records if record.get("capability") == "close_window"]
        self.assertTrue(closes, records)
        self.assertEqual({record["approval"] for record in closes}, {"pending"})
        self.assertFalse(any(record["verified"] for record in closes))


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
