"""Search results by rank from the site's own data (no OCR), and opening the chosen one. No network here."""

from __future__ import annotations

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path

from tests.test_assistant import FakeAssistant
from tests.test_browse import BrowserDesk, BrowserScreen, sentence
from tests.test_controls import _actor
from voice_os.assistant import Answer
from voice_os.webresults import Found, youtube_results

_YT = {"contents": {"sectionList": [
    {"adSlotRenderer": {"videoId": "ADADADAD", "title": {"runs": [{"text": "An ad"}]}}},
    {"videoRenderer": {"videoId": "AAAAAAAAAAA", "title": {"runs": [{"text": "Isaac Sim full guide"}]}}},
    {"reelShelfRenderer": {"items": [{"reelItemRenderer": {"videoId": "SHORTSHORT1"}}]}},
    {"videoRenderer": {"videoId": "BBBBBBBBBBB", "title": {"runs": [{"text": "Robot "}, {"text": "kinematics course"}]}}},
]}}
YT_PAGE = f"<html><script>var ytInitialData = {json.dumps(_YT)};</script></html>"
DDG = (
    sentence("robotics simulation research", 125, (1, 1, 1))
    + sentence("Search Assist", 302, (2, 1, 1))
    + sentence("https://blogs.nvidia.com » blog > icra-research", 511, (3, 1, 1), left=251)
    + sentence("NVIDIA Research Advances Robotics From Simulation to the Real...", 552, (4, 1, 1), left=204)
    + sentence("May 28, 2026 - Featured at the conference, eight new papers", 586, (5, 1, 1), left=203)
    + sentence("https://www.researchgate.net » publication » 380846232", 689, (6, 1, 1), left=214)
    + sentence("Emerging Trends in Realistic Robotic Simulations", 731, (7, 1, 1), left=204)
    + sentence("https://www.nvidia.com > en-us > research > robotics", 875, (8, 1, 1), left=251)
    + sentence("Robotics Research | NVIDIA", 911, (9, 1, 1), left=204)
)


class ParseTests(unittest.TestCase):
    def test_youtube_videos_in_order_without_ads_or_shorts(self):
        asked: list[str] = []
        found = youtube_results("robot sim", lambda url: asked.append(url) or YT_PAGE)
        self.assertEqual(found, [Found("Isaac Sim full guide", "https://www.youtube.com/watch?v=AAAAAAAAAAA"),
                                 Found("Robot kinematics course", "https://www.youtube.com/watch?v=BBBBBBBBBBB")])
        self.assertEqual(asked, ["https://www.youtube.com/results?search_query=robot+sim"])

    def test_web_results_are_read_from_the_page_firefox_shows_in_order(self):
        from voice_os.pagecontrol import find_web_results

        self.assertEqual([result.title for result in find_web_results(DDG)],
                         ["NVIDIA Research Advances Robotics From Simulation to the Real", "Emerging Trends in Realistic "
                          "Robotic Simulations", "Robotics Research | NVIDIA"])

    def test_a_site_that_cannot_be_read_gives_nothing(self):
        def broken(url):
            raise OSError("offline")

        self.assertEqual(youtube_results("x", broken), [])
        self.assertEqual(youtube_results("x", lambda url: "<html>nothing</html>"), [])


