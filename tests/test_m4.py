"""Push-to-talk dictation: insert into Mousepad and read it back."""

from __future__ import annotations

import ast
import json
import unittest
from types import SimpleNamespace
from unittest import mock
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.ptt import Actor

ROOT = Path(__file__).resolve().parents[1]


class Pad:
    def __init__(self):
        self.windows = []
        self.activated = []
        self.active = None
        self.keys = []
        self.pastes = []
        self.body = {}
        self.clip = "secret-clipboard"
        self.selection = ""
        self._next = 10
        self.stick = True

    def add(self, cls, title, width=800, height=600, pid=4242):
        self._next += 1
        wid = self._next
        self.windows.append(
            {"id": wid, "cls": cls, "title": title, "w": width, "h": height, "pid": pid}
        )
        self.body[wid] = ""
        return wid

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

    def pid(self, wid):
        return self._get(wid)["pid"]

    def activate(self, wid):
        self.activated.append(wid)
        if not self.stick:
            return
        item = self._get(wid)
        self.active = Window(wid, item["title"], item["cls"])

    def focus(self, wid):
        item = self._get(wid)
        self.active = Window(wid, item["title"], item["cls"])

    def active_window(self):
        return self.active

    def paste_text(self, text):
        self.pastes.append(text)
        wid = self.active.id
        self.body[wid] = self.body.get(wid, "") + text
        return True

    def key(self, combo):
        self.keys.append(combo)
        if self.active is None:
            return
        wid = self.active.id
        if combo == "ctrl+a":
            self.selection = self.body.get(wid, "")
        elif combo == "ctrl+c":
            self.clip = self.selection
        elif combo == "End":
            self.selection = ""

    def clipboard_text(self):
        return self.clip

    def set_clipboard_text(self, text):
        self.clip = text


def _actor(desk, **kwargs):
    kwargs.setdefault("effects", memory_log())
    return Actor(desk, CancelToken(), **kwargs)


