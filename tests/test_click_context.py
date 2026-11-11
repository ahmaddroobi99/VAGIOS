"""A click's tier is decided from the window it lands in before anything is asked (voice_os.clicks.bind_click_context).

"OK", "Continue" or "Next" do what the dialog around them asks: in a dialog titled "Push 3 commits to origin/main?"
"click continue" pushes, so it waits for "approve submit" (s1-confirm-label-not-escalated-by-window), by its words
and by its number; any such label in a dialog waits for "approve". A browser's file chooser hands the file picked to
the web page, so nothing is clicked in it (s1-file-chooser-upload-tier-1). The observation only ever raises the
tier. Nothing here touches the real desktop.
"""

from __future__ import annotations

import unittest

from tests.test_clicks import _setup as click_setup
from tests.test_hints import FakeOverlay
from tests.test_hints import _setup as hint_setup
from tests.test_hints import _words
from voice_os.registry import CAPABILITIES, tier_for

PUSH_TITLE = "Push 3 commits to origin/main?"
BUTTONS = [*_words("Cancel", 300, 500), *_words("Continue", 420, 500)]


def _dialog(words, title: str, cls: str = "code code", hints: bool = False):
    if hints:
        desk, wid, actor = hint_setup(words, overlay=FakeOverlay(), cls=cls, title=title)
    else:
        desk, wid, actor = click_setup(words, cls, title)
    desk.windows[wid]["kind"] = "dialog"
    desk.on_click = lambda x, y: desk.windows[wid].update(title="Done")
    return desk, wid, actor


class ConfirmInDialogTests(unittest.TestCase):
    def test_continue_in_a_dialog_titled_push_waits_for_approve_submit(self):
        desk, _wid, actor = _dialog(BUTTONS, PUSH_TITLE)
        self.assertEqual(actor.accept("click continue"),
                         "Say approve submit to click the continue control in a dialog that says push.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])

    def test_the_risky_word_may_be_only_in_the_dialog_text(self):
        words = [*_words("This", 300, 400), *_words("deletes", 360, 400), *_words("the", 460, 400),
                 *_words("branch", 520, 400), *_words("Cancel", 300, 500), *_words("OK", 420, 500)]
        desk, _wid, actor = _dialog(words, "Branch")
        self.assertEqual(actor.accept("click ok"),
                         "Say approve submit to click the ok control in a dialog that says deletes.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])

    def test_a_confirming_label_in_any_dialog_waits_for_approve(self):
        words = [*_words("Back", 300, 500), *_words("Next", 420, 500)]
        desk, _wid, actor = _dialog(words, "Setup")
        self.assertEqual(actor.accept("click next"), "Say approve to click the next control in a dialog.")
        self.assertEqual(actor.accept("approve"), "Clicked next in VS Code.")
        self.assertEqual(len(desk.clicks), 1)

    def test_an_ordinary_label_in_a_dialog_and_a_confirming_one_in_a_window_stay_tier_one(self):
        desk, _wid, actor = _dialog(BUTTONS, PUSH_TITLE)
        self.assertEqual(actor.accept("click cancel"), "Clicked cancel in VS Code.")
        words = [*_words("Back", 300, 500), *_words("Next", 420, 500)]
        desk, wid, actor = click_setup(words, "code code", "push.py - Visual Studio Code")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Done")
        self.assertEqual(actor.accept("click next"), "Clicked next in VS Code.")

    def test_a_dialog_that_turns_risky_after_the_approval_is_not_clicked(self):
        words = [*_words("Back", 300, 500), *_words("Next", 420, 500)]
        desk, _wid, actor = _dialog(words, "Setup")
        self.assertEqual(actor.accept("click next"), "Say approve to click the next control in a dialog.")
        actor.runtime.screen.words = [*_words("Delete", 300, 400), *words]
        said = actor.accept("approve")
        self.assertIn("so I did not click", said)
        self.assertEqual(desk.clicks, [])

    def test_a_forged_context_cannot_lower_the_tier_and_is_replaced_by_the_observed_one(self):
        self.assertEqual(tier_for("click_control", {"label": "send", "index": "only", "context": "window"},
                                  CAPABILITIES), 3)
        self.assertEqual(tier_for("click_control", {"label": "continue", "index": "only",
                                                    "context": "dialog with push"}, CAPABILITIES), 3)
        desk, _wid, actor = _dialog(BUTTONS, PUSH_TITLE)
        spec = actor.runtime.spec_for("click continue")
        forged = type(spec)(**{**spec.__dict__, "arguments": {**spec.arguments, "context": "window"}})
        self.assertEqual(actor.runtime.run_spec(forged),
                         "Say approve submit to click the continue control in a dialog that says push.")
        self.assertEqual(desk.clicks, [])

    def test_a_stored_step_is_bound_to_the_dialog_when_it_starts(self):
        desk, _wid, actor = _dialog(BUTTONS, PUSH_TITLE)
        spec = actor.runtime.spec_for("click continue")
        self.assertEqual(spec.tier, 1)
        self.assertEqual(actor.runtime.run_spec(spec),
                         "Say approve submit to click the continue control in a dialog that says push.")
        self.assertEqual(desk.clicks, [])


class ConfirmByNumberTests(unittest.TestCase):
    def test_continue_by_number_in_a_dialog_titled_push_waits_for_approve_submit(self):
        desk, _wid, actor = _dialog(BUTTONS, PUSH_TITLE, hints=True)
        actor.accept("show numbers")
        self.assertEqual(actor.accept("click two"), "Say approve submit to click number 2, continue … in a dialog "
                                                    "… push.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])

    def test_next_by_number_in_any_dialog_waits_for_approve(self):
        desk, _wid, actor = _dialog([*_words("Back", 300, 500), *_words("Next", 420, 500)], "Setup", hints=True)
        actor.accept("show numbers")
        self.assertEqual(actor.accept("click two"), "Say approve to click number 2, next … in a dialog.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])


CHOOSER = [*_words("report.pdf", 200, 200), *_words("Cancel", 300, 500), *_words("Open", 420, 500)]


class FileChooserTests(unittest.TestCase):
    def test_nothing_is_clicked_in_a_browsers_file_chooser(self):
        for cls in ("firefox firefox", "navigator firefox_firefox", "xdg-desktop-portal-gtk Xdg-desktop-portal-gtk"):
            for label in ("open", "report.pdf", "cancel"):
                with self.subTest(cls=cls, label=label):
                    desk, _wid, actor = _dialog(CHOOSER, "File Upload", cls=cls)
                    said = actor.accept(f"click {label}")
                    self.assertEqual(said, "I do not click in a browser's file chooser: the file picked there goes "
                                           "to the web page. Pick it yourself, or say press escape.")
                    self.assertEqual(desk.clicks, [])

    def test_nothing_is_numbered_in_a_browsers_file_chooser(self):
        desk, _wid, actor = _dialog(CHOOSER, "File Upload", cls="firefox firefox", hints=True)
        self.assertEqual(actor.accept("show numbers"), "I do not click in a browser's file chooser: the file picked "
                                                       "there goes to the web page. Pick it yourself, or say press escape.")
        self.assertEqual(desk.clicks, [])

    def test_an_editors_own_open_dialog_is_still_clicked(self):
        desk, _wid, actor = _dialog(CHOOSER, "Open File", cls="mousepad org.xfce.mousepad")
        self.assertEqual(actor.accept("click report.pdf"), "Clicked report.pdf in Mousepad.")


if __name__ == "__main__":
    unittest.main()
