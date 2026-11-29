"""Reading pages, find on page, tabs, selections, GitHub repositories, and steps.

A fake Firefox keeps tabs, an address bar, a find bar and OCR words. Nothing
here reaches the real screen, the browser or the network.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_controls import FakeScreen, PageDesk, _actor, _entries, _fixture_words, _player
from voice_os.agent import split_steps
from voice_os.browse import page_text, repo_from_title, repo_links
from voice_os.pagecontrol import find_results
from voice_os.screen import Word

FIREFOX = " — Mozilla Firefox"
SEARCH_URL = "https://github.com/search?q=classroom+os&type=repositories"
OWN_URL = "https://github.com/ahmaddroobi99/classroomos"
OWN_SEARCH = "https://github.com/search?q=classroom+os+user%3Aahmaddroobi99&type=repositories"
PHONE_SEARCH = "https://github.com/search?q=phone+reachability+verifier+user%3Aahmaddroobi99&type=repositories"
LIST_URL = "https://github.com/ahmaddroobi99?tab=repositories"
REPO_TITLE = "GitHub - ahmaddroobi99/ClassroomOS: A classroom operating system"
README_URL = "https://github.com/ahmaddroobi99/ClassroomOS/blob/HEAD/README.md"
README_TITLE = "ClassroomOS/README.md at main · ahmaddroobi99/ClassroomOS · GitHub"


def word(text, left, top, line, conf=95.0):
    return Word(text, left, top, 8 * len(text), 16, conf, line)


def sentence(text, top, line, left=200):
    words = []
    for token in text.split():
        words.append(word(token, left, top, line))
        left += 8 * len(token) + 8
    return words


class BrowserDesk(PageDesk):
    """Firefox with named tabs, an address bar that loads known pages, and a find bar."""

    def __init__(self, tabs):
        super().__init__()
        self.tabs_titles = list(tabs)
        self.tab = 0
        self.pages = {
            SEARCH_URL: "Repository search results · GitHub",
            OWN_SEARCH: "Repository search results · GitHub",
            PHONE_SEARCH: "Repository search results · GitHub",
            LIST_URL: "ahmaddroobi99 (Ahmad Droobi) / Repositories · GitHub",
        }
        self.pasted: list[str] = []
        self.typed: list[str] = []
        self.address = False
        self.loading = ""
        self.find_open = False
        self.find_works = True
        self.query = ""
        self.selected = ""
        self.clipboard = "saved clipboard"
        # The front page's address, the address of the page a click opens, what the address bar holds while it has
        # focus, and what a page field took instead.
        self.url = ""
        self.click_urls: dict[str, str] = {}
        self.bar = ""
        self.field: list[str] = []
        # A page or web app that takes Ctrl+L itself: focus stays in its text field.
        self.swallow_ctrl_l = False
        self.lose_focus_on = ""
        # Reads of the bare "Mozilla Firefox" title a page load shows first.
        self.loading_reads = 0
        self.blank = 0
        self._set_title(self.tabs_titles[0] + FIREFOX)

    def title(self, wid):
        if wid == self.wid and self.blank > 0:
            self.blank -= 1
            return "Mozilla Firefox"
        return super().title(wid)

    def _show(self, title):
        self.tabs_titles[self.tab] = title
        self._set_title(title + FIREFOX)

    def key(self, combo):
        self.keys.append(combo)
        if combo == self.lose_focus_on:
            self.activate(self.panel)
        if combo == "ctrl+Page_Down":
            self.tab = (self.tab + 1) % len(self.tabs_titles)
            self._set_title(self.tabs_titles[self.tab] + FIREFOX)
        elif combo == "ctrl+f":
            self.find_open = self.find_works
        elif combo == "Escape":
            self.find_open = False
            self.address = False
            self.bar = ""
        elif combo == "ctrl+Insert" and self.address:
            if self.bar:
                self.clipboard = self.bar
        elif combo == "ctrl+Insert" and self.selected:
            self.clipboard = self.selected
        elif combo == "ctrl+l" and not self.swallow_ctrl_l:
            if not self.address:
                self.bar = self.url
            self.address = True
        elif combo == "Return" and self.address and self.loading:
            self.address = False
            self.bar = ""
            self.url = self.loading
            self._show(self.pages.get(self.loading, "Page not found · GitHub"))
            self.loading = ""
            self.blank = self.loading_reads
        elif combo == "Return" and not self.address and self.field:
            self.field.append("<posted>")

    def paste_text(self, text, *, guard=None):
        if guard is not None and not guard():
            return False
        self.pasted.append(text)
        if self.address:
            self.loading = text
            self.bar = text
        else:
            self.field.append(text)
        return True

    def save_clipboard(self):
        return ("text", self.clipboard.encode())

    def restore_clipboard(self, saved):
        self.clipboard = saved[1].decode()

    def type_text(self, text):
        self.typed.append(text)
        if self.find_open:
            self.query = text

    def clipboard_text(self):
        return self.clipboard

    def set_clipboard_text(self, text):
        self.clipboard = text

    def click_word(self, wid, word):
        self.clicks.append(word.text)
        if word.text in self.click_urls:
            self.url = self.click_urls[word.text]
        if word.text in self.click_titles:
            self._show(self.click_titles[word.text])


class BrowserScreen(FakeScreen):
    """OCR of the front tab's page words, and of the find bar strip when it is open."""

    def __init__(self, desk, pages):
        super().__init__([])
        self.desk = desk
        self.page_words = pages

    def words(self, wid):
        self.reads += 1
        return list(self.page_words.get(self.desk.tabs_titles[self.desk.tab], []))

    def bottom_text(self, wid):
        if not self.desk.find_open:
            return ""
        seen = " ".join(item.text for item in self.words(wid)).casefold()
        bar = "} Highlight All Match Case Match Diacritics Whole Words"
        if not self.desk.query:
            return bar + " x"
        found = seen.count(self.desk.query.casefold())
        return bar + (f" {min(found, 1)} of {found} match{'es' if found > 1 else ''}" if found else " Phrase not found") + " x"


