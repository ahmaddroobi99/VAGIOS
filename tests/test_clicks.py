"""Clicking a visible control by its words: one match, ordinals, risky labels, and proof of change.

The fake screen returns OCR words; the fake desktop records pointer moves and
clicks and changes its title or picture as a real window would.
"""

from __future__ import annotations

import threading
import time
import unittest
from unittest.mock import patch

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.cancel import Cancelled
from voice_os.clicks import changed, label_matches, Look, run_click, tier_for_label
from voice_os.contracts import Outcome, classify
from voice_os.parse import parse
from voice_os.screen import Word


def _word(text: str, left: int, top: int, line: int) -> Word:
    return Word(text=text, left=left, top=top, width=10 * len(text), height=20, conf=90.0, line=(1, line, 1))


class ClickDesk(Desk):
    def __init__(self) -> None:
        super().__init__()
        self.points: list[tuple[int, int]] = []
        self.clicks: list[tuple[int, int]] = []
        self.picture = bytes(1024)
        self.on_click = lambda x, y: None
        self.on_point = lambda x, y: None
        self.open_popups: list[int] = []
        self.clicked_in: list[int | None] = []
        self.activations = 0

    def thumbnail(self, wid):
        return self.picture

    def popups(self, wid):
        return list(self.open_popups)

    def point(self, x, y, window=None):
        self.points.append((x, y))
        self.on_point(x, y)

    def click(self, x, y, window=None):
        self.clicks.append((x, y))
        self.clicked_in.append(window)
        self.on_click(x, y)

    def activate(self, wid):
        self.activations += 1
        super().activate(wid)


class FakeScreen:
    def __init__(self, words: list[Word], popup_words: dict[int, list[Word]] | None = None) -> None:
        self.words = words
        self.popup_words = popup_words or {}
        self.reads = 0

    def control_words(self, wid, cancel=None):
        self.reads += 1
        return list(self.popup_words.get(wid, self.words))


def _setup(words: list[Word], cls: str = "mousepad org.xfce.mousepad", title: str = "notes.txt - Mousepad", **kwargs):
    desk = ClickDesk()
    desk.add("voice-os voice-os", "Voice OS")
    wid = desk.add(cls, title)
    desk.order = [wid, desk.order[0]]
    desk.active = desk.order[-1]
    actor = _actor(desk, screen=FakeScreen(words), **kwargs)
    return desk, wid, actor


SAVE_BAR = [_word("File", 10, 5, 1), _word("Save", 60, 5, 1), _word("Close", 120, 5, 1)]


def _clicked(actor, words: str) -> str:
    """``words`` said, then "approve" when they ask: a control that closes, quits or saves is tier 2 since I-3
    (tests/test_equivalent_tiers.py), so "click save" asks first and clicks after approve."""
    said = actor.accept(words)
    return actor.accept("approve") if said.startswith("Say approve to click") else said


