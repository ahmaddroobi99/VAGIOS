"""Page, media, volume, YouTube results, system status, and refusals.

Fakes stand in for gdbus, wpctl, xdotool, OCR and /proc. Nothing here reaches
the real session bus, the speakers, the screen or the browser.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.test_m1 import Desk
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.controls import control_phrases, spoken_number
from voice_os.desktop import Window
from voice_os.media import Media, Volume, metadata_title
from voice_os.pagecontrol import find_results, page_name, resembles, target_browser
from voice_os.parse import command_grammar, is_page_command, page_grammar, parse
from voice_os.ptt import Actor
from voice_os.screen import Word, read_tsv
from voice_os.sysinfo import Disk, SystemInfo, memory_line, top_programs

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
GB = 1024**3
TRAILER = "A Beautiful Mind (2001) Official Trailer - Russell Crowe Movie HD"


class FakeBus:
    """gdbus as Firefox's MPRIS player answers it. Output format taken from a real gdbus run."""

    NAME = "org.mpris.MediaPlayer2.firefox.instance_1_99"

    def __init__(self, status="Playing", present=True, can_seek=True, report_position=True):
        self.status = status
        self.present = present
        self.can_seek = can_seek
        self.report_position = report_position
        self.titles = [TRAILER, "John Nash's Equilibrium - A Beautiful Mind"]
        self.index = 0
        self.position = 30_000_000
        self.calls: list[str] = []

    def __call__(self, argv):
        if "org.freedesktop.DBus.ListNames" in argv:
            names = ["org.freedesktop.DBus", ":1.5"] + ([self.NAME] if self.present else [])
            return "([" + ", ".join(f"'{name}'" for name in names) + "],)\n"
        if "org.freedesktop.DBus.Properties.Get" in argv:
            prop = argv[-1]
            if prop == "PlaybackStatus":
                return f"(<'{self.status}'>,)\n"
            if prop == "Metadata":
                title = self.titles[self.index]
                quoted = f'"{title}"' if "'" in title else f"'{title}'"
                return f"(<{{'xesam:title': <{quoted}>, 'xesam:artist': <['Rotten Tomatoes']>}}>,)\n"
            if prop == "Position":
                return f"(<int64 {self.position}>,)\n" if self.report_position else "(<int64>,)\n"
            if prop == "CanSeek":
                return f"(<{'true' if self.can_seek else 'false'}>,)\n"
            return "(<true>,)\n"
        method = argv[argv.index("--method") + 1].rsplit(".", 1)[-1]
        self.calls.append(method)
        if method == "Pause":
            self.status = "Paused"
        elif method == "Play":
            self.status = "Playing"
        elif method == "Next":
            self.index = (self.index + 1) % len(self.titles)
            self.position = 0
        elif method == "Seek":
            self.position = max(0, self.position + int(argv[-1].split()[-1]))
        return "()\n"


class FakeMixer:
    """wpctl on the default sink."""

    def __init__(self, level=1.5, muted=False):
        self.level = level
        self.muted = muted
        self.sets: list[str] = []

    def __call__(self, argv):
        if argv[1] == "get-volume":
            return f"Volume: {self.level:.2f}" + (" [MUTED]" if self.muted else "") + "\n"
        if argv[1] == "set-volume":
            self.sets.append(argv[-1])
            self.level = float(argv[-1])
            return ""
        if argv[1] == "set-mute":
            self.muted = argv[-1] == "1"
            return ""
        return None


def _player(**kwargs):
    bus = FakeBus(**kwargs)
    return Media(run=bus, sleep=lambda _seconds: None), bus


def _actor(desk=None, **kwargs):
    folder = tempfile.mkdtemp()
    return Actor(desk or Desk(), CancelToken(), audit=AuditLog(Path(folder) / "audit.jsonl"), **{"effects": memory_log(), **kwargs})


