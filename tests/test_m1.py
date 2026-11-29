"""Push-to-talk commands: open an allowlisted app, or do nothing."""

from __future__ import annotations

import ast
import json
import os
import signal
import subprocess
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os.appcatalog import REMOTE
from voice_os.apps import APPS, focus_or_launch, resolve_app
from voice_os.cancel import CancelToken, Cancelled
from voice_os.desktop import Window
from voice_os.engine import Engine
from voice_os.parse import parse
from voice_os.paths import COMMAND_MODEL
from voice_os.ptt import Actor
from voice_os.session import Session

ROOT = Path(__file__).resolve().parents[1]


class Desk:
    def __init__(self):
        self.windows = []
        self.activated = []
        self.active = None
        self._next = 10

    def add(self, cls, title, width=800, height=600):
        self._next += 1
        self.windows.append(
            {"id": self._next, "cls": cls, "title": title, "w": width, "h": height}
        )
        return self._next

    def _get(self, wid):
        for item in self.windows:
            if item["id"] == wid:
                return item
        raise KeyError(wid)

    def windows_by_class(self, cls):
        return [item["id"] for item in self.windows if item["cls"] == cls]

    def windows_by_name(self, token):
        return [item["id"] for item in self.windows if token in item["title"]]

    def geometry(self, wid):
        item = self._get(wid)
        return 0, 0, item["w"], item["h"]

    def title(self, wid):
        return self._get(wid)["title"]

    def area(self, wid):
        _x, _y, width, height = self.geometry(wid)
        return width * height

    def activate(self, wid):
        self.activated.append(wid)
        item = self._get(wid)
        self.active = Window(wid, item["title"], item["cls"])

    def active_window(self):
        return self.active


class ParseTests(unittest.TestCase):
    def test_open_commands(self):
        opened = parse("open mousepad")
        self.assertEqual(opened.name, "open_app")
        self.assertEqual(opened.target, "mousepad")
        self.assertEqual(parse("please open the text editor").target, "text editor")
        self.assertEqual(parse("focus terminal").target, "terminal")
        self.assertEqual(parse("switch to the browser").target, "browser")
        self.assertEqual(parse("show mousepad").target, "mousepad")
        self.assertEqual(parse("open").kind, "dictation")
        self.assertEqual(parse("good morning").kind, "dictation")
        self.assertEqual(parse("stop").name, "stop")
        heard = parse("hey i can you open mozilla firefox")
        self.assertEqual(heard.name, "open_app")
        self.assertEqual(heard.target, "mozilla firefox")
        self.assertEqual(resolve_app(heard.target).key, "firefox")
        self.assertEqual(parse("oh been mozilla firefox").target, "mozilla firefox")
        self.assertEqual(parse("can you open vscode").target, "vscode")
        self.assertEqual(parse("open fire folks").target, "fire folks")
        self.assertEqual(resolve_app("fire folks").key, "firefox")
        self.assertEqual(resolve_app("fire fox").key, "firefox")
        self.assertEqual(resolve_app("visual studio code").key, "vscode")
        self.assertEqual(parse("do not open firefox").kind, "dictation")
        self.assertEqual(parse("show me the fields that still need information").kind, "dictation")
        self.assertIsNone(resolve_app("anydesk"))
        from voice_os.parse import command_grammar

        grammar = json.loads(command_grammar())
        self.assertIn("open firefox", grammar)
        self.assertIn("can you open visual studio code", grammar)
        self.assertIn("[unk]", grammar)
        self.assertIn("undo last action", grammar)
        self.assertIn("open rock", grammar)
        self.assertIn("open claude", grammar)
        self.assertIn("search the web for", grammar)
        self.assertIn("what are you doing", grammar)
        self.assertEqual(grammar[-1], "[unk]")

    def test_command_model_is_the_small_one(self):
        self.assertEqual(COMMAND_MODEL.name, "vosk-model-small-en-us-0.15")
        self.assertNotIn("lgraph", COMMAND_MODEL.name)


