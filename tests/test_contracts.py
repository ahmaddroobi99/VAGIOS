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
from voice_os.cancel import CancelToken
from voice_os.contracts import DesktopContext, Outcome, TargetRef, classify, observe, request_for, result_from_records
from voice_os.registry import CAPABILITIES
from voice_os.runtime import Runtime
from voice_os.task import Step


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
        self.assertEqual((scroll.tier, scroll.idempotent, scroll.operation_id), (1, True, "op-1"))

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

    def test_phase8_desktop_context_has_sources_and_freshness(self):
        window = TargetRef(kind="window", name="Notes", window_id=42, pid=99, title="Notes", geometry=(0, 0, 800, 600), app_kind="editor")
        tab = TargetRef(kind="tab", name="Project Plan", window_id=42, pid=99, title="Project Plan", url="https://example.com/project-plan", tab_id=7)
        ctx = DesktopContext(
            captured_at=100.0,
            window=window,
            tab=tab,
            focused="textbox:search",
            selection="planned task",
            project="/repo",
            task_id="task-3",
            sources={"window": "window_manager", "tab": "bridge", "focused": "atspi", "selection": "atspi", "project": "store", "task_id": "store"},
        )
        self.assertEqual(ctx.window.window_id, 42)
        self.assertEqual(ctx.tab.url, "https://example.com/project-plan")
        self.assertTrue(ctx.fresh(101.0, 2.0))
        self.assertFalse(ctx.fresh(103.0, 2.0))

    def test_runtime_reobserves_before_a_tier_2_step_runs(self):
        desk, wid, _panel, _page = _firefox()
        calls = []

        def run(arguments, ctx):
            calls.append(arguments["wid"])
            return "Pressed."

        capability = replace(CAPABILITIES["press_keys"], run=run, verify=lambda arguments, ctx, said: (True, "pressed"))
        runtime = Runtime(desk, CancelToken(), capabilities={"press_keys": capability}, clock=lambda: 100.0)
        runtime.notes["desktop_context"] = DesktopContext(
            captured_at=0.0,
            window=TargetRef(kind="window", name="Other", window_id=999, pid=7, title="Other", app_kind="browser"),
            tab=None,
            sources={"window": "window_manager", "tab": "none", "focused": "none", "selection": "none", "project": "none", "task_id": "none"},
        )
        step = Step(
            id="press-1",
            capability="press_keys",
            arguments={"keys": "Return", "times": "1", "wid": str(wid), "title": "Firefox"},
            expects="the Enter key reached the target window",
            timeout_s=1.0,
            retry_limit=0,
            idempotent=True,
            recovery="Stop and say what failed.",
            on_cancel="Kill the worker process group and do not start the next step.",
        )

        runtime._once(capability, step)
        self.assertEqual(calls, [str(wid)])
        self.assertEqual(runtime.notes["desktop_context"].window.window_id, wid)
        self.assertGreater(runtime.notes["desktop_context"].captured_at, 0.0)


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
