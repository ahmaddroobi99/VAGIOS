"""Phrases that matter most, checked as text: in the grammar, in the model's vocabulary, and parsed to the right command.

No audio here (scripts/voice_eval.py speaks them with Piper). The vocabulary
test loads the small Vosk model when it is present and is skipped otherwise.
"""

from __future__ import annotations

import unittest

from voice_os.handsfree import _ANSWERS
from voice_os.parse import _in_model, _page_phrases, command_phrases, heard_slips, is_command_phrase, is_page_command, parse
from voice_os.paths import COMMAND_MODEL
from voice_os.ptt import _APPROVE, _MODEL_STATUS, _STOP, _words
from voice_os.parse import strip_aios

# Phrase → (command name, arguments) it must parse to; "" names a phrase the actor answers itself.
PHRASES: dict[str, tuple[str, dict[str, str]]] = {
    "click save": ("click_control", {"label": "save", "index": "only"}),
    "open firefox": ("open_app", {"mode": "launch"}),
    "go to git hub": ("open_site", {}),
    "what can i click": ("list_controls", {}),
    "open the file menu": ("menu_key", {"action": "open", "menu": "file"}),
    "next menu": ("menu_key", {"action": "next", "menu": "this"}),
    "close the menu": ("menu_key", {"action": "close", "menu": "this"}),
    "propose a fix for the failing tests": ("propose_fix", {"project": "this"}),
    # What Voice OS remembers (voice_os.remember), after a restart too.
    "what do you remember": ("recall_context", {"scope": "all"}),
    "what do you remember about this task": ("recall_context", {"scope": "task"}),
    "forget that": ("forget_last", {}),
    "clear this task context": ("clear_task_context", {}),
    "open it again": ("open_again", {"what": "it"}),
    "open the page again": ("open_again", {"what": "page"}),
    "open the file again": ("open_again", {"what": "file"}),
    "summarize it": ("summarize_it", {}),
    "save that summary": ("save_summary_file", {"name": "summary", "where": "documents"}),
    "cancel the codex job": ("cancel_agent_job", {"agent": "codex"}),
    "cancel the claude job": ("cancel_agent_job", {"agent": "claude"}),
    # Schedules (voice_os.schedules): the actor makes, lists and cancels them itself.
    "remind me in twenty minutes to stretch": ("", {}),
    "every weekday at nine read my notes": ("", {}),
    "when my download finishes tell me": ("", {}),
    "what is scheduled": ("", {}),
    "cancel the nine o clock reminder": ("", {}),
    "cancel schedule two": ("", {}),
    "cancel all reminders": ("", {}),
    # Coding-agent pipelines and the board of jobs (voice_os.agentpipes, Phase 10).
    "what are the agents doing": ("agent_board", {}),
    "what did the pipeline find": ("pipeline_answer", {}),
    "compare the answers": ("compare_agent_answers", {}),
    "cancel the pipeline": ("cancel_agent_pipeline", {}),
}
ACTOR_PHRASES = ("stop", "approve", "approve submit", "model status")


class GrammarTests(unittest.TestCase):
    def test_each_phrase_is_a_whole_grammar_phrase_with_or_without_the_name(self):
        for phrase in [*PHRASES, *ACTOR_PHRASES]:
            with self.subTest(phrase=phrase):
                self.assertTrue(is_command_phrase(phrase))
                self.assertTrue(is_command_phrase(f"a i o s {phrase}"))

    def test_each_phrase_parses_to_its_command(self):
        for phrase, (name, extra) in PHRASES.items():
            with self.subTest(phrase=phrase):
                command = parse(strip_aios(_words(f"AIOS, {phrase}.")))
                self.assertEqual(command.name, name)
                if extra:
                    self.assertEqual(command.extra, extra)

    def test_the_actor_and_the_hands_free_gate_know_the_answers(self):
        self.assertIn("stop", _STOP)
        self.assertIn("approve", _APPROVE)
        self.assertIn("model status", _MODEL_STATUS)
        for answer in ("approve", "approve submit", "reject"):
            self.assertIn(answer, _ANSWERS)

    def test_approvals_are_whole_phrases_on_a_page_too(self):
        for phrase in ("approve", "approve submit", "reject", "stop"):
            with self.subTest(phrase=phrase):
                self.assertTrue(is_page_command(phrase))

    def test_observed_slips_are_corrected_only_where_they_mean_nothing_else(self):
        self.assertEqual(heard_slips("go to get hub"), "go to git hub")
        self.assertEqual(heard_slips("open get hub"), "open git hub")
        self.assertEqual(heard_slips("get hub"), "get hub")
        self.assertEqual(heard_slips("go to get hub stars"), "go to get hub stars")
        # An approval is never guessed from a near miss.
        for near in ("approved submit", "a submit", "a proof submit"):
            self.assertNotIn(strip_aios(_words(near)), {"approve submit", *_APPROVE})


