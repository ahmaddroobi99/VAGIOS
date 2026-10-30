"""The AIOS slice: the spoken name, Firefox from closed, and start-up pieces.

Nothing here writes outside temporary folders, starts a program, or touches
the real desktop.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_m1 import Desk
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.parse import command_grammar, is_command_phrase, is_page_command, parse, strip_aios
from voice_os.ptt import Actor
from voice_os.writing import WriteResult


def _actor(desk=None, **kwargs):
    folder = tempfile.mkdtemp()
    return Actor(desk or Desk(), CancelToken(), audit=AuditLog(Path(folder) / "audit.jsonl"), **kwargs)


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


if __name__ == "__main__":
    unittest.main()
