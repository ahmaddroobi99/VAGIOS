"""Writing into a chat or document page (voice_os.sites.PageDraft): where it clicks, and which page it trusts.

The text field is clicked only where the bridge add-on reports one, on a page whose address is the site's own
host; without the add-on nothing is clicked (s2-pagedraft-blind-fraction-click). A fake desktop and a fake add-on
report; nothing here reaches the real screen or browser.
"""

from __future__ import annotations

import unittest

from tests.test_m1 import Desk
from voice_os.approvals import Broker
from voice_os.authgate import EffectLog, Gateway
from voice_os.bridge import Element, Snapshot
from voice_os.sites import SITES, PageDraft, field_point


def _page(url: str, *elements: Element) -> Snapshot:
    # The page's view starts at the window's top left corner, one CSS pixel to one screen pixel.
    return Snapshot(url, "Claude", 0.0, 0.0, 1.0, tuple(elements), view_width=800.0, view_height=600.0)


FIELD = Element("textbox", "Write your prompt to Claude", 100.0, 520.0, 600.0, 40.0, False)
# A bar over the place the old code clicked blindly (field_point("claude", 800, 600)).
DISCARD = Element("button", "Discard draft", 200.0, 440.0, 100.0, 60.0, False)


class Pages:
    """The add-on's reports, one per read; the last one repeats."""

    def __init__(self, *reports: Snapshot | None) -> None:
        self.reports = list(reports)
        self.reads = 0

    def page_snapshot(self, _wid: int) -> Snapshot | None:
        self.reads += 1
        return self.reports.pop(0) if len(self.reports) > 1 else self.reports[0]


class SitePages:
    """The add-on's report for whichever known page the front window shows: its address, and a text field at the
    bottom of the view for chat pages (Claude, Grok, ChatGPT) and in the middle for Gmail's message, none for Google
    Docs' canvas. For actors in other test files whose desks change the window title."""

    PAGES = {
        "Claude": ("https://claude.ai/new", (FIELD,)),
        "Grok": ("https://grok.com/", (FIELD,)),
        "ChatGPT": ("https://chatgpt.com/", (FIELD,)),
        "Gmail": ("https://mail.google.com/mail/u/0/", (Element("textbox", "Message Body", 150.0, 250.0, 400.0, 100.0,
                                                                 False),)),
        "Google Docs": ("https://docs.google.com/document/u/0/", ()),
    }

    def __init__(self, desk: Desk) -> None:
        self.desk = desk

    def page_snapshot(self, wid: int) -> Snapshot | None:
        title = self.desk.title(wid)
        for token, (url, elements) in self.PAGES.items():
            if token in title:
                return _page(url, *elements)
        return None


class DraftDesk(Desk):
    def __init__(self, title: str = "Claude — Mozilla Firefox") -> None:
        super().__init__()
        self.wid = self.add("firefox", title, width=800, height=600)
        self.activate(self.wid)
        self.keys: list[str] = []
        self.clicks: list[tuple[int, int, int | None]] = []
        self.points: list[tuple[int, int]] = []
        self.pastes: list[str] = []

    def key(self, combo: str) -> None:
        self.keys.append(combo)

    def click(self, x: int, y: int, window: int | None = None) -> None:
        self.clicks.append((x, y, window))

    def point(self, x: int, y: int, window: int | None = None) -> None:
        self.points.append((x, y))

    def paste_text(self, text: str) -> bool:
        self.pastes.append(text)
        return True


def _draft(desk: DraftDesk, pages: Pages | None) -> PageDraft:
    draft = PageDraft(desk, gateway=Gateway(Broker(), effects=EffectLog.memory()))
    draft.screen = pages
    return draft


def _inside(point: tuple[int, int, int | None], element: Element) -> bool:
    return element.x <= point[0] < element.x + element.width and element.y <= point[1] < element.y + element.height


