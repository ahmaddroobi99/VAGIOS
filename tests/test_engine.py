"""The autopilot's execution engine: verify, retry, replan, dependencies, decisions, unknown outcomes and approvals.

The model is scripted and the runs are a stand-in for the orchestrator that reports each step's state the way the
task store does ("verified", "failed", "running" for an unknown outcome, "pending" for not reached).
"""

from __future__ import annotations

import json
import time
import os
import stat
import tempfile
import unittest
from pathlib import Path

from tests.test_autonomy import Scripted, _plan
from voice_os.autopilot import Autopilot, Hooks
from voice_os.files import FileLibrary
from voice_os.runtime import plan


class Crash(BaseException):
    """Voice OS dying in the middle of a step: nothing after it runs, only what was on disk is left."""


class Runs:
    """Plays each phrase's scripted outcomes in order: "ok", "fail:<what was said>", "unknown", "approve" or "crash".

    ``stored`` stands for the task store on disk: each step's state as the orchestrator records it. A "crash" leaves
    that step "running" there, as the orchestrator marks a step before it runs, and stops everything.
    """

    def __init__(self, outcomes: dict[str, list[str]] | None = None) -> None:
        self.outcomes = {phrase: list(results) for phrase, results in (outcomes or {}).items()}
        self.calls: list[list[str]] = []
        self.stored: dict[str, tuple[str, list[str]]] = {}
        self.cancel = False

    def run_round(self, goal, phrases, tiers, run_id):
        self.calls.append(list(phrases))
        states = ["pending"] * len(phrases)
        said: list[str] = []
        status = "completed"
        for index, phrase in enumerate(phrases):
            queue = self.outcomes.get(phrase)
            result = queue.pop(0) if queue else "ok"
            if result == "ok":
                states[index] = "verified"
                said.append(f"{phrase.capitalize()}: done.")
                continue
            if result.startswith("fail:"):
                states[index] = "failed"
                said.append(f"Step {index + 1}, {phrase}: {result[5:]}")
                status = "failed"
            elif result == "unknown":
                states[index] = "running"
                said.append(f"Step {index + 1}, {phrase}: That timed out. I could not confirm it, so I stopped and "
                            "will not repeat it.")
                status = "failed"
            elif result == "approve":
                said.append(f"Say approve to {phrase}.")
                status = "awaiting_approval"
            elif result == "crash":
                states[index] = "running"
                self.stored[run_id] = ("running", states)
                raise Crash(phrase)
            break
        self.stored[run_id] = (status, states)
        return " ".join(said), status

    def hooks(self, observation: str = "Front window: Firefox, YouTube") -> Hooks:
        return Hooks(plan=lambda text: plan(text, FileLibrary(())), run_round=self.run_round,
                     observe=lambda: observation, cancelled=lambda: self.cancel,
                     inspect=lambda run_id: self.stored.get(run_id, ("", [])))


GOAL = "open youtube and play the second kalman filter tutorial"
FULL = _plan(["open youtube", "play the second kalman filter tutorial"],
             {"part": 1, "do": "open you tube"},
             {"part": 2, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]},
             {"part": 2, "do": "play the second video", "needs": ["s2"]})


class PlanTests(unittest.TestCase):
    def test_a_plan_that_drops_part_of_the_request_is_sent_back_with_the_gap_named(self):
        dropped = _plan(["open youtube", "play the second kalman filter tutorial"],
                        {"part": 1, "do": "open you tube"},
                        {"part": 1, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]})
        model = Scripted(dropped, FULL)
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start(GOAL)
        self.assertIn("no step carries out part 2: 'play the second kalman filter tutorial'", model.prompts[1])
        self.assertEqual(runs.calls, [["open you tube", "search you tube for kalman filter tutorials", "play the second video"]])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 3 steps."), said)

    def test_parts_that_lose_words_of_the_request_are_refused_and_the_person_hears_it(self):
        short = _plan(["open youtube"], {"part": 1, "do": "open you tube"})
        model = Scripted(short, short)
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start(GOAL)
        self.assertEqual(runs.calls, [])
        self.assertTrue(said.startswith("I could not plan that: the parts leave out words of the request: play, second"), said)


