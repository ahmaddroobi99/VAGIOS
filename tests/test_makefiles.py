"""New folders and text files in scratch home folders, and a model's text written into a stand-in Mousepad."""

from __future__ import annotations

import errno
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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


class GoalScopeTests(unittest.TestCase):
    """A task (an autopilot plan, a task of several steps) saves the summaries it made, never an earlier goal's
    (audit: summaries-accumulate-across-goals)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        (self.home / "Documents").mkdir()
        self.actor = _actor(Desk())
        self.actor.runtime.home = self.home

    def test_a_second_goal_in_the_same_session_saves_only_its_own_summaries(self):
        from voice_os.report import add_to_report

        notes = self.actor.runtime.notes
        add_to_report(notes, "Page one", "First finding.", "https://example.org/one", "plan1")
        add_to_report(notes, "Page two", "Second finding.", "https://example.org/two", "plan1")
        add_to_report(notes, "Page three", "Third finding.", "https://example.org/three", "plan2")
        self.actor.runtime.memory.task_source = lambda: "plan2"
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertIn("will hold 1 summary (Page three), about 2 words", said)
        self.actor.accept("approve")
        self.assertEqual((self.home / "Documents" / "robotics-findings.txt").read_text(),
                         "Page three\nhttps://example.org/three\nThird finding.\n")
        # The report itself keeps all three, for "read the report".
        self.assertTrue(self.actor.accept("read the report").startswith("Report of 3 pages."))

    def test_a_plan_continued_after_a_restart_still_knows_its_own_summaries(self):
        from types import SimpleNamespace

        from voice_os.contextstore import ContextStore
        from voice_os.makefiles import preview_save_summary
        from voice_os.report import add_to_report

        path = Path(tempfile.mkdtemp()) / "context.sqlite3"
        notes: dict[str, object] = {}
        add_to_report(notes, "Old page", "An older finding.", "https://example.org/old")
        add_to_report(notes, "Page one", "First finding.", "https://example.org/one", "plan1")
        add_to_report(notes, "Page two", "Second finding.", "https://example.org/two", "plan2")
        ContextStore(path, task=lambda: "plan2").sync(notes)
        restored: dict[str, object] = {}
        ContextStore(path).restore(restored)
        self.assertEqual(restored["reports"], notes["reports"])
        ctx = SimpleNamespace(notes=restored, home=self.home,
                              memory=SimpleNamespace(current_task=lambda active_only=False: "plan2"))
        said, ready = preview_save_summary({"name": "notes", "where": "documents"}, ctx)
        self.assertTrue(ready)
        self.assertIn("will hold 1 summary (Page two)", said)

    def test_the_same_page_summarized_again_in_one_task_is_kept_once(self):
        from voice_os.report import add_to_report, report_entries

        notes: dict[str, object] = {}
        add_to_report(notes, "Page one", "First try.", "https://example.org/one", "plan1")
        add_to_report(notes, "Page one", "Once more, after a restart.", "https://example.org/one", "plan1")
        add_to_report(notes, "Page one", "Another goal's summary.", "https://example.org/one", "plan2")
        add_to_report(notes, "Page one", "A single command's.", "https://example.org/one")
        # Two pages whose addresses were not read may be different pages: both are kept.
        add_to_report(notes, "this page", "One page.", "", "plan1")
        add_to_report(notes, "this page", "Another page.", "", "plan1")
        self.assertEqual(report_entries(notes["reports"]),
                         [("Page one", "Once more, after a restart.", "https://example.org/one"),
                          ("Page one", "Another goal's summary.", "https://example.org/one"),
                          ("Page one", "A single command's.", "https://example.org/one"),
                          ("this page", "One page.", ""), ("this page", "Another page.", "")])


class EarlierSummaryTests(unittest.TestCase):
    """When a save holds summaries made before the request (by an earlier goal, or all of them for a task that made
    none), its preview says how many (audit: save-summary-includes-earlier-summaries)."""

    def setUp(self):
        from voice_os.report import add_to_report

        self.home = Path(tempfile.mkdtemp())
        (self.home / "Documents").mkdir()
        self.actor = _actor(Desk())
        self.actor.runtime.home = self.home
        self.notes = self.actor.runtime.notes
        add_to_report(self.notes, "Page one", "First finding.", "https://example.org/one", "plan1")
        add_to_report(self.notes, "Page two", "Second finding.", "https://example.org/two", "plan1")

    def test_a_single_save_says_how_many_an_earlier_goal_made(self):
        from voice_os.report import add_to_report

        add_to_report(self.notes, "Page three", "Third finding.", "https://example.org/three")
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertIn("will hold 3 summaries (Page one; Page two; Page three), including 2 from earlier, about 6 words",
                      said)

    def test_a_goal_that_summarized_nothing_says_they_are_all_from_earlier(self):
        self.actor.runtime.memory.task_source = lambda: "plan2"
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertIn("will hold 2 summaries (Page one; Page two), all from earlier, about 4 words", said)

    def test_after_a_restart_the_earlier_ones_are_still_counted(self):
        from types import SimpleNamespace

        from voice_os.contextstore import ContextStore
        from voice_os.makefiles import preview_save_summary
        from voice_os.report import add_to_report

        add_to_report(self.notes, "Page three", "Third finding.", "https://example.org/three")
        path = Path(tempfile.mkdtemp()) / "context.sqlite3"
        ContextStore(path).sync(self.notes)
        restored: dict[str, object] = {}
        ContextStore(path).restore(restored)
        ctx = SimpleNamespace(notes=restored, home=self.home,
                              memory=SimpleNamespace(current_task=lambda active_only=False: ""))
        said, ready = preview_save_summary({"name": "notes", "where": "documents"}, ctx)
        self.assertTrue(ready)
        self.assertIn("will hold 3 summaries (Page one; Page two; Page three), including 2 from earlier", said)

    def test_a_goal_s_own_summaries_are_not_from_earlier(self):
        self.actor.runtime.memory.task_source = lambda: "plan1"
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertIn("will hold 2 summaries (Page one; Page two), about 4 words", said)
        self.assertNotIn("earlier", said)


class FailedWriteTests(unittest.TestCase):
    """A file whose text cannot be written (a full disk) is not left behind empty, and why is kept
    (audit: failed-write-leaves-empty-file)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.documents = self.home / "Documents"
        self.documents.mkdir()
        self.actor = _actor(Desk())
        self.actor.runtime.home = self.home

    def _full_disk(self):
        """os.fdopen whose writes of any bytes into this test's Documents fail as on a full disk (ENOSPC)."""
        real = os.fdopen
        documents = os.path.realpath(self.documents) + os.sep

        class Full:
            def __init__(self, handle):
                self.handle = handle

            def write(self, data):
                if data:
                    raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
                return 0

            def __getattr__(self, name):
                return getattr(self.handle, name)

            def __enter__(self):
                return self

            def __exit__(self, *_exc):
                self.handle.close()
                return False

        def fdopen(fd, *args, **kwargs):
            where = os.readlink(f"/proc/self/fd/{fd}")
            handle = real(fd, *args, **kwargs)
            return Full(handle) if where.startswith(documents) else handle

        return mock.patch("os.fdopen", fdopen)

    def test_a_summary_file_that_cannot_be_written_is_removed_and_the_cause_kept(self):
        self.actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one")]
        self.actor.accept("save the summary to a text file called robotics findings")
        with self._full_disk():
            said = self.actor.accept("approve")
        self.assertEqual(sorted(self.documents.iterdir()), [])
        self.assertIn("No space left on device", said)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("save_summary_file", False))
        self.assertIn("ENOSPC", record["evidence"])
        self.assertIn("ENOSPC", self.actor.accept("what failed"))
        # Once there is room the same name is free again: no "-2" beside an empty file.
        self.actor.accept("save the summary to a text file called robotics findings")
        self.assertEqual(self.actor.accept("approve"),
                         "Made the file robotics-findings.txt in Documents with 1 summary and its web address.")

    def test_a_text_file_that_cannot_be_written_is_removed_too(self):
        with self._full_disk():
            said = self.actor.accept("create a text file called plan dot txt in my documents folder saying first draft")
        self.assertEqual(sorted(self.documents.iterdir()), [])
        self.assertIn("No space left on device", said)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("create_file", False))
        self.assertIn("ENOSPC", record["evidence"])


