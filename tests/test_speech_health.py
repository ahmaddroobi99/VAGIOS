"""`speech.speak` says whether the words were played (base SPEC-6.12).

Piper (through aplay) first, espeak when Piper cannot; when neither plays the words, "could not speak" goes to the log
(stderr) and speak returns False. What is spoken and when is unchanged. No program is started: every process is a fake,
and the words never reach the log.
"""

from __future__ import annotations

import contextlib
import io
import unittest
from collections.abc import Iterator
from typing import Any
from unittest import mock

from voice_os import speech
from voice_os.cancel import CancelToken

PIPER = ["/opt/piper/piper", "-m", "/opt/voices/en_US-amy-medium.onnx", "-c", "/opt/voices/en_US-amy-medium.onnx.json"]
WORDS = "Your meeting with Doctor Rivera is at three."


class FakeProcess:
    def __init__(self, argv: list[str], returncode: int) -> None:
        self.argv = argv
        self.returncode = returncode
        self.pid = 4242
        self.stdin = io.BytesIO()
        self.written = b""
        self.stdin.close = self._closed  # type: ignore[method-assign]

    def _closed(self) -> None:
        self.written = self.stdin.getvalue()

    def poll(self) -> int:
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        return self.returncode

    def kill(self) -> None:
        pass


class FakeEngine:
    def __init__(self, wav: bytes | None) -> None:
        self.payload = wav
        self.asked: list[str] = []

    def wav(self, text: str) -> bytes | None:
        self.asked.append(text)
        return self.payload

    def reset(self) -> None:
        pass


class Rig:
    def __init__(self, *, argv: list[str], installed: set[str], wav: bytes | None = b"RIFF-wav",
                 codes: dict[str, int] | None = None, broken: set[str] | None = None) -> None:
        self.argv = argv
        self.installed = installed
        self.engine = FakeEngine(wav)
        self.codes = codes or {}
        self.broken = broken or set()
        self.started: list[FakeProcess] = []

    def popen(self, argv: list[str], **_kwargs: Any) -> FakeProcess:
        if argv[0] in self.broken:
            raise FileNotFoundError(2, "No such file or directory", argv[0])
        process = FakeProcess(list(argv), self.codes.get(argv[0], 0))
        self.started.append(process)
        return process

    @contextlib.contextmanager
    def patched(self) -> Iterator[io.StringIO]:
        err = io.StringIO()
        with mock.patch.object(speech, "speak_argv", side_effect=lambda words: list(self.argv) if words else []), \
                mock.patch.object(speech.shutil, "which",
                                  side_effect=lambda tool: f"/usr/bin/{tool}" if tool in self.installed else None), \
                mock.patch.object(speech, "_ENGINE", self.engine), \
                mock.patch.object(speech.subprocess, "Popen", side_effect=self.popen), \
                contextlib.redirect_stderr(err):
            yield err

    def programs(self) -> list[str]:
        return [process.argv[0] for process in self.started]


class SpeakTests(unittest.TestCase):
    def test_speak_returns_true_when_playback_finished(self) -> None:
        # Piper's sound through aplay.
        rig = Rig(argv=PIPER, installed={"aplay", "espeak"})
        with rig.patched() as err:
            self.assertIs(speech.speak(WORDS), True)
        self.assertEqual(rig.programs(), ["aplay"])
        self.assertEqual(rig.started[0].written, b"RIFF-wav")
        self.assertEqual(err.getvalue(), "")
        # espeak alone (no Piper).
        rig = Rig(argv=["espeak", "-v", "en-us+f3", "-s", "155", WORDS], installed={"espeak"})
        with rig.patched() as err:
            self.assertIs(speech.speak(WORDS), True)
        self.assertEqual(rig.programs(), ["espeak"])
        self.assertEqual(err.getvalue(), "")

    def test_espeak_still_speaks_when_piper_fails_and_that_counts_as_spoken(self) -> None:
        for name, rig in {
            "no sound from Piper": Rig(argv=PIPER, installed={"aplay", "espeak"}, wav=None),
            "aplay failed": Rig(argv=PIPER, installed={"aplay", "espeak"}, codes={"aplay": 1}),
            "aplay missing at start": Rig(argv=PIPER, installed={"aplay", "espeak"}, broken={"aplay"}),
        }.items():
            with self.subTest(name=name), rig.patched() as err:
                self.assertIs(speech.speak(WORDS), True)
                self.assertEqual(rig.programs()[-1], "espeak")
                self.assertEqual(err.getvalue(), "")

    def test_both_engines_failing_returns_false_and_logs_could_not_speak(self) -> None:
        for name, rig in {
            "Piper silent, espeak failed": Rig(argv=PIPER, installed={"aplay", "espeak"}, wav=None,
                                               codes={"espeak": 1}),
            "aplay failed, no espeak": Rig(argv=PIPER, installed={"aplay"}, codes={"aplay": 1}),
            "espeak failed": Rig(argv=["espeak", "-s", "155", WORDS], installed={"espeak"}, codes={"espeak": 1}),
            "espeak would not start": Rig(argv=["espeak", "-s", "155", WORDS], installed={"espeak"},
                                          broken={"espeak"}),
            "no engine at all": Rig(argv=[], installed=set()),
        }.items():
            with self.subTest(name=name), rig.patched() as err:
                self.assertIs(speech.speak(WORDS), False)
                logged = err.getvalue()
                self.assertIn("could not speak", logged)
                # The words are the person's: never in the log.
                self.assertNotIn("Rivera", logged)

    def test_stop_is_not_a_failure_to_speak(self) -> None:
        token = CancelToken()
        token.cancel()
        rig = Rig(argv=PIPER, installed={"aplay", "espeak"})
        with rig.patched() as err:
            self.assertIs(speech.speak(WORDS, token), False)
        self.assertEqual(rig.started, [])
        self.assertEqual(err.getvalue(), "")

    def test_nothing_to_say_plays_nothing_and_fails_nothing(self) -> None:
        rig = Rig(argv=PIPER, installed={"aplay", "espeak"})
        with rig.patched() as err:
            self.assertIs(speech.speak("   "), True)
        self.assertEqual(rig.started, [])
        self.assertEqual(err.getvalue(), "")

    def test_callers_that_ignore_the_answer_keep_working(self) -> None:
        # The command line's _speak prints and speaks, and returns nothing, as before.
        from voice_os import __main__ as cli

        rig = Rig(argv=[], installed=set())
        out = io.StringIO()
        with rig.patched() as err, contextlib.redirect_stdout(out):
            self.assertIsNone(cli._speak("Hello there"))
        self.assertEqual(out.getvalue(), "Hello there\n")
        self.assertIn("could not speak", err.getvalue())


if __name__ == "__main__":
    unittest.main()