class RecoveryTests(unittest.TestCase):
    def test_a_passing_failure_of_a_repeatable_step_is_tried_once_more(self):
        runs = Runs({"open you tube": ["fail:YouTube did not open.", "ok"]})
        said = Autopilot(Scripted(FULL), runs.hooks()).start(GOAL)
        self.assertEqual(runs.calls, [["open you tube", "search you tube for kalman filter tutorials", "play the second video"],
                                      ["open you tube", "search you tube for kalman filter tutorials", "play the second video"]])
        self.assertTrue(said.endswith("checked: 2 parts, 3 steps."), said)

    def test_the_one_retry_waits_first_and_stop_during_the_wait_ends_the_run(self):
        from voice_os import autopilot

        old = autopilot.RETRY_WAIT_SECONDS
        autopilot.RETRY_WAIT_SECONDS = 0.3
        self.addCleanup(setattr, autopilot, "RETRY_WAIT_SECONDS", old)
        runs = Runs({"open you tube": ["fail:YouTube did not open.", "ok"]})
        start = time.monotonic()
        Autopilot(Scripted(FULL), runs.hooks()).start(GOAL)
        self.assertGreaterEqual(time.monotonic() - start, 0.3)
        self.assertEqual(len(runs.calls), 2)
        runs = Runs({"open you tube": ["fail:YouTube did not open.", "ok"]})
        hooks = runs.hooks()
        waits: list[int] = []

        def cancelled() -> bool:
            # Stop is said while the retry waits.
            waits.append(1)
            return len(runs.calls) >= 1 and len(waits) > 3

        hooks.cancelled = cancelled
        said = Autopilot(Scripted(FULL), hooks).start(GOAL)
        self.assertEqual(len(runs.calls), 1)
        self.assertIn("Stopped before trying it again.", said)

    def test_a_failure_that_will_not_pass_by_itself_is_replanned_for_the_parts_not_done(self):
        runs = Runs({"play the second video": ["fail:There are no results on this page to pick from."]})
        replan = {"steps": [{"id": "s1", "part": 2, "do": "search you tube for kalman filter tutorial"},
                            {"id": "s2", "part": 2, "do": "play the second video", "needs": ["s1"]}]}
        model = Scripted(FULL, replan)
        said = Autopilot(model, runs.hooks()).start(GOAL)
        self.assertIn("2. play the second kalman filter tutorial (not done)", model.prompts[1])
        self.assertIn("1. open youtube (done)", model.prompts[1])
        self.assertIn("There are no results on this page", model.prompts[1])
        self.assertEqual(runs.calls[1], ["search you tube for kalman filter tutorial", "play the second video"])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 4 steps."), said)

    def test_without_a_replan_the_steps_that_need_the_failed_one_wait_and_independent_ones_still_run(self):
        goal = "open youtube, play the second video, and tell me what windows are open"
        model = Scripted(_plan(["open youtube", "play the second video", "tell me what windows are open"],
                               {"part": 1, "do": "open you tube"},
                               {"part": 2, "do": "play the second video", "needs": ["s1"]},
                               {"part": 3, "do": "what windows are open"}),
                         {"say": "no idea"}, {"say": "still no idea"}, {"say": "no"}, {"say": "no"})
        runs = Runs({"open you tube": ["fail:Firefox is not installed."]})
        said = Autopilot(model, runs.hooks()).start(goal)
        self.assertEqual(runs.calls[-1], ["what windows are open"])
        self.assertNotIn(["play the second video"], runs.calls)
        self.assertIn("Not done: part 1, open youtube; part 2, play the second video.", said)
        # "what windows are open" ran in a later round, so resuming the failed round would run it again: not offered.
        self.assertNotIn("resume the task", said)

    def test_a_step_that_may_have_happened_is_never_repeated(self):
        runs = Runs({"search you tube for kalman filter tutorials": ["unknown"]})
        model = Scripted(FULL)
        said = Autopilot(model, runs.hooks()).start(GOAL)
        self.assertEqual(len(runs.calls), 1)
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("I will not repeat a step that may have happened", said)
        self.assertIn("Not done: part 2", said)

    def test_a_replan_may_not_repeat_a_step_that_changed_something(self):
        goal = "move my newest download to my documents folder and open my documents folder"
        model = Scripted(_plan(["move my newest download to my documents folder", "open my documents folder"],
                               {"part": 1, "do": "move my newest download to my documents folder"},
                               {"part": 2, "do": "open my documents folder", "needs": ["s1"]}),
                         {"steps": [{"id": "s1", "part": 1, "do": "move my newest download to my documents folder"},
                                    {"id": "s2", "part": 2, "do": "open my documents folder"}]},
                         {"steps": [{"id": "s1", "part": 2, "do": "open my documents folder"}]})
        runs = Runs({"open my documents folder": ["fail:The window would not come up.", "ok"]})
        said = Autopilot(model, runs.hooks()).start(goal)
        self.assertIn("already ran and must not run twice", model.prompts[2])
        self.assertEqual(runs.calls[-1], ["open my documents folder"])
        self.assertTrue(said.endswith("checked: 2 parts, 2 steps."), said)


class DecideAndApprovalTests(unittest.TestCase):
    def test_a_decision_is_made_from_what_is_on_the_screen_when_the_run_gets_there(self):
        goal = "find kalman filter talks on youtube and play the best one"
        model = Scripted(_plan(["find kalman filter talks on youtube", "play the best one"],
                               {"part": 1, "do": "search you tube for kalman filter talks"},
                               {"part": 2, "decide": "play the most relevant talk", "needs": ["s1"]}),
                         {"steps": [{"id": "d1", "do": "play the third video"}]})
        runs = Runs()
        said = Autopilot(model, runs.hooks(observation="Video results seen: 1. Cats | 2. Dogs | 3. Kalman filter talk")).start(goal)
        self.assertIn("Decide now: play the most relevant talk", model.prompts[1])
        self.assertIn("3. Kalman filter talk", model.prompts[1])
        self.assertEqual(runs.calls, [["search you tube for kalman filter talks"], ["play the third video"]])
        self.assertTrue(said.endswith("checked: 2 parts, 2 steps."), said)

    def test_a_step_that_needs_approve_pauses_the_plan_and_resume_takes_in_what_ran(self):
        goal = "close this window and tell me what windows are open"
        model = Scripted(_plan(["close this window", "tell me what windows are open"],
                               {"part": 1, "do": "close this window"},
                               {"part": 2, "do": "what windows are open", "needs": ["s1"]}))
        runs = Runs({"close this window": ["approve"]})
        pilot = Autopilot(model, runs.hooks())
        said = pilot.start(goal)
        self.assertEqual(said, "Say approve to close this window.")
        self.assertIsNotNone(pilot.paused)
        run_id = next(iter(runs.stored))
        runs.stored[run_id] = ("completed", ["verified", "verified"])
        said = pilot.resume("Closed it. Firefox and Mousepad are open.")
        self.assertEqual(said, "Closed it. Firefox and Mousepad are open. Every part of the request was carried out and "
                               "checked: 2 parts, 2 steps.")

    def test_stop_ends_the_run_between_steps(self):
        runs = Runs()
        runs.cancel = True
        self.assertEqual(Autopilot(Scripted(FULL), runs.hooks()).start(GOAL), "Stopped. Autopilot ended.")
        self.assertEqual(runs.calls, [])


