"""Web results from the Bridge add-on's report: exact links, checked destinations, and the OCR path kept as fallback.

A stand-in screen hands pagecontrol the add-on's checked report (bridge.parse_snapshot) and the address Firefox
shows. No browser, no add-on, no network.
"""

from __future__ import annotations

import unittest

from tests.test_controls import PageDesk, _actor, _entries
from voice_os import pagecontrol
from voice_os.bridge import Snapshot, parse_snapshot
from voice_os.pagecontrol import address_parts, same_place, web_results_from

RESULTS_TITLE = "kalman filter at DuckDuckGo — Mozilla Firefox"
TAB = {"id": 7, "window_id": 3, "index": 0, "count": 2, "status": "complete", "history": []}
TUTORIAL = "https://www.kalmanfilter.net/default.aspx"
WIKI = "https://en.wikipedia.org/wiki/Kalman_filter"
PDF = "https://www.cs.unc.edu/~welch/media/pdf/kalman_intro.pdf"


def _link(name: str, href: str, y: float, x: float = 100, **extra: object) -> dict[str, object]:
    return {"role": "link", "name": name, "x": x, "y": y, "width": 400, "height": 20, "disabled": False,
            "href": href, **extra}


def results_page(shift: float = 0) -> dict[str, object]:
    """A DuckDuckGo results page as the add-on reports it: the site's own links, then three results, each with a
    title link and an address-line link to the same place."""
    return {
        "url": "https://duckduckgo.com/?q=kalman+filter&ia=web",
        "title": "kalman filter at DuckDuckGo",
        "screen_x": 0, "screen_y": 80, "ratio": 1, "tab": TAB,
        "elements": [
            _link("All regions settings", "https://duckduckgo.com/settings", 10),
            {"role": "searchbox", "name": "Search", "x": 100, "y": 10, "width": 500, "height": 30, "disabled": False},
            _link("kalmanfilter.net › default.aspx", TUTORIAL, 100 + shift),
            _link("Kalman Filter Tutorial", TUTORIAL, 120 + shift),
            _link("en.wikipedia.org › wiki › Kalman_filter", WIKI, 200 + shift),
            _link("Kalman filter - Wikipedia", WIKI, 220 + shift),
            _link("Wikipedia", WIKI, 260 + shift, x=500),
            _link("www.cs.unc.edu › ~welch › media › pdf › kalman_intro.pdf", PDF, 300 + shift),
            _link("An Introduction to the Kalman Filter", PDF, 320 + shift),
        ],
    }


def _snapshot(page: dict[str, object]) -> Snapshot:
    parsed = parse_snapshot(page)
    assert not isinstance(parsed, str), parsed
    return parsed


class BridgeScreen:
    """The BridgedScreen's stand-in: the add-on's report for the window, the address Firefox shows, and OCR that
    counts its reads (it should not be needed while the add-on reports the page)."""

    def __init__(self, desk: PageDesk) -> None:
        self.desk = desk
        self.page: dict[str, object] | None = results_page()
        self.pages: list[dict[str, object] | None] = []
        self.address = "https://duckduckgo.com/?q=kalman+filter&ia=web"
        self.ocr_reads = 0
        self.snapshot_reads = 0
        self.fail = False

    def page_snapshot(self, wid: int) -> Snapshot | None:
        self.snapshot_reads += 1
        if self.fail:
            raise OSError("bridge gone")
        page = self.pages.pop(0) if self.pages else self.page
        return None if page is None else _snapshot(page)

    def page_address(self, wid: int) -> str | None:
        return self.address

    def words(self, wid: int) -> list[object]:
        self.ocr_reads += 1
        return []

    def accessible_controls(self, wid: int, wait: float = 2.0) -> list[object]:
        return []