class ParseTests(unittest.TestCase):
    def test_controls_with_lead_in_and_tail_words(self):
        cases = {
            "scroll down": ("page_control", {"action": "down"}),
            "can you scroll down please": ("page_control", {"action": "down"}),
            "oh go back": ("page_control", {"action": "back"}),
            "close this tap": ("page_control", {"action": "close_tab"}),
            "open a new tab": ("page_control", {"action": "new_tab"}),
            "go to the top": ("page_control", {"action": "top"}),
            "pause the video": ("media_control", {"action": "pause"}),
            "stop the video": ("media_control", {"action": "pause"}),
            "un pause": ("media_control", {"action": "play"}),
            "next video": ("media_control", {"action": "next"}),
            "what is playing": ("media_status", {}),
            "skip ahead to minutes": ("media_seek", {"seconds": "120"}),
            "fast forward two minutes": ("media_seek", {"seconds": "120"}),
            "go back thirty seconds": ("media_seek", {"seconds": "-30"}),
            "rewind": ("media_seek", {"seconds": "-10"}),
            "skip ahead": ("media_seek", {"seconds": "10"}),
            "volume to thirty percent": ("set_volume", {"change": "30"}),
            "set the volume to one hundred and fifty percent": ("set_volume", {"change": "150"}),
            "turn it up": ("set_volume", {"change": "up"}),
            "un mute": ("set_volume", {"change": "unmute"}),
            "mute everything": ("set_volume", {"change": "mute"}),
            "what is the volume": ("volume_status", {}),
            "play the second video": ("pick_result", {"index": "2"}),
            "the third one": ("pick_result", {"index": "3"}),
            "play video number four": ("pick_result", {"index": "4"}),
            "play the last one": ("pick_result", {"index": "last"}),
            "read the results": ("list_results", {}),
            "what is using all my memory": ("system_status", {"topic": "memory"}),
            "how much disk space do i her": ("system_status", {"topic": "disk"}),
        }
        for heard, (name, extra) in cases.items():
            with self.subTest(heard=heard):
                command = parse(heard)
                self.assertEqual((command.kind, command.name, command.extra), ("action", name, extra))

    def test_go_back_alone_is_the_page_and_go_back_with_time_is_the_video(self):
        self.assertEqual(parse("go back").name, "page_control")
        self.assertEqual(parse("go back ten seconds").name, "media_seek")
        self.assertEqual(parse("go forward").name, "page_control")
        self.assertEqual(parse("go forward ten seconds").extra, {"seconds": "10"})

    def test_refusals_are_spoken_not_run(self):
        self.assertEqual(parse("run sudo apt upgrade").kind, "refuse")
        self.assertIn("system commands", parse("run sudo apt upgrade").text)
        self.assertIn("delete files", parse("delete everything in downloads").text)
        self.assertIn("delete files", parse("delete the screenshot i just took").text)
        self.assertIn("shut down", parse("shut down the computer").text)
        self.assertIn("150 percent", parse("volume to two hundred percent").text)
        self.assertIn("three hours", parse("skip ahead four hundred minutes").text)
        # Writing and page words are not refused.
        self.assertEqual(parse("delete that").name, "scratch")
        self.assertNotEqual(parse("restart the video").kind, "refuse")
        self.assertNotEqual(parse("how to format a usb").kind, "refuse")

    def test_topics_and_dictation_stay_free(self):
        for heard in ("john nash movie", "memory", "first man trailer review", "volume", "back pain"):
            with self.subTest(heard=heard):
                self.assertNotIn(parse(heard).name, {"media_control", "set_volume", "system_status", "page_control"})

    def test_spoken_numbers(self):
        self.assertEqual(spoken_number("thirty"), 30)
        self.assertEqual(spoken_number("forty five"), 45)
        self.assertEqual(spoken_number("one hundred and fifty"), 150)
        self.assertEqual(spoken_number("a hundred"), 100)
        self.assertEqual(spoken_number("a"), 1)
        self.assertEqual(spoken_number("to"), 2)
        self.assertEqual(spoken_number("30"), 30)
        self.assertIsNone(spoken_number("loud"))

    def test_grammar_holds_the_controls_and_only_speakable_words(self):
        grammar = json.loads(command_grammar())
        for phrase in ("scroll down", "pause the video", "volume to thirty percent", "play the second video", "un mute"):
            self.assertIn(phrase, grammar)
        self.assertNotIn("unmute", grammar)
        self.assertFalse(any("sudo" in phrase.split() for phrase in grammar))
        self.assertTrue(set(control_phrases()) <= set(grammar))
        self.assertEqual(json.loads(page_grammar())[-1], "[unk]")

    def test_only_a_whole_control_phrase_counts(self):
        self.assertTrue(is_page_command("pause"))
        self.assertTrue(is_page_command("Scroll Down"))
        self.assertFalse(is_page_command("pause the videos"))
        self.assertFalse(is_page_command("scratch download"))
        self.assertFalse(is_page_command("[unk] pause"))
        self.assertFalse(is_page_command(""))

    def test_a_page_can_still_open_another_page(self):
        # On 2026-10-30 the page pass forced "open you tube" onto "open new tab"
        # until the open phrases joined the page grammar.
        page = json.loads(page_grammar())
        self.assertIn("open you tube", page)
        self.assertIn("open firefox", page)
        self.assertTrue(is_page_command("open you tube"))
        for heard in ("open you to", "open you too"):
            with self.subTest(heard=heard):
                self.assertEqual((parse(heard).name, parse(heard).target), ("open_site", "youtube"))