class CheckAndLimitsTests(unittest.TestCase):
    def test_the_outcome_check_can_refute_a_part_and_one_replan_follows(self):
        goal = "organize my downloads folder"
        model = Scripted(_plan(["organize my downloads folder"], {"part": 1, "do": "open my downloads folder"}),
                         {"parts": [{"part": 1, "done": False, "why": "the folder was only opened"}], "say": "Not yet."},
                         {"steps": [{"id": "s1", "part": 1, "do": "move my newest download to my documents folder"}]},
                         {"parts": [{"part": 1, "done": True, "why": "a file was moved"}], "say": "I moved the newest file."})
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start(goal)
        self.assertIn("the folder was only opened", model.prompts[2])
        self.assertEqual(runs.calls, [["open my downloads folder"], ["move my newest download to my documents folder"]])
        # Asked once only: the second check is not a reason to replan again.
        self.assertEqual(len(model.prompts), 4)
        # Voice OS's own record first; the check model's remark after it, labelled as the model's (sec-s3).
        self.assertTrue(said.startswith("Move my newest download to my documents folder: done."), said)
        # The part was redone by the new steps, so it counts as done (it stayed "not done" before 2026-11-01).
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 1 part, 2 steps. The "
                                      "checking model's own words, not a record of what ran: I moved the newest file."),
                        said)

    def test_a_part_that_asks_for_three_summaries_is_not_done_with_one(self):
        # Live, 2026-11-01: the second result failed, a replan wrote into Mousepad instead, and the run said all three
        # parts were done with one page summarized.
        goal = "search the web for robot simulation, summarize three relevant findings, and save the summary to a text file"
        parts = ["search the web for robot simulation", "summarize three relevant findings",
                 "save the summary to a text file"]
        first = _plan(parts, {"part": 1, "do": "search the web for robot simulation"},
                      {"part": 2, "do": "open the first result", "needs": ["s1"]},
                      {"part": 2, "do": "summarize this page", "needs": ["s2"]},
                      {"part": 3, "do": "save the summary to a text file called robot notes", "needs": ["s3"]})
        mousepad = {"steps": [{"id": "s1", "part": 2, "do": "open mousepad"},
                              {"id": "s2", "part": 2, "do": "write a short explanation of robot simulation", "needs": ["s1"]},
                              {"id": "s3", "part": 3, "do": "save the summary to a text file called robot notes two"}]}
        more = {"steps": [{"id": "s1", "part": 2, "do": "open the second result"},
                          {"id": "s2", "part": 2, "do": "summarize this page", "needs": ["s1"]},
                          {"id": "s3", "part": 2, "do": "open the third result", "needs": ["s2"]},
                          {"id": "s4", "part": 2, "do": "summarize this page", "needs": ["s3"]},
                          {"id": "s5", "part": 3, "do": "save the summary to a text file called robot notes two",
                           "needs": ["s4"]}]}
        model = Scripted(first, {"parts": [{"part": 2, "done": True}], "say": "All done."}, mousepad, more,
                         {"parts": [], "say": "Three pages summarized and saved."})
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start(goal)
        self.assertIn("only 1 of 3 pages were summarized", model.prompts[2])
        self.assertIn("no registered capability", model.prompts[3])
        self.assertEqual(runs.calls[-1], ["open the second result", "summarize this page", "open the third result",
                                          "summarize this page", "save the summary to a text file called robot notes two"])
        self.assertTrue(said.endswith("checked: 3 parts, 9 steps. The checking model's own words, not a record of "
                                      "what ran: Three pages summarized and saved."), said)

    def test_a_decision_that_cannot_be_made_is_replanned(self):
        # Live, 2026-11-01: "choose a filename for the summary file" failed and the save after it was only skipped.
        goal = "summarize this page and save the summary to a text file"
        model = Scripted(_plan(["summarize this page", "save the summary to a text file"],
                               {"part": 1, "do": "summarize this page"},
                               {"part": 2, "decide": "choose a filename for the summary file", "needs": ["s1"]},
                               {"part": 2, "do": "open my documents folder", "needs": ["s2"]}),
                         {"steps": [{"id": "d1", "do": "create a text file called notes"}]},
                         {"steps": [{"id": "d1", "do": "create a text file called notes"}]},
                         {"steps": [{"id": "s1", "part": 2, "do": "save the summary to a text file called page notes"}]})
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start(goal)
        self.assertIn("the summaries are saved with: save the summary to a text file called <name>", model.prompts[2])
        self.assertIn("could not decide", model.prompts[3])
        self.assertEqual(runs.calls, [["summarize this page"], ["save the summary to a text file called page notes"]])
        self.assertTrue(said.endswith("checked: 2 parts, 2 steps."), said)

    def test_the_final_check_sees_the_end_of_long_replies(self):
        # Live, 2026-11-01: three long summaries pushed "Made the file …" out of the check's evidence, and the check
        # judged the saved file not saved.
        goal = "summarize this page and save the summary to a text file"
        model = Scripted(_plan(["summarize this page", "save the summary to a text file"],
                               {"part": 1, "do": "summarize this page"},
                               {"part": 2, "do": "save the summary to a text file called notes", "needs": ["s1"]}))
        runs = Runs()
        long_reply = "A page summary. " * 200 + "Made the file notes.txt in Documents with 1 summary."
        runs.run_round = lambda goal, phrases, tiers, run_id: (runs.stored.__setitem__(run_id, ("completed", ["verified"] * len(phrases)))
                                                              or (long_reply, "completed"))
        Autopilot(model, runs.hooks()).start(goal)
        self.assertIn("Made the file notes.txt in Documents with 1 summary.", model.prompts[-1])

    def test_fewer_summaries_than_asked_are_said_when_no_replan_is_left(self):
        goal = "summarize three relevant findings"
        model = Scripted(_plan([goal], {"part": 1, "do": "open the first result"},
                               {"part": 1, "do": "summarize this page", "needs": ["s1"]}),
                         {"parts": []}, {"say": "no plan"}, {"say": "no plan"})
        said = Autopilot(model, Runs().hooks()).start(goal)
        self.assertIn("Not done: part 1, summarize three relevant findings (only 1 of 3 pages were summarized).", said)

    def test_a_refuted_part_is_reported_with_the_reason_when_no_replan_is_left(self):
        model = Scripted(_plan(["organize my downloads folder"], {"part": 1, "do": "open my downloads folder"}),
                         {"parts": [{"part": 1, "done": False, "why": "the folder was only opened"}]},
                         {"say": "no plan"}, {"say": "no plan"})
        said = Autopilot(model, Runs().hooks()).start("organize my downloads folder")
        self.assertIn("Not done: part 1, organize my downloads folder (the checking model says: the folder was only opened).", said)

    def test_parts_no_command_can_do_are_said_and_never_faked(self):
        model = Scripted({"parts": ["open firefox", "complete this form"],
                          "steps": [{"id": "s1", "part": 1, "do": "open firefox"}],
                          "cannot": [{"part": 2, "why": "I need the values from you"}]})
        runs = Runs()
        said = Autopilot(model, runs.hooks()).start("open firefox and complete this form")
        self.assertEqual(runs.calls, [["open firefox"]])
        self.assertIn("Not done: part 2, complete this form (I need the values from you).", said)
        only = Scripted({"parts": ["build a website"], "steps": [],
                         "cannot": [{"part": 1, "why": "no command writes or serves a website"}]})
        self.assertEqual(Autopilot(only, Runs().hooks()).start("build a website"),
                         "I cannot do that: I cannot do: build a website (no command writes or serves a website).")

    def test_unregistered_fix_jobs_and_copied_patterns_are_refused_but_registered_decisions_run(self):
        from voice_os.autopilot import check_step

        fixed = check_step({"do": "fix the failing tests"}, lambda text: plan(text, FileLibrary(())))
        self.assertIsInstance(fixed, str)
        self.assertIn("no registered capability", fixed)
        model = Scripted(_plan(["open my repository"], {"part": 1, "do": "find my name repository"}),
                         _plan(["open my repository"], {"part": 1, "decide": "go to my repositories"}))
        runs = Runs()
        Autopilot(model, runs.hooks()).start("open my repository")
        self.assertIn("copies a pattern", model.prompts[1])
        self.assertEqual(runs.calls, [["go to my repositories"]])


