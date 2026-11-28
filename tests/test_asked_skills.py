"""The requests of the owner's own directive that Voice OS could not do (batch asked-skills, finding A2 of the panel).

Driven through the public paths: the parse every spoken phrase goes through, and the actor in a dry run (its planner,
its tiers, its audit records), with the fakes the neighbouring tests use (tests.test_controls, tests.test_dictation).
"""

from __future__ import annotations

import unittest

from tests.test_controls import _actor
from voice_os.parse import parse


def _planned(phrase: str) -> list[tuple[str, int]]:
    """The capabilities and tiers a dry run of ``phrase`` plans, from the actor's audit records."""
    actor = _actor(dry_run=True)
    actor.accept(phrase)
    return [(str(record["capability"]), int(record["tier"])) for record in actor.runtime.audit.records
            if record.get("capability")]


class WordingTests(unittest.TestCase):
    def test_the_directives_git_status_wordings_plan_project_changes(self) -> None:
        wordings = {
            "check the git status": "this",
            "show the git status of my current repository": "this",
            "show me the git status of the current project": "this",
            "git status of classroom os": "classroom os",
            "show the git status of voice os": "voice os",
            "check the git status of classroom os": "classroom os",
        }
        for phrase, project in wordings.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra), ("project_changes", {"project": project}))
        self.assertEqual(_planned("check the git status"), [("project_changes", 0)])
        self.assertEqual(_planned("show the git status of my current repository"), [("project_changes", 0)])

    def test_phrases_that_opened_a_repository_page_still_do(self) -> None:
        for phrase in ("open the voice os repository", "show me the classroom os repo", "go to the classroom os repository"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_repository")
        for phrase in ("show the git status", "git status", "what changed in the project"):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra), ("project_changes", {"project": "this"}))

    def test_summarize_the_failures_and_the_result_plan_test_results(self) -> None:
        for phrase in ("summarize the failures", "summarize the result", "summarize the results",
                       "summarize the test results"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "test_results")
                self.assertEqual(_planned(phrase), [("test_results", 0)])

    def test_run_the_existing_test_suite_plans_run_tests_at_its_tier(self) -> None:
        for phrase in ("run the existing test suite", "run the test suite"):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra), ("run_tests", {"project": "this"}))
                self.assertEqual(_planned(phrase), [("run_tests", 2)])

    def test_the_directives_whole_request_plans_its_four_steps(self) -> None:
        phrase = "open my project in vs code, check the git status, run the tests, and summarize the failures"
        self.assertEqual(_planned(phrase), [("open_project", 1), ("project_changes", 0), ("run_tests", 2),
                                            ("test_results", 0)])
        self.assertEqual(_planned("run the existing test suite and summarize the result"),
                         [("run_tests", 2), ("test_results", 0)])

    def test_the_new_wordings_are_grammar_phrases(self) -> None:
        from voice_os.parse import command_phrases

        phrases = set(command_phrases())
        for phrase in ("check the git status", "show the git status of my current repository",
                       "summarize the failures", "summarize the result", "run the existing test suite"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, phrases)


if __name__ == "__main__":
    unittest.main()