class FollowUpTests(unittest.TestCase):
    def _spawning(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            url = argv[-1]
            if "search_query=" in url:
                title = url.split("search_query=", 1)[1].replace("+", " ") + " - YouTube"
            elif "maps.google.com/maps?q=" in url:
                title = url.split("q=", 1)[1].replace("+", " ") + " - Google Maps"
            elif "maps.google.com" in url:
                title = "Google Maps"
            else:
                title = "YouTube — Mozilla Firefox"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)

        return desk, spawned, spawn

    def test_controls_on_youtube_and_maps_are_not_searches(self):
        desk, spawned, spawn = self._spawning()
        actor = _actor(desk, spawn=spawn)
        self.assertEqual(actor.accept("open you tube"), "YouTube is open.")
        before = len(spawned)
        self.assertEqual(actor.accept("pause the video"), "Media control is not connected.")
        self.assertEqual(actor.accept("volume to thirty percent"), "Volume control is not connected.")
        self.assertEqual(actor.accept("run sudo apt upgrade"), "I will not run system commands. Voice OS has no shell.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("how to format a usb"), "Searching YouTube videos for how to format a usb.")
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        before = len(spawned)
        said = actor.accept("what is using my memory")
        self.assertEqual(said, "System status is not connected.")
        self.assertEqual(len(spawned), before)


class MediaTests(unittest.TestCase):
    def test_metadata_title_reads_both_quote_styles(self):
        self.assertEqual(metadata_title("(<{'xesam:title': <'Cats'>}>,)"), "Cats")
        self.assertEqual(metadata_title("(<{'xesam:title': <\"Nash's game\">}>,)"), "Nash's game")
        self.assertEqual(metadata_title("(<{'xesam:artist': <['x']>}>,)"), "")

    def test_pause_play_next_and_status_are_verified_on_the_bus(self):
        media, bus = _player()
        actor = _actor(media=media)
        self.assertEqual(actor.accept("what is playing"), f"Playing {TRAILER}.")
        self.assertEqual(actor.accept("pause the video"), f"Paused {TRAILER}.")
        self.assertEqual(bus.status, "Paused")
        self.assertEqual(actor.accept("pause the video"), f"Already paused: {TRAILER}.")
        self.assertEqual(actor.accept("play the video"), f"Playing {TRAILER}.")
        self.assertEqual(actor.accept("next video"), "Playing John Nash's Equilibrium - A Beautiful Mind.")
        self.assertEqual(bus.calls, ["Pause", "Play", "Next"])
        log = actor.runtime.audit
        self.assertTrue(all(entry["verified"] for entry in _entries(log)))

    def test_pause_means_the_video_only_while_one_plays(self):
        media, bus = _player()
        actor = _actor(media=media)
        self.assertEqual(actor.accept("pause"), f"Paused {TRAILER}.")
        self.assertFalse(actor.paused)
        self.assertEqual(actor.accept("resume"), f"Playing {TRAILER}.")
        quiet, _bus = _player(present=False)
        listening = _actor(media=quiet)
        self.assertEqual(listening.accept("pause"), "Paused. Say Layla, resume to go on.")
        self.assertTrue(listening.paused)
        self.assertEqual(listening.accept("resume"), "Listening resumed.")
        self.assertEqual(_actor().accept("pause"), "Paused. Say Layla, resume to go on.")

    def test_nothing_playing_is_said_and_logged_as_not_verified(self):
        media, _bus = _player(present=False)
        actor = _actor(media=media)
        self.assertEqual(actor.accept("pause the video"), "Nothing is playing in the browser.")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])

    def test_seek_moves_the_position_and_reports_honestly(self):
        media, bus = _player()
        actor = _actor(media=media)
        self.assertEqual(actor.accept("skip ahead two minutes"), "Skipped ahead 2 minutes.")
        self.assertEqual(bus.position, 150_000_000)
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])
        self.assertEqual(actor.accept("go back ten seconds"), "Skipped back 10 seconds.")
        self.assertEqual(bus.position, 140_000_000)
        stuck, _bus = _player(can_seek=False)
        self.assertEqual(_actor(media=stuck).accept("skip ahead"), "This player cannot skip from here.")
        blind, _bus = _player(report_position=False)
        said = _actor(media=blind).accept("skip ahead")
        self.assertIn("did not report its position", said)

    def test_dry_run_and_read_only_do_not_touch_the_player(self):
        media, bus = _player()
        self.assertEqual(_actor(media=media, dry_run=True).accept("pause the video"), "I would pause the video.")
        self.assertEqual(_actor(media=media, read_only=True).accept("pause the video"), "Read only mode will not pause the video.")
        self.assertEqual(bus.calls, [])
        # Reading what plays is tier 0 and allowed in read only mode.
        self.assertEqual(_actor(media=media, read_only=True).accept("what is playing"), f"Playing {TRAILER}.")


