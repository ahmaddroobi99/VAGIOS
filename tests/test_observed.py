"""M8.2, observed effects and checkpoints (docs/PROGRAM_PHASES_8_12.md, row p8-observed; REQ-P8-001.4, 004.1,
002.3-002.5).

- voice_os.snapshot.ContextSnapshot: the application, window identity, focused element, browser tab and address,
  selected text, project, task, capture time and the source of every field, at one moment. Observation only.
- Freshness before a step at tier 2 or 3: what Voice OS saw when the step was prepared (and its approval asked) is
  observed again inside the step's worker, after targets.changed and immediately before the capability runs. A
  difference refuses the step ("What I saw is out of date; say it again."). It is an extra refusal: it never lets a
  step through that targets.changed or the approval would stop.
- Checkpoints: each step's outcome, evidence and what it produced are written to tasks.sqlite3 (schema 3).
- Plan validation: a plan is refused before anything runs when a step needs a step that does not come before it, is
  not allowed now (read-only mode), or declares no verification.

Fake desktops and temporary stores only.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.test_action_specs import _spec
from tests.test_dictation import Desk, _firefox
from tests.test_m2 import step
from tests.test_orchestrator import Run
from voice_os.cancel import CancelToken
from voice_os.contracts import Capability, Outcome, classify
from voice_os.orchestrator import Hooks, Orchestrator, plan_problem
from voice_os.runtime import Runtime
from voice_os.snapshot import REUSE_SECONDS, STALE, STALE_LINE, ContextSnapshot, drift, take, usable
from voice_os.task import Task
from voice_os.taskstore import SCHEMA, StepCheckpoint, TaskStore


class _Page:
    def __init__(self, url: str, title: str, tab_id: object) -> None:
        self.url, self.title = url, title
        self.tab = type("Tab", (), {"id": tab_id})()


class _Bridge:
    def __init__(self, page: _Page | None) -> None:
        self.page = page

    def page_snapshot(self, wid: int) -> _Page | None:
        return self.page


def _capability(tier: int, ran: list[str], name: str = "tidy_thing", target_kind: str = "none",
                arguments: frozenset[str] = frozenset()) -> Capability:
    """A capability of the given tier that records each run; its check sees the run's own words."""
    return Capability(
        name=name, tier=tier, timeout_s=2.0, retry_limit=0, idempotent=tier <= 1, arguments=arguments,
        run=lambda _args, ctx: ran.append(ctx.desktop.active_window_title()) or "Tidied.",
        verify=lambda _args, _ctx, said: (said == "Tidied.", "tidied" if said == "Tidied." else "not tidied"),
        goal=lambda _args: "Tidy the thing.", verify_level="effect", method="file", expects="the thing is tidy",
        target_kind=target_kind, effects=frozenset({"file_write"}), category="filesystem", rollback="",
        reversible="partial",
    )


class _Desk(Desk):
    def active_window_title(self) -> str:
        return self.windows[self.active]["title"] if self.active is not None else ""


def _desk() -> tuple[_Desk, int, int]:
    desk = _Desk()
    first = desk.add("mousepad mousepad", "notes.txt - Mousepad")
    second = desk.add("xfce4-terminal xfce4-terminal", "Terminal - ahmad@laptop: ~")
    desk.raise_(first)
    return desk, first, second


