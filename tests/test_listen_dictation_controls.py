"""Dictation controls the person relies on, pinned through the paths they are spoken on (batch
dictation-and-listening-coverage, 2026-11-22; docs/aios/requirements base REQ-W-1b, REQ-W-3b, REQ-RS-2b, REQ-RS-3b,
REQ-RS-4, REQ-RS-6b, REQ-RS-8, SPEC-2.3.3, spec-milestones M4.5).

- ``./voice-os listen`` (voice_os.engine.Engine and its voice_os.dictate.Dictator): "type …" and "dictate …" write as
  "write …" does; spoken punctuation; previous field, field 3, previous sheet, sheet budget, plain resume and resume
  sheet budget; accessibility focus first, then a tab word seen on the screen, then keys.
- The window's field dictation (voice_os.ptt.Actor): "a comma b" and "bullet point" in a Firefox page field, and a
  browser bridge add-on that stops answering in the middle of it.

Fakes only (tests/test_voice_os.py, tests/test_dictation.py, tests/test_bridge.py): no desktop, microphone, browser or
network; the bridge stand-in talks to the bridge on 127.0.0.1 as tests/test_bridge.py does. Text is fed as words.
"""

from __future__ import annotations

import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.gateways import memory_log
from tests.test_bridge import TOKEN, AddOn, NoTree
from tests.test_dictation import Box, Desk, _actor, _firefox
from tests.test_voice_os import NO_ENTER, FakeDesktop, FakeInstaller, NoA11y, word
from voice_os.bridge import BridgedScreen, BrowserBridge
from voice_os.engine import Engine
from voice_os.parse import parse
from voice_os.session import Session
from voice_os.text import apply_punctuation


class ClickDesktop(FakeDesktop):
    """FakeDesktop that also records the word a sheet tab was clicked on (Desktop.click_word)."""

    def __init__(self, title: str = "Notes", cls: str = "mousepad") -> None:
        super().__init__(title, cls)
        self.clicked: list[tuple[int, str, int]] = []

    def click_word(self, window: int, hit) -> None:
        self.clicked.append((window, hit.text, hit.left))


class FocusA11y(NoA11y):
    """Accessibility that can focus fields and the named sheets; every request is recorded."""

    def __init__(self, sheets: tuple[str, ...] = (), fields: bool = False) -> None:
        self.sheets = {name.lower() for name in sheets}
        self.fields = fields
        self.asked: list[tuple[str, object]] = []

    def focus_field(self, index):
        self.asked.append(("field", index))
        return self.fields

    def focus_sheet(self, name):
        self.asked.append(("sheet", name))
        return name.lower() in self.sheets


class TabScreen:
    """The screen's words for a window: the sheet tabs along its bottom, and how often they were read."""

    def __init__(self, tabs: tuple[str, ...]) -> None:
        self.tabs = tabs
        self.reads = 0

    def words(self, wid):
        self.reads += 1
        return [word(name, 100 + 90 * position, 700, line=9) for position, name in enumerate(self.tabs)]


