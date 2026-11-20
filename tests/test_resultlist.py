"""Results lists read the way picks find results: scrolled for, merged, scrolled back (voice_os.resultlist,
voice_os.pagecontrol.run_list_results). Fake Firefox and fake OCR only."""

from __future__ import annotations

import unittest

from tests.test_browse import BrowserDesk, BrowserScreen, sentence
from tests.test_controls import _actor
from voice_os.controls import control_command
from voice_os.pagecontrol import _short

# Live, 2026-11-01: DuckDuckGo's answer box left one result on the first screen.
FIRST = (sentence("https://link.springer.com » subjects » robotics", 815, (1, 1, 1), left=251)
         + sentence("Robotics - Recent articles and discoveries | Springer Nature Link", 852, (2, 1, 1), left=204))
LOWER = (sentence("https://link.springer.com » subjects » robotics", 215, (1, 1, 1), left=251)
         + sentence("Robotics - Recent articles and discoveries | Springer Nature Link", 252, (2, 1, 1), left=204)
         + sentence("https://blogs.nvidia.com » blog » icra-research", 386, (3, 1, 1), left=251)
         + sentence("NVIDIA Research Advances Robotics From Simulation to the Real...", 425, (4, 1, 1), left=204)
         + sentence("https://www.nvidia.com > en-us > research > robotics", 560, (5, 1, 1), left=251)
         + sentence("Robotics Research | NVIDIA", 598, (6, 1, 1), left=204))
LOWEST = (sentence("https://www.nvidia.com > en-us > research > robotics", 160, (5, 1, 1), left=251)
          + sentence("Robotics Research | NVIDIA", 198, (6, 1, 1), left=204)
          + sentence("https://arxiv.org » list » cs.RO", 330, (7, 1, 1), left=251)
          + sentence("Robotics - arXiv.org", 368, (8, 1, 1), left=204))
TITLES = ["Robotics - Recent articles and discoveries | Springer Nature Link",
          "NVIDIA Research Advances Robotics From Simulation to the Real",
          "Robotics Research | NVIDIA", "Robotics - arXiv.org"]


class ResultsPageTests(unittest.TestCase):
    def setUp(self):
        from voice_os import pagecontrol

        old = pagecontrol.PICK_SECONDS
        pagecontrol.PICK_SECONDS = 0.3
        self.addCleanup(setattr, pagecontrol, "PICK_SECONDS", old)
        self.desk = BrowserDesk(["recent robotics simulation research at DuckDuckGo"])
        screen = BrowserScreen(self.desk, {})
        screen.words = lambda wid: {0: FIRST, 10: LOWER}.get(self.desk.offset, LOWEST)
        self.actor = _actor(self.desk, screen=screen)
        self.actor.runtime.notes["last_search"] = ("web", "recent robotics simulation research")

    def test_one_result_on_the_first_screen_still_lists_three_and_the_page_goes_back_to_the_top(self):
        said = self.actor.accept("read the first three results")
        # Titles are said cut to about 60 characters, at a word (pagecontrol._short).
        self.assertEqual(said, f"The first 3 results. 1: {_short(TITLES[0])}. 2: {_short(TITLES[1])}. 3: Robotics Research "
                               "| NVIDIA. Say open the first result, or another number.")
        self.assertEqual(self.desk.scrolls, [(10, True), (10, False)])
        self.assertEqual(self.desk.offset, 0)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("list_first_results", 0, True))
        self.assertEqual(self.desk.keys, [])
        self.assertEqual(self.desk.clicks, [])

    def test_plain_read_the_results_lists_at_least_three_the_same_way(self):
        said = self.actor.accept("read the results")
        self.assertTrue(said.startswith("I can see 3 results. 1: Robotics - Recent articles"), said)
        self.assertEqual(self.desk.offset, 0)

    def test_the_numbers_said_are_the_numbers_a_pick_uses(self):
        self.actor.accept("read the first five results")
        self.assertEqual(self.actor.runtime.notes["results"], TITLES)
        clicked: list[tuple[str, int]] = []

        def click(wid, word):
            clicked.append((word.text, word.top))
            self.desk._show("Robotics Research | NVIDIA")

        self.desk.click_word = click
        # No add-on and no address in the bar: the title alone is said as unchecked (tests/T3).
        self.assertEqual(self.actor.accept("open the third result"),
                         "Opened Robotics Research | NVIDIA (I could not check its address).")
        self.assertEqual(clicked, [("|", 598)])

    def test_fewer_results_than_asked_are_said_as_what_is_there(self):
        said = self.actor.accept("list the top ten results")
        self.assertTrue(said.startswith("I can see 4 results. 1: Robotics - Recent articles"), said)
        self.assertEqual(self.desk.offset, 0)
        self.assertEqual(self.desk.scrolls, [(10, True), (10, True), (20, False)])


class PhraseTests(unittest.TestCase):
    def test_counted_phrases_and_their_limits(self):
        cases = {
            "read the first five results": {"count": "5"},
            "read me the top three videos": {"count": "3"},
            "what are the first 4 search results": {"count": "4"},
            "list the first ten results": {"count": "10"},
        }
        for phrase, arguments in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertEqual((found.capability, found.arguments), ("list_first_results", arguments))
        for phrase in ("read the first result", "read the first eleven results", "read the results",
                       "open the first five results"):
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                self.assertNotEqual(getattr(found, "capability", ""), "list_first_results")


if __name__ == "__main__":
    unittest.main()