class SnapshotTests(unittest.TestCase):
    def test_every_field_with_its_source_and_nothing_read_that_was_not_asked_for(self):
        desk, wid, _panel, _box = _firefox("● Account settings — Mozilla Firefox")
        bridge = _Bridge(_Page("https://ahmad:pw@example.org/account?token=SECRET123#top", "Account settings", 7))
        seen = take(desk, bridge=bridge, project="voice-os", task_id="t-1", clock=lambda: 4.0)
        self.assertEqual((seen.captured_at, seen.application, seen.window_id, seen.pid, seen.title),
                         (4.0, "browser", wid, 4242, "Account settings — Mozilla Firefox"))
        self.assertEqual((seen.tab_id, seen.project, seen.task_id), (7, "voice-os", "t-1"))
        self.assertNotIn("SECRET123", seen.url)
        self.assertNotIn("pw", seen.url)
        # The focused element and the selection are read only when a reader is given (REQ-P8-001.3, R8).
        self.assertEqual((seen.focused, seen.selection), (None, None))
        self.assertEqual(dict(seen.sources), {"window": "window_manager", "tab": "bridge", "focused": "none",
                                              "selection": "none", "project": "store", "task_id": "store"})

    def test_a_reader_given_is_used_and_one_that_fails_leaves_the_field_unread(self):
        desk, _wid, _panel, _box = _firefox()
        seen = take(desk, focus=lambda: "Search field", selection=lambda: "lidar odometry", clock=lambda: 1.0)
        self.assertEqual((seen.focused, seen.selection), ("Search field", "lidar odometry"))
        self.assertEqual((seen.sources["focused"], seen.sources["selection"]), ("atspi", "request"))

        def broken() -> str:
            raise RuntimeError("AT-SPI did not answer")

        unread = take(desk, focus=broken, clock=lambda: 1.0)
        self.assertEqual((unread.focused, unread.sources["focused"]), (None, "none"))

    def test_a_cached_snapshot_is_reused_only_while_young_enough_and_never_at_tier_two_or_three(self):
        seen = ContextSnapshot(captured_at=10.0)
        self.assertEqual(REUSE_SECONDS, {0: 3.0, 1: 1.5})
        self.assertTrue(usable(seen, 0, now=13.0))
        self.assertFalse(usable(seen, 0, now=13.5))
        self.assertTrue(usable(seen, 1, now=11.5))
        self.assertFalse(usable(seen, 1, now=11.6))
        self.assertFalse(usable(seen, 2, now=10.0))
        self.assertFalse(usable(seen, 3, now=10.0))
        self.assertFalse(usable(None, 0, now=10.0))

    def test_drift_names_what_changed(self):
        desk, first, second = _desk()
        before = take(desk, clock=lambda: 1.0)
        self.assertEqual(drift(before, take(desk, clock=lambda: 2.0)), "")
        desk.raise_(second)
        self.assertEqual(drift(before, take(desk, clock=lambda: 2.0)), "window")
        desk.raise_(first)
        desk.windows[first]["title"] = "other.txt - Mousepad"
        self.assertEqual(drift(before, take(desk, clock=lambda: 2.0)), "page")
        self.assertEqual(drift(before, take(desk, clock=lambda: 2.0), page=False), "")
        # Read before, not readable now: not "no change".
        self.assertEqual(drift(before, ContextSnapshot(captured_at=2.0)), "window")

    def test_with_the_add_on_a_tab_or_address_change_in_the_same_window_is_a_page_change(self):
        desk, _wid, _panel, _box = _firefox("Results — Mozilla Firefox")
        bridge = _Bridge(_Page("https://example.org/results", "Results", 7))
        before = take(desk, bridge=bridge, clock=lambda: 1.0)
        bridge.page = _Page("https://example.org/other", "Results", 7)
        self.assertEqual(drift(before, take(desk, bridge=bridge, clock=lambda: 2.0)), "page")
        bridge.page = _Page("https://example.org/results", "Results", 8)
        self.assertEqual(drift(before, take(desk, bridge=bridge, clock=lambda: 2.0)), "page")

    def test_a_snapshot_carries_no_approval(self):
        seen = ContextSnapshot(captured_at=1.0)
        self.assertFalse(any(hasattr(seen, name) for name in ("fingerprint", "digest", "grant", "matches")))


