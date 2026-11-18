"""I-3: the same operation has the same tier whichever way it is asked for (Ahmad, 2026-11-16: "Normalize equivalent
UI and keyboard operations"; docs/gios/phase-c/I3_EQUIVALENT_TIERS.md). A tier is never lowered to make two equal:
the lower one is raised, or the write-up says why the two are not the same operation.

Before the fix: "click close", "click quit", "click exit" and "click save" were tier 1 (outside a dialog), while
"close this window", "press alt f4", "press control q", "press control s" and "save the file" are tier 2; "close this
tab" was tier 1 while "press control w" (the keys it presses) is tier 2; and the field's "undo", with nothing of its own
left to remove, pressed Ctrl+Z in the app unasked, where "undo" and "press control z" are tier 2. The tests marked
``GAP`` show that on the code before the fix: each is a strict expected failure, and only a failed check of this file's
own (``Gap``) counts as the expected one, so a broken fixture fails the run. The fix removes each marker. The tests
without the marker pin what must not change.

``pytest --runxfail tests/test_equivalent_tiers.py`` runs the marked tests as ordinary ones and shows how each fails.
Every desktop, window, screen and field here is a fake.
"""

from __future__ import annotations

import unittest

import pytest

from tests import test_keyactions
from tests.test_clicks import _setup as click_setup
from tests.test_clicks import _word as click_word
from tests.test_controls import PageDesk
from tests.test_controls import _actor as control_actor
from tests.test_dictation import _actor as dictation_actor
from tests.test_dictation import _firefox
from tests.test_hints import FakeOverlay
from tests.test_hints import _setup as hint_setup
from tests.test_hints import _words as hint_words
from voice_os.handsfree import direct
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import plan

# Each click and the keyboard operation (or command) it does the same as.
SAME = {"click close": "close this window", "click close window": "close this window", "click quit": "press control q",
        "click exit": "press alt f4", "click save": "press control s"}
TITLE = "notes.txt - Mousepad"


class Gap(AssertionError):
    """A failed check of this file's own (the expected failure while the tests wait for the fix)."""


GAP = pytest.mark.xfail(strict=True, raises=Gap,
                        reason="I-3 (before the fix): the same operation at a lower tier on another path")


def _tier(phrase: str) -> int | None:
    task = plan(phrase)
    assert task is not None and not isinstance(task, str), (phrase, task)
    step = task.steps[0]
    return tier_for(step.capability, dict(step.arguments), CAPABILITIES)


class TierTableTests(unittest.TestCase):
    failureException = Gap

    @GAP
    def test_a_click_that_closes_quits_exits_or_saves_has_its_keyboard_operations_tier(self):
        found = {click: (_tier(click), _tier(keys)) for click, keys in SAME.items()}
        self.assertEqual({click: pair[0] for click, pair in found.items()},
                         {click: pair[1] for click, pair in found.items()}, f"(click tier, keys tier): {found}")
        self.assertEqual({pair[1] for pair in found.values()}, {2})

    @GAP
    def test_close_this_tab_has_the_tier_of_the_keys_it_presses(self):
        self.assertEqual((_tier("close this tab"), _tier("close the tab")), (_tier("press control w"),) * 2)
        self.assertEqual(_tier("press control w"), 2)

    def test_other_labels_keep_their_tiers(self):
        # Unchanged: ordinary labels, lists named like the words above, and consequential labels.
        for phrase, tier in (("click cancel", 1), ("click closed", 1), ("click saved", 1), ("click minimize", 1),
                             ("click ok", 1), ("click save file", 3), ("click log out", 3),
                             ("click close account", 3), ("reopen the tab", 1), ("press escape", 1),
                             ("minimize this window", 1)):
            self.assertEqual(_tier(phrase), tier, phrase)

    def test_hands_free_close_this_tab_still_needs_her_name(self):
        # Unchanged: it already needed the name (handsfree._CHANGES_DATA_ACTIONS); now its tier says so too.
        self.assertFalse(direct("close this tab"))