class ClickDesk(PageDesk):
    """A Firefox window that opens a page when a screen point is clicked."""

    def __init__(self) -> None:
        super().__init__()
        self._set_title(RESULTS_TITLE)
        self.points: list[tuple[int, int]] = []
        self.hovers: list[tuple[int, int]] = []
        self.moves_on_point: list[dict[str, object]] = []
        self.opens: dict[tuple[int, int], tuple[str, str]] = {}
        self.screen: BridgeScreen | None = None
        self.history: list[str] = []
        # Pages the add-on's content script cannot read (Firefox's own error pages): only the tab list answers.
        self.tab_only: set[tuple[int, int]] = set()

    def point(self, x: int, y: int, window: int | None = None) -> None:
        # The pointer's visible glide; a page that moves meanwhile is set by a test (``moves_on_point``).
        self.hovers.append((x, y))
        if self.moves_on_point and self.screen is not None:
            self.screen.page = self.moves_on_point.pop(0)

    def click(self, x: int, y: int, window: int | None = None) -> None:
        self.points.append((x, y))
        title, address = self.opens.get((x, y), (self.title(self.wid), ""))
        self._set_title(title)
        if self.screen is not None and address:
            # The add-on now reports the page that opened: its exact address, the tab it is in, where it has been
            # (its history, as the add-on keeps it, without query or fragment).
            plain = address.split("?", 1)[0].split("#", 1)[0]
            self.screen.address = address
            self.screen.page = {"url": address, "title": title.split(" — ")[0], "screen_x": 0, "screen_y": 80,
                                "ratio": 1, "elements": [], "tab": {**TAB, "history": self.history or [plain]},
                                "reader": "tab" if (x, y) in self.tab_only else "page"}


class AddressTests(unittest.TestCase):
    def test_address_parts_reads_a_results_page_address_line(self):
        self.assertEqual(address_parts("https://www.kalmanfilter.net › kalman › default.aspx"),
                         ("kalmanfilter.net", ["kalman", "default.aspx"]))
        self.assertEqual(address_parts("Kalman Filter Tutorial"), ("", []))

    def test_same_place_needs_the_same_site_and_the_last_path_word(self):
        cases = [
            ("kalmanfilter.net › default.aspx", TUTORIAL, True),
            ("arxiv.org › abs › 2101.00001", "https://export.arxiv.org/abs/2101.00001", True),
            ("kalmanfilter.net › default.aspx", "https://kalmanfilter.net/other.aspx", False),
            ("kalmanfilter.net", "https://www.kalmanfilter.net/", True),
            ("example.com", "https://notexample.com/", False),
            ("example.com", "https://example.com.evil.net/", False),
            ("", TUTORIAL, False),
            (TUTORIAL, "", False),
            (PDF, PDF, True),
        ]
        for expected, actual, same in cases:
            with self.subTest(expected=expected, actual=actual):
                self.assertIs(same_place(expected, actual), same)


class ResultListTests(unittest.TestCase):
    def test_results_are_title_links_off_the_search_site_one_per_destination_in_order(self):
        found = web_results_from(_snapshot(results_page()))
        self.assertEqual([result.title for result in found],
                         ["Kalman Filter Tutorial", "Kalman filter - Wikipedia", "An Introduction to the Kalman Filter"])
        self.assertEqual([result.address for result in found], [TUTORIAL, WIKI, PDF])
        # The link's centre in screen pixels: window offset plus box centre, times the device ratio.
        self.assertEqual(found[0].screen, (300, 210))

    def test_link_destinations_with_a_query_fragment_or_other_scheme_are_refused_whole(self):
        for href in ("https://site.example/a?token=1", "https://site.example/a#x", "javascript:alert(1)",
                     "file:///etc/passwd", "https://site.example/a b"):
            with self.subTest(href=href):
                page = results_page()
                page["elements"] = [_link("A result title here", href, 10)]
                self.assertIsInstance(parse_snapshot(page), str)

    def test_different_titles_to_one_destination_are_results_the_report_cannot_tell_apart(self):
        from voice_os.pagecontrol import indistinct_results

        # The site's name and the title lead to one page: one result.
        self.assertFalse(indistinct_results(_snapshot(results_page())))
        page = results_page()
        page["elements"] = [_link("Kalman filter explained - YouTube", "https://www.youtube.com/watch", 10),
                            _link("Kalman filter explained - YouTube", "https://www.youtube.com/watch", 30, x=500),
                            _link("Kalman filter in 5 minutes - YouTube", "https://www.youtube.com/watch", 90)]
        self.assertTrue(indistinct_results(_snapshot(page)))

    def test_duplicate_names_to_different_places_stay_separate_results(self):
        page = results_page()
        page["elements"] = [_link("Getting started guide", "https://a.example/start", 10),
                            _link("Getting started guide", "https://b.example/start", 40)]
        found = web_results_from(_snapshot(page))
        self.assertEqual([result.address for result in found], ["https://a.example/start", "https://b.example/start"])


