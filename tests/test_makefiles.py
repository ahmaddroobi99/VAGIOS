"""New folders and text files in scratch home folders, and a model's text written into a stand-in Mousepad."""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path

from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.assistant import Answer
from voice_os.makefiles import spoken_name


class NameTests(unittest.TestCase):
    def test_spoken_names_become_plain_names_and_odd_ones_are_refused(self):
        self.assertEqual(spoken_name("aios test"), "aios-test")
        self.assertEqual(spoken_name("notes dot txt"), "notes.txt")
        self.assertEqual(spoken_name("my underscore file"), "my_file")
        for bad in ("dot hidden", "a/b", "dot dot", "passwords", "x" * 70):
            self.assertEqual(spoken_name(bad), "", bad)


class CreateTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        (self.home / "Documents").mkdir()
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        self.actor = _actor(desk)
        self.actor.runtime.home = self.home

    def test_a_folder_then_a_file_inside_it_from_one_sentence(self):
        said = self.actor.accept("create a folder called aios test in my home directory and create a text file inside it")
        self.assertTrue(said.startswith("Done, 2 steps."), said)
        folder = self.home / "aios-test"
        self.assertTrue(folder.is_dir())
        made = folder / "notes.txt"
        self.assertEqual((made.read_bytes(), stat.S_IMODE(os.stat(made).st_mode)), (b"", 0o600))
        records = self.actor.runtime.audit.records[-2:]
        self.assertEqual([(r["capability"], r["tier"], r["verified"]) for r in records],
                         [("create_folder", 1, True), ("create_file", 1, True)])

    def test_text_names_and_places_and_nothing_is_ever_overwritten(self):
        self.actor.accept("create a folder called reports in my documents folder")
        said = self.actor.accept("create a text file called plan dot txt inside it saying first draft")
        self.assertEqual(said, "Made the file plan.txt in reports with 2 words.")
        self.assertEqual((self.home / "Documents" / "reports" / "plan.txt").read_text(), "first draft\n")
        self.assertEqual(self.actor.accept("create a folder called reports in my documents folder"),
                         "There is already something called reports there, so I made nothing.")
        self.assertEqual(self.actor.accept("create a text file called plan dot txt inside it saying other"),
                         "There is already a file called plan.txt there, so I changed nothing.")
        self.assertEqual((self.home / "Documents" / "reports" / "plan.txt").read_text(), "first draft\n")
        # A trailing spoken "txt" is the extension, not part of the name.
        self.assertEqual(self.actor.accept("create a text file called robotics summary txt inside it"),
                         "Made the file robotics-summary.txt in reports, empty.")

    def test_inside_it_needs_a_folder_made_first(self):
        self.assertEqual(self.actor.accept("create a text file inside it"),
                         "Say which folder first: no folder was made in this session.")


class ComposeTests(unittest.TestCase):
    def test_a_model_text_is_typed_into_mousepad_and_read_back(self):
        from tests.test_m4 import Pad

        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        model = FakeAssistant(answer=Answer(text="A **Kalman filter** blends a prediction with noisy measurements.",
                                            model="stub", stop_reason="end_turn"))
        actor = _actor(desk, agent_model=model)
        said = actor.accept("write a short explanation of kalman filtering")
        self.assertEqual(desk.body[wid], "A Kalman filter blends a prediction with noisy measurements.")
        self.assertIn("kalman filtering", model.prompts[0])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("insert_text", True), said)

    def test_without_a_model_it_says_why(self):
        model = FakeAssistant(key="")
        actor = _actor(Desk(), agent_model=model)
        self.assertTrue(actor.accept("write a short explanation of kalman filtering").startswith("Writing that needs a language model"))


if __name__ == "__main__":
    unittest.main()


class SaveSummaryTests(unittest.TestCase):
    def test_the_sessions_summaries_become_a_new_text_file_and_nothing_is_overwritten(self):
        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = _actor(Desk())
        actor.runtime.home = home
        self.assertEqual(actor.accept("save the summary to a text file"),
                         "There is no summary yet. Open a page and say summarize this page first.")
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one"),
                                          ("Page two", "Second finding.", "https://example.org/two?q=robots")]
        said = actor.accept("save the summary to a text file called robotics findings")
        # Phase 7: the file is previewed and written only after "approve" (save_summary_file is tier 2).
        self.assertEqual(said, "The new file robotics findings in your documents folder will hold 2 summaries (Page one; "
                               "Page two), about 4 words; nothing is overwritten. Say approve to Save the page summaries "
                               "as a text file called robotics findings in your documents folder.")
        self.assertFalse((home / "Documents" / "robotics-findings.txt").exists())
        said = actor.accept("approve")
        self.assertEqual(said, "Made the file robotics-findings.txt in Documents with 2 summaries and their web addresses.")
        saved = home / "Documents" / "robotics-findings.txt"
        first = ("Page one\nhttps://example.org/one\nFirst finding.\n\n"
                 "Page two\nhttps://example.org/two?q=robots\nSecond finding.\n")
        self.assertEqual(saved.read_text(), first)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (True, "file bytes match"))
        # Saved again: a new file with the next free number; the first is left as it was. An address that was not
        # read is said and written as not read, never made up.
        actor.runtime.notes["reports"].append(("Page three", "Third finding.", ""))
        self.assertTrue(actor.accept("save the summary to a text file called robotics findings").startswith(
            "The new file robotics findings in your documents folder will hold 3 summaries"))
        self.assertEqual(actor.accept("approve"),
                         "Made the file robotics-findings-2.txt in Documents with 3 summaries. The web address of 1 "
                         "could not be read, so the file does not have it.")
        self.assertEqual(saved.read_text(), first)
        self.assertTrue((home / "Documents" / "robotics-findings-2.txt").read_text().endswith(
            "Page three\n(web address not read)\nThird finding.\n"))
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