class VolumeTests(unittest.TestCase):
    def test_set_up_down_mute_and_read(self):
        mixer = FakeMixer(level=1.5)
        actor = _actor(volume=Volume(run=mixer))
        self.assertEqual(actor.accept("what is the volume"), "The volume is 150 percent.")
        self.assertEqual(actor.accept("volume to thirty percent"), "Volume is 30 percent.")
        self.assertEqual(mixer.sets[-1], "0.30")
        self.assertEqual(actor.accept("volume up"), "Volume is 40 percent.")
        self.assertEqual(actor.accept("turn it down"), "Volume is 30 percent.")
        self.assertEqual(actor.accept("mute"), "Muted.")
        self.assertTrue(mixer.muted)
        self.assertEqual(actor.accept("mute"), "The sound is already muted.")
        self.assertEqual(actor.accept("un mute"), "Sound is on. Volume is 30 percent.")
        self.assertTrue(all(entry["verified"] for entry in _entries(actor.runtime.audit)))

    def test_ceiling_and_unmute_on_raise(self):
        mixer = FakeMixer(level=1.5)
        actor = _actor(volume=Volume(run=mixer))
        self.assertEqual(actor.accept("volume up"), "The volume is already 150 percent, the most I set.")
        self.assertEqual(actor.accept("volume to two hundred percent"), "I keep the volume at 150 percent or lower.")
        self.assertEqual(mixer.sets, [])
        muted = FakeMixer(level=0.2, muted=True)
        self.assertEqual(_actor(volume=Volume(run=muted)).accept("volume to fifty percent"), "Volume is 50 percent.")
        self.assertFalse(muted.muted)


