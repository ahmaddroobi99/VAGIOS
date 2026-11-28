"""Extension install waits for approve and stays off the daily Firefox profile."""

from __future__ import annotations

import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from voice_os.amo import Addon, AddonLookupError, choose
from voice_os.cancel import CancelToken
from voice_os.extension import (
    ExtensionInstaller,
    allowed_page,
    is_daily_firefox_pid,
    launch_command,
    prompt_point,
    safe_profile,
)
from voice_os.installcap import browser_capabilities, browser_planner, verify_install
from voice_os.paths import STATE
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import Runtime
from voice_os.screen import Word
from tests.test_m1 import Desk
from tests.test_pagedraft import SitePages
from tests.grants import with_grant

ROOT = Path(__file__).resolve().parents[1]
PAGE = "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/"
FILE = "https://addons.mozilla.org/firefox/downloads/file/1/ublock_origin.xpi"


def listed(**overrides) -> Addon:
    addon = Addon(
        "uBlock Origin",
        "ublock-origin",
        "uBlock0@raymondhill.net",
        PAGE,
        FILE,
        "Raymond Hill",
    )
    for key, value in overrides.items():
        setattr(addon, key, value)
    return addon


class MatchTests(unittest.TestCase):
    def test_two_exact_listings_are_not_a_choice(self):
        one = Addon("Example", "example", "a", PAGE, FILE, "A")
        two = Addon("Other", "example", "b", PAGE, FILE, "B")

        def fake_search(_query, limit=8):
            return [one, two]

        import voice_os.amo as amo

        original = amo.search
        amo.search = fake_search
        try:
            with self.assertRaises(AddonLookupError) as caught:
                choose("example")
        finally:
            amo.search = original
        self.assertIn("More than one extension matched", str(caught.exception))

    def test_prompt_click_is_an_absolute_screen_point(self):
        word = Word("Add", 380, 390, 32, 26, 95, (1, 1, 1), origin_x=718, origin_y=131)
        self.assertEqual(prompt_point(word, (0, 0)), (718 + 380 + 16, 131 + 390 + 13))
        bare = Word("Add", 395, 402, 2, 2, 95, (1, 1, 1))
        self.assertEqual(prompt_point(bare, (718, 131)), (1114, 534))


class ProfileTests(unittest.TestCase):
    def test_daily_profile_is_refused(self):
        daily = Path.home() / "snap/firefox/common/.mozilla/firefox/fygc09xh.default"
        self.assertIsNone(safe_profile(str(daily)))
        self.assertIsNone(safe_profile(str(Path.home() / ".mozilla/firefox/fygc09xh.default")))
        throwaway = safe_profile(None)
        self.assertIsNotNone(throwaway)
        self.assertTrue(str(throwaway).endswith("firefox-m3-profile"))
        self.assertNotIn("fygc09xh.default", str(throwaway))
        command = launch_command(str(throwaway))
        self.assertEqual(command[:3], ["firefox", "--no-remote", "--profile"])
        self.assertNotIn("301690", " ".join(command))
        self.assertNotIn("fygc09xh.default", " ".join(command))
        self.assertTrue(allowed_page(PAGE))
        self.assertFalse(allowed_page("https://example.com/addon"))
        self.assertFalse(allowed_page("file:///tmp/addon.xpi"))

    @with_grant("spawn")
    def test_open_refuses_the_daily_profile_before_launch(self):
        import voice_os.extension as extension

        launched = []
        original = extension.subprocess.Popen
        extension.subprocess.Popen = lambda *args, **kwargs: launched.append(args) or (_ for _ in ()).throw(AssertionError("launched"))
        try:
            installer = ExtensionInstaller(
                Desk(),
                None,
                lambda _text: None,
                profile=str(Path.home() / "snap/firefox/common/.mozilla/firefox/fygc09xh.default"),
            )
            with self.assertRaises(extension.ActionError):
                installer._open()
        finally:
            extension.subprocess.Popen = original
        self.assertEqual(launched, [])

    @with_grant("spawn")
    def test_throwaway_launch_starts_a_new_process_group(self):
        import voice_os.extension as extension

        calls = []

        def fake_popen(argv, **kwargs):
            calls.append((list(argv), kwargs))
            raise RuntimeError("stop before a window")

        original = extension.subprocess.Popen
        extension.subprocess.Popen = fake_popen
        folder = tempfile.TemporaryDirectory()
        original_debug = extension.DEBUG
        extension.DEBUG = Path(folder.name)

        class Quiet:
            def firefox_windows(self):
                return []

        root = patch("voice_os.extension.PROFILE_ROOT", Path(folder.name))
        root.start()
        try:
            installer = ExtensionInstaller(Quiet(), None, lambda _text: None, profile=str(Path(folder.name) / "firefox-profile"))
            with self.assertRaises(RuntimeError):
                installer._open()
        finally:
            root.stop()
            extension.subprocess.Popen = original
            extension.DEBUG = original_debug
            folder.cleanup()
        self.assertEqual(len(calls), 1)
        argv, kwargs = calls[0]
        self.assertIn("--profile", argv)
        self.assertNotIn("fygc09xh.default", " ".join(argv))
        self.assertTrue(kwargs.get("start_new_session"))


class ProcessIdentityTests(unittest.TestCase):
    def test_current_daily_profile_processes_are_protected_regardless_of_pid(self):
        daily = Path.home() / ".mozilla/firefox/new.default"
        for command in (
            ["/usr/bin/firefox", "--profile", str(daily)],
            ["/usr/bin/firefox", f"--profile={daily}"],
            ["/usr/bin/firefox", "-profile", str(daily)],
            ["/usr/bin/firefox", "-P", "default"],
            ["/usr/bin/firefox"],
            ["/usr/bin/firefox", "file:///home/user/stage-desk/index.html"],
        ):
            with self.subTest(command=command), patch(
                "voice_os.extension.Path.read_bytes", return_value=b"\0".join(part.encode() for part in command)
            ):
                self.assertTrue(is_daily_firefox_pid(424242))

    def test_a_recycled_historical_pid_is_decided_from_its_current_process(self):
        # A throwaway profile is a folder inside the state folder (safe_profile).
        throwaway = str(STATE / "firefox-voice-os-throwaway").encode()
        for command in (
            b"/usr/bin/python3\0script.py\0",
            b"/usr/bin/firefox\0--profile\0" + throwaway + b"\0",
            b"/usr/bin/firefox\0--profile=" + throwaway + b"\0",
        ):
            with self.subTest(command=command), patch("voice_os.extension.Path.read_bytes", return_value=command):
                self.assertFalse(is_daily_firefox_pid(301690))

    def test_unreadable_empty_and_invalid_process_identity_are_protected(self):
        with patch("voice_os.extension.Path.read_bytes", side_effect=PermissionError("unreadable")):
            self.assertTrue(is_daily_firefox_pid(424242))
        for command in (b"", b"\0", b"firefox\0--profile\0", b"firefox\0--profile=\0"):
            with self.subTest(command=command), patch("voice_os.extension.Path.read_bytes", return_value=command):
                self.assertTrue(is_daily_firefox_pid(424242))
        self.assertTrue(is_daily_firefox_pid(0))

    def test_cleanup_does_not_signal_a_process_whose_identity_cannot_be_read(self):
        installer = ExtensionInstaller(Desk(), None, lambda _text: None)
        installer.proc = SimpleNamespace(pid=424242, poll=lambda: None)
        with patch("voice_os.extension.Path.read_bytes", side_effect=PermissionError("unreadable")), patch(
            "voice_os.extension.os.getpgid", return_value=424242
        ), patch("voice_os.extension.os.killpg") as kill:
            installer._stop_ours()
        kill.assert_not_called()

    def test_a_prompt_cannot_be_selected_without_the_requested_profile_owner(self):
        desk = Desk()
        wid = desk.add("firefox", "Add extension", width=500, height=400)
        desk.firefox_windows = lambda: [wid]
        desk.pid = lambda _wid: 424242
        installer = ExtensionInstaller(desk, None, lambda _text: None, profile="/tmp/voice-os-throwaway")
        with patch("voice_os.extension._profile_pid", return_value=None), patch(
            "voice_os.extension.Path.read_bytes", return_value=b"firefox\0--profile\0/tmp/voice-os-throwaway\0"
        ):
            self.assertIsNone(installer._find_prompt())