NOTES = (
    [word("github.com/notes", 300, 40, (1, 1, 1))]
    + sentence("Installation", 200, (2, 1, 1))
    + sentence("Run the installer once.", 240, (3, 1, 1))
    + [word("x7#", 500, 240, (3, 1, 1), conf=12.0)]
)
RESULTS = (
    sentence("Filter by", 200, (2, 1, 1))
    + [word("someone/classroom-tools", 300, 300, (3, 1, 1))]
    + sentence("Tools for teachers", 330, (3, 1, 2))
    + [word("ahmaddroobi99/ClassroomOS", 300, 420, (4, 1, 1))]
    + sentence("A classroom operating system", 450, (4, 1, 2))
)


def _browser(tabs, pages=None, **kwargs):
    desk = BrowserDesk(tabs)
    screen = BrowserScreen(desk, pages or {})
    return desk, screen, _actor(desk, screen=screen, **kwargs)


class ReadTests(unittest.TestCase):
    def test_read_page_skips_the_toolbar_and_unsure_words(self):
        self.assertEqual(page_text(NOTES), "Installation\n\nRun the installer once.")
        desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES})
        said = actor.accept("read this page")
        self.assertEqual(said, "Install notes. Installation Run the installer once.")
        entry = _entries(actor.runtime.audit)[-1]
        self.assertTrue(entry["verified"])
        # The page text is spoken, never written to the log.
        self.assertEqual(entry["outcome"], f"Read {len(said)} characters aloud.")
        self.assertEqual(desk.keys, [])

    def test_read_page_without_firefox_or_text(self):
        actor = _actor(screen=FakeScreen([]))
        self.assertEqual(actor.accept("read this page"), "Firefox is not open.")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
        _desk, _screen, actor = _browser(["Blank"])
        self.assertEqual(actor.accept("read this page"), "I could not read any text on this page.")

    def test_read_selection_copies_from_firefox_and_restores_the_clipboard(self):
        desk, _screen, actor = _browser(["Kalman filter - Wikipedia"])
        desk.selected = "Kalman filters\n  estimate state."
        self.assertEqual(actor.accept("read the selection"), "Kalman filters estimate state.")
        entry = _entries(actor.runtime.audit)[-1]
        self.assertTrue(entry["verified"])
        self.assertNotIn("Kalman", entry["outcome"])
        self.assertEqual(desk.clipboard, "saved clipboard")
        desk.selected = ""
        self.assertEqual(actor.accept("read the selection"), "Nothing is selected in Firefox.")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
        self.assertEqual(desk.clipboard, "saved clipboard")
        self.assertEqual(desk.keys, ["ctrl+Insert", "ctrl+Insert"])


