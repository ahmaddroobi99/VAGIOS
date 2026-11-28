"""The requests of the owner's own directive that Voice OS could not do (batch asked-skills, finding A2 of the panel).

Driven through the public paths: the parse every spoken phrase goes through, and the actor in a dry run (its planner,
its tiers, its audit records), with the fakes the neighbouring tests use (tests.test_controls, tests.test_dictation).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.files import load_library
from voice_os.parse import parse
from voice_os.ptt import Actor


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



def _repository(root: Path) -> Path:
    """A scratch git repository with one committed file, clean; never the person's own repository."""
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "app.py").write_text("x = 1\n", encoding="utf-8")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "add", "app.py"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
    return root


class _Projects(unittest.TestCase):
    """Two approved projects as the owner's config lists them (voice-os, classroomos), each a scratch repository."""

    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.voice = _repository(self.base / "voice-os")
        self.classroom = _repository(self.base / "ClassroomOS")
        self.roots = self.base / "approved-roots.txt"
        self.roots.write_text(f"voice-os\t{self.voice}\nclassroomos\t{self.classroom}\n", encoding="utf-8")
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")

    def in_view(self, title: str) -> None:
        """A VS Code window in front, as projects.current_project reads it."""
        wid = self.desk.add("code com.microsoft.vscode", title)
        self.desk.order = [wid, *[other for other in self.desk.order if other != wid]]

    def say(self, *phrases: str, actor=None) -> tuple[list[str], list[tuple[str, dict]], int]:
        """What Layla says to each phrase, the capabilities run with their arguments, and how often a model was asked."""
        actor = actor or _actor(self.desk, files=load_library(self.roots))
        asked = mock.Mock(return_value="a model was asked")
        with mock.patch.object(Actor, "_model_plan", asked), mock.patch.object(Actor, "_answer", asked):
            said = [actor.accept(phrase) for phrase in phrases]
        ran = [(str(record["capability"]), dict(record.get("arguments") or {})) for record in actor.runtime.audit.records
               if record.get("capability")]
        return said, ran, asked.call_count


class ProjectNameTests(_Projects):
    def test_an_approved_project_is_found_by_its_spoken_name_without_a_model(self) -> None:
        clean = "On branch main: nothing has changed since the last commit."
        for phrase, project in (("what changed in voice os", "voice-os"), ("what changed in Voice OS", "voice-os"),
                                ("what changed in voice-os", "voice-os"), ("show the git status of voice-os", "voice-os"),
                                ("is my voice os repository clean", "voice-os"), ("what branch is voice os on", "voice-os"),
                                ("what changed in classroom os", "classroomos"),
                                ("what changed in voice os since the last commit", "voice-os")):
            with self.subTest(phrase=phrase):
                said, ran, models = self.say(phrase)
                self.assertEqual(said, [f"In {project}. {clean}"])
                self.assertEqual([name for name, _arguments in ran], ["project_changes"])
                self.assertEqual(models, 0)
        self.in_view("app.py - voice-os - Visual Studio Code")
        for phrase in ("what changed in the project", "what changed since the last commit"):
            with self.subTest(phrase=phrase, in_view=True):
                said, ran, models = self.say(phrase)
                self.assertEqual((said, [name for name, _ in ran], models), ([f"In voice-os. {clean}"], ["project_changes"], 0))

    def test_a_part_of_a_name_matches_nothing(self) -> None:
        for phrase, shown in (("what changed in os", "os"), ("what changed in voice", "voice"),
                              ("is my os repository clean", "os"), ("what changed in classroom", "classroom")):
            with self.subTest(phrase=phrase):
                said, _ran, models = self.say(phrase)
                self.assertEqual(said, [f"{shown} is not an approved project. Approved projects are voice-os, classroomos."])
                self.assertEqual(models, 0)

    def test_no_match_says_so_and_asks_no_model(self) -> None:
        for phrase in ("what changed in robotics lab", "is my robotics lab repository clean",
                       "what branch is robotics lab on", "show the git status of robotics lab"):
            with self.subTest(phrase=phrase):
                said, _ran, models = self.say(phrase)
                self.assertEqual(said, ["robotics lab is not an approved project. Approved projects are voice-os, classroomos."])
                self.assertEqual(models, 0)
                self.assertNotIn("Say approve", said[0])

    def test_two_projects_that_answer_to_one_name_are_asked_about(self) -> None:
        # Two approved projects in folders of the same name, neither listed by it: neither is guessed, nothing runs.
        spare, extra = _repository(self.base / "second" / "Robotics"), _repository(self.base / "third" / "Robotics")
        self.roots.write_text(f"voice-os\t{self.voice}\nspare\t{spare}\nextra\t{extra}\n", encoding="utf-8")
        said, ran, models = self.say("what changed in robotics")
        self.assertEqual(said, ["robotics could be spare or extra. Say which project."])
        self.assertEqual(models, 0)
        said, _ran, _models = self.say("what changed in spare")
        self.assertEqual(said, ["In spare. On branch main: nothing has changed since the last commit."])
        # A listed name wins over another project's folder of that name, as before.
        named = _repository(self.base / "fourth" / "voiceos")
        self.roots.write_text(f"voice-os\t{self.voice}\nother\t{named}\n", encoding="utf-8")
        said, _ran, _models = self.say("what changed in voice os")
        self.assertEqual(said, ["In voice-os. On branch main: nothing has changed since the last commit."])

