"""The Firefox add-on install path, hardened (security batch sec-s2-addon-install-hardening, 2026-11-11).

- Installing an add-on is tier 3 ("approve submit"), as installing a VS Code extension is: both download third-party
  code and run it.
- The install prompt is clicked only when it is a prompt window of the throwaway profile whose heading names the
  approved add-on, and only on its OCR-read "Add" beside "Cancel": never the page, never a blue shape by geometry.
- allowed_page refuses a URL a browser would read differently from urlparse: backslashes, whitespace, control
  characters, userinfo, a port, anything but the exact host addons.mozilla.org.
- safe_profile is an allowlist: a profile folder strictly inside the project's state folder, never another place.

Fakes only: no Firefox is started, no profile outside a temporary folder is read or written.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from voice_os.amo import Addon
from voice_os.cancel import CancelToken
from voice_os.extension import (
    ActionError,
    ExtensionInstaller,
    allowed_page,
    is_daily_firefox_pid,
    names_addon,
    safe_profile,
)
from voice_os.installcap import browser_capabilities, browser_planner
from voice_os.paths import STATE
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.screen import Shot, Word, find_photon_buttons
from tests.test_m1 import Desk

PAGE = "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/"
FILE = "https://addons.mozilla.org/firefox/downloads/file/1/ublock_origin.xpi"
GUID = "uBlock0@raymondhill.net"


def listed() -> Addon:
    return Addon("uBlock Origin", "ublock-origin", GUID, PAGE, FILE, "Raymond Hill")


def picture(*boxes: tuple[int, int, int, int], size: tuple[int, int] = (1280, 820)) -> bytes:
    """A white PNG with Photon-blue filled rectangles (left, top, width, height): buttons find_photon_buttons sees."""
    from PIL import Image

    image = Image.new("RGB", size, (255, 255, 255))
    for left, top, width, height in boxes:
        for y in range(top, top + height):
            for x in range(left, left + width):
                image.putpixel((x, y), (0, 96, 223))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def line(number: int, *texts: tuple[str, int], top: int) -> list[Word]:
    return [Word(text, left, top, 10 * len(text), 22, 92, (1, 1, number)) for text, left in texts]


@lru_cache(maxsize=None)
def _buttons(png: bytes) -> tuple[Word, ...]:
    return tuple(find_photon_buttons(png))


class Seen(Shot):
    """A Shot whose blue buttons are found once: _settle looks at the same fake picture many times."""

    def buttons(self) -> list[Word]:
        return list(_buttons(self.picture))


class Clock:
    """time.time and time.sleep for the installer: sleeping moves the clock, so a 40 s loop ends at once."""

    def __init__(self) -> None:
        self.now = 1000.0

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Screens:
    """Each window's words and picture."""

    def __init__(self, shots: dict[int, Shot]) -> None:
        self.shots = shots

    def shot(self, wid: int) -> Shot:
        return self.shots.get(wid, Seen([], b""))

    def words(self, wid: int) -> list[Word]:
        return self.shot(wid).words


