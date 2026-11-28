"""WS05 orchestration and recovery (the Master Engineering Directive, 2026-11-21): crash points, restart, cancellation.

Each test drives the real actor, runtime, orchestrator, gateway, effect log and task store through the harness of
tests/test_e2e_scenarios.py (``ScenarioCase``: a sandboxed state folder, home and config, an audit hook that refuses
process starts and connections and records writes outside the sandbox, and the RFC-01 T6 sentinel), with the suite's
fake desktop and program launcher. Nothing starts a real program, opens a window or touches a live file.

A crash is SIMULATED as scenario 9 does it: at the instant named, the state folder is copied as the disk holds it (the
effect log's ``attempted`` is fsync'd before its effect starts; the task store writes in committed transactions) and
the process "ends" there (``_Died``, a BaseException nothing in voice_os catches). A new actor then starts on the copy,
as Voice OS does after a crash. Gaps these close are listed in docs/verification/2026-11-21/WS_GAP_MAP.md.
"""

from __future__ import annotations

import contextlib
import shutil
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import authgate, authz, autopilot, orchestrator
from voice_os.autopilot import Autopilot
from voice_os.cancel import CancelToken
from voice_os.ptt import Actor
from voice_os.taskstore import TaskStore

from tests.test_autonomy import Scripted
from tests.test_e2e_scenarios import FULL, Desk, ScenarioCase, _by_action, _Died, _effects
from tests.test_engine import FULL as ENGINE_FULL
from tests.test_engine import GOAL as ENGINE_GOAL
from tests.test_engine import Runs

STEPS = "open mousepad then open firefox then open the terminal"
RESUME_ASK = ("Task: open mousepad open firefox open the terminal. 1 of 3 steps are done. Step 2, open firefox, was "
              "running when it stopped and may have happened; check it first. Say approve to continue from step 2, "
              "or reject.")


class CrashHarness(ScenarioCase):
    """A three-step spoken task whose process "ends" at a chosen instant of step 2 (open firefox)."""

    def crash_at(self, point: str) -> tuple[Path, str]:
        """Run STEPS until ``point`` of step 2 and keep the state folder as the disk holds it then. ``point`` is an
        effect event of step 2's action (requested, authorized, attempted, completed, verified), "before" (step 2 is
        marked running in the task store, before its action is even asked for) or "after" (step 2 is marked verified in
        the task store, before the next step and before any reply). The copy and step 2's correlation id."""
        self.box.state = self.box.base / f"state-{point}"  # a fresh state folder for each crash point
        desk = Desk()
        crashed = self.box.base / f"state-at-{point}"
        died: list[str] = []
        firefox: list[str] = []
        real_write = authgate.EffectLog.write
        real_mark = TaskStore.mark_step

        def end_here() -> None:
            died.append(point)
            shutil.copytree(self.box.state, crashed)  # what the disk holds when the process ends here
            raise _Died()

        def write(log: authgate.EffectLog, event: dict[str, object], *, durable: bool = False) -> bool:
            done = real_write(log, event, durable=durable)
            if died or event.get("capability") != "launch_application":
                return done
            if event.get("event") == "requested" and len(firefox) == 0 and _second_launch(log):
                firefox.append(str(event["correlation_id"]))
            if firefox and event.get("correlation_id") == firefox[0] and event.get("event") == point:
                end_here()
            return done

        def mark(store: TaskStore, task: Any, index: int, state: str) -> None:
            if not died and index == 1 and point == "before" and state == "running":
                real_mark(store, task, index, state)
                end_here()
            real_mark(store, task, index, state)
            if not died and index == 1 and point == "after" and state == "verified":
                end_here()

        first = self.actor(desk)
        before = threading.excepthook

        def ended_here(details: Any) -> None:  # a step's worker thread is where the process "ends"
            if not isinstance(details.exc_value, _Died):
                before(details)

        with mock.patch.object(threading, "excepthook", ended_here), contextlib.suppress(_Died), \
                mock.patch.object(authgate.EffectLog, "write", write), \
                mock.patch.object(TaskStore, "mark_step", mark):
            first.use_cancel(CancelToken())
            first.accept(STEPS)  # its reply is never heard
        self.heard.append((STEPS, f"(the process ends at {point} of step 2; the state folder is kept as it was)"))
        self.assertEqual(died, [point], "the crash point was never reached")
        first.gateway.effects.close()  # the process that wrote the log is gone
        return crashed, (firefox[0] if firefox else "")

    def restart(self, state: Path) -> tuple[Actor, Desk]:
        """Voice OS starts again on ``state``; step 1's window is still open."""
        self.box.state = state
        desk = Desk()
        desk.add("mousepad", "Untitled 1 - Mousepad")
        self.spawned.clear()
        return self.actor(desk), desk