class PageDesk(Desk):
    """A Firefox window with tabs, history and a scroll position."""

    def __init__(self):
        super().__init__()
        self.panel = self.add("voice-os", "Voice OS")
        self.wid = self.add("firefox", "john nash movie - YouTube — Mozilla Firefox", 1920, 1040)
        self.keys: list[str] = []
        self.scrolls: list[tuple[int, bool]] = []
        self.clicks: list[str] = []
        self.offset = 0
        self.limit = 30
        self.back = ["YouTube — Mozilla Firefox"]
        self.tabs = 2
        self.click_titles: dict[str, str] = {}
        self.focusable = True
        self.activate(self.panel)

    def firefox_windows(self):
        return self.windows_by_class("firefox")

    def stacking(self):
        return [self.wid, self.panel]

    def wm_class(self, wid):
        return self._get(wid)["cls"]

    def window_kind(self, wid):
        return "normal"

    def viewable(self, wid):
        return True

    def activate(self, wid):
        if wid == getattr(self, "wid", None) and not getattr(self, "focusable", True):
            return
        super().activate(wid)

    def _set_title(self, title):
        self._get(self.wid)["title"] = title
        if self.active is not None and self.active.id == self.wid:
            self.active = Window(self.wid, title, "firefox")

    def key(self, combo):
        self.keys.append(combo)
        if combo == "alt+Left" and self.back:
            self._set_title(self.back.pop())
        elif combo == "ctrl+t":
            self.tabs += 1
            self._set_title("New Tab — Mozilla Firefox")
        elif combo == "ctrl+w":
            self.tabs -= 1
            if self.tabs == 0:
                self.windows = [item for item in self.windows if item["id"] != self.wid]
            else:
                self._set_title("YouTube — Mozilla Firefox")

    def scroll(self, wid, clicks, *, down):
        self.scrolls.append((clicks, down))
        step = clicks if down else -clicks
        self.offset = max(0, min(self.limit, self.offset + step))

    def thumbnail(self, wid):
        return bytes([self.offset])

    def click_word(self, wid, word):
        self.clicks.append(word.text)
        self._set_title(self.click_titles.get(word.text, self.title(wid)))


class FakeScreen:
    def __init__(self, words):
        self._words = words
        self.reads = 0

    def words(self, wid):
        self.reads += 1
        return self._words


def _fixture_words():
    return read_tsv((FIXTURES / "youtube-results.tsv").read_text(encoding="utf-8"))


class PageTests(unittest.TestCase):
    def setUp(self):
        import voice_os.pagecontrol as pagecontrol

        self._wait = pagecontrol.TITLE_WAIT
        pagecontrol.TITLE_WAIT = 0.2
        self.addCleanup(setattr, pagecontrol, "TITLE_WAIT", self._wait)

    def test_target_is_the_firefox_window_used_last(self):
        desk = PageDesk()
        self.assertEqual(target_browser(desk), desk.wid)
        self.assertIsNone(target_browser(Desk()))

    def test_scroll_back_and_tabs_focus_firefox_and_verify(self):
        desk = PageDesk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("scroll down"), "Scrolled down.")
        self.assertEqual(desk.active.id, desk.wid)
        self.assertEqual(actor.accept("scroll to the bottom"), "At the bottom of the page.")
        self.assertEqual(actor.accept("scroll down"), "The page did not move. It may be at the bottom.")
        self.assertEqual(actor.accept("go back"), "Went back.")
        self.assertEqual(actor.accept("go back"), "There is no earlier page in this tab.")
        self.assertEqual(actor.accept("new tab"), "Opened a new tab.")
        # Tier 2 since I-3, as Ctrl+W is: it asks first.
        self.assertEqual(actor.accept("close this tab"), "Say approve to Close this tab.")
        self.assertEqual(actor.accept("approve"), "Closed the tab.")
        entries = _entries(actor.runtime.audit)
        verified = {entry["outcome"]: entry["verified"] for entry in entries}
        self.assertTrue(verified["Scrolled down."])
        self.assertTrue(verified["Went back."])
        self.assertTrue(verified["Opened a new tab."])
        self.assertFalse(verified["There is no earlier page in this tab."])
        self.assertEqual(desk.keys, ["alt+Left", "alt+Left", "ctrl+t", "ctrl+w"])

    def test_closing_the_last_tab_says_the_window_closed(self):
        desk = PageDesk()
        desk.tabs = 1
        actor = _actor(desk)
        self.assertEqual(actor.accept("close this tab"), "Say approve to Close this tab.")
        self.assertEqual(actor.accept("approve"), "Closed the tab. It was the last one, so the window closed.")

    def test_no_keys_when_firefox_does_not_take_focus(self):
        desk = PageDesk()
        desk.focusable = False
        actor = _actor(desk)
        self.assertEqual(actor.accept("close this tab"), "Say approve to Close this tab.")
        self.assertEqual(actor.accept("approve"), "Firefox did not take focus.")
        self.assertEqual(desk.keys, [])
        self.assertEqual(desk.scrolls, [])

    def test_tab_changes_forget_the_page_context(self):
        desk = PageDesk()
        actor = _actor(desk)
        actor.site_mode = "youtube"
        actor.site_query = "john nash movie"
        self.assertEqual(actor.accept("next tab"), "There is no other tab.")
        self.assertEqual(actor.site_mode, "youtube")
        self.assertEqual(actor.accept("new tab"), "Opened a new tab.")
        self.assertEqual(actor.site_mode, "")