class SettleCase(unittest.TestCase):
    """A fake throwaway Firefox for _settle: its window, clicks recorded, the clock and the page address faked."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = Path(folder.name) / "profile"
        self.profile.mkdir()
        self.desk = Desk()
        self.main = self.desk.add("firefox", "uBlock Origin – Get this Extension for Firefox", width=1280, height=820)
        self.desk.geometry = lambda wid: (40, 30, 1280, 820) if wid == self.main else (700, 120, 520, 420)
        self.desk.activate = lambda _wid: None
        self.clicks: list[tuple[str, int, int]] = []
        self.desk.click = lambda x, y, window=None: self._clicked("screen", x, y)
        self.desk.click_word = lambda _wid, word: self._clicked("word", word.cx, word.cy)
        # The page is the listing on addons.mozilla.org unless a test says otherwise.
        for patcher in (patch("voice_os.extension.time", Clock()),
                        patch("voice_os.extension.DEBUG", Path(folder.name) / "debug"),
                        patch("voice_os.pagecontrol.read_address", return_value=(PAGE, ""), create=True)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _clicked(self, kind: str, x: int, y: int) -> None:
        self.clicks.append((kind, x, y))
        if self.install_on_click:
            (self.profile / "extensions.json").write_text(json.dumps(
                {"addons": [{"id": GUID, "type": "extension", "userDisabled": False, "appDisabled": False}]}),
                encoding="utf-8")

    install_on_click = False

    def _installer(self, shots: dict[int, Shot], prompt: int | None) -> ExtensionInstaller:
        installer = ExtensionInstaller(self.desk, Screens(shots), lambda _text: None, profile=str(self.profile))
        installer.wid = self.main
        installer._find_prompt = lambda: prompt  # type: ignore[method-assign]
        return installer

    def _prompt(self, heading: list[Word], buttons: list[Word], blue: tuple[int, int, int, int] | None = None) -> Shot:
        return Seen(heading + buttons, picture(blue, size=(520, 420)) if blue else picture(size=(520, 420)))


class SettleTests(SettleCase):
    """_settle after the page's Add to Firefox click: what it clicks, with and without a prompt."""

    def test_with_no_prompt_a_blue_log_in_button_on_the_page_is_not_clicked(self):
        # The page shows a blue "Log in" at the top right and no prompt window is open.
        page = Seen(line(1, ("Log", 1130), ("in", 1165), top=40), picture((1110, 30, 120, 40)))
        installer = self._installer({self.main: page}, prompt=None)
        with self.assertRaises(ActionError) as caught:
            installer._settle(listed())
        self.assertEqual(str(caught.exception), "uBlock Origin was not installed.")
        self.assertEqual(self.clicks, [])

    def test_with_no_prompt_an_add_and_cancel_pair_on_the_page_is_not_clicked(self):
        # Words on the page itself ("Add" right of "Cancel") are not the install prompt.
        page = Seen(line(1, ("Cancel", 600), ("Add", 700), top=300), picture())
        installer = self._installer({self.main: page}, prompt=None)
        with self.assertRaises(ActionError):
            installer._settle(listed())
        self.assertEqual(self.clicks, [])

    def test_a_prompt_naming_another_add_on_is_not_clicked(self):
        prompt = self._prompt(line(1, ("Add", 30), ("uBlock", 80), ("Origin", 150), ("Lite?", 220), top=30),
                              line(2, ("Cancel", 300), ("Add", 400), top=360))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        with self.assertRaises(ActionError):
            installer._settle(listed())
        self.assertEqual(self.clicks, [])

    def test_a_prompt_that_names_nothing_is_not_clicked(self):
        prompt = self._prompt(line(1, ("Allow", 30), ("this", 100), ("site?", 160), top=30),
                              line(2, ("Cancel", 300), ("Add", 400), top=360))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        with self.assertRaises(ActionError):
            installer._settle(listed())
        self.assertEqual(self.clicks, [])

    def test_a_named_prompt_with_no_add_word_is_not_clicked_by_its_blue_shape(self):
        # OCR did not read the white-on-blue Add: the rightmost blue box is not clicked by geometry.
        prompt = self._prompt(line(1, ("Add", 30), ("uBlock", 80), ("Origin?", 150), top=30),
                              line(2, ("Cancel", 300), top=360), blue=(390, 350, 90, 40))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        with self.assertRaises(ActionError):
            installer._settle(listed())
        self.assertEqual(self.clicks, [])

    def test_the_prompt_naming_the_approved_add_on_is_clicked_on_its_add(self):
        self.install_on_click = True
        prompt = self._prompt(line(1, ("Add", 30), ("uBlock", 80), ("Origin?", 150), top=30),
                              line(2, ("Cancel", 300), ("Add", 400), top=360), blue=(390, 350, 90, 40))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        installer._settle(listed())
        # One absolute click on the prompt's Add: window origin 700,120 plus the word's center 415,371.
        self.assertEqual(self.clicks, [("screen", 700 + 400 + 15, 120 + 360 + 11)])