def _second_launch(log: authgate.EffectLog) -> bool:
    """Whether the launch just requested is the task's second (open firefox): mousepad's request came before it."""
    return sum(1 for event in log.events
               if event.get("capability") == "launch_application" and event.get("event") == "requested") == 2


class CrashPointTests(CrashHarness):
    """WS05: a crash before execution, after authorization, during execution (scenario 9 has this one end to end),
    after the effect but before its verification, after verification but before the task store acknowledged it, and
    after the store acknowledged it. At every point: nothing runs by itself after the restart, the interrupted task is
    offered, the step that may have happened is named and runs again only after "approve", an ``attempted`` with no
    end (and only that) is recorded unknown, once, and the earlier step is never repeated."""

    # The crash point, the outcome of step 2's action read from the log the crash left, and after the restart.
    POINTS: dict[str, tuple[str, str]] = {
        "before": ("", ""),
        "requested": ("not_attempted", "not_attempted"),
        "authorized": ("not_attempted", "not_attempted"),
        "attempted": ("attempted", "unknown"),
        "completed": ("completed", "completed"),
        "verified": ("verified", "verified"),
        "after": ("verified", "verified"),
    }

    def test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself(self) -> None:
        for point, (at_crash, after_restart) in self.POINTS.items():
            with self.subTest(point=point):
                self.check_point(point, at_crash, after_restart)

    def check_point(self, point: str, at_crash: str, after_restart: str) -> None:
        crashed, firefox = self.crash_at(point)
        events = _effects(crashed / authgate.EFFECTS_FILE)
        launches = _by_action(events, "launch_application")
        mousepad = next(iter(launches))
        self.assertEqual(launches[mousepad], FULL)  # step 1 ran and was proved before the crash
        if point == "before":
            self.assertEqual(len(launches), 1, "step 2 asked for its action before it was marked running")
        else:
            self.assertEqual(authz.outcomes(events)[0][firefox], at_crash)

        later, _desk = self.restart(crashed)
        self.assertEqual(self.spawned, [], "a program started when Voice OS started again")
        self.assertEqual(later.interrupted_at_start, 1)
        self.assertEqual(later.resume_hint(), "A task was interrupted: say “Layla, resume the task”.")
        stored = later.tasks.recent(1)[0]
        self.assertEqual(stored.status, "interrupted")
        self.assertEqual(stored.step_states[0], "verified")
        self.assertEqual(stored.step_states[2], "pending")
        # The step a crash cut off reads as may have happened, whatever the instant: it is never taken as done or as
        # not started by itself (only the person's approve, after checking, runs it again).
        expected_step = "verified" if point == "after" else "running"
        self.assertEqual(stored.step_states[1], expected_step)

        events = _effects(crashed / authgate.EFFECTS_FILE)
        unknown = [event for event in events if event["event"] == "recovered_unknown"]
        if point == "attempted":
            self.assertEqual([(event["correlation_id"], event["reason"]) for event in unknown], [(firefox, "no_end")])
        else:
            self.assertEqual(unknown, [], "an action that had ended, or never started, was recorded unknown")
        if firefox:
            self.assertEqual(authz.outcomes(events)[0][firefox], after_restart)
        self.assertEqual(authz.outcomes(events)[0][mousepad], "verified")
        self.assertEqual(authz.outcomes(events)[1], {})  # no action has two ends

        if point == "after":
            asked = self.say(later, "resume the task")
            self.assertEqual(asked, "Task: open mousepad open firefox open the terminal. 2 of 3 steps are done. Next "
                                    "is step 3, open the terminal. Say approve to continue from step 3, or reject.")
            self.assertEqual(self.spawned, [])
            self.assertEqual(self.say(later, "approve"), "Done, the last 1 of 3 steps. Terminal is open.")
            self.assertEqual([argv[0] for argv in self.spawned], ["xfce4-terminal"])  # step 2 is never repeated
        else:
            self.assertEqual(self.say(later, "resume the task"), RESUME_ASK)
            self.assertEqual(self.spawned, [], "the step that may have happened ran before approve")
            self.assertEqual(self.say(later, "approve"), "Done, the last 2 of 3 steps. Firefox is open. Terminal is "
                                                         "open.")
            self.assertEqual([argv[0] for argv in self.spawned], ["firefox", "xfce4-terminal"])
        self.assertNotIn("mousepad", [argv[0] for argv in self.spawned])  # the verified step 1 never again
        self.assertEqual(later.tasks.recent(1)[0].status, "completed")

        # A second start on the same folder records nothing new and offers nothing.
        again, _desk = self.restart(crashed)
        self.assertEqual(again.interrupted_at_start, 0)
        self.assertEqual(again.resume_hint(), "")
        self.assertEqual(authgate.EffectLog(crashed / authgate.EFFECTS_FILE).recover(), [])


