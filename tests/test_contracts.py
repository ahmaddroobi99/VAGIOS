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
from tests.test_dictation import Desk, _firefox
from voice_os.contracts import (
    DesktopContext, Observation, ObservedTarget, Outcome, classify, observe, observe_context, request_for,
    result_from_records,
)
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

    def test_phase8_desktop_context_has_sources_and_freshness(self):
        # Ported from Codex's 887215c, with its rich target as the data-only ObservedTarget.
        window = ObservedTarget(kind="window", name="Notes", window_id=42, pid=99, title="Notes",
                                geometry=(0, 0, 800, 600), app_kind="editor")
        tab = ObservedTarget(kind="tab", name="Project Plan", window_id=42, pid=99, title="Project Plan",
                             url="https://example.com/project-plan", tab_id=7)
        ctx = DesktopContext(
            captured_at=100.0, window=window, tab=tab, focused="textbox:search", selection="planned task",
            project="/repo", task_id="task-3",
            sources={"window": "window_manager", "tab": "bridge", "focused": "atspi", "selection": "atspi",
                     "project": "store", "task_id": "store"},
        )
        self.assertEqual(ctx.window.window_id, 42)
        assert ctx.tab is not None
        self.assertEqual(ctx.tab.url, "https://example.com/project-plan")
        self.assertTrue(ctx.fresh(101.0, 2.0))
        self.assertFalse(ctx.fresh(103.0, 2.0))
        with self.assertRaises(TypeError):
            ctx.sources["tab"] = "title"  # type: ignore[index]
        # Data only: an observation carries no identity to approve with, and nothing to compare a target against.
        self.assertFalse(hasattr(window, "fingerprint") or hasattr(window, "matches"))

    def test_observe_keeps_its_observation_and_observe_context_gives_a_desktop_context(self):
        desk, wid, _panel, _page = _firefox()
        self.assertIs(type(observe(desk, clock=lambda: 5.0)), Observation)
        seen = observe_context(desk, clock=lambda: 5.0)
        self.assertIsInstance(seen, DesktopContext)
        self.assertEqual((seen.captured_at, seen.window.window_id, seen.window.pid, seen.window.geometry),
                         (5.0, wid, 4242, (0, 0, 800, 600)))


class _Page:
    """What the Bridge add-on reports for one Firefox window (voice_os.bridge.Snapshot): its address, title and tab."""

    def __init__(self, url: str, title: str, tab_id: object) -> None:
        self.url, self.title = url, title
        self.tab = type("Tab", (), {"id": tab_id, "window_id": 3})()


class _Bridge:
    """A stand-in page reader, as the runtime's screen is with the add-on (BridgedScreen.page_snapshot)."""

    def __init__(self, page: _Page | None) -> None:
        self.page = page
        self.asked: list[int] = []

    def page_snapshot(self, wid: int) -> _Page | None:
        self.asked.append(wid)
        return self.page