class ClickPathTests(test_keyactions.Shortcuts):
    """The three ways to click one control (its words, its number, the pointer) give a close label the same tier."""

    failureException = Gap

    @GAP
    def test_by_its_words_a_close_label_asks_before_anything_is_clicked(self):
        desk, _wid, actor = click_setup([click_word("Close", 120, 5, 1)])
        said = actor.accept("click close")
        self.assertEqual(said, "Say approve to click the close control.")
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])

    @GAP
    def test_by_its_number_a_save_label_asks_first(self):
        desk, _wid, actor = hint_setup([*hint_words("Menu", 10, 5), *hint_words("Save", 400, 500)],
                                       overlay=FakeOverlay())
        actor.accept("show numbers")
        said = actor.accept("click two")
        self.assertEqual(said, "Say approve to click number 2, save.")
        self.assertEqual(desk.clicks, [])

    @GAP
    def test_from_the_pointer_a_quit_label_is_refused_and_a_click_by_its_words_offered(self):
        desk, wid = test_keyactions._desk(test_keyactions.FIREFOX, "Example — Mozilla Firefox")
        desk.under, desk.here = wid, (130, 210)
        actor = test_keyactions._actor(desk, screen=test_keyactions.ControlScreen([test_keyactions._word("Quit", 100,
                                                                                                         200)]))
        said = actor.accept("click here")
        self.assertEqual(said, "The pointer is on quit. Say click quit; I will ask for approve.")
        self.assertEqual(desk.buttons, [])


class CloseTabTests(unittest.TestCase):
    failureException = Gap

    @GAP
    def test_close_this_tab_asks_before_control_w_is_pressed(self):
        desk = PageDesk()
        actor = control_actor(desk)
        said = actor.accept("close this tab")
        # Its goal line ("Close this tab.") read inside the runtime's question, as every tier-2 step's is.
        self.assertEqual(said, "Say approve to Close this tab.")
        self.assertEqual(desk.keys, [])
        self.assertEqual(actor.accept("approve"), "Closed the tab.")
        self.assertEqual(desk.keys, ["ctrl+w"])


class FieldUndoTests(unittest.TestCase):
    failureException = Gap

    @GAP
    def test_undo_with_nothing_of_its_own_left_presses_no_control_z(self):
        desk, _wid, _panel, page = _firefox(text="The person's own words")
        actor = dictation_actor(desk)
        actor.accept("start dictation")
        said = actor.accept("undo")
        self.assertNotIn("ctrl+z", desk.keys, f"said {said!r}")
        self.assertEqual(page.text, "The person's own words")
        self.assertEqual(said, "There is nothing of mine to undo here. Say stop dictation, then undo; I will ask "
                               "first.")

    def test_undo_after_its_own_select_everything_still_uses_the_apps_undo(self):
        # Unchanged: what Voice OS's own "select everything" (or "clear this field") replaced, the app's undo brings
        # back ("say undo to bring it back").
        desk, _wid, _panel, _page = _firefox(text="Old words here")
        actor = dictation_actor(desk)
        actor.accept("start dictation")
        self.assertIn("Selected everything", actor.accept("select everything"))
        self.assertEqual(actor.accept("undo"), "Asked Firefox to undo. Check the field.")
        self.assertIn("ctrl+z", desk.keys)

    def test_undo_of_its_own_last_phrase_is_unchanged(self):
        # Unchanged: what Voice OS typed is read back, then removed with Backspace; no Ctrl+Z.
        desk, _wid, _panel, page = _firefox()
        actor = dictation_actor(desk)
        actor.accept("start dictation")
        actor.accept("hello world")
        self.assertEqual(actor.accept("undo"), "Removed the last phrase.")
        self.assertEqual(page.text, "")
        self.assertNotIn("ctrl+z", desk.keys)


if __name__ == "__main__":
    unittest.main()