class ResultTests(unittest.TestCase):
    def setUp(self):
        from voice_os import pagecontrol

        old = pagecontrol.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS = 0.2
        self.addCleanup(setattr, pagecontrol, "SETTLE_SECONDS", old)

    def test_real_results_page_reads_three_videos_in_order(self):
        found = find_results(_fixture_words())
        self.assertEqual([result.title for result in found], [
            TRAILER,
            "A Beautiful Mind - Bar Scene John Nash's Equilibrium Game Theory [1080p english full scene]",
            "A Beautiful Mind (2001) First clue that John Nash is Hallucinating",
        ])
        self.assertTrue(all(result.target.text in result.title for result in found))

    def test_shorts_shelf_and_lines_without_a_count_are_skipped(self):
        def word(text, left, top, height, line):
            return Word(text, left, top, 8 * len(text), height, 95.0, line)

        words = [
            word("Real", 780, 100, 19, (1, 1, 1)), word("video", 830, 100, 19, (1, 1, 1)),
            word("1.2M", 781, 126, 11, (1, 1, 2)), word("+", 820, 126, 11, (1, 1, 2)),
            word("2y", 835, 126, 11, (1, 1, 2)), word("ago", 860, 126, 11, (1, 1, 2)),
            word("Short", 300, 400, 16, (2, 1, 1)), word("one", 360, 400, 16, (2, 1, 1)),
            word("5K", 301, 420, 11, (2, 1, 2)), word("1d", 330, 420, 11, (2, 1, 2)), word("ago", 350, 420, 11, (2, 1, 2)),
            word("Short", 600, 400, 16, (3, 1, 1)), word("two", 660, 400, 16, (3, 1, 1)),
            word("7K", 601, 420, 11, (3, 1, 2)), word("2d", 630, 420, 11, (3, 1, 2)), word("ago", 650, 420, 11, (3, 1, 2)),
            word("Comment", 780, 600, 19, (4, 1, 1)),
            word("@user", 781, 626, 11, (4, 1, 2)), word("3", 840, 626, 11, (4, 1, 2)),
            word("years", 850, 626, 11, (4, 1, 2)), word("ago", 900, 626, 11, (4, 1, 2)),
        ]
        self.assertEqual([result.title for result in find_results(words)], ["Real video"])

    def test_pick_clicks_the_title_and_checks_the_new_window_title(self):
        desk = PageDesk()
        found = find_results(_fixture_words())
        second = found[1]
        desk.click_titles[second.target.text] = f"{second.title} - YouTube — Mozilla Firefox"
        screen = FakeScreen(_fixture_words())
        actor = _actor(desk, screen=screen)
        said = actor.accept("play the second video")
        self.assertTrue(said.startswith("Playing A Beautiful Mind - Bar Scene"), said)
        self.assertEqual(desk.clicks, [second.target.text])
        self.assertTrue(_entries(actor.runtime.audit)[-1]["verified"])

    def test_pick_reports_a_wrong_page_and_counts_what_it_sees(self):
        desk = PageDesk()
        desk.click_titles[find_results(_fixture_words())[0].target.text] = "Sponsored offer — Mozilla Firefox"
        actor = _actor(desk, screen=FakeScreen(_fixture_words()))
        self.assertEqual(actor.accept("play the first video"), "A different page opened: Sponsored offer.")
        self.assertFalse(_entries(actor.runtime.audit)[-1]["verified"])
        desk = PageDesk()
        actor = _actor(desk, screen=FakeScreen(_fixture_words()))
        self.assertEqual(actor.accept("play the fifth video"), "I can see 3 videos. Say a number up to 3, or scroll down.")
        self.assertEqual(desk.clicks, [])

    def test_pick_needs_youtube_and_reading_lists_titles(self):
        desk = PageDesk()
        desk._set_title("Kalman filter - Wikipedia — Mozilla Firefox")
        screen = FakeScreen(_fixture_words())
        self.assertEqual(_actor(desk, screen=screen).accept("play the first video"), "Open YouTube or search the web first.")
        self.assertEqual(screen.reads, 0)
        desk = PageDesk()
        said = _actor(desk, screen=FakeScreen(_fixture_words()), read_only=True).accept("read the results")
        self.assertTrue(said.startswith("I can see 3 videos. 1: A Beautiful Mind (2001) Official Trailer"), said)
        self.assertEqual(desk.clicks, [])

    def test_title_helpers(self):
        self.assertEqual(page_name("(3) Cats in space - YouTube — Mozilla Firefox"), "Cats in space")
        self.assertTrue(resembles("A Beautiful Mind (2001) Official Trailer", "A Beautiful Mind (2001) Official Trailer - YouTube"))
        self.assertFalse(resembles("A Beautiful Mind (2001) Official Trailer", "Sponsored offer"))


