"""Popular sites by name and searching them (voice_os.webcatalog): the catalog's addresses, names and title words,
what the phrases mean, and the searches opened in a fake Firefox. No browser, network or real desktop here."""

from __future__ import annotations

import json
import re
import unittest
import urllib.parse
from pathlib import Path

from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from voice_os import sites, webcatalog
from voice_os.agents import _ALIASES as AGENT_ALIASES
from voice_os.apps import _ALIASES as APP_ALIASES
from voice_os.parse import parse
from voice_os.research import SOURCES
from voice_os.webcatalog import BY_KEY, CATALOG, SITE, search_match, search_target, verify_search_web_site

GOLDEN = Path(__file__).resolve().parent / "fixtures" / "parse-golden.json"
_ALIAS = re.compile(r"[a-z0-9']+(?: [a-z0-9']+)*")
# The sites that were there before the catalog: they keep their names, and a title names them first.
OLDER = {key: site for key, site in sites.SITES.items() if key not in BY_KEY}


def _host(url: str) -> str:
    return urllib.parse.urlparse(url).hostname or ""


class CatalogTests(unittest.TestCase):
    def test_about_one_hundred_and_fifty_sites_each_with_a_fixed_https_address_on_the_allowlist(self):
        self.assertGreaterEqual(len(CATALOG), 150)
        self.assertEqual(len(BY_KEY), len(CATALOG))
        for site in CATALOG:
            with self.subTest(site=site.key):
                self.assertRegex(site.key, r"^[a-z0-9_]+$")
                self.assertNotIn(site.key, OLDER)
                self.assertEqual(urllib.parse.urlparse(site.url).scheme, "https")
                self.assertIn(_host(site.url), sites._HOSTS)
                self.assertTrue(site.label.strip())
                self.assertEqual(site.title_token, site.title_token.strip())
                self.assertGreaterEqual(len(site.title_token), 3)
                self.assertIn(site.kind, {"search", "ai", "developer", "learning", "research", "news", "video",
                                          "shopping", "social", "productivity", "maps"})
                # No banks and no government sites.
                self.assertFalse(_host(site.url).endswith((".gov", ".gov.uk", ".mil")))
                self.assertNotIn("bank", _host(site.url))
                # Every site is opened the way the older ones are: by its key, and by each of its names.
                self.assertEqual(sites.SITES[site.key].url, site.url)
                for alias in site.aliases:
                    self.assertRegex(alias, _ALIAS)
                    self.assertEqual(sites.resolve_site(alias).key, site.key)

    def test_no_name_is_taken_from_an_older_site_an_app_an_agent_or_another_catalog_site(self):
        taken: dict[str, str] = {}
        for key, site in OLDER.items():
            for alias in (key, *site.aliases):
                taken[alias] = f"site {key}"
        for source in SOURCES:
            for alias in source.aliases:
                taken[alias] = f"research {source.key}"
        taken.update({alias: "app" for alias in APP_ALIASES})
        taken.update({alias: "agent" for alias in AGENT_ALIASES})
        seen: dict[str, str] = {}
        for site in CATALOG:
            for alias in site.aliases:
                with self.subTest(alias=alias):
                    self.assertNotIn(alias, taken)
                    self.assertNotIn(alias, seen, f"also {seen.get(alias)}")
                    seen[alias] = site.key

    def test_no_name_is_a_recorded_phrase_and_each_recorded_open_of_one_means_that_site(self):
        recorded = json.loads(GOLDEN.read_text(encoding="utf-8"))
        for site in CATALOG:
            for alias in site.aliases:
                with self.subTest(alias=alias):
                    self.assertNotIn(alias, recorded)
                    for verb in ("open", "go to", "navigate to"):
                        entry = recorded.get(f"{verb} {alias}")
                        if entry is not None:
                            self.assertEqual((entry["name"], entry["target"]), ("open_site", site.key))

    def test_every_search_address_is_https_on_the_allowlist_and_holds_only_the_words(self):
        searchable = [site for site in CATALOG if site.search]
        self.assertGreaterEqual(len(searchable), 40)
        for site in searchable:
            with self.subTest(site=site.key):
                if site.search != SITE:
                    self.assertEqual(site.search.count("{q}"), 1)
                    self.assertTrue(site.search.startswith("https://"))
                    self.assertIn(_host(site.search), sites._HOSTS)
                target = search_target(site.key, "kalman filter tutorial")
                assert target is not None
                url, label, token, _last = target
                self.assertEqual(urllib.parse.urlparse(url).scheme, "https")
                self.assertIn(_host(url), sites._HOSTS)
                self.assertNotIn("{q}", url)
                self.assertEqual(label, f"Search of {site.label} for kalman filter tutorial")
                self.assertTrue(token.strip())
                self.assertIn("kalman", urllib.parse.unquote_plus(url))

    def test_a_title_names_the_specific_site_before_the_general_one(self):
        self.assertEqual(sites.site_from_title("kalman filter - Google Scholar — Mozilla Firefox").key, "google_scholar")
        self.assertEqual(sites.site_from_title("Markets - Yahoo Finance — Mozilla Firefox").key, "yahoo_finance")
        self.assertEqual(sites.site_from_title("Google — Mozilla Firefox").key, "google")
        # The older sites keep their place: a YouTube page is YouTube, not YouTube Music.
        self.assertEqual(sites.site_from_title("Music - YouTube — Mozilla Firefox").key, "youtube")

    def test_a_popular_sites_name_inside_the_pages_own_words_names_no_site(self):
        # Their names are everyday words too: only a part of the title of its own is the site, as sites name
        # themselves, last or first.
        for title in ("How to cook a medium steak — Mozilla Firefox", "Why I moved my notes to Notion — Mozilla Firefox",
                      "Learn npm in ten minutes — Mozilla Firefox", "Google's new phone, reviewed — Mozilla Firefox",
                      "Slack off: a guide to resting — Mozilla Firefox", "CNN anchor interview transcript"):
            with self.subTest(title=title):
                self.assertIsNone(sites.site_from_title(title))
        cases = {
            "Why I left Notion - Medium — Mozilla Firefox": "medium",
            "Notion – The all-in-one workspace — Mozilla Firefox": "notion",
            "Reddit - Dive into anything — Mozilla Firefox": "reddit",
            "Home / X — Mozilla Firefox": "x_twitter",
            "Medium — Mozilla Firefox Private Browsing": "medium",
            # Several parts name sites: the last one is the site, as with "YouTube - Wikipedia".
            "Slack - Wikipedia — Mozilla Firefox": "wikipedia",
            "YouTube - Wikipedia — Mozilla Firefox": "wikipedia",
        }
        for title, key in cases.items():
            with self.subTest(title=title):
                found = sites.site_from_title(title)
                self.assertEqual(found.key if found is not None else None, key)
        # The older and research sites, whose title words were chosen to be their own, are found as before.
        found = sites.site_from_title("The Berkeley Artificial Intelligence Research Blog — Mozilla Firefox")
        self.assertEqual(found.key if found is not None else None, "berkeley_ai")
        found = sites.site_from_title("Untitled document - Google Docs — Mozilla Firefox")
        self.assertEqual(found.key if found is not None else None, "docs")