class FreshnessTests(unittest.TestCase):
    """End to end through Runtime: the step is asked, the desktop changes, the person approves."""

    def _asked(self, tier: int) -> tuple[Runtime, _Desk, int, int, list[str]]:
        desk, first, second = _desk()
        ran: list[str] = []
        cap = _capability(tier, ran)
        runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
        said = runtime.execute(Task("t1", "Tidy the thing.", tier, [step(cap.name, {}, idempotent=tier <= 1)]))
        if tier >= 2:
            self.assertIn("approve", said)
        return runtime, desk, first, second, ran

    def test_a_tier_two_step_whose_window_changed_after_the_question_is_refused(self):
        runtime, desk, _first, second, ran = self._asked(2)
        desk.raise_(second)
        said = runtime.approve("approve")
        self.assertEqual(said, STALE_LINE)
        self.assertEqual(ran, [])
        record = runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, STALE))
        self.assertIs(classify(record), Outcome.BLOCKED)

    def test_a_tier_three_step_whose_window_changed_is_refused_after_approve_submit(self):
        desk, _first, second = _desk()
        ran: list[str] = []
        cap = dataclasses.replace(_capability(3, ran), idempotent=False)
        runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
        said = runtime.execute(Task("t1", "Tidy the thing.", 3, [step(cap.name, {}, idempotent=False)]))
        self.assertIn("approve submit", said)
        desk.raise_(second)
        self.assertEqual(runtime.approve("approve submit"), STALE_LINE)
        self.assertEqual(ran, [])

    def test_only_a_title_change_of_the_window_in_use_does_not_refuse_a_step_that_acts_elsewhere(self):
        # Pages finish loading and terminals retitle while an approval waits; that window is not the step's target.
        runtime, desk, first, _second, ran = self._asked(2)
        desk.windows[first]["title"] = "● notes.txt - Mousepad (loaded)"
        self.assertEqual(runtime.approve("approve"), "Tidied.")
        self.assertEqual(len(ran), 1)

    def test_a_tier_two_step_runs_as_before_when_nothing_changed(self):
        runtime, _desk_, _first, _second, ran = self._asked(2)
        self.assertEqual(runtime.approve("approve"), "Tidied.")
        self.assertEqual(ran, ["notes.txt - Mousepad"])
        self.assertTrue(runtime.audit.records[-1]["verified"])

    def test_steps_below_tier_two_are_not_refused_for_a_changed_window(self):
        desk, _first, second = _desk()
        ran: list[str] = []
        cap = _capability(1, ran)
        runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
        desk.raise_(second)
        self.assertEqual(runtime.execute(Task("t1", "Tidy.", 1, [step(cap.name, {})])), "Tidied.")
        self.assertEqual(len(ran), 1)

    def test_the_bound_target_check_still_decides_first(self):
        # A window-bound step whose window was switched: targets.changed refuses, as before; the snapshot does not
        # replace it, and a snapshot that matched would not let the step through.
        desk, first, second = _desk()
        ran: list[str] = []
        cap = _capability(2, ran, target_kind="window", arguments=frozenset({"wid", "title"}))
        runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
        task = Task("t1", "Tidy.", 2, [step(cap.name, {"wid": str(first), "title": "notes.txt - Mousepad"})])
        self.assertIn("approve", runtime.execute(task))
        desk.windows[first]["title"] = "renamed.txt - Mousepad"
        said = runtime.approve("approve")
        self.assertEqual(ran, [])
        self.assertNotEqual(said, STALE_LINE)
        self.assertEqual(runtime.audit.records[-1]["evidence"], "target changed")
        # Its freshness is its bound target's: no snapshot is taken for it.
        self.assertIsNone(task.steps[0].seen)
        self.assertIsNotNone(second)


def _snapshot(url: str = "https://example.org/results", title: str = "Results") -> ContextSnapshot:
    return ContextSnapshot(captured_at=1.0, application="browser", window_id=101, pid=4242, title=title, url=url,
                           sources={"window": "window_manager", "tab": "bridge"})