class ListenCase(unittest.TestCase):
    """The listen path as tests/test_voice_os.py EngineTests builds it, with the fakes each test needs."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.spoken: list[str] = []

    def engine(self, desktop=None, a11y=None, screen=None, name="session.json"):
        self.desktop = desktop or ClickDesktop()
        return Engine(self.spoken.append, desktop=self.desktop,
                      session=Session.load(Path(self.folder.name) / name), installer=FakeInstaller(),
                      a11y=a11y if a11y is not None else NoA11y(), screen=screen, effects=memory_log())


class WriteAliasTests(ListenCase):
    def test_type_and_dictate_write_like_write(self):
        for verb in ("type", "dictate"):
            command = parse(f"{verb} hello")
            self.assertEqual((command.kind, command.text), ("write_text", "hello"), verb)
        heard = {}
        for verb in ("write", "type", "dictate"):
            engine = self.engine(name=f"{verb}.json")
            said = engine.handle(f"computer {verb} hello period", follow=False).say
            heard[verb] = (said, self.desktop.typed, self.desktop.keys, engine.session.mode, engine.session.target.typed)
        self.assertEqual(heard["write"], ("Writing.", ["Hello."], ["activate:7"], "writing", "Hello."))
        self.assertEqual(heard["type"], heard["write"])
        self.assertEqual(heard["dictate"], heard["write"])


class PunctuationTests(ListenCase):
    def test_comma(self):
        self.assertEqual(apply_punctuation("a comma b"), "A, b")
        # In listen mode the comma is typed.
        engine = self.engine()
        engine.handle("computer write a comma b")
        self.assertEqual(self.desktop.typed, ["A, b"])
        # In the window's field dictation it lands in the proved field.
        desk, _wid, _panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("a comma b"), "Wrote that.")
        self.assertEqual(page.text, "A, b")
        self.assertNotIn("Return", desk.keys)

    def test_bullet_point(self):
        # SPEC 2.3.3: "bullet point" starts a list item, a new line and "- ".
        self.assertEqual(apply_punctuation("shopping list colon bullet point milk bullet point eggs"),
                         "Shopping list:\n- milk\n- eggs")
        self.assertEqual(apply_punctuation("bullet point"), "\n- ")
        self.assertEqual(apply_punctuation("Bullet Point bread"), "\n- bread")
        # A word that only contains the words stays a word.
        self.assertEqual(apply_punctuation("the bullet pointed north"), "The bullet pointed north")

        # In listen mode a bullet's new line would need Enter, which listen mode never presses: it is refused.
        engine = self.engine()
        engine.handle("computer write a comma b")
        keys = list(self.desktop.keys)
        self.assertEqual(engine.handle("bullet point milk").say, NO_ENTER)
        self.assertEqual((self.desktop.typed, self.desktop.keys), (["A, b"], keys))
        self.assertNotIn("Return", keys)

        # In the window's field dictation the item lands in the proved field, and Enter is never pressed.
        desk, _wid, _panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("a comma b"), "Wrote that.")
        self.assertEqual(actor.accept("colon bullet point milk"), "Wrote that.")
        self.assertEqual(actor.accept("bullet point eggs"), "Wrote that.")
        self.assertEqual(page.text, "A, b:\n- milk\n- eggs")
        self.assertNotIn("Return", desk.keys)


class FieldMoveTests(ListenCase):
    def test_previous_field(self):
        engine = self.engine()
        engine.handle("computer start writing")
        self.assertEqual(engine.handle("next field").say, "Field 2.")
        self.assertEqual(engine.session.target.field_index, 1)
        self.assertEqual(engine.handle("previous field").say, "Field 1.")
        self.assertEqual(self.desktop.keys, ["Tab", "shift+Tab"])
        self.assertEqual(engine.session.target.field_index, 0)
        # "last field" is the same control; at the first field it stays there and presses nothing.
        self.assertEqual(engine.handle("last field").say, "Field 1.")
        self.assertEqual(self.desktop.keys, ["Tab", "shift+Tab"])

    def test_field_three_from_field_one(self):
        engine = self.engine()
        engine.handle("computer start writing")
        self.assertEqual(engine.handle("field three").say, "Field 3.")
        self.assertEqual(self.desktop.keys, ["Tab", "Tab"])
        self.assertEqual(engine.session.target.field_index, 2)
        self.assertEqual(engine.handle("field 1").say, "Field 1.")
        self.assertEqual(self.desktop.keys, ["Tab", "Tab", "shift+Tab", "shift+Tab"])
        self.assertEqual(engine.session.target.field_index, 0)

    def test_accessibility_focus_comes_first_and_then_no_key_is_pressed(self):
        a11y = FocusA11y(fields=True)
        engine = self.engine(a11y=a11y)
        engine.handle("computer start writing")
        self.assertEqual(engine.handle("field three").say, "Field 3.")
        self.assertEqual(engine.handle("previous field").say, "Field 2.")
        self.assertEqual(self.desktop.keys, [])
        self.assertEqual(a11y.asked, [("field", 2), ("field", 1)])
        self.assertEqual(engine.session.target.field_index, 1)


class SheetTests(ListenCase):
    def test_previous_sheet_keys_follow_the_app(self):
        for title, cls, forward, back in (
                ("Budget.ods - LibreOffice Calc", "libreoffice-calc", "ctrl+Page_Down", "ctrl+Page_Up"),
                ("Budget - Google Sheets — Mozilla Firefox", "Navigator", "ctrl+shift+Page_Down", "ctrl+shift+Page_Up")):
            with self.subTest(app=cls):
                engine = self.engine(ClickDesktop(title, cls), name=f"{cls}.json")
                engine.handle("computer start writing")
                self.assertEqual(engine.handle("next sheet").say, "Sheet 1.")
                self.assertEqual(engine.handle("next sheet").say, "Sheet 2.")
                self.assertEqual(engine.session.target.sheet_index, 1)
                self.assertEqual(engine.handle("previous sheet").say, "Sheet 1.")
                self.assertEqual(self.desktop.keys, [forward, forward, back])
                self.assertEqual((engine.session.target.kind, engine.session.target.sheet_index), ("sheet", 0))

    def test_sheet_budget_uses_accessibility_first(self):
        a11y = FocusA11y(sheets=("Budget",))
        screen = TabScreen(("Summary", "Budget"))
        engine = self.engine(a11y=a11y, screen=screen)
        engine.handle("computer start writing")
        self.assertEqual(engine.handle("sheet budget").say, "Sheet budget.")
        target = engine.session.target
        self.assertEqual((target.kind, target.sheet_name), ("sheet", "budget"))
        self.assertEqual(a11y.asked, [("sheet", "budget")])
        # Accessibility found it: the screen was not read, nothing was clicked or pressed.
        self.assertEqual((screen.reads, self.desktop.clicked, self.desktop.keys), (0, [], []))

        # Without accessibility, the tab's word on the screen is clicked.
        engine = self.engine(screen=TabScreen(("Summary", "Budget")), name="seen.json")
        engine.handle("computer start writing")
        self.assertEqual(engine.handle("sheet budget").say, "Sheet budget.")
        self.assertEqual(self.desktop.clicked, [(7, "budget", 190)])
        self.assertEqual(self.desktop.keys, [])

    def test_an_unseen_tab_is_said(self):
        screen = TabScreen(("Summary", "Totals"))
        engine = self.engine(screen=screen)
        engine.handle("computer start writing")
        said = engine.handle("sheet budget").say
        self.assertEqual(said, "Sheet budget. I could not see that tab, the name is saved.")
        self.assertEqual((screen.reads, self.desktop.clicked, self.desktop.keys), (1, [], []))
        self.assertEqual(engine.session.target.sheet_name, "budget")


class ResumeTests(ListenCase):
    def test_plain_resume_and_resume_sheet_budget(self):
        a11y = FocusA11y(sheets=("Budget",))
        engine = self.engine(a11y=a11y)
        engine.handle("computer write hello")
        first = engine.session.target
        self.assertEqual(engine.handle("stop writing").say, "Stopped.")
        self.assertEqual(engine.session.mode, "idle")
        # Plain "resume": back to the last target, in its window, and the next words land there.
        self.assertEqual(engine.handle("computer resume").say, "Resumed field 1.")
        self.assertIs(engine.session.target, first)
        engine.handle("there")
        self.assertEqual(first.typed, "Hello There")
        self.assertEqual(self.desktop.typed, ["Hello", " There"])
        self.assertIn("activate:7", self.desktop.keys)

        # "resume sheet budget": back to that sheet, its tab focused by accessibility, and words land in it.
        engine.handle("sheet budget")
        engine.handle("forty")
        budget = engine.session.target
        engine.handle("next field")
        engine.handle("stop writing")
        a11y.asked.clear()
        self.assertEqual(engine.handle("computer resume sheet budget").say, "Resumed budget.")
        self.assertIs(engine.session.target, budget)
        self.assertEqual(a11y.asked, [("sheet", "budget")])
        engine.handle("two")
        self.assertEqual((budget.kind, budget.sheet_name, budget.typed), ("sheet", "budget", "Forty Two"))
        self.assertNotIn("Return", self.desktop.keys)

    def test_resume_sheet_budget_after_a_restart_reads_the_tab_on_the_screen(self):
        engine = self.engine(a11y=FocusA11y(sheets=("Budget",)))
        engine.handle("computer start writing")
        engine.handle("sheet budget")
        engine.handle("forty")
        engine.handle("stop writing")
        # Voice OS starts again on the same session file; accessibility cannot see the tab now, the screen can.
        later = self.engine(screen=TabScreen(("Summary", "Budget")))
        self.assertEqual(later.handle("computer resume sheet budget").say, "Resumed budget.")
        self.assertEqual(self.desktop.clicked, [(7, "budget", 190)])
        later.handle("two")
        self.assertEqual(later.session.target.typed, "Forty Two")
        # And when neither sees it, that is said.
        later.handle("stop writing")
        blind = self.engine(screen=TabScreen(("Summary",)))
        self.assertEqual(blind.handle("computer resume sheet budget").say, "Resumed. I could not see the budget tab.")


class _QuietAddOn:
    """The add-on stand-in of tests/test_bridge.py, reporting a page until told to go quiet: then it holds the
    question unanswered, as an add-on whose page hangs does, until the test ends."""

    def __init__(self, port: int, page: dict) -> None:
        self.quiet = threading.Event()
        self.release = threading.Event()
        self.page = page
        self.addon = AddOn(port, self._answer)

    def _answer(self) -> dict:
        if self.quiet.is_set():
            self.release.wait(10)
        return self.page

    def close(self) -> None:
        self.release.set()
        self.addon.stopped = True


class BridgeLossTests(unittest.TestCase):
    CHAT = {"url": "https://chatgpt.com/c/1", "title": "ChatGPT", "screen_x": 10, "screen_y": 100, "ratio": 1,
            "elements": []}

    def setUp(self):
        self.bridge = BrowserBridge(TOKEN, port=0)
        port = self.bridge.start()
        self.addCleanup(self.bridge.stop)
        self.addon = _QuietAddOn(port, dict(self.CHAT))
        self.addCleanup(self.addon.close)
        deadline = time.monotonic() + 3
        while not self.bridge.connected and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.bridge.connected)
        self.desk = Desk()
        self.box = Box(chat=True)
        self.desk.add("navigator firefox_firefox", "ChatGPT — Mozilla Firefox", [self.box])
        self.desk.raise_(self.desk.add("python3 python3", "Voice OS"))
        self.actor = _actor(self.desk, screen=BridgedScreen(NoTree(), self.bridge, self.desk))

    def test_a_quiet_bridge_mid_dictation_types_nothing_and_says_so(self):
        actor, desk, box = self.actor, self.desk, self.box
        actor.accept("start dictation")
        self.assertEqual(actor.accept("hello there"), "Wrote that.")
        # While the add-on answers, the page is known by its address.
        self.assertEqual(actor.field.chat_site(), "chatgpt.com")
        self.addon.quiet.set()
        keys, pastes = list(desk.keys), list(desk.pastes)
        said = actor.accept("send it")
        # Nothing typed or pressed, no approval asked, and the reply says the add-on did not report the page.
        self.assertEqual((desk.keys[len(keys):], desk.pastes[len(pastes):]), ([], []))
        self.assertTrue(said.endswith("This page is not one of them, or the add-on did not report it. Use the page's "
                                      "own button."), said)
        self.assertIsNone(actor.runtime.pending)
        # The bridge now counts the add-on gone until it polls again (bridge/dead-poll-and-stale-connection): the same
        # refusal comes at once, without waiting for it again. Shown without a clock (a wall-clock bound fails on a
        # loaded machine; the review of 2026-11-25, R10): the add-on is not asked again, so nothing waits on it.
        with mock.patch.object(self.bridge, "snapshot", wraps=self.bridge.snapshot) as asked:
            self.assertEqual(actor.accept("send it"), said)
        asked.assert_not_called()
        self.assertFalse(self.bridge.connected)
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual((box.text, box.enters), ("Hello there", 0))
        self.assertEqual((desk.keys[len(keys):], desk.pastes[len(pastes):]), ([], []))


if __name__ == "__main__":
    unittest.main()