class ActorTests(unittest.TestCase):
    def test_missing_microphone_does_not_launch(self):
        desk = Desk()
        spawned = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        said = actor.accept("open mousepad", microphone_open=False)
        self.assertEqual(said, "No microphone is available.")
        self.assertEqual(spawned, [])

    def test_empty_transcript_does_not_launch(self):
        desk = Desk()
        spawned = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept(""), "I did not catch that.")
        self.assertEqual(actor.accept(None), "I did not catch that.")
        self.assertEqual(actor.accept("[unk]"), "I did not catch that.")
        self.assertEqual(spawned, [])

    def test_unrecognized_phrase_does_not_launch(self):
        desk = Desk()
        spawned = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("make me a sandwich"), "I did not catch that.")
        # Remote access is never started, installed or not; an open that is a sentence opens nothing.
        self.assertEqual(actor.accept("open anydesk"), REMOTE)
        self.assertEqual(actor.accept("can you open anydesk"), REMOTE)
        self.assertEqual(actor.accept("open the door for me please"), "I cannot open that.")
        self.assertEqual(actor.accept("do not open firefox"), "I did not catch that.")
        self.assertEqual(spawned, [])

    def test_heard_firefox_and_vscode_phrases_focus_open_windows(self):
        desk = Desk()
        firefox = desk.add("firefox", "Mozilla Firefox", 1200, 800)
        code = desk.add("code", "Welcome - OS - Visual Studio Code", 1400, 900)
        spawned = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("hey i can you open mozilla firefox"), "Firefox is open.")
        self.assertEqual(actor.accept("oh been mozilla firefox"), "Firefox is open.")
        self.assertEqual(actor.accept("can you open visual studio code"), "Visual Studio Code is open.")
        self.assertEqual(actor.accept("open fire folks"), "Firefox is open.")
        self.assertEqual(desk.activated, [firefox, firefox, code, firefox])
        self.assertEqual(spawned, [])

    def test_stop_before_launch(self):
        token = CancelToken()
        token.cancel()
        spawned = []
        actor = Actor(Desk(), token, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("open mousepad"), "Stopped.")
        self.assertEqual(spawned, [])

    def test_stop_during_launch_does_not_focus(self):
        desk = Desk()
        token = CancelToken()
        processes = []

        def spawn(_argv):
            proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
            processes.append(proc)
            token.cancel()
            desk.add("mousepad", "Untitled - Mousepad")
            return proc

        actor = Actor(desk, token, spawn=spawn, effects=memory_log())
        try:
            self.assertEqual(actor.accept("open mousepad"), "Stopped. It may have taken effect.")
            self.assertEqual(desk.activated, [])
            # The editor that started is not ended: Stop never terminates an app it opened (REQ-P7-001.3).
            with self.assertRaises(subprocess.TimeoutExpired):
                processes[0].wait(timeout=0.5)
        finally:
            for proc in processes:
                if proc.poll() is None:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)

    def test_firefox_is_focused_or_started(self):
        desk = Desk()
        spawned = []
        # "focus" never starts a program; "open" starts Firefox when it is closed (AIOS brief, 2026-10-30).
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv) or None, effects=memory_log())
        self.assertEqual(actor.accept("focus firefox"), "Firefox is not open.")
        self.assertEqual(spawned, [])
        self.assertEqual(APPS["firefox"].launch, ("firefox",))
        started = Desk()

        def start(argv):
            spawned.append(tuple(argv))
            started.add("firefox", "Mozilla Firefox", 1200, 800)

        opener = Actor(started, CancelToken(), spawn=start, effects=memory_log())
        self.assertEqual(opener.accept("open firefox"), "Firefox is open.")
        self.assertEqual(spawned, [("firefox",)])
        self.assertEqual(opener.accept("open firefox"), "Firefox is open.")
        self.assertEqual(spawned, [("firefox",)])

        wid = desk.add("firefox", "Inbox — Mozilla Firefox", 1200, 800)
        reused = []
        said = focus_or_launch(resolve_app("browser"), desk, CancelToken(), spawn=lambda argv: reused.append(argv))
        self.assertEqual(said, "Firefox is open.")
        self.assertEqual(desk.activated, [wid])
        self.assertEqual(reused, [])

    def test_open_mousepad_on_a_fake_desktop(self):
        desk = Desk()
        tiny = desk.add("mousepad", "Mousepad", 10, 10)
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("mousepad", "Untitled - Mousepad", 900, 700)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("open the text editor"), "Mousepad is open.")
        self.assertEqual(spawned, [APPS["mousepad"].launch])
        self.assertNotEqual(desk.activated, [tiny])
        self.assertIn("mousepad", desk.active.cls)

    def test_terminal_launch_does_not_reuse_another_terminal(self):
        desk = Desk()
        user_wid = desk.add("xfce4-terminal", "ahmad@acer: ~", 1000, 700)
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("xfce4-terminal", "Voice OS terminal", 900, 600)
            return None

        said = focus_or_launch(resolve_app("terminal"), desk, CancelToken(), spawn=spawn)
        self.assertEqual(said, "Terminal is open.")
        self.assertEqual(spawned, [APPS["terminal"].launch])
        self.assertIn("--disable-server", APPS["terminal"].launch)
        self.assertNotIn(user_wid, desk.activated)
        self.assertIn("Voice OS terminal", desk.active.title)

    def test_pause_ignores_open_until_resume(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("mousepad", "Untitled - Mousepad", 900, 700)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("pause listening"), "Paused. Say Layla, resume to go on.")
        self.assertEqual(
            actor.accept("open mousepad"),
            "Layla is paused. Say resume listening.",
        )
        self.assertEqual(actor.accept(None), "Layla is paused.")
        self.assertEqual(spawned, [])
        self.assertEqual(actor.accept("what did you hear"), "I heard pause listening.")
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo.")
        self.assertEqual(actor.accept("resume listening"), "Listening resumed.")
        self.assertEqual(actor.accept("open mousepad"), "Mousepad is open.")
        self.assertEqual(len(spawned), 1)

    def test_status_questions_do_not_launch(self):
        desk = Desk()
        spawned = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("what did you hear"), "I have not heard anything.")
        self.assertEqual(actor.accept("open anydesk"), REMOTE)
        self.assertEqual(actor.accept("what did you hear"), "I heard open anydesk.")
        self.assertEqual(actor.accept("what are you about to do"), "I am not about to do anything.")
        self.assertEqual(actor.accept("why do you need approval"), "Nothing is waiting for approval.")
        self.assertEqual(actor.accept("what failed"), "Nothing has failed.")
        actor.runtime.plan_text = "Plan: Open Mousepad. planned."
        self.assertEqual(actor.accept("show the current plan"), "Plan: Open Mousepad. planned.")
        self.assertEqual(actor.accept("repeat the last result"), "Plan: Open Mousepad. planned.")
        actor.runtime.audit.append(
            {
                "capability": "launch_application",
                "outcome": "Firefox is not open.",
                "verified": False,
                "evidence": "no window",
            }
        )
        self.assertEqual(
            actor.accept("what failed"),
            "Firefox is not open. Evidence: no window.",
        )
        self.assertEqual(actor.accept("what did you hear"), "I heard open anydesk.")
        from voice_os.task import Task

        actor.runtime.pending = Task(id="1", goal="Install uBlock Origin.", risk=2, steps=[])
        self.assertEqual(
            actor.accept("why do you need approval"),
            "Tier 2. Install uBlock Origin waits for approval. I have not done it.",
        )
        self.assertEqual(
            actor.accept("what are you about to do"),
            "I am about to Install uBlock Origin. Say approve or reject.",
        )
        plan, approval, _last = actor.board_lines()
        self.assertEqual(plan, "Plan: Open Mousepad. planned.")
        self.assertIn("Install uBlock Origin", approval)
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo.")
        self.assertIsNotNone(actor.runtime.pending)
        actor.runtime.pending = None
        self.assertEqual(actor.accept("cancel everything"), "Cancelled.")
        self.assertEqual(actor.board_lines()[1], "none")
        self.assertEqual(spawned, [])

    def test_dry_run_does_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), dry_run=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("open mousepad"), "Mousepad would be opened.")
        self.assertEqual(spawned, [])

    def test_typed_phrase_uses_the_same_answers(self):
        from voice_os.__main__ import answer_phrase
        from voice_os.audit import AuditLog

        spawned = []
        desk = Desk()
        heard = answer_phrase(
            "what did you hear",
            desktop=desk,
            audit=AuditLog(),
            spawn=lambda argv: spawned.append(argv),
        )
        undone = answer_phrase(
            "undo last action",
            desktop=desk,
            audit=AuditLog(),
            spawn=lambda argv: spawned.append(argv),
        )
        self.assertEqual(heard, "I have not heard anything.")
        self.assertEqual(undone, "There is no safe undo.")
        self.assertNotIn("I can write", undone)
        self.assertEqual(spawned, [])

    def test_repeat_and_status_do_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("what are you doing"), "Layla is idle.")
        self.assertEqual(actor.accept("repeat that"), "Layla is idle.")
        self.assertEqual(spawned, [])