class InsertTests(unittest.TestCase):
    def test_write_inserts_and_read_back_comes_from_the_editor(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        self.assertEqual(actor.accept("start writing"), "Writing in Mousepad.")
        self.assertEqual(actor.accept("write hello period"), "Wrote that.")
        self.assertEqual(desk.pastes, ["Hello."])
        self.assertEqual(desk.body[wid], "Hello.")
        self.assertEqual(actor.accept("read that"), "Hello.")
        self.assertEqual(desk.clip, "secret-clipboard")
        self.assertIn("ctrl+a", desk.keys)
        self.assertIn("ctrl+c", desk.keys)
        wrote = actor.runtime.audit.records[-2]
        read = actor.runtime.audit.records[-1]
        self.assertEqual(wrote["capability"], "insert_text")
        self.assertEqual(wrote["arguments"], {"target": "mousepad", "chars": 6})
        self.assertTrue(wrote["verified"])
        self.assertEqual(wrote["evidence"], "editor read-back matched")
        self.assertNotIn("Hello", json.dumps(wrote["arguments"]))
        self.assertEqual(read["capability"], "read_editor")
        self.assertEqual(read["tier"], 0)
        self.assertEqual(read["outcome"], "Read Mousepad.")
        self.assertNotIn("Hello", json.dumps(read))

    def test_words_after_mousepad_opens_are_typed(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        actor = _actor(desk, spawn=lambda argv: (_ for _ in ()).throw(AssertionError(argv)))
        self.assertEqual(actor.accept("open mousepad"), "Mousepad is open.")
        self.assertEqual(actor.site_mode, "mousepad")
        self.assertEqual(actor.accept("hello period"), "Wrote that.")
        self.assertEqual(desk.pastes, ["Hello."])
        self.assertEqual(desk.body[wid], "Hello.")
        self.assertFalse(actor.writer.drafting)
        found = actor.accept("find cancel token")
        self.assertNotIn("Wrote", found)
        self.assertEqual(desk.pastes, ["Hello."])

    def test_later_hold_inserts_until_stop_writing(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        actor.accept("hello period")
        actor.accept("and goodbye")
        self.assertEqual(desk.body[wid], "Hello. And goodbye")
        self.assertEqual(actor.accept("read back"), "Hello. And goodbye")
        self.assertEqual(actor.accept("stop writing"), "Stopped writing.")
        self.assertFalse(actor.cancel.cancelled)
        self.assertEqual(actor.accept("again"), "I did not catch that.")
        self.assertEqual(desk.body[wid], "Hello. And goodbye")

    def test_phrase_without_drafting_does_not_type(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        self.assertEqual(actor.accept("make me a sandwich"), "I did not catch that.")
        self.assertEqual(actor.accept(""), "I did not catch that.")
        self.assertEqual(actor.accept(None), "I did not catch that.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.keys, [])

    def test_empty_transcript_does_not_type_while_drafting(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        before = len(actor.runtime.audit.records)
        self.assertEqual(actor.accept(""), "I did not catch that.")
        self.assertEqual(actor.accept(None), "I did not catch that.")
        self.assertEqual(len(actor.runtime.audit.records), before)
        self.assertEqual(desk.pastes, [])

    def test_drafting_does_not_launch_from_a_sentence(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        spawned = []
        actor = _actor(desk, spawn=lambda argv: spawned.append(argv))
        actor.accept("start writing")
        self.assertEqual(actor.accept("open mousepad"), "Wrote that.")
        self.assertEqual(spawned, [])
        self.assertIn("Open mousepad", desk.body[wid])

    def test_pause_writing_is_not_pause_listening(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            return None

        actor = _actor(desk, spawn=spawn)
        self.assertEqual(actor.accept("pause writing"), "Writing is not started.")
        self.assertFalse(actor.paused)
        self.assertEqual(actor.accept("open mousepad"), "Mousepad is open.")
        actor.accept("start writing")
        self.assertEqual(actor.accept("pause writing"), "Writing paused.")
        self.assertFalse(actor.paused)
        self.assertEqual(actor.accept("hello"), "Writing is paused.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(actor.accept("resume writing"), "Writing resumed.")
        self.assertEqual(actor.accept("hello"), "Wrote that.")
        self.assertEqual(desk.pastes, ["Hello"])

    def test_scratch_undoes_one_phrase(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        self.assertEqual(actor.accept("scratch that"), "Nothing to scratch.")
        self.assertNotIn("ctrl+z", desk.keys)
        actor.accept("start writing")
        actor.accept("write hello period")
        self.assertEqual(actor.accept("scratch that"), "Scratched that.")
        self.assertEqual(desk.keys.count("ctrl+z"), 1)
        actor.accept("write hello again")
        self.assertEqual(actor.accept("undo last action"), "Scratched that.")
        self.assertEqual(desk.keys.count("ctrl+z"), 2)
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo.")
        self.assertEqual(desk.keys.count("ctrl+z"), 2)
        record = actor.runtime.audit.records[-1]
        self.assertEqual(record["capability"], "scratch_text")
        self.assertEqual(record["arguments"], {"target": "mousepad", "chars": 0})

    def test_accessibility_text_is_the_read_back(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(
            desk,
            command_line=lambda _pid: "mousepad --disable-server -o window",
            reader=lambda _pid: desk.body.get(wid, ""),
        )
        self.assertEqual(actor.accept("start writing"), "Writing in Mousepad.")
        self.assertEqual(actor.accept("write hello period"), "Wrote that.")
        self.assertEqual(actor.accept("and goodbye"), "Wrote that.")
        self.assertEqual(desk.body[wid], "Hello. And goodbye")
        self.assertNotIn("ctrl+a", desk.keys)
        self.assertNotIn("ctrl+c", desk.keys)
        self.assertEqual(actor.accept("read that"), "Hello. And goodbye")
        self.assertEqual(actor.runtime.audit.records[-1]["evidence"], "accessibility")
        self.assertEqual(actor.runtime.audit.records[-2]["evidence"], "accessibility text matched")

    def test_punctuation_is_not_stored_in_the_arguments(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        self.assertEqual(actor.accept("write hello semicolon"), "Wrote that.")
        self.assertEqual(desk.body[wid], "Hello;")
        record = actor.runtime.audit.records[-1]
        self.assertNotIn(";", json.dumps(record["arguments"]))
        self.assertNotIn(";", record["outcome"])
        self.assertEqual(actor.accept("new line"), "Wrote that.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual(record["arguments"], {"target": "mousepad", "chars": 1})
        self.assertNotIn("\n", record["outcome"])
        self.assertNotIn("\n", json.dumps(record["arguments"]))


class FocusTests(unittest.TestCase):
    def test_wrong_window_is_not_typed(self):
        desk = Pad()
        desk.add("mousepad", "Untitled 1 - Mousepad")
        terminal = desk.add("xfce4-terminal", "ahmad@acer: ~", pid=275136)
        firefox = desk.add("firefox", "stage", pid=301690)
        actor = _actor(desk)
        desk.focus(terminal)
        self.assertEqual(actor.accept("start writing"), "The editor is not in focus.")
        self.assertEqual(actor.accept("write hello period"), "The editor is not in focus.")
        desk.focus(firefox)
        self.assertEqual(actor.accept("read that"), "The editor is not in focus.")
        self.assertEqual(desk.pastes, [])
        self.assertNotIn("ctrl+a", desk.keys)
        self.assertNotIn("ctrl+c", desk.keys)
        self.assertNotIn("ctrl+v", desk.keys)

    def test_blocked_pid_and_tiny_window_are_not_typed(self):
        desk = Pad()
        daily = desk.add("mousepad", "Not really", pid=301690)
        tiny = desk.add("mousepad", "placeholder", width=10, height=10, pid=50)
        marked = desk.add("mousepad", "Untitled", pid=77)
        actor = _actor(desk, command_line=lambda pid: "stage-desk/index.html" if pid == 77 else "")
        for wid in (daily, tiny, marked):
            desk.focus(wid)
            self.assertEqual(actor.accept("write hello period"), "The editor is not in focus.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.keys, [])

    def test_user_terminal_pid_is_not_typed(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled", pid=275136)
        desk.focus(wid)
        actor = _actor(desk)
        self.assertEqual(actor.accept("write hello"), "The editor is not in focus.")
        self.assertEqual(desk.pastes, [])

    def test_missing_window_does_not_type(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        desk.windows = [item for item in desk.windows if item["id"] != wid]
        desk.active = None
        self.assertEqual(actor.accept("hello"), "The editor is gone.")
        self.assertEqual(desk.pastes, [])
        self.assertFalse(actor.writer.drafting)
        with mock.patch("voice_os.presence.time.localtime", return_value=SimpleNamespace(tm_hour=8)):
            self.assertEqual(actor.accept("hello"), "Good morning. What can I do for you?")

    def test_focus_lost_before_the_key_does_not_type(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        other = desk.add("xfce4-terminal", "ahmad@acer: ~", pid=275136)
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        desk.stick = False
        desk.focus(other)
        self.assertEqual(actor.accept("write hello period"), "The editor is not in focus.")
        self.assertEqual(desk.pastes, [])
        self.assertNotIn("ctrl+a", desk.keys)

    def test_nothing_focused_does_not_type(self):
        desk = Pad()
        desk.add("mousepad", "Untitled 1 - Mousepad")
        actor = _actor(desk)
        self.assertEqual(actor.accept("start writing"), "The editor is not in focus.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.activated, [])


class GateTests(unittest.TestCase):
    def test_dry_run_and_read_only_do_not_type(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        dry = _actor(desk, dry_run=True)
        self.assertEqual(dry.accept("write hello period"), "I would write that in Mousepad.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.keys, [])
        locked = _actor(desk, read_only=True)
        locked.accept("start writing")
        self.assertEqual(locked.accept("write hello period"), "Read only mode will not type.")
        self.assertEqual(desk.pastes, [])
        self.assertNotIn("ctrl+v", desk.keys)
        self.assertNotIn("ctrl+a", desk.keys)

    def test_pending_approval_does_not_type(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.runtime.pending = object()
        self.assertEqual(actor.accept("write hello period"), "Say approve or reject.")
        self.assertEqual(actor.accept("hello"), "Say approve or reject.")
        self.assertEqual(desk.pastes, [])

    def test_stop_still_cancels_when_not_drafting(self):
        actor = _actor(Pad())
        self.assertEqual(actor.accept("stop writing"), "Stopped.")
        self.assertTrue(actor.cancel.cancelled)

    def test_global_stop_ends_drafting(self):
        desk = Pad()
        wid = desk.add("mousepad", "Untitled 1 - Mousepad")
        desk.focus(wid)
        actor = _actor(desk)
        actor.accept("start writing")
        self.assertEqual(actor.accept("stop"), "Stopped.")
        self.assertTrue(actor.cancel.cancelled)
        self.assertFalse(actor.writer.drafting)


class IsolationTests(unittest.TestCase):
    def test_writing_modules_do_not_import_the_network(self):
        for name in ("ptt.py", "writing.py"):
            source = (ROOT / "src" / "voice_os" / name).read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("voice_os.amo", source)
            self.assertNotIn("voice_os.extension", source)
            self.assertNotIn("voice_os.installcap", source)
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
                self.assertNotIn("extension", module.split("."))
                self.assertNotIn("installcap", module.split("."))


if __name__ == "__main__":
    unittest.main()