class BindingTests(unittest.TestCase):
    """The approval of "save the summaries" covers the exact file its preview names and the exact text: the run writes
    nothing else (audit: save-summary-approval-not-bound-to-content)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.documents = self.home / "Documents"
        self.documents.mkdir()
        self.actor = _actor(Desk())
        self.actor.runtime.home = self.home
        self.actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one"),
                                               ("Page two", "Second finding.", "https://example.org/two")]

    def test_the_preview_names_the_exact_file_and_the_approval_covers_it(self):
        (self.documents / "robotics-findings.txt").write_text("older\n")
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertTrue(said.startswith("The new file robotics-findings-2.txt in your documents folder will hold 2 "
                                        "summaries (Page one; Page two)"), said)
        asked = self.actor.runtime.audit.records[-1]
        self.assertEqual((asked["approval"], asked["arguments"]["file"]), ("pending", "robotics-findings-2.txt"))
        self.assertEqual(self.actor.accept("approve"),
                         "Made the file robotics-findings-2.txt in Documents with 2 summaries and their web addresses.")
        self.assertEqual((self.documents / "robotics-findings.txt").read_text(), "older\n")

    def test_summaries_that_changed_after_the_preview_are_not_written(self):
        self.assertIn("will hold 2 summaries", self.actor.accept("save the summary to a text file called robotics findings"))
        self.actor.runtime.notes["reports"].append(("Page three", "Third finding.", "https://example.org/three"))
        self.assertEqual(self.actor.accept("approve"), "The summaries changed after you were asked, so I saved nothing. "
                                                       "Say it again to hear what would be saved.")
        self.assertEqual(sorted(self.documents.iterdir()), [])
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_a_file_that_appears_after_the_preview_is_not_swapped_for_another(self):
        self.actor.accept("save the summary to a text file called robotics findings")
        (self.documents / "robotics-findings.txt").write_text("made meanwhile\n")
        self.assertEqual(self.actor.accept("approve"), "A file called robotics-findings.txt appeared in Documents after "
                                                       "you were asked, so I saved nothing. Say it again for a new name.")
        self.assertEqual([path.name for path in self.documents.iterdir()], ["robotics-findings.txt"])
        self.assertEqual((self.documents / "robotics-findings.txt").read_text(), "made meanwhile\n")

    def test_a_step_that_was_never_previewed_writes_nothing(self):
        from types import SimpleNamespace

        from voice_os.cancel import CancelToken
        from voice_os.makefiles import run_save_summary

        ctx = SimpleNamespace(notes=dict(self.actor.runtime.notes), home=self.home, cancel=CancelToken())
        said = run_save_summary({"name": "robotics findings", "where": "documents"}, ctx)
        self.assertTrue(said.startswith("I was not asked about an exact file, so I saved nothing."), said)
        self.assertEqual(sorted(self.documents.iterdir()), [])

    @staticmethod
    def _long(task=""):
        """Fifteen summaries (pages A to O) whose blocks in the file are 1998 characters each: ten fit in one file."""
        letters = "ABCDEFGHIJKLMNO"
        kept = [(f"Page {letter}", (f"Finding {letter}: " + "word " * 400)[:1968] + ".",
                 f"https://example.org/{letter.lower()}") for letter in letters]
        return [(*entry, task) if task else entry for entry in kept]

    def test_text_too_long_for_one_file_is_said_and_only_whole_newest_summaries_are_written(self):
        self.actor.runtime.notes["reports"] = self._long()
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertIn("will hold 10 summaries (Page F; Page G; Page H; Page I; Page J and 5 more)", said)
        self.assertIn("the 5 oldest summaries kept do not fit in one file and are left out", said)
        self.assertEqual(self.actor.accept("approve"),
                         "Made the file robotics-findings.txt in Documents with 10 summaries and their web addresses. "
                         "The 5 oldest did not fit in one file, so it does not have them.")
        text = (self.documents / "robotics-findings.txt").read_text()
        blocks = text.rstrip("\n").split("\n\n")
        self.assertEqual([block.split("\n")[0] for block in blocks], [f"Page {letter}" for letter in "FGHIJKLMNO"])
        self.assertTrue(all(len(block) == 1998 and block.endswith(".") for block in blocks))

    def test_a_goal_whose_own_summaries_do_not_fit_saves_nothing(self):
        self.actor.runtime.notes["reports"] = self._long("plan1")
        self.actor.runtime.memory.task_source = lambda: "plan1"
        said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertTrue(said.startswith("The 15 summaries of this request come to more than the 20000 characters one "
                                        "saved file holds, so I saved nothing."), said)
        self.assertIsNone(self.actor.runtime.pending)
        self.assertEqual(sorted(self.documents.iterdir()), [])

    def test_a_preview_that_fails_asks_nothing_and_runs_nothing(self):
        with mock.patch("voice_os.makefiles._gathered", side_effect=RuntimeError("broken")):
            said = self.actor.accept("save the summary to a text file called robotics findings")
        self.assertEqual(said, "I could not work out what that would do, so I did nothing.")
        self.assertIsNone(self.actor.runtime.pending)
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(sorted(self.documents.iterdir()), [])
