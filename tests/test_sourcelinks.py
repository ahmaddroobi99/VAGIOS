"""Saved summaries name their sources: each page's web address, read when it was summarized (voice_os.pagecontrol
read_address, voice_os.codehelp, voice_os.makefiles). A fake Firefox with an address bar and a fake clipboard; no
real keys, clipboard or browser."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tests.test_autonomy import Scripted
from tests.test_browse import NOTES, BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from voice_os.bridge import BridgedScreen, Snapshot
from voice_os.cancel import CancelToken
from voice_os.copying import PLACEHOLDER
from voice_os.pagecontrol import read_address, source_link
from tests.grants import with_grant

URL = "https://example.org/install-notes?lang=en"


class AddressDesk(BrowserDesk):
    """Firefox whose address bar holds each tab's address: Ctrl+L focuses and selects it, Ctrl+Insert copies the
    selection, Escape leaves it. The clipboard can be saved and put back like the real one."""

    def __init__(self, tabs, addresses):
        super().__init__(tabs)
        self.addresses = dict(addresses)
        self.restored: list[str] = []
        self.copies = True
        self.unreadable = False

    def key(self, combo):
        if combo == "ctrl+Insert" and self.address and self.copies:
            self.keys.append(combo)
            self.clipboard = self.addresses.get(self.tabs_titles[self.tab], "")
            return
        super().key(combo)
        if combo == "Escape":
            self.address = False

    def save_clipboard(self):
        return None if self.unreadable else ("text", self.clipboard.encode())

    def restore_clipboard(self, saved):
        self.clipboard = saved[1].decode()
        self.restored.append(self.clipboard)


def _summarizing(desk, answer="It explains how to install the program."):
    model = Scripted(answer, answer, answer)
    actor = _actor(desk, screen=BrowserScreen(desk, {"Install notes": NOTES, "Second page": NOTES}), agent_model=model)
    home = Path(tempfile.mkdtemp())
    (home / "Documents").mkdir()
    actor.runtime.home = home
    return actor, home


class SavedSourceTests(unittest.TestCase):
    def test_each_summary_keeps_its_address_and_the_file_has_title_address_summary_blocks(self):
        desk = AddressDesk(["Install notes", "Second page"], {"Install notes": URL,
                                                             "Second page": "https://example.org/two?token=abc&q=x"})
        actor, home = _summarizing(desk)
        self.assertEqual(actor.accept("summarize this page"), "Install notes. It explains how to install the program.")
        # The address bar was read with the copy key that means nothing to a terminal, then left.
        self.assertEqual(desk.keys, ["ctrl+l", "ctrl+Insert", "Escape"])
        self.assertEqual((desk.clipboard, desk.restored), ("saved clipboard", ["saved clipboard"]))
        desk.key("ctrl+Page_Down")
        actor.accept("summarize this page")
        self.assertIn("Say approve to", actor.accept("save the summary to a text file called install sources"))
        said = actor.accept("approve")
        self.assertEqual(said, "Made the file install-sources.txt in Documents with 2 summaries and their web addresses.")
        saved = (home / "Documents" / "install-sources.txt").read_text(encoding="utf-8")
        self.assertEqual(saved, f"Install notes\n{URL}\nIt explains how to install the program.\n\n"
                                "Second page\nhttps://example.org/two?q=x\nIt explains how to install the program.\n")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        # Addresses go to the file, not to the audit log.
        self.assertNotIn("example.org", str(actor.runtime.audit.records))

    def test_an_address_bar_that_gives_no_address_saves_the_summary_without_one_and_says_so(self):
        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.copies = False
        actor, home = _summarizing(desk)
        self.assertTrue(actor.accept("summarize this page").startswith("Install notes. It explains"))
        # No Escape: with nothing copied, where the keyboard is is not known.
        self.assertEqual(desk.keys, ["ctrl+l", "ctrl+Insert"])
        self.assertEqual(desk.clipboard, "saved clipboard")
        self.assertIn("Say approve to", actor.accept("save the summary to a text file called notes"))
        said = actor.accept("approve")
        self.assertEqual(said, "Made the file notes.txt in Documents with 1 summary. Its web address could not be read, "
                               "so the file has none.")
        saved = (home / "Documents" / "notes.txt").read_text(encoding="utf-8")
        self.assertEqual(saved, "Install notes\n(web address not read)\nIt explains how to install the program.\n")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_page_text_copied_instead_of_an_address_is_not_taken_for_one(self):
        desk = AddressDesk(["Install notes"], {"Install notes": "Run the installer once."})
        actor, _home = _summarizing(desk)
        actor.accept("summarize this page")
        self.assertEqual(actor.runtime.notes["summary_url"], "")
        self.assertEqual(desk.clipboard, "saved clipboard")
        self.assertNotIn("Escape", desk.keys)

    def test_no_key_reaches_a_window_that_is_not_firefox_in_front(self):
        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.lose_focus_on = "ctrl+l"
        actor, _home = _summarizing(desk)
        actor.accept("summarize this page")
        # Focus went to another window after Ctrl+L: the copy key was never pressed, the clipboard is as it was.
        self.assertEqual(desk.keys, ["ctrl+l"])
        self.assertEqual((desk.clipboard, actor.runtime.notes["summary_url"]), ("saved clipboard", ""))

        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.activate(desk.panel)
        ctx = SimpleNamespace(desktop=desk, screen=None, cancel=CancelToken())
        self.assertEqual(read_address(ctx, desk.wid), ("", "Firefox was not in front"))
        self.assertEqual((desk.keys, desk.clipboard), ([], "saved clipboard"))

    def test_a_clipboard_that_cannot_be_read_is_left_alone_and_no_key_is_pressed(self):
        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.unreadable = True
        desk.activate(desk.wid)
        ctx = SimpleNamespace(desktop=desk, screen=None, cancel=CancelToken())
        self.assertEqual(read_address(ctx, desk.wid), ("", "the clipboard could not be read, so I left it alone"))
        self.assertEqual((desk.keys, desk.clipboard), ([], "saved clipboard"))

    def test_the_clipboard_comes_back_even_when_the_copy_fails_part_way(self):
        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.activate(desk.wid)

        def broken(_text):
            raise OSError("xclip is gone")

        desk.set_clipboard_text = broken
        ctx = SimpleNamespace(desktop=desk, screen=None, cancel=CancelToken())
        self.assertEqual(read_address(ctx, desk.wid), ("", "the address bar could not be read"))
        self.assertEqual((desk.restored, desk.keys), (["saved clipboard"], []))
        self.assertNotEqual(desk.clipboard, PLACEHOLDER)

    def test_the_bridge_add_on_gives_the_address_without_any_key(self):
        desk = AddressDesk(["Install notes"], {"Install notes": URL})
        desk.activate(desk.wid)
        desk.wm_class = lambda wid: "navigator firefox_firefox"
        bridge = SimpleNamespace(connected=True, snapshot=lambda timeout=2.0: Snapshot(
            "https://example.org/from-the-add-on", "Install notes", 10, 100, 1, ()))
        ctx = SimpleNamespace(desktop=desk, screen=BridgedScreen(BrowserScreen(desk, {}), bridge, desk), cancel=CancelToken())
        self.assertEqual(read_address(ctx, desk.wid), ("https://example.org/from-the-add-on", ""))
        self.assertEqual(desk.keys, [])
        # A report about another tab is not this page's address: the address bar is read instead.
        bridge.snapshot = lambda timeout=2.0: Snapshot("https://elsewhere.example", "Other tab", 10, 100, 1, ())
        self.assertEqual(read_address(ctx, desk.wid), (URL, ""))

    @with_grant("file_write")
    def test_the_report_keeps_the_addresses_too(self):
        from voice_os import report

        with tempfile.TemporaryDirectory() as folder:
            old = report.REPORTS
            report.REPORTS = Path(folder)
            self.addCleanup(setattr, report, "REPORTS", old)
            ctx = SimpleNamespace(notes={"reports": [("Old entry", "Kept before addresses."), ("Page", "Said.", URL)]})
            self.assertEqual(report.run_read_report({}, ctx), "Report of 2 pages. 1, Old entry: Kept before addresses. "
                                                              "2, Page: Said.")
            report.run_save_report({}, ctx)
            text = Path(ctx.notes["saved_report"]).read_text(encoding="utf-8")
        self.assertIn(f"## Page\n\n{URL}\n\nSaid.", text)
        self.assertIn("## Old entry\n\nKept before addresses.", text)


class LinkTests(unittest.TestCase):
    def test_only_plain_web_addresses_are_kept_and_private_parts_are_dropped(self):
        cases = {
            "https://www.youtube.com/watch?v=AAAAAAAAAAA&t=10": "https://www.youtube.com/watch?v=AAAAAAAAAAA&t=10",
            "https://user:pw@Example.com:8443/a?access_token=x&q=robots#top": "https://example.com:8443/a?q=robots#top",
            "https://s3.example.com/o?X-Amz-Credential=a&X-Amz-Signature=b&author=me": "https://s3.example.com/o?author=me",
            "https://example.com/callback#access_token=abc&state=1": "https://example.com/callback#state=1",
            "  https://arxiv.org/abs/2401.00001\n": "https://arxiv.org/abs/2401.00001",
        }
        for text, link in cases.items():
            with self.subTest(text=text):
                self.assertEqual(source_link(text), link)
        for text in ("about:blank", "file:///home/ahmad/notes.html", "robots are cool", "https://a.com/x y",
                     "https://example.com/sk-ABCDEFGHIJKLMNOPQRSTUVWX", "https://example.com:99999/", PLACEHOLDER, ""):
            with self.subTest(text=text):
                self.assertEqual(source_link(text), "")


class SecretAddressTests(unittest.TestCase):
    """S3 2026-11-11 memory/sanitizer-blocklist-gaps: an address that is itself a credential (a webhook, a reset or
    sign-in link's key in the path) was kept whole next to a summary and in the memory file."""

    SECRET = ("https://hooks.slack.com/services/T0000AAAA/B0000BBBB/XXXXxxxxXXXXxxxxXXXXxxxx",
              "https://discord.com/api/webhooks/123456789012345678/AbCdEfGhIjKlMnOpQrStUvWxYz0123456789",
              "https://outlook.webhook.office.com/webhookb2/0123abcd-ffff/IncomingWebhook/abc",
              "https://example.org/reset-password/0123456789abcdef0123456789abcdef",
              "https://example.org/auth/magic-link/abcdefghij0123456789",
              "https://example.org/files/AbCdEfGh12345678IjKlMnOp/view",
              "https://ci.example.org/webhooks/9f8e7d6c5b4a/trigger")
    PLAIN = ("https://en.wikipedia.org/wiki/COVID-19_pandemic_in_the_United_Kingdom",
             "https://github.com/ahmad/repo/commit/0123456789abcdef0123456789abcdef01234567",
             "https://docs.github.com/en/webhooks/about-webhooks",
             "https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token",
             "https://stackoverflow.com/questions/12345678/how-do-i-verify-a-token",
             "https://example.com/login", "https://arxiv.org/abs/2106.09685", URL)

    def test_an_address_that_is_a_credential_is_not_kept_and_ordinary_ones_are(self):
        for text in self.SECRET:
            with self.subTest(text=text):
                self.assertEqual(source_link(text), "")
        for text in self.PLAIN:
            with self.subTest(text=text):
                self.assertEqual(source_link(text), text)

    def test_a_summary_of_a_webhook_page_is_saved_without_its_address(self):
        webhook = self.SECRET[0]
        desk = AddressDesk(["Install notes"], {"Install notes": webhook})
        actor, home = _summarizing(desk)
        actor.accept("summarize this page")
        actor.accept("save the summary to a text file called hook notes")
        actor.accept("approve")
        saved = (home / "Documents" / "hook-notes.txt").read_text(encoding="utf-8")
        self.assertNotIn("hooks.slack.com", saved)
        self.assertIn("It explains how to install the program.", saved)
        self.assertNotIn("XXXXxxxx", repr(actor.runtime.notes))


if __name__ == "__main__":
    unittest.main()
