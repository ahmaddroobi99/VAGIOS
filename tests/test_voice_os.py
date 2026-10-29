"""Logic tests for voice commands, sessions, and the extension plan."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from voice_os.amo import Addon, AddonLookupError, _score, choose
from voice_os.desktop import Window
from voice_os.engine import DryInstaller, Engine
from voice_os.extension import _confirm_add
from voice_os.parse import parse, strip_wake
from voice_os.screen import (
    Word,
    best_name_hit,
    choose_confirm_button,
    choose_page_add_button,
    find_photon_buttons,
    find_phrase,
)
from voice_os.session import Session
from voice_os.text import apply_punctuation


class FakeDesktop:
    def __init__(self, title="Notes", cls="mousepad"):
        self.window = Window(7, title, cls)
        self.keys: list[str] = []
        self.typed: list[str] = []
        self.clicks: list[tuple[int, int]] = []

    def active_window(self):
        return self.window

    def activate(self, wid):
        self.keys.append(f"activate:{wid}")

    def key(self, combo):
        self.keys.append(combo)

    def type_text(self, text):
        self.typed.append(text)

    def click(self, x, y):
        self.clicks.append((x, y))


class NoA11y:
    def focus_field(self, index):
        return False

    def focus_sheet(self, name):
        return False

    def editable_count(self):
        return 0


class FakeInstaller:
    def __init__(self):
        self.installed = []

    def install_addon(self, addon):
        self.installed.append(addon.name)
        return f"{addon.name} is installed."

    def finish(self, pending):
        if not pending:
            return "There is no extension waiting to finish."
        return f"{pending['name']} is installed."


def word(text, left, top, line=1, conf=90):
    return Word(text=text, left=left, top=top, width=40, height=16, conf=conf, line=(1, 1, line))


class ParseTests(unittest.TestCase):
    def test_extension_queries(self):
        self.assertEqual(parse("download extension ublock origin").query, "ublock origin")
        self.assertEqual(parse("install the privacy badger extension").query, "privacy badger")
        self.assertEqual(parse("add the extension called bitwarden").query, "bitwarden")
        self.assertEqual(parse("please get the browser extension dark reader").query, "dark reader")

    def test_controls(self):
        self.assertEqual(parse("next field").name, "next_field")
        self.assertEqual(parse("previous sheet").name, "previous_sheet")
        self.assertEqual(parse("field two").field_number, 2)
        self.assertEqual(parse("resume sheet budget notes").sheet, "budget notes")
        self.assertEqual(parse("resume field 3").name, "resume")
        self.assertEqual(parse("make it all set").name, "finish_install")
        self.assertEqual(parse("stop writing").name, "stop")

    def test_writing_and_wake(self):
        self.assertEqual(parse("write hello period").text, "hello period")
        self.assertEqual(parse("start writing").kind, "start_writing")
        self.assertEqual(parse("good morning").kind, "dictation")
        rest, woke = strip_wake("computer download extension ublock origin")
        self.assertTrue(woke)
        self.assertEqual(rest, "download extension ublock origin")
        self.assertEqual(strip_wake("hello")[1], False)


class TextTests(unittest.TestCase):
    def test_punctuation(self):
        self.assertEqual(apply_punctuation("hello period how are you question mark"), "Hello. How are you?")
        self.assertEqual(apply_punctuation("first line new line second"), "First line\nsecond")


class SessionTests(unittest.TestCase):
    def test_resume_keeps_each_field_and_sheet(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session.load(Path(folder) / "session.json")
            session.begin_writing(4, "Form", "firefox")
            session.append_text("Hello.")
            session.move_field(1)
            session.append_text("World")
            session.move_sheet(name="Budget")
            session.append_text("40")
            session.mode = "idle"
            session.save()

            loaded = Session.load(session.path)
            self.assertEqual(loaded.mode, "idle")
            budget = loaded.select(sheet="Budget")
            self.assertEqual(budget.typed, "40")
            first = loaded.select(field=0)
            self.assertEqual(first.typed, "Hello.")
            self.assertEqual(first.field_index, 0)
            second = loaded.select(field=1)
            self.assertEqual(second.typed, "World")


class ScreenTests(unittest.TestCase):
    def test_exact_name_beats_a_longer_name(self):
        words = [
            word("uBlock", 10, 200, line=1),
            word("Origin", 60, 200, line=1),
            word("uBlock", 10, 280, line=2),
            word("Origin", 60, 280, line=2),
            word("Lite", 120, 280, line=2),
        ]
        hit = best_name_hit(words, "uBlock Origin")
        self.assertEqual(hit.top, 200)

    def test_hyphen_is_ignored(self):
        words = [word("Search", 10, 40), word("for", 60, 40), word("add-ons", 100, 40)]
        hit = find_phrase(words, "search for addons")
        self.assertIsNotNone(hit)
        self.assertEqual(hit.cy, 40 + 8)

    def test_photon_blue_button_is_the_add_control(self):
        from PIL import Image

        image = Image.new("RGB", (800, 500), (32, 18, 58))
        # Hover blue, the shade the button takes while the pointer is on it.
        for y in range(300, 358):
            for x in range(420, 760):
                image.putpixel((x, y), (0, 62, 170))
        # A link and the phone art must not count as the install button.
        for x in range(200, 280):
            image.putpixel((x, 380), (68, 152, 177))
        for y in range(420, 450):
            for x in range(500, 560):
                image.putpixel((x, y), (117, 67, 227))
        path = Path(tempfile.mkdtemp()) / "page.png"
        image.save(path)
        buttons = find_photon_buttons(path)
        hit = choose_page_add_button(buttons, 500)
        self.assertIsNotNone(hit)
        self.assertGreater(hit.left, 400)
        self.assertGreater(hit.top, 280)
        self.assertLess(hit.top, 320)
        self.assertGreater(hit.width, 300)

    def test_prompt_add_is_the_filled_button_not_the_link(self):
        from PIL import Image

        image = Image.new("RGB", (535, 446), (56, 56, 60))
        for x in range(52, 140):
            image.putpixel((x, 360), (53, 132, 228))
        for y in range(386, 422):
            for x in range(449, 512):
                image.putpixel((x, y), (53, 132, 228))
        path = Path(tempfile.mkdtemp()) / "prompt.png"
        image.save(path)
        buttons = find_photon_buttons(path)
        hit = choose_confirm_button(buttons)
        self.assertIsNotNone(hit)
        self.assertGreater(hit.left, 400)
        self.assertGreater(hit.top, 360)

    def test_confirm_add_is_the_button_beside_cancel(self):
        words = [
            word("Add", 20, 180, line=3),
            word("to", 70, 180, line=3),
            word("Firefox", 110, 180, line=3),
            word("Cancel", 700, 80, line=4),
            word("Add", 790, 82, line=4),
        ]
        confirm = _confirm_add(words)
        self.assertEqual(confirm.left, 790)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.desktop = FakeDesktop()
        self.spoken = []
        self.installer = FakeInstaller()
        self.engine = Engine(
            self.spoken.append,
            desktop=self.desktop,
            session=Session.load(Path(self.folder.name) / "session.json"),
            installer=self.installer,
            a11y=NoA11y(),
            screen=None,
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_wake_is_required_until_a_follow_up(self):
        ignored = self.engine.handle("write hello")
        self.assertTrue(ignored.ignore)
        self.assertEqual(self.desktop.typed, [])

    def test_dictation_then_next_field_then_resume(self):
        started = self.engine.handle("computer write hello period", follow=False)
        self.assertEqual(started.say, "Writing.")
        self.assertEqual(self.desktop.typed, ["Hello."])
        self.engine.handle("next field")
        self.assertIn("Tab", self.desktop.keys)
        self.engine.handle("world")
        self.engine.handle("stop writing")
        self.assertEqual(self.engine.session.mode, "idle")
        resumed = self.engine.handle("computer resume field 1")
        self.assertIn("Resumed", resumed.say)
        self.assertEqual(self.engine.session.target.field_index, 0)
        self.assertEqual(self.engine.session.target.typed, "Hello.")
        other = self.engine.session.select(field=1)
        self.assertEqual(other.typed, "World")

    def test_sheet_shortcut_follows_the_app(self):
        self.desktop.window = Window(7, "Budget - Google Sheets", "Navigator")
        self.engine.handle("start writing", follow=True)
        self.engine.handle("next sheet", follow=True)
        self.assertIn("ctrl+shift+Page_Down", self.desktop.keys)

    def test_scratch_undoes_the_last_phrase(self):
        self.engine.handle("start writing", follow=True)
        self.engine.handle("hello", follow=True)
        self.engine.handle("scratch that", follow=True)
        self.assertIn("ctrl+z", self.desktop.keys)
        self.assertEqual(self.engine.session.target.chunks, [])

    def test_download_is_three_spoken_steps(self):
        addon = Addon("uBlock Origin", "ublock-origin", "uBlock0@raymondhill.net", "https://example/addon", "https://example/file.xpi")
        spoken = []
        said = DryInstaller(spoken.append).install_addon(addon)
        self.assertEqual(
            spoken,
            [
                "Opening the browser to extensions.",
                "Searching for uBlock Origin.",
                "Downloading uBlock Origin.",
                "Finishing setup for uBlock Origin.",
            ],
        )
        self.assertIn("would be installed", said)

    def test_download_command_uses_the_real_match(self):
        addon = Addon(
            "uBlock Origin",
            "ublock-origin",
            "uBlock0@raymondhill.net",
            "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/",
            "https://addons.mozilla.org/firefox/downloads/file/1/ublock.xpi",
            "Raymond Hill",
        )

        def fake_choose(_query):
            return addon

        import voice_os.engine as engine_module

        original = engine_module.choose
        engine_module.choose = fake_choose
        try:
            outcome = self.engine.handle("computer download extension you block origin")
            self.assertEqual(self.installer.installed, [])
            self.assertEqual(outcome.say, "Say approve to install uBlock Origin by Raymond Hill.")
            self.assertIsNone(self.engine.session.pending_extension)
            refused = self.engine.handle("yes", follow=True)
            self.assertEqual(refused.say, "Say approve or reject.")
            self.assertEqual(self.installer.installed, [])
            approved = self.engine.handle("approve", follow=True)
        finally:
            engine_module.choose = original
        self.assertEqual(self.installer.installed, ["uBlock Origin"])
        self.assertEqual(approved.say, "uBlock Origin is installed.")
        self.assertIsNone(self.engine.session.pending_extension)


class ChooseTests(unittest.TestCase):
    def test_exact_name_wins(self):
        full = Addon("uBlock Origin", "ublock-origin", "a", "https://a", "https://a.xpi")
        lite = Addon("uBlock Origin Lite", "ublock-origin-lite", "b", "https://b", "https://b.xpi")
        self.assertGreater(_score("ublock origin", full), _score("ublock origin", lite))

        def fake_search(query, limit=8):
            return [lite, full]

        import voice_os.amo as amo

        original = amo.search
        amo.search = fake_search
        try:
            picked = choose("you block origin")
        finally:
            amo.search = original
        self.assertEqual(picked.guid, "a")

    def test_a_longer_name_is_not_a_match(self):
        lite = Addon("uBlock Origin Lite", "ublock-origin-lite", "b", "https://b", "https://b.xpi", "Raymond Hill")

        def fake_search(query, limit=8):
            return [lite]

        import voice_os.amo as amo

        original = amo.search
        amo.search = fake_search
        try:
            with self.assertRaises(AddonLookupError):
                choose("ublock origin")
        finally:
            amo.search = original

    def test_publisher_comes_from_the_author(self):
        from voice_os.amo import _addon

        addon = _addon({
            "name": {"en-US": "uBlock Origin"},
            "slug": "ublock-origin",
            "guid": "uBlock0@raymondhill.net",
            "url": "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/",
            "authors": [{"name": "Raymond Hill"}],
            "current_version": {"file": {"url": "https://addons.mozilla.org/firefox/downloads/file/1/u.xpi"}},
        })
        self.assertIsNotNone(addon)
        self.assertEqual(addon.publisher, "Raymond Hill")
        self.assertIsNone(_addon({"slug": "slopblock-origin", "guid": "x", "url": "https://addons.mozilla.org/en-US/firefox/addon/slopblock-origin/"}))


class SpeechTests(unittest.TestCase):
    def test_amy_is_the_reply_voice_when_the_files_exist(self) -> None:
        from voice_os.speech import speak_argv

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "en_US-amy-medium.onnx"
            model.write_bytes(b"voice")
            (root / "en_US-amy-medium.onnx.json").write_text("{}", encoding="utf-8")
            piper = root / "piper"
            piper.write_text("#!/bin/sh\n", encoding="utf-8")
            piper.chmod(0o755)
            argv = speak_argv("Hello there", piper=piper, model=model)
        self.assertEqual(argv[0], str(piper))
        self.assertIn("-m", argv)
        self.assertIn(str(model), argv)
        self.assertNotIn("Hello there", argv)

    def test_espeak_speaks_when_amy_is_missing(self) -> None:
        from voice_os.speech import speak_argv

        argv = speak_argv(
            "Hello there",
            piper=Path("/tmp/voice-os-no-piper"),
            model=Path("/tmp/voice-os-no-amy.onnx"),
        )
        self.assertEqual(argv[:3], ["espeak", "-s", "155"])
        self.assertEqual(argv[-1], "Hello there")

    def test_ryan_is_the_soundcloud_voice_and_amy_can_return(self) -> None:
        from tests.test_m1 import Desk
        from voice_os import speech
        from voice_os.cancel import CancelToken
        from voice_os.parse import command_grammar
        from voice_os.ptt import Actor

        previous = speech._ACTIVE
        try:
            said = speech.use_voice("ryan")
            self.assertEqual(said, "Ryan is speaking.")
            argv = speech.speak_argv("Hello there")
            self.assertTrue(any(item.endswith("en_US-ryan-medium.onnx") for item in argv))
            self.assertNotIn("Hello there", argv)
            self.assertEqual(speech.voice_label(), "Ryan (en_US-ryan-medium)")
            actor = Actor(Desk(), CancelToken())
            self.assertEqual(actor.accept("amy voice"), "Amy is speaking.")
            self.assertTrue(any(item.endswith("en_US-amy-medium.onnx") for item in speech.speak_argv("ready")))
            self.assertEqual(actor.accept("sound cloud voice"), "Ryan is speaking.")
            self.assertEqual(speech.voice_label(), "Ryan (en_US-ryan-medium)")
            self.assertIn("sound cloud voice", command_grammar())
            self.assertIn("amy voice", command_grammar())
        finally:
            speech._ACTIVE = previous
            speech._ENGINE.reset()


if __name__ == "__main__":
    unittest.main()
