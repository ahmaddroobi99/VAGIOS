"""Typed action specifications (Phase 8 roadmap task 1; REQ-P8-006.1, REQ-P8-002.1, critic C3).

Every step of a task is planned once, into an ActionSpec (voice_os.contracts): capability, checked arguments, the
target they name, tier and approval from the registry, idempotence, retries, time limit and the check that verifies
it. The spec is stored with the task (tasks.sqlite3, schema 2; a plan's step) and the step runs from it: the fixed
planner, which parses the words, runs once per phrase, not again when the step runs, is approved or is resumed. A
stored spec that the registry no longer matches is refused, not run. Fake desktops and temporary stores only.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import sqlite3
import tempfile
import unittest
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import voice_os.runtime as runtime_module
from tests.faults import Faults, to_front
from tests.test_autonomy import _plan
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_hints import FakeOverlay
from tests.test_hints import _setup as hint_setup
from tests.test_hints import _words as hint_words
from tests.test_keyactions import MOUSEPAD
from tests.test_schedules import Scheduled
from tests.test_task_approvals import CancelTaskTests
from voice_os.contracts import ActionSpec, Outcome, TargetRef, classify, target_of
from voice_os.dictation import window_in_use
from voice_os.registry import CAPABILITIES
from voice_os.taskstore import TaskStore

STEPS = ["open git hub", "what windows are open", "what window is this"]


def _spec(**changes: object) -> ActionSpec:
    fields: dict[str, object] = dict(
        action_id="abc:0", capability="open_site", arguments={"site": "github"}, target=target_of({"site": "github"}),
        tier=1, approval="none", idempotent=True, retry_limit=0, timeout_s=8.0,
        verification="voice_os.registry.verify_open_site", verify_level="effect", method="subprocess",
        goal="Open GitHub.", expects="GitHub is the active page.", phrase="open git hub")
    fields.update(changes)
    return ActionSpec(**fields)  # type: ignore[arg-type]


@contextmanager
def planned() -> Iterator[Counter[str]]:
    """Every call of the fixed planner (voice_os.runtime.plan, which parses a phrase), counted by phrase."""
    calls: Counter[str] = Counter()
    real = runtime_module.plan

    def counted(text, *args, **kwargs):
        calls[text] += 1
        return real(text, *args, **kwargs)

    with mock.patch("voice_os.runtime.plan", counted):
        yield calls


def _browser(tasks: Path | None = None, **kwargs):
    desk = BrowserDesk(["New Tab"])
    return desk, _actor(desk, screen=BrowserScreen(desk, {}), spawn=lambda argv: desk._show("GitHub"), tasks=tasks,
                        **kwargs)


class Crash(Exception):
    """Voice OS ends while a step runs."""


def _crashed(path: Path) -> None:
    """Run STEPS in a Voice OS that dies when step 2 starts: step 1 verified, step 2 "running", step 3 pending."""
    _desk, first = _browser(path)
    run = first.orchestrator.hooks.run

    def dies_at_step_two(step):
        if step == STEPS[1]:
            raise Crash(step)
        return run(step)

    first.orchestrator.hooks.run = dies_at_step_two
    with contextlib.suppress(Crash):
        first._run_steps(STEPS, goal="look around")


class SpecTests(unittest.TestCase):
    def test_a_spec_round_trips_through_json(self):
        spec = _spec(target=TargetRef("window", "notes.txt - Mousepad", 52428803))
        self.assertEqual(ActionSpec.from_json(json.loads(json.dumps(spec.to_json()))), spec)

    def test_a_spec_with_a_field_missing_or_wrong_cannot_be_made(self):
        with self.assertRaises(TypeError):
            ActionSpec("abc:0", "open_site", {"site": "github"})  # type: ignore[call-arg]
        for wrong in ({"tier": 4, "approval": "none"}, {"tier": True}, {"approval": "approve"}, {"capability": ""},
                      {"arguments": {"site": 1}}, {"timeout_s": 0}, {"retry_limit": -1}, {"idempotent": "yes"},
                      {"target": "github"}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                _spec(**wrong)
        for kind, name, window_id in (("", "x", None), ("window", 3, None), ("window", "x", True), ("window", "x", "12")):
            with self.subTest(target=(kind, name, window_id)), self.assertRaises(ValueError):
                TargetRef(kind, name, window_id)  # type: ignore[arg-type]

    def test_a_stored_row_with_a_field_missing_a_bad_tier_or_changed_fields_is_refused(self):
        row = _spec().to_json()
        missing = {key: value for key, value in row.items() if key != "capability"}
        self.assertEqual(ActionSpec.from_json(missing), "its field capability is missing")
        for tier in ("1", 7, None):
            with self.subTest(tier=tier):
                self.assertIsInstance(ActionSpec.from_json({**row, "tier": tier}), str)
        # Arguments changed on disk after the row was written: its digest no longer matches.
        self.assertEqual(ActionSpec.from_json({**row, "arguments": {"site": "gmail"}}),
                         "it was changed after it was stored")
        self.assertIsInstance(ActionSpec.from_json("open_site"), str)
        self.assertEqual(ActionSpec.from_json({**row, "target": {"kind": "window", "name": "x", "window_id": "12"}}),
                         "a window id is a number")

    def test_the_digest_covers_capability_arguments_target_tier_goal_and_words_but_not_the_action_id(self):
        # The words count: a pack's claim is read from them when a stored spec runs (Runtime.run_spec, _claimed).
        base = _spec().digest()
        for change in ({"capability": "open_library"}, {"arguments": {"site": "gmail"}},
                       {"target": TargetRef("site", "gmail")}, {"tier": 2, "approval": "approve"},
                       {"goal": "Open Gmail."}, {"phrase": "open github please"}):
            with self.subTest(change=change):
                self.assertNotEqual(_spec(**change).digest(), base)
        self.assertEqual(_spec(action_id="other:3").digest(), base)

    def test_a_stored_row_whose_words_changed_is_refused(self):
        row = _spec().to_json()
        self.assertEqual(ActionSpec.from_json({**row, "phrase": "click number one"}),
                         "it was changed after it was stored")

    def test_a_stored_row_whose_time_limit_retries_idempotence_or_expected_outcome_changed_is_refused(self):
        """The part-1 review: the digest covers how the step runs as well as what it does, so a row edited to run
        longer, be retried, count as repeatable or expect something else is refused, not run as edited."""
        row = _spec().to_json()
        for field_name, value in (("timeout_s", 900.0), ("idempotent", False), ("retry_limit", 1),
                                  ("expects", "Anything at all.")):
            with self.subTest(field=field_name):
                self.assertEqual(ActionSpec.from_json({**row, field_name: value}), "it was changed after it was stored")
                self.assertNotEqual(_spec(**{field_name: value}).digest(), _spec().digest())

    def test_a_row_an_older_voice_os_wrote_is_refused_with_that_reason(self):
        """Rows written before the digest covered the time limit, retries, idempotence and outcome carry no format
        number; their digest proves less, so they are refused, and the reason says why, not "changed"."""
        row = _spec().to_json()
        older = {key: value for key, value in row.items() if key != "format"}
        self.assertEqual(ActionSpec.from_json(older), "it was stored by an older Voice OS")
        self.assertEqual(ActionSpec.from_json({**row, "format": 1}), "it was stored by an older Voice OS")
        # Format 3 digests left the words out: such a row is older, not "changed".
        self.assertEqual(ActionSpec.from_json({**row, "format": 3}), "it was stored by an older Voice OS")
        self.assertEqual(ActionSpec.from_json(row), _spec())

    def test_arguments_cannot_be_changed_through_the_spec(self):
        spec = _spec()
        with self.assertRaises(TypeError):
            spec.arguments["site"] = "gmail"  # type: ignore[index]
        with self.assertRaises(dataclasses.FrozenInstanceError):
            spec.tier = 3  # type: ignore[misc]


class StoreTests(unittest.TestCase):
    def test_specs_are_kept_with_the_task_and_read_back(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        spec = _spec(action_id="t1:0")
        TaskStore(path).create("t1", "demo", ["open git hub", "start dictation"], [1, 1], "sentence", [spec, None])
        stored = TaskStore(path).get("t1")
        assert stored is not None
        self.assertEqual((stored.specs, stored.unreadable), ([spec, None], ""))

    def test_a_version_1_file_is_migrated_in_place_and_keeps_every_row(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY, goal TEXT, source TEXT, status TEXT, steps TEXT, "
                   "step_states TEXT, tiers TEXT, created REAL, updated REAL, screen TEXT)")
        for number in (1, 2):
            db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (f"old{number}", f"goal {number}", "sentence", "failed", json.dumps(STEPS[:2]),
                        json.dumps(["verified", "failed"]), json.dumps([1, 0]), 1.0, float(number), "browser: GitHub"))
        db.commit()
        db.close()
        store = TaskStore(path)
        self.assertEqual(store.count(), 2)
        old = store.get("old2")
        assert old is not None
        self.assertEqual((old.goal, old.steps, old.step_states, old.tiers, old.screen, old.specs),
                         ("goal 2", STEPS[:2], ["verified", "failed"], [1, 0], "browser: GitHub", [None, None]))
        db = sqlite3.connect(path)
        # Schema 3 (M8.2) added the checkpoints column, schema 4 (Phase 11) two tables; a version 1 file gains all.
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
        db.close()

    def test_a_file_a_newer_voice_os_marked_keeps_its_schema_number(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        TaskStore(path).create("t1", "demo", ["open git hub"], [1], "sentence", [_spec(action_id="t1:0")])
        db = sqlite3.connect(path)
        db.execute("PRAGMA user_version = 5")
        db.commit()
        db.close()
        TaskStore(path)
        db = sqlite3.connect(path)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 5)
        db.close()

    def test_a_stored_spec_changed_on_disk_makes_its_task_unusable(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        TaskStore(path).create("t1", "demo", ["open git hub"], [1], "sentence", [_spec(action_id="t1:0")])
        db = sqlite3.connect(path)
        row = json.loads(db.execute("SELECT specs FROM tasks").fetchone()[0])
        row[0]["arguments"] = {"site": "gmail"}
        db.execute("UPDATE tasks SET specs = ?", (json.dumps(row),))
        db.commit()
        db.close()
        stored = TaskStore(path).get("t1")
        assert stored is not None
        self.assertEqual(stored.unreadable,
                         "step 1's stored action could not be used: it was changed after it was stored")


class RunSpecTests(unittest.TestCase):
    def test_a_spec_runs_without_the_planner(self):
        desk, actor = _browser()
        spec = actor.runtime.spec_for("open git hub")
        assert isinstance(spec, ActionSpec)

        def no_planning(text):
            raise AssertionError(f"planned {text!r} again")

        actor.runtime.planner = no_planning
        with planned() as calls:
            self.assertEqual(actor.runtime.run_spec(spec), "GitHub is open.")
        self.assertEqual(calls, Counter())
        self.assertEqual(actor.runtime.audit.records[-1]["capability"], "open_site")

    def test_a_spec_the_registry_no_longer_matches_is_refused_not_run(self):
        ran: list[str] = []
        changed = dataclasses.replace(CAPABILITIES["list_windows"], tier=2,
                                      run=lambda *_: ran.append("ran") or "Ran.")
        _desk, actor = _browser(capabilities={**CAPABILITIES, "list_windows": changed})
        spec = dataclasses.replace(_spec(), capability="list_windows", arguments={}, target=TargetRef("none"),
                                   tier=0, goal="List the open windows.")
        said = actor.runtime.run_spec(spec)
        self.assertEqual(said, "That step was planned at tier 0 and is tier 2 now, so I will not run it as planned.")
        self.assertEqual(ran, [])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((classify(record), record["capability"]), (Outcome.BLOCKED, "list_windows"))
        gone = dataclasses.replace(spec, capability="no_such_command")
        self.assertEqual(actor.runtime.run_spec(gone), "That step's command is no longer one I have, so I will not "
                                                       "run it.")

    def test_a_stored_spec_whose_time_limit_differs_from_the_registry_is_refused_not_run(self):
        ran: list[str] = []
        listing = dataclasses.replace(CAPABILITIES["list_windows"], run=lambda *_: ran.append("ran") or "Ran.")
        _desk, actor = _browser(capabilities={**CAPABILITIES, "list_windows": listing})
        spec = actor.runtime.spec_for("what windows are open")
        assert isinstance(spec, ActionSpec)
        self.assertEqual(actor.runtime.spec_problem(spec), "")
        for timeout_s in (listing.timeout_s * 10, listing.timeout_s / 2):
            longer = dataclasses.replace(spec, timeout_s=timeout_s)
            self.assertEqual(actor.runtime.spec_problem(longer),
                             "That step's execution contract changed, so I will not run it as planned.")
            self.assertEqual(actor.runtime.run_spec(longer),
                             "That step's execution contract changed, so I will not run it as planned.")
        self.assertEqual(ran, [])


class OrchestratedSpecTests(unittest.TestCase):
    def test_a_sentence_of_three_steps_plans_each_phrase_once_and_runs_from_the_stored_specs(self):
        _desk, actor = _browser(Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        with planned() as calls:
            said = actor._run_steps(STEPS, goal="look around")
        self.assertTrue(said.startswith("Done, 3 steps. GitHub is open."), said)
        self.assertEqual(calls, Counter({phrase: 1 for phrase in STEPS}))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual([spec.capability for spec in stored.specs if spec is not None],
                         ["open_site", "list_windows", "inspect_active_window"])
        self.assertEqual([spec.action_id for spec in stored.specs if spec is not None],
                         [f"{stored.task_id}:{index}" for index in range(3)])
        # Each step's audit record names the stored action it ran.
        self.assertEqual([record["action_id"] for record in actor.runtime.audit.records],
                         [f"{stored.task_id}:{index}" for index in range(3)])

    def test_a_step_a_pack_claims_when_it_starts_asks_at_the_claimed_tier_and_names_its_stored_action(self):
        _desk, _wid, actor = hint_setup([*hint_words("Draft", 10, 5), *hint_words("Send", 400, 500)],
                                        overlay=FakeOverlay(), cls="navigator firefox_firefox",
                                        title="Inbox — Mozilla Firefox", tasks=Path(tempfile.mkdtemp()) / "t.sqlite3")
        actor.accept("show numbers")
        asked = actor._run_steps(["click number two", "what windows are open"], goal="send and look")
        # Planned as the second search result; with numbers on the screen when it starts, number two on the screen is
        # meant (voice_os.hints claims it), and that click is tier 3.
        self.assertEqual(asked, "Say approve submit to click number 2, send. After that, I continue with: what "
                                "windows are open.")
        stored = actor.tasks.recent(1)[0]
        self.assertEqual(stored.specs[0].capability, "click_hint")
        self.assertTrue(stored.specs[0].target.identity)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["approval"], record["action_id"]),
                         ("click_hint", "pending", f"{stored.task_id}:0"))

    def test_a_resumed_task_runs_its_stored_specs_without_planning_again(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        _crashed(path)
        _desk, later = _browser(path)
        with planned() as calls:
            asked = later.accept("resume the task")
            self.assertTrue(asked.endswith("Say approve to continue from step 2, or reject."), asked)
            said = later.accept("approve")
        self.assertTrue(said.startswith("Done, the last 2 of 3 steps."), said)
        self.assertEqual(calls, Counter())
        self.assertEqual([record["capability"] for record in later.runtime.audit.records],
                         ["list_windows", "inspect_active_window"])

    def test_a_resumed_task_whose_stored_spec_the_registry_no_longer_matches_is_refused_before_anything_runs(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        _crashed(path)
        # A newer Voice OS where listing the windows needs an approve.
        changed = dataclasses.replace(CAPABILITIES["list_windows"], tier=2)
        _desk, later = _browser(path, capabilities={**CAPABILITIES, "list_windows": changed})
        said = later.accept("resume the task")
        self.assertEqual(said, "I cannot resume look around. Step 2, what windows are open: That step was planned at "
                               "tier 0 and is tier 2 now, so I will not run it as planned. I did not start the task, "
                               "so nothing ran.")
        self.assertEqual(later.accept("approve"), "There is nothing to approve.")
        self.assertEqual(later.runtime.audit.records, [])

    def test_a_stored_spec_that_was_changed_on_disk_is_never_resumed(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        _crashed(path)
        db = sqlite3.connect(path)
        row = json.loads(db.execute("SELECT specs FROM tasks").fetchone()[0])
        row[2]["goal"] = "Close every window."
        db.execute("UPDATE tasks SET specs = ?", (json.dumps(row),))
        db.commit()
        db.close()
        _desk, later = _browser(path)
        said = later.accept("resume the task")
        self.assertTrue(said.startswith("I cannot resume look around. Its stored plan cannot be used: step 3's stored "
                                        "action could not be used: it was changed after it was stored."), said)
        self.assertEqual(later.runtime.audit.records, [])


class AutopilotSpecTests(unittest.TestCase):
    setUp = CancelTaskTests.setUp
    _actor = CancelTaskTests._actor
    GOAL = "tell me what windows are open and save the file"

    def test_a_plans_steps_are_planned_once_and_its_rounds_run_from_their_specs(self):
        actor = self._actor(_plan(["tell me what windows are open", "save the file"],
                                  {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))
        with planned() as calls:
            self.assertIn("Say approve to press the keys for save", actor.accept(f"autopilot {self.GOAL}"))
            said = actor.accept("approve")
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertEqual(calls, Counter({"what windows are open": 1, "save the file": 1}))
        self.assertEqual([combo for _wid, combo in self.desk.keys], ["ctrl+s"])
        steps = actor.autopilot.last.plan.steps
        self.assertEqual([step.spec.capability for step in steps], ["list_windows", "key_action"])
        round_one = actor.tasks.recent(1)[0]
        for index, step in enumerate(steps):
            stored = round_one.specs[index]
            self.assertEqual((stored.capability, stored.phrase, stored.action_id),
                             (step.spec.capability, step.spec.phrase, f"{round_one.task_id}:{index}"))
        self.assertTrue(round_one.specs[1].target.identity)
        self.assertNotEqual(round_one.specs[1].digest(), steps[1].spec.digest())


class ScheduledSpecTests(unittest.TestCase):
    """A command kept as a schedule (voice_os.schedules) is checked as a task's step is: through its spec."""

    def test_a_scheduled_command_is_planned_once_its_preview_says_the_specs_tier_and_tier_four_is_never_kept(self):
        box = Scheduled(windows=True)
        with planned() as calls:
            said = box.say("at nine pm close vs code")
        self.assertEqual(said, "At 9:00 PM today, I would run: close vs code. It will ask you to say approve each "
                               "time, before it runs. Schedules run only while Voice OS runs. Say approve to "
                               "schedule it, or reject.")
        self.assertEqual(calls, Counter({"close vs code": 1}))
        box.say("reject")
        # A click acts on whatever the screen shows when it runs, so it is refused from its spec, whatever its tier
        # (sec-s1-schedule-fire-binding): nothing is asked or kept.
        with planned() as calls:
            said = box.say("at nine pm click send")
        self.assertTrue(said.startswith("I will not schedule that: it clicks, presses keys or picks"), said)
        self.assertEqual(calls, Counter({"click send": 1}))
        self.assertIsNone(box.actor.approvals.current)
        # "sudo" as a search makes the step tier 4 (registry.tier_for), so its spec is refused: nothing asked or kept.
        self.assertEqual(box.say("in ten minutes search the web for sudo"),
                         "I cannot schedule that. That is never allowed.")
        self.assertIsNone(box.actor.approvals.current)
        self.assertFalse((box.folder / "schedules.json").exists())


class WindowSwitchTests(unittest.TestCase):
    """The fault harness (tests/faults.py): the window in use changes once the step's approve is granted."""

    setUp = CancelTaskTests.setUp
    _actor = CancelTaskTests._actor

    def test_a_window_switched_after_the_approve_gets_no_keys_and_nothing_is_planned_again(self):
        faults = Faults(self)
        code = window_in_use(self.desk).wid
        notes = self.desk.add(MOUSEPAD, "notes.txt - Mousepad")
        to_front(self.desk, code)
        actor = self._actor()
        with planned() as calls:
            asked = actor._run_steps(["what windows are open", "save the file"], goal="look and save")
            self.assertIn("Say approve to press the keys for save", asked)
            faults.switch_on_grant(actor.approvals, self.desk, notes)
            said = actor.accept("approve")
        self.assertEqual(self.desk.keys, [])
        self.assertIn("pressed nothing", said)
        self.assertEqual(calls, Counter({"what windows are open": 1, "save the file": 1}))
        self.assertEqual(window_in_use(self.desk).wid, notes)


if __name__ == "__main__":
    unittest.main()