class FindTests(unittest.TestCase):
    def test_find_types_only_into_a_find_bar_seen_on_screen(self):
        desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES})
        # Synthetic speech added "the"; the article only narrows the search, so it is dropped.
        self.assertEqual(actor.accept("find the installation on the page"), "Found installation.")
        self.assertEqual(desk.keys, ["ctrl+f", "Escape"])
        self.assertEqual(desk.typed, ["installation"])
        entry = _entries(actor.runtime.audit)[-1]
        self.assertTrue(entry["verified"])
        self.assertEqual(entry["evidence"], "1 of 1 match")
        desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES + sentence("Installation again", 600, (5, 1, 1))})
        self.assertEqual(actor.accept("find installation on the page"), "Found installation, the first of 2 matches.")

    def test_missing_text_is_said_and_not_verified(self):
        _desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES})
        self.assertEqual(actor.accept("find pricing on the page"), "pricing is not on this page.")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])

    def test_no_find_bar_means_nothing_is_typed(self):
        desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES})
        desk.find_works = False
        self.assertEqual(actor.accept("scroll to the installation section"), "The find bar did not open, so I typed nothing.")
        self.assertEqual(desk.typed, [])
        # A bar that opened but could not be read is closed, so later keys reach the page.
        self.assertEqual(desk.keys, ["ctrl+f", "Escape"])


class TabTests(unittest.TestCase):
    def test_return_to_a_site_finds_its_tab_by_title(self):
        desk, _screen, actor = _browser(["robotics - YouTube", "ahmaddroobi99/voice-os · GitHub"])
        self.assertEqual(actor.accept("return to git hub"), "Switched to ahmaddroobi99/voice-os · GitHub.")
        self.assertEqual(desk.keys, ["ctrl+Page_Down"])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])
        self.assertEqual(actor.accept("go back to git hub"), "Already on ahmaddroobi99/voice-os · GitHub.")

    def test_a_missing_tab_stops_after_one_full_turn(self):
        desk, _screen, actor = _browser(["robotics - YouTube", "Inbox - Gmail", "Notes"])
        self.assertEqual(actor.accept("switch to the wikipedia tab"), "I did not find a Wikipedia tab.")
        self.assertEqual(desk.keys.count("ctrl+Page_Down"), 3)
        self.assertEqual(desk.tab, 0)
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])