class MatchTests(unittest.TestCase):
    def test_labels_match_whole_words_in_a_row_top_to_bottom(self):
        words = [_word("Sign", 10, 100, 2), _word("in", 60, 100, 2), _word("Sign", 10, 10, 1), _word("in", 60, 10, 1)]
        self.assertEqual([item.top for item in label_matches(words, "sign in")], [10, 100])
        self.assertEqual(label_matches([_word("Saved", 0, 0, 1)], "save"), [])
        self.assertEqual(len(label_matches([_word("Save…", 0, 0, 1)], "save")), 1)

    def test_risky_labels_are_tier_three(self):
        for label in ("send", "delete everything", "buy now", "install", "submit"):
            self.assertEqual(tier_for_label(label), 3, label)
        for label in ("saved", "next", "sign in", "settings"):
            self.assertEqual(tier_for_label(label), 1, label)
        # A control that saves is tier 2, as Ctrl+S is (I-3, tests/test_equivalent_tiers.py).
        self.assertEqual(tier_for_label("save"), 2)

    def test_a_hover_colour_is_not_a_change_but_a_new_title_is(self):
        before = Look("A", 1, bytes(1024))
        self.assertEqual(changed(before, Look("A", 1, bytes([30, 30]) + bytes(1022))), "")
        self.assertEqual(changed(before, Look("B", 1, bytes(1024))), "title changed")
        self.assertIn("thumbnail", changed(before, Look("A", 1, bytes([40] * 10) + bytes(1014))))

    def test_phrases(self):
        self.assertEqual(parse("click the second next").extra, {"label": "next", "index": "2"})
        # A result by its place still picks from the result list, as it did before clicks by words.
        for phrase in ("click the first video", "click on the second link please", "click the last one", "click number two"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "pick_result")
        self.assertEqual(parse("click the first save").extra, {"label": "save", "index": "1"})
        # The speech model hears "sign in" as "sign and"; no label ends in "and".
        self.assertEqual(parse("press the sign and button").extra, {"label": "sign in", "index": "only"})
        self.assertEqual(parse("press the sign in button").extra, {"label": "sign in", "index": "only"})
        # A key is pressed, never clicked: "press enter" is a key press that waits for approve submit (voice_os.keyactions).
        self.assertEqual(parse("press enter").name, "press_keys")
        self.assertEqual(parse("click enter").kind, "refuse")
        self.assertEqual(parse("click it").kind, "refuse")

    def test_missing_window_observations_do_not_prove_a_click_succeeded(self):
        before = Look("Notes", 1, bytes(1024))
        for after in (Look("", 1, b""), Look("Notes", None, b""), Look("", None, b"")):
            with self.subTest(after=after):
                self.assertEqual(changed(before, after), "")


