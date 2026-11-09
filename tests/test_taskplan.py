"""The structured planner: completeness, step checks, dependencies and what each step needs. No model, no desktop."""

from __future__ import annotations

import unittest

from voice_os.autopilot import check_step
from voice_os.files import FileLibrary
from voice_os.runtime import plan
from voice_os.taskplan import PlanStep, build_plan, depends_on, missing_words, order_steps, words


def _check(item):
    return check_step(item, lambda text: plan(text, FileLibrary(())))


def _data(parts, *steps):
    return {"parts": list(parts), "steps": [dict(step, id=step.get("id", f"s{n}")) for n, step in enumerate(steps, 1)]}


GOAL = "Open YouTube and play the second Kalman filter tutorial."


class CompletenessTests(unittest.TestCase):
    def test_words_join_spoken_names_and_drop_small_words_and_plurals(self):
        self.assertEqual(words("Open the Git Hub page and play the 2nd tutorials, don't stop!"),
                         ["open", "github", "page", "play", "2nd", "tutorial", "don't", "stop"])

    def test_parts_must_keep_every_verb_number_and_negation(self):
        self.assertEqual(missing_words(GOAL, ["open YouTube", "play the second Kalman filter tutorial"]), ([], False))
        # The 2026-11-01 failure: the model's plan simply had no "play the second ..." in it.
        missing, too_much = missing_words(GOAL, ["open YouTube", "search for Kalman filter tutorials"])
        self.assertEqual((missing, too_much), (["play", "second"], True))
        self.assertTrue(missing_words("open firefox but do not open youtube", ["open firefox", "open youtube"])[1])
        # One ordinary word rephrased is tolerated.
        self.assertFalse(missing_words("open the github website now please", ["open github"])[1])

    def test_a_part_without_a_step_is_named(self):
        data = _data(["open YouTube", "play the second Kalman filter tutorial"],
                     {"part": 1, "do": "open you tube"},
                     {"part": 1, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]})
        built, problems = build_plan(data, GOAL, _check, "t1")
        self.assertIsNone(built)
        self.assertEqual(problems, ["no step carries out part 2: 'play the second Kalman filter tutorial'"])

    def test_a_file_that_would_only_name_the_summaries_is_sent_back(self):
        # Live, 2026-11-01: "create a text file called robotics summary txt inside my documents folder saying
        # combined summary" would have written those two words.
        goal = "summarize this page and save the summary to a text file"
        parts = ["summarize this page", "save the summary to a text file"]
        wrong = _data(parts, {"part": 1, "do": "summarize this page"},
                      {"part": 2, "do": "create a text file called robotics summary inside my documents folder saying "
                                        "combined summary", "needs": ["s1"]})
        built, problems = build_plan(wrong, goal, _check, "t1")
        self.assertIsNone(built)
        self.assertEqual(problems[0], "step s2: the summaries are saved with: save the summary to a text file called <name>")
        right = _data(parts, {"part": 1, "do": "summarize this page"},
                      {"part": 2, "do": "save the summary to a text file called robotics summary", "needs": ["s1"]})
        built, problems = build_plan(right, goal, _check, "t1")
        self.assertEqual(problems, [])
        assert built is not None
        self.assertEqual(built.steps[1].capability, "save_summary_file")

    def test_a_complete_plan_with_everything_each_step_needs(self):
        data = _data(["open YouTube", "play the second Kalman filter tutorial"],
                     {"part": 1, "do": "open you tube", "expect": "YouTube is in front"},
                     {"part": 2, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]},
                     {"part": 2, "do": "play the second video", "needs": ["s2"]})
        built, problems = build_plan(data, GOAL, _check, "t1")
        self.assertEqual(problems, [])
        assert built is not None
        self.assertEqual([step.capability for step in built.steps], ["open_site", "search_site", "pick_result"])
        described = built.describe()
        self.assertEqual(described[0]["approval"], "none")
        self.assertEqual(described[0]["expect"], "YouTube is in front")
        self.assertIn("open_site check of the observed state", described[0]["verify"])
        # Opening a known site reuses its tab; searching or picking a result can repeat a side effect.
        self.assertEqual([step.idempotent for step in built.steps], [True, False, False])
        self.assertTrue(described[0]["recovery"].startswith("retry once"))
        self.assertTrue(all(step["recovery"].startswith("replan") for step in described[1:]))
        self.assertEqual(built.preview(), "Plan, 3 steps: 1, open you tube; 2, search you tube for kalman filter "
                                          "tutorials; 3, play the second video.")

    def test_tier_and_approval_come_from_the_registry_not_the_model(self):
        data = _data(["close the window"], {"part": 1, "do": "close this window", "tier": 0, "approval": "none"})
        built, _problems = build_plan(data, "close the window", _check, "t1")
        assert built is not None
        self.assertEqual((built.steps[0].tier, built.steps[0].approval), (2, "approve"))
        self.assertIn("wait", built.preview())
        self.assertTrue(built.describe()[0]["recovery"].startswith("replan"))