class AliasTests(_Projects):
    """Other spoken names the owner gives a project, in config/approved-roots.txt itself: "<project>: <name>, <name>"."""

    def test_a_name_the_owner_gave_a_project_finds_it(self) -> None:
        self.roots.write_text(f"voice-os\t{self.voice}\nclassroomos\t{self.classroom}\nvoice-os: my voice project, lab two\n",
                              encoding="utf-8")
        library = load_library(self.roots)
        self.assertEqual([root.name for root in library.roots], ["voice-os", "classroomos"])
        self.assertEqual(library.roots[0].spoken_names, ("my voice project", "lab two"))
        for phrase in ("what changed in my voice project", "what changed in lab two", "what changed in Lab-Two"):
            with self.subTest(phrase=phrase):
                said, _ran, models = self.say(phrase)
                self.assertEqual(said, ["In voice-os. On branch main: nothing has changed since the last commit."])
                self.assertEqual(models, 0)
        # A part of a name the owner gave is no name either.
        said, _ran, _models = self.say("what changed in lab")
        self.assertEqual(said, ["lab is not an approved project. Approved projects are voice-os, classroomos."])

    def test_a_name_given_to_two_projects_is_asked_about(self) -> None:
        self.roots.write_text(f"voice-os\t{self.voice}\nclassroomos\t{self.classroom}\n"
                              "voice-os: my work\nclassroomos: my work\n", encoding="utf-8")
        said, ran, models = self.say("what changed in my work")
        self.assertEqual(said, ["my work could be voice-os or classroomos. Say which project."])
        self.assertEqual(models, 0)
        # One project's spoken name that is another's listed name is asked about too.
        self.roots.write_text(f"voice-os\t{self.voice}\nclassroomos\t{self.classroom}\nclassroomos: voice os\n",
                              encoding="utf-8")
        said, _ran, _models = self.say("what changed in voice os")
        self.assertEqual(said, ["voice os could be voice-os or classroomos. Say which project."])

    def test_a_name_for_no_listed_project_or_of_odd_words_is_ignored(self) -> None:
        self.roots.write_text(f"voice-os\t{self.voice}\nclassroomos\t{self.classroom}\n"
                              "robotics: my robot\nvoice-os: rm -rf /, five words are far too many, ok name\n",
                              encoding="utf-8")
        library = load_library(self.roots)
        self.assertEqual([root.spoken_names for root in library.roots], [("ok name",), ()])
        said, _ran, _models = self.say("what changed in my robot")
        self.assertEqual(said, ["robot is not an approved project. Approved projects are voice-os, classroomos."])

    def test_the_shipped_config_gives_no_project_another_name(self) -> None:
        from voice_os.paths import ROOT

        self.assertTrue(all(not root.spoken_names for root in load_library(ROOT / "config" / "approved-roots.txt", ROOT).roots))