class ClickTests(unittest.TestCase):
    def test_one_match_is_clicked_at_its_centre_and_proved_by_the_title(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="notes.txt - Mousepad (saved)")
        said = _clicked(actor, "click save")
        self.assertEqual(said, "Clicked save in Mousepad.")
        self.assertEqual(desk.clicks, [(80, 15)])
        self.assertEqual(desk.points, [(80, 15)])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"], record["evidence"]), ("click_control", 2, True, "title changed; found by screen words"))

    def test_two_matches_ask_which_and_an_ordinal_picks_one(self):
        words = [_word("Next", 10, 10, 1), _word("Next", 10, 300, 2)]
        desk, wid, actor = _setup(words)
        self.assertIn("I see 2 places that say next", actor.accept("click next"))
        self.assertEqual(desk.clicks, [])
        desk.on_click = lambda x, y: setattr(desk, "picture", bytes([200] * 1024))
        self.assertEqual(actor.accept("click the second next"), "Clicked next in Mousepad.")
        self.assertEqual(desk.clicks, [(30, 310)])

    def test_nothing_is_clicked_when_the_label_is_not_seen(self):
        desk, wid, actor = _setup(SAVE_BAR)
        self.assertEqual(actor.accept("click publish later"), "Say approve submit to click the publish later control.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(actor.accept("click settings"), "I cannot see settings in Mousepad.")
        self.assertEqual(desk.clicks, [])

    def test_a_send_button_waits_for_approve_submit(self):
        words = [_word("Send", 400, 500, 1)]
        desk, wid, actor = _setup(words, cls="navigator firefox_firefox", title="Inbox — Mozilla Firefox")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Sent — Mozilla Firefox")
        said = actor.accept("click send")
        self.assertEqual(said, "Say approve submit to click the send control.")
        self.assertEqual(actor.why_line(), "Tier 3. click the send control waits for approval. I have not done it.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("approve submit"), "Clicked send in Firefox.")
        self.assertEqual(len(desk.clicks), 1)

    def test_a_click_that_changes_nothing_is_unconfirmed_and_never_repeated(self):
        desk, wid, actor = _setup(SAVE_BAR)
        # Only the hover colour changes, before the "before" picture is taken.
        desk.on_point = lambda x, y: setattr(desk, "picture", bytes([90] * 1024))
        with patch("voice_os.clicks.CHANGE_SECONDS", 0.3):
            said = actor.accept("click file and scroll down")
        self.assertIn("nothing visible changed", said)
        self.assertIn("I could not confirm it, so I stopped and will not repeat it", said)
        self.assertEqual(len(desk.clicks), 1)

    def test_an_open_menu_is_read_first_and_clicked_in_its_own_window(self):
        menu = 900
        words = [_word("Document", 10, 5, 1)]
        desk, wid, actor = _setup(words)
        # (An export writes data out, so "Export" is tier 3 since s1-click-label-wordlist-gaps; "Print" is ordinary.)
        actor.runtime.screen.popup_words = {menu: [_word("Print", 8, 6, 1), _word("Copy", 70, 6, 1)]}
        desk.open_popups = [menu]
        desk.active = wid
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Print - Mousepad")
        self.assertEqual(actor.accept("click print copy"), "Clicked print copy in Mousepad.")
        self.assertEqual(desk.clicked_in, [menu])
        # The window was already in front, so it was not activated again (that could close the menu).
        self.assertEqual(desk.activations, 0)

    def test_with_a_menu_open_its_item_wins_over_the_same_words_in_the_window(self):
        menu = 900
        desk, wid, actor = _setup(SAVE_BAR)
        actor.runtime.screen.popup_words = {menu: [_word("Save", 8, 6, 1)]}
        desk.open_popups = [menu]
        desk.active = wid
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Save As - Mousepad")
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        self.assertEqual(desk.clicked_in, [menu])
        # The window itself was not read: the menu answered.
        self.assertEqual(actor.runtime.screen.reads, 1)

    def test_part_of_a_label_that_sends_is_not_clicked(self):
        tight = [_word("Save", 60, 5, 1), _word("and", 105, 5, 1), _word("Send", 140, 5, 1)]
        desk, _wid, actor = _setup(tight)
        said = _clicked(actor, "click save")
        self.assertEqual(said, "That control says save and send. Say click save and send to press it; I will ask for approve submit.")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        # Said whole, it is a send and waits for the echo.
        self.assertEqual(actor.accept("click save and send"), "Say approve submit to click the save and send control.")
        self.assertEqual(desk.clicks, [])

    def test_a_separate_send_button_beside_save_does_not_block_save(self):
        apart = [_word("Save", 60, 5, 1), _word("Send", 140, 5, 1)]
        desk, wid, actor = _setup(apart)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Saved - Mousepad")
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        self.assertEqual(desk.clicks, [(80, 15)])

    def _with_controls(self, controls, words=()):
        from voice_os.a11y import Control

        desk, wid, actor = _setup(list(words))
        actor.runtime.screen.accessible_controls = lambda _wid: [Control(*item) for item in controls]
        desk.active = wid
        return desk, wid, actor

    def test_an_icon_button_is_clicked_by_its_accessible_name(self):
        # No words on screen: the button is an icon, named "Save" in the accessibility tree.
        desk, wid, actor = self._with_controls([("push button", "Save", 400, 300, 24, 24)])
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Saved - Mousepad")
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        # Screen pixels, not window pixels: no window is given.
        self.assertEqual((desk.clicks, desk.clicked_in), ([(412, 312)], [None]))
        # The screen is read once, for the words shown on the control (none here: an icon).
        self.assertEqual(actor.runtime.screen.reads, 1)
        self.assertEqual(actor.runtime.audit.records[-1]["evidence"], "title changed; found by push button by accessibility")

    def test_two_accessible_controls_ask_which_with_their_roles(self):
        desk, _wid, actor = self._with_controls([("menu item", "Save", 10, 40, 80, 20), ("push button", "Save", 400, 300, 24, 24)])
        said = _clicked(actor, "click save")
        self.assertEqual(said, "I see 2 controls called save: a menu item and a push button. Say click the first save, or the second.")
        self.assertEqual(desk.clicks, [])

    def test_an_exact_accessible_name_wins_over_a_longer_one(self):
        desk, wid, actor = self._with_controls([("menu item", "Save As…", 10, 40, 80, 20), ("push button", "Save", 400, 300, 24, 24)])
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Saved - Mousepad")
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        self.assertEqual(desk.clicks, [(412, 312)])

    def test_an_accessible_name_that_sends_is_not_pressed_by_part_of_it(self):
        desk, _wid, actor = self._with_controls([("push button", "Save and Send", 400, 300, 90, 24)])
        said = _clicked(actor, "click save")
        self.assertTrue(said.startswith("That control says save and send."), said)
        self.assertEqual(desk.clicks, [])

    def test_an_accessible_name_is_checked_against_the_words_shown_on_the_control(self):
        # s1-click-target-from-page-controlled-name: the tree names it "Learn more", the screen shows "Place order".
        shown = [_word("Place", 405, 302, 1), _word("order", 460, 302, 1), _word("Delete", 700, 302, 1)]
        desk, wid, actor = self._with_controls([("push button", "Learn more", 400, 300, 120, 24)], shown)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Ordered - Mousepad")
        self.assertEqual(actor.accept("click learn more"),
                         "That control shows place order. Say click place order to press it; I will ask for "
                         "approve submit.")
        self.assertEqual(desk.clicks, [])
        # The words outside its box ("Delete" beside it) do not count; plain words on it do not block it.
        plain = [_word("Learn", 405, 302, 1), _word("more", 460, 302, 1), _word("Delete", 700, 302, 1)]
        actor.runtime.screen.words = plain
        self.assertEqual(actor.accept("click learn more"), "Clicked learn more in Mousepad.")
        self.assertEqual(desk.clicks, [(460, 312)])

    def test_without_accessible_controls_the_words_on_screen_are_used(self):
        desk, wid, actor = self._with_controls([], SAVE_BAR)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Saved - Mousepad")
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        self.assertEqual(desk.clicked_in, [wid])

    def test_open_menu_match_wins_over_accessible_toolbar_match(self):
        controls = [("menu item", "Save", 10, 40, 80, 20), ("push button", "Save", 400, 300, 24, 24)]
        desk, wid, actor = self._with_controls(controls, SAVE_BAR)
        desk.open_popups = [900]
        actor.runtime.screen.popup_words = {900: [_word("Save", 8, 6, 1)]}
        desk.on_click = lambda _x, _y: desk.windows[wid].update(title="Saved - Mousepad")
        said = _clicked(actor, "click save")
        self.assertTrue(said.startswith("Clicked save"), said)
        self.assertEqual(desk.clicked_in, [900])

    def test_popup_ocr_cannot_hide_consequential_words_from_accessibility(self):
        controls = [("menu item", "Save and Send", 10, 40, 120, 20)]
        desk, wid, actor = self._with_controls(controls)
        desk.open_popups = [900]
        actor.runtime.screen.popup_words = {900: [_word("Save", 8, 6, 1)]}
        desk.on_click = lambda _x, _y: desk.windows[wid].update(title="Sent - Mousepad")
        said = _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])
        self.assertIn("save and send", said.lower())

    def test_popup_risk_information_is_rechecked_after_pointing(self):
        from voice_os.a11y import Control

        desk, _wid, actor = self._with_controls([("menu item", "Save", 10, 40, 120, 20)])
        desk.open_popups = [900]
        actor.runtime.screen.popup_words = {900: [_word("Save", 8, 6, 1)]}
        desk.on_point = lambda _x, _y: setattr(actor.runtime.screen, "accessible_controls", lambda _wid: [
            Control("menu item", "Save and Send", 10, 40, 120, 20),
        ])
        with patch("voice_os.clicks.CHANGE_SECONDS", 0):
            said = _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])
        self.assertIn("save and send", said.lower())

    def test_popup_with_accessible_match_is_not_clicked_when_that_match_changes(self):
        from voice_os.a11y import Control

        for later in ([], [Control("menu item", "Delete", 10, 40, 120, 20)],
                      [Control("menu item", "Save", 10, 90, 120, 20)]):
            with self.subTest(later=later):
                desk, _wid, actor = self._with_controls([("menu item", "Save", 10, 40, 120, 20)])
                desk.open_popups = [900]
                actor.runtime.screen.popup_words = {900: [_word("Save", 8, 6, 1)]}
                desk.on_point = lambda _x, _y, actor=actor, later=later: setattr(
                    actor.runtime.screen, "accessible_controls", lambda _wid: later)
                with patch("voice_os.clicks.CHANGE_SECONDS", 0):
                    _clicked(actor, "click save")
                self.assertEqual(desk.clicks, [])


    def test_accessible_control_changed_after_pointing_is_not_clicked_or_retried(self):
        from voice_os.a11y import Control

        for later in (
            [],
            [Control("push button", "Save and Send", 400, 300, 24, 24)],
            [Control("push button", "Save", 800, 500, 24, 24)],
        ):
            with self.subTest(later=later):
                desk, _wid, actor = self._with_controls([("push button", "Save", 400, 300, 24, 24)], SAVE_BAR)
                desk.on_point = lambda _x, _y, actor=actor, later=later: setattr(
                    actor.runtime.screen, "accessible_controls", lambda _wid: later)
                with patch("voice_os.clicks.CHANGE_SECONDS", 0):
                    _clicked(actor, "click save")
                self.assertEqual(desk.clicks, [])
                # One read, of the words shown on the control before pointing; no OCR target is tried instead.
                self.assertEqual(actor.runtime.screen.reads, 1)

    def test_stop_during_accessible_recheck_means_no_click(self):
        from voice_os.a11y import Control

        desk, _wid, actor = self._with_controls([("push button", "Save", 400, 300, 24, 24)])

        def recheck(_wid):
            actor.cancel.cancel()
            return [Control("push button", "Save", 400, 300, 24, 24)]

        desk.on_point = lambda _x, _y: setattr(actor.runtime.screen, "accessible_controls", recheck)
        with patch("voice_os.clicks.CHANGE_SECONDS", 0):
            said = _clicked(actor, "click save")
        self.assertEqual(said, "Stopped. It may have taken effect.")  # its run had begun (honest-outcomes H7)
        self.assertEqual(desk.clicks, [])

    def test_what_can_i_click_names_the_accessible_controls_by_kind(self):
        _desk, _wid, actor = self._with_controls([
            ("menu", "File", 10, 5, 40, 20), ("menu", "Edit", 60, 5, 40, 20),
            ("push button", "Save", 400, 300, 24, 24), ("page tab", "notes.txt", 10, 40, 90, 20),
        ])
        said = actor.accept("what can i click")
        self.assertEqual(said, "In Mousepad, menus: File, Edit; buttons: Save; tabs: notes.txt. Say click and a name.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("list_controls", 0, True))

    def test_what_can_i_click_without_an_accessibility_tree_says_what_works(self):
        _desk, _wid, actor = self._with_controls([], SAVE_BAR)
        self.assertIn("does not list its controls to me. Say click and the words you see", actor.accept("what can i click"))

    def test_the_terminal_is_never_clicked(self):
        desk, wid, actor = _setup(SAVE_BAR, cls="xfce4-terminal xfce4-terminal", title="Terminal")
        self.assertEqual(_clicked(actor, "click save"), "I will not click in the terminal.")
        self.assertEqual(desk.clicks, [])

    def test_focus_lost_before_the_click_means_no_click(self):
        desk, wid, actor = _setup(SAVE_BAR)
        other = desk.add("mousepad org.xfce.mousepad", "other - Mousepad")
        desk.order.insert(0, desk.order.pop())
        desk.on_point = lambda x, y: setattr(desk, "active", other)
        self.assertEqual(_clicked(actor, "click save"), "Mousepad lost focus, so I did not click.")
        self.assertEqual(desk.clicks, [])

    def test_stop_before_the_click_means_no_click(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_point = lambda x, y: actor.cancel.cancel()
        self.assertEqual(_clicked(actor, "click save"), "Stopped. It may have taken effect.")
        self.assertEqual(desk.clicks, [])

    def test_page_changed_during_ocr_is_not_pointed_at_or_clicked(self):
        desk, wid, actor = _setup(SAVE_BAR)

        def read(_wid, cancel=None):
            desk.windows[wid]["title"] = "A different page"
            return SAVE_BAR

        with patch.object(actor.runtime.screen, "control_words", side_effect=read):
            said = _clicked(actor, "click save")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        self.assertIn("changed", said.lower())
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_page_changed_after_pointing_is_not_clicked(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_point = lambda _x, _y: desk.windows[wid].update(title="A different page")
        with patch("voice_os.clicks.CHANGE_SECONDS", 0):
            said = _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])
        self.assertIn("changed", said.lower())

    def test_window_resized_after_pointing_is_not_clicked(self):
        desk, _wid, actor = _setup(SAVE_BAR)
        with patch.object(desk, "geometry", return_value=(0, 0, 800, 600)) as geometry:
            desk.on_point = lambda _x, _y: setattr(geometry, "return_value", (0, 0, 400, 300))
            with patch("voice_os.clicks.CHANGE_SECONDS", 0):
                _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])

    def test_window_hidden_after_pointing_is_not_clicked(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_point = lambda _x, _y: desk.windows[wid].update(hidden=True)
        with patch("voice_os.clicks.CHANGE_SECONDS", 0):
            _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])

    def test_menu_dismissed_after_pointing_is_not_clicked(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.open_popups = [900]
        desk.active = wid
        actor.runtime.screen.popup_words = {900: [_word("Save", 8, 6, 1)]}
        desk.on_point = lambda _x, _y: desk.open_popups.clear()
        with patch("voice_os.clicks.CHANGE_SECONDS", 0):
            _clicked(actor, "click save")
        self.assertEqual(desk.clicks, [])

    def test_stop_during_ocr_means_no_pointer_movement_or_click(self):
        desk, _wid, actor = _setup(SAVE_BAR)

        def read(_wid, cancel=None):
            actor.cancel.cancel()
            return SAVE_BAR

        with patch.object(actor.runtime.screen, "control_words", side_effect=read):
            self.assertEqual(_clicked(actor, "click save"), "Stopped. It may have taken effect.")
        self.assertEqual((desk.points, desk.clicks), ([], []))

    def test_stop_while_the_words_are_read_ends_the_read_at_once(self):
        # The step's token reaches the screen, whose OCR helpers it tracks (voice_os.screen._run): a slow read ends on
        # Stop instead of when Tesseract exits.
        desk, _wid, actor = _setup(SAVE_BAR)
        tokens = []

        def slow(_wid, cancel=None):
            tokens.append(cancel)
            end = time.monotonic() + 3.0
            while time.monotonic() < end:
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                time.sleep(0.02)
            return list(SAVE_BAR)

        actor.runtime.screen.control_words = slow
        threading.Timer(0.3, actor.cancel.cancel).start()
        started = time.monotonic()
        with self.assertRaises(Cancelled):
            run_click({"label": "save", "index": "only"}, actor.runtime)
        self.assertLess(time.monotonic() - started, 1.5)
        self.assertEqual(tokens, [actor.runtime.cancel])
        self.assertEqual(desk.clicks, [])

    def test_stop_reaches_the_reads_of_a_confirming_labels_window_and_of_a_controls_words(self):
        from voice_os.cancel import CancelToken
        from voice_os.clicks import _shown, observe_context

        desk, wid, _actor = _setup(SAVE_BAR)

        def slow(_wid, cancel=None):
            end = time.monotonic() + 3.0
            while time.monotonic() < end:
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                time.sleep(0.02)
            return list(SAVE_BAR)

        screen = FakeScreen(SAVE_BAR)
        screen.control_words = slow
        for read in (lambda token: observe_context(desk, screen, wid, "notes.txt - Mousepad", "ok", cancel=token),
                     lambda token: _shown(screen, wid, SAVE_BAR[1], cancel=token)):
            token = CancelToken()
            threading.Timer(0.3, token.cancel).start()
            started = time.monotonic()
            with self.assertRaises(Cancelled):
                read(token)
            self.assertLess(time.monotonic() - started, 1.5)

    def test_stop_immediately_after_click_interrupts_verification(self):
        desk, _wid, actor = _setup(SAVE_BAR)
        desk.on_click = lambda _x, _y: actor.cancel.cancel()
        with patch("voice_os.clicks.CHANGE_SECONDS", 0.01):
            with self.assertRaises(Cancelled):
                run_click({"label": "save", "index": "only"}, actor.runtime)
        self.assertEqual(len(desk.clicks), 1)

    def test_stop_during_verification_wait_interrupts_without_another_observation(self):
        desk, _wid, actor = _setup(SAVE_BAR)
        observations_after_stop = []

        def thumbnail(_wid):
            if actor.cancel.cancelled:
                observations_after_stop.append(_wid)
            return bytes(1024)

        with patch.object(desk, "thumbnail", side_effect=thumbnail):
            with patch("voice_os.clicks.time.sleep", side_effect=lambda _seconds: actor.cancel.cancel()):
                with patch("voice_os.clicks.CHANGE_SECONDS", 0.01):
                    with self.assertRaises(Cancelled):
                        run_click({"label": "save", "index": "only"}, actor.runtime)
        self.assertEqual(len(desk.clicks), 1)
        self.assertEqual(observations_after_stop, [])

    def test_stop_during_verification_snapshot_cannot_return_success(self):
        desk, _wid, actor = _setup(SAVE_BAR)

        def thumbnail(_wid):
            if desk.clicks:
                actor.cancel.cancel()
                return bytes([200] * 1024)
            return bytes(1024)

        with patch.object(desk, "thumbnail", side_effect=thumbnail):
            with self.assertRaises(Cancelled):
                run_click({"label": "save", "index": "only"}, actor.runtime)


class DownloadTests(unittest.TestCase):
    """WEB-011: a click that downloads waits for "approve submit", as install does; ordinary labels stay tier 1."""

    def test_download_labels_are_tier_three_and_ordinary_labels_stay_tier_one(self):
        for label in ("download", "download now", "free download", "save file", "install", "install now"):
            self.assertEqual(tier_for_label(label), 3, label)
        for label in ("downloads", "file", "next", "sign in", "settings"):
            self.assertEqual(tier_for_label(label), 1, label)
        # A plain save, not a download: tier 2, as Ctrl+S is (I-3).
        for label in ("save", "save as", "file save"):
            self.assertEqual(tier_for_label(label), 2, label)

    def test_a_download_button_is_clicked_only_after_approve_submit(self):
        desk, wid, actor = _setup([_word("Download", 400, 500, 1)], cls="navigator firefox_firefox",
                                  title="Get the app — Mozilla Firefox")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Thanks for downloading — Mozilla Firefox")
        self.assertEqual(actor.accept("click download now"), "Say approve submit to click the download control.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual((desk.points, desk.clicks), ([], []))
        self.assertEqual(actor.accept("approve submit"), "Clicked download in Firefox.")
        self.assertEqual(len(desk.clicks), 1)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("click_control", 3, True))

    def test_install_waits_and_reject_clicks_nothing(self):
        desk, _wid, actor = _setup([_word("Install", 400, 500, 1)], cls="navigator firefox_firefox",
                                   title="Add-ons — Mozilla Firefox")
        self.assertEqual(actor.accept("click install"), "Say approve submit to click the install control.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual((desk.points, desk.clicks), ([], []))

    def test_save_file_waits_and_saying_part_of_it_clicks_nothing(self):
        # Firefox's download dialog: "Save File" is one control, so "click save" would download at tier 1.
        tight = [_word("Save", 60, 5, 1), _word("File", 105, 5, 1)]
        desk, _wid, actor = _setup(tight, cls="navigator firefox_firefox", title="Opening notes.zip — Mozilla Firefox")
        self.assertEqual(_clicked(actor, "click save"),
                         "That control says save file. Say click save file to press it; I will ask for approve submit.")
        self.assertEqual(actor.accept("click save file"), "Say approve submit to click the save file control.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual((desk.points, desk.clicks), ([], []))

    def test_add_to_firefox_installs_an_add_on_so_it_waits_for_approve_submit(self):
        self.assertEqual(tier_for_label("add to firefox"), 3)
        for label in ("add", "add to cart", "firefox"):
            self.assertEqual(tier_for_label(label), 1, label)
        # Not for its "add": a label with "comment" waits for approve submit, since GitHub's Comment button posts.
        self.assertEqual(tier_for_label("add a comment"), 3)
        # The add-on page's button: it installs into this Firefox profile, as "install" does.
        button = [_word("Add", 400, 500, 1), _word("to", 435, 500, 1), _word("Firefox", 460, 500, 1)]
        desk, _wid, actor = _setup(button, cls="navigator firefox_firefox", title="uBlock Origin - Mozilla Firefox")
        self.assertEqual(actor.accept("click add"), "That control says add to firefox. Say click add to firefox to "
                                                    "press it; I will ask for approve submit.")
        self.assertEqual(actor.accept("click add to firefox"), "Say approve submit to click the add to firefox control.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual((desk.points, desk.clicks), ([], []))

    def test_in_a_task_a_plain_approve_leaves_the_download_waiting_and_it_is_never_offered_again(self):
        desk, wid, actor = _setup([_word("Download", 400, 500, 1)], cls="navigator firefox_firefox",
                                  title="Get the app — Mozilla Firefox")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Thanks for downloading — Mozilla Firefox")
        self.assertEqual(actor._run_steps(["click download", "what windows are open"], goal="get the app"),
                         "Say approve submit to click the download control. After that, I continue with: what windows "
                         "are open.")
        # The wrong words grant nothing and run nothing: the step still waits, it did not fail.
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("awaiting_approval", ["pending", "pending"]))
        self.assertEqual(desk.clicks, [])
        said = actor.accept("approve submit")
        self.assertTrue(said.startswith("Clicked download in Firefox."), said)
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "verified"]))
        # Before 2026-11-02 the step was recorded failed although it ran, so this offered the download again.
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")
        self.assertEqual(len(desk.clicks), 1)

    def test_an_ordinary_label_beside_a_download_button_stays_tier_one(self):
        apart = [_word("Next", 60, 5, 1), _word("Download", 200, 5, 1)]
        desk, wid, actor = _setup(apart)
        desk.on_click = lambda x, y: desk.windows[wid].update(title="page two - Mousepad")
        self.assertEqual(actor.accept("click next"), "Clicked next in Mousepad.")
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 1)