class PickTests(unittest.TestCase):
    def setUp(self):
        from voice_os import pagecontrol

        old = pagecontrol.PICK_SECONDS
        pagecontrol.PICK_SECONDS = 0.3
        self.addCleanup(setattr, pagecontrol, "PICK_SECONDS", old)

    def _actor(self, page, titles):
        desk = BrowserDesk(["recent robotics at DuckDuckGo"])
        opened: list[tuple[str, ...]] = []

        def spawn(argv):
            opened.append(tuple(argv))
            desk._show(titles[argv[-1]])

        actor = _actor(desk, screen=BrowserScreen(desk, {}), spawn=spawn)
        actor.runtime.fetch = lambda url: page
        return actor, opened

    def test_the_second_web_result_is_clicked_on_the_page_and_checked_by_its_title(self):
        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        clicked: list = []

        def click(wid, word):
            clicked.append(word.text)
            desk._show("Emerging Trends in Realistic Robotic Simulations: A Comprehensive Review | ResearchGate")

        desk.click_word = click
        actor = _actor(desk, screen=BrowserScreen(desk, {"robotics simulation research at DuckDuckGo": DDG}))
        actor.runtime.fetch = lambda url: (_ for _ in ()).throw(AssertionError("no request to the search site"))
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        said = actor.accept("open the second result")
        self.assertTrue(said.startswith("Opened Emerging Trends in Realistic Robotic Simulations"), said)
        self.assertEqual(len(clicked), 1)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_a_page_still_moving_is_read_again_and_the_click_waits_past_a_loading_title(self):
        # Live, 2026-11-01: DuckDuckGo adds its answer box while loading, which moves the results down; and a page
        # can show another title before its own.
        from voice_os import pagecontrol

        pagecontrol.PICK_SECONDS = 5.0
        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        moved = [dataclasses.replace(word, top=word.top - 150) for word in DDG]
        reads = [moved, DDG, DDG]
        clicked: list = []
        loading = []
        real_title = desk.title

        def click(wid, word):
            clicked.append((word.text, word.top))
            loading.extend(["DuckDuckGo — Mozilla Firefox"] * 3)
            desk._show("Emerging Trends in Realistic Robotic Simulations | ResearchGate")

        desk.click_word = click
        desk.title = lambda wid: loading.pop(0) if loading else real_title(wid)
        screen = BrowserScreen(desk, {})
        screen.words = lambda wid: reads.pop(0) if reads else DDG
        actor = _actor(desk, screen=screen)
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        said = actor.accept("open the second result")
        self.assertTrue(said.startswith("Opened Emerging Trends"), said)
        self.assertEqual(clicked, [("Realistic", 731)])
        self.assertEqual(loading, [])

    def test_after_one_result_the_next_is_picked_from_the_results_page_again(self):
        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        # Keyed by the word clicked: the middle word of each title line.
        pages = {"From": "NVIDIA Research Advances Robotics From Simulation to the Real World | NVIDIA Blog",
                 "Realistic": "Emerging Trends in Realistic Robotic Simulations | ResearchGate"}
        clicked: list = []
        history: list = []

        def click(wid, word):
            clicked.append(word.text)
            history.append(desk.tabs_titles[desk.tab])
            desk._show(pages[word.text])

        def key(combo):
            desk.keys.append(combo)
            if combo == "alt+Left" and history:
                desk._show(history.pop())

        desk.click_word, desk.key = click, key
        actor = _actor(desk, screen=BrowserScreen(desk, {"robotics simulation research at DuckDuckGo": DDG}))
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        self.assertTrue(actor.accept("open the first result").startswith("Opened NVIDIA Research"))
        self.assertTrue(actor.accept("open the second result").startswith("Opened Emerging Trends"))
        self.assertEqual(desk.keys.count("alt+Left"), 1)
        # A page the person went to themselves is not left by pressing Back.
        desk._show("Kalman filter - Wikipedia")
        self.assertEqual(actor.accept("open the third result"), "Open YouTube or search the web first.")
        self.assertEqual(desk.keys.count("alt+Left"), 1)

    def test_a_result_below_the_first_screen_is_scrolled_to_and_back_returns_to_the_top(self):
        # Live, 2026-11-01: the answer box left one result on the first screen.
        first = (sentence("https://link.springer.com » subjects » robotics", 815, (1, 1, 1), left=251)
                 + sentence("Robotics - Recent articles and discoveries | Springer Nature Link", 852, (2, 1, 1), left=204))
        lower = (sentence("https://link.springer.com » subjects » robotics", 215, (1, 1, 1), left=251)
                 + sentence("Robotics - Recent articles and discoveries | Springer Nature Link", 252, (2, 1, 1), left=204)
                 + sentence("https://blogs.nvidia.com » blog » icra-research", 386, (3, 1, 1), left=251)
                 + sentence("NVIDIA Research Advances Robotics From Simulation to the Real...", 425, (4, 1, 1), left=204))
        desk = BrowserDesk(["recent robotics simulation research at DuckDuckGo"])
        results_title = desk.tabs_titles[0]
        clicked: list = []

        pages = {"From": "NVIDIA Research Advances Robotics From Simulation to the Real World | NVIDIA Blog",
                 "discoveries": "Robotics - Recent articles and discoveries | Springer Nature Link"}

        def click(wid, word):
            clicked.append((word.text, word.top))
            desk._show(pages[word.text])

        def key(combo):
            desk.keys.append(combo)
            if combo == "alt+Left":
                desk._show(results_title)

        desk.click_word, desk.key = click, key
        screen = BrowserScreen(desk, {})
        screen.words = lambda wid: first if desk.offset == 0 else lower
        actor = _actor(desk, screen=screen)
        actor.runtime.notes["last_search"] = ("web", "recent robotics simulation research")
        said = actor.accept("open the second result")
        self.assertTrue(said.startswith("Opened NVIDIA Research"), said)
        self.assertEqual(clicked, [("From", 425)])
        self.assertEqual(desk.offset, 10)
        self.assertTrue(actor.accept("open the first result").startswith("Opened"))
        self.assertEqual(desk.offset, 0)
        self.assertEqual(clicked[-1], ("discoveries", 852))
        self.assertEqual(actor.accept("open the fifth result"), "I can see 2 results. Say a number up to 2, or scroll down.")
        self.assertEqual(desk.offset, 0)

    def test_a_result_page_titled_without_its_site_name_is_the_one_opened(self):
        from voice_os.pagecontrol import opened_result

        self.assertTrue(opened_result("Robotics - arXiv.org", "Robotics — Original profile — Mozilla Firefox"))
        self.assertTrue(opened_result("Robotics Research | NVIDIA", "Robotics Research | NVIDIA — Mozilla Firefox"))
        self.assertFalse(opened_result("Robotics - arXiv.org", "Robotics | MIT News | Massachusetts Institute of "
                                                               "Technology — Mozilla Firefox"))
        self.assertFalse(opened_result("Robotics - arXiv.org", "Mozilla Firefox"))

    def test_a_result_that_asks_for_a_robot_check_is_left_and_never_summarized(self):
        # Live, 2026-11-01: a result opened "Just a moment..." and a replan summarized it, IP address included.
        from voice_os.pagecontrol import robot_check

        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        results_title = desk.tabs_titles[0]

        def click(wid, word):
            desk._show("Just a moment...")

        def key(combo):
            desk.keys.append(combo)
            if combo == "alt+Left":
                desk._show(results_title)

        desk.click_word, desk.key = click, key
        model = FakeAssistant(answer=Answer(text="A security screen.", model="stub", stop_reason="end_turn"))
        actor = _actor(desk, screen=BrowserScreen(desk, {results_title: DDG, "Just a moment...": DDG}), local_model=model)
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        self.assertEqual(actor.accept("open the third result"),
                         "Robotics Research | NVIDIA asks for a robot check, which I do not answer. Try another result.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("summarize this page"),
                         "This page is a robot check, which I do not answer, so there is nothing to summarize.")
        self.assertEqual(model.prompts, [])
        # The next result is picked from the results page again.
        desk.click_word = lambda wid, word: desk._show("Emerging Trends in Realistic Robotic Simulations | ResearchGate")
        self.assertTrue(actor.accept("open the second result").startswith("Opened Emerging Trends"))
        self.assertTrue(robot_check("Attention Required! | Cloudflare — Mozilla Firefox"))
        self.assertTrue(robot_check("Some page", "Please verify you are human by completing the action below."))
        self.assertFalse(robot_check("Robotics Research | NVIDIA — Mozilla Firefox", "Robots trained in simulation"))

    def test_the_profile_name_is_not_part_of_the_page_name(self):
        from voice_os.pagecontrol import page_name

        self.assertEqual(page_name("robotics at DuckDuckGo — Original profile — Mozilla Firefox"), "robotics at DuckDuckGo")
        self.assertEqual(page_name("Kalman filter - Wikipedia — Mozilla Firefox"), "Kalman filter - Wikipedia")

    def test_the_second_video_plays_and_a_different_page_is_not_verified(self):
        titles = {"https://www.youtube.com/watch?v=BBBBBBBBBBB": "Robot kinematics course - YouTube",
                  "https://www.youtube.com/watch?v=AAAAAAAAAAA": "Something else entirely - YouTube"}
        actor, _opened = self._actor(YT_PAGE, titles)
        actor.runtime.notes["last_search"] = ("youtube", "robot sim")
        self.assertEqual(actor.accept("play the second video"), "Playing Robot kinematics course.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        said = actor.accept("play the first video")
        self.assertTrue(said.startswith("A different page opened"), said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_window_that_already_showed_a_similar_title_is_not_the_page_that_opened(self):
        # Found in Phase 7 review: a title that never changed confirmed the pick because it resembled it.
        desk = BrowserDesk(["Robot kinematics course - YouTube"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), spawn=lambda argv: None)
        actor.runtime.fetch = lambda url: YT_PAGE
        actor.runtime.notes["last_search"] = ("youtube", "robot sim")
        self.assertEqual(actor.accept("play the second video"), "Robot kinematics course did not open.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_list_the_results_reads_the_fetched_titles(self):
        actor, _opened = self._actor(YT_PAGE, {})
        actor.runtime.notes["last_search"] = ("youtube", "robot sim")
        said = actor.accept("list the results")
        self.assertEqual(said, "I can see 2 videos. 1: Isaac Sim full guide. 2: Robot kinematics course. "
                               "Say open the first one, or another number.")


class NavigationProofTests(unittest.TestCase):
    """Without the add-on: a result's page is checked by the address bar too, and a result that downloads is never a
    tier-1 pick (tests/T3, s3-download-navigation-tier-1)."""

    TITLE = "Emerging Trends in Realistic Robotic Simulations: A Comprehensive Review | ResearchGate"

    def setUp(self):
        from voice_os import pagecontrol

        old = pagecontrol.PICK_SECONDS
        pagecontrol.PICK_SECONDS = 0.3
        self.addCleanup(setattr, pagecontrol, "PICK_SECONDS", old)
        self.home = Path(tempfile.mkdtemp())
        (self.home / "Downloads").mkdir()

    def _pick(self, page, *, opens="", url="", saves=""):
        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        clicked: list = []

        def click(wid, word):
            clicked.append(word.text)
            desk.url = url
            if opens:
                desk._show(opens)
            if saves:
                (self.home / "Downloads" / saves).write_bytes(b"x")

        desk.click_word = click
        actor = _actor(desk, screen=BrowserScreen(desk, {"robotics simulation research at DuckDuckGo": page}))
        actor.runtime.home = self.home
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        return actor.accept("open the second result"), clicked, desk, actor

    def test_a_title_only_match_reads_the_address_bar_and_says_when_it_cannot_check_it(self):
        # A mirror copies the title exactly; the bar shows where Firefox really is.
        said, clicked, desk, _actor_ = self._pick(DDG, opens=self.TITLE, url="https://mirror.example.net/review")
        self.assertTrue(said.startswith("A page opened, Emerging Trends"), said)
        self.assertIn("the address is somewhere else", said)
        self.assertEqual(desk.keys, ["ctrl+l", "ctrl+Insert", "Escape"])
        # The bar gives no address: the title alone is never said as a checked page.
        said, _clicked, _desk, actor = self._pick(DDG, opens=self.TITLE)
        self.assertEqual(said, "Opened Emerging Trends in Realistic Robotic Simulations: A (I could not check its "
                               "address).")
        # The audit keeps the weaker proof too: verified on the title, with the address marked unchecked (review 5).
        record = actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        self.assertIn("address unchecked", json.dumps(record))
        # The real address: said with it.
        said, _clicked, _desk, _actor_ = self._pick(
            DDG, opens=self.TITLE, url="https://www.researchgate.net/publication/380846232")
        self.assertEqual(said, "Opened Emerging Trends in Realistic Robotic Simulations, at "
                               "https://www.researchgate.net/publication/380846232.")

    def test_a_result_whose_address_line_names_an_installer_is_not_clicked(self):
        page = [word for word in DDG if word.top != 689] + sentence(
            "https://www.researchgate.net » releases » sim-tool.deb", 689, (6, 1, 1), left=214)
        said, clicked, _desk, actor = self._pick(page, opens=self.TITLE)
        self.assertEqual(said, "Emerging Trends in Realistic Robotic Simulations downloads a file, so I did not click it.")
        self.assertEqual(clicked, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_an_installer_line_shortened_with_an_ellipsis_is_still_a_download(self):
        from voice_os.pagecontrol import pick_tier

        for line in ("example.com › file.deb …", "https://github.com › x › releases › tool_1.2_amd64.deb...",
                     "https://example.com » get » app.exe ·"):
            with self.subTest(line=line):
                self.assertEqual(pick_tier({"destination": line}), 3)
        self.assertEqual(pick_tier({"destination": "https://www.nvidia.com > en-us > research …"}), 1)
        page = [word for word in DDG if word.top != 689] + sentence(
            "https://www.researchgate.net » releases » sim-tool.deb …", 689, (6, 1, 1), left=214)
        said, clicked, _desk, _actor_ = self._pick(page, opens=self.TITLE)
        self.assertEqual(said, "Emerging Trends in Realistic Robotic Simulations downloads a file, so I did not click it.")
        self.assertEqual(clicked, [])

    def test_a_bound_destination_that_differs_from_the_screen_is_said_as_such(self):
        """Review 3: an approval bound an exact address (the Bridge was on then); the result read from the screen now
        has another one, which is no download: it is said as a changed address, not as 'downloads a file'."""
        from voice_os.pagecontrol import run_pick_result

        desk = BrowserDesk(["robotics simulation research at DuckDuckGo"])
        clicked: list = []
        desk.click_word = lambda wid, word: clicked.append(word.text)
        actor = _actor(desk, screen=BrowserScreen(desk, {"robotics simulation research at DuckDuckGo": DDG}))
        actor.runtime.notes["last_search"] = ("web", "robotics simulation research")
        said = run_pick_result({"index": "2", "destination": "https://files.example.org/sim-tool.deb"}, actor.runtime)
        self.assertEqual(said, "That result's address differs from the one I checked, so I did not click it. Say "
                               "which result to open again.")
        self.assertEqual(clicked, [])

    def test_a_result_that_saves_a_file_is_said_as_a_download(self):
        said, clicked, _desk, actor = self._pick(DDG, saves="sim-tool.zip.part")
        self.assertEqual(said, "Emerging Trends in Realistic Robotic Simulations opened no page: Firefox saved a "
                               "file, sim-tool.zip, to your Downloads folder. I did not open it.")
        self.assertEqual(len(clicked), 1)
        self.assertEqual(actor.runtime.notes["pick_download"], "sim-tool.zip")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])


class BlockedPlayerTests(unittest.TestCase):
    def test_a_player_that_refuses_to_answer_is_said_plainly_not_as_nothing_playing(self):
        from types import SimpleNamespace

        from voice_os.cancel import CancelToken
        from voice_os.media import BLOCKED, NOT_PLAYING, Media, run_media_status

        def refused(argv):
            if "org.freedesktop.DBus.ListNames" in argv:
                return "(['org.mpris.MediaPlayer2.firefox.instance_1_189'],)"
            return None  # AccessDenied: the call fails

        ctx = SimpleNamespace(media=Media(run=refused, sleep=lambda _s: None), notes={}, cancel=CancelToken())
        self.assertEqual(run_media_status({}, ctx), BLOCKED)
        idle = SimpleNamespace(media=Media(run=lambda argv: "([],)", sleep=lambda _s: None), notes={}, cancel=CancelToken())
        self.assertEqual(run_media_status({}, idle), NOT_PLAYING)