class VocabularyTests(unittest.TestCase):
    def test_every_grammar_word_is_in_the_small_models_vocabulary(self):
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk is not installed")
        if not (COMMAND_MODEL / "conf").is_dir():
            self.skipTest("the small command model is not present")
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(COMMAND_MODEL))
        words = sorted({word for phrase in _in_model([*command_phrases(), *_page_phrases()]) for word in phrase.split()})
        # Vosk drops a grammar word it does not know, so its phrase could never be heard.
        missing = [word for word in words if model.vosk_model_find_word(word) < 0]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()


class SpokenNameTests(unittest.TestCase):
    def test_names_enter_the_grammar_as_repository_and_project_phrases_and_odd_lines_do_not(self):
        import tempfile
        from pathlib import Path

        from voice_os.parse import command_phrases, spoken_names

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "names.txt"
            path.write_text("# comment\nClassroom  OS\nrm -rf /\nfive words are too many\nclassroom os\n\nlesson builder\n",
                            encoding="utf-8")
            self.assertEqual(spoken_names(path), ["classroom os", "lesson builder"])
            self.assertEqual(spoken_names(Path(folder) / "missing.txt"), [])
        phrases = command_phrases()
        for phrase in ("find my classroom os repository", "open my classroom os repository", "open classroom os in vs code"):
            self.assertIn(phrase, phrases)
            self.assertNotEqual(parse(phrase).kind, "dictation", phrase)


class SentenceSlipTests(unittest.TestCase):
    def test_which_to_before_a_program_is_switch_to_and_nowhere_else(self):
        from voice_os.agent import split_steps
        from voice_os.parse import sentence_slips

        self.assertEqual(split_steps("open its read me which to vs code and explain the project architecture"),
                         ["open its read me", "switch to vs code", "explain the project architecture"])
        self.assertEqual(sentence_slips("search which to firefox"), "switch to firefox")
        self.assertEqual(sentence_slips("search for which to choose"), "search for which to choose")
        self.assertEqual(sentence_slips("tell me which to pick"), "tell me which to pick")


class DictationReadingTests(unittest.TestCase):
    def test_spoken_punctuation_wins_only_among_equally_likely_readings(self):
        from voice_os.stt import mend_marks, pick_dictation

        # Readings as the small model gave them for synthetic speech (2026-11-01).
        self.assertEqual(pick_dictation([("i bought apples karma pairs and milk period", 321.0),
                                         ("i bought apples comma pairs and milk period", 320.2)]),
                         "i bought apples comma pairs and milk period")
        self.assertEqual(pick_dictation([("first com a second com a third period", 291.6)]),
                         "first comma second comma third period")
        # A much less likely reading never wins, and plain words never decide.
        self.assertEqual(pick_dictation([("good karma today", 300.0), ("good comma today", 290.0)]), "good karma today")
        self.assertEqual(pick_dictation([("hello there", 100.0), ("hello their", 99.5)]), "hello there")
        self.assertEqual(pick_dictation([]), "")
        self.assertEqual(mend_marks("visit example dot com a lot"), "visit example dot com a lot")


class Phase7SlipTests(unittest.TestCase):
    """Phase 7 phrases as the synthetic voices misheard them (scripts/voice_eval.py, 2026-11-06)."""

    def test_whole_phrase_slips_mean_the_command(self):
        from voice_os.parse import agent_slip, heard_slips

        for heard, meant in {"clear this task contacts": "clear this task context",
                             "cancel the claw job": "cancel the claude job",
                             "what do you remember about this tess": "what do you remember about this task",
                             "and do the file changes": "undo the file changes",
                             "movies documents into a folder called reports":
                                 "move these documents into a folder called reports",
                             "task claude code to explain the failing tests":
                                 "ask claude code to explain the failing tests",
                             "past codex to inspect my robotics repository and explain the failing tests":
                                 "ask codex to inspect my robotics repository and explain the failing tests"}.items():
            with self.subTest(heard=heard):
                self.assertEqual(heard_slips(heard), meant)
        # Words that mean something else are left alone.
        for other in ("as soon as possible", "task list", "fast forward", "movies tonight"):
            self.assertEqual(agent_slip(other), other)
            self.assertEqual(heard_slips(other), other)
