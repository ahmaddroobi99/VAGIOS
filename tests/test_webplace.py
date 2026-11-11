"""Any other place by name (voice_os.webplace): which phrases reach it, the installed app first, then the site a web
search finds, read from a fake DuckDuckGo page. Desktop entries come from temporary folders; nothing here reads
this computer's menu, opens a browser or reaches the network."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_appcatalog import Menu, _usual
from tests.test_browse import BrowserDesk, BrowserScreen, sentence
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.agent import split_steps
from voice_os.appcatalog import REMOTE, SHARING, SYSTEM
from voice_os.handsfree import _is_command
from voice_os.keyactions import PARTS
from voice_os.parse import parse
from voice_os.webplace import _choose_result, listed_results, place_command, site_rank, verify_open_web_place

DDG = "https://duckduckgo.com/?q="
# What a name nothing else has becomes (voice_os.webplace, voice_os.appcatalog).
_WEB = {"open_web_place", "open_installed_app"}


def _results(*rows: tuple[str, str]) -> list:
    """OCR words of a DuckDuckGo results page: an address line, its title just below, in the live layout's places
    (tests/test_webresults.py)."""
    words = sentence("lichess", 125, (1, 1, 1)) + sentence("Search Assist", 202, (2, 1, 1))
    top = 300
    for number, (address, title) in enumerate(rows, start=3):
        words += sentence(address, top, (number, 1, 1), left=251)
        words += sentence(title, top + 41, (number, 1, 2), left=204)
        top += 140
    return words


class PhraseTests(unittest.TestCase):
    def test_a_plain_name_is_a_place_and_the_or_app_asks_for_an_installed_app(self):
        cases = {
            "open lichess": ("open_web_place", {"name": "lichess"}),
            "go to lichess": ("open_web_place", {"name": "lichess"}),
            "navigate to lichess": ("open_web_place", {"name": "lichess"}),
            "can you open gimp": ("open_web_place", {"name": "gimp"}),
            "open lichess dot org": ("open_web_place", {"name": "lichess org"}),
            "open the lichess website": ("open_web_place", {"name": "lichess"}),
            "open calculator": ("open_web_place", {"name": "calculator"}),
            "open the calculator": ("open_installed_app", {"name": "calculator"}),
            "open libre office writer": ("open_web_place", {"name": "libre office writer"}),
            "open the document viewer": ("open_installed_app", {"name": "document viewer"}),
            "open gimp app": ("open_installed_app", {"name": "gimp"}),
        }
        for phrase, (name, extra) in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.kind, command.name, command.extra), ("action", name, extra))

    def test_sentences_and_parts_of_windows_keep_their_older_meaning(self):
        for phrase in ("open your mind to new ideas", "open the door for me please", "open my mind", "go to sleep",
                       "open settings please", "open the window and read a book", "open lichess and scroll down"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_app")
        # Changed on purpose (2026-11-03): "open it" and "open that one" open the option last chosen (voice_os.choose),
        # still never a web place.
        for phrase in ("open it", "open that one"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_option")
        # Changed on purpose: the keys pack made these key actions (their golden entries), still never a web place.
        for phrase, action in (("go to tab three", "tab_3"), ("go to line forty two", "goto_line")):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertNotIn(command.name, _WEB)
                self.assertEqual((command.name, command.extra.get("action")), ("key_action", action))
        # Allowlisted apps and known sites are what they were.
        self.assertEqual((parse("open firefox").name, parse("open firefox").target), ("open_app", "firefox"))
        self.assertEqual((parse("open you tube").name, parse("open you tube").target), ("open_site", "youtube"))
        self.assertEqual(parse("open the lab projects folder on my desktop").name, "open_desktop_folder")
        # "show" and "switch to" only reach what is already known.
        self.assertEqual(parse("show lichess").kind, "dictation")
        self.assertEqual(parse("switch to lichess").name, "open_app")

    def test_a_program_that_is_never_started_is_refused_before_anything_is_read(self):
        cases = {"open anydesk": REMOTE, "can you open anydesk": REMOTE, "open the team viewer app": REMOTE,
                 "open transmission": SHARING, "go to synaptic": SYSTEM, "open settings": SYSTEM}
        for phrase, said in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual((parse(phrase).kind, parse(phrase).text), ("refuse", said))

    def test_an_editors_or_browsers_own_place_is_no_web_place(self):
        # VS Code's and Firefox's places are never a web search for "definition": the keys pack's key action where
        # it has one, else the older meaning.
        for phrase in ("go to definition", "go to declaration", "go to type definition", "go to implementation",
                       "go to references", "go to symbol", "go to the matching bracket", "go to address bar",
                       "go to the search bar", "open the status bar"):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertNotIn(command.name, _WEB)
                self.assertNotEqual(command.kind, "refuse")
                # Changed on purpose for "go to definition": the keys pack's F12 in VS Code (its golden entry).
                self.assertEqual(command.name, "key_action" if phrase == "go to definition" else "open_app")
        self.assertEqual(parse("go to definition").extra,
                         {"action": "definition", "times": "1", "wid": "-", "class": "-", "title": "-"})

    def test_a_part_of_a_window_is_never_searched_for_on_the_web(self):
        # Each part the keys pack shows, opens or goes to, however it is asked for: its key action, or the older
        # meaning ("I cannot open that."), never a web search for "quick open" or an app called "new terminal".
        for part in sorted(PARTS):
            for verb in ("open", "open the", "go to", "go to the", "navigate to"):
                phrase = f"{verb} {part}"
                with self.subTest(phrase=phrase):
                    self.assertNotIn(parse(phrase).name, _WEB)
        # Parts of Firefox and VS Code no key command names keep the older meaning too, the bare "search" and
        # "find" (a search view or a find bar) among them: never a web search for the word "search".
        for phrase in ("open developer tools", "open the dev tools", "open devtools", "go to the inspector",
                       "open reader view", "open the minimap", "open breadcrumbs", "open replace", "open search",
                       "open the search", "go to search", "go to the search", "open find", "go to find",
                       "open zen mode", "open the markdown preview", "open the preview", "go to the preview"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_app")
        # Names of places that only share a word with a part are places still; the terminal is the allowlisted app.
        for phrase, name in (("open new relic", "new relic"), ("open quick draw", "quick draw"),
                             ("open the document viewer", "document viewer")):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).extra, {"name": name})
        self.assertEqual((parse("open the terminal").name, parse("open the terminal").target), ("open_app", "terminal"))

    def test_a_side_or_a_part_of_a_page_is_no_place(self):
        # Where to go on the page or in the window, refused before: never a web search for "left" or "comments".
        for phrase in ("go to left", "go to the right", "go to the middle", "go to comments", "go to the comments",
                       "go to the description", "open recent", "go to the left pane"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_app")

    def test_a_file_name_is_no_place(self):
        # Spoken file names keep their older meaning: never a web search for "parse py" and a click on a result.
        for phrase in ("open parse dot py", "go to parse dot py", "open package dot json", "open notes dot txt",
                       "open index dot html", "navigate to report dot pdf"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_app")
        self.assertEqual(parse("open the file parse dot py").name, "open_file")
        # Web addresses still are places, also those whose ending is a country's.
        for phrase, name in (("open lichess dot org", "lichess org"), ("open docs dot rs", "docs rs")):
            with self.subTest(phrase=phrase):
                self.assertEqual((parse(phrase).name, parse(phrase).extra), ("open_web_place", {"name": name}))

    def test_place_command_alone(self):
        self.assertEqual(place_command(" lichess"), ("open_web_place", {"name": "lichess"}))
        self.assertEqual(place_command(" the gimp"), ("open_installed_app", {"name": "gimp"}))
        for rest in ("", " the", " five words make a sentence", " 2048", " x", " lichess.org", " tab three"):
            with self.subTest(rest=rest):
                self.assertIsNone(place_command(rest))

    def test_an_unknown_name_is_one_command_alone_and_never_splits_a_sentence(self):
        self.assertTrue(_is_command("open lichess"))
        self.assertFalse(_is_command("open the door for me please"))
        for text in ("search for cats and open the door", "search for cats and open lichess",
                     "open lichess and scroll down", "open lichess"):
            with self.subTest(text=text):
                self.assertEqual(split_steps(text), [text])
        self.assertEqual(split_steps("open firefox and open reddit"), ["open firefox", "open reddit"])


class MatchTests(unittest.TestCase):
    def test_a_result_is_chosen_by_its_own_address(self):
        self.assertEqual(site_rank("lichess", "https://lichess.org"), 0)
        self.assertEqual(site_rank("lichess org", "https://lichess.org › training"), 0)
        self.assertEqual(site_rank("stack overflow", "https://stackoverflow.com › questions"), 0)
        self.assertEqual(site_rank("chess com", "https://www.chess.com"), 0)
        self.assertEqual(site_rank("wolfram", "https://www.wolframalpha.com"), 1)
        self.assertIsNone(site_rank("chess", "https://lichess.org"))
        self.assertIsNone(site_rank("lichess", "no address here"))

    def test_the_sites_own_name_ranks_before_a_page_on_another_site(self):
        # The name before the ending is the site's own; a name further left is a page on another site.
        self.assertEqual(site_rank("bbc", "https://www.bbc.co.uk › news"), 0)
        self.assertEqual(site_rank("docs rs", "https://docs.rs"), 0)
        self.assertEqual(site_rank("lichess", "https://lichess.fandom.com › wiki"), 2)
        self.assertEqual(site_rank("lichess", "https://lichess.org.example.net"), 2)
        self.assertEqual(site_rank("fandom com", "https://lichess.fandom.com"), 0)
        found = listed_results(_results(("https://lichess.fandom.com › wiki", "Lichess | Chess Wiki | Fandom"),
                                        ("https://lichess.org.example.net", "Lichess Online Chess"),
                                        ("https://lichess.org", "lichess.org Free Online Chess")))
        self.assertEqual(_choose_result("lichess", found).address, "https://lichess.org")
        # With no page of the site's own, nothing is chosen: a page about it elsewhere, or a lookalike, is the
        # person's to pick after hearing its host (s2-open-web-place-lookalike).
        self.assertIsNone(_choose_result("lichess", found[:1]))
        self.assertIsNone(_choose_result("lichess", found[:2]))

    def test_the_host_is_the_one_after_any_user_part_and_a_known_host_wins(self):
        """Review 2: 'lichess.org@' is a user name, the host is evil.example; when a known site's address has the
        name as its own label, only that host is the site's own (grok.com, not grok.xyz)."""
        self.assertIsNone(site_rank("lichess", "https://lichess.org@evil.example/"))
        self.assertEqual(site_rank("lichess", "https://lichess.org › training"), 0)
        found = listed_results(_results(("https://lichess.org@evil.example/", "Lichess free chess")))
        self.assertIsNone(_choose_result("lichess", found))
        elsewhere = listed_results(_results(("https://grok.xyz", "Grok chat online")))
        self.assertIsNone(_choose_result("grok", elsewhere))
        own = listed_results(_results(("https://grok.xyz", "Grok chat online"), ("https://grok.com", "Grok by xAI")))
        self.assertEqual(_choose_result("grok", own).address, "https://grok.com")

    def test_a_lookalike_host_or_a_title_never_chooses_the_site(self):
        """s2-open-web-place-lookalike: a host that only contains the name, a host the name merely starts, and a
        title that names it are never opened by "open <name>"."""
        for address, title in (("https://lichess.org.example.net/login", "Lichess: play chess free"),
                               ("https://lichessfree.com", "Lichess free"),
                               ("https://www.toyshop.example", "Lichess Online Chess")):
            with self.subTest(address=address):
                found = listed_results(_results((address, title)))
                self.assertEqual(len(found), 1)
                self.assertIsNone(_choose_result("lichess", found))

    def test_results_keep_their_address_lines(self):
        found = listed_results(_results(("https://www.chess.com › play", "Play Chess Online for Free"),
                                        ("https://lichess.org", "lichess.org Free Online Chess")))
        self.assertEqual([(result.title, result.address) for result in found],
                         [("Play Chess Online for Free", "https://www.chess.com › play"),
                          ("lichess.org Free Online Chess", "https://lichess.org")])