class TaskTimeLimitTests(ScenarioCase):
    """WS05 time budgets: an ordinary task's own wall-clock limit (orchestrator.MAX_SECONDS, five minutes), checked
    before each step. The orchestrator's clock is a stand-in that a step's launch moves on by more than the limit."""

    def run_past_the_limit(self) -> tuple[Actor, str]:
        desk = Desk()
        now = [1000.0]
        shown = self.spawn_on(desk)

        def slow(argv: Any) -> None:
            shown(argv)
            now[0] += orchestrator.MAX_SECONDS + 1  # this step alone took longer than the whole task may

        actor = self.actor(desk, spawn=slow)
        actor.orchestrator.clock = lambda: now[0]
        return actor, self.say(actor, STEPS)

    def test_a_task_past_its_time_limit_runs_no_further_step_by_itself(self) -> None:
        actor, said = self.run_past_the_limit()
        # The step done is said first (WS05-D2); the whole reply is pinned by the next test.
        self.assertIn(" I stopped before step 2: the task ran longer than 5 minutes.", said)
        self.assertEqual([argv[0] for argv in self.spawned], ["mousepad"])
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("failed", ["verified", "pending", "pending"]))
        events = self.events()
        self.check_log(events)
        self.assertEqual(list(_by_action(events, "launch_application").values()), [FULL])  # step 2 never asked for
        # Nothing of it runs later by itself: only "resume the task" and its approve go on, from step 2.
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")
        self.assertEqual(len(self.spawned), 1)
        self.assertTrue(self.say(actor, "resume the task").endswith("Say approve to continue from step 2, or reject."))
        self.assertEqual(len(self.spawned), 1)

    def test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done(self) -> None:
        """WS05-D2 (docs/verification/2026-11-21/WS_GAP_MAP.md): "I did not run: ..." named only the steps after the
        one it stopped before, and the step done was not said. Now as a long task's own budget says it: the steps
        done first, then every step from the one it stopped before."""
        actor, said = self.run_past_the_limit()
        self.assertEqual([argv[0] for argv in self.spawned], ["mousepad"])
        first = actor.orchestrator.replies[0][0]  # what step 1 said when it ran
        self.assertTrue(first)
        self.assertEqual(said, f"{first} I stopped before step 2: the task ran longer than 5 minutes. I did not run: "
                               "open firefox, open the terminal.")


class ReplanBoundTests(unittest.TestCase):
    """WS05 bounded replanning: a plan's step that keeps failing in a way that does not pass by itself is replanned at
    most autopilot.MAX_REPLANS times, however willing the model is to plan again; then the account says what is not
    done. The autopilot and its checks are real; the model is scripted and the rounds are tests/test_engine.py's
    stand-in for the orchestrator (no capability runs)."""

    def test_replans_that_keep_failing_stop_at_the_bound_and_say_what_is_not_done(self) -> None:
        failing = "fail:There are no results on this page to pick from."
        runs = Runs({"play the second video": [failing] * 10})
        # A model that would replan for ever, each time with a search it has not run yet (a step that ran already is
        # refused by the autopilot's own check, which is not what this test is about).
        words = ("tutorial", "lecture", "explained", "course", "basics", "lesson", "guide", "talk", "demo", "intro")
        replans = [{"steps": [{"id": "s1", "part": 2, "do": f"search you tube for kalman filter {word}"},
                              {"id": "s2", "part": 2, "do": "play the second video", "needs": ["s1"]}]}
                   for word in words]
        model = Scripted(ENGINE_FULL, *replans)
        # W5-S B1 (coordinator's answer 1, 2026-11-27): a replanned search is written after the model was shown text
        # (this scripted model's answers carry no kinds, read as every kind), so one whose words the person did not
        # say asks first. The person says approve to each; every such question is recorded and pinned below.
        asked: list[str] = []

        def ask(question: str, action: Any) -> str:
            asked.append(question)
            return str(action())

        hooks = runs.hooks()
        hooks.ask = ask
        said = Autopilot(model, hooks).start(ENGINE_GOAL)
        not_the_persons = [f"search you tube for kalman filter {word}" for word in words[:autopilot.MAX_REPLANS]
                           if word not in ENGINE_GOAL]
        self.assertEqual(len(asked), len(not_the_persons), asked)  # one question per such search that ran, no more
        for search, question in zip(not_the_persons, asked, strict=True):
            self.assertIn(search, question)
        self.assertEqual(len(runs.calls), 1 + autopilot.MAX_REPLANS)  # the first round and one per replan, no more
        self.assertEqual(runs.calls[1:], [[f"search you tube for kalman filter {word}", "play the second video"]
                                          for word in words[:autopilot.MAX_REPLANS]])
        replanned = [prompt for prompt in model.prompts if "Plan only the parts not done" in prompt]
        self.assertEqual(len(replanned), autopilot.MAX_REPLANS)
        self.assertIn("Not done: part 2", said)
        self.assertNotIn("Every part of the request was carried out", said)
