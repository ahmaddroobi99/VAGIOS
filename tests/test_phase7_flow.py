"""A Phase 7 goal across applications, end to end on stand-ins: research, two verified picks, two summaries, a
preview, an approval, the file written and checked, then remembered after a restart.

"research kalman filter, summarize two articles, and save them in my notes" is planned by the papers recipe (no
model plan), searched in a stand-in Firefox whose pages the Bridge add-on reports (tests.test_bridge_results), each
pick judged by voice_os.pageverify, each page summarized by a scripted model, and the file written only after
"approve". No browser, desktop, network or real home folder.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from typing import Any

from tests.test_autonomy import Scripted
from tests.test_bridge_results import (RESULTS_TITLE, TUTORIAL, WIKI, BridgeScreen, ClickDesk, _snapshot,
                                       results_page)
from tests.test_browse import NOTES
from tests.test_fileagent import _home
from voice_os import pagecontrol
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.pagecontrol import web_results_from
from voice_os.ptt import Actor

GOAL = "research kalman filter, summarize two articles, and save them in my notes"
FIRST, SECOND = "The tutorial builds the filter step by step.", "The article derives the filter's equations."
# What the same two pages are summarized as by a second goal, to tell its summaries from the first goal's.
THIRD, FOURTH = "The tutorial tracks a train with the filter.", "The article covers the extended filter."
CHECK = json.dumps({"parts": [{"part": 1, "done": True, "why": "two pages summarized and saved"}],
                    "say": "Saved two summaries."})


class FlowDesk(ClickDesk):
    """Back (alt+Left) returns to the results page, as Firefox does after a result was opened."""

    def key(self, combo: str) -> None:
        self.keys.append(combo)
        if combo == "alt+Left" and self.screen is not None:
            self._set_title(RESULTS_TITLE)
            self.screen.page = results_page()


class FlowScreen(BridgeScreen):
    def words(self, wid: int) -> list[Any]:
        self.ocr_reads += 1
        return [] if "DuckDuckGo" in self.desk.title(wid) else list(NOTES)


class ResearchFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        old = pagecontrol.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS = 0.2
        self.addCleanup(setattr, pagecontrol, "SETTLE_SECONDS", old)
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.home = _home()

    def _actor(self, model: Any) -> tuple[Actor, FlowDesk, list[tuple[str, ...]]]:
        desk = FlowDesk()
        desk._set_title("New Tab — Mozilla Firefox")
        screen = FlowScreen(desk)
        desk.screen = screen
        screen.page = None
        places = {result.address: result.screen for result in web_results_from(_snapshot(results_page()))}
        desk.opens[places[TUTORIAL]] = ("Kalman Filter Tutorial — Mozilla Firefox", TUTORIAL)
        desk.opens[places[WIKI]] = ("Kalman filter - Wikipedia — Mozilla Firefox", WIKI)
        spawned: list[tuple[str, ...]] = []

        def spawn(argv: tuple[str, ...]) -> None:
            spawned.append(tuple(argv))
            if argv[0] == "firefox" and "duckduckgo.com" in argv[-1]:
                desk._set_title(RESULTS_TITLE)
                screen.page, screen.address = results_page(), argv[-1]

        actor = Actor(desk, CancelToken(), spawn=spawn, screen=screen, agent_model=model,
                      audit=AuditLog(self.state / "audit.jsonl"), tasks=self.state / "tasks.sqlite3",
                      context=self.state / "context.sqlite3", effects=memory_log())
        actor.runtime.home = self.home
        return actor, desk, spawned

    def test_research_two_articles_preview_approve_save_and_remember(self):
        model = Scripted(FIRST, SECOND, CHECK)
        actor, desk, spawned = self._actor(model)
        said = actor.accept(GOAL)
        # The plan ran up to the file and waits: the preview says what the file will hold, then the approval.
        self.assertIn("will hold 2 summaries (Kalman Filter Tutorial; Kalman filter - Wikipedia)", said)
        self.assertIn("Say approve to", said)
        notes = self.home / "Documents"
        self.assertEqual([path.name for path in notes.glob("kalman*")], [])
        picks = [record for record in actor.runtime.audit.records if record.get("capability") == "pick_result"]
        self.assertEqual([record["verified"] for record in picks], [True, True])
        self.assertTrue(all(str(record["evidence"]).startswith("success") for record in picks), picks)
        said = actor.accept("approve")
        saved = notes / "kalman-filter-notes.txt"
        self.assertTrue(saved.exists(), said)
        text = saved.read_text(encoding="utf-8")
        self.assertEqual(text, f"Kalman Filter Tutorial\n{TUTORIAL}\n{FIRST}\n\n"
                               f"Kalman filter - Wikipedia\n{WIKI}\n{SECOND}\n")
        self.assertIn("checked", said)
        self.assertEqual([argv[0] for argv in spawned], ["firefox"])
        # After a restart, the task's context is still known.
        again, _desk, _spawned = self._actor(Scripted())
        remembered = again.accept("what do you remember")
        self.assertIn("kalman-filter-notes.txt", remembered)

    def test_the_same_goal_after_a_restart_saves_only_its_own_two_summaries(self):
        """The first goal's summaries are remembered for a week and come back after a restart; the second goal's file
        holds the two pages it summarized, not those as well (audit: summaries-accumulate-across-goals)."""
        actor, _desk, _spawned = self._actor(Scripted(FIRST, SECOND, CHECK))
        actor.accept(GOAL)
        actor.accept("approve")
        notes = self.home / "Documents"
        self.assertTrue((notes / "kalman-filter-notes.txt").exists())
        again, _desk, _spawned = self._actor(Scripted(THIRD, FOURTH, CHECK))
        self.assertEqual(len(again.runtime.notes.get("reports") or []), 2)
        said = again.accept(GOAL)
        self.assertIn("will hold 2 summaries (Kalman Filter Tutorial; Kalman filter - Wikipedia)", said)
        said = again.accept("approve")
        text = (notes / "kalman-filter-notes-2.txt").read_text(encoding="utf-8")
        self.assertEqual(text, f"Kalman Filter Tutorial\n{TUTORIAL}\n{THIRD}\n\n"
                               f"Kalman filter - Wikipedia\n{WIKI}\n{FOURTH}\n")
        self.assertIn("with 2 summaries", said)
        self.assertIn("checked", said)
        # The first file is as it was.
        self.assertEqual((notes / "kalman-filter-notes.txt").read_text(encoding="utf-8"),
                         f"Kalman Filter Tutorial\n{TUTORIAL}\n{FIRST}\n\nKalman filter - Wikipedia\n{WIKI}\n{SECOND}\n")

    def test_without_page_text_for_the_model_the_file_holds_one_summary_per_page(self):
        """cloud_page_text no: each page's own key sentences are its summary. The file holds one per page summarized,
        as the plan's count of checked summarize steps says, not only the last page's."""
        from unittest import mock

        from tests.test_browse import sentence, word
        from voice_os.report import AgentSettings

        page = [word("kalmanfilter.net", 300, 40, (1, 1, 1))]
        for index, line in enumerate(("Kalman filters estimate the state of a moving robot from noisy sensors.",
                                      "The filter predicts the state, then corrects the prediction with each reading.",
                                      "Many people enjoy coffee in the morning before work starts.")):
            page += sentence(line, 200 + 40 * index, (2 + index, 1, 1))
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings(cloud_page_text=False)):
            actor, desk, _spawned = self._actor(Scripted(CHECK, cloud=True))
            desk.screen.words = lambda wid: [] if "DuckDuckGo" in desk.title(wid) else list(page)
            said = actor.accept(GOAL)
            self.assertIn("will hold 2 summaries (Kalman Filter Tutorial; Kalman filter - Wikipedia)", said)
            said = actor.accept("approve")
        text = (self.home / "Documents" / "kalman-filter-notes.txt").read_text(encoding="utf-8")
        blocks = text.split("\n\n")
        self.assertEqual([block.split("\n")[:2] for block in blocks],
                         [["Kalman Filter Tutorial", TUTORIAL], ["Kalman filter - Wikipedia", WIKI]])
        self.assertIn("with 2 summaries", said)


if __name__ == "__main__":
    unittest.main()
