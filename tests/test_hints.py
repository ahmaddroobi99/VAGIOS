"""Numbers on what can be clicked (voice_os.hints): labels from OCR words, their numbers, and clicks by number.

The fake screen returns OCR words; the fake desktop records pointer moves and clicks and changes its title as a real
window would; the fake overlay records the badges it was asked to draw. No window is shown.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

from tests.test_clicks import ClickDesk, FakeScreen, _word
from tests.test_controls import _actor
from voice_os import hints
from voice_os.clicks import tier_for_label
from voice_os.contracts import Outcome, classify
from voice_os.hints import (
    MAX_HINTS,
    NOTE,
    Label,
    claim,
    hint_number,
    label_of,
    labels,
    number,
    rows,
    runs,
    spoken_hint,
)
from voice_os.parse import parse
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.screen import Word


def _words(text: str, left: int, top: int, line: int = 1, gap: int = 5) -> list[Word]:
    """The words of ``text`` in a row, ``gap`` pixels apart: one control when the gap is small."""
    found: list[Word] = []
    for part in text.split():
        found.append(_word(part, left, top, line))
        left += 10 * len(part) + gap
    return found


class HintDesk(ClickDesk):
    """ClickDesk with a size per window, so a window can move or change size."""

    def __init__(self) -> None:
        super().__init__()
        self.sizes: dict[int, tuple[int, int, int, int]] = {}

    def geometry(self, wid):
        return self.sizes.get(wid, (0, 0, 800, 600))


class FakeOverlay:
    """runtime.overlay: what the window would draw, and whether it still shows."""

    def __init__(self, draws: bool = True) -> None:
        self.draws = draws
        self.visible = False
        self.drawn: list[tuple[tuple[int, int, int, int], list[tuple[int, int, int]], int | None]] = []
        self.hides = 0

    def show_hints(self, rect, hints_shown, window=None):
        self.drawn.append((rect, list(hints_shown), window))
        self.visible = self.draws
        return self.draws

    def hide(self):
        self.hides += 1
        self.visible = False

    def showing(self):
        return self.visible


TOOLBAR = [*_words("File", 10, 5), *_words("Save", 80, 5), *_words("Close", 160, 5)]


def _setup(words: list[Word], *, overlay: FakeOverlay | None = None, cls: str = "mousepad org.xfce.mousepad",
           title: str = "notes.txt - Mousepad", **kwargs):
    desk = HintDesk()
    desk.add("voice-os voice-os", "Voice OS")
    wid = desk.add(cls, title)
    desk.order = [wid, desk.order[0]]
    desk.active = wid
    actor = _actor(desk, screen=FakeScreen(words), **kwargs)
    actor.runtime.overlay = overlay
    return desk, wid, actor


def _clicked(actor, words: str) -> str:
    """``words`` said, then "approve" when they ask: a number on a control that closes, quits or saves is tier 2
    since I-3 (tests/test_equivalent_tiers.py), so number 2 of TOOLBAR (Save) asks first and clicks after approve."""
    said = actor.accept(words)
    return actor.accept("approve") if said.startswith("Say approve to click number") else said


class GroupingTests(unittest.TestCase):
    def test_words_close_together_are_one_label_and_a_wide_gap_splits_them(self):
        tight = _words("Save and Send", 60, 5)
        apart = [*_words("File", 10, 100), *_words("Edit", 120, 100)]
        self.assertEqual([[word.text for word in run] for run in runs(apart + tight)],
                         [["Save", "and", "Send"], ["File"], ["Edit"]])
        self.assertEqual([label.text for label in labels(tight + apart)], ["save and send", "file", "edit"])
        save_and_send = labels(tight)[0]
        self.assertEqual((save_and_send.left, save_and_send.top, save_and_send.height), (60, 5, 20))
        self.assertEqual(save_and_send.width, tight[-1].left + tight[-1].width - 60)

    def test_rows_come_from_where_words_are_not_from_the_ocr_line_numbers(self):
        # Tesseract's sparse pass gave these two words different lines; they sit on one row, 3 pixels apart.
        words = [_word("Sign", 10, 100, 4), _word("in", 55, 103, 9)]
        self.assertEqual(len(rows(words)), 1)
        self.assertEqual([label.text for label in labels(words)], ["sign in"])
        # A word a whole row lower is another row.
        self.assertEqual(len(rows([_word("Sign", 10, 100, 1), _word("in", 55, 125, 1)])), 2)

    def test_a_long_line_is_numbered_by_its_first_four_words_and_keeps_its_risky_words(self):
        line = _words("yes i understand this will permanently delete everything", 10, 40)
        label = label_of(line)
        assert label is not None
        self.assertEqual(label.text, "yes i understand this … delete")
        self.assertTrue(label.long)
        # The box is the first four words; the tier still sees "delete".
        self.assertEqual(label.left + label.width, line[3].left + line[3].width)
        self.assertEqual(tier_for_label(label.text), 3)
        self.assertFalse(label_of(_words("open the file menu", 10, 40)).long)

    def test_icon_noise_is_dropped_and_a_sure_page_number_is_kept(self):
        noise = [_word("|", 10, 5, 1), _word("x", 400, 5, 1), _word("faint", 10, 300, 3)]
        noise[1] = Word("x", 400, 5, 10, 20, 60.0, (1, 1, 1))
        noise[2] = Word("faint", 10, 300, 50, 20, 12.0, (1, 3, 1))
        page = Word("2", 300, 500, 10, 20, 95.0, (1, 5, 1))
        self.assertEqual([label.text for label in labels([*noise, page])], ["2"])

    def test_a_line_that_may_hold_a_secret_gets_no_number(self):
        # A gap parts each name from its value, so the value alone would be a label of its own.
        secret = [*_words("api_key = abc123def456", 10, 200, gap=40), *_words("Password: hunter2", 10, 300, gap=40),
                  *_words("ghp_abcdefghijklmnopqrstuvwxyz", 10, 400)]
        self.assertEqual([label.text for label in labels([*TOOLBAR, *secret])], ["file", "save", "close"])
        # The button that asks for a password is still a button.
        self.assertEqual([label.text for label in labels(_words("Change password", 10, 5))], ["change password"])

    def test_a_control_that_asks_you_to_prove_you_are_human_gets_no_number(self):
        robot = [*_words("I'm not a robot", 40, 200), *_words("reCAPTCHA", 300, 200), *_words("I am human", 40, 260),
                 *_words("Verify you are human", 40, 320)]
        self.assertEqual([label.text for label in labels([*TOOLBAR, *robot])], ["file", "save", "close"])
        # A robot in other words is still a label.
        self.assertEqual([label.text for label in labels(_words("Robot arm", 10, 5))], ["robot arm"])


class NumberingTests(unittest.TestCase):
    def test_numbers_go_top_to_bottom_then_left_to_right(self):
        found = labels([*_words("Help", 300, 6), *_words("File", 10, 5), *_words("Open", 10, 200),
                        *_words("Edit", 120, 4)])
        self.assertEqual([(hint.number, hint.label.text) for hint in number(found)],
                         [(1, "file"), (2, "edit"), (3, "help"), (4, "open")])

    def test_short_labels_come_before_lines_of_text_and_there_are_at_most_sixty(self):
        short = [Label(f"item {index}", 10, 30 * (index + 1), 60, 20) for index in range(70)]
        long = [Label("a line of text … send", 10, 0, 300, 20, long=True)]
        numbered = number(long + short)
        self.assertEqual(len(numbered), MAX_HINTS)
        self.assertNotIn("a line of text … send", [hint.label.text for hint in numbered])
        self.assertEqual([hint.number for hint in numbered], list(range(1, MAX_HINTS + 1)))
        # With room left, the line gets a number in its place in reading order: here, first.
        few = number(long + short[:3])
        self.assertEqual([hint.label.text for hint in few], ["a line of text … send", "item 0", "item 1", "item 2"])

    def test_the_same_words_read_twice_in_one_place_count_once_but_two_places_are_two_numbers(self):
        twice = [Label("next", 10, 10, 40, 20), Label("next", 11, 10, 40, 20), Label("next", 10, 300, 40, 20)]
        self.assertEqual([(hint.label.top) for hint in number(twice)], [10, 300])


class PhraseTests(unittest.TestCase):
    def test_spoken_numbers(self):
        cases = {"twelve": 12, "twenty one": 21, "12": 12, "sixty": 60, "one": 1, "sixty one": None, "zero": None,
                 "0": None, "twenty twenty": None, "one two": None, "save": None}
        for text, value in cases.items():
            with self.subTest(text=text):
                self.assertEqual(spoken_hint(text), value)

    def test_click_by_number_phrases(self):
        cases = {"click twelve": 12, "click on 12": 12, "tap twenty one": 21, "click the number twenty": 20,
                 "click number eleven": 11, "click save": None, "click it": None, "click sixty one": None,
                 "click save as": None}
        for phrase, value in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(hint_number(phrase), value)

    def test_what_the_phrases_parse_to(self):
        self.assertEqual((parse("click twelve").name, parse("click twelve").extra),
                         ("click_hint", {"number": "12", "label": "-", "window": "-", "place": "-"}))
        self.assertEqual(parse("click number eleven").extra["number"], "11")
        for phrase in ("show numbers", "show the numbers", "show hints", "show me the numbers"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "show_hints")
        for phrase in ("hide numbers", "hide the hints", "clear the numbers"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "hide_hints")
        # Older meanings stay in the parse: words on a control, a result by its place.
        self.assertEqual(parse("click save").extra, {"label": "save", "index": "only"})
        self.assertEqual(parse("click sixty one").extra, {"label": "sixty one", "index": "only"})
        self.assertEqual(parse("click number two").name, "pick_result")
        self.assertEqual(parse("click the first video").name, "pick_result")

    def test_tiers(self):
        self.assertEqual(tier_for("show_hints", {}, CAPABILITIES), 0)
        self.assertEqual(tier_for("hide_hints", {}, CAPABILITIES), 0)
        bound = {"number": "3", "window": "101", "place": "10,5"}
        # A control that saves is tier 2, as Ctrl+S is (I-3); an ordinary one stays 1.
        self.assertEqual(tier_for("click_hint", {**bound, "label": "save"}, CAPABILITIES), 2)
        self.assertEqual(tier_for("click_hint", {**bound, "label": "print"}, CAPABILITIES), 1)
        for label in ("send", "delete", "pay now", "yes i understand this … delete"):
            with self.subTest(label=label):
                self.assertEqual(tier_for("click_hint", {**bound, "label": label}, CAPABILITIES), 3)


class ArgumentTests(unittest.TestCase):
    def test_a_click_by_number_is_either_unbound_or_bound_whole(self):
        from voice_os.registry import validate

        spec = CAPABILITIES["click_hint"]
        good = [
            {"number": "12", "label": "-", "window": "-", "place": "-"},
            {"number": "2", "label": "send", "window": "41943047", "place": "400,500"},
        ]
        for arguments in good:
            with self.subTest(arguments=arguments):
                self.assertIsNone(validate(spec, arguments))
        bad = [
            {"number": "12", "label": "-", "window": "-"},
            {"number": "0", "label": "-", "window": "-", "place": "-"},
            {"number": "61", "label": "-", "window": "-", "place": "-"},
            {"number": "²", "label": "-", "window": "-", "place": "-"},
            {"number": "2", "label": "send", "window": "-", "place": "-"},
            {"number": "2", "label": "-", "window": "41943047", "place": "400,500"},
            {"number": "2", "label": "send", "window": "4194x", "place": "400,500"},
            {"number": "2", "label": "send", "window": "41943047", "place": "400"},
            {"number": "2", "label": "send", "window": "41943047", "place": "-400,500"},
        ]
        for arguments in bad:
            with self.subTest(arguments=arguments):
                self.assertIsNotNone(validate(spec, arguments))


class ShowTests(unittest.TestCase):
    def test_numbers_are_drawn_over_the_window_in_use(self):
        overlay = FakeOverlay()
        desk, wid, actor = _setup(TOOLBAR, overlay=overlay)
        self.assertEqual(actor.accept("show numbers"), "3 numbers on Mousepad. Say click and a number, or hide numbers.")
        rect, badges, window = overlay.drawn[-1]
        self.assertEqual((rect, window), ((0, 0, 800, 600), wid))
        # Each badge is drawn at the top-left corner of its label, in the window's own pixels.
        self.assertEqual(badges, [(1, 10, 5), (2, 80, 5), (3, 160, 5)])
        shown = actor.runtime.notes[NOTE]
        self.assertEqual((shown.wid, shown.title, shown.drawn), (wid, "notes.txt - Mousepad", True))
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("show_hints", 0, True))
        self.assertEqual(record["evidence"], "3 labels numbered by OCR; drawn over the window")
        self.assertEqual(desk.clicks, [])

    def test_without_an_overlay_the_numbers_are_said_with_their_labels(self):
        _desk, _wid, actor = _setup(TOOLBAR)
        self.assertEqual(actor.accept("show numbers"),
                         "3 numbers on Mousepad: 1 file, 2 save, 3 close. Say click and a number.")
        self.assertEqual(actor.runtime.audit.records[-1]["evidence"], "3 labels numbered by OCR; said with their labels")

    def test_an_overlay_that_draws_nothing_is_not_reported_as_drawn(self):
        _desk, _wid, actor = _setup(TOOLBAR, overlay=FakeOverlay(draws=False))
        self.assertIn("1 file, 2 save, 3 close", actor.accept("show numbers"))
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_the_terminal_and_an_empty_window_get_no_numbers(self):
        _desk, _wid, actor = _setup(TOOLBAR, cls="xfce4-terminal Xfce4-terminal", title="Terminal - ahmad@acer")
        self.assertEqual(actor.accept("show numbers"), "I do not number or click things in the terminal.")
        self.assertEqual(actor.runtime.screen.reads, 0)
        self.assertNotIn(NOTE, actor.runtime.notes)
        _desk, _wid, actor = _setup([])
        self.assertEqual(actor.accept("show numbers"), "I could not read any words to number in Mousepad.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_nothing_is_numbered_while_a_menu_is_open_over_the_window(self):
        desk, _wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
        desk.open_popups = [77]
        self.assertEqual(actor.accept("show numbers"),
                         "Mousepad has a menu open. Close it first, or say click and the words on the menu.")
        self.assertEqual(actor.runtime.screen.reads, 0)
        self.assertNotIn(NOTE, actor.runtime.notes)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_robot_check_is_never_numbered(self):
        cases = {
            "title": (TOOLBAR, "Just a moment... — Mozilla Firefox"),
            "page": ([*TOOLBAR, *_words("Verify you are human by completing the action below", 10, 100)],
                     "example.com — Mozilla Firefox"),
        }
        for case, (words, title) in cases.items():
            with self.subTest(case=case):
                _desk, _wid, actor = _setup(words, overlay=FakeOverlay(), cls="navigator firefox_firefox", title=title)
                self.assertEqual(actor.accept("show numbers"),
                                 "This page is a robot check, which I do not answer, so I did not number it.")
                self.assertNotIn(NOTE, actor.runtime.notes)
                self.assertEqual(actor.runtime.overlay.drawn, [])

    def test_a_picture_puzzle_of_a_robot_check_is_never_numbered(self):
        # pagecontrol.robot_check knows the pages that ask you to wait or tick a box; a puzzle asks you to pick, and
        # its Verify, Skip and word choices would answer it by number.
        cases = {
            "recaptcha": [*_words("Sign in", 10, 5), *_words("Select all images with", 300, 200),
                          *_words("traffic lights", 300, 230), *_words("Click verify once there are none left.", 300, 260),
                          *_words("VERIFY", 560, 600)],
            "recaptcha squares": [*_words("Select all squares with", 300, 200), *_words("motorcycles", 300, 230),
                                  *_words("If there are none, click skip", 300, 260), *_words("SKIP", 560, 600)],
            "hcaptcha": [*_words("Please click each image containing a bus", 300, 200), *_words("Skip", 300, 600),
                         *_words("Verify", 560, 600)],
        }
        for case, words in cases.items():
            with self.subTest(case=case):
                _desk, _wid, actor = _setup(words, overlay=FakeOverlay(), cls="navigator firefox_firefox",
                                            title="Sign in — Mozilla Firefox")
                self.assertEqual(actor.accept("show numbers"),
                                 "This page is a robot check, which I do not answer, so I did not number it.")
                self.assertNotIn(NOTE, actor.runtime.notes)
                self.assertEqual(actor.runtime.overlay.drawn, [])
        # A program's own "Select All" is no puzzle.
        _desk, _wid, actor = _setup([*_words("Select All", 10, 5), *_words("Invert Selection", 120, 5)])
        self.assertEqual(actor.accept("show numbers"),
                         "2 numbers on Mousepad: 1 select all, 2 invert selection. Say click and a number.")

    def test_numbers_work_in_read_only_mode_and_hide_numbers_takes_them_away(self):
        overlay = FakeOverlay()
        _desk, _wid, actor = _setup(TOOLBAR, overlay=overlay, read_only=True)
        self.assertTrue(actor.accept("show numbers").startswith("3 numbers on Mousepad."))
        self.assertEqual(actor.accept("hide numbers"), "The numbers are hidden.")
        self.assertFalse(overlay.visible)
        self.assertNotIn(NOTE, actor.runtime.notes)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("hide numbers"), "No numbers were showing.")


class ClickTests(unittest.TestCase):
    def _shown(self, words=TOOLBAR, **kwargs):
        overlay = kwargs.pop("overlay", FakeOverlay())
        desk, wid, actor = _setup(words, overlay=overlay, **kwargs)
        said = actor.accept("show numbers")
        self.assertIn(NOTE, actor.runtime.notes, said)
        return desk, wid, actor, overlay

    def test_a_number_clicks_the_middle_of_its_label_in_its_window_and_the_numbers_go(self):
        desk, wid, actor, overlay = self._shown()
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, save, in Mousepad.")
        self.assertEqual((desk.points, desk.clicks, desk.clicked_in), ([(100, 15)], [(100, 15)], [wid]))
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"], record["evidence"]),
                         ("click_hint", 2, True, "title changed"))
        self.assertEqual(record["arguments"], {"number": "2", "label": "save", "window": str(wid), "place": "80,5"})
        self.assertEqual(record["goal"], "click number 2, save")
        self.assertNotIn(NOTE, actor.runtime.notes)
        self.assertFalse(overlay.visible)
        # Gone after one click: the next number is not clicked from an old picture.
        self.assertEqual(_clicked(actor, "click three"), "No numbers are showing. Say show numbers first.")
        self.assertEqual(len(desk.clicks), 1)

    def test_a_label_that_sends_waits_for_approve_submit_and_the_approval_covers_that_label(self):
        words = [*_words("Draft", 10, 5), *_words("Send", 400, 500)]
        desk, wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox",
                                                 title="Inbox — Mozilla Firefox")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Sent — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click two"), "Say approve submit to click number 2, send.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("approve submit"), "Clicked number 2, send, in Firefox.")
        self.assertEqual(desk.clicks, [(420, 510)])
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 3)

    def test_numbers_shown_again_while_an_approval_waits_are_not_clicked_by_it(self):
        words = [*_words("Draft", 10, 5), *_words("Send", 400, 500)]
        desk, _wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox", title="Inbox — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click two"), "Say approve submit to click number 2, send.")
        # Number 2 is now something else; the approval was for "send".
        shown = actor.runtime.notes[NOTE]
        shown.hints[1] = hints.Hint(2, Label("archive", 400, 500, 70, 20))
        self.assertEqual(actor.accept("approve submit"), "The numbers changed, so I did not click. Say show numbers again.")
        self.assertEqual(desk.clicks, [])

    def test_ok_in_a_window_that_deletes_waits_for_approve_submit(self):
        words = [*_words("Delete this repository? It cannot be undone.", 10, 20), *_words("Cancel", 200, 120),
                 *_words("OK", 300, 120)]
        desk, wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox",
                                                 title="Settings — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click three"), "Say approve submit to click number 3, ok … delete.")
        self.assertEqual(actor.runtime.pending.steps[0].arguments["label"], "ok … delete")
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("reject"), "Rejected.")
        # Cancel only cancels: tier 1, clicked at once.
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Repositories — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, cancel, in Firefox.")
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 1)

    def test_ok_in_a_dialog_whose_words_of_several_words_download_waits_for_approve_submit(self):
        # Firefox's download dialog: OK saves the file when Save File is chosen. No single word there is
        # consequential; "save file" is, as a phrase (voice_os.clicks.CONSEQUENTIAL_PHRASES).
        words = [*_words("What should Firefox do with this file?", 10, 20), *_words("Open with", 10, 60),
                 *_words("Save File", 10, 100), *_words("Cancel", 200, 160), *_words("OK", 300, 160)]
        desk, _wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox", title="Opening file.zip")
        # Before this fix the window's words were read one by one: OK was tier 1 and clicked at once.
        self.assertEqual(actor.accept("click five"), "Say approve submit to click number 5, ok … save file.")
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("reject"), "Rejected.")

    def test_a_line_cut_after_four_words_keeps_a_phrase_that_the_cut_parts(self):
        words = [*_words("Menu", 10, 5), *_words("Click here to save file", 10, 100)]
        desk, _wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox", title="Get it — Mozilla Firefox")
        # Before this fix the label was "click here to save" (tier 1): "save file" ran across the cut.
        self.assertEqual(actor.runtime.notes[NOTE].hints[1].label.text, "click here to save … save file")
        self.assertEqual(_clicked(actor, "click two"), "Say approve submit to click number 2, click here to save … save "
                                                    "file.")
        self.assertEqual(desk.clicks, [])

    def test_ok_in_a_window_that_asks_nothing_risky_is_an_ordinary_click(self):
        words = [*_words("Your settings were saved.", 10, 20), *_words("OK", 300, 120)]
        desk, wid, actor, _overlay = self._shown(words)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Saved - Mousepad")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, ok, in Mousepad.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["tier"], record["arguments"]["label"]), (1, "ok"))

    def test_an_approval_covers_the_control_at_its_place_not_any_control_with_its_words(self):
        words = [*_words("Draft", 10, 5), *_words("Send", 400, 500)]
        desk, _wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox", title="Inbox — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click two"), "Say approve submit to click number 2, send.")
        self.assertEqual(actor.runtime.pending.steps[0].arguments["place"], "400,500")
        # While the approval waits, nothing else runs, so the numbers cannot be shown again by voice.
        reads = actor.runtime.screen.reads
        self.assertEqual(actor.accept("show numbers"), "Say approve submit.")
        self.assertEqual(actor.runtime.screen.reads, reads)
        # Numbered again some other way: number 2 still says send, but it is another Send button.
        shown = actor.runtime.notes[NOTE]
        shown.hints[1] = hints.Hint(2, Label("send", 400, 300, 40, 20))
        self.assertEqual(actor.accept("approve submit"), "The numbers changed, so I did not click. Say show numbers again.")
        self.assertEqual(desk.clicks, [])

    def test_a_menu_open_over_the_window_stops_the_click_until_it_is_closed(self):
        desk, wid, actor, overlay = self._shown()
        desk.open_popups = [77]
        self.assertEqual(_clicked(actor, "click two"), "Mousepad has a menu open, which may cover number 2, so I did not "
                                                    "click. Close it, then say click 2 again.")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        # The numbers stay for when the menu is closed.
        self.assertTrue(overlay.visible)
        desk.open_popups = []
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, save, in Mousepad.")

    def test_a_menu_that_opens_under_the_pointer_stops_the_click(self):
        desk, _wid, actor, _overlay = self._shown()
        desk.on_point = lambda x, y: desk.open_popups.append(77)
        self.assertEqual(_clicked(actor, "click two"), "A menu opened in Mousepad, so I did not click.")
        self.assertEqual(desk.clicks, [])
        self.assertNotIn(NOTE, actor.runtime.notes)

    def test_menus_that_cannot_be_checked_stop_numbers_and_clicks(self):
        desk, _wid, actor, _overlay = self._shown()

        def broken(_wid):
            raise RuntimeError("xprop failed")

        desk.popups = broken
        self.assertEqual(_clicked(actor, "click two"), "I could not check Mousepad for an open menu, so I did nothing.")
        self.assertEqual(actor.accept("show numbers"), "I could not check Mousepad for an open menu, so I did nothing.")
        self.assertEqual(desk.clicks, [])

    def test_a_check_that_fails_before_the_click_does_nothing(self):
        desk, _wid, actor, overlay = self._shown()

        def broken():
            raise RuntimeError("the overlay is gone")

        overlay.showing = broken
        self.assertEqual(_clicked(actor, "click two"), "I could not check that, so I did nothing.")
        self.assertIsNone(actor.runtime.pending)
        self.assertEqual(desk.clicks, [])
        # Numbers may still be drawn: "click number two" is not given its older meaning (the second search
        # result, another click) on a guess; the click by number checks again and does nothing.
        records = len(actor.runtime.audit.records)
        self.assertEqual(_clicked(actor, "click number two"), "I could not check that, so I did nothing.")
        self.assertEqual(len(actor.runtime.audit.records), records)
        self.assertEqual(desk.clicks, [])

    def test_a_check_of_the_drawn_numbers_that_fails_is_reported_not_raised(self):
        def broken():
            raise TimeoutError("the window did not answer")

        desk, wid, actor, overlay = self._shown()
        overlay.showing = broken
        shown = actor.runtime.notes[NOTE]
        self.assertEqual(hints.verify_show_hints({}, actor.runtime, "3 numbers on Mousepad."),
                         (False, "could not check that the numbers are drawn"))
        # Asked or approved earlier, the click itself checks again and clicks nothing.
        arguments = {"number": "2", **hints._binding(shown.hints[1], shown)}
        self.assertEqual(hints.run_click_hint(arguments, actor.runtime),
                         "I could not check that the numbers are still on the screen, so I did not click.")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        self.assertEqual(wid, shown.wid)
        # After "hide numbers" forgot them, whether they are still drawn is not known either.
        actor.runtime.notes.pop(NOTE)
        self.assertEqual(hints.verify_hide_hints({}, actor.runtime, "The numbers are hidden."),
                         (False, "could not check that the numbers are hidden"))

    def test_without_numbers_or_past_the_last_one_nothing_is_read_or_clicked(self):
        desk, _wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
        self.assertEqual(actor.accept("click twelve"), "No numbers are showing. Say show numbers first.")
        self.assertEqual(actor.runtime.screen.reads, 0)
        self.assertTrue(actor.accept("show numbers").startswith("3 numbers"))
        self.assertEqual(actor.accept("click twenty"), "There is no number 20. The numbers go from 1 to 3.")
        self.assertEqual(desk.clicks, [])

    def test_numbers_expire_when_the_page_the_window_or_its_size_changes(self):
        cases = ("title", "window", "size")
        for case in cases:
            with self.subTest(case=case):
                desk, wid, actor, overlay = self._shown()
                if case == "title":
                    desk.windows[wid]["title"] = "other.txt - Mousepad"
                    want = "The page in Mousepad changed since the numbers were shown. Say show numbers again."
                elif case == "window":
                    other = desk.add("mousepad org.xfce.mousepad", "todo.txt - Mousepad")
                    desk.order = [wid, other, desk.order[1]]
                    want = "The numbers were for Mousepad, which is no longer the window in use. Say show numbers again."
                else:
                    desk.sizes[wid] = (0, 0, 640, 480)
                    want = "Mousepad moved or changed size since the numbers were shown. Say show numbers again."
                self.assertEqual(_clicked(actor, "click two"), want)
                self.assertEqual(desk.clicks, [])
                self.assertNotIn(NOTE, actor.runtime.notes)
                self.assertFalse(overlay.visible)

    def test_an_unsaved_mark_in_the_title_is_not_a_change(self):
        desk, wid, actor, _overlay = self._shown()
        desk.windows[wid]["title"] = "● notes.txt - Mousepad"
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, save, in Mousepad.")

    def test_numbers_that_left_the_screen_are_not_clicked(self):
        # Another window came to the front and the overlay took the numbers away (voice_os.orb.HintOverlay.follow).
        desk, _wid, actor, overlay = self._shown()
        overlay.visible = False
        self.assertEqual(_clicked(actor, "click two"), "The numbers are no longer on the screen. Say show numbers again.")
        self.assertEqual(desk.clicks, [])
        self.assertNotIn(NOTE, actor.runtime.notes)

    def test_a_label_that_moved_since_it_was_numbered_is_not_clicked(self):
        desk, _wid, actor, _overlay = self._shown()
        # Scrolled: the same words, 40 pixels lower, under a title that did not change.
        actor.runtime.screen.words = [*_words("File", 10, 45), *_words("Save", 80, 45), *_words("Close", 160, 45)]
        self.assertEqual(_clicked(actor, "click two"),
                         "Number 2, save, is not where it was, so I did not click. Say show numbers again.")
        self.assertEqual((desk.points, desk.clicks), ([], []))

    def test_a_robot_check_that_opened_after_the_numbers_stops_the_click(self):
        words = [*_words("Sign in", 10, 5), *_words("Help", 200, 5)]
        desk, _wid, actor, _overlay = self._shown(words, cls="navigator firefox_firefox", title="Sign in — Mozilla Firefox")
        # The puzzle opened over the page; the title did not change and "sign in" is still where it was.
        actor.runtime.screen.words = [*words, *_words("Select all images with", 300, 200),
                                      *_words("crosswalks", 300, 230), *_words("VERIFY", 560, 600)]
        self.assertEqual(actor.accept("click one"),
                         "The page now shows a robot check, which I do not answer, so I did not click.")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        self.assertNotIn(NOTE, actor.runtime.notes)

    def test_the_window_is_brought_forward_before_the_click(self):
        desk, wid, actor, _overlay = self._shown()
        # Space held in the details window: it is in front, the numbered window is under it.
        desk.active = desk.order[-1]
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click two"), "Clicked number 2, save, in Mousepad.")
        self.assertEqual(desk.activations, 1)

    def test_a_click_that_changes_nothing_is_unconfirmed(self):
        desk, _wid, actor, _overlay = self._shown()
        with patch("voice_os.clicks.CHANGE_SECONDS", 0.3):
            said = _clicked(actor, "click two")
        self.assertEqual(said, "I clicked number 2, save, in Mousepad, but nothing visible changed. Check it before "
                               "trying again.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "nothing changed after click"))
        self.assertEqual(len(desk.clicks), 1)

    def test_a_click_after_which_its_window_is_no_longer_shown_is_unconfirmed(self):
        # The shared verdict (voice_os.visualcheck.judge), as "click save" judges it: another window in front after
        # the window went away proves nothing about what the click did.
        desk, wid, actor, _overlay = self._shown()
        other = desk.add("mousepad org.xfce.mousepad", "other - Mousepad")
        # Behind the window in use.
        desk.order.insert(0, desk.order.pop())

        def close(_x, _y):
            desk.windows[wid]["hidden"] = True
            desk.active = other

        desk.on_click = close
        said = _clicked(actor, "click three")
        self.assertEqual(said, "I clicked number 3, close, in Mousepad, and then its window was no longer shown, so "
                               "I cannot confirm what the click did. Check it before trying again.")
        self.assertEqual(len(desk.clicks), 1)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("click_hint", False, "window gone after click"))
        self.assertEqual(classify(record), Outcome.UNKNOWN)

    def test_read_only_mode_never_clicks(self):
        desk, _wid, actor, _overlay = self._shown(read_only=True)
        self.assertNotIn("Clicked", _clicked(actor, "click two"))
        self.assertEqual(desk.clicks, [])


class ClaimTests(unittest.TestCase):
    def test_click_number_five_is_a_number_on_the_screen_only_while_numbers_show_on_the_window_in_use(self):
        desk, wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
        runtime = actor.runtime
        self.assertIsNone(claim("click number two", runtime))
        actor.accept("show numbers")
        for phrase in ("click number two", "click on the number two", "tap number two", "select number two"):
            with self.subTest(phrase=phrase):
                self.assertEqual(claim(phrase, runtime),
                                 ("click_hint", {"number": "2", "label": "-", "window": "-", "place": "-"}))
        # A video by its place, and phrases that are not clicks by number, keep their meaning.
        for phrase in ("click the second video", "play number two", "click two more", "click number seventy"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(claim(phrase, runtime))
        # Another window in use: the numbers are not for it.
        other = desk.add("navigator firefox_firefox", "Results — Mozilla Firefox")
        desk.order = [wid, other, desk.order[1]]
        self.assertIsNone(claim("click number two", runtime))

    def test_click_number_two_clicks_number_two_while_numbers_show(self):
        desk, wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
        actor.accept("show numbers")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click number two"), "Clicked number 2, save, in Mousepad.")
        record = actor.runtime.audit.records[-1]
        # Number 2 is Save: tier 2 since I-3, as Ctrl+S is.
        self.assertEqual((record["capability"], record["step_id"], record["tier"]), ("click_hint", "click_hint-1", 2))

    def test_polite_words_around_click_number_two_do_not_change_what_it_means(self):
        # The parse drops these words (voice_os.controls) and still reads "click number two", the second search
        # result; with numbers on the window in use the claim must read the phrase the same way, or the second
        # result would be clicked while number two shows.
        for phrase in ("click number two please", "please click number two", "can you click number two",
                       "click on number two now", "computer select number two"):
            with self.subTest(phrase=phrase):
                desk, wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
                actor.accept("show numbers")
                desk.on_click = lambda x, y, desk=desk, wid=wid: desk.windows[wid].update(title="Save As - Mousepad")
                self.assertEqual(_clicked(actor, phrase), "Clicked number 2, save, in Mousepad.")
                self.assertEqual(actor.runtime.audit.records[-1]["capability"], "click_hint")
                self.assertEqual(desk.clicks, [(100, 15)])

    def test_without_numbers_click_number_two_is_still_the_second_result(self):
        desk, _wid, actor = _setup(TOOLBAR, overlay=FakeOverlay())
        _clicked(actor, "click number two")
        self.assertEqual(actor.runtime.audit.records[-1]["capability"], "pick_result")
        self.assertEqual(desk.clicks, [])


if __name__ == "__main__":
    unittest.main()
