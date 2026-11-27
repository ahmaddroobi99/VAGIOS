"""References that survive a restart (voice_os.remember, voice_os.contextstore): "open the second result", "summarize
it", "save that summary", then, in a new actor over the same state folder, "what do you remember" and "open it
again"; asking when "it" is two things; saying so when it is nothing, gone or expired; forgetting for real.

A stand-in Firefox and the Bridge add-on's report (tests.test_bridge_results), a temporary home (tests.test_fileagent)
and a scripted model. No browser, desktop, network or real home folder; every state folder is temporary.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import tempfile
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator
from unittest import mock

from tests.test_autonomy import Scripted
from tests.test_contextstore import _locked
from tests.test_bridge_results import BridgeScreen, ClickDesk, WIKI, _snapshot, results_page
from tests.test_browse import NOTES
from tests.test_fileagent import _home
from voice_os import fileops, pagecontrol, paths, remember
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.files import load_library
from voice_os.contextstore import OPENED_FILE, OPENED_PAGE, RETENTION_SECONDS, ContextStore
from voice_os.options import place
from voice_os.pagecontrol import web_results_from
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import Runtime
from tests.grants import with_grant

WIKI_TITLE = "Kalman filter - Wikipedia — Mozilla Firefox"
SUMMARY = "It explains how the filter estimates a state from noisy measurements."


class PageScreen(BridgeScreen):
    """The add-on's report and address, and OCR that reads the Wikipedia page's words once it is in front."""

    def words(self, wid: int) -> list[Any]:
        self.ocr_reads += 1
        return list(NOTES) if "Wikipedia" in self.desk.title(wid) else []


class MemoryTestCase(unittest.TestCase):
    def setUp(self) -> None:
        old = pagecontrol.SETTLE_SECONDS, remember.OPEN_SECONDS, remember.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS, remember.OPEN_SECONDS, remember.SETTLE_SECONDS = 0.2, 1.0, 0.2
        self.addCleanup(self._restore, old)
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.home = _home()
        self.spawned: list[tuple[str, ...]] = []

    @staticmethod
    def _restore(old: tuple[float, float, float]) -> None:
        pagecontrol.SETTLE_SECONDS, remember.OPEN_SECONDS, remember.SETTLE_SECONDS = old

    def actor(self, model: Any = None, **mode: bool) -> Actor:
        """A new actor, as after a restart: a fresh Firefox showing the results, the same state folder and home."""
        desk = ClickDesk()
        screen = PageScreen(desk)
        desk.screen = screen
        places = {result.title: result.screen for result in web_results_from(_snapshot(results_page()))}
        desk.opens[places["Kalman filter - Wikipedia"]] = (WIKI_TITLE, WIKI)

        def spawn(argv: tuple[str, ...]) -> None:
            self.spawned.append(tuple(argv))
            if argv[0] == "firefox":
                desk._set_title(WIKI_TITLE if argv[-1] == WIKI else "Some other page — Mozilla Firefox")
                screen.address, screen.page = argv[-1], None
            else:
                desk.add("code" if argv[0] == "code" else "evince", f"{Path(argv[-1]).name} - viewer")

        actor = Actor(desk, CancelToken(), spawn=spawn, screen=screen, agent_model=model,
                      audit=AuditLog(self.state / "audit.jsonl"), tasks=self.state / "tasks.sqlite3",
                      context=self.state / "context.sqlite3", **{"effects": memory_log(), **mode})
        actor.runtime.home = self.home
        # File plans and their batch journal stay in this test's state folder, not the checkout's state/fileops.
        actor.runtime.fileops_dir = self.state / "fileops"
        self.desk = desk
        self.screen = screen
        return actor

    def raw(self) -> bytes:
        return (self.state / "context.sqlite3").read_bytes()

    def approved(self, actor: Actor, phrase: str) -> str:
        """A forget asks first (I-8, tier 2): its question, with everything still remembered, then what "approve"
        said. tests/test_confirm_forgets.py holds the tests of the question itself."""
        asked = actor.accept(phrase)
        self.assertIn("Say approve to ", asked)
        self.assertNotIn("Forgotten", asked)
        self.assertTrue(actor.memory.entries, "nothing is forgotten before approve")
        self.assertEqual(actor.runtime.audit.records[-1]["approval"], "pending")
        return actor.accept("approve")


class RestartTests(MemoryTestCase):
    def test_open_summarize_save_then_after_a_restart_remember_and_open_it_again(self):
        actor = self.actor(Scripted(SUMMARY))
        self.assertEqual(actor.accept("open the second result"), f"Opened Kalman filter - Wikipedia, at {WIKI}.")
        self.assertEqual(actor.accept("summarize it"), f"Kalman filter - Wikipedia. {SUMMARY}")
        self.assertIn("Say approve to", actor.accept("save that summary"))
        self.assertEqual(actor.accept("approve"),
                         "Made the file summary.txt in Documents with 1 summary and its web address.")
        saved = (self.home / "Documents" / "summary.txt").read_text(encoding="utf-8")
        # Within the session: "what do you remember" says the three, newest first.
        said = actor.accept("what do you remember about this task")
        self.assertEqual(said, "About this task I remember, newest first: the file summary.txt you made in Documents; "
                               "the summary of Kalman filter - Wikipedia; the page Kalman filter - Wikipedia, at "
                               "en.wikipedia.org. I keep them for 7 days.")

        again = self.actor()
        said = again.accept("what do you remember")
        self.assertTrue(said.startswith(
            "I remember, newest first: the file summary.txt you made in Documents; the summary of Kalman filter - "
            "Wikipedia; the page Kalman filter - Wikipedia, at en.wikipedia.org. I keep them for 7 days. Lately: "), said)
        # The last actions come from the audit log, which is read, not copied.
        self.assertIn("save the page summaries as a text file called summary", said)
        # The reply names titles: the audit log keeps only its length.
        self.assertEqual(again.runtime.audit.records[-1]["outcome"],
                         f"Said {len(said)} characters; the words are not kept.")
        self.assertEqual(again.accept("open it again"), "Opened Kalman filter - Wikipedia again.")
        self.assertEqual(self.spawned[-1], ("firefox", "--new-tab", WIKI))
        self.assertTrue(again.runtime.audit.records[-1]["verified"])
        self.assertEqual(again.runtime.audit.records[-1]["tier"], 1)
        # "save that summary" saves the summary remembered from before the restart, as a new file.
        self.assertTrue(again.accept("save that summary").startswith(
            "The new file summary in your documents folder will hold 1 summary (Kalman filter - Wikipedia)"))
        self.assertEqual(again.accept("approve"),
                         "Made the file summary-2.txt in Documents with 1 summary and its web address.")
        self.assertEqual((self.home / "Documents" / "summary-2.txt").read_text(encoding="utf-8"), saved)

    def test_the_folder_and_file_in_use_and_the_file_opened_survive_a_restart(self):
        actor = self.actor()
        self.assertTrue(actor.accept("find the latest version of my resume").startswith("The newest is Resume_2026.pdf"))
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        again = self.actor()
        self.assertEqual(again.accept("open it again"), "Resume_2026.pdf is open again.")
        self.assertEqual(self.spawned[-1], ("xdg-open", str(self.home / "Downloads" / "Resume_2026.pdf")))
        self.assertTrue(again.runtime.audit.records[-1]["verified"])

    def test_summarize_it_reads_only_the_page_opened_last_and_says_which_is_in_front(self):
        actor = self.actor(Scripted(SUMMARY))
        actor.accept("open the second result")
        again = self.actor(Scripted(SUMMARY))
        # The new Firefox shows the results page, not the page opened before the restart: nothing is read.
        self.assertEqual(again.accept("summarize it"),
                         "The page in front is kalman filter at DuckDuckGo, not Kalman filter - Wikipedia, the page I "
                         "opened last. Say open it again first, or summarize this page.")
        self.assertEqual(self.screen.ocr_reads, 0)
        again.accept("open it again")
        self.assertEqual(again.accept("summarize it"), f"Kalman filter - Wikipedia. {SUMMARY}")


class ReferenceTests(MemoryTestCase):
    def test_it_meaning_a_page_and_a_file_is_asked_about_never_guessed(self):
        actor = self.actor()
        actor.accept("open the second result")
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        opened = len(self.spawned)
        self.assertEqual(actor.accept("open it again"),
                         "Do you mean the page Kalman filter - Wikipedia, or the file Resume_2026.pdf? Say open the page "
                         "again, or open the file again.")
        self.assertEqual(len(self.spawned), opened)
        self.assertEqual(actor.accept("open the page again"), "Opened Kalman filter - Wikipedia again.")
        self.assertEqual(actor.accept("open the file again"), "Resume_2026.pdf is open again.")
        self.assertEqual([argv[0] for argv in self.spawned[opened:]], ["firefox", "xdg-open"])

    def test_nothing_remembered_is_said_and_nothing_opens(self):
        actor = self.actor()
        replies = {
            "open it again": "I remember no page or file that I opened, so there is nothing to open again.",
            "open the page again": "I remember no page that I opened, so there is nothing to open again.",
            "open the file again": "I remember no file that I opened, so there is nothing to open again.",
            "summarize it": "I remember no page that I opened, so I do not know which page you mean. Say summarize "
                            "this page for the page in front.",
            "forget that": "I remember nothing, so there is nothing to forget.",
            "clear this task context": "I remember nothing about this task, so there is nothing to clear.",
            "what do you remember": "I remember nothing yet.",
        }
        for phrase, reply in replies.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(actor.accept(phrase), reply)
        self.assertEqual(self.spawned, [])

    def test_an_expired_page_is_not_opened_after_a_restart_or_in_a_long_session(self):
        old = ContextStore(self.state / "context.sqlite3", clock=lambda: time.time() - RETENTION_SECONDS - 60)
        old.sync({OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}})
        actor = self.actor()
        expired = ("I kept the page Kalman filter - Wikipedia, at en.wikipedia.org for 7 days, and that time is up, "
                   "so I no longer know it.")
        self.assertEqual(actor.accept("open it again"), expired)
        self.assertNotIn(b"Kalman", self.raw())
        # In a session that outlives the week, the page expires there too.
        actor.accept("open the second result")
        actor.memory.clock = lambda: time.time() + RETENTION_SECONDS + 1
        self.assertEqual(actor.accept("open it again"), expired)
        self.assertNotIn(OPENED_PAGE, actor.runtime.notes)
        self.assertEqual([argv for argv in self.spawned if argv[0] == "firefox"], [])

    def test_a_file_that_is_gone_or_a_page_without_an_address_is_not_opened(self):
        actor = self.actor()
        actor.accept("find the latest version of my resume")
        actor.accept("open it")
        (self.home / "Downloads" / "Resume_2026.pdf").unlink()
        opened = len(self.spawned)
        self.assertEqual(actor.accept("open the file again"), "Resume_2026.pdf is gone, so I did not open it.")
        actor.runtime.notes[OPENED_PAGE] = {"title": "Robot kinematics course", "url": ""}
        self.assertEqual(actor.accept("open the page again"),
                         "I did not read the address of Robot kinematics course when it opened, so I cannot open it "
                         "again. Say read the results, then open it by its number.")
        self.assertEqual(len(self.spawned), opened)

    def test_open_again_replays_only_an_https_host_and_path(self):
        """s3-open-again-replays-query and s3-download-navigation-tier-1: a spoken "again" (tier 1) never sends a
        remembered query again, and never opens a plain-http address or a file download."""
        actor = self.actor()
        actor.runtime.notes[OPENED_PAGE] = {"title": "Kalman filter - Wikipedia", "url": WIKI + "?action=confirm&id=7"}
        self.assertEqual(actor.accept("open the page again"), "Opened Kalman filter - Wikipedia again.")
        self.assertEqual(self.spawned[-1], ("firefox", "--new-tab", WIKI))
        for url in ("http://en.wikipedia.org/wiki/Kalman_filter", "https://example.com/releases/tool.deb"):
            with self.subTest(url=url):
                actor.runtime.notes[OPENED_PAGE] = {"title": "Tool", "url": url}
                opened = len(self.spawned)
                self.assertEqual(actor.accept("open the page again"),
                                 "I open only a remembered https page again, so I did not open Tool.")
                self.assertEqual(len(self.spawned), opened)

    def test_opening_again_is_tier_1_and_the_rest_tier_0(self):
        self.assertEqual(tier_for("open_again", {"what": "page"}, CAPABILITIES), 1)
        for name, arguments in (("recall_context", {"scope": "all"}), ("summarize_it", {}),
                                ("correct_remembered_place", {"phrase": "use the documents folder"})):
            self.assertEqual(tier_for(name, arguments, CAPABILITIES), 0, name)
        # The forgets ask first (tier 2 since I-8; they were tier 0 here).
        for name in ("forget_last", "clear_task_context", "correct_wrong_memory", "forget_project_context"):
            self.assertEqual(tier_for(name, {}, CAPABILITIES), 2, name)


class ForgetTests(MemoryTestCase):
    def test_forget_that_removes_the_newest_item_from_the_session_and_the_raw_file(self):
        actor = self.actor()
        actor.accept("find the latest version of my resume")
        actor.accept("open the second result")
        self.assertIn(WIKI.encode(), self.raw())
        self.assertEqual(self.approved(actor, "forget that"),
                         "Forgotten: the page Kalman filter - Wikipedia, at en.wikipedia.org. The log of past actions is "
                         "kept.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertNotIn(OPENED_PAGE, actor.runtime.notes)
        self.assertNotIn(WIKI.encode(), self.raw())
        self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())
        # The older item stays, here and after a restart.
        self.assertIn(b"Resume_2026.pdf", self.raw())
        self.assertEqual(self.actor().accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")

    def test_forget_that_after_open_it_forgets_that_file_wherever_it_is_remembered(self):
        # Found in Phase 7 review: the file opened was said to be forgotten, but the same path stayed remembered as the
        # file in use, in the session and in the file.
        actor = self.actor()
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        said = self.approved(actor, "forget that")
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertEqual(said, "Forgotten: the file Resume_2026.pdf you opened, in Downloads; also Resume_2026.pdf as "
                               "the file in use. The log of past actions is kept.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(place(actor.runtime.notes), (self.home / "Downloads", None))
        self.assertNotIn("Resume_2026", actor.accept("what do you remember about this task"))
        self.assertNotIn("Resume_2026", self.actor().accept("what do you remember about this task"))

    def test_forget_that_after_a_summary_forgets_that_summary_only(self):
        # Found in Phase 7 review: "forget that" after "summarize it" dropped every summary of the report.
        actor = self.actor(Scripted(SUMMARY))
        actor.runtime.notes["reports"] = [("Kalman Filter Tutorial", "An earlier summary.", "https://example.org/k")]
        actor.accept("open the second result")
        self.assertEqual(actor.accept("summarize it"), f"Kalman filter - Wikipedia. {SUMMARY}")
        self.assertEqual(self.approved(actor, "forget that"),
                         "Forgotten: the summary of Kalman filter - Wikipedia. The log of past actions is kept.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertNotIn(SUMMARY.encode(), self.raw())
        self.assertNotIn("summary", actor.runtime.notes)
        earlier = "Report of 1 page. 1, Kalman Filter Tutorial: An earlier summary."
        self.assertEqual(actor.accept("read the report"), earlier)
        self.assertEqual(self.actor().accept("read the report"), earlier)
        # Then the earlier one, and the item is gone.
        self.assertEqual(self.approved(actor, "forget that"),
                         "Forgotten: the summary of Kalman Filter Tutorial. The log of past actions is kept.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertNotIn(b"An earlier summary.", self.raw())
        self.assertNotIn("summaries", actor.memory.entries)

    def test_a_page_summarized_again_is_kept_once_as_the_newest(self):
        actor = self.actor(Scripted("A first try.", SUMMARY))
        actor.runtime.notes["reports"] = [("Kalman Filter Tutorial", "An earlier summary.", "https://example.org/k")]
        actor.accept("open the second result")
        actor.accept("summarize it")
        actor.accept("summarize it")
        self.assertEqual(actor.accept("read the report"),
                         f"Report of 2 pages. 1, Kalman Filter Tutorial: An earlier summary. 2, Kalman filter - "
                         f"Wikipedia: {SUMMARY}")
        self.assertNotIn(b"A first try.", self.raw())

    def test_clear_this_task_context_removes_only_this_tasks_items(self):
        actor = self.actor()
        self.assertEqual(actor.accept("create a folder called aios test in my home folder"),
                         "Made the folder aios-test in your home folder.")
        # One sentence of two commands is a task of several steps: what its steps leave belongs to that task.
        said = actor.accept("open the second result and find the latest version of my resume")
        self.assertTrue(said.startswith("Done, 2 steps."), said)
        task = actor.memory.entries["page"].task
        self.assertEqual(actor.tasks.recent(1)[0].task_id, task)
        self.assertEqual((actor.memory.entries["place"].task, actor.memory.entries["made"].task), (task, ""))
        self.assertEqual(actor.accept("what do you remember about this task"),
                         "About this task I remember, newest first: the folder Downloads and the file "
                         "Resume_2026.pdf in use; the page Kalman filter - Wikipedia, at en.wikipedia.org. I keep "
                         "them for 7 days. For this session only: the options I read last, from Downloads.")
        self.assertEqual(self.approved(actor, "clear this task context"),
                         "Cleared what I remembered for this task: the folder Downloads and the file Resume_2026.pdf "
                         "in use; the page Kalman filter - Wikipedia, at en.wikipedia.org. The log of past actions is "
                         "kept.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertNotIn(WIKI.encode(), self.raw())
        self.assertIn(b"aios-test", self.raw())
        self.assertEqual(sorted(actor.memory.entries), ["made"])
        # (The temporary home is not the home folder by name.)
        self.assertTrue(self.actor().accept("what do you remember").startswith(
            f"I remember, newest first: the folder aios-test you made in {self.home.name}."))

    def test_forget_the_context_clears_the_file_too(self):
        actor = self.actor()
        actor.accept("open the second result")
        actor.accept("find the latest version of my resume")
        self.assertEqual(self.approved(actor, "forget the context"),
                         "Forgotten: the folder, file, options and likes I was keeping for this task, and the pages, "
                         "summaries and files I remembered. The log of past actions is kept.")
        self.assertNotIn(WIKI.encode(), self.raw())
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertEqual(self.actor().accept("what do you remember about this task"),
                         "I remember nothing about this task.")


class ProjectScopeTests(MemoryTestCase):
    def rows(self) -> list[tuple[str, str]]:
        import sqlite3

        with sqlite3.connect(self.state / "context.sqlite3") as db:
            return sorted(db.execute("SELECT scope, item FROM items").fetchall())

    def test_another_project_in_use_offers_and_keeps_nothing_of_the_first(self):
        # Found in review of 887215c: after a switch, one step wrote the first project's page into the second's scope.
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        self.assertEqual(actor.accept("open the second result"), f"Opened Kalman filter - Wikipedia, at {WIKI}.")
        self.assertTrue(actor.accept("find the latest version of my resume").startswith("The newest is Resume_2026"))
        # Another project comes into use, as a step that names it ("what changed in the other project") sets it.
        actor.runtime.notes["project"] = "other"
        self.assertEqual(actor.accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")
        self.assertNotIn("Kalman", actor.accept("what do you remember about this task"))
        self.assertEqual({scope for scope, _item in self.rows()}, {"voice-os"})
        self.assertEqual(self.spawned, [])
        # Back in the first project, its page is there to open again.
        actor.runtime.notes["project"] = "voice-os"
        self.assertEqual(actor.accept("open the page again"), "Opened Kalman filter - Wikipedia again.")
        self.assertEqual(self.spawned, [("firefox", "--new-tab", WIKI)])

    def test_forget_this_project_leaves_none_of_its_pages_or_files_in_the_file(self):
        # Found in review of 887215c: a step in another project had copied the page into that project's scope, so
        # "forget this project" said the page was forgotten while its address stayed in the file.
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.accept("open the second result")
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        actor.runtime.notes["project"] = "other"
        actor.accept("what do you remember")
        actor.runtime.notes["project"] = "voice-os"
        said = self.approved(actor, "forget this project")
        for gone in (WIKI.encode(), b"Kalman filter - Wikipedia", b"Resume_2026", b"voice-os"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, self.raw())
        self.assertEqual(self.rows(), [])
        self.assertTrue(said.startswith("Forgotten for this project: the file Resume_2026.pdf you opened, in Downloads"),
                        said)
        self.assertIn("the page Kalman filter - Wikipedia, at en.wikipedia.org", said)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        again = self.actor()
        again.runtime.notes["project"] = "voice-os"
        self.assertEqual(again.accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")

    def test_after_a_restart_a_projects_items_come_back_once_it_is_in_use(self):
        # Found in review of 887215c: the window restores at start, before any project is in use, and entering the
        # project later never put its items back, so "open it again" and recall disagreed.
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        again = self.actor()
        # No project is in use yet: nothing of voice-os is offered.
        self.assertEqual(again.accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")
        again.runtime.notes["project"] = "voice-os"
        said = again.accept("what do you remember")
        self.assertTrue(said.startswith("I remember, newest first: the file Resume_2026.pdf you opened, in Downloads"),
                        said)
        self.assertEqual(again.accept("open it again"), "Resume_2026.pdf is open again.")
        self.assertEqual(self.spawned[-1], ("xdg-open", str(self.home / "Downloads" / "Resume_2026.pdf")))

    # Codex's tests of 887215c, ported: the scope is the project in use, "forget this project", "that is wrong",
    # the folder corrections and the weekday in recall.
    @with_grant("memory")
    def test_scope_is_current_project_and_forget_this_project_removes_only_that_scope(self):
        store = ContextStore(self.state / "context.sqlite3")
        notes = {"project": "voice-os", "place": {"folder": str(self.home)}}
        store.sync(notes)
        notes["project"] = "other"
        notes["place"] = {"folder": str(self.home / "Documents")}
        store.sync(notes)

        self.assertEqual([entry.item for entry in store.ordered(scope="voice-os")], ["place"])
        self.assertEqual([entry.item for entry in store.ordered(scope="other")], ["place"])

        store.forget_scope("voice-os", {"project": "voice-os"})
        self.assertEqual(store.ordered(scope="voice-os"), [])
        self.assertEqual([entry.item for entry in store.ordered(scope="other")], ["place"])

    def test_voice_forget_this_project_deletes_only_the_current_scope(self):
        actor = self.actor()
        actor.runtime.notes.update({"project": "voice-os", "place": {"folder": str(self.home / "Downloads")}})
        actor.memory.sync(actor.runtime.notes)
        actor.memory.sync({"project": "other", "place": {"folder": str(self.home / "Documents")}})
        actor.memory.restore(actor.runtime.notes)

        self.assertIn("Forgotten for this project:", self.approved(actor, "forget this project"))
        self.assertEqual(actor.memory.ordered(scope="voice-os"), [])
        self.assertEqual([entry.item for entry in actor.memory.ordered(scope="other")], ["place"])
        self.assertEqual(actor.memory.stored(scope="voice-os"), {})
        self.assertEqual(set(actor.memory.stored(scope="other")), {"place"})

    def test_that_is_wrong_forgets_the_newest_item_and_asks_for_a_correction(self):
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.runtime.notes["place"] = {"folder": str(self.home / "Downloads")}
        actor.memory.sync(actor.runtime.notes)

        reply = self.approved(actor, "that is wrong")
        self.assertIn("What should I remember instead?", reply)
        self.assertEqual(actor.memory.ordered(scope="voice-os"), [])

    def test_forget_this_project_does_not_clear_legacy_memory_without_a_project(self):
        actor = self.actor()
        actor.runtime.notes[OPENED_FILE] = str(self.home / "Downloads" / "Resume_2026.pdf")
        actor.memory.sync(actor.runtime.notes)

        self.assertIn("I do not know which project is current", actor.accept("forget this project"))
        self.assertIn("file", actor.memory.stored(scope="session:legacy"))

    def test_correction_phrases_overwrite_the_place_for_this_project(self):
        store = ContextStore(self.state / "context.sqlite3")
        notes = {"project": "voice-os", "place": {"folder": str(self.home / "Downloads")},
                 OPENED_FILE: str(self.home / "Downloads" / "Resume_2026.pdf")}
        store.sync(notes)
        updated = remember._apply_correction("no, the folder is Documents", notes, self.home)
        self.assertEqual(updated, str(self.home / "Documents"))
        self.assertEqual(notes["place"]["folder"], str(self.home / "Documents"))
        store.sync(notes)
        # The file opened stays remembered for the project, and after a restart in that project it opens again.
        self.assertIn(b"Resume_2026.pdf", self.raw())
        again = self.actor()
        again.runtime.notes["project"] = "voice-os"
        self.assertEqual(again.accept("open it again"), "Resume_2026.pdf is open again.")

    def test_voice_correction_resolves_and_persists_a_visible_folder(self):
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.runtime.notes["place"] = {"folder": str(self.home / "Downloads")}

        self.assertEqual(actor.accept("no, the folder is Documents"), "I will use Documents as the folder in use.")
        self.assertEqual(actor.runtime.notes["place"]["folder"], str(self.home / "Documents"))
        self.assertIn("place", actor.memory.stored(scope="voice-os"))

    def test_the_spoken_correction_has_no_comma_and_use_the_folder_works_too(self):
        # Found in review of 887215c: speech has no comma, so "no the folder is documents" matched nothing.
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.runtime.notes["place"] = {"folder": str(self.home / "Downloads")}
        self.assertEqual(actor.accept("no the folder is documents"), "I will use Documents as the folder in use.")
        self.assertEqual(place(actor.runtime.notes)[0], self.home / "Documents")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("use the downloads folder"), "I will use Downloads as the folder in use.")
        self.assertEqual(place(actor.runtime.notes)[0], self.home / "Downloads")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        # A name that no visible folder has changes nothing.
        self.assertEqual(actor.accept("no the folder is lidar"), "I could not find exactly one visible folder with "
                                                                  "that name, so I left the remembered folder unchanged.")
        self.assertEqual(place(actor.runtime.notes)[0], self.home / "Downloads")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_corrected_folder_overwrites_the_place_and_the_old_folders_file_is_not_in_use(self):
        # REQ-P8-005.3: the correction overwrites the place, as any new folder does (options.remember_place).
        actor = self.actor()
        self.assertTrue(actor.accept("find the latest version of my resume").startswith("The newest is Resume_2026"))
        self.assertEqual(actor.accept("no the folder is documents"), "I will use Documents as the folder in use.")
        self.assertEqual(place(actor.runtime.notes), (self.home / "Documents", None))
        self.assertEqual(actor.memory.stored()["place"][1], {"place": {"folder": str(self.home / "Documents")}})
        self.assertNotIn(b"Resume_2026", self.raw())

    def test_a_folder_correction_while_an_approval_waits_cannot_change_what_the_approved_step_acts_on(self):
        # Merge plan test (f). The actor answers "Say approve or reject." to anything else while an approval waits;
        # the runtime itself does not, so the correction is sent to it directly, as another path could.
        cv = self.home / "Documents" / "cv.pdf"
        cv.write_bytes(b"%PDF cv")
        actor = self.actor()
        runtime = actor.runtime
        runtime.notes["project"] = "voice-os"
        self.assertTrue(actor.accept("find the latest version of my resume").startswith("The newest is Resume_2026"))
        self.assertTrue(runtime.command("move these pdf files into a folder called invoices")
                        .startswith("Say approve to move 1 file into Downloads/invoices, a new folder."))
        self.assertEqual(actor.accept("no the folder is documents"), "Say approve or reject.")
        self.assertEqual(place(runtime.notes)[0], self.home / "Downloads")
        self.assertEqual(runtime.command("no the folder is documents"), "I will use Documents as the folder in use.")
        self.assertEqual(place(runtime.notes)[0], self.home / "Documents")
        self.assertEqual(runtime.approve("approve"), "Moved 1 file into Downloads/invoices. Say put everything back "
                                                     "to undo it.")
        # The approved files moved, and nothing of the corrected folder.
        self.assertTrue((self.home / "Downloads" / "invoices" / "Resume_2026.pdf").is_file())
        self.assertTrue(cv.is_file())
        self.assertFalse((self.home / "Documents" / "invoices").exists())

    def test_a_project_switch_while_an_approval_waits_refuses_the_approved_step(self):
        # Merge plan test (f): the other project's memory comes into the notes (ContextStore.enter), and the step
        # approved for the first project is refused by the target check, not run in the second.
        for name in ("one", "two"):
            (self.home / name).mkdir()
        roots = self.home / "roots.txt"
        roots.write_text(f"one\t{self.home / 'one'}\ntwo\t{self.home / 'two'}\n")
        memory = ContextStore(self.state / "context.sqlite3")
        memory.sync({"project": "two", "place": {"folder": str(self.home / "Documents")}})
        ran: list[Any] = []
        tests = replace(CAPABILITIES["run_tests"], run=lambda arguments, ctx: ran.append(ctx.notes.get("project")) or
                        "Ran.")
        runtime = Runtime(ClickDesk(), CancelToken(), files=load_library(roots), memory=memory,
                          capabilities={**CAPABILITIES, "run_tests": tests}, gateway=memory_gateway())
        runtime.home = self.home
        runtime.notes["project"] = "one"
        runtime.notes["place"] = {"folder": str(self.home / "Downloads")}
        memory.sync(runtime.notes)  # as the step that found the folder writes it through
        self.assertEqual(runtime.command("run the tests"),
                         "Say approve to run the declared tests of this project, which runs its code here.")
        runtime.notes["project"] = "two"
        said = runtime.command("what do you remember")
        self.assertIn("Documents", said)
        self.assertNotIn("Downloads", said)
        self.assertEqual(runtime.approve("approve"), "That target changed since you asked, so I did nothing. Say the "
                                                     "command again for the target you want.")
        self.assertEqual(ran, [])
        self.assertFalse(runtime.audit.records[-1]["verified"])
        # Neither project's memory took the other's folder.
        self.assertEqual(memory.stored(scope="two")["place"][1], {"place": {"folder": str(self.home / "Documents")}})
        self.assertEqual(memory.stored(scope="one")["place"][1], {"place": {"folder": str(self.home / "Downloads")}})

    def test_a_timed_out_steps_late_write_never_lands_in_the_next_project(self):
        # Found in the second review of the port: a step that timed out kept running on its worker and wrote the file
        # it opened into the notes after its write-through; the next step that brought another project into use
        # carried that write into the other project's scope.
        import threading

        late = self.home / "Downloads" / "Resume_2026.pdf"
        written = threading.Event()

        def slow(arguments: Any, ctx: Any) -> str:
            time.sleep(1.0)  # past the time limit and the runtime's 0.4 s wait for the worker
            try:
                ctx.notes[OPENED_FILE] = str(late)
            finally:
                written.set()
            return "Done."

        def switch(arguments: Any, ctx: Any) -> str:
            ctx.notes["project"] = "two"
            return "Opened two."

        memory = ContextStore(self.state / "context.sqlite3", roots=lambda: ())
        capabilities = {**CAPABILITIES,
                        "recall_context": replace(CAPABILITIES["recall_context"], run=slow, timeout_s=0.2),
                        # A stand-in step that brings another project into use; it is no forget, so it runs as a
                        # plain step, without the forget's question (I-8) or binding.
                        "clear_task_context": replace(CAPABILITIES["clear_task_context"], run=switch, tier=0,
                                                      preview=None, bind=None,
                                                      verify=lambda arguments, ctx, said: (True, "switched"))}
        runtime = Runtime(ClickDesk(), CancelToken(), memory=memory, capabilities=capabilities, gateway=memory_gateway())
        runtime.home = self.home
        runtime.notes["project"] = "one"
        self.assertEqual(runtime.command("what do you remember"), "That timed out.")
        self.assertTrue(written.wait(5))
        self.assertEqual(runtime.command("clear this task context"), "Opened two.")
        self.assertEqual(self.rows(), [])
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertNotIn(OPENED_FILE, runtime.notes)

    def test_forget_that_forgets_the_file_in_every_project_that_remembers_it(self):
        # Found in the second review of the port: "forget that" left the same file remembered under another project,
        # where Phase 7 (19115bf) forgot a file wherever it was remembered.
        actor = self.actor()
        actor.runtime.notes["project"] = "two"
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        actor.runtime.notes["project"] = "one"
        actor.accept("find the latest version of my resume")
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        self.assertEqual({scope for scope, _item in self.rows()}, {"one", "two"})
        said = self.approved(actor, "forget that")
        self.assertTrue(said.startswith("Forgotten: the file Resume_2026.pdf you opened, in Downloads"), said)
        self.assertNotIn(b"Resume_2026", self.raw())
        actor.runtime.notes["project"] = "two"
        self.assertEqual(actor.accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")
        recalled = actor.accept("what do you remember")
        # The search's options stay for this session only, as before; nothing remembered names the file.
        self.assertNotIn("the file Resume_2026.pdf you opened", recalled)
        self.assertEqual(place(actor.runtime.notes), (self.home / "Downloads", None))
        again = self.actor()
        again.runtime.notes["project"] = "two"
        self.assertEqual(again.accept("open it again"),
                         "I remember no page or file that I opened, so there is nothing to open again.")

    def test_a_folder_correction_is_remembered_with_the_step_that_made_it(self):
        # Found in review of 887215c: the correction wrote its row itself, before the step's own write-through, so the
        # row kept no capability, task or verification.
        import json
        import sqlite3

        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.runtime.notes["place"] = {"folder": str(self.home / "Downloads")}
        self.assertEqual(actor.accept("no the folder is documents"), "I will use Documents as the folder in use.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("correct_remembered_place", True))
        with sqlite3.connect(self.state / "context.sqlite3") as db:
            row = db.execute("SELECT scope, value, capability, action_id, audit_task_id, verified FROM items "
                             "WHERE item = 'place'").fetchone()
        self.assertEqual(row, ("voice-os", json.dumps({"place": {"folder": str(self.home / "Documents")}}),
                               "correct_remembered_place", record.get("action_id", ""), record["task_id"], 1))
        # After a restart, in that project, the corrected folder is the one in use, with where it came from.
        again = self.actor()
        again.runtime.notes["project"] = "voice-os"
        again.memory.enter(again.runtime.notes)
        self.assertEqual(place(again.runtime.notes)[0], self.home / "Documents")
        entry = again.memory.entries["place"]
        self.assertEqual((entry.capability, entry.audit_task_id, entry.verified),
                         ("correct_remembered_place", record["task_id"], True))

    def test_recall_names_the_weekday_for_memory_older_than_a_day(self):
        actor = self.actor()
        remembered_at = 1_800_000_000.0
        actor.memory.clock = lambda: remembered_at
        actor.memory.sync({OPENED_FILE: str(self.home / "Downloads" / "Resume_2026.pdf")})
        actor.memory.clock = lambda: remembered_at + 2 * 24 * 60 * 60

        said = remember.run_recall_context({"scope": "all"}, actor.runtime)
        weekday = datetime.fromtimestamp(remembered_at).astimezone().strftime("%A")
        self.assertIn(f"(from {weekday})", said)


class SecretTests(MemoryTestCase):
    def test_a_token_in_the_address_and_a_password_in_a_summary_never_reach_the_file(self):
        actor = self.actor(Scripted("To sign in, the password is hunter2."))
        # Firefox shows the page with a sign-in token in its address; the remembered address has none.
        self.desk.opens[next(iter(self.desk.opens))] = (WIKI_TITLE, WIKI + "?token=SECRET123&lang=en")
        self.assertTrue(actor.accept("open the second result").startswith("Opened Kalman filter - Wikipedia, at "))
        actor.accept("summarize it")
        data = self.raw()
        for secret in (b"SECRET123", b"hunter2", b"token="):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, data)
        self.assertIn(b"lang=en", data)
        said = actor.accept("what do you remember about this task")
        self.assertEqual(said, "About this task I remember, newest first: the page summaries (for this session only: "
                               "it may hold a secret); the page Kalman filter - Wikipedia, at en.wikipedia.org. I keep "
                               "it for 7 days.")
        self.assertNotIn("hunter2", said)


@contextlib.contextmanager
def _write_locked(path: Path) -> Iterator[None]:
    """Block writes while the old rows remain readable, with a short real SQLite timeout."""
    real = sqlite3.connect

    def connect(target: Any, timeout: float = 5.0, **kwargs: Any) -> sqlite3.Connection:
        return real(target, timeout=0.05, **kwargs)

    holder = sqlite3.connect(path, isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    try:
        with mock.patch("voice_os.contextstore.sqlite3.connect", connect):
            yield
    finally:
        holder.rollback()
        holder.close()


class HonestRecallTests(MemoryTestCase):
    def test_recall_does_not_claim_a_replacement_is_kept_while_only_the_old_value_is_readable(self):
        actor = self.actor()
        actor.accept("find the latest version of my resume")
        with _write_locked(self.state / "context.sqlite3"):
            self.assertEqual(actor.accept("no the folder is documents"),
                             "I will use Documents as the folder in use.")
            # This is a readable stale row, not a read failure or a missing item.
            stored_place = actor.memory.stored()["place"][1]["place"]
            self.assertEqual(stored_place["file"], str(self.home / "Downloads" / "Resume_2026.pdf"))
            self.assertGreater(actor.memory.waiting(), 0)
            said = actor.accept("what do you remember")
            self.assertIn("the folder Documents in use (for this session only: it could not be written)", said)
            self.assertNotIn("I keep it for 7 days", said)
        # The next command retries the replacement; only now is its durability claim true.
        said = actor.accept("what do you remember")
        self.assertIn("the folder Documents in use. I keep it for 7 days.", said)
        self.assertNotIn("it could not be written", said)
        self.assertEqual(actor.memory.waiting(), 0)
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertIn("the folder Documents in use", self.actor().accept("what do you remember"))

    def test_recall_counts_only_the_unchanged_durable_item_while_a_replacement_waits(self):
        actor = self.actor()
        actor.accept("open the second result")
        actor.accept("find the latest version of my resume")
        with _write_locked(self.state / "context.sqlite3"):
            actor.accept("no the folder is documents")
            said = actor.accept("what do you remember")
            self.assertIn("the folder Documents in use (for this session only: it could not be written)", said)
            self.assertIn("the page Kalman filter - Wikipedia, at en.wikipedia.org. I keep it for 7 days.", said)
            self.assertNotIn("I keep them for 7 days", said)

    def test_recall_keeps_a_durable_scopes_claim_while_another_scopes_write_waits(self):
        actor = self.actor()
        notes = actor.runtime.notes
        notes.update(project="two", place={"folder": str(self.home / "Documents")})
        actor.memory.sync(notes)
        notes.update(project="one", place={"folder": str(self.home / "Downloads")})
        actor.memory.sync(notes)
        with _write_locked(self.state / "context.sqlite3"):
            notes["place"] = {"folder": str(self.home / "Desktop" / "Projects" / "Robotics-Sim")}
            actor.memory.sync(notes)
            notes["project"] = "two"
            actor.memory.enter(notes)
            said = remember.run_recall_context({"scope": "all"}, actor.runtime)
            self.assertGreater(actor.memory.waiting(), 0)
            self.assertIn("the folder Documents in use. I keep it for 7 days.", said)
            self.assertNotIn("it could not be written", said)
            self.assertNotIn("Robotics-Sim", said)


class HonestForgetTests(MemoryTestCase):
    """S2 2026-11-11: what the forget replies say is what happened to the file, and what they name is not copied into
    the audit log."""

    def test_forget_that_under_a_lock_says_the_file_kept_it_is_not_verified_and_is_done_next_step(self):
        # memory/failed-write-not-retried-forget-claims-success
        actor = self.actor()
        actor.accept("find the latest version of my resume")
        actor.accept("open it")
        with _locked(self.state / "context.sqlite3"):
            said = self.approved(actor, "forget that")
        self.assertIn(b"Resume_2026", self.raw())
        self.assertFalse(said.startswith("Forgotten"), said)
        self.assertTrue(said.startswith("I forgot the file Resume_2026.pdf you opened, in Downloads; also "
                                        "Resume_2026.pdf as the file in use here, but I could not remove it from "
                                        "context.sqlite3 (OperationalError: database is locked)"), said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        # The next command's write-through finishes it.
        actor.accept("what do you remember")
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertNotIn("the file Resume_2026.pdf you opened", self.actor().accept("what do you remember"))

    def test_clear_this_task_context_under_a_lock_says_the_file_kept_it(self):
        actor = self.actor()
        actor.accept("open the second result and find the latest version of my resume")
        with _locked(self.state / "context.sqlite3"):
            said = self.approved(actor, "clear this task context")
        self.assertFalse(said.startswith("Cleared"), said)
        self.assertIn("but I could not remove them from context.sqlite3", said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_forget_this_project_under_a_lock_says_the_file_kept_it_and_is_done_next_step(self):
        # Review should-fix 6: the refused branch, and the whole-scope delete it waits to make.
        actor = self.actor()
        actor.runtime.notes["project"] = "voice-os"
        actor.accept("find the latest version of my resume")
        actor.accept("open it")
        with _locked(self.state / "context.sqlite3"):
            said = self.approved(actor, "forget this project")
        self.assertTrue(said.startswith("I forgot for this project the file Resume_2026.pdf you opened"), said)
        self.assertIn("but I could not remove them from context.sqlite3 (OperationalError: database is locked)", said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        self.assertIn(b"Resume_2026", self.raw())
        actor.accept("what do you remember")
        self.assertNotIn(b"Resume_2026", self.raw())

    def test_the_forget_replies_are_not_kept_in_the_audit_log(self):
        # memory/forget-replies-written-to-audit
        for command in ("forget that", "that is wrong", "clear this task context"):
            with self.subTest(command=command):
                self.state = Path(tempfile.mkdtemp()) / "state"
                actor = self.actor()
                actor.accept("find the latest version of my resume")
                actor.accept("open it")
                asked = actor.accept(command)
                # The question names what goes; its audit row keeps the preview's length, not its words.
                self.assertIn("Resume_2026.pdf", asked)
                self.assertNotIn("Resume_2026", json.dumps(actor.runtime.audit.records[-1]))
                said = actor.accept("approve")
                self.assertIn("Resume_2026.pdf", said)
                record = actor.runtime.audit.records[-1]
                self.assertTrue(record["verified"], record)
                self.assertNotIn("Resume_2026", record["outcome"])
                self.assertNotIn("Resume_2026", str(record.get("evidence", "")))

    def test_the_command_lines_memory_says_its_forget_is_for_this_run_only(self):
        # memory/cli-memory-separate-forget-misleads: the command line keeps its own memory, in memory.
        window = self.actor()
        window.accept("find the latest version of my resume")
        cli = Actor(ClickDesk(), CancelToken(), audit=AuditLog(self.state / "audit.jsonl"),
                    tasks=self.state / "tasks.sqlite3", effects=memory_log())
        cli.runtime.home = self.home
        cli.accept("find the latest version of my resume")
        self.assertIn("I keep it for this run only, not in the memory file.", cli.accept("what do you remember"))
        said = self.approved(cli, "forget the context")
        self.assertEqual(said, "Forgotten for this run only: the folder, file, options and likes I was keeping for "
                               "this task, and the pages, summaries and files I remembered. The memory file is not "
                               "changed. The log of past actions is kept.")
        self.assertIn(b"Resume_2026", self.raw())


class IsolationTests(MemoryTestCase):
    def test_the_test_actor_keeps_its_file_plans_in_the_tests_own_state_folder(self):
        """A file plan and its batch journal go under this test's state folder, never under the checkout's
        state/fileops: that is the live journal "put everything back" undoes from (C0 baseline, D-10)."""
        actor = self.actor()
        self.assertEqual(fileops.journal_dir(actor.runtime), self.state / "fileops")
        self.assertNotEqual(fileops.journal_dir(actor.runtime), paths.STATE / "fileops")


if __name__ == "__main__":
    unittest.main()