class TierTests(unittest.TestCase):
    def _actor(self) -> tuple[Actor, list[str]]:
        calls: list[str] = []

        class Installer:
            def install_addon(self, item: Addon) -> str:
                calls.append(item.name)
                return f"{item.name} is installed."

        planner = browser_planner(chooser=lambda _query: listed())
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log())
        actor.runtime.addon_stash = planner.stash
        actor.runtime.installer = Installer()
        return actor, calls

    def test_an_add_on_install_is_tier_three_as_a_vs_code_extension_install_is(self):
        arguments = {"query": "ublock origin", "name": "uBlock Origin", "slug": "ublock-origin", "guid": GUID,
                     "publisher": "Raymond Hill", "profile": str(STATE / "firefox-m3-profile")}
        self.assertEqual(CAPABILITIES["install_option"].tier, 3)
        self.assertEqual(tier_for("install_extension", arguments, browser_capabilities()), 3)

    def test_approve_does_not_install_and_approve_submit_does(self):
        actor, calls = self._actor()
        said = actor.accept("download the ublock origin extension")
        self.assertEqual(said, "Say approve submit to install uBlock Origin by Raymond Hill.")
        actor.accept("approve")
        self.assertEqual(calls, [])
        self.assertEqual(actor.accept("approve submit"), "uBlock Origin is installed.")
        self.assertEqual(calls, ["uBlock Origin"])

    def test_the_old_engine_reminds_approve_submit_for_an_install(self):
        from voice_os.engine import Engine

        installed: list[str] = []

        class Installer:
            def install_addon(self, item: Addon) -> str:
                installed.append(item.name)
                return f"{item.name} is installed."

        from voice_os.session import Session
        from tests.test_voice_os import FakeDesktop, NoA11y

        with tempfile.TemporaryDirectory() as folder, patch("voice_os.engine.choose", lambda _query: listed()):
            engine = Engine(lambda _text: None, desktop=FakeDesktop(), installer=Installer(), a11y=NoA11y(),
                            session=Session.load(Path(folder) / "session.json"), screen=None, effects=memory_log())
            engine.handle("computer download extension you block origin")
            self.assertEqual(engine.handle("make it all set", follow=True).say, "Say approve submit or reject.")
        self.assertEqual(installed, [])


class AllowedPageTests(unittest.TestCase):
    REFUSED = (
        "https://evil.example\\@addons.mozilla.org/x",
        "https://addons.mozilla.org\\@evil.example/x",
        "https://addons.mozilla.org/x\nhttps://evil.example/",
        "https://addons.mozilla.org/x\rhttps://evil.example/",
        "https://addons.mozilla.org/x\thttps://evil.example/",
        "https://addons.mozilla.org/x https://evil.example/",
        " https://addons.mozilla.org/x",
        "https://addons.mozilla.org/x\x00",
        "https://addons.mozilla.org/x\x7f",
        "https://user@addons.mozilla.org/x",
        "https://user:pass@addons.mozilla.org/x",
        "https://addons.mozilla.org:8443/x",
        "https://addons.mozilla.org./x",
        "https://addons.mozilla.org\u3002/x",
        "https://addons.mozilla.org/\u202ex",
        "http://addons.mozilla.org/x",
        "https://evil.example/addons.mozilla.org",
        "",
    )

    def test_urls_a_browser_reads_differently_are_refused(self):
        for url in self.REFUSED:
            with self.subTest(url=url):
                self.assertFalse(allowed_page(url))

    def test_the_listing_and_the_file_are_allowed(self):
        self.assertTrue(allowed_page(PAGE))
        self.assertTrue(allowed_page(FILE))
        self.assertTrue(allowed_page("https://addons.mozilla.org/en-US/firefox/search/?q=ublock+origin"))

    def test_nothing_is_typed_for_a_backslash_url(self):
        desk = Desk()
        wid = desk.add("firefox", "Add-ons for Firefox", width=1280, height=820)
        typed: list[str] = []
        desk.activate = lambda _wid: None
        desk.active_window = lambda: SimpleNamespace(id=wid)
        desk.key = lambda key: typed.append(key)
        desk.type_text = lambda text: typed.append(text)
        installer = ExtensionInstaller(desk, None, lambda _text: None, profile=safe_profile(None))
        installer.wid = wid
        with self.assertRaises(ActionError):
            installer._go("https://evil.example\\@addons.mozilla.org/x")
        self.assertEqual(typed, [])