class RepositoryTests(unittest.TestCase):
    def test_title_and_link_helpers(self):
        self.assertEqual(repo_from_title(REPO_TITLE + FIREFOX), ("ahmaddroobi99", "ClassroomOS"))
        self.assertEqual(repo_from_title(README_TITLE + FIREFOX), ("ahmaddroobi99", "ClassroomOS"))
        self.assertEqual(repo_from_title("ahmaddroobi99/voice-os"), ("ahmaddroobi99", "voice-os"))
        # A repository without a description, as GitHub titled OceanOS on 2026-10-30.
        self.assertEqual(repo_from_title("GitHub - ahmaddroobi99/OceanOS · GitHub" + FIREFOX), ("ahmaddroobi99", "OceanOS"))
        self.assertIsNone(repo_from_title("Page not found · GitHub · GitHub" + FIREFOX))
        self.assertIsNone(repo_from_title("Repository search results · GitHub" + FIREFOX))
        found = [(owner, repo) for owner, repo, _word in repo_links(RESULTS + [word("docs/README.md", 300, 600, (5, 1, 1))])]
        self.assertEqual(found, [("someone", "classroom-tools"), ("ahmaddroobi99", "ClassroomOS")])

    def test_find_the_repository_searches_all_of_github_and_opens_the_named_one(self):
        desk, _screen, actor = _browser(["GitHub"], {"Repository search results · GitHub": RESULTS})
        desk.click_titles["ahmaddroobi99/ClassroomOS"] = REPO_TITLE
        # Live on 2026-10-30 the loading title "Mozilla Firefox" was taken as the result.
        desk.loading_reads = 3
        self.assertEqual(actor.accept("find the classroom os repository"), "Opened ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.pasted, [SEARCH_URL])
        self.assertEqual(desk.keys, ["ctrl+l", "ctrl+l", "ctrl+Insert", "Return"])
        self.assertEqual(desk.clicks, ["ahmaddroobi99/ClassroomOS"])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])

    def test_no_matching_repository_means_no_click(self):
        desk, _screen, actor = _browser(["GitHub"], {"Repository search results · GitHub": RESULTS[:3]})
        said = actor.accept("find the classroom os repository")
        self.assertEqual(said, "I did not see a repository named classroom os on this page.")
        self.assertEqual(desk.clicks, [])
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])

    def test_nothing_is_pasted_after_focus_leaves_firefox(self):
        desk, _screen, actor = _browser(["GitHub"], {"Repository search results · GitHub": RESULTS})
        desk.lose_focus_on = "ctrl+l"
        self.assertEqual(actor.accept("find the classroom os repository"), "Firefox lost focus, so I did not search.")
        self.assertEqual(desk.pasted, [])
        self.assertNotIn("Return", desk.keys)

    def test_enter_is_not_pressed_when_ctrl_l_stays_in_a_page_field(self):
        """s2-navigate-enter-without-address-bar-proof: a page that takes Ctrl+L keeps focus in its text field; the
        paste lands there, and Enter, which could post it, is not pressed."""
        desk, _screen, actor = _browser([REPO_TITLE])
        desk.pages[README_URL] = README_TITLE
        desk.swallow_ctrl_l = True
        said = actor.accept("open its read me")
        self.assertEqual(said, "The address bar did not take the address, so I did not press Enter to open it. "
                               "Check the page for pasted text.")
        self.assertEqual(desk.field, [README_URL])
        self.assertNotIn("Return", desk.keys)
        self.assertEqual(desk.clipboard, "saved clipboard")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])

    def test_open_its_readme_needs_a_repository_page(self):
        desk, _screen, actor = _browser([REPO_TITLE])
        desk.pages[README_URL] = README_TITLE
        self.assertEqual(actor.accept("open its read me"), "Opened the README of ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.pasted, [README_URL])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])
        desk, _screen, actor = _browser(["robotics - YouTube"])
        self.assertEqual(actor.accept("open its read me"), "Open a GitHub repository first.")
        self.assertEqual(desk.pasted, [])

    def test_second_result_on_github_is_the_second_repository(self):
        desk, _screen, actor = _browser(["Repository search results · GitHub"], {"Repository search results · GitHub": RESULTS})
        desk.click_titles["ahmaddroobi99/ClassroomOS"] = REPO_TITLE
        self.assertEqual(actor.accept("open the second result"), "Opened ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.clicks, ["ahmaddroobi99/ClassroomOS"])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])
        desk, _screen, actor = _browser(["Repository search results · GitHub"], {"Repository search results · GitHub": RESULTS})
        self.assertEqual(actor.accept("open the fifth result"), "I can see 2 repositories. Say a number up to 2.")
        self.assertEqual(desk.clicks, [])


class OwnRepositoryTests(unittest.TestCase):
    """"My repository" means config/github-owner.txt: its address first, then that account's search."""

    def test_my_repository_opens_its_address_directly(self):
        desk, _screen, actor = _browser(["GitHub"])
        desk.pages[OWN_URL] = REPO_TITLE
        self.assertEqual(actor.accept("open my classroom os repository"), "Opened ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.pasted, [OWN_URL])
        self.assertEqual(desk.clicks, [])
        entry = _entries(actor.runtime.audit)[-1]
        self.assertTrue(entry["verified"])
        self.assertEqual(entry["capability"], "open_own_repository")
        self.assertEqual(actor.accept("find my classroom os repository"), "Already on ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.pasted, [OWN_URL])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])

    def test_a_name_with_hyphens_is_found_by_searching_only_that_account(self):
        results = [word("someone/phone-reachability-verifier", 300, 300, (3, 1, 1)),
                   word("ahmaddroobi99/phone-reachability-verifier", 300, 420, (4, 1, 1))]
        desk, _screen, actor = _browser(["GitHub"], {"Repository search results · GitHub": results})
        desk.loading_reads = 2
        desk.click_titles["ahmaddroobi99/phone-reachability-verifier"] = "GitHub - ahmaddroobi99/phone-reachability-verifier: Checks"
        said = actor.accept("open my phone reachability verifier repository")
        self.assertEqual(said, "Opened ahmaddroobi99/phone-reachability-verifier.")
        self.assertEqual(desk.pasted, ["https://github.com/ahmaddroobi99/phonereachabilityverifier", PHONE_SEARCH])
        self.assertEqual(desk.clicks, ["ahmaddroobi99/phone-reachability-verifier"])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])

    def test_a_bent_name_that_sounds_like_an_approved_project_opens_that_repository(self):
        from voice_os.files import load_library

        base = Path(tempfile.mkdtemp())
        (base / "ClassroomOS").mkdir()
        roots = base / "roots.txt"
        roots.write_text(f"classroomos\t{base / 'ClassroomOS'}\n", encoding="utf-8")
        desk, _screen, actor = _browser(["GitHub"], files=load_library(roots))
        desk.pages["https://github.com/ahmaddroobi99/ClassroomOS"] = REPO_TITLE
        # Synthetic speech heard "find my classroom os repository" this way on 2026-10-31.
        said = actor.accept("find my close resume o s repository")
        self.assertEqual(said, "Opened ahmaddroobi99/ClassroomOS.")
        self.assertEqual(desk.pasted, ["https://github.com/ahmaddroobi99/closeresumeos", "https://github.com/ahmaddroobi99/ClassroomOS"])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])

    def test_a_missing_repository_is_said_plainly(self):
        desk, _screen, actor = _browser(["GitHub"], {"Repository search results · GitHub": RESULTS[:3]})
        said = actor.accept("open my classroom os repository")
        self.assertEqual(
            said, "I did not find a repository named classroom os under ahmaddroobi99. If it is private, sign in to GitHub in this Firefox."
        )
        self.assertEqual(desk.pasted, [OWN_URL, OWN_SEARCH])
        self.assertEqual(desk.clicks, [])
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])

    def test_my_repositories_and_a_missing_account_setting(self):
        desk, _screen, actor = _browser(["GitHub"])
        self.assertEqual(actor.accept("my repositories"), "Opened the repositories of ahmaddroobi99.")
        self.assertEqual(desk.pasted, [LIST_URL])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])
        import voice_os.browse as browse

        self.addCleanup(setattr, browse, "OWNER_FILE", browse.OWNER_FILE)
        browse.OWNER_FILE = Path(tempfile.mkdtemp()) / "missing.txt"
        desk, _screen, actor = _browser(["GitHub"])
        self.assertEqual(actor.accept("open my classroom os repository"), "Put your GitHub account name in config/github-owner.txt first.")
        self.assertEqual(desk.pasted, [])