class SystemTests(unittest.TestCase):
    TABLE = "\n".join(
        [
            "1200000 /snap/firefox/9137/usr/lib/firefox/firefox https://example.org",
            " 300000 /snap/firefox/9137/usr/lib/firefox/firefox -contentproc",
            " 800000 /usr/share/code/code --type=renderer",
            " 100000 /usr/bin/python3.14 -m voice_os",
            "      0 [kthreadd]",
        ]
    )
    MEMINFO = "MemTotal:        8000000 kB\nMemFree: 100 kB\nMemAvailable:    3000000 kB\n"

    def test_memory_line_sums_programs(self):
        self.assertEqual(top_programs(self.TABLE)[0], ("Firefox", 1_500_000 * 1024))
        line = memory_line(self.MEMINFO, self.TABLE)
        self.assertTrue(line.startswith("Memory: 4.8 of 7.6 gigabytes in use."), line)
        self.assertIn("The most is Firefox at 1.4 gigabytes, then Visual Studio Code at 781 megabytes", line)

    def test_memory_and_disk_through_the_runtime(self):
        system = SystemInfo(
            meminfo=lambda: self.MEMINFO,
            processes=lambda: self.TABLE,
            disk=lambda: Disk(250 * GB, 52 * GB),
        )
        actor = _actor(system=system, read_only=True)
        self.assertTrue(actor.accept("what is using my memory").startswith("Memory: 4.8 of 7.6"))
        self.assertEqual(actor.accept("how much disk space do i have"), "Your home disk has 52 gigabytes free of 250.")
        self.assertTrue(all(entry["verified"] for entry in _entries(actor.runtime.audit)))