class PickTests(unittest.TestCase):
    def setUp(self) -> None:
        old = pagecontrol.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS = 0.2
        self.addCleanup(setattr, pagecontrol, "SETTLE_SECONDS", old)
        self.desk = ClickDesk()
        self.screen = BridgeScreen(self.desk)
        self.desk.screen = self.screen
        self.actor = _actor(self.desk, screen=self.screen)
        found = web_results_from(_snapshot(results_page()))
        self.places = {result.title: result.screen for result in found}

    def test_a_document_is_confirmed_by_its_address_when_its_title_is_its_file_name(self):
        self.desk.opens[self.places["An Introduction to the Kalman Filter"]] = ("kalman_intro.pdf — Mozilla Firefox", PDF)
        said = self.actor.accept("open the third result")
        self.assertEqual(said, f"Opened An Introduction to the Kalman Filter, at {PDF}.")
        self.assertEqual(self.desk.points, [self.places["An Introduction to the Kalman Filter"]])
        self.assertEqual(self.screen.ocr_reads, 0)
        self.assertTrue(_entries(self.actor.runtime.audit)[-1]["verified"])

    def test_a_page_somewhere_else_is_a_different_page_never_a_success(self):
        self.desk.opens[self.places["Kalman Filter Tutorial"]] = ("Sponsored offer — Mozilla Firefox",
                                                                  "https://ads.example.net/landing")
        said = self.actor.accept("open the first result")
        self.assertEqual(said, "A different page opened: Sponsored offer.")
        self.assertFalse(_entries(self.actor.runtime.audit)[-1]["verified"])

    def test_a_result_that_moved_before_the_click_is_clicked_where_it_is_now(self):
        moved = {result.title: result.screen for result in web_results_from(_snapshot(results_page(shift=150)))}
        # Destination binding and the two target checks observe the page first. Two further agreeing reports
        # settle the list; then it moves and stays there (an answer box loads above the results).
        self.screen.pages = [results_page() for _ in range(5)]
        self.screen.page = results_page(shift=150)
        self.desk.opens[moved["Kalman filter - Wikipedia"]] = ("Kalman filter - Wikipedia — Mozilla Firefox", WIKI)
        said = self.actor.accept("open the second result")
        self.assertEqual(said, f"Opened Kalman filter - Wikipedia, at {WIKI}.")
        self.assertEqual(self.desk.points, [moved["Kalman filter - Wikipedia"]])

    def test_a_page_that_moves_while_the_pointer_glides_is_pressed_where_the_link_is_then(self):
        """bridge/relocate-then-glide: the pointer glides to the link (~320 ms) before the press; an answer box that
        loads meanwhile moves the results. The page is read again with the pointer there, so the press is at the
        link's new place, not the one read before the glide."""
        stale = self.places["Kalman filter - Wikipedia"]
        moved = {result.title: result.screen for result in web_results_from(_snapshot(results_page(shift=150)))}
        self.desk.moves_on_point = [results_page(shift=150)]
        self.desk.opens[moved["Kalman filter - Wikipedia"]] = ("Kalman filter - Wikipedia — Mozilla Firefox", WIKI)
        said = self.actor.accept("open the second result")
        self.assertEqual(said, f"Opened Kalman filter - Wikipedia, at {WIKI}.")
        self.assertNotIn(stale, self.desk.points)
        self.assertEqual(self.desk.points, [moved["Kalman filter - Wikipedia"]])
        # The pointer went to the old place, then to the new one; the press came only once it held still there.
        self.assertEqual(self.desk.hovers, [stale, moved["Kalman filter - Wikipedia"]])

    def test_a_page_that_keeps_moving_under_the_pointer_is_not_pressed(self):
        self.desk.moves_on_point = [results_page(shift=150), results_page(shift=40), results_page(shift=90)]
        said = self.actor.accept("open the second result")
        self.assertEqual(said, "Kalman filter - Wikipedia is no longer on the page, so I did not click. "
                               "Say read the results.")
        self.assertEqual(self.desk.points, [])

    def test_a_result_gone_before_the_click_is_not_clicked(self):
        gone = results_page()
        gone["elements"] = [item for item in gone["elements"] if item.get("href") != WIKI]
        # Bind destination and target, revalidate the target, then settle twice. The selected result disappears
        # at the final pre-click observation, so a missing final read would incorrectly click it.
        self.screen.pages = [results_page() for _ in range(5)] + [gone]
        said = self.actor.accept("open the second result")
        self.assertEqual(said, "Kalman filter - Wikipedia is no longer on the page, so I did not click. "
                               "Say read the results.")
        self.assertEqual(self.desk.points, [])

    def test_a_redirect_through_the_results_destination_is_a_success(self):
        landing = "https://www.kalmanfilter.net/en/default.aspx"
        self.desk.history = [TUTORIAL, landing]
        self.desk.opens[self.places["Kalman Filter Tutorial"]] = ("Kalman Filter Tutorial — Mozilla Firefox", landing)
        said = self.actor.accept("open the first result")
        self.assertEqual(said, f"Opened Kalman Filter Tutorial, at {landing}.")
        self.assertIn("redirected from", self.actor.runtime.notes["pick_check"].evidence())
        self.assertTrue(_entries(self.actor.runtime.audit)[-1]["verified"])

    def test_an_earlier_visit_to_the_result_in_this_tab_does_not_confirm_another_page(self):
        # The tab opened the result before (then Back to the results); the click now lands elsewhere. The add-on still
        # lists the earlier visit among the tab's places: it is no redirect to the page that opened now.
        ddg, mirror = "https://duckduckgo.com/", "https://wiki-mirror.example.com/Kalman_filter"
        cases = [("Kalman filter - Wikipedia — Mozilla Firefox", mirror,
                  "A page opened, Kalman filter - Wikipedia, but I cannot confirm it is the result I picked: the "
                  "title matches, but the address is somewhere else."),
                 ("Sponsored offer — Mozilla Firefox", "https://ads.example.net/landing",
                  "A different page opened: Sponsored offer.")]
        for title, place, reply in cases:
            with self.subTest(place=place):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                desk.screen = screen
                page = results_page()
                page["tab"] = {**TAB, "history": [WIKI, ddg]}
                screen.page = page
                desk.history = [WIKI, ddg, place]
                desk.opens[self.places["Kalman filter - Wikipedia"]] = (title, place)
                actor = _actor(desk, screen=screen)
                self.assertEqual(actor.accept("open the second result"), reply)
                self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
                self.assertNotIn("redirected from", actor.runtime.notes["pick_check"].evidence())

    def test_a_matching_title_somewhere_else_is_uncertain_and_never_said_to_be_opened(self):
        self.desk.opens[self.places["Kalman filter - Wikipedia"]] = ("Kalman filter - Wikipedia — Mozilla Firefox",
                                                                     "https://wiki-mirror.example.com/Kalman_filter")
        said = self.actor.accept("open the second result")
        self.assertEqual(said, "A page opened, Kalman filter - Wikipedia, but I cannot confirm it is the result I "
                               "picked: the title matches, but the address is somewhere else.")
        self.assertFalse(_entries(self.actor.runtime.audit)[-1]["verified"])

    def test_an_error_page_at_the_results_address_is_never_said_to_be_opened(self):
        # Firefox keeps the address it tried on its own error pages, and the content script cannot read them; a
        # site's "not found" page sits at the link's own address. The address agrees; the page is not the result.
        cases = [("Server Not Found — Mozilla Firefox", True), ("Problem loading page — Mozilla Firefox", True),
                 ("Warning: Potential Security Risk Ahead — Mozilla Firefox", True),
                 ("404 Not Found — Mozilla Firefox", False)]
        for title, tab_only in cases:
            with self.subTest(title=title):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                desk.screen = screen
                actor = _actor(desk, screen=screen)
                point = self.places["Kalman filter - Wikipedia"]
                desk.opens[point] = (title, WIKI)
                if tab_only:
                    desk.tab_only.add(point)
                said = actor.accept("open the second result")
                shown = title.split(" — ")[0]
                self.assertEqual(said, f"Kalman filter - Wikipedia did not open: Firefox shows {shown}. "
                                       "Try another result.")
                self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
                self.assertNotIn("pick_address", actor.runtime.notes)

    def test_another_pages_title_at_the_results_address_is_uncertain_and_never_said_to_be_opened(self):
        self.desk.opens[self.places["Kalman filter - Wikipedia"]] = ("Sponsored offer — Mozilla Firefox", WIKI)
        said = self.actor.accept("open the second result")
        self.assertEqual(said, "A page opened, Sponsored offer, but I cannot confirm it is the result I picked: the "
                               "address is right, but the title is another page's.")
        self.assertFalse(_entries(self.actor.runtime.audit)[-1]["verified"])

    def test_the_pages_private_query_and_fragment_never_reach_the_audit_log_or_the_judgement(self):
        # The add-on reports the page's whole address; the audit log (state/audit.jsonl) and the judgement (kept by
        # scripts/browser_trials.py --live) must not hold its session, token or fragment values.
        private = "?session=S3CR3TSESSION&token=T0K3NVALUE&lang=en#access_token=FR4GMENTTOKEN"
        mobile = "https://en.m.wikipedia.org/wiki/Kalman_filter"
        # source_link refuses an address with a key-shaped part it keeps ("apisecret=" is no private name): then the
        # address is not named at all, not named without its query.
        refused = WIKI + "#note&apisecret=K3YSHAPED"
        cases = [("the result's own address", [], WIKI + private, f"Opened Kalman filter - Wikipedia, at {WIKI}?lang=en."),
                 ("a redirect", [WIKI, mobile], mobile + private,
                  f"Opened Kalman filter - Wikipedia, at {mobile}?lang=en."),
                 ("somewhere else", [], "https://ads.example.net/landing" + private,
                  "A different page opened: Sponsored offer."),
                 ("an address source_link refuses", [], refused, "Opened Kalman filter - Wikipedia.")]
        for name, history, address, reply in cases:
            with self.subTest(name):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                desk.screen = screen
                desk.history = history
                actor = _actor(desk, screen=screen)
                title = "Sponsored offer" if "ads." in address else "Kalman filter - Wikipedia"
                desk.opens[self.places["Kalman filter - Wikipedia"]] = (f"{title} — Mozilla Firefox", address)
                self.assertEqual(actor.accept("open the second result"), reply)
                raw = actor.runtime.audit.path.read_bytes()
                judgement = actor.runtime.notes["pick_check"].evidence()
                kept = str(actor.runtime.notes.get("pick_address", ""))
                for value in ("S3CR3TSESSION", "T0K3NVALUE", "FR4GMENTTOKEN", "K3YSHAPED"):
                    self.assertNotIn(value.encode(), raw)
                    self.assertNotIn(value, judgement)
                    self.assertNotIn(value, kept)
                self.assertIn(address.split("?", 1)[0] if address != refused else "address withheld", judgement)

    def test_results_whose_links_differ_only_in_their_query_are_read_from_the_screen(self):
        # The add-on sends a link's scheme, host and path only, so two videos both lead to youtube.com/watch and its
        # list would hold one of them: the screen is read instead, and the first result is the first one shown.
        from tests.test_browse import sentence

        watch, python = "https://www.youtube.com/watch", "https://www.python.org/about/gettingstarted/"
        page = results_page()
        page["elements"] = [_link("www.youtube.com › watch", watch, 100),
                            _link("Kalman filter explained - YouTube", watch, 120),
                            _link("www.youtube.com › watch", watch, 200),
                            _link("Kalman filter in 5 minutes - YouTube", watch, 220),
                            _link("www.python.org › about › gettingstarted", python, 300),
                            _link("Python for Beginners", python, 320)]
        self.screen.page = page
        shown = (sentence("https://www.youtube.com › watch", 180, (1, 1, 1), left=251)
                 + sentence("Kalman filter explained - YouTube", 200, (2, 1, 1), left=204)
                 + sentence("https://www.youtube.com › watch", 280, (3, 1, 1), left=251)
                 + sentence("Kalman filter in 5 minutes - YouTube", 300, (4, 1, 1), left=204)
                 + sentence("https://www.python.org › about › gettingstarted", 380, (5, 1, 1), left=251)
                 + sentence("Python for Beginners", 400, (6, 1, 1), left=204))
        self.screen.words = lambda wid: list(shown)  # type: ignore[method-assign]
        first = ("Kalman filter explained - YouTube — Mozilla Firefox", watch + "?v=AAAAAAAAAAA")
        second = ("Kalman filter in 5 minutes - YouTube — Mozilla Firefox", watch + "?v=BBBBBBBBBBB")
        merged = {result.title: result.screen for result in web_results_from(_snapshot(page))}
        for point in merged.values():
            self.desk.opens[point] = second if point == merged.get(second[0].split(" — ")[0]) else first

        def click_word(wid: int, word: object) -> None:
            self.desk.clicks.append(str(getattr(word, "text", "")))
            self.desk._set_title(first[0])
            self.screen.page = {"url": first[1], "title": first[0].split(" — ")[0], "screen_x": 0, "screen_y": 80,
                                "ratio": 1, "elements": [], "tab": {**TAB, "history": [watch]}}

        self.desk.click_word = click_word  # type: ignore[method-assign]
        said = self.actor.accept("open the first result")
        self.assertEqual(said, f"Opened Kalman filter explained - YouTube, at {first[1]}.")
        self.assertEqual(self.desk.points, [])
        self.assertEqual(self.desk.clicks, ["explained"])

    def test_without_the_add_on_an_error_page_at_the_results_address_is_not_opened(self):
        # No add-on: OCR reads the results, and the address bar (Ctrl+L, Ctrl+Insert) holds the address Firefox
        # tried, as it does on its error pages.
        from tests.test_browse import BrowserScreen
        from tests.test_sourcelinks import AddressDesk
        from tests.test_webresults import DDG

        attempted = "https://www.researchgate.net/publication/380846232_Emerging_Trends"
        for opened in ("Server Not Found", "Sponsored offer"):
            with self.subTest(opened=opened):
                results = "robotics simulation research at DuckDuckGo"
                desk = AddressDesk([results], {opened: attempted})
                desk.click_word = lambda wid, word, desk=desk, opened=opened: desk._show(opened)
                actor = _actor(desk, screen=BrowserScreen(desk, {results: DDG}))
                said = actor.accept("open the second result")
                self.assertFalse(said.startswith("Opened"), said)
                self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
                if opened == "Server Not Found":
                    self.assertEqual(said, "Emerging Trends in Realistic Robotic Simulations did not open: Firefox "
                                           "shows Server Not Found. Try another result.")

    def test_without_the_add_on_the_screen_is_read_instead(self):
        for broken in ("absent", "raises"):
            with self.subTest(broken=broken):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                if broken == "absent":
                    screen.page = None
                else:
                    screen.fail = True
                said = _actor(desk, screen=screen).accept("open the first result")
                self.assertEqual(said, "I cannot see results here. Search again, or say scroll down.")
                self.assertGreater(screen.ocr_reads, 0)
                self.assertEqual(desk.points, [])



