"""Extension install waits for approve and stays off the daily Firefox profile."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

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
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import Runtime
from voice_os.screen import Word
from tests.test_m1 import Desk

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
    def test_daily_profile_and_pid_are_refused(self):
        daily = Path.home() / "snap/firefox/common/.mozilla/firefox/fygc09xh.default"
        self.assertIsNone(safe_profile(str(daily)))
        self.assertIsNone(safe_profile(str(Path.home() / ".mozilla/firefox/fygc09xh.default")))
        throwaway = safe_profile(None)
        self.assertIsNotNone(throwaway)
        self.assertTrue(str(throwaway).endswith("firefox-m3-profile"))
        self.assertNotIn("fygc09xh.default", str(throwaway))
        self.assertTrue(is_daily_firefox_pid(301690))
        self.assertFalse(is_daily_firefox_pid(1))
        command = launch_command(str(throwaway))
        self.assertEqual(command[:3], ["firefox", "--no-remote", "--profile"])
        self.assertNotIn("301690", " ".join(command))
        self.assertNotIn("fygc09xh.default", " ".join(command))
        self.assertTrue(allowed_page(PAGE))
        self.assertFalse(allowed_page("https://example.com/addon"))
        self.assertFalse(allowed_page("file:///tmp/addon.xpi"))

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

        try:
            installer = ExtensionInstaller(Quiet(), None, lambda _text: None, profile=str(Path(folder.name) / "profile"))
            with self.assertRaises(RuntimeError):
                installer._open()
        finally:
            extension.subprocess.Popen = original
            extension.DEBUG = original_debug
            folder.cleanup()
        self.assertEqual(len(calls), 1)
        argv, kwargs = calls[0]
        self.assertIn("--profile", argv)
        self.assertNotIn("fygc09xh.default", " ".join(argv))
        self.assertTrue(kwargs.get("start_new_session"))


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
                    Word("Cancel", 300, 390, 50, 26, 90, (1, 1, 1), origin_x=718, origin_y=131),
                    Word("Add", 380, 390, 32, 26, 90, (1, 1, 1), origin_x=718, origin_y=131),
                ]

        installer = ExtensionInstaller(desk, Words(), lambda _text: None, profile=safe_profile(None))
        self.assertTrue(installer._click_prompt(5))
        self.assertEqual(len(desk.clicks), 1)
        x, y, window = desk.clicks[0]
        self.assertIsNone(window)
        self.assertEqual((x, y), (1114, 534))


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
            **runtime_flags,
        )
        actor.runtime.addon_stash = planner.stash
        actor.runtime.installer = Installer()
        return actor, calls

    def test_default_runtime_does_not_install(self):
        spawned = []
        runtime = Runtime(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv))
        self.assertEqual(runtime.command("download extension ublock origin"), "I did not catch that.")
        self.assertEqual(spawned, [])
        self.assertIsNone(tier_for("install_extension", {"name": "uBlock Origin"}, CAPABILITIES))

    def test_download_waits_for_approve_and_yes_does_not_install(self):
        actor, calls = self._pair()
        said = actor.accept("download the ublock origin extension")
        self.assertEqual(said, "Say approve to install uBlock Origin by Raymond Hill.")
        self.assertEqual(calls, [])
        arguments = actor.runtime.pending.steps[0].arguments
        self.assertNotIn("301690", str(arguments))
        self.assertNotIn("fygc09xh.default", str(arguments))
        self.assertTrue(str(arguments["profile"]).endswith("firefox-m3-profile"))
        self.assertEqual(actor.accept("yes"), "Say approve or reject.")
        self.assertEqual(calls, [])
        self.assertEqual(actor.accept("approve"), "uBlock Origin is installed.")
        self.assertEqual(calls, ["uBlock Origin"])
        self.assertEqual(actor.runtime.audit.records[-1]["approval"], "spoken")
        self.assertEqual(tier_for("install_extension", arguments, browser_capabilities()), 2)

    def test_approval_expires_without_a_click(self):
        actor, calls = self._pair()
        now = {"t": 0.0}
        actor.runtime.clock = lambda: now["t"]
        actor.accept("download extension ublock origin")
        now["t"] = 16
        self.assertEqual(actor.accept("approve"), "That approval expired.")
        self.assertEqual(calls, [])

    def test_dry_run_and_read_only_do_not_install(self):
        dry, dry_calls = self._pair(dry_run=True)
        self.assertEqual(
            dry.accept("download extension ublock origin"),
            "I would install uBlock Origin by Raymond Hill. The browser would not open.",
        )
        self.assertEqual(dry_calls, [])
        locked, locked_calls = self._pair(read_only=True)
        self.assertEqual(
            locked.accept("download extension ublock origin"),
            "Read only mode will not install uBlock Origin.",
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
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner)
        actor.runtime.addon_stash = planner.stash
        said = actor.accept("download extension ublock origin")
        self.assertIn("More than one extension matched", said)
        self.assertIsNone(actor.runtime.pending)

    def test_already_installed_is_reported_and_left_in_place(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder)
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
        actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner)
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
        self.assertEqual(parse("find cancel token").name, "search_approved_files")
        self.assertEqual(
            salvage_search("search the web for", "search the web for cats"),
            "search the web for cats",
        )
        grammar = json.loads(command_grammar())
        self.assertNotIn("open grok", grammar)
        self.assertIn("open rock", grammar)
        self.assertIn("open git hub", grammar)
        self.assertIn("what can i say", grammar)
        self.assertEqual(grammar[-1], "[unk]")

    def test_open_grok_is_one_firefox_tab(self):
        desk = Desk()
        desk.add("firefox", "Mozilla Firefox")
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.windows[0]["title"] = "Grok — Mozilla Firefox"
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn)
        self.assertEqual(actor.accept("open rock"), "Grok is open.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://grok.com/")])
        self.assertEqual(actor.accept("open grok"), "Grok is open.")
        self.assertEqual(len(spawned), 1)

    def test_open_firefox_still_does_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)))
        self.assertEqual(actor.accept("open firefox"), "Firefox is not open.")
        self.assertEqual(spawned, [])

    def test_dry_run_and_read_only_do_not_open_a_page(self):
        spawned = []
        dry = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv))
        self.assertEqual(dry.accept("open claude"), "Claude would be opened.")
        locked = Actor(Desk(), CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv))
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

        actor = Actor(desk, CancelToken(), spawn=spawn)
        self.assertEqual(actor.accept("search the web for cats"), "Searching the web for cats.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://duckduckgo.com/?q=cats")])

    def test_dictation_on_a_page_does_not_press_enter(self):
        desk = Desk()
        wid = desk.add("firefox", "Claude — Mozilla Firefox")
        desk.activate(wid)
        desk.keys = []
        desk.pastes = []

        def paste_text(text):
            desk.pastes.append(text)
            return True

        def key(combo):
            desk.keys.append(combo)

        desk.paste_text = paste_text
        desk.key = key
        actor = Actor(desk, CancelToken(), spawn=lambda argv: (_ for _ in ()).throw(AssertionError("launched")))
        said = actor.accept("start writing")
        self.assertIn("Writing in Claude", said)
        self.assertIn("I will not press Enter", said)
        self.assertEqual(actor.accept("hello there"), "Typed into Claude. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertEqual(actor.accept("enter"), "I will not press Enter on this page.")
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo on the page.")
        self.assertEqual(desk.keys, [])

    def test_help_and_pause_do_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)))
        said = actor.accept("what can i say")
        self.assertIn("open rock", said)
        self.assertIn("I will not press Enter", said)
        self.assertEqual(actor.accept("pause listening"), "Paused.")
        self.assertEqual(actor.accept("open git hub"), "Voice OS is paused. Say resume listening.")
        self.assertEqual(actor.next_step(), "Say resume listening.")
        self.assertEqual(spawned, [])


class IsolationTests(unittest.TestCase):
    def test_command_modules_still_do_not_import_the_network(self):
        import ast

        for name in ("runtime.py", "registry.py", "policy.py", "audit.py", "task.py", "ptt.py"):
            source = (ROOT / "src" / "voice_os" / name).read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("voice_os.amo", source)
            self.assertNotIn("voice_os.extension", source)
            self.assertNotIn("voice_os.installcap", source)


if __name__ == "__main__":
    unittest.main()