if __name__ == "__main__":
    unittest.main()


class OutcomeTests(unittest.TestCase):
    """FLOW-006: the final reply keeps apart what was done and checked, failed, not confirmed, blocked, skipped and
    not run, from the steps' own states."""

    def test_a_mixed_outcome_is_said_group_by_group(self):
        goal = ("open my documents folder, open youtube and play the second video, complete this form, search youtube "
                "for kalman filter tutorials and tell me what windows are open")
        plan = {"parts": ["open my documents folder", "open youtube and play the second video", "complete this form",
                          "search youtube for kalman filter tutorials", "tell me what windows are open"],
                "steps": [{"id": "s1", "part": 1, "do": "open my documents folder"},
                          {"id": "s2", "part": 2, "do": "open you tube"},
                          {"id": "s3", "part": 2, "do": "play the second video", "needs": ["s2"]},
                          {"id": "s4", "part": 4, "do": "search you tube for kalman filter tutorials"},
                          {"id": "s5", "part": 5, "do": "what windows are open"}],
                "cannot": [{"part": 3, "why": "I need the values from you"}]}
        runs = Runs({"open you tube": ["fail:Firefox is not installed."],
                     "search you tube for kalman filter tutorials": ["unknown"]})
        said = Autopilot(Scripted(plan, {"say": "no"}, {"say": "no"}), runs.hooks()).start(goal)
        self.assertEqual(runs.calls, [["open my documents folder", "open you tube", "play the second video",
                                       "search you tube for kalman filter tutorials", "what windows are open"],
                                      ["search you tube for kalman filter tutorials", "what windows are open"]])
        self.assertIn("I will not repeat a step that may have happened", said)
        closing = said[said.index("Not done:"):]
        self.assertEqual(closing,
                         "Not done: part 2, open youtube and play the second video; part 3, complete this form (I need "
                         "the values from you); part 4, search youtube for kalman filter tutorials; part 5, tell me "
                         "what windows are open. "
                         "Done and checked: 1 of 5 steps. "
                         "Failed: open you tube. "
                         "Not confirmed, so it may have happened: search you tube for kalman filter tutorials. "
                         "Blocked, no command can do part 3. "
                         "Skipped, because it needs a step that failed: play the second video. "
                         "Not run: what windows are open.")
        # No "Say resume the task to try again.": the plan went on past the failed step's round. Resuming the last
        # round, as the reply says, starts at the step that may have happened and asks first.

    def test_a_plan_that_is_all_done_says_only_that(self):
        said = Autopilot(Scripted(FULL), Runs().hooks()).start(GOAL)
        self.assertTrue(said.endswith("Open you tube: done. Search you tube for kalman filter tutorials: done. Play the "
                                      "second video: done. Every part of the request was carried out and checked: 2 "
                                      "parts, 3 steps."), said)
        for word in ("Failed", "Skipped", "Blocked", "Not run", "Not confirmed"):
            self.assertNotIn(word, said)

    def test_a_refused_approve_ends_the_plan_with_its_account(self):
        goal = "open youtube, close this window and tell me what windows are open"
        plan = _plan(["open youtube", "close this window", "tell me what windows are open"],
                     {"part": 1, "do": "open you tube"},
                     {"part": 2, "do": "close this window"},
                     {"part": 3, "do": "what windows are open", "needs": ["s2"]})
        runs = Runs({"close this window": ["approve"]})
        pilot = Autopilot(Scripted(plan), runs.hooks())
        pilot.store = Path(tempfile.mkdtemp()) / "autopilot.json"
        pilot.start(goal)
        # "reject": the orchestrator marks the waiting step skipped and the task cancelled.
        run_id = next(iter(runs.stored))
        runs.stored[run_id] = ("cancelled", ["verified", "skipped", "pending"])
        self.assertEqual(pilot.refused(), "Done and checked: 1 of 3 steps. Blocked, not approved: close this window. "
                                          "Not run: what windows are open.")
        self.assertEqual((pilot.paused, pilot.last.state), (None, "cancelled"))
        self.assertFalse(pilot.store.exists())
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")

    def test_through_the_actor_reject_ends_the_plan_with_what_was_done_and_not(self):
        from tests.test_browse import BrowserScreen
        from tests.test_controls import _actor
        from tests.test_windows import WindowDesk

        desk = WindowDesk()
        actor = _actor(desk, screen=BrowserScreen(desk, {}))
        actor.autopilot.model = Scripted(_plan(["tell me what windows are open", "close this window"],
                                               {"part": 1, "do": "what windows are open"},
                                               {"part": 2, "do": "close this window"}))
        self.assertIn("Say approve to close", actor.accept("autopilot tell me what windows are open and close this window"))
        said = actor.accept("reject")
        self.assertTrue(said.endswith("Autopilot ended. Done and checked: 1 of 2 steps. Blocked, not approved: close "
                                      "this window."), said)
        self.assertIsNone(actor.autopilot.paused)

    def test_through_the_actor_the_approved_last_step_is_said_once(self):
        import voice_os.windows as windows
        from tests.test_browse import BrowserScreen
        from tests.test_controls import _actor
        from tests.test_windows import WindowDesk

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2
        desk = WindowDesk()
        actor = _actor(desk, screen=BrowserScreen(desk, {}))
        actor.autopilot.model = Scripted(_plan(["tell me what windows are open", "close this window"],
                                               {"part": 1, "do": "what windows are open"},
                                               {"part": 2, "do": "close this window"}))
        actor.accept("autopilot tell me what windows are open and close this window")
        # Before 2026-11-02: "Closed the Firefox window. Closed the Firefox window. Every part of ...".
        self.assertEqual(actor.accept("approve"), "Closed the Firefox window. Every part of the request was carried "
                                                  "out and checked: 2 parts, 2 steps.")

    def test_an_approved_step_that_could_not_be_confirmed_is_said_as_may_have_happened_and_never_offered_again(self):
        from tests.test_clicks import _setup, _word

        desk, _wid, actor = _setup([_word("Download", 400, 500, 1)], "navigator firefox_firefox",
                                   "Get the app - Mozilla Firefox")
        actor.autopilot.model = Scripted(_plan(["click download", "then tell me what windows are open"],
                                               {"part": 1, "do": "click download"},
                                               {"part": 2, "do": "what windows are open", "needs": ["s1"]}),
                                         {"say": "no"}, {"say": "no"}, {"say": "no"}, {"say": "no"})
        actor.accept("autopilot click download then tell me what windows are open")
        # The click happens, but nothing visible changes: it may have happened.
        said = actor.accept("approve submit")
        self.assertEqual(len(desk.clicks), 1)
        self.assertIn("Not confirmed, so it may have happened: click download.", said)
        # Before 2026-11-02 this said "Failed: click download. ... Say resume the task to try again.", and that
        # resume offered the click as not started, so a second approve submit downloaded it twice.
        self.assertNotIn("Failed:", said)
        self.assertNotIn("Say resume the task to try again.", said)
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("failed", ["running", "pending"]))
        self.assertIn("Step 1, click download, was running when it stopped and may have happened; check it first.",
                      actor.accept("resume the task"))
        self.assertEqual(len(desk.clicks), 1)

    def _failing_actor(self, plan):
        """An actor whose steps succeed, except "play the second video", which fails the first time it runs."""
        from tests.test_browse import BrowserScreen
        from tests.test_controls import _actor
        from tests.test_windows import WindowDesk

        desk = WindowDesk()
        actor = _actor(desk, screen=BrowserScreen(desk, {}))
        actor.autopilot.model = Scripted(plan)
        ran: list[str] = []

        def run(step):
            ran.append(step)
            if step == "play the second video" and ran.count(step) == 1:
                return "There is no list of videos here.", [{"capability": "pick_result", "verified": False,
                                                              "evidence": "no results"}]
            return f"{step.capitalize()}: done.", [{"capability": "step", "verified": True, "evidence": "seen"}]

        actor.orchestrator.hooks.run = run
        return actor, ran

    def test_resume_never_runs_again_a_step_the_plan_already_ran_after_a_failure(self):
        goal = "tell me what windows are open, play the second video and open my documents folder"
        actor, ran = self._failing_actor(_plan(["tell me what windows are open", "play the second video",
                                                "open my documents folder"],
                                               {"part": 1, "do": "what windows are open"},
                                               {"part": 2, "do": "play the second video"},
                                               {"part": 3, "do": "open my documents folder"}))
        said = actor.accept(f"autopilot {goal}")
        self.assertEqual(ran, ["what windows are open", "play the second video", "open my documents folder"])
        self.assertIn("Failed: play the second video.", said)
        # The plan went on past the failed round, so resuming that round would open the folder a second time.
        self.assertNotIn("resume the task", said)
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")
        self.assertEqual(ran.count("open my documents folder"), 1)

    def test_resume_tries_again_the_failed_step_and_what_waited_for_it_when_the_plan_ended_there(self):
        goal = "tell me what windows are open, play the second video and open my documents folder"
        actor, ran = self._failing_actor(_plan(["tell me what windows are open", "play the second video",
                                                "open my documents folder"],
                                               {"part": 1, "do": "what windows are open"},
                                               {"part": 2, "do": "play the second video"},
                                               {"part": 3, "do": "open my documents folder", "needs": ["s2"]}))
        said = actor.accept(f"autopilot {goal}")
        self.assertEqual(ran, ["what windows are open", "play the second video"])
        self.assertTrue(said.endswith("Skipped, because it needs a step that failed: open my documents folder. Say "
                                      "resume the task to try again."), said)
        self.assertIn("Next is step 2, play the second video.", actor.accept("resume the task"))
        actor.accept("approve")
        self.assertEqual(ran, ["what windows are open", "play the second video", "play the second video",
                               "open my documents folder"])