class CancelTests(unittest.TestCase):
    def test_cancel_kills_the_process_group(self):
        token = CancelToken()
        proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
        try:
            token.track(proc)
            token.cancel()
            proc.wait(timeout=2)
            self.assertIsNotNone(proc.returncode)
            with self.assertRaises(Cancelled):
                token.check()
        finally:
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)


class IsolationTests(unittest.TestCase):
    def test_command_modules_do_not_import_the_network(self):
        for name in ("ptt.py", "apps.py", "cancel.py"):
            path = ROOT / "src" / "voice_os" / name
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("addons.mozilla", source)
            self.assertNotIn("voice_os.amo", source)
            tree = ast.parse(source)
            modules = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
            for module in modules:
                self.assertNotIn("urllib", module)
                self.assertNotIn("amo", module.split("."))
                self.assertFalse(module.startswith("http"))


class EngineTests(unittest.TestCase):
    def test_dry_run_open_does_not_touch_the_desktop(self):
        class Exploding:
            def windows_by_class(self, _cls):
                raise AssertionError("desktop used")

            def windows_by_name(self, _token):
                raise AssertionError("desktop used")

            def activate(self, _wid):
                raise AssertionError("desktop used")

        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(
                lambda _text: None,
                dry_run=True,
                desktop=Exploding(),
                session=Session.load(Path(folder) / "session.json"),
                a11y=None,
                screen=object(), effects=memory_log())
            opened = engine.handle("computer open mousepad")
            self.assertEqual(opened.say, "Mousepad would be opened.")
            blocked = engine.handle("open anydesk", follow=True)
            self.assertEqual(blocked.say, REMOTE)

    def test_open_while_writing_is_text(self):
        class Notes:
            def __init__(self):
                self.window = Window(7, "Notes", "mousepad")
                self.typed = []

            def active_window(self):
                return self.window

            def activate(self, _wid):
                return None

            def type_text(self, text):
                self.typed.append(text)

            def windows_by_class(self, _cls):
                raise AssertionError("launched")

            def windows_by_name(self, _token):
                raise AssertionError("launched")

        notes = Notes()
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(
                lambda _text: None,
                desktop=notes,
                session=Session.load(Path(folder) / "session.json"),
                a11y=None,
                screen=None, effects=memory_log())
            engine.handle("computer start writing")
            engine.handle("open mousepad")
            # Any other name, and a program that is never started, stay words of the text too.
            engine.handle("open lichess")
            engine.handle("go to settings")
        self.assertEqual(notes.typed, ["Open mousepad", " Open lichess", " Go to settings"])


