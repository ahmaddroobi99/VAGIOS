"""Stopping drops waiting work, long sessions stay bounded, and nothing runs twice."""

from __future__ import annotations

import gc
import unittest
from unittest import mock

from tests.test_controls import PageDesk, _actor as _page_actor
from tests.test_dictation import Box, Desk, _actor
from voice_os.audit import KEEP, AuditLog
from voice_os.cancel import CancelToken


def _form():
    desk = Desk()
    name, comment = Box(), Box(submits_to="Thanks — Mozilla Firefox")
    desk.add("navigator firefox_firefox", "Contact us — Mozilla Firefox", [name, comment])
    desk.raise_(desk.add("python3 python3", "Voice OS"))
    actor = _actor(desk)
    actor.field.sleep = lambda _seconds: None
    return desk, name, comment, actor


class StopTests(unittest.TestCase):
    def test_stop_drops_a_waiting_submit_and_ends_dictation(self):
        desk, name, comment, actor = _form()
        actor.accept("start dictation")
        actor.accept("next field")
        actor.accept("hello")
        self.assertEqual(
            actor.accept("submit the form"),
            'The field in Firefox ends with "Hello"; I will press Enter there once. '
            "Say approve submit to submit the form in Firefox.",
        )
        self.assertEqual(actor.accept("stop"), "Stopped.")
        # The window gives every hold a fresh stop token.
        actor.use_cancel(CancelToken())
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(comment.enters, 0)
        self.assertFalse(actor.field.drafting)

    def test_the_stop_button_reset_ends_field_dictation_too(self):
        desk, name, comment, actor = _form()
        actor.accept("start dictation")
        pastes = len(desk.pastes)
        # panel.Panel.stop_now calls this; it once left field dictation on.
        actor.halt()
        self.assertFalse(actor.field.drafting)
        self.assertTrue(actor.cancel.cancelled)
        self.assertEqual(len(desk.pastes), pastes)
        self.assertEqual(name.text, "")


class LongSessionTests(unittest.TestCase):
    def test_the_audit_log_in_memory_is_capped_and_marks_survive_a_trim(self):
        log = AuditLog()
        mark = log.mark()
        for index in range(KEEP + 10):
            log.append({"capability": "page_control", "n": index})
        self.assertLessEqual(len(log.records), KEEP)
        middle = log.mark()
        log.append({"capability": "page_control", "n": "last"})
        self.assertEqual([item["n"] for item in log.since(middle)], ["last"])
        self.assertEqual(log.since(log.mark()), [])
        self.assertEqual(len(log.since(mark)), len(log.records))

    def test_many_commands_keep_memory_bounded(self):
        import voice_os.audit as audit

        self.addCleanup(setattr, audit, "KEEP", audit.KEEP)
        audit.KEEP = 200
        # The page settles in real time on the desktop; here there is nothing to wait for.
        patcher = mock.patch("time.sleep", lambda _seconds: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        desk = PageDesk()
        actor = _page_actor(desk)
        moves = ("scroll down", "scroll up")
        for index in range(300):
            actor.accept(moves[index % 2])
        gc.collect()
        before = len(gc.get_objects())
        for index in range(600):
            self.assertIn(actor.accept(moves[index % 2]), {"Scrolled down.", "Scrolled up."})
        gc.collect()
        grown = len(gc.get_objects()) - before
        self.assertLessEqual(len(actor.runtime.audit.records), 200)
        # Measured 2026-10-30: about 1,200 more live objects without the cap (two per record), about 0 with it.
        self.assertLess(grown, 300, f"{grown} more live objects after 600 commands")


if __name__ == "__main__":
    unittest.main()