QUESTION = "Say which project. Approved projects are voice-os, classroomos."
CLEAN_VOICE = "In voice-os. On branch main: nothing has changed since the last commit."


class WhichProjectTests(_Projects):
    """The answer to "Say which project" (voice_os.projectask; the coordinator's answer 6)."""

    def test_the_projects_name_answers_the_question(self) -> None:
        for name in ("voice os", "Voice-OS", "the voice os project"):
            with self.subTest(name=name):
                said, ran, models = self.say("what changed in the project", name)
                self.assertEqual(said, [QUESTION, CLEAN_VOICE])
                self.assertEqual([capability for capability, _arguments in ran], ["project_changes", "project_changes"])
                self.assertEqual(models, 0)
        said, _ran, models = self.say("what changed since the last commit", "classroom os")
        self.assertEqual(said, [QUESTION, "In classroomos. On branch main: nothing has changed since the last commit."])
        self.assertEqual(models, 0)

    def test_a_question_that_needs_approve_still_asks_for_it(self) -> None:
        said, ran, models = self.say("run the tests", "voice os", "reject")
        self.assertEqual(said[:2], [QUESTION, "Say approve to run the declared tests of voice os, which runs its code here."])
        self.assertEqual(said[2], "Rejected.")
        self.assertEqual([capability for capability, _ in ran], ["run_tests", "run_tests"])
        self.assertEqual(models, 0)

    def test_the_name_is_taken_only_as_the_next_words_and_once(self) -> None:
        # Another command in between, the same name said again, or an unknown name: not an answer.
        actor = _actor(self.desk, files=load_library(self.roots))
        said, ran, _models = self.say("what changed in the project", "what changed in classroom os", "voice os",
                                      actor=actor)
        self.assertEqual(said[0], QUESTION)
        self.assertNotEqual(said[2], CLEAN_VOICE)
        self.assertEqual([arguments for capability, arguments in ran if capability == "project_changes"],
                         [{"project": "this"}, {"project": "classroom os"}])
        actor = _actor(self.desk, files=load_library(self.roots))
        said, ran, _models = self.say("what changed in the project", "voice os", "classroom os", actor=actor)
        self.assertEqual(said[:2], [QUESTION, CLEAN_VOICE])
        self.assertEqual([capability for capability, _ in ran].count("project_changes"), 2)
        for unknown in ("robotics lab", "voice", "os"):
            with self.subTest(unknown=unknown):
                said, ran, models = self.say("what changed in the project", unknown)
                self.assertEqual(said[0], QUESTION)
                self.assertEqual([capability for capability, _ in ran].count("project_changes"), 1)

    def test_after_a_minute_or_a_stop_the_name_is_not_an_answer(self) -> None:
        from voice_os import projectask

        actor = _actor(self.desk, files=load_library(self.roots))
        self.assertEqual(self.say("what changed in the project", actor=actor)[0], [QUESTION])
        later = projectask.time.monotonic() + projectask.WAIT_SECONDS + 1
        with mock.patch.object(projectask.time, "monotonic", return_value=later):
            said, ran, _models = self.say("voice os", actor=actor)
        self.assertNotEqual(said, [CLEAN_VOICE])
        self.assertEqual([capability for capability, _ in ran].count("project_changes"), 1)
        actor = _actor(self.desk, files=load_library(self.roots))
        self.assertEqual(self.say("what changed in the project", actor=actor)[0], [QUESTION])
        actor.halt()
        said, ran, _models = self.say("voice os", actor=actor)
        self.assertNotEqual(said, [CLEAN_VOICE])
        self.assertEqual([capability for capability, _ in ran].count("project_changes"), 1)

    def test_the_note_of_the_question_is_in_memory_only_and_holds_no_words(self) -> None:
        from voice_os.contextstore import NOTE_KEYS
        from voice_os.projectask import ASKED

        actor = _actor(self.desk, files=load_library(self.roots))
        self.say("what changed in the project", actor=actor)
        waiting = actor.runtime.notes[ASKED]
        self.assertEqual(set(waiting), {"arguments", "at", "stops", "audit"})
        self.assertEqual(waiting["arguments"], {"project": "this"})
        self.assertNotIn(ASKED, NOTE_KEYS)  # no context-store item writes it to disk
        self.say("voice os", actor=actor)
        self.assertNotIn(ASKED, actor.runtime.notes)

    def test_in_hands_free_the_name_needs_her_name_unless_it_follows_her_question(self) -> None:
        from tests.test_handsfree import Clock
        from voice_os.handsfree import FOLLOW_SECONDS, Gate, direct

        actor = _actor(self.desk, files=load_library(self.roots))
        self.assertFalse(direct("voice os"))
        clock = Clock()
        gate = Gate(clock)
        # Asked with her name: the reply opens the follow-up window, and the name said in it is taken.
        self.assertEqual(gate.admit("layla what changed in the project", actor), "what changed in the project")
        gate.acted()
        clock.now += 2
        self.assertEqual(gate.admit("voice os", actor), "voice os")
        # Asked without her name (a direct phrase opens no window), or after the window: the name needs hers, said
        # as "hey Layla, voice os" or "Layla" alone and then the name ("layla voice os" in one breath is a sentence,
        # handsfree.addressed).
        clock.now += FOLLOW_SECONDS + 300
        self.assertIsNone(gate.admit("voice os", actor))
        self.assertEqual(gate.admit("hey layla voice os", actor), "voice os")
        clock.now += FOLLOW_SECONDS + 300
        self.assertIsNone(gate.admit("layla", actor))
        self.assertEqual(gate.admit("voice os", actor), "voice os")