class RecognitionTests(unittest.TestCase):
    class Ears:
        def __init__(self, control, free, commands="[unk]"):
            self.answers = {"control": control, "free": free, "commands": commands}
            self.passes: list[str] = []

        def transcribe(self, audio, grammar=None):
            kind = "free" if grammar is None else ("control" if grammar == page_grammar() else "commands")
            self.passes.append(kind)
            return self.answers[kind]

    def test_a_page_takes_a_whole_control_and_otherwise_free_speech(self):
        from voice_os.panel import decode_hold

        ears = self.Ears("pause", "has")
        self.assertEqual(decode_hold(ears, b"x", "page"), "pause")
        self.assertEqual(ears.passes, ["control"])
        ears = self.Ears("pause the videos", "john nash movie")
        self.assertEqual(decode_hold(ears, b"x", "page"), "john nash movie")
        self.assertEqual(ears.passes, ["control", "free"])
        ears = self.Ears("pause", "dictated words")
        self.assertEqual(decode_hold(ears, b"x", "free"), "dictated words")
        self.assertEqual(ears.passes, ["free"])
        ears = self.Ears("x", "y", commands="scroll down")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "scroll down")
        self.assertEqual(decode_hold(ears, b"", "page"), "")

    class ListeningEars(Ears):
        """A recognizer that also gives n-best readings, best first."""

        def __init__(self, nbest, free):
            super().__init__("", free)
            self.nbest = nbest

        def choices(self, audio, grammar, count=5):
            self.passes.append("control" if grammar == page_grammar() else "commands")
            # Plain strings get scores one point apart, best first.
            return [item if isinstance(item, tuple) else (item, 100.0 - rank) for rank, item in enumerate(self.nbest)]

    def test_the_first_whole_phrase_in_the_n_best_list_wins(self):
        from voice_os.panel import decode_hold

        # On 2026-10-30 the single answer for "pause" was "first"; n-best put "pause" first.
        ears = self.ListeningEars(["percent", "pause"], "purse")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "pause")
        ears = self.ListeningEars(["pause the videos", "pause the video"], "cause the video")
        self.assertEqual(decode_hold(ears, b"x", "page"), "pause the video")
        self.assertEqual(ears.passes, ["control"])
        ears = self.ListeningEars(["[unk]"], "john nash movie")
        self.assertEqual(decode_hold(ears, b"x", "page"), "john nash movie")

    def test_a_whole_phrase_far_down_the_list_does_not_count(self):
        from voice_os.panel import decode_hold

        # Measured 2026-10-30: the topic "news today" put "new tab" third, 2.1 behind.
        ears = self.ListeningEars([("new studio", 81.5), ("[unk]", 80.9), ("new tab", 79.4)], "news today")
        self.assertEqual(decode_hold(ears, b"x", "page"), "news today")
        ears = self.ListeningEars([("percent", 61.1), ("pause", 58.0)], "")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "percent")
        ears = self.ListeningEars([("percent", 61.1), ("pause", 60.6)], "")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "pause")

    def test_search_words_always_come_from_free_speech(self):
        from voice_os.panel import decode_hold
        from voice_os.sites import drop_grammar_query

        self.assertEqual(drop_grammar_query("search you tube for cancel"), "search you tube for")
        self.assertEqual(drop_grammar_query("search you tube channels for chat"), "search you tube channels for")
        self.assertEqual(drop_grammar_query("search google maps for page"), "search google maps for")
        self.assertEqual(drop_grammar_query("search git hub issues for stop"), "search git hub issues for")
        self.assertEqual(drop_grammar_query("search wikipedia for help"), "search wikipedia for")
        self.assertEqual(drop_grammar_query("scroll down"), "scroll down")
        ears = self.ListeningEars(["search you tube for cancel", "search you tube for chat"], "search you tube for cats")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "search you tube for cats")
        ears = self.ListeningEars(["search google maps for page"], "search google maps for beach")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "search google maps for beach")
        # When free speech has no usable words, the bare phrase asks for them instead of guessing.
        ears = self.ListeningEars(["search you tube for cancel"], "")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "search you tube for")
        # The free pass misheard the site name; the words after "for" are still the topic.
        ears = self.ListeningEars(["search you tube for cancel"], "search you to for cats")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "search you tube for cats")
        ears = self.ListeningEars(["search google maps for page"], "search google map for beach")
        self.assertEqual(decode_hold(ears, b"x", "commands"), "search google maps for beach")


class WiringTests(unittest.TestCase):
    def test_a_passed_desktop_never_reaches_the_real_player(self):
        from voice_os.__main__ import answer_phrase

        with tempfile.TemporaryDirectory() as folder:
            said = answer_phrase("pause the video", desktop=Desk(), audit=AuditLog(Path(folder) / "a.jsonl"))
        self.assertEqual(said, "Media control is not connected.")


@unittest.skipUnless(shutil.which("dbus-run-session") and shutil.which("gdbus"), "needs dbus-run-session and gdbus")
class MprisBusTests(unittest.TestCase):
    def test_media_against_a_stand_in_player_on_a_private_bus(self):
        result = subprocess.run(
            ["dbus-run-session", "--", sys.executable, str(FIXTURES / "mpris_check.py")],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        lines = [line for line in result.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(lines, result.stderr[-500:])
        report = json.loads(lines[-1])
        self.assertEqual(report["status"], "Playing")
        self.assertEqual(report["title"], "John Nash's Equilibrium - A Beautiful Mind")
        self.assertEqual(report["position_after_back"], 20_000_000)
        self.assertEqual(report["position_after_ahead"], 140_000_000)
        self.assertEqual(report["status_after_pause"], "Paused")
        self.assertEqual(report["title_after_next"], "A Beautiful Mind (2001) Official Trailer")


def _entries(audit: AuditLog) -> list[dict]:
    return list(audit.records)


if __name__ == "__main__":
    unittest.main()