class PhraseTests(unittest.TestCase):
    def test_a_catalog_site_opens_with_a_verb(self):
        cases = {
            "open reddit": "reddit",
            "go to stack overflow": "stackoverflow",
            "navigate to hacker news": "hacker_news",
            "open the guardian": "guardian",
            "can you open google scholar": "google_scholar",
            "open medium": "medium",
            "switch to slack": "slack",
        }
        for phrase, key in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.target), ("open_site", key))

    def test_a_catalog_name_alone_stays_a_word_and_older_sites_still_open_by_name(self):
        for phrase in ("medium", "slack", "booking", "notion", "um notion", "i want the guardian", "the economist"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).kind, "dictation")
        self.assertEqual((parse("you tube").name, parse("you tube").target), ("open_site", "youtube"))

    def test_search_a_site_for_plain_words(self):
        cases = {
            "search reddit for how to cook rice": ("reddit", "how to cook rice"),
            "search stack overflow for python list sort": ("stackoverflow", "python list sort"),
            "search google scholar for kalman filter": ("google_scholar", "kalman filter"),
            "please search the guardian for climate": ("guardian", "climate"),
            "search amazon for usb c cable": ("amazon", "usb c cable"),
            "search python docs for dataclasses": ("python_docs", "dataclasses"),
        }
        for phrase, (key, query) in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra), ("search_web_site", {"site": key, "query": query}))

    def test_a_site_search_ends_where_the_next_command_begins(self):
        from voice_os.agent import split_steps

        cases = {
            "search reddit for cats and open the first result": ["search reddit for cats", "open the first result"],
            "search amazon for usb cable and scroll down": ["search amazon for usb cable", "scroll down"],
            "search stack overflow for null pointer then open the second result":
                ["search stack overflow for null pointer", "open the second result"],
            # As with the web search, words that still ask are the query.
            "search reddit for how to open a file": ["search reddit for how to open a file"],
        }
        for text, steps in cases.items():
            with self.subTest(text=text):
                self.assertEqual(split_steps(text), steps)

    def test_search_phrases_that_cannot_go_into_an_address_are_refused_or_left_alone(self):
        self.assertEqual(search_match("search reddit for"), "Say what to search Reddit for: search reddit for, then "
                                                             "the words.")
        self.assertEqual(search_match("search facebook for cats"),
                         "I cannot search Facebook by voice. Say open facebook.")
        self.assertEqual(search_match("search reddit for cats & dogs"), "Say only plain words to search Reddit for.")
        self.assertEqual(search_match("search reddit for " + " ".join(["word"] * 11)),
                         "Say at most 10 words to search Reddit for.")
        # Not a catalog site, or no "for": the older meanings stand.
        for phrase in ("search reddit", "search for cats", "search the web for robots", "search you tube for cats",
                       "search deep mind for robot learning", "search wikipedia for kalman", "search lichess for x"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(search_match(phrase))
        self.assertEqual(parse("search deep mind for robot learning").name, "search_research")
        self.assertEqual(parse("search the web for robots").name, "search_web")
        # An approved project is still searched by its name.
        self.assertEqual(parse("search voice os for cancel token").name, "search_approved_files")

    def test_search_and_a_catalog_name_alone_still_searches_the_project_in_view(self):
        from voice_os.runtime import plan

        # Before the catalog these searched the open project's files; many are words a programmer looks for there.
        for word in ("pandas", "numpy", "typescript", "golang", "npm", "crates", "jupyter", "medium", "notion",
                     "reddit", "the verge", "google"):
            with self.subTest(word=word):
                task = plan(f"search {word}", here=lambda: "voice-os")
                assert task is not None and not isinstance(task, str), task
                self.assertEqual([(step.capability, step.arguments) for step in task.steps],
                                 [("search_approved_files", {"project": "voice-os", "query": word})])
        # The older pages keep their "search <page>", and "open" opens a catalog site.
        self.assertEqual((parse("search you tube").name, parse("search you tube").target), ("open_site", "youtube"))
        self.assertEqual((parse("open pandas").name, parse("open pandas").target), ("open_site", "pandas"))

    def test_search_addresses_encode_the_words_and_refuse_anything_else(self):
        self.assertEqual(search_target("reddit", "how to cook rice")[0],
                         "https://www.reddit.com/search/?q=how+to+cook+rice")
        self.assertEqual(search_target("spotify", "lofi beats")[0], "https://open.spotify.com/search/lofi%20beats")
        url, label, token, last = search_target("hacker_news", "rust")
        self.assertEqual(url, "https://duckduckgo.com/?q=site%3Anews.ycombinator.com+rust")
        self.assertEqual((label, token, last), ("Search of Hacker News for rust",
                                                "site:news.ycombinator.com rust at DuckDuckGo",
                                                ("web", "site:news.ycombinator.com rust")))
        self.assertEqual(search_target("duckduckgo", "cats")[2:], ("cats at DuckDuckGo", ("web", "cats")))
        # Where the results page's title is known to show the words, the check needs them, not only the site.
        self.assertEqual(search_target("google", "kalman filter")[2], "kalman filter - Google Search")
        self.assertEqual(search_target("amazon", "usb cable")[2], "Amazon.com : usb cable")
        for key, query in (("reddit", ""), ("reddit", "cats & dogs"), ("reddit", "a/b"), ("reddit", "site:evil.com x"),
                           ("reddit", "https://evil.example"), ("reddit", "Cats"), ("reddit", " ".join(["w"] * 11)),
                           ("facebook", "cats"), ("no_such_site", "cats")):
            with self.subTest(key=key, query=query):
                self.assertIsNone(search_target(key, query))

    def test_the_grammar_phrases_name_catalog_sites(self):
        for phrase in webcatalog.phrases():
            with self.subTest(phrase=phrase):
                verb, _, rest = phrase.partition(" ")
                if verb == "search":
                    self.assertTrue(rest.endswith(" for"))
                    rest = rest[: -len(" for")]
                else:
                    self.assertEqual(verb, "open")
                self.assertIsNotNone(webcatalog.site_named(rest))


class SearchRunTests(unittest.TestCase):
    def _browser(self, shows: dict[str, str]):
        desk = BrowserDesk(["New Tab"])
        opened: list[tuple[str, ...]] = []

        def spawn(argv):
            opened.append(tuple(argv))
            desk._show(shows.get(argv[-1], "Problem loading page"))

        return desk, opened, _actor(desk, screen=BrowserScreen(desk, {}), spawn=spawn)

    def test_a_site_search_opens_its_search_page_in_a_new_tab_and_checks_the_title(self):
        url = "https://www.reddit.com/search/?q=how+to+cook+rice"
        desk, opened, actor = self._browser({url: "reddit.com: search results - how to cook rice"})
        # The YouTube search from before is not in front any more: the next words are not searched there.
        actor.site_mode, actor.site_query = "youtube", "rice"
        self.assertEqual(actor.accept("search reddit for how to cook rice"), "Searching Reddit for how to cook rice.")
        self.assertEqual((actor.site_mode, actor.site_query), ("", ""))
        self.assertEqual(opened, [("firefox", "--new-tab", url)])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("search_web_site", 1, True))
        # Not a DuckDuckGo page: "open the first result" is not pointed at it.
        self.assertNotIn("last_search", actor.runtime.notes)

    def test_a_site_without_its_own_search_is_searched_on_duckduckgo_and_its_results_can_be_picked(self):
        url = "https://duckduckgo.com/?q=site%3Anews.ycombinator.com+rust"
        _desk, opened, actor = self._browser({url: "site:news.ycombinator.com rust at DuckDuckGo"})
        self.assertEqual(actor.accept("search hacker news for rust"), "Searching Hacker News for rust.")
        self.assertEqual(opened, [("firefox", "--new-tab", url)])
        self.assertEqual(actor.runtime.notes["last_search"], ("web", "site:news.ycombinator.com rust"))
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_a_page_that_does_not_show_the_search_is_not_verified(self):
        url = "https://www.reddit.com/search/?q=cats"
        _desk, _opened, actor = self._browser({url: "reddit.com: search results - cats"})
        said = actor.accept("search reddit for cats")
        self.assertEqual(said, "Searching Reddit for cats.")
        actor.desktop.activate(actor.desktop.panel)
        self.assertFalse(verify_search_web_site({"site": "reddit", "query": "cats"}, actor.runtime, said)[0])

    def test_a_robot_check_in_place_of_the_results_is_said_and_never_answered(self):
        url = "https://www.reddit.com/search/?q=cats"
        desk, _opened, actor = self._browser({url: "Verify you are human - Reddit"})
        self.assertEqual(actor.accept("search reddit for cats"), "Reddit shows a robot check, which I do not answer.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual((desk.clicks, desk.keys, desk.typed), ([], [], []))

    def test_opening_a_catalog_site_by_name(self):
        _desk, opened, actor = self._browser({"https://stackoverflow.com/": "Newest Questions - Stack Overflow"})
        self.assertEqual(actor.accept("open stack overflow"), "Stack Overflow is open.")
        self.assertEqual(opened, [("firefox", "--new-tab", "https://stackoverflow.com/")])
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_a_tab_of_a_catalog_site_is_found_by_the_name_said(self):
        # The catalog's title word for pandas is its front page's, "Python Data Analysis"; its docs pages say "pandas".
        desk = BrowserDesk(["Inbox - Gmail", "pandas.DataFrame — pandas 2.2.3 documentation"])
        actor = _actor(desk)
        self.assertEqual(actor.accept("switch to the pandas tab"),
                         "Switched to pandas.DataFrame — pandas 2.2.3 documentation.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        # An older page keeps its own title word.
        desk = BrowserDesk(["Inbox - Gmail", "Kalman filter - Wikipedia"])
        self.assertEqual(_actor(desk).accept("switch to the wikipedia tab"), "Switched to Kalman filter - Wikipedia.")

    def test_a_question_after_a_catalog_site_opens_is_taken_as_anywhere_else(self):
        # A popular site has no follow-ups, so it does not hold the next words: a question still goes to the
        # local model's answer (none is set up here), not "I did not catch that."
        question = "what is a kalman filter"
        elsewhere = self._browser({})[2].accept(question)
        self.assertTrue(elsewhere.startswith("No command does that"), elsewhere)
        _desk, _opened, actor = self._browser({"https://stackoverflow.com/": "Newest Questions - Stack Overflow"})
        self.assertEqual(actor.accept("open stack overflow"), "Stack Overflow is open.")
        self.assertEqual(actor.site_mode, "")
        self.assertEqual(actor.accept(question), elsewhere)

    def test_a_dry_run_opens_nothing(self):
        desk = BrowserDesk(["New Tab"])
        opened: list = []
        actor = _actor(desk, screen=BrowserScreen(desk, {}), spawn=opened.append, dry_run=True)
        self.assertEqual(actor.accept("search reddit for cats"), "I would search Reddit for cats.")
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