class FieldTests(unittest.TestCase):
    def test_a_button_at_the_usual_spot_is_not_clicked_and_the_reported_field_is(self):
        self.assertTrue(_inside((*field_point("claude", 800, 600), None), DISCARD))
        desk = DraftDesk()
        draft = _draft(desk, Pages(_page("https://claude.ai/new", DISCARD, FIELD)))
        said = draft.start_on("claude")
        self.assertEqual(said.said, "Writing in Claude. I clicked the text field. I will not press Enter.")
        self.assertTrue(desk.clicks)
        self.assertFalse(any(_inside(click, DISCARD) for click in desk.clicks), desk.clicks)
        self.assertTrue(all(_inside(click, FIELD) for click in desk.clicks), desk.clicks)
        # The pointer went to the field first, and the press came after the page was read again there.
        self.assertEqual(desk.points, [(400, 540)])
        self.assertEqual(draft.insert("hello there").said, "Typed into Claude. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertTrue(all("return" not in key.casefold() and "enter" not in key.casefold() for key in desk.keys))

    def test_without_the_add_on_nothing_is_clicked_and_the_person_is_told(self):
        desk = DraftDesk()
        draft = _draft(desk, None)
        said = draft.start_on("claude")
        self.assertEqual(said.said,
                         "Writing in Claude. Click the text field if the cursor is not there. I will not press Enter.")
        result = draft.insert("hello there")
        self.assertEqual(result.said, "Typed where the cursor was in Claude. I cannot read the page back.")
        self.assertIn("no field clicked", result.evidence)
        self.assertEqual((desk.clicks, desk.keys, desk.pastes), ([], [], ["Hello there"]))

    def test_a_page_that_reports_no_text_field_is_not_clicked(self):
        desk = DraftDesk()
        draft = _draft(desk, Pages(_page("https://claude.ai/new", DISCARD)))
        self.assertIn("Click the text field if the cursor is not there", draft.start_on("claude").said)
        self.assertEqual((desk.clicks, desk.keys), ([], []))

    def test_a_page_at_another_host_is_never_clicked_or_written_into(self):
        # The title says Claude; the address the add-on reads says otherwise.
        desk = DraftDesk()
        draft = _draft(desk, Pages(_page("https://claude.ai.example.net/new", FIELD)))
        self.assertIsNone(draft.focused_site())
        self.assertIsNone(draft.start())
        said = draft.start_on("claude")
        self.assertEqual(said.said, "Writing in Claude. I could not click the text field. I will not press Enter.")
        result = draft.insert("hello there")
        self.assertEqual(result.said, "I could not aim the text field in Claude.")
        self.assertEqual((desk.clicks, desk.pastes), ([], []))
        # A page with no field of its own (Wikipedia) is not written into at another host either.
        desk = DraftDesk("Wikipedia — Mozilla Firefox")
        draft = _draft(desk, Pages(_page("https://wikipedia.org.example.net/wiki/X")))
        draft.start_on("wikipedia")
        self.assertEqual(draft.insert("hello").said, "Wikipedia is not in focus.")
        self.assertEqual(desk.pastes, [])

    def test_a_field_that_moved_after_the_pointer_went_there_is_not_pressed(self):
        desk = DraftDesk()
        moved = Element("textbox", "Write your prompt to Claude", 100.0, 300.0, 600.0, 40.0, False)
        draft = _draft(desk, Pages(_page("https://claude.ai/new", FIELD), _page("https://claude.ai/new", DISCARD, moved)))
        self.assertIn("I could not click the text field", draft.start_on("claude").said)
        self.assertEqual(desk.points, [(400, 540)])
        self.assertEqual(desk.clicks, [])

    def test_the_site_comes_from_the_address_when_the_add_on_reports_it(self):
        from voice_os.sites import site_at

        self.assertIs(site_at("https://claude.ai/chat/1"), SITES["claude"])
        self.assertIsNone(site_at("http://claude.ai/"))
        self.assertIsNone(site_at("https://claude.ai.example.net/"))
        desk = DraftDesk("Kalman filter - Wikipedia — Mozilla Firefox")
        draft = _draft(desk, Pages(_page("https://claude.ai/new", FIELD)))
        self.assertIs(draft.focused_site(), SITES["claude"])


if __name__ == "__main__":
    unittest.main()