class CheckpointTests(unittest.TestCase):
    def test_each_step_s_outcome_and_what_it_produced_are_written_after_it_runs(self):
        run = Run()
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        hooks = dataclasses.replace(run.hooks(), observed=lambda: _snapshot())
        Orchestrator(hooks, TaskStore(path)).start("the demo", ["open firefox", "open git hub"], task_id="t9")
        stored = TaskStore(path).get("t9")
        assert stored is not None
        self.assertEqual(len(stored.results), 2)
        first = stored.results[0]
        assert first is not None
        self.assertEqual((first.outcome, first.verified), ("succeeded", True))
        self.assertEqual(dict(first.produced), {"app": "browser", "title": "Results", "url": "https://example.org/results",
                                                "window_id": "101"})

    def test_a_failed_step_s_checkpoint_keeps_short_evidence_and_later_steps_have_none(self):
        run = Run(fail="open git hub")
        store = TaskStore(None)
        Orchestrator(run.hooks(), store).start("the demo", ["open firefox", "open git hub", "open its read me"],
                                               task_id="t2")
        stored = store.get("t2")
        assert stored is not None
        failed = stored.results[1]
        assert failed is not None
        self.assertEqual((failed.outcome, failed.verified, failed.evidence, dict(failed.produced)),
                         ("failed", False, "title stayed", {}))
        self.assertIsNone(stored.results[2])

    def test_evidence_is_kept_to_three_hundred_characters(self):
        long = StepCheckpoint.of(Outcome.FAILED, False, ("x" * 500,), _snapshot(title="t" * 500))
        self.assertEqual(len(long.evidence), 300)
        self.assertEqual(len(long.produced["title"]), 300)

    def test_a_version_2_file_is_migrated_to_the_current_version_and_keeps_its_rows(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY, goal TEXT, source TEXT, status TEXT, steps TEXT, "
                   "step_states TEXT, tiers TEXT, created REAL, updated REAL, screen TEXT, "
                   "specs TEXT NOT NULL DEFAULT '[]')")
        db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   ("old", "goal", "sentence", "failed", json.dumps(["a", "b"]), json.dumps(["verified", "failed"]),
                    json.dumps([1, 0]), 1.0, 2.0, "", "[]"))
        db.execute("PRAGMA user_version = 2")
        db.commit()
        db.close()
        old = TaskStore(path).get("old")
        assert old is not None
        self.assertEqual((old.step_states, old.results), (["verified", "failed"], [None, None]))
        db = sqlite3.connect(path)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], SCHEMA)
        db.close()
        # 3 added results (M8.2); 4 the long tasks' budgets and confirmations (Phase 11).
        self.assertEqual(SCHEMA, 4)

    def test_through_the_runtime_the_checkpoint_holds_the_window_the_step_left(self):
        desk, _first, _second = _desk()
        ran: list[str] = []
        cap = _capability(0, ran)
        runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())

        def run_one(text: str) -> tuple[str, list[dict]]:
            before = len(runtime.audit.records)
            said = runtime.execute(Task("x", "Tidy.", 0, [step(cap.name, {})]))
            return said, list(runtime.audit.records[before:])

        store = TaskStore(None)
        hooks = Hooks(run=run_one, cancelled=lambda: False, waiting=lambda: False, drafting=lambda: False,
                      observed=runtime.observed)
        self.assertEqual(Orchestrator(hooks, store).start("tidy", ["tidy one"], task_id="t3"), "Done, 1 steps. Tidied.")
        stored = store.get("t3")
        assert stored is not None and stored.results[0] is not None
        self.assertEqual(stored.results[0].produced["title"], "notes.txt - Mousepad")
        self.assertEqual(stored.results[0].produced["app"], "editor")


class PlanValidationTests(unittest.TestCase):
    def test_a_step_that_declares_no_verification_refuses_the_plan_before_anything_runs(self):
        run, store = Run(), TaskStore(None)
        blind = dataclasses.replace(_spec(), verification="")
        said = Orchestrator(run.hooks(), store).start("demo", ["open git hub", "open git hub"],
                                                      specs=[_spec(), blind])
        self.assertIn("Step 2", said)
        self.assertIn("verif", said)
        self.assertEqual((run.ran, store.count()), ([], 0))

    def test_a_step_with_no_expected_outcome_is_refused(self):
        self.assertIn("Step 1", plan_problem(["open git hub"], [dataclasses.replace(_spec(), expects=" ")]))

    def test_a_step_may_need_only_a_step_that_comes_before_it(self):
        specs = [_spec(), _spec(), _spec()]
        steps = ["open git hub"] * 3
        self.assertEqual(plan_problem(steps, specs, [(), (1,), (1, 2)]), "")
        self.assertIn("Step 2", plan_problem(steps, specs, [(), (2,), ()]))
        self.assertIn("Step 1", plan_problem(steps, specs, [(3,), (), ()]))
        self.assertIn("Step 3", plan_problem(steps, specs, [(), (), (9,)]))
        run, store = Run(), TaskStore(None)
        said = Orchestrator(run.hooks(), store).start("demo", steps, specs=specs, needs=[(), (3,), ()])
        self.assertIn("Step 2", said)
        self.assertEqual(run.ran, [])

    def test_in_read_only_mode_a_plan_with_an_acting_step_is_refused_whole(self):
        desk, _first, _second = _desk()
        runtime = Runtime(desk, CancelToken(), read_only=True, gateway=memory_gateway())
        refused = runtime.spec_for("open git hub")
        self.assertIsInstance(refused, str)
        self.assertIn("read-only", str(refused))
        run, store = Run(), TaskStore(None)
        hooks = dataclasses.replace(run.hooks(), spec=runtime.spec_for)
        said = Orchestrator(hooks, store).start("demo", ["what windows are open", "open git hub"])
        self.assertIn("Step 2", said)
        self.assertEqual(run.ran, [])
        # A step that only reads is still planned.
        self.assertNotIsInstance(runtime.spec_for("what windows are open"), str)


if __name__ == "__main__":
    unittest.main()