class ClickTests(unittest.TestCase):
    def test_prompt_add_uses_an_absolute_click(self):
        desk = Desk()
        desk.clicks = []

        def click(x, y, window=None):
            desk.clicks.append((x, y, window))

        def click_word(window, _word):
            raise AssertionError(window)

        desk.click = click
        desk.click_word = click_word
        desk.geometry = lambda _wid: (718, 131, 535, 446)

        class Words:
            def words(self, _wid):
                return [
                    Word("Add", 40, 40, 32, 22, 90, (1, 1, 0), origin_x=718, origin_y=131),
                    Word("uBlock", 80, 40, 60, 22, 90, (1, 1, 0), origin_x=718, origin_y=131),
                    Word("Origin?", 150, 40, 60, 22, 90, (1, 1, 0), origin_x=718, origin_y=131),
                    Word("Cancel", 300, 390, 50, 26, 90, (1, 1, 1), origin_x=718, origin_y=131),
                    Word("Add", 380, 390, 32, 26, 90, (1, 1, 1), origin_x=718, origin_y=131),
                ]

            def shot(self, wid):
                from voice_os.screen import Shot

                return Shot(self.words(wid), b"")

        import voice_os.extension as extension

        folder = tempfile.TemporaryDirectory()
        original_debug = extension.DEBUG
        extension.DEBUG = Path(folder.name)
        try:
            installer = ExtensionInstaller(desk, Words(), lambda _text: None, profile=safe_profile(None))
            self.assertTrue(installer._click_prompt(5, listed()))
        finally:
            extension.DEBUG = original_debug
            folder.cleanup()
        self.assertEqual(len(desk.clicks), 1)
        x, y, window = desk.clicks[0]
        self.assertIsNone(window)
        self.assertEqual((x, y), (1114, 534))


