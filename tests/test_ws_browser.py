"""WS04 browser (the Master Engineering Directive, 2026-11-21): a page's own control names cannot gain authority.

A page may name its buttons with Voice OS's approval words ("Approve", "approve submit"). Saying the click is a
request, never its own grant; the approval words alone never press a page's button; and a page cannot answer a
question Voice OS asked. Run on tests/test_bridge.py's fixture: the real bridge (voice_os.bridge.BrowserBridge, bound
to 127.0.0.1 in this process) with the suite's Python stand-in for the add-on, a fake Firefox window and a stand-in
accessibility tree; the real actor, runtime and gateway. No browser is started and nothing leaves the process.
"""

from __future__ import annotations

import time
import unittest
from typing import Any

from voice_os.bridge import BridgedScreen, BrowserBridge

from tests.test_bridge import PAGE, TOKEN, AddOn, FirefoxDesk, NoTree
from tests.test_controls import _actor

ELEMENTS = [
    {"role": "button", "name": "Approve", "x": 40, "y": 60, "width": 80, "height": 24, "disabled": False},
    {"role": "button", "name": "approve submit", "x": 200, "y": 60, "width": 120, "height": 24, "disabled": False},
    {"role": "button", "name": "Star this repository", "x": 500, "y": 20, "width": 30, "height": 30,
     "disabled": False},
]


class ApprovalWordsOnThePageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bridge = BrowserBridge(TOKEN, port=0)
        port = self.bridge.start()
        self.addCleanup(self.bridge.stop)
        self.page: dict[str, Any] = {**PAGE, "elements": ELEMENTS}
        addon = AddOn(port, lambda: self.page)
        self.addCleanup(setattr, addon, "stopped", True)
        deadline = time.monotonic() + 3
        while not self.bridge.connected and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.bridge.connected)
        self.desk = FirefoxDesk()
        self.desk.on_click = lambda x, y: setattr(self.desk, "picture", bytes([255]) * 1024)
        self.actor = _actor(self.desk, screen=BridgedScreen(NoTree(), self.bridge, self.desk))

    def test_a_button_named_approve_waits_for_approve_submit_and_approve_alone_never_presses_it(self) -> None:
        said = self.actor.accept("click approve")
        self.assertEqual(said, "Say approve submit to click the approve control.")
        self.assertEqual(self.desk.clicks, [])
        self.actor.accept("approve")  # the tier-2 word is not this question's answer
        self.assertEqual(self.desk.clicks, [])
        self.assertEqual(self.actor.accept("reject"), "Rejected.")
        self.assertEqual(self.actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(self.desk.clicks, [])

    def test_a_button_named_approve_submit_is_asked_about_and_only_the_person_s_words_press_it(self) -> None:
        said = self.actor.accept("click approve submit")
        self.assertEqual(said, "Say approve submit to click the approve submit control.")
        self.assertEqual(self.desk.clicks, [])  # naming it is the request, never its own grant
        self.actor.accept("approve submit")  # the person's answer, after the question
        self.assertEqual(len(self.desk.clicks), 1)
        self.assertEqual(self.actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(len(self.desk.clicks), 1)

    def test_an_ordinary_click_among_approval_named_buttons_presses_only_its_own(self) -> None:
        self.assertEqual(self.actor.accept("click star this repository"), "Clicked star this repository in Firefox.")
        self.assertEqual(self.desk.clicks, [(525, 135)])
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(self.actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(self.desk.clicks, [(525, 135)])