class CleanDirtyTests(_Projects):
    """The directive: clean and dirty git states in controlled repositories, never the person's own repository."""

    def _git_status(self, root: Path) -> str:
        return subprocess.run(["git", "-C", str(root), "status", "--porcelain=v1"], capture_output=True, text=True,
                              check=True).stdout

    def test_a_clean_and_a_changed_repository_are_told_apart(self) -> None:
        # The scratch repository is the approved project voice-os of this test only (a temporary folder).
        self.assertTrue(str(self.voice).startswith(str(self.base)))
        clean = "In voice-os. On branch main: nothing has changed since the last commit."
        changed = "In voice-os. On branch main: 1 file changed. app.py modified, 1 added and 1 removed."
        new = "In voice-os. On branch main: 1 file changed. notes.txt new."
        states = [("clean", clean, ""), ("one changed file", changed, " M app.py\n"),
                  ("one new file", new, "?? notes.txt\n")]
        for state, expected, porcelain in states:
            if state == "one changed file":
                (self.voice / "app.py").write_text("x = 2\n", encoding="utf-8")
            elif state == "one new file":
                subprocess.run(["git", "-C", str(self.voice), "checkout", "-q", "--", "app.py"], check=True)
                (self.voice / "notes.txt").write_text("a new file\n", encoding="utf-8")
            self.assertEqual(self._git_status(self.voice), porcelain)
            for phrase in ("what changed in voice os", "is my voice os repository clean"):
                with self.subTest(state=state, phrase=phrase):
                    said, ran, models = self.say(phrase)
                    self.assertEqual(said, [expected])
                    self.assertEqual([name for name, _arguments in ran], ["project_changes"])
                    self.assertEqual(models, 0)
            # Reading the state changes nothing in the repository.
            self.assertEqual(self._git_status(self.voice), porcelain)
        # The other approved project was never touched and is still clean.
        self.assertEqual(self._git_status(self.classroom), "")
        said, _ran, _models = self.say("what changed in classroom os")
        self.assertEqual(said, ["In classroomos. On branch main: nothing has changed since the last commit."])


if __name__ == "__main__":
    unittest.main()
