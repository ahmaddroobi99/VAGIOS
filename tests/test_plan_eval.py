"""scripts/plan_eval.py: plan quality per provider, measured with scripted models only.

No provider is asked: every model here is scripted (tests.test_autonomy.Scripted) or a CloudModel with a fake
opener, the clock is the test's own, and the dry run touches no desktop.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests.test_autonomy import Scripted, _plan, _Response
from voice_os.assistant import Answer
from voice_os.files import FileLibrary
from voice_os.llm import PROVIDERS, CloudModel, ModelChain
from voice_os.runtime import plan
from tests.grants import with_grant

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "plan_eval.py"


def _load():
    spec = importlib.util.spec_from_file_location("plan_eval", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["plan_eval"] = module
    spec.loader.exec_module(module)
    return module


plan_eval = _load()

GOAL = "open youtube and play the second kalman filter tutorial"
FULL = _plan(["open youtube", "play the second kalman filter tutorial"],
             {"part": 1, "do": "open you tube"},
             {"part": 2, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]},
             {"part": 2, "do": "play the second video", "needs": ["s2"]})
DROPPED = _plan(["open youtube", "play the second kalman filter tutorial"], {"part": 1, "do": "open you tube"})
REFUSED = _plan(["open youtube", "play the second kalman filter tutorial"],
                {"part": 1, "do": "open you tube"}, {"part": 2, "do": "sudo apt install kalman"})


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class Timed(Scripted):
    """A scripted model that takes two seconds of the test's clock to answer."""

    def __init__(self, clock: Clock, *answers: object, **options) -> None:
        super().__init__(*answers, **options)
        self.clock = clock

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.clock.now += 2.0
        return super().ask(prompt, system, **options)


def _planner():
    return lambda phrase: plan(phrase, FileLibrary(()))


class GoalTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def _run(self, model):
        return plan_eval.evaluate_goal("fake", model, GOAL, _planner(), self.clock)

    def test_a_plan_accepted_on_the_first_answer_runs_dry_to_the_end(self):
        outcome = self._run(Timed(self.clock, FULL))
        self.assertEqual((outcome.accepted, outcome.first_try, outcome.tries), (True, True, 1))
        self.assertEqual((outcome.plan_seconds, outcome.steps, outcome.max_tier, outcome.cannot), (2.0, 3, 1, 0))
        self.assertEqual((outcome.replans, outcome.decides, outcome.state, outcome.problem), (0, 0, "completed", ""))
        # The plan, then the final check; both answered.
        self.assertEqual([(request["purpose"], request["ok"]) for request in outcome.requests],
                         [("plan", True), ("check", True)])

    def test_a_plan_accepted_only_on_the_second_answer_is_not_a_first_try(self):
        model = Timed(self.clock, DROPPED, FULL)
        outcome = self._run(model)
        self.assertEqual((outcome.accepted, outcome.first_try, outcome.tries, outcome.plan_seconds), (True, False, 2, 4.0))
        self.assertIn("no step carries out part 2", model.prompts[1])

    def test_no_plan_and_a_refused_step_are_recorded_with_what_was_said(self):
        for answers in ((DROPPED, DROPPED), (REFUSED, REFUSED)):
            with self.subTest(answers=len(json.dumps(answers))):
                outcome = self._run(Timed(self.clock, *answers))
                self.assertEqual((outcome.accepted, outcome.first_try, outcome.tries, outcome.steps), (False, False, 2, 0))
                self.assertTrue(outcome.problem.startswith("I could not plan that:"), outcome.problem)
        self.assertIn("sudo apt install kalman", outcome.problem)

    def test_a_part_the_final_check_finds_not_done_is_replanned_once_in_the_dry_run(self):
        refuted = {"parts": [{"part": 1, "done": True, "why": "open"},
                             {"part": 2, "done": False, "why": "no video is playing"}], "say": "Not yet."}
        replan = {"steps": [{"id": "s1", "part": 2, "do": "play the first video"}], "say": "Playing another."}
        outcome = self._run(Timed(self.clock, FULL, refuted, replan))
        self.assertEqual((outcome.first_try, outcome.replans, outcome.steps, outcome.state), (True, 1, 3, "completed"))
        self.assertEqual([request["purpose"] for request in outcome.requests], ["plan", "check", "plan", "check"])

    def test_a_provider_that_cannot_answer_is_recorded_and_its_other_goals_are_not_asked(self):
        class Limited(Scripted):
            def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
                self.prompts.append(prompt)
                return Answer(problem="Groq is rate limited right now.")

        limited = Limited()
        seen = []
        outcomes = plan_eval.evaluate({"groq": limited, "other": Timed(self.clock, FULL)}, [GOAL, "open firefox"],
                                      _planner(), clock=self.clock, report=seen.append)
        self.assertEqual([(outcome.provider, outcome.goal) for outcome in outcomes], [("groq", GOAL), ("other", GOAL),
                                                                                       ("other", "open firefox")])
        self.assertEqual(len(limited.prompts), 1)
        self.assertEqual(outcomes[0].requests, [{"purpose": "plan", "seconds": 0.0, "ok": False}])
        self.assertIn("rate limited", outcomes[0].problem)
        self.assertEqual(seen, outcomes)

    def test_the_dry_run_runs_no_step_and_reports_each_one_done(self):
        requests: list = []
        dry = plan_eval.DryRun(_planner(), requests, self.clock)
        said, status = dry.run_round(GOAL, ["open you tube", "play the second video"], [1, 1], "t-1")
        self.assertEqual((said, status), ("Open you tube: done. Play the second video: done.", "completed"))
        self.assertEqual(dry.inspect("t-1"), ("completed", ["verified", "verified"]))
        self.assertEqual(dry.rounds, [["open you tube", "play the second video"]])
        hooks = dry.hooks()
        self.assertEqual(hooks.observe(), "")
        self.assertFalse(hooks.cancelled())
        self.assertIsNone(hooks.confirm)