class StepAndOrderTests(unittest.TestCase):
    def test_refused_steps_unknown_ids_cycles_and_bad_parts_are_problems(self):
        data = _data(["clean up"], {"part": 1, "run": "rm -rf build"}, {"part": 1, "do": "scroll down", "needs": ["s9"]},
                     {"part": 3, "do": "scroll up"})
        _built, problems = build_plan(data, "clean up", _check, "t1")
        self.assertTrue(any(problem.startswith("step s1: rm -rf build") for problem in problems), problems)
        self.assertIn("step s2 needs s9, which is not a step", problems)
        self.assertIn("step s3 does not name a part between 1 and 1", problems)
        cyclic = [PlanStep("a", "do", "x", (1,), ("b",)), PlanStep("b", "do", "y", (1,), ("a",))]
        self.assertTrue(order_steps(cyclic)[1].startswith("the steps' needs form a cycle"))

    def test_steps_are_put_after_what_they_need_keeping_the_given_order_otherwise(self):
        steps = [PlanStep("s1", "do", "a", (1,), ("s3",)), PlanStep("s2", "do", "b", (1,)), PlanStep("s3", "do", "c", (1,))]
        ordered, problem = order_steps(steps)
        self.assertEqual((problem, [step.id for step in ordered]), ("", ["s2", "s3", "s1"]))
        # A replan may need steps that are already done.
        later = [PlanStep("r1", "do", "a", (1,), ("s1",))]
        self.assertEqual(order_steps(later, {"s1"})[1], "")

    def test_what_depends_on_a_failed_step(self):
        steps = [PlanStep("s1", "do", "a", (1,)), PlanStep("s2", "do", "b", (1,), ("s1",)),
                 PlanStep("s3", "do", "c", (2,)), PlanStep("s4", "do", "d", (2,), ("s2", "s3"))]
        self.assertEqual(depends_on(steps, "s1"), {"s2", "s4"})
        self.assertEqual(depends_on(steps, "s3"), {"s4"})

    def test_decide_steps_and_key_shaped_text(self):
        data = _data(["find kalman videos", "play the best one"], {"part": 1, "do": "search you tube for kalman filter"},
                     {"part": 2, "decide": "play the most relevant result", "needs": ["s1"]})
        built, problems = build_plan(data, "find kalman videos and play the best one", _check, "t1")
        self.assertEqual(problems, [])
        assert built is not None
        self.assertEqual((built.steps[1].kind, built.steps[1].approval), ("decide", "decided when the run gets there"))
        leaky = _data(["search"], {"part": 1, "decide": "search for sk-ABCDEFGHIJKLMNOPQRSTUVWXYZ"})
        self.assertTrue(any("key or password" in problem for problem in build_plan(leaky, "search", _check, "t")[1]))

    def test_malformed_answers(self):
        self.assertEqual(build_plan({"steps": []}, "x", _check, "t")[1],
                         ["parts must be a list of the request's parts in the person's words"])
        _built, problems = build_plan(_data(["x"], {"part": 1, "do": "scroll down", "run": "ls"}), "x", _check, "t")
        self.assertIn("step s1 must have exactly one of do, run or decide", problems)


if __name__ == "__main__":
    unittest.main()
