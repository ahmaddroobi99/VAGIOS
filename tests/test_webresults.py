"""Search results by rank from the site's own data (no OCR), and opening the chosen one. No network here."""

from __future__ import annotations

import json
import unittest

from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from voice_os.webresults import Found, web_results, youtube_results

_YT = {"contents": {"sectionList": [
    {"adSlotRenderer": {"videoId": "ADADADAD", "title": {"runs": [{"text": "An ad"}]}}},
    {"videoRenderer": {"videoId": "AAAAAAAAAAA", "title": {"runs": [{"text": "Isaac Sim full guide"}]}}},
    {"reelShelfRenderer": {"items": [{"reelItemRenderer": {"videoId": "SHORTSHORT1"}}]}},
    {"videoRenderer": {"videoId": "BBBBBBBBBBB", "title": {"runs": [{"text": "Robot "}, {"text": "kinematics course"}]}}},
]}}
YT_PAGE = f"<html><script>var ytInitialData = {json.dumps(_YT)};</script></html>"
DDG_PAGE = """
<div class="result results_links result--ad"><a rel="nofollow" class="result__a" href="https://ads.example/x">Buy robots</a></div>
<div class="result results_links"><a rel="nofollow" class="result__a"
 href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fblogs.example.com%2Frobotics%2Dsim&amp;rut=1">Robotics <b>simulation</b> advances</a></div>
<div class="result results_links"><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fget.example.com%2Fsetup.exe">Download</a></div>
<div class="result results_links"><a class="result__a" href="//duckduckgo.com/l/?uddg=http%3A%2F%2Fplain.example.com%2F">Plain http</a></div>
<div class="result results_links"><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fpapers.example.org%2Fsim">Sim papers 2026</a></div>
"""


class ParseTests(unittest.TestCase):
    def test_youtube_videos_in_order_without_ads_or_shorts(self):
        asked: list[str] = []
        found = youtube_results("robot sim", lambda url: asked.append(url) or YT_PAGE)
        self.assertEqual(found, [Found("Isaac Sim full guide", "https://www.youtube.com/watch?v=AAAAAAAAAAA"),
                                 Found("Robot kinematics course", "https://www.youtube.com/watch?v=BBBBBBBBBBB")])
        self.assertEqual(asked, ["https://www.youtube.com/results?search_query=robot+sim"])

    def test_web_results_without_ads_downloads_or_plain_http(self):
        found = web_results("robotics simulation", lambda url: DDG_PAGE)
        self.assertEqual(found, [Found("Robotics simulation advances", "https://blogs.example.com/robotics-sim"),
                                 Found("Sim papers 2026", "https://papers.example.org/sim")])

    def test_a_site_that_cannot_be_read_gives_nothing(self):
        def broken(url):
            raise OSError("offline")

        self.assertEqual(youtube_results("x", broken), [])
        self.assertEqual(web_results("x", lambda url: "<html>nothing</html>"), [])
        # A robot check is never answered: no results, and the step says what happened.
        self.assertEqual(web_results("x", lambda url: '<form action="//duckduckgo.com/anomaly.js?x">' + DDG_PAGE), [])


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

    def test_the_second_web_result_opens_in_a_new_tab_and_is_checked_by_its_title(self):
        actor, opened = self._actor(DDG_PAGE, {"https://papers.example.org/sim": "Sim papers 2026"})
        actor.runtime.notes["last_search"] = ("web", "robotics simulation")
        said = actor.accept("open the second result")
        self.assertEqual(said, "Opened Sim papers 2026.")
        self.assertEqual(opened, [("firefox", "--new-tab", "https://papers.example.org/sim")])
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("open the ninth result"), "The search has 2 results. Say a number up to 2.")

    def test_a_web_search_that_gives_no_results_says_so(self):
        actor, opened = self._actor("<html>robot check anomaly.js</html>", {})
        actor.runtime.notes["last_search"] = ("web", "robotics simulation")
        self.assertTrue(actor.accept("open the second result").startswith("I could not read the web results"))
        self.assertEqual(opened, [])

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

    def test_list_the_results_reads_the_fetched_titles(self):
        actor, _opened = self._actor(YT_PAGE, {})
        actor.runtime.notes["last_search"] = ("youtube", "robot sim")
        said = actor.accept("list the results")
        self.assertEqual(said, "I can see 2 videos. 1: Isaac Sim full guide. 2: Robot kinematics course. "
                               "Say open the first one, or another number.")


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