class PauseAndStateTests(unittest.TestCase):
    def test_pause_holds_the_plan_between_steps_and_continue_runs_the_rest(self):
        runs = Runs()
        paused = [False]
        hooks = runs.hooks()
        original = hooks.run_round

        def run_round(goal, phrases, tiers, run_id):
            said = original(goal, phrases[:1], tiers[:1], run_id)
            paused[0] = True  # the person pressed Pause while the first step ran
            return said

        hooks.run_round = run_round
        hooks.paused = lambda: paused[0]
        import voice_os.autopilot as autopilot

        old = autopilot.SEGMENT
        autopilot.SEGMENT = 1
        self.addCleanup(setattr, autopilot, "SEGMENT", old)
        pilot = Autopilot(Scripted(FULL), hooks)
        said = pilot.start(GOAL)
        self.assertEqual(said, "Paused the plan after 1 of 3 steps. Resume listening, then say continue the plan, or stop.")
        self.assertEqual(pilot.last.state, "paused")
        self.assertIn("open you tube (done); search you tube for kalman filter tutorials (paused)", pilot.progress())
        self.assertIn("Resume listening first", pilot.continue_plan())
        paused[0] = False
        hooks.run_round = original
        said = pilot.continue_plan()
        self.assertTrue(said.endswith("checked: 2 parts, 3 steps."), said)
        self.assertEqual(pilot.last.state, "completed")
        self.assertEqual([event for _id, event in pilot.last.history], ["verified", "verified", "verified"])
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")

    def test_a_failed_plan_ends_failed_and_its_history_says_why(self):
        runs = Runs({"open you tube": ["fail:Firefox is not installed."]})
        model = Scripted(FULL, {"say": "no"}, {"say": "no"}, {"say": "no"}, {"say": "no"})
        pilot = Autopilot(model, runs.hooks())
        pilot.start(GOAL)
        self.assertEqual(pilot.last.state, "failed")
        self.assertIn(("s1", "failed (failed)"), pilot.last.history)