class ResultFilterTests(unittest.TestCase):
    """bridge/ddg-result-filter-drops-results: only the search site's own links are left out of the numbered list,
    so its numbers match the screen."""

    def _titles(self, *links: dict[str, object]) -> list[str]:
        page = results_page()
        page["elements"] = list(links)
        return [result.title for result in web_results_from(_snapshot(page))]

    def test_results_on_other_sites_subdomains_lookalikes_and_short_titles_are_kept(self):
        self.assertEqual(self._titles(
            _link("Firebase Documentation Guide", "https://firebase.google.com/docs", 100),
            _link("Cloud Storage Overview", "https://cloud.google.com/storage", 140),
            _link("Not Google at all", "https://notgoogle.com/x", 180),
            _link("Bing Maps help", "https://help.bing.com/maps", 220),
            _link("NumPy", "https://numpy.org/", 260),
            _link("YouTube", "https://youtube.com/", 300),
            _link("Not DuckDuckGo", "https://notduckduckgo.com/a", 340)),
            ["Firebase Documentation Guide", "Cloud Storage Overview", "Not Google at all", "Bing Maps help", "NumPy",
             "YouTube", "Not DuckDuckGo"])

    def test_the_search_sites_own_links_and_other_engines_searches_are_left_out(self):
        self.assertEqual(self._titles(
            _link("All regions settings", "https://duckduckgo.com/settings", 10),
            _link("Search Assist answer", "https://html.duckduckgo.com/html", 30),
            _link("Duck.ai chat", "https://duck.ai/chat", 50),
            _link("Email protection", "https://duck.com/email", 70),
            _link("Search on Google", "https://www.google.com/search", 90),
            _link("Search on Bing", "https://www.bing.com/search", 110),
            _link("Kalman Filter Tutorial", TUTORIAL, 130)),
            ["Kalman Filter Tutorial"])