class SafeProfileTests(unittest.TestCase):
    def test_other_daily_firefox_roots_are_refused(self):
        home = Path.home()
        for place in (
            home / ".config/mozilla/firefox/abc.default-release",
            home / ".var/app/org.mozilla.firefox/.mozilla/firefox/abc.default-release",
            home / "snap/firefox/common/.mozilla/firefox/abc.default",
            home / ".mozilla/firefox/abc.default",
            Path("/tmp/voice-os-throwaway"),
            home,
        ):
            with self.subTest(place=place):
                self.assertIsNone(safe_profile(str(place)))

    def test_only_a_folder_inside_the_state_folder_is_a_throwaway_profile(self):
        self.assertEqual(safe_profile(None), str((STATE / "firefox-m3-profile").resolve()))
        self.assertEqual(safe_profile(str(STATE / "firefox-other")), str((STATE / "firefox-other").resolve()))
        self.assertIsNone(safe_profile(str(STATE)))
        self.assertIsNone(safe_profile(str(STATE / ".." / "firefox-m3-profile")))

    def test_a_link_inside_the_root_to_a_folder_outside_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "state"
            outside = Path(folder) / "daily.default-release"
            root.mkdir()
            outside.mkdir()
            (root / "firefox-link").symlink_to(outside)
            with patch("voice_os.extension.PROFILE_ROOT", root, create=True):
                self.assertIsNone(safe_profile(str(root / "firefox-link")))
                self.assertEqual(safe_profile(str(root / "firefox-real")), str((root / "firefox-real").resolve()))

    def test_the_planner_refuses_another_root_before_looking_anything_up(self):
        looked: list[str] = []
        planner = browser_planner(profile=str(Path.home() / ".config/mozilla/firefox/abc.default-release"),
                                  chooser=lambda query: looked.append(query) or listed())
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log())
        self.assertEqual(actor.accept("download extension ublock origin"),
                         "I will not install into the daily Firefox profile.")
        self.assertEqual(looked, [])
        self.assertIsNone(actor.runtime.pending)

    def test_a_firefox_running_another_root_is_protected(self):
        command = b"/usr/bin/firefox\0--profile\0" + str(Path.home() / ".config/mozilla/firefox/x.default").encode()
        with patch("voice_os.extension.Path.read_bytes", return_value=command):
            self.assertTrue(is_daily_firefox_pid(424242))


class PromptHeadingTests(unittest.TestCase):
    """names_addon: only the heading "Add <exactly the name>?", on one line or wrapped onto the next."""

    def test_only_an_add_heading_with_exactly_the_name_counts(self):
        heading = line(1, ("Add", 30), ("uBlock", 80), ("Origin?", 150), top=30)
        self.assertTrue(names_addon(heading, "uBlock Origin"))
        for words, name in (
            (line(1, ("Add", 30), ("Evil", 80), ("Helper?", 130), top=30)
             + line(2, ("Read", 30), ("and", 80), ("modify", 120), ("Tabs", 190), top=120), "Tabs"),
            (line(1, ("uBlock", 30), ("Origin", 100), top=30), "uBlock Origin"),
            (line(1, ("uBlock", 30), ("Origin?", 100), top=30), "uBlock Origin"),
            (line(1, ("Add", 30), ("uBlock", 80), ("Origin", 150), top=30), "uBlock Origin"),
            (line(1, ("Please", 10), ("add", 30), ("uBlock", 80), ("Origin?", 150), top=30), "uBlock Origin"),
            (line(1, ("Add", 30), ("uBlock", 80), ("Origin", 150), ("Lite?", 220), top=30), "uBlock Origin"),
        ):
            with self.subTest(words=[word.text for word in words]):
                self.assertFalse(names_addon(words, name))

    def test_a_heading_wrapped_onto_the_next_line_counts(self):
        words = line(1, ("Add", 30), ("Tab", 80), ("Session", 120), top=30) + line(2, ("Manager?", 30), top=56)
        self.assertTrue(names_addon(words, "Tab Session Manager"))
        # Not when the first line already ended the heading, nor across a gap of other lines.
        self.assertFalse(names_addon(line(1, ("Add", 30), ("Tab?", 80), top=30) + line(2, ("Manager?", 30), top=56),
                                     "Tab Manager"))
        self.assertFalse(names_addon(line(1, ("Add", 30), ("Tab", 80), top=30) + line(2, ("It", 30), top=56)
                                     + line(3, ("Manager?", 30), top=82), "Tab Manager"))

    def test_only_two_lines_that_look_like_one_heading_are_joined(self):
        def at(text: str, left: int, top: int, number: int, height: int = 22) -> Word:
            return Word(text, left, top, 10 * len(text), height, 92, (1, 1, number))

        first = [at("Add", 30, 30, 1), at("Tab", 80, 30, 1), at("Session", 120, 30, 1)]
        self.assertTrue(names_addon(first + [at("Manager?", 30, 56, 2)], "Tab Session Manager"))
        for second, why in (
            ([at("Manager?", 30, 120, 2)], "far below"),
            ([at("Manager?", 200, 56, 2)], "another left edge"),
            ([at("Manager?", 30, 56, 2, height=40)], "another text size"),
            ([at("Manager?", 30, 10, 2)], "above"),
        ):
            with self.subTest(why=why):
                self.assertFalse(names_addon(first + second, "Tab Session Manager"))
        # A first line with a question mark anywhere is a whole sentence, not half a heading.
        asked = [at("Add?", 30, 30, 1), at("Tab", 80, 30, 1), at("Session", 120, 30, 1)]
        self.assertFalse(names_addon(asked + [at("Manager?", 30, 56, 2)], "Tab Session Manager"))


