"""Maximize, minimize, restore and close, checked against a fake window manager; the Phase 5 sentence."""

from __future__ import annotations

import unittest

from tests.test_browse import BrowserDesk, BrowserScreen, LIST_URL
from tests.test_controls import _actor
from voice_os.agent import split_steps


class WindowDesk(BrowserDesk):
    """Firefox, a VS Code window and the Voice OS panel, with EWMH states."""

    def __init__(self, tabs=("New Tab",)):
        super().__init__(list(tabs))
        self.code = self.add("code", "notes.py - OS - Visual Studio Code")
        self.states: dict[int, set[str]] = {self.wid: set(), self.code: set()}
        self.obeys = True
        self.asks_to_save: set[int] = set()
        self.order = [self.code, self.wid, self.panel]

    def stacking(self):
        return [wid for wid in self.order if any(item["id"] == wid for item in self.windows)]

    def window_kind(self, wid):
        return "normal"

    def viewable(self, wid):
        return "hidden" not in self.states.get(wid, set())

    def wm_class(self, wid):
        return {"firefox": "navigator firefox_firefox", "code": "code code"}.get(self._get(wid)["cls"], "python3 python3")

    def activate(self, wid):
        super().activate(wid)
        # The parent constructor activates the panel before these exist.
        if not hasattr(self, "order"):
            return
        self.states.get(wid, set()).discard("hidden")
        if wid in self.order:
            self.order.remove(wid)
            self.order.insert(len(self.order) - 1, wid)

    def window_state(self, wid):
        return set(self.states.get(wid, set()))

    def maximize(self, wid):
        if self.obeys:
            self.states[wid] |= {"maximized_vert", "maximized_horz"}

    def unmaximize(self, wid):
        if self.obeys:
            self.states[wid] -= {"maximized_vert", "maximized_horz"}

    def minimize(self, wid):
        if self.obeys:
            self.states[wid].add("hidden")

    def close_window(self, wid):
        if wid not in self.asks_to_save:
            self.windows = [item for item in self.windows if item["id"] != wid]


def _windows(**kwargs):
    desk = WindowDesk(**kwargs)
    return desk, _actor(desk, screen=BrowserScreen(desk, {}))


class WindowTests(unittest.TestCase):
    def setUp(self):
        import voice_os.windows as windows

        self.addCleanup(setattr, windows, "WAIT_SECONDS", windows.WAIT_SECONDS)
        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.WAIT_SECONDS = 0.2
        windows.CLOSE_SECONDS = 0.2

    def test_maximize_minimize_restore_are_read_back_from_the_window_manager(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("maximize firefox"), "Firefox is maximized.")
        self.assertEqual(desk.states[desk.wid], {"maximized_vert", "maximized_horz"})
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("maximize firefox"), "Firefox is already maximized.")
        self.assertEqual(actor.accept("minimize vs code"), "VS Code is minimized.")
        self.assertIn("hidden", desk.states[desk.code])
        self.assertEqual(actor.accept("restore vs code"), "VS Code is restored.")
        self.assertEqual(desk.states[desk.code], set())
        self.assertTrue(all(record["verified"] for record in actor.runtime.audit.records))

    def test_it_means_the_window_under_voice_os_and_never_voice_os(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("maximize it"), "Firefox is maximized.")
        self.assertEqual(desk.states[desk.code], set())
        desk.windows = [item for item in desk.windows if item["id"] == desk.panel]
        self.assertEqual(actor.accept("maximize this window"), "I cannot see a window to act on.")
        self.assertEqual(actor.accept("minimize mousepad"), "Mousepad has no open window.")

    def test_restore_it_brings_back_the_window_just_minimized(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("minimize it"), "Firefox is minimized.")
        # The minimized window is no longer the window in use, but "it" still means it.
        self.assertEqual(actor.accept("restore it"), "Firefox is restored.")
        self.assertEqual(desk.states[desk.wid], set())
        self.assertEqual(desk.states[desk.code], set())

    def test_a_window_manager_that_ignores_the_request_is_reported(self):
        desk, actor = _windows()
        desk.obeys = False
        self.assertEqual(actor.accept("maximize firefox"), "Firefox did not change.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_closing_waits_for_approve_and_reports_a_save_question(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("close vs code"), "Say approve to close the Visual Studio Code window.")
        self.assertIn(desk.code, desk.stacking())
        self.assertEqual(actor.accept("approve"), "Closed the VS Code window.")
        self.assertNotIn(desk.code, desk.stacking())
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        desk.asks_to_save.add(desk.wid)
        actor.accept("close firefox")
        said = actor.accept("approve")
        self.assertEqual(said, "Firefox is still open. It may be asking about unsaved work; answer it there.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        actor.accept("close firefox")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertIn(desk.wid, desk.stacking())


class PhaseFiveTests(unittest.TestCase):
    SENTENCE = "open firefox maximize it navigate to git hub find my repositories then switch to vs code"

    def test_the_sentence_splits_into_five_checked_steps(self):
        self.assertEqual(
            split_steps(self.SENTENCE),
            ["open firefox", "maximize it", "navigate to git hub", "find my repositories", "switch to vs code"],
        )

    def test_the_sentence_runs_and_every_step_is_verified(self):
        desk, actor = _windows()

        def spawn(argv):
            desk._show("GitHub")

        actor.spawn = spawn
        actor.runtime.spawn = spawn
        said = actor.accept(self.SENTENCE)
        self.assertTrue(said.startswith("Done, 5 steps. Firefox is open. Firefox is maximized. GitHub is open. "), said)
        self.assertIn("Opened the repositories of ahmaddroobi99.", said)
        records = actor.runtime.audit.records
        self.assertEqual(
            [record["capability"] for record in records],
            ["launch_application", "window_control", "open_site", "open_own_repositories", "launch_application"],
        )
        self.assertTrue(all(record["verified"] for record in records))
        self.assertEqual(desk.pasted, [LIST_URL])
        self.assertEqual(desk.active.id, desk.code)


if __name__ == "__main__":
    unittest.main()
