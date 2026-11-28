"""The AIOS slice: the spoken name, Firefox from closed, and start-up pieces.

Nothing here writes outside temporary folders, starts a program, or touches
the real desktop.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.test_m1 import Desk
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.parse import command_grammar, is_command_phrase, is_page_command, parse, strip_aios
from voice_os.ptt import Actor
from voice_os.writing import WriteResult


def _actor(desk=None, **kwargs):
    folder = tempfile.mkdtemp()
    return Actor(desk or Desk(), CancelToken(), audit=AuditLog(Path(folder) / "audit.jsonl"), **{"effects": memory_log(), **kwargs})


class NameTests(unittest.TestCase):
    def test_spoken_name_before_a_command_is_dropped(self):
        # Readings of "AIOS, open Firefox" from the 2026-10-30 synthetic voices.
        for heard in (
            "a i o s open firefox",
            "hey a i o s open firefox",
            "a is open firefox",
            "ai is open firefox",
            "i owe us open firefox",
            "they i o s open firefox",
            "hey arrows open firefox",
            "a owes open firefox",
        ):
            with self.subTest(heard=heard):
                self.assertEqual(strip_aios(heard), "open firefox")
        self.assertEqual(strip_aios("a i o s scroll down"), "scroll down")
        self.assertEqual(strip_aios("a i o s what did you hear"), "what did you hear")
        self.assertEqual(strip_aios("ios stop"), "stop")
        self.assertEqual(strip_aios("a i o s run sudo apt upgrade"), "run sudo apt upgrade")

    def test_ordinary_sentences_keep_every_word(self):
        for heard in ("a is for apple", "i type fast", "do not open firefox", "i o s", "is it raining"):
            with self.subTest(heard=heard):
                self.assertEqual(strip_aios(heard), heard)
        self.assertEqual(parse(strip_aios("do not open firefox")).kind, "dictation")

    def test_the_name_is_in_both_grammars_and_counts_as_whole(self):
        grammar = json.loads(command_grammar())
        self.assertIn("a i o s", grammar)
        self.assertIn("stop a i o s", grammar)
        self.assertTrue(is_command_phrase("a i o s open firefox"))
        self.assertTrue(is_command_phrase("hey a i o s scroll down"))
        self.assertFalse(is_command_phrase("a i o s open fire truck"))
        self.assertTrue(is_page_command("a i o s pause the video"))

    def test_actor_runs_the_command_after_the_name(self):
        desk = Desk()
        wid = desk.add("firefox", "Mozilla Firefox", 1200, 800)
        actor = _actor(desk)
        self.assertEqual(actor.accept("a is open firefox"), "Firefox is open.")
        self.assertEqual(desk.activated, [wid])
        self.assertEqual(actor.accept("a i o s what did you hear"), "I heard open firefox.")

    def test_stop_with_unknown_words_or_the_name_still_stops(self):
        for heard in ("stop [unk]", "stop ios", "stop a i o s", "stop hairs", "ios stop"):
            with self.subTest(heard=heard):
                actor = _actor()
                self.assertEqual(actor.accept(heard), "Stopped.")
                self.assertTrue(actor.cancel.cancelled)
        # Anything else that is partly unknown is still refused.
        self.assertEqual(_actor().accept("open [unk] terminal"), "I did not catch that.")

    def test_dictation_keeps_its_first_words(self):
        actor = _actor()
        written: list[str] = []
        actor.writer.drafting = True
        actor.writer.insert = lambda text, **_: written.append(text) or WriteResult("Wrote that.", True, "fake", "insert_text")
        self.assertEqual(actor.accept("i open the door slowly"), "Wrote that.")
        self.assertEqual(written, ["i open the door slowly"])
        actor.writer.stop = lambda: WriteResult("Stopped writing.", True, "fake", "stop_writing")
        self.assertEqual(actor.accept("a i o s stop writing"), "Stopped writing.")


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env = {
            "HOME": str(self.root / "home"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
        }
        self.launcher = Path("/opt/voice os/voice-os")

    def test_entries_follow_xdg_and_quote_the_command(self):
        from voice_os.lifecycle import MARK, autostart_path, entry_text, launcher_path

        self.assertEqual(autostart_path(self.env), self.root / "config" / "autostart" / "voice-os.desktop")
        self.assertEqual(launcher_path({"HOME": "/home/x"}), Path("/home/x/.local/share/applications/voice-os.desktop"))
        text = entry_text(self.launcher, autostart=True)
        self.assertIn('Exec="/opt/voice os/voice-os"', text)
        self.assertIn("X-GNOME-Autostart-enabled=true", text)
        self.assertIn(MARK, text)
        plain = entry_text(Path("/opt/v/voice-os"), autostart=False)
        self.assertIn("Exec=/opt/v/voice-os\n", plain)
        self.assertNotIn("Autostart", plain)

    def test_start_at_login_on_off_and_foreign_entries_are_left_alone(self):
        from voice_os.lifecycle import autostart_enabled, autostart_path, set_autostart

        self.assertFalse(autostart_enabled(self.env))
        self.assertEqual(set_autostart(True, self.launcher, self.env), "Layla will start when you log in.")
        self.assertTrue(autostart_enabled(self.env))
        self.assertEqual(autostart_path(self.env).stat().st_mode & 0o777, 0o644)
        self.assertEqual(set_autostart(False, self.launcher, self.env), "Layla will not start when you log in.")
        self.assertFalse(autostart_path(self.env).exists())
        foreign = autostart_path(self.env)
        foreign.parent.mkdir(parents=True, exist_ok=True)
        foreign.write_text("[Desktop Entry]\nExec=other\n", encoding="utf-8")
        self.assertIn("was not written by Voice OS", set_autostart(True, self.launcher, self.env))
        self.assertIn("was not written by Voice OS", set_autostart(False, self.launcher, self.env))
        self.assertEqual(foreign.read_text(encoding="utf-8"), "[Desktop Entry]\nExec=other\n")
        self.assertFalse(autostart_enabled(self.env))

    def test_menu_entry_and_the_first_run_question(self):
        from voice_os.lifecycle import is_ours, launcher_path, load_settings, save_settings, set_launcher, should_ask_autostart

        self.assertEqual(set_launcher(True, self.launcher, self.env), "Layla is in the applications menu.")
        self.assertTrue(is_ours(launcher_path(self.env)))
        self.assertEqual(set_launcher(False, self.launcher, self.env), "Layla is not in the applications menu.")
        settings = self.root / "state" / "settings.json"
        self.assertTrue(should_ask_autostart(load_settings(settings), enabled=False))
        save_settings(settings, {"asked_autostart": True})
        self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
        self.assertFalse(should_ask_autostart(load_settings(settings), enabled=False))
        self.assertFalse(should_ask_autostart({}, enabled=True))

    def test_one_window_at_a_time(self):
        from voice_os.lifecycle import SingleInstance

        lock = self.root / "panel.lock"
        first, second = SingleInstance(lock), SingleInstance(lock)
        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        first.release()
        self.assertTrue(second.acquire())
        second.release()

    def test_command_line_install_status_and_uninstall(self):
        import io
        import os
        from contextlib import redirect_stdout
        from unittest.mock import patch

        from voice_os.__main__ import main

        # A tree whose launcher can start (an executable .venv/bin/python): install refuses one that cannot (D1).
        python = self.root / "tree" / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text("#!/bin/sh\n", encoding="utf-8")
        python.chmod(0o755)
        out = io.StringIO()
        with patch.dict(os.environ, self.env), patch("voice_os.paths.ROOT", self.root / "tree"), redirect_stdout(out):
            self.assertEqual(main(["install", "--autostart"]), 0)
            self.assertEqual(main(["autostart", "status"]), 0)
            self.assertEqual(main(["uninstall"]), 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[:2], ["Layla is in the applications menu.", "Layla will start when you log in."])
        self.assertTrue(lines[2].startswith("Start at login is on."))
        self.assertEqual(lines[3:], ["Layla will not start when you log in.", "Layla is not in the applications menu."])
        self.assertFalse((self.root / "config" / "autostart" / "voice-os.desktop").exists())

    def test_without_a_terminal_errors_are_logged_and_heard_words_are_not(self):
        import subprocess
        import sys

        log = self.root / "logs" / "panel.log"
        src = Path(__file__).resolve().parents[1] / "src"
        code = (
            "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[2]);"
            "from voice_os.lifecycle import quiet_output; quiet_output(Path(sys.argv[1]));"
            "print('heard: private words', flush=True); print('model failed', file=sys.stderr, flush=True)"
        )
        subprocess.run([sys.executable, "-c", code, str(log), str(src)], check=True, timeout=30)
        text = log.read_text(encoding="utf-8")
        self.assertIn("model failed", text)
        self.assertNotIn("private words", text)
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
