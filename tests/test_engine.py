"""The autopilot's execution engine: verify, retry, replan, dependencies, decisions, unknown outcomes and approvals.

The model is scripted and the runs are a stand-in for the orchestrator that reports each step's state the way the
task store does ("verified", "failed", "running" for an unknown outcome, "pending" for not reached).
"""

from __future__ import annotations

import unittest

from tests.test_autonomy import Scripted, _plan
from voice_os.autopilot import Autopilot, Hooks
from voice_os.files import FileLibrary
from voice_os.runtime import plan


class Runs:
    """Plays each phrase's scripted outcomes in order: "ok", "fail:<what was said>", "unknown" or "approve"."""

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
        self.assertIn("Say resume the task to try again.", said)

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
        self.assertTrue(said.startswith("I moved the newest file."), said)
        # The part was redone by the new steps, so it counts as done (it stayed "not done" before 2026-11-01).
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 1 part, 2 steps."), said)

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
        self.assertIn("writes new text with a model", model.prompts[3])
        self.assertEqual(runs.calls[-1], ["open the second result", "summarize this page", "open the third result",
                                          "summarize this page", "save the summary to a text file called robot notes two"])
        self.assertTrue(said.endswith("checked: 3 parts, 9 steps."), said)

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
        self.assertIn("Not done: part 1, organize my downloads folder (the folder was only opened).", said)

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

    def test_the_fix_job_is_a_step_a_copied_pattern_is_not_and_a_decision_that_is_a_command_runs_as_one(self):
        from voice_os.autopilot import check_step

        fixed = check_step({"do": "fix the failing tests"}, lambda text: plan(text, FileLibrary(())))
        self.assertEqual((fixed.tier, fixed.capability), (2, "fix_loop"))
        model = Scripted(_plan(["open my repository"], {"part": 1, "do": "find my name repository"}),
                         _plan(["open my repository"], {"part": 1, "decide": "go to my repositories"}))
        runs = Runs()
        Autopilot(model, runs.hooks()).start("open my repository")
        self.assertIn("copies a pattern", model.prompts[1])
        self.assertEqual(runs.calls, [["go to my repositories"]])


if __name__ == "__main__":
    unittest.main()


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
    def test_an_unfinished_plan_survives_a_restart_and_goes_on_from_the_first_step_not_done(self):
        import os
        import stat
        import tempfile
        from pathlib import Path

        store = Path(tempfile.mkdtemp()) / "autopilot.json"
        runs = Runs({"play the second video": ["fail:There is no list of videos here."]})
        first = Autopilot(Scripted(FULL, {"say": "no"}, {"say": "no"}, {"say": "no"}, {"say": "no"}), runs.hooks())
        first.store = store
        said = first.start(GOAL)
        self.assertIn("Not done", said)
        self.assertEqual(stat.S_IMODE(os.stat(store).st_mode), 0o600)
        self.assertNotIn("no list of videos", store.read_text())
        # A new Voice OS: nothing in memory, the plan on disk.
        later = Runs()
        second = Autopilot(Scripted(), later.hooks())
        second.store = store
        said = second.continue_plan()
        self.assertEqual(later.calls, [["play the second video"]])
        self.assertTrue(said.endswith("checked: 2 parts, 3 steps."), said)
        self.assertFalse(store.exists())
        self.assertEqual(second.continue_plan(), "There is no paused plan.")

    def test_stop_forgets_the_kept_plan(self):
        import tempfile
        from pathlib import Path

        store = Path(tempfile.mkdtemp()) / "autopilot.json"
        runs = Runs({"open you tube": ["approve"]})
        pilot = Autopilot(Scripted(FULL), runs.hooks())
        pilot.store = store
        pilot.start(GOAL)
        self.assertTrue(store.exists())
        pilot.drop()
        self.assertFalse(store.exists())