class ViewportTests(unittest.TestCase):
    """bridge/centre-outside-viewport: a result is clicked inside the visible page, never past its edge."""

    def test_a_result_cut_by_the_bottom_edge_is_clicked_inside_the_page(self):
        page = {**results_page(), "screen_y": 100, "view_width": 1200, "view_height": 700}
        # The page shows y 100..800 on the screen; the first link runs past its bottom, the second is below it.
        page["elements"] = [_link("Cut Result Title Here", "https://a.example/x", 695),
                            _link("Below The Page Title", "https://b.example/y", 720)]
        found = web_results_from(_snapshot(page))
        self.assertEqual([result.title for result in found], ["Cut Result Title Here"])
        _x, y = found[0].screen or (0, 0)
        self.assertTrue(795 <= y < 800, y)

    def test_an_older_add_on_without_the_view_size_keeps_the_box_centre(self):
        found = web_results_from(_snapshot(results_page()))
        self.assertEqual(found[0].screen, (300, 210))


class ResultsPageIdentityTests(unittest.TestCase):
    """bridge/page-identity-checks-loose: the add-on's results are used only for a DuckDuckGo search, by the page's
    parsed address (host and its q), not by the word "duckduckgo" anywhere in it."""

    def test_a_page_that_only_names_duckduckgo_is_not_read_as_its_results(self):
        for address in ("https://evil.example/duckduckgo/?q=kalman", "https://duckduckgo.com.evil.example/?q=kalman",
                        "https://duckduckgo.com/settings", "https://evil.example/?u=https://duckduckgo.com/?q=x"):
            with self.subTest(address=address):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                screen.page = {**results_page(), "url": address}
                said = _actor(desk, screen=screen).accept("open the first result")
                self.assertEqual(said, "I cannot see results here. Search again, or say scroll down.")
                self.assertEqual(desk.points, [])

    def test_duckduckgo_searches_are_still_read(self):
        from types import SimpleNamespace

        for address in ("https://duckduckgo.com/?q=kalman+filter&ia=web", "https://html.duckduckgo.com/html/?q=x"):
            with self.subTest(address=address):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                screen.page = {**results_page(), "url": address}
                ctx = SimpleNamespace(screen=screen, notes={})
                found = pagecontrol._bridge_read(ctx, desk.wid)
                self.assertEqual(len(found or []), 3)


if __name__ == "__main__":
    unittest.main()