class PromptHeadingSettleTests(SettleCase):
    """_settle with the review's prompts: a permission line naming the add-on, and a wrapped heading."""

    def test_a_permission_line_naming_the_add_on_is_not_a_heading(self):
        tabs = Addon("Tabs", "tabs", GUID, PAGE, FILE, "Someone")
        prompt = self._prompt(line(1, ("Add", 30), ("Evil", 80), ("Helper?", 130), top=30)
                              + line(2, ("Read", 30), ("and", 80), ("modify", 120), ("Tabs", 190), top=120),
                              line(3, ("Cancel", 300), ("Add", 400), top=360))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        with self.assertRaises(ActionError):
            installer._settle(tabs)
        self.assertEqual(self.clicks, [])

    def test_a_wrapped_heading_naming_the_add_on_is_clicked(self):
        self.install_on_click = True
        manager = Addon("Tab Session Manager", "tab-session-manager", GUID, PAGE, FILE, "sienori")
        prompt = self._prompt(line(1, ("Add", 30), ("Tab", 80), ("Session", 120), top=30)
                              + line(2, ("Manager?", 30), top=56),
                              line(3, ("Cancel", 300), ("Add", 400), top=360))
        installer = self._installer({self.main: Seen([], picture()), 9: prompt}, prompt=9)
        installer._settle(manager)
        self.assertEqual(self.clicks, [("screen", 1115, 491)])

    def test_with_no_prompt_the_page_is_not_pressed_again_once_it_left_the_site(self):
        presses: list[str] = []
        installer = self._installer({self.main: Seen([], picture())}, prompt=None)
        installer._click_add_button = lambda: presses.append("add") or True  # type: ignore[method-assign]
        with patch("voice_os.pagecontrol.read_address", return_value=("https://evil.example/ublock-origin/", "")):
            with self.assertRaises(ActionError):
                installer._settle(listed())
        self.assertEqual(presses, [])