class StepTests(unittest.TestCase):
    def test_one_breath_splits_only_into_whole_commands(self):
        self.assertEqual(
            split_steps("open firefox navigate to git hub find my classroom os repository and open its read me"),
            ["open firefox", "navigate to git hub", "find my classroom os repository", "open its read me"],
        )
        self.assertEqual(
            split_steps("open you tube search for robotics open the second result pause the video return to git hub"),
            ["open you tube", "search for robotics", "open the second result", "pause the video", "return to git hub"],
        )
        self.assertEqual(split_steps("open firefox then open you tube"), ["open firefox", "open you tube"])
        self.assertEqual(split_steps("open git hub and find my classroom os repository"), ["open git hub", "find my classroom os repository"])
        # Live on 2026-10-30 this whole phrase was taken as one file search.
        self.assertEqual(
            split_steps("find the phone reachability verifier repository and open its read me"),
            ["find the phone reachability verifier repository", "open its read me"],
        )
        # A search keeps its words, and one command or plain speech is never split.
        for text in (
            "search you tube for how to open a file",
            "search for how to pause the video",
            "search for cats and open the door",
            "download the app and open git",
            "find tom and jerry on the page",
            "open firefox",
            "i want to open the window and read a book",
        ):
            self.assertEqual(split_steps(text), [text])

    def test_clicks_and_copies_are_steps_but_labels_with_and_stay_whole(self):
        self.assertEqual(split_steps("open you tube and click subscribe"), ["open you tube", "click subscribe"])
        self.assertEqual(split_steps("search you tube for cats and click the first video"),
                         ["search you tube for cats", "click the first video"])
        self.assertEqual(split_steps("click save and open firefox"), ["click save", "open firefox"])
        for text in ("click save and close", "click terms and conditions", "search the web for press release",
                     "search the web for go back"):
            with self.subTest(text=text):
                self.assertEqual(split_steps(text), [text])

    def _github_run(self, results, found=True):
        desk, screen, actor = _browser(["New Tab"], {"Repository search results · GitHub": results})
        desk.click_titles["ahmaddroobi99/ClassroomOS"] = REPO_TITLE
        desk.pages[README_URL] = README_TITLE
        if found:
            desk.pages[OWN_URL] = REPO_TITLE

        def spawn(argv):
            # "firefox --new-tab https://github.com" opens GitHub in the same window.
            desk._show("GitHub")

        actor.spawn = spawn
        actor.runtime.spawn = spawn
        return desk, actor

    def test_the_github_example_runs_every_step_and_checks_each(self):
        desk, actor = self._github_run(RESULTS)
        said = actor.accept("open firefox navigate to git hub find my classroom os repository and open its read me")
        self.assertEqual(
            said,
            "Done, 4 steps. Firefox is open. GitHub is open. Opened ahmaddroobi99/ClassroomOS. "
            "Opened the README of ahmaddroobi99/ClassroomOS.",
        )
        entries = _entries(actor.runtime.audit)
        self.assertEqual(
            [entry["capability"] for entry in entries],
            ["launch_application", "open_site", "open_own_repository", "open_readme"],
        )
        self.assertTrue(all(entry["verified"] for entry in entries))
        self.assertEqual(desk.pasted, [OWN_URL, README_URL])
        self.assertEqual(actor.mode_line(), "Navigation mode on GitHub.")

    def test_a_failed_step_stops_the_rest(self):
        desk, actor = self._github_run(RESULTS[:3], found=False)
        said = actor.accept("open firefox navigate to git hub find my classroom os repository and open its read me")
        self.assertEqual(
            said,
            "Step 3, find my classroom os repository: I did not find a repository named classroom os under ahmaddroobi99. "
            "If it is private, sign in to GitHub in this Firefox. I did not run: open its read me. "
            "Once that is fixed, say resume the task to try again from step 3.",
        )
        self.assertEqual(desk.pasted, [OWN_URL, OWN_SEARCH])
        self.assertEqual(actor.heard, "open firefox navigate to git hub find my classroom os repository and open its read me")

    def test_stop_during_a_step_ends_the_run(self):
        desk, actor = self._github_run(RESULTS)
        original = desk.click_word

        def click_then_stop(wid, found):
            original(wid, found)
            actor.cancel.cancel()

        desk.click_word = click_then_stop
        said = actor.accept("navigate to git hub and find the classroom os repository and open its read me")
        # The click was made before Stop was seen: the step may have acted (honest-outcomes, N-tasks-1).
        self.assertEqual(said, "Stopped during step 2 of 3. It may have taken effect.")
        self.assertEqual(desk.pasted, [SEARCH_URL])

    def test_result_then_pause_on_youtube(self):
        desk = PageDesk()
        second = find_results(_fixture_words())[1]
        desk.click_titles[second.target.text] = f"{second.title} - YouTube — Mozilla Firefox"
        media, bus = _player(status="Playing")
        actor = _actor(desk, screen=FakeScreen(_fixture_words()), media=media)
        said = actor.accept("open the second result and pause the video")
        self.assertTrue(said.startswith("Done, 2 steps. Playing A Beautiful Mind - Bar Scene"), said)
        self.assertEqual(bus.status, "Paused")
        self.assertTrue(all(entry["verified"] for entry in _entries(actor.runtime.audit)))


class HearingTests(unittest.TestCase):
    class Ears:
        def __init__(self, commands, free):
            self.commands = commands
            self.free = free
            self.passes: list[str] = []

        def transcribe(self, audio, grammar=None):
            self.passes.append("free" if grammar is None else "commands")
            return self.free if grammar is None else self.commands

    def test_free_speech_wins_only_when_it_reads_as_commands(self):
        from voice_os.panel import decode_hold

        ears = self.Ears("[unk]", "open firefox navigate to git hub and open its read me")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "open firefox navigate to git hub and open its read me")
        self.assertEqual(ears.passes, ["commands", "free"])
        ears = self.Ears("open [unk]", "find my classroom os repository")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "find my classroom os repository")
        ears = self.Ears("[unk]", "the weather is nice today")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "[unk]")
        ears = self.Ears("scroll down", "scroll down town")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "scroll down")
        self.assertEqual(ears.passes, ["commands"])


if __name__ == "__main__":
    unittest.main()