class NoScreenshotKeptTests(unittest.TestCase):
    """A window read for its words leaves no picture on disk (AGENTS.md: no covert recording), and the add-on
    installer still finds its blue button in the same picture."""

    TSV = "level\tpage\tblock\tpar\tline\tword\tleft\ttop\twidth\theight\tconf\ttext\n"

    def setUp(self):
        from PIL import Image

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.debug = Path(folder.name) / "debug"
        self.shots: list[Path] = []
        # The page's "Add to Firefox" button: white words on Photon blue, which OCR does not read.
        picture = Image.new("RGB", (1280, 820), (255, 255, 255))
        for y in range(300, 340):
            for x in range(420, 760):
                picture.putpixel((x, y), (0, 96, 223))
        shots = self.shots

        def capture(_screen, _wid, path):
            path.parent.mkdir(parents=True, exist_ok=True)
            picture.save(path, format="PNG")
            shots.append(path)

        for patcher in (patch("voice_os.screen.DEBUG", self.debug, create=True),
                        patch("voice_os.extension.DEBUG", self.debug),
                        patch("voice_os.screen.Screen.capture", capture),
                        patch("voice_os.screen._frame_origin", return_value=(0, 0)),
                        patch("voice_os.extension.time.sleep", lambda _seconds: None)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _left(self) -> list[str]:
        kept = [path for path in self.shots if path.exists()]
        if self.debug.is_dir():
            kept += [path for path in self.debug.iterdir() if path.suffix == ".png"]
        return sorted({str(path) for path in kept})

    def test_reading_a_window_keeps_no_picture(self):
        from voice_os.screen import Screen

        tsv = self.TSV + "5\t1\t1\t1\t1\t1\t100\t160\t50\t16\t95\tInbox\n"
        with patch("voice_os.screen.ocr", return_value=tsv):
            words = Screen(Desk()).words(7)
        self.assertEqual([word.text for word in words], ["Inbox"])
        self.assertTrue(self.shots)
        self.assertEqual(self._left(), [])

    def test_the_installer_clicks_the_blue_button_and_keeps_no_picture(self):
        from voice_os.screen import Screen

        desk = Desk()
        wid = desk.add("firefox", "uBlock Origin - Add-ons for Firefox", width=1280, height=820)
        clicked: list[Word] = []
        desk.click_word = lambda _wid, word: clicked.append(word)
        desk.geometry = lambda _wid: (40, 30, 1280, 820)
        installer = ExtensionInstaller(desk, Screen(desk), lambda _text: None, profile=safe_profile(None))
        installer.wid = wid
        with patch("voice_os.screen.ocr", return_value=self.TSV):
            self.assertTrue(installer._click_add_button())
        self.assertEqual(len(clicked), 1)
        self.assertEqual((clicked[0].left, clicked[0].top), (420, 300))
        self.assertEqual(self._left(), [])

    def test_a_failed_search_keeps_no_picture_of_the_window(self):
        from voice_os.extension import ActionError
        from voice_os.screen import Screen

        desk = Desk()
        wid = desk.add("firefox", "Add-ons for Firefox", width=1280, height=820)
        desk.activate = lambda _wid: None
        desk.active_window = lambda: SimpleNamespace(id=wid)
        installer = ExtensionInstaller(desk, Screen(desk), lambda _text: None, profile=safe_profile(None))
        installer.wid = wid
        with patch("voice_os.screen.ocr", return_value=self.TSV), \
                patch.object(ExtensionInstaller, "_wait_title", lambda *_args, **_kwargs: False), \
                patch.object(ExtensionInstaller, "_go", lambda *_args: None):
            with self.assertRaises(ActionError):
                installer._search(listed())
        self.assertTrue(self.shots)
        self.assertEqual(self._left(), [])
        self.assertIn("search failed", (self.debug / "install.log").read_text(encoding="utf-8"))


class GateTests(unittest.TestCase):
    def _pair(self, addon=None, profile=None, **runtime_flags):
        calls = []
        addon = listed() if addon is None else addon

        class Installer:
            def install_addon(self, item):
                calls.append(item.name)
                return f"{item.name} is installed."

        planner = browser_planner(profile=profile, chooser=lambda _query: addon)
        actor = Actor(
            Desk(),
            CancelToken(),
            capabilities=browser_capabilities(),
            planner=planner,
            **{"effects": memory_log(), **runtime_flags},
        )
        actor.runtime.addon_stash = planner.stash
        actor.runtime.installer = Installer()
        return actor, calls

    def test_default_runtime_does_not_install(self):
        spawned = []
        runtime = Runtime(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv), gateway=memory_gateway())
        self.assertEqual(runtime.command("download extension ublock origin"), "I did not catch that.")
        self.assertEqual(spawned, [])
        self.assertIsNone(tier_for("install_extension", {"name": "uBlock Origin"}, CAPABILITIES))

    def test_download_waits_for_approve_and_yes_does_not_install(self):
        actor, calls = self._pair()
        said = actor.accept("download the ublock origin extension")
        self.assertEqual(said, "Say approve submit to install uBlock Origin by Raymond Hill.")
        self.assertEqual(calls, [])
        arguments = actor.runtime.pending.steps[0].arguments
        self.assertNotIn("301690", str(arguments))
        self.assertNotIn("fygc09xh.default", str(arguments))
        self.assertTrue(str(arguments["profile"]).endswith("firefox-m3-profile"))
        self.assertEqual(actor.accept("yes"), "Say approve submit.")
        self.assertEqual(calls, [])
        actor.accept("approve")
        self.assertEqual(calls, [])
        self.assertEqual(actor.accept("approve submit"), "uBlock Origin is installed.")
        self.assertEqual(calls, ["uBlock Origin"])
        self.assertEqual(actor.runtime.audit.records[-1]["approval"], "spoken")
        self.assertEqual(tier_for("install_extension", arguments, browser_capabilities()), 3)

    def test_approval_expires_without_a_click(self):
        actor, calls = self._pair()
        now = {"t": 0.0}
        actor.runtime.clock = lambda: now["t"]
        actor.accept("download extension ublock origin")
        now["t"] = 16
        self.assertEqual(actor.accept("approve submit"), "That approval expired.")
        self.assertEqual(calls, [])

    def test_download_the_app_then_opens_git_hub_after_approve(self):
        from voice_os.parse import command_grammar, parse

        opened = parse("open git")
        self.assertEqual(opened.name, "open_site")
        self.assertEqual(opened.target, "github")
        chained = parse("download the app called ublock origin and open git")
        self.assertEqual(chained.name, "download_extension")
        self.assertEqual(chained.query, "ublock origin")
        self.assertEqual(chained.extra["open_git"], "github")
        plain = parse("download the ublock origin extension")
        self.assertNotIn("open_git", plain.extra)
        self.assertEqual(parse("download the app and open git").query, "")
        grammar = json.loads(command_grammar())
        self.assertIn("open git", grammar)
        self.assertIn("download the app and open git", grammar)

        calls = []
        spawned = []
        desk = Desk()

        class Installer:
            def install_addon(self, item):
                calls.append(item.name)
                return f"{item.name} is installed."

        def spawn(argv):
            spawned.append(tuple(argv))
            title = "GitHub — Mozilla Firefox"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        planner = browser_planner(chooser=lambda _query: listed())
        actor = Actor(
            desk,
            CancelToken(),
            capabilities=browser_capabilities(),
            planner=planner,
            spawn=spawn, effects=memory_log())
        actor.runtime.installer = Installer()
        actor.runtime.addon_stash = planner.stash
        actor.site_mode = "youtube"
        self.assertEqual(
            actor.accept("download the app and open git"),
            "Say which add-on to download. I cannot install a desktop program.",
        )
        self.assertEqual(calls, [])
        self.assertEqual(spawned, [])
        said = actor.accept("download the you block origin extension and open git")
        self.assertEqual(
            said,
            "Say approve submit to install uBlock Origin by Raymond Hill. "
            "This can take a minute or two, then open GitHub.",
        )
        self.assertEqual(calls, [])
        self.assertEqual(spawned, [])
        pending = actor.runtime.pending
        self.assertEqual(
            [step.capability for step in pending.steps],
            ["install_extension", "open_site"],
        )
        self.assertEqual(pending.steps[1].arguments["site"], "github")
        self.assertNotIn("fygc09xh.default", str(pending.steps[0].arguments))
        self.assertTrue(str(pending.steps[0].arguments["profile"]).endswith("firefox-m3-profile"))
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(calls, [])
        self.assertEqual(spawned, [])
        self.assertEqual(
            actor.accept("download the app and open git"),
            "Say which add-on to download. I cannot install a desktop program.",
        )
        self.assertEqual(actor.addon_wait, "github")
        self.assertIn("add-on", actor.next_step())
        said = actor.accept("you block origin")
        self.assertEqual(
            said,
            "Say approve submit to install uBlock Origin by Raymond Hill. "
            "This can take a minute or two, then open GitHub.",
        )
        self.assertEqual(actor.addon_wait, "")
        self.assertEqual(actor.accept("yes"), "Say approve submit.")
        self.assertEqual(actor.accept("approve submit"), "uBlock Origin is installed. GitHub is open.")
        self.assertEqual(calls, ["uBlock Origin"])
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://github.com/")])
        self.assertEqual(actor.site_mode, "github")
        self.assertTrue(all(item[0] != "apt" and "sudo" not in item for item in spawned))

        dry, dry_calls = self._pair(dry_run=True)
        self.assertEqual(
            dry.accept("download the app called ublock origin and open git"),
            # BC-8 (Ahmad, 2026-11-18; GATE-2's E1): a dry run makes no request to the add-on store.
            "I would look up ublock origin in the add-on store, then ask before installing it.",
        )
        self.assertEqual(dry_calls, [])
        locked, locked_calls = self._pair(read_only=True)
        self.assertEqual(
            locked.accept("download the app called ublock origin and open git"),
            # BC-8: read-only refuses before the store is asked, so the add-on is named by the words said.
            "Read only mode will not install ublock origin.",
        )
        self.assertEqual(locked_calls, [])

    def test_dry_run_and_read_only_do_not_install(self):
        dry, dry_calls = self._pair(dry_run=True)
        self.assertEqual(
            dry.accept("download extension ublock origin"),
            "I would look up ublock origin in the add-on store, then ask before installing it.",  # BC-8
        )
        self.assertEqual(dry_calls, [])
        locked, locked_calls = self._pair(read_only=True)
        self.assertEqual(
            locked.accept("download extension ublock origin"),
            "Read only mode will not install ublock origin.",  # BC-8
        )
        self.assertEqual(locked_calls, [])

    def test_missing_publisher_ambiguous_result_and_foreign_page_do_not_open_a_browser(self):
        missing, calls = self._pair(addon=listed(publisher=""))
        self.assertEqual(missing.accept("download extension ublock origin"), "I will not install uBlock Origin without a publisher.")
        self.assertEqual(calls, [])
        foreign, foreign_calls = self._pair(addon=listed(page_url="https://example.com/addon"))
        self.assertEqual(foreign.accept("download extension ublock origin"), "I will not open that page.")
        self.assertEqual(foreign_calls, [])

        def fail(_query):
            raise AddonLookupError("More than one extension matched ublock origin: uBlock Origin and uBlock Origin Lite.")

        planner = browser_planner(chooser=fail)
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log())
        actor.runtime.addon_stash = planner.stash
        said = actor.accept("download extension ublock origin")
        self.assertIn("More than one extension matched", said)
        self.assertIsNone(actor.runtime.pending)

    def test_already_installed_is_reported_and_left_in_place(self):
        with tempfile.TemporaryDirectory() as folder, patch("voice_os.extension.PROFILE_ROOT", Path(folder)):
            profile = Path(folder) / "firefox-profile"
            profile.mkdir()
            path = profile / "extensions.json"
            payload = {
                "addons": [
                    {
                        "id": "uBlock0@raymondhill.net",
                        "type": "extension",
                        "userDisabled": False,
                        "appDisabled": False,
                    }
                ]
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            before = path.read_text(encoding="utf-8")
            actor, calls = self._pair(profile=str(profile))
            said = actor.accept("download extension ublock origin")
            self.assertEqual(said, "uBlock Origin is already installed.")
            self.assertEqual(calls, [])
            self.assertEqual(path.read_text(encoding="utf-8"), before)
            self.assertIsNone(actor.runtime.pending)

    def test_daily_profile_is_refused_before_lookup(self):
        def explode(_query):
            raise AssertionError("looked up")

        daily = str(Path.home() / "snap/firefox/common/.mozilla/firefox/fygc09xh.default")
        planner = browser_planner(profile=daily, chooser=explode)
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log())
        self.assertEqual(
            actor.accept("download extension ublock origin"),
            "I will not install into the daily Firefox profile.",
        )

    def test_enabled_extension_json_is_the_proof(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder)
            (profile / "extensions.json").write_text(
                json.dumps(
                    {
                        "addons": [
                            {
                                "id": "uBlock0@raymondhill.net",
                                "type": "extension",
                                "userDisabled": False,
                                "appDisabled": False,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            arguments = {
                "name": "uBlock Origin",
                "guid": "uBlock0@raymondhill.net",
                "profile": str(profile),
            }
            verified, evidence = verify_install(arguments, object(), "uBlock Origin is installed.")
            self.assertTrue(verified)
            self.assertIn("extensions.json", evidence)
            (profile / "extensions.json").write_text(
                json.dumps(
                    {
                        "addons": [
                            {
                                "id": "uBlock0@raymondhill.net",
                                "type": "extension",
                                "userDisabled": True,
                                "appDisabled": False,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            verified, evidence = verify_install(arguments, object(), "uBlock Origin is installed.")
            self.assertFalse(verified)
            self.assertIn("did not show", evidence)


class SiteTests(unittest.TestCase):
    def test_spoken_names_resolve_to_fixed_pages(self):
        from voice_os.parse import command_grammar, parse
        from voice_os.sites import salvage_search

        self.assertEqual(parse("open grok").name, "open_site")
        self.assertEqual(parse("open grok").target, "grok")
        self.assertEqual(parse("open rock").target, "grok")
        self.assertEqual(parse("oh been grow rock").target, "grok")
        self.assertEqual(parse("open chat gee pee tee").target, "chatgpt")
        self.assertEqual(parse("open claude").target, "claude")
        self.assertEqual(parse("open google docs").target, "docs")
        self.assertEqual(parse("open co lab").target, "colab")
        self.assertEqual(parse("open git hub").target, "github")
        self.assertEqual(parse("open you tube").target, "youtube")
        self.assertEqual(parse("open gmail").target, "gmail")
        self.assertEqual(parse("open wikipedia").target, "wikipedia")
        self.assertEqual(parse("open maps").target, "maps")
        self.assertEqual(parse("what can i say").kind, "dictation")
        self.assertEqual(parse("go to claude").target, "claude")
        self.assertEqual(parse("do not open grok").kind, "dictation")
        self.assertEqual(parse("open firefox").name, "open_app")
        search = parse("search the web for cats")
        self.assertEqual(search.name, "search_web")
        self.assertEqual(search.query, "cats")
        self.assertEqual(parse("search the web").query, "")
        self.assertEqual(parse("search claude").name, "open_site")
        self.assertEqual(parse("search claude").target, "claude")
        self.assertEqual(parse("search google maps").target, "maps")
        self.assertEqual(parse("search google maps").name, "open_site")
        place = parse("search google maps for beach")
        self.assertEqual(place.name, "search_maps")
        self.assertEqual(place.query, "beach")
        self.assertEqual(parse("search maps for home downtown").query, "home downtown")
        self.assertEqual(parse("search google maps for").query, "")
        self.assertEqual(parse("search rock").target, "grok")
        self.assertEqual(parse("do not search claude").kind, "dictation")
        self.assertEqual(parse("find cancel token").name, "search_approved_files")
        self.assertEqual(
            salvage_search("search the web for", "search the web for cats"),
            "search the web for cats",
        )
        hub = parse("search git hub for voice os")
        self.assertEqual(hub.name, "search_github")
        self.assertEqual(hub.query, "voice os")
        self.assertEqual(hub.extra["kind"], "repositories")
        code = parse("search git hub code for voice os")
        self.assertEqual(code.name, "search_github")
        self.assertEqual(code.query, "voice os")
        self.assertEqual(code.extra["kind"], "code")
        self.assertEqual(parse("search git hub issues for cancel token").extra["kind"], "issues")
        self.assertEqual(parse("search git hub users for ahmad").extra["kind"], "users")
        self.assertEqual(parse("search the web for cats").name, "search_web")
        self.assertEqual(parse("do not search git hub for cats").kind, "dictation")
        self.assertEqual(
            salvage_search("search git hub for", "search git hub for voice os"),
            "search git hub for voice os",
        )
        self.assertEqual(
            salvage_search("search google maps for", "search google maps for beach"),
            "search google maps for beach",
        )
        self.assertEqual(
            salvage_search("search you tube for", "search you tube for cats"),
            "search you tube for cats",
        )
        self.assertEqual(
            salvage_search("search wikipedia for", "voice os"),
            "search wikipedia for voice os",
        )
        self.assertEqual(
            salvage_search("search git hub code for", "search github code for voice os"),
            "search git hub code for voice os",
        )
        grammar = json.loads(command_grammar())
        self.assertNotIn("open grok", grammar)
        self.assertIn("open rock", grammar)
        self.assertIn("open git hub", grammar)
        self.assertIn("search git hub for", grammar)
        self.assertIn("search git hub code for", grammar)
        self.assertIn("search claude", grammar)
        self.assertIn("search google maps", grammar)
        self.assertIn("search google maps for", grammar)
        self.assertIn("search you tube for", grammar)
        self.assertIn("watch later", grammar)
        self.assertIn("what can i say", grammar)
        self.assertEqual(grammar[-1], "[unk]")
        tube = parse("search you tube for cats")
        self.assertEqual(tube.name, "search_site")
        self.assertEqual(tube.target, "youtube")
        self.assertEqual(tube.query, "cats")
        self.assertEqual(tube.extra["kind"], "videos")
        self.assertEqual(parse("search you tube").name, "open_site")
        self.assertEqual(parse("search you tube channels for music").extra["kind"], "channels")
        self.assertEqual(parse("watch later").name, "open_library")
        self.assertEqual(parse("watch later").target, "watch_later")
        self.assertEqual(parse("search wikipedia for voice os").target, "wikipedia")
        self.assertEqual(parse("search gmail for invoices").target, "gmail")
        self.assertEqual(parse("find cancel token").name, "search_approved_files")
        history = parse("you tube history")
        self.assertEqual(history.name, "open_section")
        self.assertEqual(history.target, "youtube")
        self.assertEqual(history.extra["section"], "history")
        self.assertEqual(parse("open gmail inbox").extra["section"], "inbox")
        self.assertNotEqual(parse("history").name, "open_section")
        self.assertNotEqual(parse("home").name, "open_section")
        self.assertNotEqual(parse("menu").name, "open_section")
        self.assertIn("you tube history", grammar)
        self.assertIn("gmail inbox", grammar)
        self.assertNotIn("history", grammar)
        self.assertNotIn("inbox", grammar)
        self.assertNotIn("menu", grammar)
        self.assertNotIn("home", grammar)

    def test_open_grok_is_one_firefox_tab(self):
        desk = Desk()
        desk.add("firefox", "Mozilla Firefox")
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.windows[0]["title"] = "Grok — Mozilla Firefox"
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("open rock"), "Grok is open.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://grok.com/")])
        self.assertEqual(actor.accept("open grok"), "Grok is open.")
        self.assertEqual(len(spawned), 1)

    def test_search_page_name_opens_that_page_and_not_the_files(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            title = "Claude — Mozilla Firefox" if "claude.ai" in argv[-1] else "Google Maps"
            desk.add("firefox", title)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("search claude"), "Claude is open.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://claude.ai/")])
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        self.assertEqual(spawned[1], ("firefox", "--new-tab", "https://maps.google.com/"))

    def test_a_place_searches_google_maps_after_the_map_is_open(self):
        from voice_os.sites import maps_target

        self.assertIsNone(maps_target("https://evil.example"))
        self.assertIsNone(maps_target("beach; rm"))
        target = maps_target("home downtown beach")
        self.assertIsNotNone(target)
        self.assertEqual(target[0], "https://maps.google.com/maps?q=home+downtown+beach")
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            url = argv[-1]
            if "claude.ai" in url:
                title = "Claude — Mozilla Firefox"
            elif "q=home+downtown+beach" in url:
                title = "home downtown beach - Google Maps"
            elif "q=downtown" in url:
                title = "downtown - Google Maps"
            elif "q=beach" in url:
                title = "beach - Google Maps"
            else:
                title = "Google Maps"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("beach"), "I did not catch that.")
        self.assertEqual(spawned, [])
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        self.assertTrue(actor.maps_ready)
        self.assertEqual(actor.next_step(), "Say a place, such as home, downtown, or beach.")
        self.assertEqual(actor.accept("beach"), "Searching Google Maps for beach.")
        self.assertEqual(spawned[-1], ("firefox", "--new-tab", "https://maps.google.com/maps?q=beach"))
        self.assertEqual(actor.accept("search for downtown"), "Searching Google Maps for downtown.")
        self.assertEqual(actor.accept("home downtown beach"), "Searching Google Maps for home downtown beach.")
        self.assertEqual(
            spawned[-1],
            ("firefox", "--new-tab", "https://maps.google.com/maps?q=home+downtown+beach"),
        )
        before = len(spawned)
        found = actor.accept("find cancel token")
        self.assertNotIn("Google Maps", found)
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("open claude"), "Claude is open.")
        self.assertFalse(actor.maps_ready)
        self.assertEqual(actor.site_mode, "claude")
        before = len(spawned)
        said = actor.accept("beach")
        self.assertIn("Claude", said)
        # This desk cannot paste; no add-on reports a field, so none is clicked either (s2-pagedraft-blind-fraction-click).
        self.assertEqual(said, "That did not land in Claude.")
        self.assertNotIn("Google Maps", said)
        self.assertEqual(len(spawned), before)
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(dry.accept("search google maps for home"), "I would search Google Maps for home.")
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(locked.accept("search maps for beach"), "Read only mode will not search Google Maps.")
        refused = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertEqual(
            refused.accept("search google maps for https://evil.example"),
            "Say what to search for on Google Maps.",
        )
        self.assertEqual(len(spawned), before)

    def test_open_waits_until_the_page_title_appears(self):
        desk = Desk()
        desk.add("firefox", "Firefox")
        seen = []

        def activate(wid):
            seen.append(desk.title(wid))
            Desk.activate(desk, wid)

        desk.activate = activate
        reads = {"n": 0}
        real_title = desk.title

        def title(wid):
            reads["n"] += 1
            if reads["n"] >= 2:
                desk.windows[0]["title"] = "YouTube — Mozilla Firefox"
            return real_title(wid)

        desk.title = title
        actor = Actor(desk, CancelToken(), spawn=lambda argv: None, effects=memory_log())
        self.assertEqual(actor.accept("open you tube"), "YouTube is open.")
        self.assertEqual(seen, ["YouTube — Mozilla Firefox"])

    def test_open_firefox_starts_the_daily_browser_and_never_a_profile(self):
        desk = Desk()
        spawned = []

        def start(argv):
            spawned.append(tuple(argv))
            desk.add("firefox", "Mozilla Firefox", 1200, 800)

        actor = Actor(desk, CancelToken(), spawn=start, effects=memory_log())
        self.assertEqual(actor.accept("open firefox"), "Firefox is open.")
        # No profile, URL or other argument comes from speech.
        self.assertEqual(spawned, [("firefox",)])

    def test_dry_run_and_read_only_do_not_open_a_page(self):
        spawned = []
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(dry.accept("open claude"), "Claude would be opened.")
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(locked.accept("search the web for cats"), "Read only mode will not search the web.")
        self.assertEqual(locked.accept("open docs"), "Read only mode will not open Google Docs.")
        self.assertEqual(spawned, [])

    def test_search_refuses_a_url_and_opens_duckduckgo(self):
        from voice_os.sites import search_target

        self.assertIsNone(search_target("https://evil.example"))
        self.assertIsNone(search_target("cats; rm"))
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("firefox", "cats at DuckDuckGo")
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("search the web for cats"), "Searching the web for cats.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://duckduckgo.com/?q=cats")])

    def test_github_search_uses_the_fixed_host_and_a_code_chosen_list(self):
        from voice_os.sites import github_target

        self.assertIsNone(github_target("https://evil.example", "repositories"))
        self.assertIsNone(github_target("cats; rm", "repositories"))
        self.assertIsNone(github_target("voice os", "https://evil.example"))
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            url = argv[-1]
            if "type=code" in url:
                title = "Code search results · GitHub"
            elif "type=issues" in url:
                title = "Issue search results · GitHub"
            else:
                title = "Repository search results · GitHub"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(
            actor.accept("search git hub for voice os"),
            "Searching GitHub repositories for voice os.",
        )
        self.assertEqual(
            spawned,
            [("firefox", "--new-tab", "https://github.com/search?q=voice+os&type=repositories")],
        )
        self.assertEqual(
            actor.accept("search git hub code for voice os"),
            "Searching GitHub code for voice os.",
        )
        self.assertEqual(
            spawned[1],
            ("firefox", "--new-tab", "https://github.com/search?q=voice+os&type=code"),
        )
        self.assertEqual(
            actor.accept("search git hub issues for cancel token"),
            "Searching GitHub issues for cancel token.",
        )
        self.assertIn("type=issues", spawned[2][2])
        self.assertIn("q=cancel+token", spawned[2][2])
        self.assertTrue(all(item[2].startswith("https://github.com/search?") for item in spawned))
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(dry.accept("search git hub for voice os"), "I would search GitHub repositories for voice os.")
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(locked.accept("search git hub users for ahmad"), "Read only mode will not search GitHub.")
        refused = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertEqual(refused.accept("search git hub for https://evil.example"), "Say what to search for on GitHub.")
        self.assertEqual(len(spawned), 3)

    def test_dictation_on_a_page_clicks_the_text_field_and_does_not_press_enter(self):
        from voice_os.sites import field_point

        desk = Desk()
        wid = desk.add("firefox", "Claude — Mozilla Firefox", width=800, height=600)
        desk.activate(wid)
        desk.keys = []
        desk.pastes = []
        desk.clicks = []

        def paste_text(text):
            desk.pastes.append(text)
            return True

        def key(combo):
            desk.keys.append(combo)

        def click(x, y, window=None):
            desk.clicks.append((x, y, window))

        desk.paste_text = paste_text
        desk.key = key
        desk.click = click
        desk.point = lambda x, y, window=None: None
        # The bridge add-on reports claude.ai with its prompt field (tests/test_pagedraft.py).
        actor = Actor(desk, CancelToken(), screen=SitePages(desk),
                      spawn=lambda argv: (_ for _ in ()).throw(AssertionError("launched")), effects=memory_log())
        self.assertEqual(actor.next_step(), "Say start writing. I will look for the text field in Claude.")
        said = actor.accept("start writing")
        self.assertIn("I clicked the text field", said)
        self.assertIn("I will not press Enter", said)
        self.assertEqual(actor.accept("hello there"), "Typed into Claude. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertEqual(actor.accept("enter"), "I will not press Enter on this page.")
        self.assertEqual(actor.accept("send it"), "I will not press Enter on this page.")
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo on the page.")
        self.assertEqual(desk.keys, ["Escape", "Escape"])
        self.assertTrue(all("return" not in combo.casefold() and "enter" not in combo.casefold() for combo in desk.keys))
        self.assertEqual(len(desk.clicks), 2)
        # The middle of the field the add-on reported, on the screen.
        self.assertEqual(desk.clicks[-1], (400, 540, None))
        self.assertEqual(desk.title(wid), "Claude — Mozilla Firefox")
        point = field_point("grok", 800, 600)
        self.assertIsNotNone(point)
        self.assertLess(point[0], 360)
        self.assertGreater(point[1], 420)
        colab = field_point("colab", 800, 600)
        self.assertIsNotNone(colab)
        self.assertGreater(colab[0], 360)
        docs = field_point("docs", 800, 600)
        self.assertIsNotNone(docs)
        self.assertGreater(docs[1], 200)
        self.assertLess(docs[1], 400)
        self.assertIsNone(field_point("claude", 400, 300))
        self.assertIsNone(field_point("wikipedia", 1200, 800))

    def test_a_page_without_a_known_field_is_not_clicked(self):
        desk = Desk()
        wid = desk.add("firefox", "Wikipedia — Mozilla Firefox")
        desk.activate(wid)
        desk.keys = []
        desk.pastes = []

        def paste_text(text):
            desk.pastes.append(text)
            return True

        def click(*_args, **_kwargs):
            raise AssertionError("clicked")

        desk.paste_text = paste_text
        desk.key = lambda combo: desk.keys.append(combo)
        desk.click = click
        actor = Actor(desk, CancelToken(), spawn=lambda argv: (_ for _ in ()).throw(AssertionError("launched")), effects=memory_log())
        said = actor.accept("start writing")
        self.assertIn("Click the text field if the cursor is not there", said)
        self.assertEqual(actor.accept("hello there"), "Typed into Wikipedia. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertEqual(desk.keys, [])

    def test_help_and_pause_do_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        # Short by default (the whole list took minutes to hear); the topics and the full list are a phrase away.
        said = actor.accept("what can i say")
        self.assertIn("Say help with, then a topic", said)
        self.assertLess(len(said), 500)
        said = actor.accept("list every command")
        self.assertIn("open rock", said)
        self.assertIn("search git hub", said)
        self.assertIn("I will not press Enter", said)
        self.assertIn("open rock", actor.accept("help with sites"))
        self.assertIn("fix the failing tests", actor.accept("help with code"))
        self.assertIn("skip ahead", actor.accept("what can i say about you tube"))
        self.assertEqual(actor.accept("pause listening"), "Paused. Say Layla, resume to go on.")
        self.assertEqual(actor.accept("open git hub"), "Layla is paused. Say resume listening.")
        self.assertEqual(actor.next_step(), "Say resume listening.")
        self.assertEqual(spawned, [])


class SiteFollowTests(unittest.TestCase):
    def test_youtube_topic_then_channels_playlists_and_refusals(self):
        from voice_os.sites import site_search_target

        self.assertIsNone(site_search_target("youtube", "videos", "https://evil.example"))
        self.assertIsNone(site_search_target("youtube", "videos", "cats; rm"))
        self.assertIsNone(site_search_target("youtube", "nope", "cats"))
        videos = site_search_target("youtube", "videos", "cats")
        channels = site_search_target("youtube", "channels", "cats")
        playlists = site_search_target("youtube", "playlists", "cats")
        self.assertEqual(videos[0], "https://www.youtube.com/results?search_query=cats")
        self.assertEqual(channels[0], "https://www.youtube.com/results?search_query=cats&sp=EgIQAg%3D%3D")
        self.assertEqual(playlists[0], "https://www.youtube.com/results?search_query=cats&sp=EgIQAw%3D%3D")
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            url = argv[-1]
            if "search_query=" in url:
                title = "cats - YouTube"
            elif "list=WL" in url:
                title = "Watch later - YouTube"
            elif "/feed/subscriptions" in url:
                title = "Subscriptions - YouTube"
            elif "/feed/playlists" in url:
                title = "Playlists - YouTube"
            elif "youtube.com" in url:
                title = "YouTube — Mozilla Firefox"
            else:
                title = "Claude — Mozilla Firefox"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("cats"), "I did not catch that.")
        self.assertEqual(spawned, [])
        self.assertEqual(actor.accept("search you tube"), "YouTube is open.")
        self.assertEqual(actor.site_mode, "youtube")
        self.assertIn("topic", actor.next_step())
        self.assertEqual(actor.accept("cats"), "Searching YouTube videos for cats.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/results?search_query=cats")
        self.assertEqual(actor.accept("channels"), "Searching YouTube channels for cats.")
        self.assertIn("sp=EgIQAg%3D%3D", spawned[-1][2])
        self.assertEqual(actor.accept("playlists"), "Searching YouTube playlists for cats.")
        self.assertIn("sp=EgIQAw%3D%3D", spawned[-1][2])
        self.assertEqual(actor.accept("watch later"), "Watch later is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/playlist?list=WL")
        self.assertEqual(actor.accept("my subscriptions"), "Subscriptions is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/feed/subscriptions")
        self.assertEqual(actor.accept("my playlists"), "Your playlists is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/feed/playlists")
        self.assertEqual(actor.site_query, "cats")
        before = len(spawned)
        self.assertIn("Subscribe", actor.accept("subscribe"))
        self.assertIn("Save", actor.accept("save to watch later"))
        self.assertIn("playlists", actor.accept("add to my playlist"))
        self.assertEqual(actor.accept("download"), "I will not download from YouTube.")
        self.assertEqual(actor.accept("download the you block origin extension"), "I did not catch that.")
        # A result pick is a capability now. Without a screen reader it says so and clicks nothing.
        self.assertEqual(actor.accept("open the first video"), "Firefox is not open.")
        found = actor.accept("find cancel token")
        self.assertNotIn("YouTube", found)
        self.assertEqual(len(spawned), before)
        self.assertTrue(all(item[0] == "firefox" and item[1] == "--new-tab" for item in spawned))
        self.assertTrue(all(item[2].startswith("https://www.youtube.com/") for item in spawned))
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(dry.accept("search you tube for cats"), "I would search YouTube videos for cats.")
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(locked.accept("search you tube channels for cats"), "Read only mode will not search YouTube.")
        refused = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertEqual(
            refused.accept("search you tube for https://evil.example"),
            "Say what to search for on YouTube.",
        )
        self.assertEqual(len(spawned), before)

    def test_each_open_page_takes_its_own_next_words(self):
        desk = Desk()
        spawned = []

        def title_for(url: str) -> str:
            if "wikipedia.org" in url and "search=" in url:
                return "voice os - Wikipedia"
            if "wikipedia.org" in url:
                return "Wikipedia — Mozilla Firefox"
            if "drive.google.com/drive/search" in url or "drive.google.com" in url:
                return "Google Drive"
            if "calendar.google.com" in url:
                return "Google Calendar"
            if "mail.google.com" in url:
                return "Gmail"
            if "type=code" in url:
                return "Code search results · GitHub"
            if "github.com/search" in url:
                return "Repository search results · GitHub"
            if "github.com" in url:
                return "GitHub — Mozilla Firefox"
            if "duckduckgo.com" in url and "dogs" in url:
                return "dogs at DuckDuckGo"
            if "duckduckgo.com" in url:
                return "cats at DuckDuckGo"
            if "grok.com" in url:
                return "Grok — Mozilla Firefox"
            return "Firefox"

        def spawn(argv):
            spawned.append(tuple(argv))
            title = title_for(argv[-1])
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("search wikipedia"), "Wikipedia is open.")
        self.assertEqual(actor.accept("voice os"), "Searching Wikipedia for voice os.")
        self.assertEqual(spawned[-1][2], "https://www.wikipedia.org/w/index.php?search=voice+os")
        self.assertEqual(actor.accept("search google drive"), "Google Drive is open.")
        self.assertEqual(actor.accept("budget"), "Searching Google Drive for budget.")
        self.assertEqual(spawned[-1][2], "https://drive.google.com/drive/search?q=budget")
        self.assertEqual(actor.accept("delete"), "I will not change files on Google Drive. Say what to search for.")
        self.assertEqual(actor.accept("search calendar"), "Google Calendar is open.")
        self.assertEqual(actor.accept("meeting"), "Searching Google Calendar for meeting.")
        self.assertIn("q=meeting", spawned[-1][2])
        self.assertIn("calendar.google.com", spawned[-1][2])
        self.assertIn("create an event", actor.accept("new event"))
        self.assertEqual(actor.accept("search gmail"), "Gmail is open.")
        self.assertEqual(
            actor.accept("invoices"),
            "Searching Gmail for invoices. I will not send mail.",
        )
        self.assertEqual(spawned[-1][2], "https://mail.google.com/mail/u/0/#search/invoices")
        before = len(spawned)
        self.assertEqual(actor.accept("send it"), "I will not send mail.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("search git hub for voice os"), "Searching GitHub repositories for voice os.")
        self.assertEqual(actor.accept("code"), "Searching GitHub code for voice os.")
        self.assertIn("type=code", spawned[-1][2])
        self.assertIn("q=voice+os", spawned[-1][2])
        self.assertEqual(actor.accept("search the web for cats"), "Searching the web for cats.")
        self.assertEqual(actor.site_mode, "web")
        self.assertEqual(actor.accept("dogs"), "Searching the web for dogs.")
        self.assertEqual(spawned[-1][2], "https://duckduckgo.com/?q=dogs")
        found = actor.accept("find cancel token")
        self.assertNotIn("duckduckgo", found.casefold())
        self.assertTrue(all(item[2].startswith("https://") for item in spawned))

    def test_the_next_words_on_a_chat_page_are_typed_and_enter_is_not_pressed(self):
        desk = Desk()
        spawned = []
        desk.keys = []
        desk.pastes = []
        desk.clicks = []

        def spawn(argv):
            spawned.append(tuple(argv))
            title = "Grok — Mozilla Firefox" if "grok.com" in argv[-1] else "Firefox"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title, width=800, height=600)
            return None

        def paste_text(text):
            desk.pastes.append(text)
            return True

        desk.paste_text = paste_text
        desk.key = lambda combo: desk.keys.append(combo)
        desk.click = lambda x, y, window=None: desk.clicks.append((x, y, window))
        desk.point = lambda x, y, window=None: None
        actor = Actor(desk, CancelToken(), spawn=spawn, screen=SitePages(desk), effects=memory_log())
        self.assertEqual(actor.accept("open rock"), "Grok is open.")
        self.assertEqual(actor.site_mode, "grok")
        self.assertIn("type", actor.next_step())
        self.assertEqual(actor.accept("hello there"), "Typed into Grok. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertEqual(desk.keys, ["Escape", "Escape"])
        self.assertTrue(all("return" not in item.casefold() and "enter" not in item.casefold() for item in desk.keys))
        self.assertEqual(desk.clicks[-1], (400, 540, None))
        before = len(spawned)
        self.assertEqual(actor.accept("send it"), "I will not press Enter on this page.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(len(desk.pastes), 1)

    def test_a_terminal_is_not_typed_into(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("xfce4-terminal", "Voice OS terminal", 900, 600)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("open terminal"), "Terminal is open.")
        self.assertEqual(actor.accept("hello"), "I will not type into the terminal.")
        self.assertEqual(len(spawned), 1)


class SiteChromeTests(unittest.TestCase):
    def test_panels_and_footers_open_same_host_sections_and_menus_are_not_clicked(self):
        import urllib.parse

        from voice_os.registry import validate
        from voice_os.sites import SECTIONS

        self.assertEqual(validate(CAPABILITIES["open_section"], {"site": "youtube", "section": "nope"}), "bad argument")
        hosts = set()
        for row in SECTIONS:
            parts = urllib.parse.urlparse(row.url)
            self.assertEqual(parts.scheme, "https")
            self.assertIsNotNone(parts.hostname)
            hosts.add(parts.hostname)
            self.assertNotIn(parts.hostname, {"www.google.com", "en.wikipedia.org", "spreadsheets.google.com"})
        self.assertIn("www.youtube.com", hosts)
        self.assertIn("mail.google.com", hosts)
        desk = Desk()
        spawned = []
        desk.keys = []
        desk.pastes = []
        desk.clicks = []

        def title_for(url: str) -> str:
            if "search_query=" in url:
                return "cats - YouTube"
            if "youtube.com/about" in url:
                return "About - YouTube"
            if "/t/terms" in url:
                return "Terms - YouTube"
            if "/t/privacy" in url:
                return "Privacy - YouTube"
            if "/shorts" in url:
                return "Shorts - YouTube"
            if "feed/trending" in url:
                return "Trending - YouTube"
            if "list=LL" in url:
                return "Liked videos - YouTube"
            if "feed/history" in url:
                return "History - YouTube"
            if "youtube.com" in url:
                return "YouTube — Mozilla Firefox"
            if "#trash" in url:
                return "Trash - Gmail"
            if "mail.google.com" in url:
                return "Inbox - Gmail"
            if "/r/day" in url or "/r/week" in url:
                return "Day - Google Calendar"
            if "calendar.google.com" in url:
                return "Google Calendar"
            if "/drive/trash" in url:
                return "Trash - Google Drive"
            if "drive.google.com" in url:
                return "My Drive - Google Drive"
            if "wikipedia.org" in url:
                return "Wikipedia:Contents - Wikipedia"
            if "/notifications" in url:
                return "Notifications - GitHub"
            if "type=code" in url:
                return "Code search results · GitHub"
            if "type=issues" in url:
                return "Issue search results · GitHub"
            if "github.com/search" in url:
                return "Repository search results · GitHub"
            if "github.com" in url:
                return "GitHub"
            if "q=home+downtown+beach" in url:
                return "home downtown beach - Google Maps"
            if "q=home" in url:
                return "home - Google Maps"
            if "maps.google.com" in url:
                return "Google Maps"
            if "claude.ai" in url:
                return "Claude — Mozilla Firefox"
            if "grok.com" in url:
                return "Grok — Mozilla Firefox"
            if "docs.google.com" in url:
                return "Docs — Mozilla Firefox"
            return "Firefox"

        def spawn(argv):
            spawned.append(tuple(argv))
            title = title_for(argv[-1])
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        desk.paste_text = lambda text: desk.pastes.append(text) or True
        desk.key = lambda combo: desk.keys.append(combo)
        desk.click = lambda x, y, window=None: desk.clicks.append((x, y, window))
        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("search you tube"), "YouTube is open.")
        self.assertIn("topic", actor.next_step())
        self.assertIn("history", actor.next_step())
        self.assertEqual(actor.accept("cats"), "Searching YouTube videos for cats.")
        self.assertEqual(actor.accept("home"), "YouTube home is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/")
        self.assertNotIn("search_query=home", spawned[-1][2])
        self.assertEqual(actor.site_query, "cats")
        self.assertEqual(actor.accept("history"), "YouTube History is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/feed/history")
        self.assertEqual(actor.accept("channels"), "Searching YouTube channels for cats.")
        self.assertIn("search_query=cats", spawned[-1][2])
        self.assertEqual(actor.accept("shorts"), "YouTube Shorts is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/shorts")
        self.assertEqual(actor.accept("trending"), "Trending is open.")
        self.assertEqual(actor.accept("liked videos"), "Liked videos is open.")
        self.assertIn("list=LL", spawned[-1][2])
        self.assertEqual(actor.accept("about"), "YouTube about is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/about/")
        self.assertEqual(actor.accept("terms"), "YouTube terms is open.")
        self.assertEqual(actor.accept("privacy"), "YouTube privacy is open.")
        before = len(spawned)
        footer = actor.accept("footer")
        self.assertIn("about", footer)
        self.assertIn("will not be opened", footer)
        panel = actor.accept("left panel")
        self.assertIn("history", panel)
        self.assertIn("shorts", panel)
        self.assertIn("will not click", actor.accept("menu"))
        self.assertIn("will not click", actor.accept("drop down"))
        self.assertIn("Subscribe", actor.accept("subscribe"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("open gmail inbox"), "Gmail inbox is open.")
        self.assertEqual(actor.site_mode, "gmail")
        self.assertEqual(actor.site_query, "cats")
        self.assertEqual(spawned[-1][2], "https://mail.google.com/mail/u/0/#inbox")
        self.assertEqual(actor.accept("sent"), "Gmail sent is open.")
        self.assertIn("#sent", spawned[-1][2])
        self.assertEqual(
            actor.accept("trash"),
            "Gmail trash is open. I will not delete mail.",
        )
        self.assertIn("#trash", spawned[-1][2])
        before = len(spawned)
        self.assertEqual(actor.accept("send it"), "I will not send mail.")
        self.assertIn("leaves Gmail", actor.accept("footer"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("search calendar"), "Google Calendar is open.")
        self.assertEqual(actor.accept("day"), "Calendar day is open.")
        self.assertEqual(spawned[-1][2], "https://calendar.google.com/calendar/u/0/r/day")
        self.assertEqual(actor.accept("week"), "Calendar week is open.")
        self.assertIn("/r/week", spawned[-1][2])
        before = len(spawned)
        self.assertIn("create an event", actor.accept("new event"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("search google drive"), "Google Drive is open.")
        self.assertEqual(actor.accept("trash"), "Drive trash is open. I will not delete files.")
        self.assertEqual(spawned[-1][2], "https://drive.google.com/drive/trash")
        self.assertEqual(actor.accept("my drive"), "My Drive is open.")
        self.assertEqual(spawned[-1][2], "https://drive.google.com/drive/my-drive")
        self.assertEqual(actor.accept("starred"), "Drive starred is open.")
        self.assertEqual(actor.accept("budget"), "Searching Google Drive for budget.")
        self.assertEqual(actor.accept("search wikipedia"), "Wikipedia is open.")
        self.assertEqual(actor.accept("contents"), "Wikipedia contents is open.")
        self.assertEqual(spawned[-1][2], "https://www.wikipedia.org/wiki/Wikipedia:Contents")
        self.assertNotIn("en.wikipedia.org", spawned[-1][2])
        self.assertEqual(actor.accept("random"), "Random article is open.")
        self.assertIn("Special:Random", spawned[-1][2])
        self.assertEqual(
            actor.accept("search git hub for voice os"),
            "Searching GitHub repositories for voice os.",
        )
        self.assertEqual(actor.accept("notifications"), "GitHub notifications is open.")
        self.assertEqual(spawned[-1][2], "https://github.com/notifications")
        self.assertEqual(actor.site_query, "voice os")
        self.assertEqual(actor.accept("home"), "GitHub home is open.")
        self.assertEqual(spawned[-1][2], "https://github.com/")
        self.assertEqual(actor.accept("code"), "Searching GitHub code for voice os.")
        self.assertIn("type=code", spawned[-1][2])
        self.assertEqual(
            actor.accept("settings"),
            "GitHub settings is open. I will not change them.",
        )
        self.assertEqual(spawned[-1][2], "https://github.com/settings/profile")
        self.assertEqual(actor.accept("pulls"), "Pull requests is open.")
        self.assertEqual(spawned[-1][2], "https://github.com/pulls")
        self.assertEqual(actor.accept("issues"), "Searching GitHub issues for voice os.")
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        before = len(spawned)
        self.assertIn("will not click", actor.accept("menu"))
        self.assertIn("will not be opened", actor.accept("footer"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("home"), "Searching Google Maps for home.")
        self.assertEqual(spawned[-1][2], "https://maps.google.com/maps?q=home")
        self.assertEqual(
            actor.accept("home downtown beach"),
            "Searching Google Maps for home downtown beach.",
        )
        self.assertEqual(actor.accept("open claude"), "Claude is open.")
        before = len(spawned)
        self.assertIn("will not click", actor.accept("menu"))
        self.assertIn("side panel", actor.accept("left panel"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(desk.pastes, [])
        self.assertEqual(actor.accept("new chat"), "New chat is open.")
        self.assertEqual(spawned[-1][2], "https://claude.ai/new")
        self.assertEqual(actor.accept("hello there"), "Typed where the cursor was in Claude. I cannot read the page back.")
        self.assertEqual(actor.accept("open rock"), "Grok is open.")
        before = len(spawned)
        self.assertIn("side panel", actor.accept("new chat"))
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("hello there"), "Typed where the cursor was in Grok. I cannot read the page back.")
        self.assertEqual(actor.accept("open google docs"), "Google Docs is open.")
        self.assertEqual(actor.accept("home"), "Docs home is open.")
        self.assertEqual(spawned[-1][2], "https://docs.google.com/document/u/0/")
        before = len(desk.pastes)
        self.assertIn("spreadsheet", actor.accept("menu"))
        self.assertEqual(len(desk.pastes), before)
        # Docs draws its page on a canvas: the add-on reports no field there, so none is clicked.
        clicks = len(desk.clicks)
        self.assertEqual(actor.accept("hello there"),
                         "Typed where the cursor was in Google Docs. I cannot read the page back.")
        self.assertEqual(len(desk.clicks), clicks)
        self.assertEqual(desk.pastes, ["Hello there", "Hello there", "Hello there"])
        self.assertTrue(all("return" not in item.casefold() and "enter" not in item.casefold() for item in desk.keys))
        before = len(spawned)
        found = actor.accept("find cancel token")
        self.assertNotIn("YouTube", found)
        self.assertEqual(len(spawned), before)
        self.assertTrue(all(item[0] == "firefox" and item[1] == "--new-tab" for item in spawned))
        self.assertTrue(all(item[2].startswith("https://") for item in spawned))
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(dry.accept("you tube history"), "YouTube History would be opened.")
        self.assertEqual(
            dry.accept("gmail trash"),
            "Gmail trash would be opened. I will not delete mail.",
        )
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(locked.accept("you tube history"), "Read only mode will not open YouTube History.")
        self.assertEqual(len(spawned), before)


class MailAndNotesTests(unittest.TestCase):
    def test_new_email_dictates_and_a_brainstorm_can_be_applied(self):
        from voice_os.parse import command_grammar, parse

        self.assertEqual(parse("new email").name, "open_section")
        self.assertEqual(parse("new email").target, "gmail")
        self.assertEqual(parse("new email").extra["section"], "compose")
        self.assertEqual(parse("write an email").extra["section"], "compose")
        grammar = command_grammar()
        self.assertIn("new email", grammar)
        self.assertIn("start a brainstorm", grammar)
        self.assertIn("apply the notes", grammar)
        desk = Desk()
        spawned = []
        desk.keys = []
        desk.pastes = []
        desk.clicks = []

        def title_for(url: str) -> str:
            if "chatgpt.com" in url:
                return "ChatGPT — Mozilla Firefox"
            if "mail.google.com" in url:
                return "Inbox - Gmail"
            return "Firefox"

        def spawn(argv):
            spawned.append(tuple(argv))
            title = title_for(argv[-1])
            if desk.windows:
                desk.windows[0]["title"] = title
                desk.windows[0]["w"] = 800
                desk.windows[0]["h"] = 600
            else:
                desk.add("firefox", title, width=800, height=600)
            return None

        desk.paste_text = lambda text: desk.pastes.append(text) or True
        desk.key = lambda combo: desk.keys.append(combo)
        desk.click = lambda x, y, window=None: desk.clicks.append((x, y, window))
        desk.point = lambda x, y, window=None: None
        actor = Actor(desk, CancelToken(), spawn=spawn, screen=SitePages(desk), effects=memory_log())
        self.assertEqual(actor.accept("search gmail"), "Gmail is open.")
        self.assertEqual(
            actor.accept("invoices"),
            "Searching Gmail for invoices. I will not send mail.",
        )
        before = len(spawned)
        self.assertEqual(actor.accept("send it"), "I will not send mail.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(
            actor.accept("new email"),
            "New email is open. Say the message. I will not send it.",
        )
        self.assertEqual(actor.site_kind, "compose")
        self.assertIn("view=cm", spawned[-1][2])
        self.assertIn("fs=1", spawned[-1][2])
        self.assertTrue(spawned[-1][2].startswith("https://mail.google.com/"))
        self.assertIn("message", actor.next_step())
        self.assertIn("will not send", actor.next_step())
        self.assertEqual(
            actor.accept("hello team"),
            "Typed into Gmail. I cannot read the page back. I will not send it.",
        )
        self.assertEqual(desk.pastes, ["Hello team"])
        self.assertTrue(desk.clicks)
        _x, y, _window = desk.clicks[-1]
        self.assertGreater(y, 200)
        self.assertLess(y, 480)
        self.assertTrue(all("return" not in item.casefold() and "enter" not in item.casefold() for item in desk.keys))
        self.assertNotIn("Escape", desk.keys)
        before_paste = len(desk.pastes)
        before = len(spawned)
        self.assertEqual(actor.accept("send it"), "I will not send mail.")
        self.assertEqual(actor.accept("reply"), "I will not send mail.")
        self.assertEqual(len(desk.pastes), before_paste)
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("inbox"), "Gmail inbox is open.")
        self.assertIn("#inbox", spawned[-1][2])
        self.assertEqual(
            actor.accept("hello"),
            "Searching Gmail for hello. I will not send mail.",
        )
        self.assertEqual(len(desk.pastes), before_paste)
        self.assertIn("#search/hello", spawned[-1][2])
        notes = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertIn("Brainstorm started", notes.accept("start a brainstorm"))
        self.assertIn("Idea noted", notes.accept("a quiet beach"))
        self.assertIn("Ideas so far", notes.accept("gather requirements"))
        self.assertIn("Requirement noted", notes.accept("the place is spoken"))
        self.assertIn("requirement", notes.next_step())
        self.assertNotIn("click", notes.next_step().casefold())
        spoken = notes.accept("apply the notes")
        self.assertIn("did not type", spoken)
        self.assertIn("Ideas", spoken)
        chat = Actor(desk, CancelToken(), spawn=spawn, screen=SitePages(desk), effects=memory_log())
        chat.ideas.append("a quiet beach")
        chat.session = "requirements"
        self.assertEqual(chat.accept("open chat gee pee tee"), "ChatGPT is open.")
        applied = chat.accept("apply the notes")
        self.assertIn("Typed into ChatGPT", applied)
        self.assertIn("quiet beach", desk.pastes[-1].casefold())
        self.assertTrue(all("return" not in item.casefold() and "enter" not in item.casefold() for item in desk.keys))
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertEqual(
            dry.accept("new email"),
            "New email would be opened. Say the message. I will not send it.",
        )
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(tuple(argv)), effects=memory_log())
        self.assertEqual(locked.accept("new email"), "Read only mode will not open New email.")
        locked.ideas.append("one")
        locked.session = "ideas"
        self.assertEqual(locked.accept("apply the notes"), "Read only mode will not type the notes.")


class MisheardFollowTests(unittest.TestCase):
    """Transcripts from state/audit.jsonl on 2026-10-29 that became the wrong search."""

    def _browser(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            url = argv[-1]
            if "search_query=" in url:
                query = url.split("search_query=", 1)[1].split("&", 1)[0].replace("+", " ")
                title = f"{query} - YouTube"
            elif "list=WL" in url:
                title = "Watch later - YouTube"
            elif "youtube.com" in url:
                title = "YouTube — Mozilla Firefox"
            elif "maps.google.com/maps?q=" in url:
                title = url.split("q=", 1)[1].replace("+", " ") + " - Google Maps"
            else:
                title = "Google Maps"
            if desk.windows:
                desk.windows[0]["title"] = title
            else:
                desk.add("firefox", title)
            return None

        return Actor(desk, CancelToken(), spawn=spawn, effects=memory_log()), spawned

    def test_misheard_open_youtube_leaves_maps(self):
        from voice_os.parse import parse

        self.assertEqual(parse("oh been you tube").target, "youtube")
        self.assertEqual(parse("oh been you tube").name, "open_site")
        self.assertEqual(parse("hey can you open you tube").target, "youtube")
        actor, spawned = self._browser()
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        self.assertEqual(actor.accept("oh been you tube"), "YouTube is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/")
        self.assertEqual(actor.site_mode, "youtube")

    def test_lead_in_words_stay_out_of_the_query(self):
        actor, spawned = self._browser()
        self.assertEqual(actor.accept("open you tube"), "YouTube is open.")
        self.assertEqual(actor.accept("oh stephen wolfram"), "Searching YouTube videos for stephen wolfram.")
        self.assertEqual(actor.accept("oh search stephen wolfram"), "Searching YouTube videos for stephen wolfram.")
        self.assertEqual(
            actor.accept("a search the a beautiful mind"),
            "Searching YouTube videos for the a beautiful mind.",
        )
        self.assertEqual(actor.accept("play john nash movie"), "Searching YouTube videos for john nash movie.")
        self.assertEqual(actor.accept("watch later"), "Watch later is open.")
        self.assertEqual(spawned[-1][2], "https://www.youtube.com/playlist?list=WL")

    def test_asking_for_a_result_picks_it_and_does_not_search(self):
        from voice_os.parse import parse

        cases = {
            "run one of the videos": ("pick_result", {"index": "1"}),
            "run you tube video": ("pick_result", {"index": "1"}),
            "oh been the third you tube": ("pick_result", {"index": "3"}),
            "can you play the second video": ("pick_result", {"index": "2"}),
            "play the video": ("media_control", {"action": "play"}),
        }
        for heard, (name, extra) in cases.items():
            with self.subTest(heard=heard):
                self.assertEqual((parse(heard).name, parse(heard).extra), (name, extra))
        actor, spawned = self._browser()
        self.assertEqual(actor.accept("open you tube"), "YouTube is open.")
        self.assertEqual(actor.accept("john nash movie"), "Searching YouTube videos for john nash movie.")
        before = len(spawned)
        # This actor has no screen reader or player, so it says so instead of searching the words.
        self.assertEqual(actor.accept("run one of the videos"), "Firefox is not open.")
        self.assertEqual(actor.accept("play the video"), "Media control is not connected.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.site_query, "john nash movie")

    def test_a_lone_small_word_is_not_a_place(self):
        actor, spawned = self._browser()
        self.assertEqual(actor.accept("search google maps"), "Google Maps is open.")
        before = len(spawned)
        self.assertEqual(actor.accept("on"), "I did not catch that.")
        self.assertEqual(len(spawned), before)
        self.assertEqual(actor.accept("oh beach"), "Searching Google Maps for beach.")


class IsolationTests(unittest.TestCase):
    def test_command_modules_still_do_not_import_the_network(self):

        for name in ("runtime.py", "registry.py", "policy.py", "audit.py", "task.py", "ptt.py"):
            source = (ROOT / "src" / "voice_os" / name).read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("voice_os.amo", source)
            self.assertNotIn("voice_os.extension", source)
            self.assertNotIn("voice_os.installcap", source)


if __name__ == "__main__":
    unittest.main()
