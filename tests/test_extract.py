"""Key sentences without a model (Luhn 1958), and a README summary as two checked steps."""

from __future__ import annotations

import unittest

from tests.test_assistant import FakeAssistant
from tests.test_browse import _browser, sentence, word
from voice_os.agent import COMPOUNDS, is_step, split_steps
from voice_os.extract import key_sentences, sentences

ARTICLE = (
    "Kalman filters estimate the state of a moving robot from noisy sensors. "
    "Home Blog About Contact\n\n"
    "The filter predicts the state, then corrects the prediction with each new sensor reading. "
    "Many people enjoy coffee in the morning before work starts. "
    "A good noise model makes the Kalman filter trust each sensor reading the right amount. "
    "Subscribe now!"
)


class KeySentenceTests(unittest.TestCase):
    def test_sentences_split_on_ends_and_paragraphs(self):
        self.assertEqual(sentences("One two. Three four?\n\nFive six"), ["One two.", "Three four?", "Five six"])

    def test_the_sentences_dense_in_recurring_words_are_kept_in_their_order(self):
        picked = key_sentences(ARTICLE)
        self.assertEqual(picked, [
            "Kalman filters estimate the state of a moving robot from noisy sensors.",
            "The filter predicts the state, then corrects the prediction with each new sensor reading.",
            "A good noise model makes the Kalman filter trust each sensor reading the right amount.",
        ])
        self.assertNotIn("coffee", " ".join(picked))

    def test_menus_noise_and_short_lines_are_never_picked_and_nothing_is_invented(self):
        self.assertEqual(key_sentences("Home | Blog | About | Contact\n\n§§ ## 12 34 56 78 90 ##\n\nSign in"), [])
        for picked in key_sentences(ARTICLE):
            self.assertIn(picked, ARTICLE)

    def test_fragments_from_broken_lines_and_flattened_lists_are_not_picked(self):
        # The shape of the OCR text of a GitHub README (2026-11-01).
        text = ("narrated video, and a laboratory. Classroom (the board, written out) video (narrated, with chapters) "
                "[Laboratory (Python in the browser) Practice (quiz and exercises) a publication.\n\n"
                "ClassroomOS turns a lesson into a narrated video, a laboratory and a practice quiz. "
                "Each lesson starts from the notes a teacher writes for the lesson.")
        self.assertEqual(key_sentences(text), [
            "ClassroomOS turns a lesson into a narrated video, a laboratory and a practice quiz.",
            "Each lesson starts from the notes a teacher writes for the lesson.",
        ])

    def test_the_length_limit(self):
        long = " ".join(f"Robots and sensors need careful filter design number {index}." for index in range(10))
        self.assertLessEqual(sum(len(item) for item in key_sentences(long, max_chars=120)), 120)


class PageSummaryTests(unittest.TestCase):
    def test_without_a_model_the_page_s_own_key_sentences_are_said(self):
        lines = ["Kalman filters estimate the state of a moving robot from noisy sensors.",
                 "The filter predicts the state, then corrects the prediction with each new sensor reading.",
                 "Many people enjoy coffee in the morning before work starts."]
        page = [word("example.com/kalman", 300, 40, (1, 1, 1))]
        for index, line in enumerate(lines):
            page += sentence(line, 200 + 40 * index, (2 + index, 1, 1))
        model = FakeAssistant()
        model.key = ""
        _desk, _screen, actor = _browser(["Kalman notes"], {"Kalman notes": page}, local_model=model)
        said = actor.accept("summarize this page")
        self.assertTrue(said.startswith("Kalman notes. Without a language model, its key sentences are: Kalman filters"), said)
        self.assertEqual(model.prompts, [])
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])


class CompoundTests(unittest.TestCase):
    def test_summarize_its_readme_is_two_steps_each_checked_on_its_own(self):
        self.assertEqual(split_steps("open github, find my classroom os repository, and summarize its readme"),
                         ["open github", "find my classroom os repository", "open its read me", "summarize this page"])
        self.assertEqual(split_steps("summarize the read me"), ["open its read me", "summarize this page"])
        self.assertEqual(split_steps("read its read me"), ["open its read me", "read this page"])
        for parts in COMPOUNDS.values():
            for part in parts:
                self.assertTrue(is_step(part), part)

    def test_other_sentences_are_unchanged(self):
        self.assertEqual(split_steps("open firefox navigate to git hub find my classroom os repository and open its read me"),
                         ["open firefox", "navigate to git hub", "find my classroom os repository", "open its read me"])
        self.assertEqual(split_steps("summarize this page"), ["summarize this page"])


if __name__ == "__main__":
    unittest.main()