class FinalAddressTests(unittest.TestCase):
    """The page's final address is read before Add to Firefox is pressed."""

    def _download(self, address: tuple[str, str]) -> tuple[list[str], str]:
        desk = Desk()
        wid = desk.add("firefox", "uBlock Origin – Get this Extension for 🦊 Firefox", width=1280, height=820)
        desk.activate = lambda _wid: None
        presses: list[str] = []
        with tempfile.TemporaryDirectory() as folder:
            installer = ExtensionInstaller(desk, None, lambda _text: None, profile=folder)
            installer.wid = wid
            installer._go = lambda _url: None  # type: ignore[method-assign]
            installer._wait_addon_page = lambda _addon: True  # type: ignore[method-assign]
            installer._click_add_button = lambda: presses.append("add") or True  # type: ignore[method-assign]
            with patch("voice_os.pagecontrol.read_address", return_value=address), \
                    patch("voice_os.extension.DEBUG", Path(folder) / "debug"), \
                    patch("voice_os.extension.time", Clock()):
                try:
                    installer._download(listed())
                except ActionError as exc:
                    return presses, str(exc)
        return presses, ""

    def test_a_page_that_moved_off_the_site_is_not_pressed(self):
        presses, said = self._download(("https://evil.example/en-US/firefox/addon/ublock-origin/", ""))
        self.assertEqual(presses, [])
        self.assertEqual(said, "The page for uBlock Origin is not on addons.mozilla.org any more, "
                               "so I did not press Add to Firefox.")

    def test_an_unread_address_is_not_pressed(self):
        presses, said = self._download(("", "the clipboard cannot be read here"))
        self.assertEqual(presses, [])
        self.assertEqual(said, "I could not read the address of the page for uBlock Origin "
                               "(the clipboard cannot be read here), so I did not press Add to Firefox.")

    def test_the_address_is_read_again_before_each_try(self):
        desk = Desk()
        wid = desk.add("firefox", "uBlock Origin – Get this Extension for 🦊 Firefox", width=1280, height=820)
        desk.activate = lambda _wid: None
        tries: list[str] = []
        reads = iter([(PAGE, ""), ("https://evil.example/en-US/firefox/addon/ublock-origin/", ""), (PAGE, "")])
        with tempfile.TemporaryDirectory() as folder:
            installer = ExtensionInstaller(desk, None, lambda _text: None, profile=folder)
            installer.wid = wid
            installer._go = lambda url: tries.append(f"go {url}")  # type: ignore[method-assign]
            installer._wait_addon_page = lambda _addon: True  # type: ignore[method-assign]
            # The first try finds no button; the page has moved off the site before the second.
            installer._click_add_button = lambda: tries.append("add") and False  # type: ignore[method-assign]
            with patch("voice_os.pagecontrol.read_address", side_effect=lambda *_args: next(reads)), \
                    patch("voice_os.extension.DEBUG", Path(folder) / "debug"), \
                    patch("voice_os.extension.time", Clock()):
                with self.assertRaises(ActionError) as caught:
                    installer._download(listed())
        self.assertEqual(tries, [f"go {PAGE}", "add"])
        self.assertIn("is not on addons.mozilla.org any more", str(caught.exception))

    def test_the_listing_on_the_site_is_pressed(self):
        presses, said = self._download((PAGE, ""))
        self.assertEqual((presses, said), (["add"], ""))


class ProfileRootTests(unittest.TestCase):
    def test_only_a_firefox_folder_directly_in_the_state_folder_is_a_profile(self):
        for name in ("firefox-m3-profile", "firefox-test-profile"):
            with self.subTest(name=name):
                self.assertEqual(safe_profile(str(STATE / name)), str((STATE / name).resolve()))
        for place in (STATE / "backups", STATE / "debug", STATE / "backups" / "program", STATE / "profile",
                      STATE / "firefox-m3-profile" / "inner", STATE / "debug" / "firefox-x"):
            with self.subTest(place=place):
                self.assertIsNone(safe_profile(str(place)))

    def test_a_profile_outside_is_refused_with_its_true_reason(self):
        looked: list[str] = []
        planner = browser_planner(profile="/tmp/voice-os-elsewhere", chooser=lambda query: looked.append(query) or listed())
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log())
        self.assertEqual(actor.accept("download extension ublock origin"),
                         "I will only install into a throwaway Firefox profile: a folder named firefox- something "
                         "in the state folder.")
        self.assertEqual(looked, [])

    def test_the_profile_option_says_where_a_profile_may_be(self):
        import contextlib

        import voice_os.__main__ as cli

        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            cli.main(["--help"])
        self.assertIn("state/firefox-", " ".join(out.getvalue().split()))


if __name__ == "__main__":
    unittest.main()