class CloudPurposeTests(unittest.TestCase):
    @with_grant("cloud_send")
    def test_a_real_providers_requests_reach_its_usage_log_with_the_purpose_words(self):
        provider = next(provider for provider in PROVIDERS if provider.name == "groq")
        replies = [json.dumps(FULL), json.dumps({"say": "Done."})]

        def opener(request, timeout):
            content = replies.pop(0)
            return _Response(json.dumps({"model": "m", "choices": [{"message": {"content": content}}],
                                         "usage": {}}).encode())

        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            model = ModelChain([CloudModel(provider, environ={provider.key_env: "k"}, opener=opener, usage=log)])
            outcome = plan_eval.evaluate_goal("groq", model, GOAL, _planner())
            entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(outcome.first_try)
        self.assertEqual([(entry["provider"], entry["purpose"]) for entry in entries], [("groq", "plan"), ("groq", "check")])


class MainTests(unittest.TestCase):
    def _main(self, argv, **options):
        out = io.StringIO()
        with redirect_stdout(out):
            code = plan_eval.main(argv, **options)
        return code, out.getvalue()

    def test_nothing_is_asked_without_named_providers_and_paid_ones_need_paid(self):
        def never(name):
            raise AssertionError(f"{name} was built")

        for argv, said in (([], "Name the providers to ask"),
                           (["--providers", "devdigest"], "devdigest spends money or credits: add --paid"),
                           (["--providers", "groq", "openrouter"], "openrouter spends money or credits"),
                           (["--providers", "openrouter-pro"], "openrouter-pro spends money or credits"),
                           (["--providers", "nonesuch"], "Unknown provider: nonesuch")):
            with self.subTest(argv=argv):
                code, out = self._main(argv, build=never)
                self.assertEqual(code, 2)
                self.assertIn(said, out)
        self.assertEqual(plan_eval.PAID, frozenset({"openrouter", "openrouter-pro", "devdigest"}))

    def test_a_provider_that_is_not_ready_stops_the_run_before_any_request(self):
        unready = Scripted(problem="GROQ_API_KEY is not set.")
        code, out = self._main(["--providers", "groq"], build=lambda name: unready)
        self.assertEqual(code, 1)
        self.assertIn("groq: GROQ_API_KEY is not set.", out)
        self.assertEqual(unready.prompts, [])

    def test_a_run_writes_its_results_privately_and_prints_a_table(self):
        clock = Clock()
        with tempfile.TemporaryDirectory() as folder:
            code, out = self._main(["--providers", "groq", "--goals", "1", "--pause", "0"],
                                   build=lambda name: Timed(clock, FULL), planner=_planner, out_dir=Path(folder))
            written = list(Path(folder).glob("plan-eval-*.json"))
            self.assertEqual(code, 0, out)
            self.assertEqual(len(written), 1)
            self.assertEqual(stat.S_IMODE(written[0].stat().st_mode), 0o600)
            data = json.loads(written[0].read_text(encoding="utf-8"))
        self.assertEqual(data["summary"][0] | {"plan_seconds_median": None, "plan_seconds_max": None},
                         {"provider": "groq", "goals": 1, "first_try": 1, "accepted": 1, "replans": 0, "completed": 1,
                          "plan_seconds_median": None, "plan_seconds_max": None, "failed_requests": 0})
        self.assertEqual(data["results"][0]["goal"], plan_eval.GOALS[0])
        self.assertIn("provider", out)
        self.assertIn("groq", out.splitlines()[-2])

    def test_the_folders_a_run_makes_for_its_results_are_private(self):
        clock = Clock()
        mask = os.umask(0o002)
        self.addCleanup(os.umask, mask)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "state" / "evals"
            code, said = self._main(["--providers", "groq", "--goals", "1", "--pause", "0"],
                                    build=lambda name: Timed(clock, FULL), planner=_planner, out_dir=out)
            self.assertEqual(code, 0, said)
            (written,) = out.glob("plan-eval-*.json")
            # Before this fix both folders were made by mkdir(parents=True): 775 under this laptop's umask 002.
            self.assertEqual([stat.S_IMODE(path.stat().st_mode) for path in (out.parent, out, written)],
                             [0o700, 0o700, 0o600])

    def test_twenty_distinct_fixed_goals(self):
        self.assertEqual(len(set(plan_eval.GOALS)), 20)
        self.assertEqual(plan_eval.OBSERVATION, "")


if __name__ == "__main__":
    unittest.main()