class WindowGoneTests(unittest.TestCase):
    """The click is judged with the shared verdict (voice_os.visualcheck): changed, unchanged or window gone."""

    def test_a_click_after_which_its_window_is_no_longer_shown_is_unconfirmed_even_with_another_window_in_front(self):
        desk, wid, actor = _setup(SAVE_BAR)
        other = desk.add("mousepad org.xfce.mousepad", "other - Mousepad")
        # Behind the window in use.
        desk.order.insert(0, desk.order.pop())

        def close(_x, _y):
            desk.windows[wid]["hidden"] = True
            desk.active = other

        desk.on_click = close
        said = _clicked(actor, "click save")
        self.assertEqual(said, "I clicked save in Mousepad, and then its window was no longer shown, so I cannot "
                               "confirm what the click did. Check it before trying again.")
        self.assertEqual(len(desk.clicks), 1)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("click_control", False, "window gone after click"))
        # Unconfirmed, so a plan stops there and the click is never repeated.
        self.assertEqual(classify(record), Outcome.UNKNOWN)

    def test_in_a_task_a_click_whose_window_went_away_stops_the_task_and_is_not_repeated(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_click = lambda _x, _y: desk.windows[wid].update(hidden=True)
        with patch("voice_os.clicks.CHANGE_SECONDS", 0.3):
            said = actor.accept("click file and scroll down")
        self.assertIn("its window was no longer shown", said)
        self.assertIn("I could not confirm it, so I stopped and will not repeat it", said)
        self.assertEqual(len(desk.clicks), 1)

    def test_a_click_that_changes_the_window_is_still_confirmed(self):
        desk, wid, actor = _setup(SAVE_BAR)
        desk.on_click = lambda _x, _y: setattr(desk, "picture", bytes([200] * 1024))
        self.assertEqual(_clicked(actor, "click save"), "Clicked save in Mousepad.")
        self.assertEqual(actor.runtime.audit.records[-1]["evidence"],
                         "1024 of 1024 thumbnail pixels changed; found by screen words")


if __name__ == "__main__":
    unittest.main()