class MicrophoneChoice(unittest.TestCase):
    def test_sof_hda_listing_includes_the_laptop_mic_and_ranks_the_webcam_first(self):
        from voice_os.listen import devices_from_listing, select_device

        listing = """\
card 0: sofhdadsp [sof-hda-dsp], device 0: HDA Analog (*) []
card 0: sofhdadsp [sof-hda-dsp], device 6: DMIC (*) []
card 0: sofhdadsp [sof-hda-dsp], device 7: DMIC16kHz (*) []
card 1: C920 [HD Pro Webcam C920], device 0: USB Audio [USB Audio]
"""
        devices = devices_from_listing(listing)
        self.assertEqual(
            devices,
            [
                ("plughw:1,0", "HD Pro Webcam C920 USB Audio"),
                ("plughw:0,6", "sof-hda-dsp DMIC"),
                ("plughw:0,7", "sof-hda-dsp DMIC16kHz"),
                ("plughw:0,0", "sof-hda-dsp HDA Analog"),
            ],
        )
        muted = {"plughw:1,0": 0.0, "plughw:0,6": 490.0, "plughw:0,0": 7.4}
        self.assertEqual(select_device(devices, muted), ("plughw:0,6", "sof-hda-dsp DMIC"))
        self.assertEqual(
            select_device(devices, {"plughw:1,0": 80.0, "plughw:0,6": 490.0}),
            ("plughw:1,0", "HD Pro Webcam C920 USB Audio"),
        )


if __name__ == "__main__":
    unittest.main()
