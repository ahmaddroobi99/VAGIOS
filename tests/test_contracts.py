"""Typed records over the runtime: outcomes from audit records, requests from the registry, observations.

The rows in the classification test are records the runtime and the dictation
engine actually write.
"""

from __future__ import annotations

import time
import unittest
from dataclasses import replace

from tests.test_browse import _browser
from tests.test_controls import _actor
from tests.test_dictation import _firefox
from voice_os.contracts import Outcome, classify, observe, request_for, result_from_records
from voice_os.registry import CAPABILITIES


def _record(**fields):
    base = {"capability": "page_control", "approval": "not_required", "verified": False, "evidence": ""}
    base.update(fields)
    return base


class ClassifyTests(unittest.TestCase):
    def test_each_kind_of_record(self):
        rows = [
            (_record(verified=True, evidence="thumbnail changed"), Outcome.SUCCEEDED),
            (_record(evidence="page did not move"), Outcome.FAILED),
            (_record(approval="pending", evidence="waiting"), Outcome.WAITING),
            (_record(approval="cancelled", evidence="cancelled"), Outcome.CANCELLED),
            (_record(approval="rejected", evidence="unknown capability"), Outcome.BLOCKED),
            (_record(approval="expired", evidence="15s"), Outcome.BLOCKED),
            (_record(evidence="dry run"), Outcome.BLOCKED),
            (_record(approval="rejected", evidence="read only"), Outcome.BLOCKED),
            # The work may have started: never retried, never reported as failed-and-safe.
            (_record(evidence="timeout"), Outcome.UNKNOWN),
            (_record(evidence="error"), Outcome.UNKNOWN),
            (_record(capability="submit_form", evidence="title unchanged"), Outcome.UNKNOWN),
            (_record(capability="insert_text", evidence="no read-back"), Outcome.UNKNOWN),
            (_record(capability="insert_text", evidence="read-back differed"), Outcome.UNKNOWN),
            # Enter was pressed once in a message box and what it did was not seen.
            (_record(capability="send_message", evidence="no read-back after Enter"), Outcome.UNKNOWN),
            (_record(capability="send_message", evidence="screen unchanged after Enter"), Outcome.UNKNOWN),
            # Read back after Enter, the words were still there: it did not send.
            (_record(capability="send_message", evidence="text still before the cursor"), Outcome.FAILED),
            # A form's submit button was pressed once (voice_os.forms) and the form, read again, did not show what
            # the press did: it may have been sent. Before 2026-11-08 the press alone was recorded verified.
            (_record(capability="submit_form", approval="spoken", evidence="form still there after submit"),
             Outcome.UNKNOWN),
            (_record(capability="submit_form", approval="spoken", evidence="form gone, no new title after submit"),
             Outcome.UNKNOWN),
            (_record(capability="submit_form", approval="spoken", evidence="form not read after submit"),
             Outcome.UNKNOWN),
            # Read again, the page marked a field of the form invalid: it was not sent.
            (_record(capability="submit_form", approval="spoken", evidence="field marked invalid after submit"),
             Outcome.FAILED),
            # The form gone from its window, whose title changed: sent.
            (_record(capability="submit_form", approval="spoken", verified=True,
                     evidence="form gone and window title changed after submit"), Outcome.SUCCEEDED),
            # Nothing was deleted when the read-back differed before a deletion.
            (_record(capability="delete_text", evidence="read-back differed"), Outcome.FAILED),
            (_record(capability="insert_text", evidence="focus changed"), Outcome.FAILED),
        ]
        for record, expected in rows:
            with self.subTest(record=record):
                self.assertIs(classify(record), expected)

    def test_a_step_is_its_worst_record_and_nothing_logged_is_unknown(self):
        done = _record(verified=True)
        self.assertIs(result_from_records([done, done], "ok").outcome, Outcome.SUCCEEDED)
        self.assertIs(result_from_records([done, _record(evidence="timeout")], "x").outcome, Outcome.UNKNOWN)
        self.assertIs(result_from_records([done, _record(approval="pending")], "x").outcome, Outcome.WAITING)
        empty = result_from_records([], "I did not catch that.")
        self.assertIs(empty.outcome, Outcome.UNKNOWN)
        self.assertFalse(empty.done)


class RequestTests(unittest.TestCase):
    def test_requests_come_only_from_the_registry(self):
        self.assertIsNone(request_for("run_shell", {"command": "ls"}, CAPABILITIES))
        scroll = request_for("page_control", {"action": "down"}, CAPABILITIES, "op-1")
        assert scroll is not None
        # Not idempotent since Phase 8 (task 2): the same capability opens and closes tabs and goes a page further back.
        self.assertEqual((scroll.tier, scroll.idempotent, scroll.operation_id), (1, False, "op-1"))

    def test_sending_and_submitting_are_never_retried(self):
        for name in ("send_message", "submit_form"):
            request = request_for(name, {}, CAPABILITIES)
            assert request is not None
            self.assertEqual((request.tier, request.idempotent), (3, False))


class ObservationTests(unittest.TestCase):
    def test_the_window_under_voice_os_with_its_time(self):
        desk, wid, _panel, _page = _firefox()
        seen = observe(desk, clock=lambda: 100.0)
        self.assertEqual((seen.window_id, seen.app_kind, seen.app_label, seen.source), (wid, "browser", "Firefox", "window_manager"))
        self.assertTrue(seen.fresh(101.0, 2.0))
        self.assertFalse(seen.fresh(103.0, 2.0))


class StepOutcomeTests(unittest.TestCase):
    def test_a_timed_out_step_stops_the_run_and_is_not_repeated(self):
        calls = []

        def slow(arguments, ctx):
            calls.append(arguments["action"])
            time.sleep(0.3)
            return "Scrolled down."

        slow_page = replace(CAPABILITIES["page_control"], run=slow, timeout_s=0.05)
        desk, _screen, actor = _browser(["Install notes"])
        actor = _actor(desk, screen=_screen, capabilities={**CAPABILITIES, "page_control": slow_page})
        said = actor.accept("scroll down and read this page")
        self.assertEqual(
            said,
            "Step 1, scroll down: That timed out. I could not confirm it, so I stopped and will not repeat it. "
            "I did not run: read this page.",
        )
        self.assertEqual(calls, ["down"])
        self.assertIs(classify(actor.runtime.audit.records[-1]), Outcome.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