class DesktopContextTests(unittest.TestCase):
    """contracts.observe_context (REQ-P8-001.1, 001.3): every field with where it came from, "none" for a field that
    was not read, the tab only for a browser, its address kept only as source_link keeps one."""

    def test_each_field_names_its_source_and_the_address_keeps_nothing_private(self):
        desk, wid, _panel, _page = _firefox("● Account settings — Mozilla Firefox")
        bridge = _Bridge(_Page("https://ahmad:pw@example.org/account?token=SECRET123&q=lidar#top", "Account settings", 7))
        seen = observe_context(desk, bridge=bridge, project="voice-os", task_id="task-9", clock=lambda: 7.0)
        self.assertEqual(bridge.asked, [wid])
        self.assertEqual((seen.window.kind, seen.window.window_id, seen.window.app_kind, seen.window.name),
                         ("window", wid, "browser", "Firefox"))
        # The plain title: the unsaved mark that comes and goes is not part of what the window shows.
        self.assertEqual(seen.window.title, "Account settings — Mozilla Firefox")
        assert seen.tab is not None
        self.assertEqual((seen.tab.kind, seen.tab.window_id, seen.tab.tab_id, seen.tab.title),
                         ("tab", wid, 7, "Account settings"))
        self.assertEqual(seen.tab.url, "https://example.org/account?q=lidar#top")
        for secret in ("ahmad", "pw@", "SECRET123", "token"):
            self.assertNotIn(secret, repr(seen))
        self.assertEqual((seen.focused, seen.selection, seen.project, seen.task_id),
                         (None, None, "voice-os", "task-9"))
        self.assertEqual(dict(seen.sources), {"window": "window_manager", "tab": "bridge", "focused": "none",
                                              "selection": "none", "project": "store", "task_id": "store"})

    def test_a_tab_only_for_a_browser_and_from_its_title_without_the_bridge(self):
        desk = Desk()
        code = desk.add("code code", "main.py - OS - Visual Studio Code")
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        bridge = _Bridge(_Page("https://example.org/", "Example", 7))
        seen = observe_context(desk, bridge=bridge, clock=lambda: 1.0)
        self.assertEqual((seen.window.window_id, seen.window.app_kind, seen.tab), (code, "code", None))
        self.assertEqual(bridge.asked, [])
        self.assertEqual((seen.sources["tab"], seen.sources["project"], seen.sources["task_id"]),
                         ("none", "none", "none"))
        desk, wid, _panel, _page = _firefox("Issue #4 — Mozilla Firefox")
        for given in (None, _Bridge(None)):
            with self.subTest(bridge=given):
                seen = observe_context(desk, bridge=given, clock=lambda: 1.0)
                assert seen.tab is not None
                self.assertEqual((seen.tab.name, seen.tab.url, seen.tab.tab_id, seen.sources["tab"]),
                                 ("Issue #4 — Mozilla Firefox", "", None, "title"))

    def test_a_bad_tab_id_or_a_failing_reader_is_no_value_never_an_error(self):
        desk, _wid, _panel, _page = _firefox()
        for tab_id in ("7", True, None, 3.5):
            with self.subTest(tab_id=tab_id):
                seen = observe_context(desk, bridge=_Bridge(_Page("https://example.org/a", "A", tab_id)))
                assert seen.tab is not None
                self.assertEqual((seen.tab.tab_id, seen.tab.url, seen.sources["tab"]),
                                 (None, "https://example.org/a", "bridge"))

        class Broken:
            def page_snapshot(self, wid: int) -> None:
                raise RuntimeError("the add-on went away")

        seen = observe_context(desk, bridge=Broken())
        assert seen.tab is not None
        self.assertEqual((seen.tab.url, seen.sources["tab"]), ("", "title"))

    def test_no_window_is_said_as_no_source(self):
        desk = Desk()
        seen = observe_context(desk, clock=lambda: 2.0)
        self.assertEqual((seen.window.window_id, seen.window.title, seen.tab), (None, "", None))
        self.assertEqual(set(seen.sources.values()), {"none"})


class StepOutcomeTests(unittest.TestCase):
    def test_a_timed_out_step_stops_the_run_and_is_not_repeated(self):
        calls = []

        def slow(arguments, ctx):
            calls.append(arguments["action"])
            # Past its limit and the 0.4 s after it: one that ends within those says its own result (_once).
            time.sleep(0.8)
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
        timed_out = [record for record in actor.runtime.audit.records if record.get("evidence") == "timeout"]
        self.assertEqual(len(timed_out), 1)
        self.assertIs(classify(timed_out[0]), Outcome.UNKNOWN)
        # The worker ends after the reply; its late row is written before the test ends, and is never verified.
        deadline = time.monotonic() + 3
        while not any(record.get("late") for record in actor.runtime.audit.records) and time.monotonic() < deadline:
            time.sleep(0.02)
        late = [record for record in actor.runtime.audit.records if record.get("late")]
        self.assertEqual([record["verified"] for record in late], [False])


if __name__ == "__main__":
    unittest.main()
