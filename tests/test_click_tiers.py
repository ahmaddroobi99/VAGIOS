"""One control, three ways to click it, one tier: voice_os.clicks.tier_for_label across the slices.

A control whose words send, pay, delete, install or download, alone ("download", "install") or as a phrase of
several words that no word of it makes consequential alone ("save file", "add to firefox"), waits for "approve
submit" when it is clicked by its words (voice_os.clicks) and by its number (voice_os.hints), and is never clicked
from the pointer (voice_os.keyactions): a pointer click's tier is fixed by its phrase before the screen is read, so
it refuses and points to "click <words>", which asks. Nothing here touches the real desktop.
"""

from __future__ import annotations

from tests import test_keyactions
from tests.test_autonomy import Scripted, _plan
from tests.test_clicks import _setup as click_setup
from tests.test_clicks import _word as click_word
from tests.test_controls import _actor
from tests.test_hints import FakeOverlay
from tests.test_hints import _setup as hint_setup
from tests.test_hints import _words as hint_words

LABELS = ("Download", "Install", "Save File", "Add to Firefox",
          # Git and publishing controls: VS Code's Sync Changes pushes commits, GitHub's Comment posts in public,
          # a commit or pull request is published, and Replace or Overwrite changes files.
          "Commit", "Commit changes", "Push", "Push origin", "Force push", "Sync Changes", "Comment", "Fork",
          "Create pull request", "Create draft pull request", "Create repository", "Create issue", "Replace",
          "Overwrite")
TITLE = "Get the app — Mozilla Firefox"


def _row(label: str, left: int, top: int) -> list:
    """The label's words in a row, closer than a control-sized gap, as voice_os.clicks.control_text joins them."""
    words = []
    for part in label.split():
        words.append(click_word(part, left, top, 1))
        left += 10 * len(part) + 5
    return words


class CrossSliceTierTests(test_keyactions.Shortcuts):
    def test_by_words_and_by_number_the_label_waits_for_approve_submit(self):
        for label in LABELS:
            spoken = label.lower()
            with self.subTest(label=label, by="words"):
                desk, _wid, actor = click_setup(_row(label, 400, 500), "navigator firefox_firefox", TITLE)
                self.assertEqual(actor.accept(f"click {spoken}"), f"Say approve submit to click the {spoken} control.")
                self.assertEqual(actor.accept("approve"), "Say approve submit.")
                self.assertEqual(actor.accept("reject"), "Rejected.")
                self.assertEqual(desk.clicks, [])
            with self.subTest(label=label, by="number"):
                desk, _wid, actor = hint_setup([*hint_words("Menu", 10, 5), *hint_words(label, 400, 500)],
                                               overlay=FakeOverlay(), cls="navigator firefox_firefox", title=TITLE)
                actor.accept("show numbers")
                self.assertEqual(actor.accept("click two"), f"Say approve submit to click number 2, {spoken}.")
                self.assertEqual(actor.accept("approve"), "Say approve submit.")
                self.assertEqual(actor.accept("reject"), "Rejected.")
                self.assertEqual(desk.clicks, [])

    def test_from_the_pointer_the_label_is_refused_and_a_click_by_its_words_is_offered(self):
        for label in LABELS:
            spoken = label.lower()
            for phrase in ("click here", "click anyway", "double click"):
                with self.subTest(label=label, phrase=phrase):
                    desk, wid = test_keyactions._desk(test_keyactions.FIREFOX, TITLE)
                    desk.under, desk.here = wid, (130, 210)
                    words = [test_keyactions._word(part, 100 + 65 * index, 200) for index, part in enumerate(label.split())]
                    actor = _actor(desk, screen=test_keyactions.ControlScreen(words))
                    said = actor.accept(phrase)
                    if said.startswith("Say approve"):
                        said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                    self.assertEqual(said, f"The pointer is on {spoken}. Say click {spoken}; I will ask for approve "
                                           "submit.")
                    self.assertEqual(desk.buttons, [])


class AutopilotTierTests(test_keyactions.Shortcuts):
    def test_a_model_step_that_clicks_sync_changes_waits_for_approve_submit(self):
        # With autonomy auto, tier 0-1 steps run without asking: a push through VS Code's button must not be one.
        model = Scripted(_plan(["push my commits"], {"part": 1, "do": "click sync changes"}))
        desk, _wid, actor = click_setup(_row("Sync Changes", 400, 500), "code code",
                                        "voice-os - Visual Studio Code", agent_model=model)
        said = actor.accept("autopilot push my commits to github")
        self.assertIn("Say approve submit to click the sync changes control.", said)
        self.assertEqual(desk.clicks, [])
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.clicks, [])


# Labels that pay, sell, book, change or revoke a credential, close an account, publish, sign up, wipe, restart or
# sign out (s1-click-label-wordlist-gaps), with inflections; each one waits for "approve submit".
WORDLIST_GAPS = ("check out", "checking out", "make payment", "payments", "donation", "start subscription", "sell",
                 "book now", "reserve", "revoke access", "generate new token", "regenerate token",
                 "change password", "reset your password", "new ssh key", "deactivate account", "close account",
                 "publish release", "release", "change visibility", "make public", "sign up", "register", "wipe",
                 "format", "reboot", "restart", "shut down", "shutdown", "power off", "log out", "sign out",
                 "export", "deleting", "sends", "submitted", "posting", "applied")
# Ordinary controls stay tier 1: a bare "account" or "key", sign in, and words that only look like the ones above.
# ("save" left this list with I-3: a control that saves is tier 2, as Ctrl+S is; tests/test_equivalent_tiers.py.)
STILL_ORDINARY = ("my account", "account", "sign in", "log in", "keyboard", "bookmarks", "settings", "saved",
                  "next", "news", "address", "status", "open", "cancel", "new tab")


class WordlistGapTests(test_keyactions.Shortcuts):
    def test_the_labels_are_tier_three_by_words_and_in_a_model_step(self):
        from tests.test_autonomy import _step as _check
        from voice_os.registry import CAPABILITIES, tier_for

        for label in WORDLIST_GAPS:
            with self.subTest(label=label):
                self.assertEqual(tier_for("click_control", {"label": label, "index": "only"}, CAPABILITIES), 3)
                checked = _check(f"click {label}")
                if isinstance(checked, str):
                    # "click new ssh key" reads as a key to press, which is refused, never clicked.
                    self.assertIn("Keys are pressed, not clicked", checked)
                else:
                    self.assertEqual((checked.capability, checked.tier), ("click_control", 3))
        for label in STILL_ORDINARY:
            with self.subTest(label=label):
                self.assertEqual(tier_for("click_control", {"label": label, "index": "only"}, CAPABILITIES), 1)

    def test_a_shut_down_button_waits_for_approve_submit_by_words_and_by_number(self):
        desk, _wid, actor = click_setup(_row("Shut Down", 400, 500), "navigator firefox_firefox", TITLE)
        self.assertEqual(actor.accept("click shut down"), "Say approve submit to click the shut down control.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        desk, _wid, actor = hint_setup([*hint_words("Menu", 10, 5), *hint_words("Make payment", 400, 500)],
                                       overlay=FakeOverlay(), cls="navigator firefox_firefox", title=TITLE)
        actor.accept("show numbers")
        self.assertEqual(actor.accept("click two"), "Say approve submit to click number 2, make payment.")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(desk.clicks, [])