class RestartTests(unittest.TestCase):
    """MEM-007, PLN-006, NFR-011: the plan file is whole after a crash, and a restart never repeats blind."""

    GOAL = "open youtube, open my documents folder and tell me what windows are open"
    PLAN = _plan(["open youtube", "open my documents folder", "tell me what windows are open"],
                 {"part": 1, "do": "open you tube"},
                 {"part": 2, "do": "open my documents folder"},
                 {"part": 3, "do": "what windows are open"})

    def _store(self) -> Path:
        return Path(tempfile.mkdtemp()) / "state" / "autopilot.json"

    def _crashed(self, outcomes: dict[str, list[str]]) -> tuple[Runs, Path]:
        """A plan that was running when Voice OS died at the step scripted "crash"."""
        runs, store = Runs(outcomes), self._store()
        first = Autopilot(Scripted(self.PLAN), runs.hooks())
        first.store = store
        with self.assertRaises(Crash):
            first.start(self.GOAL)
        return runs, store

    def _restart(self, runs: Runs, store: Path, outcomes: dict[str, list[str]] | None = None):
        """A new Voice OS: nothing in memory; the plan file and the task store are what is left on disk."""
        later = Runs(outcomes)
        later.stored = runs.stored
        asked: list[tuple[str, object]] = []
        hooks = later.hooks()
        hooks.ask = lambda question, action: asked.append((question, action)) or question
        announced: list[str] = []
        hooks.announce = announced.append
        pilot = Autopilot(Scripted(), hooks)
        pilot.store = store
        return pilot, later, asked, announced

    def test_the_round_is_on_disk_before_its_first_step_runs_and_the_file_is_600(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        data = json.loads(store.read_text(encoding="utf-8"))
        self.assertEqual((data["state"], data["position"], data["done"]), ("running", 0, []))
        self.assertEqual(data["inflight"]["steps"], ["s1", "s2", "s3"])
        self.assertEqual(stat.S_IMODE(store.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(store.parent.stat().st_mode), 0o700)

    def test_after_every_step_the_file_holds_its_outcome(self):
        import voice_os.autopilot as autopilot

        old = autopilot.SEGMENT
        autopilot.SEGMENT = 1
        self.addCleanup(setattr, autopilot, "SEGMENT", old)
        store = self._store()
        runs = Runs()
        seen: list[tuple[list[str], list[str]]] = []
        hooks = runs.hooks()
        original = hooks.run_round

        def run_round(goal, phrases, tiers, run_id):
            data = json.loads(store.read_text(encoding="utf-8"))
            seen.append((data["done"], data["inflight"]["steps"]))
            return original(goal, phrases, tiers, run_id)

        hooks.run_round = run_round
        pilot = Autopilot(Scripted(self.PLAN), hooks)
        pilot.store = store
        said = pilot.start(self.GOAL)
        self.assertEqual(seen, [([], ["s1"]), (["s1"], ["s2"]), (["s1", "s2"], ["s3"])])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 3 parts, 3 steps."), said)
        # A plan that is done keeps no file.
        self.assertFalse(store.exists())

    def test_a_paused_plan_survives_a_restart_and_goes_on_from_the_first_step_not_done(self):
        import voice_os.autopilot as autopilot

        old = autopilot.SEGMENT
        autopilot.SEGMENT = 1
        self.addCleanup(setattr, autopilot, "SEGMENT", old)
        runs, store, paused = Runs(), self._store(), [False]
        hooks = runs.hooks()
        original = hooks.run_round

        def run_round(goal, phrases, tiers, run_id):
            said = original(goal, phrases, tiers, run_id)
            paused[0] = True  # the person pressed Pause while the first step ran
            return said

        hooks.run_round = run_round
        hooks.paused = lambda: paused[0]
        first = Autopilot(Scripted(self.PLAN), hooks)
        first.store = store
        self.assertEqual(first.start(self.GOAL), "Paused the plan after 1 of 3 steps. Resume listening, then say "
                                                  "continue the plan, or stop.")
        data = json.loads(store.read_text(encoding="utf-8"))
        self.assertEqual((data["state"], data["done"], data["inflight"]), ("paused", ["s1"], None))
        pilot, later, asked, _announced = self._restart(runs, store)
        said = pilot.continue_plan()
        self.assertEqual((later.calls, asked), ([["open my documents folder"], ["what windows are open"]], []))
        self.assertTrue(said.endswith("checked: 3 parts, 3 steps."), said)
        self.assertFalse(store.exists())

    def test_a_crash_between_running_and_the_outcome_stops_and_asks_before_repeating(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        pilot, later, asked, _announced = self._restart(runs, store)
        said = pilot.continue_plan()
        self.assertEqual(said, f"Plan: {self.GOAL}. 1 of 3 steps are done. Step 2, open my documents folder, was "
                               "running when it stopped and may have happened; check it first. Say approve to continue "
                               "from step 2, or reject.")
        self.assertEqual(later.calls, [])
        # Rejected (the action is never run): nothing runs, and the same question comes back later.
        self.assertTrue(store.exists())
        self.assertEqual(pilot.continue_plan(), said)
        self.assertEqual(later.calls, [])
        # Approved after checking: on from step 2; step 1, verified before the crash, does not run again.
        _question, action = asked[-1]
        said = action()
        self.assertEqual(later.calls, [["open my documents folder", "what windows are open"]])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 3 parts, 3 steps."), said)
        self.assertFalse(store.exists())
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")

    def test_a_step_that_only_reads_runs_again_after_a_restart_and_the_person_hears_why(self):
        runs, store = self._crashed({"what windows are open": ["crash"]})
        pilot, later, asked, announced = self._restart(runs, store)
        said = pilot.continue_plan()
        self.assertEqual(asked, [])
        self.assertEqual(later.calls, [["what windows are open"]])
        self.assertIn("Step 3, what windows are open may have happened before the restart. It is safe to repeat, so I "
                      "run it again.", announced)
        self.assertTrue(said.endswith("checked: 3 parts, 3 steps."), said)

    def test_a_step_that_changes_something_is_never_repeated_by_itself_though_the_registry_calls_it_idempotent(self):
        # The registry marks these idempotent (its default), yet each run changes something more: another tab
        # closed, one page further back, the next video, ten more seconds, another window minimized, louder.
        for phrase in ("close this tab", "go back", "next video", "skip ahead", "minimize this window", "turn it up"):
            with self.subTest(phrase=phrase):
                goal = f"{phrase} and tell me what windows are open"
                plan = _plan([phrase, "tell me what windows are open"],
                             {"part": 1, "do": phrase},
                             {"part": 2, "do": "what windows are open"})
                runs, store = Runs({phrase: ["crash"]}), self._store()
                first = Autopilot(Scripted(plan), runs.hooks())
                first.store = store
                with self.assertRaises(Crash):
                    first.start(goal)
                pilot, later, asked, announced = self._restart(runs, store)
                said = pilot.continue_plan()
                self.assertEqual(later.calls, [])
                self.assertEqual(said, f"Plan: {goal}. 0 of 2 steps are done. Step 1, {phrase}, was running when it "
                                       "stopped and may have happened; check it first. Say approve to continue from "
                                       "step 1, or reject.")
                self.assertEqual(len(asked), 1)
                self.assertFalse(any("safe to repeat" in line for line in announced), announced)

    def test_with_no_record_of_the_round_every_step_of_it_may_have_happened(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        runs.stored.clear()  # the task store lost the run ("forget tasks", or a store kept in memory)
        pilot, later, asked, _announced = self._restart(runs, store)
        said = pilot.continue_plan()
        self.assertEqual(said, f"Plan: {self.GOAL}. 0 of 3 steps are done. These were running when it stopped and "
                               "may have happened: step 1, open you tube; step 2, open my documents folder; step 3, "
                               "what windows are open. Check them first. Say approve to continue from step 1, or "
                               "reject.")
        self.assertEqual(later.calls, [])

    def test_a_failed_step_in_the_cut_off_round_is_not_run_again_and_what_needs_it_is_skipped(self):
        plan = _plan(["open youtube", "play the second video"],
                     {"part": 1, "do": "open you tube"},
                     {"part": 2, "do": "play the second video", "needs": ["s1"]})
        runs, store = Runs(), self._store()
        first = Autopilot(Scripted(plan), runs.hooks())
        first.store = store

        def run_round(goal, phrases, tiers, run_id):
            # The first step failed and was recorded; Voice OS died while it asked the model for a new plan.
            runs.stored[run_id] = ("failed", ["failed", "pending"])
            raise Crash("replanning")

        first.hooks.run_round = run_round
        with self.assertRaises(Crash):
            first.start("open youtube and play the second video")
        pilot, later, _asked, _announced = self._restart(runs, store)
        said = pilot.continue_plan()
        self.assertEqual(later.calls, [])
        self.assertIn("Not done: part 1, open youtube; part 2, play the second video.", said)

    def test_a_plan_waiting_for_approve_goes_on_after_a_restart_without_repeating_what_ran(self):
        goal = "open youtube, close this window and tell me what windows are open"
        plan = _plan(["open youtube", "close this window", "tell me what windows are open"],
                     {"part": 1, "do": "open you tube"},
                     {"part": 2, "do": "close this window"},
                     {"part": 3, "do": "what windows are open"})
        runs, store = Runs({"close this window": ["approve"]}), self._store()
        first = Autopilot(Scripted(plan), runs.hooks())
        first.store = store
        self.assertEqual(first.start(goal), "Open you tube: done. Say approve to close this window.")
        self.assertEqual(json.loads(store.read_text(encoding="utf-8"))["state"], "waiting")
        # Voice OS restarts before the approve: the approval is gone, the steps before it ran.
        pilot, later, _asked, _announced = self._restart(runs, store, {"close this window": ["approve"]})
        self.assertEqual(pilot.continue_plan(), "Say approve to close this window.")
        self.assertEqual(later.calls, [["close this window", "what windows are open"]])
        # While that approve waits, the plan is not started a second time.
        self.assertEqual(pilot.continue_plan(), "Say approve or reject the current action first.")
        self.assertEqual(len(later.calls), 1)

    def test_a_plan_that_ended_is_never_offered_for_resume(self):
        # Failed: before 2026-11-02 the file was kept and "continue the plan" ran it again after a restart.
        runs, store = Runs({"play the second video": ["fail:There is no list of videos here."]}), self._store()
        failed = Autopilot(Scripted(FULL, {"say": "no"}, {"say": "no"}, {"say": "no"}, {"say": "no"}), runs.hooks())
        failed.store = store
        self.assertIn("Not done", failed.start(GOAL))
        self.assertEqual(failed.last.state, "failed")
        self.assertFalse(store.exists())
        self.assertEqual(failed.continue_plan(), "There is no paused plan.")
        pilot, later, _asked, _announced = self._restart(runs, store)
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")
        # Completed and stopped plans keep no file either.
        done = Autopilot(Scripted(FULL), Runs().hooks())
        done.store = store
        self.assertTrue(done.start(GOAL).endswith("checked: 2 parts, 3 steps."))
        self.assertFalse(store.exists())
        stopped_runs = Runs()
        stopped = Autopilot(Scripted(FULL), stopped_runs.hooks())
        stopped.store = store
        stopped_runs.cancel = True
        self.assertEqual(stopped.start(GOAL), "Stopped. Autopilot ended.")
        self.assertFalse(store.exists())
        self.assertEqual(later.calls, [])

    def test_a_stale_file_of_an_ended_or_older_plan_is_removed_not_continued(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        data = json.loads(store.read_text(encoding="utf-8"))
        for stale in ({**data, "state": "failed"}, {**data, "state": "completed"}, {**data, "state": "planned"},
                      {key: value for key, value in data.items() if key != "format"}):
            with self.subTest(state=stale.get("state"), format=stale.get("format")):
                store.write_text(json.dumps(stale), encoding="utf-8")
                pilot, later, asked, _announced = self._restart(runs, store)
                self.assertEqual(pilot.continue_plan(), "There is no paused plan.")
                self.assertFalse(store.exists())
                self.assertEqual((later.calls, asked), ([], []))

    def test_a_new_plan_replaces_the_old_file(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        goal = "close this window and tell me what windows are open"
        plan = _plan(["close this window", "tell me what windows are open"],
                     {"part": 1, "do": "close this window"},
                     {"part": 2, "do": "what windows are open", "needs": ["s1"]})
        later = Runs({"close this window": ["approve"]})
        pilot = Autopilot(Scripted(plan), later.hooks())
        pilot.store = store
        self.assertEqual(pilot.start(goal), "Say approve to close this window.")
        self.assertEqual(json.loads(store.read_text(encoding="utf-8"))["goal"], goal)

    def test_a_goal_that_cannot_be_planned_leaves_the_kept_plan_as_it_was(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        before = store.read_text(encoding="utf-8")
        pilot, later, _asked, _announced = self._restart(runs, store)
        short = _plan(["open youtube"], {"part": 1, "do": "open you tube"})
        pilot.model = Scripted(short, short)
        self.assertTrue(pilot.start(GOAL).startswith("I could not plan that"))
        self.assertEqual(store.read_text(encoding="utf-8"), before)
        self.assertIn("may have happened", pilot.continue_plan())
        self.assertEqual(later.calls, [])

    def test_approving_the_question_after_a_new_plan_replaced_that_plan_runs_nothing_of_it(self):
        runs, store = self._crashed({"open my documents folder": ["crash"]})
        pilot, later, asked, _announced = self._restart(runs, store)
        self.assertIn("may have happened", pilot.continue_plan())
        pilot.model = Scripted(FULL)
        self.assertTrue(pilot.start(GOAL).endswith("checked: 2 parts, 3 steps."))
        ran = list(later.calls)
        _question, action = asked[-1]
        self.assertEqual(action(), "That plan was replaced, so I did not continue it.")
        self.assertEqual(later.calls, ran)
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")

    def test_a_new_plan_replaces_a_plan_paused_in_memory(self):
        runs = Runs()
        paused = [False]
        hooks = runs.hooks()
        original = hooks.run_round

        def run_round(goal, phrases, tiers, run_id):
            said = original(goal, phrases, tiers, run_id)
            paused[0] = True
            return said

        hooks.run_round = run_round
        hooks.paused = lambda: paused[0]
        import voice_os.autopilot as autopilot

        old = autopilot.SEGMENT
        autopilot.SEGMENT = 1
        self.addCleanup(setattr, autopilot, "SEGMENT", old)
        store = self._store()
        pilot = Autopilot(Scripted(FULL, _plan(["tell me what windows are open"],
                                               {"part": 1, "do": "what windows are open"})), hooks)
        pilot.store = store
        self.assertTrue(pilot.start(GOAL).startswith("Paused the plan after 1 of 3 steps."))
        self.assertIsNotNone(pilot.held)
        paused[0] = False
        hooks.run_round = original
        self.assertTrue(pilot.start("tell me what windows are open").endswith("checked: 1 part, 1 step."))
        self.assertIsNone(pilot.held)
        self.assertFalse(store.exists())
        self.assertEqual(pilot.continue_plan(), "There is no paused plan.")

    def test_a_failed_save_keeps_the_last_whole_file_and_the_plan_goes_on(self):
        from unittest import mock

        import voice_os.paths

        replace = os.replace
        calls: list[str] = []

        def failing(source, target):
            calls.append(str(target))
            if len(calls) > 1:
                raise OSError(28, "No space left on device")
            return replace(source, target)

        runs, store = Runs({"close this window": ["approve"]}), self._store()
        pilot = Autopilot(Scripted(_plan(["open youtube", "close this window"],
                                         {"part": 1, "do": "open you tube"},
                                         {"part": 2, "do": "close this window", "needs": ["s1"]})), runs.hooks())
        pilot.store = store
        with mock.patch.object(voice_os.paths.os, "replace", side_effect=failing):
            self.assertEqual(pilot.start("open youtube and close this window"),
                             "Open you tube: done. Say approve to close this window.")
        self.assertGreater(len(calls), 1)
        # The first save stands whole; the later ones failed and left no temporary file.
        data = json.loads(store.read_text(encoding="utf-8"))
        self.assertEqual((data["state"], data["inflight"]["steps"]), ("running", ["s1", "s2"]))
        self.assertEqual([item.name for item in store.parent.iterdir()], ["autopilot.json"])

    def test_through_the_actor_a_restart_asks_first_and_the_step_still_asks_its_own_approve(self):
        import voice_os.windows as windows
        from tests.test_browse import BrowserScreen
        from tests.test_controls import _actor
        from tests.test_windows import WindowDesk

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2
        folder = Path(tempfile.mkdtemp())
        tasks, store = folder / "tasks.sqlite3", folder / "autopilot.json"
        goal = "tell me what windows are open and close this window"
        desk = WindowDesk()
        first = _actor(desk, screen=BrowserScreen(desk, {}), tasks=tasks)
        first.autopilot.model = Scripted(_plan(["tell me what windows are open", "close this window"],
                                               {"part": 1, "do": "what windows are open"},
                                               {"part": 2, "do": "close this window"}))
        first.autopilot.store = store
        run = first.orchestrator.hooks.run

        def dies_at_the_close(step):
            if step == "close this window":
                raise Crash(step)
            return run(step)

        first.orchestrator.hooks.run = dies_at_the_close
        with self.assertRaises(Crash):
            first.accept(f"autopilot {goal}")
        # A new Voice OS on the same files: the task store marks the run interrupted; the plan file is kept.
        desk = WindowDesk()
        second = _actor(desk, screen=BrowserScreen(desk, {}), tasks=tasks)
        second.autopilot.store = store
        said = second.accept("continue the plan")
        self.assertEqual(said, f"Plan: {goal}. 1 of 2 steps are done. Step 2, close this window, was running when it "
                               "stopped and may have happened; check it first. Say approve to continue from step 2, "
                               "or reject.")
        self.assertEqual(second.runtime.audit.records, [])
        open_windows = desk.stacking()
        # This approve continues the plan; it is not the close's own approve.
        said = second.accept("approve")
        self.assertIn("Say approve to close", said)
        self.assertEqual(desk.stacking(), open_windows)
        self.assertIsNotNone(second.autopilot.paused)
        waiting = second.tasks.recent(1)[0]
        self.assertEqual((waiting.steps, waiting.status, waiting.step_states),
                         (["close this window"], "awaiting_approval", ["pending"]))
        said = second.accept("approve")
        self.assertEqual(len(desk.stacking()), len(open_windows) - 1)
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertFalse(store.exists())

    def test_a_crash_while_an_approved_step_runs_asks_first_after_the_restart(self):
        import shutil

        from tests.test_clicks import _setup, _word

        folder = Path(tempfile.mkdtemp())
        tasks, store = folder / "tasks.sqlite3", folder / "autopilot.json"
        kept_tasks, kept_store = folder / "kept.sqlite3", folder / "kept.json"
        page = ([_word("Download", 400, 500, 1)], "navigator firefox_firefox", "Get the app - Mozilla Firefox")
        goal = "click download and tell me what windows are open"
        plan = _plan(["click download", "tell me what windows are open"],
                     {"part": 1, "do": "click download"}, {"part": 2, "do": "what windows are open"})
        desk, wid, first = _setup(*page, tasks=tasks)
        first.autopilot.model = Scripted(plan)
        first.autopilot.store = store
        self.assertIn("Say approve submit to click the download control.", first.accept(f"autopilot {goal}"))

        def clicked(x, y):
            # Voice OS is killed while the approved click runs: these copies are what is left on disk.
            shutil.copy(tasks, kept_tasks)
            shutil.copy(store, kept_store)
            desk.windows[wid].update(title="Thanks for downloading - Mozilla Firefox")

        desk.on_click = clicked
        first.accept("approve submit")
        later_desk, _wid, later = _setup(*page, tasks=kept_tasks)
        later.autopilot.store = kept_store
        # Before 2026-11-02 the click was "pending" there, so this asked its approve submit again with no warning.
        self.assertEqual(later.accept("continue the plan"),
                         f"Plan: {goal}. 0 of 2 steps are done. Step 1, click download, was running when it stopped "
                         "and may have happened; check it first. Say approve to continue from step 1, or reject.")
        self.assertEqual(later_desk.clicks, [])

    def test_stop_forgets_the_kept_plan(self):
        store = self._store()
        runs = Runs({"open you tube": ["approve"]})
        pilot = Autopilot(Scripted(FULL), runs.hooks())
        pilot.store = store
        pilot.start(GOAL)
        self.assertTrue(store.exists())
        pilot.drop()
        self.assertFalse(store.exists())