class WebTests(unittest.TestCase):
    def setUp(self):
        from voice_os import pagecontrol

        for name, value in (("PICK_SECONDS", 1.0), ("SETTLE_SECONDS", 0.3)):
            self.addCleanup(setattr, pagecontrol, name, getattr(pagecontrol, name))
            setattr(pagecontrol, name, value)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.empty = Path(folder.name)

    def _browser(self, name: str, page: list, clicks: dict[str, str]):
        desk = BrowserDesk(["New Tab"])
        desk.click_titles = clicks
        opened: list[tuple[str, ...]] = []

        def spawn(argv):
            opened.append(tuple(argv))
            if argv[-1] == DDG + name.replace(" ", "+"):
                desk._show(f"{name} at DuckDuckGo")

        actor = _actor(desk, screen=BrowserScreen(desk, {f"{name} at DuckDuckGo": page}), spawn=spawn)
        # No installed apps: an empty menu, never this computer's.
        actor.runtime.application_dirs = (self.empty,)
        actor.runtime.home = self.empty
        return desk, opened, actor

    def test_the_result_whose_address_names_the_place_is_clicked_and_its_page_checked(self):
        page = _results(("https://lichess.example Ad", "Lichess Premium Download Now"),
                        ("https://www.chess.com › play", "Play Chess Online for Free with Friends"),
                        ("https://lichess.org", "lichess.org Free Online Chess"))
        desk, opened, actor = self._browser("lichess", page, {"Online": "lichess.org • Free Online Chess"})
        desk.click_urls["Online"] = "https://lichess.org/"
        # YouTube was the page before: once lichess.org is in front, the next words are no YouTube search.
        actor.site_mode, actor.site_query = "youtube", "chess openings"
        said = actor.accept("open lichess")
        self.assertEqual(said, "Opened lichess.org • Free Online Chess at lichess.org.")
        self.assertEqual(opened, [("firefox", "--new-tab", DDG + "lichess")])
        # The advertisement and the other chess site were passed over: one click, on lichess.org's title. The
        # address was then read back from the bar (no Enter) and closed with Escape.
        self.assertEqual(desk.clicks, ["Online"])
        self.assertEqual(desk.keys, ["ctrl+l", "ctrl+Insert", "Escape"])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("open_web_place", 1, True))
        # "open the second result" afterwards reads this search.
        self.assertEqual(actor.runtime.notes["last_search"], ("web", "lichess"))
        self.assertEqual((actor.site_mode, actor.site_query), ("", ""))

    def test_a_title_naming_it_on_another_host_is_said_with_its_host_and_not_clicked(self):
        """s2-open-web-place-lookalike: before, the first title naming the place was clicked and verified by the
        page's own title."""
        page = _results(("https://en.wikipedia.org › wiki › Fire_engine", "Fire engine - Wikipedia"),
                        ("https://www.toyshop.example", "Fire Truck Toys for Kids"))
        desk, _opened, actor = self._browser("fire truck", page, {"Toys": "Fire Truck Toys for Kids | Toy Shop"})
        self.assertEqual(actor.accept("open fire truck"),
                         "No result is the site of fire truck itself. The first results are: 1: Fire engine - "
                         "Wikipedia, at en.wikipedia.org. 2: Fire Truck Toys for Kids, at www.toyshop.example. Say "
                         "open the first result to open one.")
        self.assertEqual(desk.clicks, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_lookalike_result_is_said_with_its_host_and_not_clicked(self):
        page = _results(("https://lichess.org.example.net", "Lichess: play chess free"))
        desk, _opened, actor = self._browser("lichess", page, {"free": "Lichess: play chess free"})
        said = actor.accept("open lichess")
        self.assertEqual(said, "No result is the site of lichess itself. The first results are: 1: Lichess: play "
                               "chess free, at lichess.org.example.net. Say open the first result to open one.")
        self.assertEqual(desk.clicks, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_the_opened_page_is_checked_by_its_address_not_its_title(self):
        # The result's address line said lichess.org, but the page the click opened is elsewhere (a redirect).
        page = _results(("https://lichess.org", "lichess.org Free Online Chess"))
        desk, _opened, actor = self._browser("lichess", page, {"Online": "lichess.org • Free Online Chess"})
        desk.click_urls["Online"] = "https://lichess.org.example.net/login"
        said = actor.accept("open lichess")
        self.assertEqual(said, "Opened lichess.org • Free Online Chess, but it is at lichess.org.example.net, "
                               "which is not the site of lichess.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        # No address could be read: said so, and not verified.
        desk, _opened, actor = self._browser("lichess", page, {"Online": "lichess.org • Free Online Chess"})
        said = actor.accept("open lichess")
        self.assertEqual(said, "Opened lichess.org • Free Online Chess, but I could not check its address.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_when_no_result_names_the_place_the_titles_are_said_and_nothing_opens(self):
        page = _results(("https://www.chess.com › play", "Play Chess Online for Free with Friends"),
                        ("https://en.wikipedia.org › wiki › Chess", "Chess - Wikipedia"),
                        ("https://www.chessbase.com", "ChessBase Chess News and Shop"),
                        ("https://www.fide.com", "International Chess Federation"))
        desk, _opened, actor = self._browser("zugzwang club", page, {})
        said = actor.accept("open zugzwang club")
        self.assertEqual(said, "No result is the site of zugzwang club itself. The first results are: 1: Play Chess "
                               "Online for Free with Friends, at www.chess.com. 2: Chess - Wikipedia, at "
                               "en.wikipedia.org. 3: ChessBase Chess News and Shop, at www.chessbase.com. Say open "
                               "the first result to open one.")
        self.assertEqual(desk.clicks, [])
        # One more screen was read, then the page went back to where it was.
        self.assertEqual(desk.scrolls, [(10, True), (10, False)])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_robot_check_is_never_answered(self):
        page = _results(("https://lichess.org", "lichess.org Free Online Chess"))
        desk, _opened, actor = self._browser("lichess", page, {"Online": "Just a moment..."})
        said = actor.accept("open lichess")
        self.assertEqual(said, "lichess.org Free Online Chess asks for a robot check, which I do not answer.")
        self.assertEqual(desk.clicks, ["Online"])
        self.assertEqual(desk.keys, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_no_click_when_another_window_took_focus_while_the_results_were_read(self):
        page = _results(("https://lichess.org", "lichess.org Free Online Chess"))
        desk, _opened, actor = self._browser("lichess", page, {"Online": "lichess.org • Free Online Chess"})

        class Interrupted(BrowserScreen):
            def words(self, wid):
                # Someone clicks another window while the page is read: a click now would land there.
                desk.activate(desk.panel)
                return super().words(wid)

        actor.runtime.screen = Interrupted(desk, {"lichess at DuckDuckGo": page})
        self.assertEqual(actor.accept("open lichess"), "Firefox lost focus, so I did not click.")
        self.assertEqual(desk.clicks, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_page_on_the_site_is_verified_by_its_address_whatever_its_title(self):
        page = _results(("https://lichess.org", "lichess.org Free Online Chess"))
        desk, _opened, actor = self._browser("lichess", page, {"Online": "Sign in to continue"})
        desk.click_urls["Online"] = "https://lichess.org/login"
        self.assertEqual(actor.accept("open lichess"), "Opened Sign in to continue at lichess.org.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_without_a_screen_reader_nothing_is_searched(self):
        desk = BrowserDesk(["New Tab"])
        opened: list = []
        actor = _actor(desk, spawn=opened.append)
        actor.runtime.application_dirs = (self.empty,)
        self.assertEqual(actor.accept("open lichess"),
                         "I cannot read the screen here, so I did not search the web for lichess.")
        self.assertEqual(opened, [])

    def test_a_never_started_program_named_by_a_plan_is_refused_and_not_searched_for(self):
        from voice_os.webplace import run_open_web_place

        # Not installed here, so without its own check the step would search the web and open the maker's page.
        desk, opened, actor = self._browser("anydesk", _results(("https://anydesk.com", "AnyDesk Download")),
                                            {"Download": "AnyDesk Download"})
        for name, reason in (("anydesk", REMOTE), ("transmission", SHARING), ("settings", SYSTEM)):
            with self.subTest(name=name):
                self.assertEqual(run_open_web_place({"name": name}, actor.runtime), reason)
                self.assertEqual(verify_open_web_place({"name": name}, actor.runtime, reason), (False, reason))
        self.assertEqual((opened, desk.clicks), ([], []))

    def test_a_known_site_named_by_a_plan_opens_as_that_site(self):
        from voice_os.webplace import run_open_web_place

        desk = BrowserDesk(["New Tab"])

        def spawn(argv):
            desk._show("Reddit - Dive into anything")

        actor = _actor(desk, screen=BrowserScreen(desk, {}), spawn=spawn)
        actor.runtime.application_dirs = (self.empty,)
        said = run_open_web_place({"name": "reddit"}, actor.runtime)
        self.assertEqual(said, "Reddit is open.")
        self.assertEqual(verify_open_web_place({"name": "reddit"}, actor.runtime, said), (True, desk.title(desk.wid)))


class InstalledFirstTests(unittest.TestCase):
    def setUp(self):
        self.menu = Menu(self)
        _usual(self.menu)
        self.desk = Desk()
        self.desk.activate(self.desk.add("voice-os voice-os", "Voice OS"))
        self.spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            self.spawned.append(tuple(argv))
            if tuple(argv) == ("gtk-launch", "mate-calc"):
                self.desk.add("mate-calc Mate-calc", "Calculator")

        self.actor = _actor(self.desk, spawn=spawn)
        runtime = self.actor.runtime
        runtime.application_dirs = self.menu.dirs()
        runtime.home = self.menu.home
        runtime.proc = self.menu.root / "proc"
        runtime.proc.mkdir()
        (runtime.proc / "meminfo").write_text("MemTotal: 7792284 kB\nMemAvailable: 4000000 kB\n"
                                              "SwapTotal: 11534332 kB\nSwapFree: 9000000 kB\n", encoding="ascii")

    def test_an_installed_app_of_that_name_opens_before_any_web_search(self):
        self.assertEqual(self.actor.accept("open calculator"), "MATE Calculator is open.")
        self.assertEqual(self.spawned, [("gtk-launch", "mate-calc")])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("open_web_place", True))
        self.assertEqual(self.actor.accept("open the calculator"), "MATE Calculator is open.")
        self.assertEqual(self.spawned, [("gtk-launch", "mate-calc")])
        self.assertEqual(self.actor.runtime.audit.records[-1]["capability"], "open_installed_app")

    def test_an_installed_app_that_is_never_started_is_refused_and_not_searched_for(self):
        self.menu.program("xterm")
        self.menu.entry("debian-xterm", Name="XTerm", Exec="xterm", Categories="System;TerminalEmulator;")
        self.assertEqual(self.actor.accept("open xterm"),
                         "The only terminal I open is my own: say open terminal. I never type into it.")
        self.assertEqual(self.spawned, [])

    def test_the_or_app_never_searches_the_web(self):
        self.assertEqual(self.actor.accept("open the door"), "There is no app called door on this computer.")
        self.assertEqual(self.actor.accept("open lichess app"), "There is no app called lichess on this computer.")
        self.assertEqual(self.spawned, [])

    def test_an_open_is_a_command_and_not_the_add_on_asked_for(self):
        self.actor.addon_wait = "install"
        self.assertEqual(self.actor.accept("open calculator"), "MATE Calculator is open.")
        self.assertEqual(self.actor.addon_wait, "")


class FollowUpTests(unittest.TestCase):
    def test_words_after_another_app_opens_are_not_typed_into_the_editor_from_before(self):
        from tests.test_m4 import Pad

        class ClassPad(Pad):
            def wm_class(self, wid):
                return self._get(wid)["cls"]

        menu = Menu(self)
        _usual(menu)
        desk = ClassPad()
        editor = desk.add("mousepad", "Untitled 1 - Mousepad")

        def spawn(argv):
            self.assertEqual(tuple(argv), ("gtk-launch", "mate-calc"))
            desk.add("mate-calc", "Calculator")

        actor = _actor(desk, spawn=spawn)
        actor.runtime.application_dirs = menu.dirs()
        actor.runtime.home = menu.home
        actor.runtime.proc = menu.root / "proc"
        actor.runtime.proc.mkdir()
        (actor.runtime.proc / "meminfo").write_text("MemTotal: 7792284 kB\nMemAvailable: 4000000 kB\n"
                                                    "SwapTotal: 11534332 kB\nSwapFree: 9000000 kB\n", encoding="ascii")
        self.assertEqual(actor.accept("open mousepad"), "Mousepad is open.")
        self.assertEqual(actor.site_mode, "mousepad")
        self.assertEqual(actor.accept("open calculator"), "MATE Calculator is open.")
        self.assertEqual(actor.site_mode, "")
        # The calculator is in front: these words are not pasted into Mousepad behind it.
        self.assertNotEqual(actor.accept("hello period"), "Wrote that.")
        self.assertEqual((desk.pastes, desk.body[editor]), ([], ""))
        self.assertEqual(desk.active_window().title, "Calculator")


if __name__ == "__main__":
    unittest.main()
