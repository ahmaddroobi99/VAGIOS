"""Listening behaviour no test protected, pinned (batch dictation-and-listening-coverage, 2026-11-22;
docs/aios/requirements base SPEC-4.4.2, spec-milestones T14.20, detailed-b NFR-003, next-steps F-3a, p7-p8
REQ-P8-001.2).

- Audio reaches only the transcriber: stt.py, handsfree.py and listen.py import no network module, and the recording,
  segmenting, decoding and hands-free paths open no socket, start no process and write no file while synthetic audio
  goes through them (an audit hook watches this thread, sys.addaudithook).
- The speech model's memory guard (stt.Transcriber) with a fake /proc/meminfo.
- Bounded polling: hands-free sleeps while not ready and after a failed turn; the orb's frame timer drops itself when
  nothing moves.
- "resume the task" says when the screen changed since the interruption, and runs nothing before approve.
- A spoken single command has a task id in its audit record, in the desktop snapshot taken for it, and in the checkpoint
  of a one-step task.

No microphone, speaker, model or network: the audio is generated numbers, vosk is a fake module, folders are temporary.
"""

from __future__ import annotations

import ast
import io
import json
import math
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from unittest import mock

from tests.test_dictation import Desk, _actor
from voice_os import listen, stt
from voice_os.handsfree import MIN_AUDIO_BYTES, HandsFree
from voice_os.orb import OrbModel, OrbWindow
from voice_os.panel import decode_hold
from voice_os.taskstore import TaskStore

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"
RATE = 16000


def _tone(seconds: float, level: int = 3000, hertz: int = 440) -> bytes:
    count = int(RATE * seconds)
    return struct.pack(f"<{count}h", *(int(level * math.sin(2 * math.pi * hertz * i / RATE)) for i in range(count)))


# Synthetic speech: 0.3 s of quiet, a second of tone, then a second of quiet (16 kHz, 16-bit mono, as arecord gives).
QUIET = bytes(3200)
SPEECH = QUIET * 3 + _tone(1.0) + QUIET * 10


# --- the audit hook: what this thread does while it watches (only event names and paths, never audio). ---
_WATCH: dict[str, object] = {"thread": None, "events": None}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
_PROCESS_EVENTS = frozenset({"subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.spawn", "os.fork",
                             "os.forkpty", "pty.spawn"})
_NETWORK_EVENTS = frozenset({"urllib.Request", "http.client.connect", "ftplib.connect", "smtplib.connect",
                             "webbrowser.open"})


def _hook(event: str, args: tuple) -> None:
    events = _WATCH["events"]
    if events is None or threading.get_ident() != _WATCH["thread"]:
        return
    if event == "open":
        flags = args[2] if len(args) > 2 else None
        if isinstance(flags, int) and flags & _WRITE_FLAGS:
            events.append(("file_write", str(args[0])))  # type: ignore[attr-defined]
    elif event.startswith("socket.") or event in _NETWORK_EVENTS:
        events.append(("network", event))  # type: ignore[attr-defined]
    elif event in _PROCESS_EVENTS:
        events.append(("process", event))  # type: ignore[attr-defined]


_HOOKED: list[bool] = []


class _Watch:
    """While open, every socket, process and written file of this thread is recorded (an audit hook cannot be
    removed, so outside a watch it returns at its first test)."""

    def __enter__(self) -> list[tuple[str, str]]:
        if not _HOOKED:
            sys.addaudithook(_hook)
            _HOOKED.append(True)
        events: list[tuple[str, str]] = []
        _WATCH["thread"], _WATCH["events"] = threading.get_ident(), events
        return events

    def __exit__(self, *_exc: object) -> None:
        _WATCH["thread"], _WATCH["events"] = None, None


# --- fakes for the recognizer, its model and a transcriber ---
class _Recognizer:
    """vosk.KaldiRecognizer's stand-in: keeps every byte it is given, and gives one reading."""

    made: list[_Recognizer] = []

    def __init__(self, model: object, rate: int) -> None:
        self.model, self.rate = model, rate
        self.waves: list[bytes] = []
        _Recognizer.made.append(self)

    def SetGrammar(self, grammar: str) -> None:
        self.grammar = grammar

    def SetMaxAlternatives(self, count: int) -> None:
        self.count = count

    def AcceptWaveform(self, data: bytes) -> bool:
        self.waves.append(bytes(data))
        return False

    def Result(self) -> str:
        return json.dumps({"text": ""})

    def FinalResult(self) -> str:
        return json.dumps({"text": "open firefox", "alternatives": [{"text": "open firefox", "confidence": 9.0}]})


def _fake_vosk() -> tuple[types.ModuleType, list[str]]:
    loaded: list[str] = []
    module = types.ModuleType("vosk")
    module.KaldiRecognizer = _Recognizer  # type: ignore[attr-defined]
    module.Model = lambda path: loaded.append(path) or SimpleNamespace(path=path)  # type: ignore[attr-defined]
    module.SetLogLevel = lambda _level: None  # type: ignore[attr-defined]
    return module, loaded


class _Transcriber:
    """A transcriber that keeps the audio of every call and hears ``words``."""

    def __init__(self, words: str = "open firefox") -> None:
        self.words = words
        self.audio: list[bytes] = []

    def transcribe(self, pcm: bytes, rate: int = RATE, grammar: str | None = None) -> str:
        self.audio.append(pcm)
        return self.words

    def choices(self, pcm: bytes, grammar: str | None, count: int = 5, rate: int = RATE) -> list[tuple[str, float]]:
        self.audio.append(pcm)
        return [(self.words, 9.0)]

    def dictation(self, pcm: bytes, rate: int = RATE) -> str:
        self.audio.append(pcm)
        return self.words


class _Arecord:
    """A finished arecord: its output is ``audio``; it is never a real process."""

    def __init__(self, audio: bytes) -> None:
        self.stdout = io.BytesIO(audio)
        self.ended = False

    def poll(self) -> int | None:
        return 0 if self.ended else None

    def terminate(self) -> None:
        self.ended = True

    def kill(self) -> None:
        self.ended = True

    def wait(self, timeout: float | None = None) -> int:
        self.ended = True
        return 0


def _imports(path: Path) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


_NETWORK_MODULES = ("socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp", "websocket", "websockets",
                    "ftplib", "smtplib", "telnetlib", "xmlrpc", "paramiko", "grpc", "voice_os.amo", "voice_os.bridge",
                    "voice_os.llm", "voice_os.assistant")


def _folder(case: unittest.TestCase) -> Path:
    """A temporary folder removed when the test ends."""
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return Path(folder.name)


class IsolationTests(unittest.TestCase):
    def test_audio_reaches_only_the_transcriber(self):
        # 1. The audio modules import no network module (SPEC 4.4.2: no upload of audio without a policy and consent).
        for name in ("stt.py", "handsfree.py", "listen.py"):
            with self.subTest(module=name):
                for module in _imports(SRC / name):
                    self.assertFalse(any(module == net or module.startswith(net + ".") for net in _NETWORK_MODULES),
                                     f"{name} imports {module}")

        vosk, _loaded = _fake_vosk()
        heard = _Transcriber()
        acted: list[str] = []
        desk = Desk()
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        loop = HandsFree(record=lambda _keep: SPEECH, decode=lambda audio: decode_hold(heard, audio, "commands"),
                         act=acted.append, ignored=lambda _words: None, ready=lambda: True, actor=actor,
                         sleep=lambda _seconds: None)

        def listen_once():
            """One utterance through every audio path; what each gave."""
            _Recognizer.made.clear()
            heard.audio.clear()
            acted.clear()
            # 2. The recorder's bytes, cut to the speech (listen.record_utterance, listen.segment).
            recorded = listen.record_utterance("plughw:9,0", threshold=500.0)
            # 3. The speech model gets exactly those bytes, in every pass (stt.Transcriber).
            model = stt.Transcriber(model_path=Path(tempfile.gettempdir()) / "no-model")
            readings = (model.transcribe(recorded), model.dictation(recorded), model.choices(recorded, '["open"]'))
            # 4. The window's decode path in every mode, ./voice-os hear's report, and one hands-free turn.
            decoded = [decode_hold(heard, recorded, mode) for mode in ("commands", "page", "free", "paused")]
            report = listen.hearing_report(recorded, heard)
            return recorded, readings, decoded, report, loop.once()

        with mock.patch.dict(sys.modules, {"vosk": vosk}), \
                mock.patch.object(stt, "available_memory_bytes", lambda: 8 << 30), \
                mock.patch.object(listen, "_arecord", lambda *_args, **_kw: _Arecord(SPEECH)):
            # Once unwatched, so first imports (and their bytecode files) are not counted, then watched.
            listen_once()
            with _Watch() as events:
                recorded, readings, decoded, report, turn = listen_once()
        self.assertEqual(events, [])
        # The watch itself sees what it is there to see: a file written and a socket made (a local pair, no network).
        with tempfile.TemporaryDirectory() as folder, _Watch() as seen:
            (Path(folder) / "probe").write_bytes(b"x")
            first, second = socket.socketpair()
            first.close()
            second.close()
        self.assertIn(("file_write", str(Path(folder) / "probe")), seen)
        self.assertIn("network", {kind for kind, _what in seen})
        self.assertTrue(recorded and recorded in SPEECH and len(recorded) >= RATE * 2)
        self.assertEqual(readings, ("open firefox", "open firefox", [("open firefox", 9.0)]))
        self.assertEqual([b"".join(made.waves) for made in _Recognizer.made], [recorded] * 3)
        self.assertEqual(decoded[:3], ["open firefox"] * 3)
        self.assertTrue(report[0].startswith("Recorded "), report)
        self.assertEqual((turn, acted), ("acted", ["open firefox"]))
        # Every pass got the recording itself (or, in the loop, the recorder's own bytes), and nothing else.
        self.assertTrue(heard.audio)
        self.assertTrue(all(audio in (recorded, SPEECH) for audio in heard.audio))


class MemoryGuardTests(unittest.TestCase):
    def _meminfo(self, text: str | None):
        """stt reads /proc/meminfo through this Path: the fake file's text, or an unreadable file (None)."""
        real = stt.Path

        class FakeMeminfo:
            def read_text(self, encoding: str = "ascii") -> str:
                if text is None:
                    raise PermissionError("unreadable")
                return text

        def path(*parts: object):
            return FakeMeminfo() if parts == ("/proc/meminfo",) else real(*parts)  # type: ignore[arg-type]

        return mock.patch.object(stt, "Path", path)

    def test_stt_refuses_to_load_under_low_memory(self):
        vosk, loaded = _fake_vosk()
        folder = _folder(self)
        low = "MemTotal:        7340032 kB\nMemFree:          51200 kB\nMemAvailable:     102400 kB\n"
        with mock.patch.dict(sys.modules, {"vosk": vosk}), self._meminfo(low):
            self.assertEqual(stt.available_memory_bytes(), 102400 * 1024)
            with self.assertRaises(RuntimeError) as refused:
                stt.Transcriber(model_path=folder)
        self.assertEqual(str(refused.exception),
                         "Not enough available memory to load speech recognition safely. Close other apps and retry.")
        self.assertEqual(loaded, [])  # the model was never loaded
        # The budget is the measured 170 MiB model plus headroom: just under it is refused, at it the model loads.
        budget = stt.SpeechConfig().minimum_available_bytes
        self.assertEqual(budget, 256 * 1024 * 1024)
        for kilobytes, loads in ((budget // 1024 - 1, False), (budget // 1024, True)):
            with self.subTest(kilobytes=kilobytes), mock.patch.dict(sys.modules, {"vosk": vosk}), \
                    self._meminfo(f"MemAvailable: {kilobytes} kB\n"):
                loaded.clear()
                if loads:
                    stt.Transcriber(model_path=folder)
                else:
                    self.assertRaises(RuntimeError, stt.Transcriber, model_path=folder)
                self.assertEqual(loaded, [str(folder)] if loads else [])
        # A smaller budget given in the config is the one that counts.
        with mock.patch.dict(sys.modules, {"vosk": vosk}), self._meminfo(low):
            loaded.clear()
            stt.Transcriber(model_path=folder, config=stt.SpeechConfig(minimum_available_bytes=64 * 1024 * 1024))
        self.assertEqual(loaded, [str(folder)])
        # Unreadable or without MemAvailable, the guard cannot tell, and the model loads as before.
        for text in (None, "MemTotal: 7340032 kB\n", "MemAvailable: lots kB\n"):
            with self.subTest(meminfo=text), mock.patch.dict(sys.modules, {"vosk": vosk}), self._meminfo(text):
                self.assertIsNone(stt.available_memory_bytes())
                loaded.clear()
                stt.Transcriber(model_path=folder)
                self.assertEqual(loaded, [str(folder)])


class PollingTests(unittest.TestCase):
    def _loop(self, *, ready, record, sleep):
        desk = Desk()
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        return HandsFree(record=record, decode=lambda _audio: "", act=lambda _text: None, ignored=lambda _w: None,
                         ready=ready, actor=_actor(desk), sleep=sleep)

    def test_not_ready_sleeps_and_errors_back_off(self):
        recorded: list[int] = []

        def record(_keep):
            recorded.append(1)
            return b"x" * MIN_AUDIO_BYTES

        # Not ready (Voice OS speaking, the button held, hands-free off): no microphone, and a sleep each turn.
        slept: list[float] = []
        loop = self._loop(ready=lambda: False, record=record, sleep=slept.append)
        self.assertEqual(loop.once(), "waiting")
        self.assertEqual((recorded, len(slept)), ([], 1))
        self.assertGreaterEqual(slept[0], 0.1)

        # run() while not ready: one sleep per turn, never a spin.
        turns: list[float] = []

        def counted(seconds: float) -> None:
            turns.append(seconds)
            if len(turns) == 5:
                idle.stop()

        idle = self._loop(ready=lambda: False, record=record, sleep=counted)
        idle.run()
        self.assertEqual(len(turns), 5)
        self.assertTrue(all(seconds >= 0.1 for seconds in turns), turns)
        self.assertEqual(recorded, [])

        # A turn that raises (the recorder failed) does not end listening, and the loop backs off before the next.
        backoff: list[float] = []

        def failing(_keep):
            raise OSError("arecord is gone")

        def after_failure(seconds: float) -> None:
            backoff.append(seconds)
            broken.stop()

        broken = self._loop(ready=lambda: True, record=failing, sleep=after_failure)
        broken.run()
        self.assertEqual(len(backoff), 1)
        self.assertGreaterEqual(backoff[0], 0.1)
        self.assertFalse(broken.recording)

    def test_the_orb_timer_runs_only_while_something_moves(self):
        # No GTK window is built: the frame timer's own method on an orb whose window only counts redraws.
        model = OrbModel(clock=lambda: 1000.0)
        orb = OrbWindow.__new__(OrbWindow)
        orb.window = SimpleNamespace(draws=0)
        orb.window.queue_draw = lambda: setattr(orb.window, "draws", orb.window.draws + 1)
        orb.model, orb._phase, orb._passing = model, 0.0, False
        model.show("Listening", "")
        orb._view, orb._timer = model.view(), 7
        self.assertTrue(orb._view.animated)
        self.assertTrue(orb._tick())
        self.assertEqual((orb._timer, orb.window.draws), (7, 1))
        # At rest the next frame is the last: the timer is dropped and returns False, so GLib removes it.
        model.show("Idle", "")
        orb._view = model.view()
        self.assertFalse(orb._view.animated)
        self.assertFalse(orb._tick())
        self.assertEqual((orb._timer, orb.window.draws), (0, 2))
        # And refreshing an orb at rest starts no timer.
        orb.refresh()
        self.assertEqual(orb._timer, 0)


class ResumeScreenTests(unittest.TestCase):
    GITHUB = "browser: GitHub — Mozilla Firefox"

    def _interrupted(self) -> Path:
        path = _folder(self) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("abc123", "look around", ["what windows are open", "what windows are open"], [0, 0],
                            "sentence")
        store.move(task, "planned")
        store.move(task, "running", self.GITHUB)
        store.mark_step(task, 0, "verified")
        # Voice OS stops here, during step 2's turn; it starts again below with the same store.
        return path

    def _restarted(self, path: Path, cls: str, title: str):
        desk = Desk()
        desk.add(cls, title)
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk, tasks=path)
        self.assertEqual(actor.interrupted_at_start, 1)
        return actor

    def test_resume_says_the_screen_changed_and_waits_for_approve(self):
        actor = self._restarted(self._interrupted(), "mousepad mousepad", "Untitled 1 - Mousepad")
        said = actor.accept("resume the task")
        self.assertEqual(said, "Task: look around. 1 of 2 steps are done. Next is step 2, what windows are open. "
                               f"The screen changed since then: it was {self.GITHUB}, now editor: Untitled 1 - Mousepad. "
                               "Say approve to continue from step 2, or reject.")
        # Nothing ran before approve.
        self.assertEqual(actor.runtime.audit.records, [])
        said = actor.accept("approve")
        self.assertTrue(said.startswith("Done, the last 1 of 2 steps."), said)
        self.assertEqual([record["capability"] for record in actor.runtime.audit.records], ["list_windows"])

    def test_the_same_screen_is_not_called_changed(self):
        actor = self._restarted(self._interrupted(), "navigator firefox_firefox", "GitHub — Mozilla Firefox")
        said = actor.accept("resume the task")
        self.assertNotIn("The screen changed", said)
        self.assertTrue(said.endswith("Say approve to continue from step 2, or reject."), said)
        self.assertEqual(actor.runtime.audit.records, [])


class TaskIdTests(unittest.TestCase):
    def test_a_single_command_has_a_task_id_everywhere(self):
        desk = Desk()
        desk.add("mousepad mousepad", "notes.txt - Mousepad")
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk, tasks=_folder(self) / "tasks.sqlite3")
        # One spoken command, not a task of several steps: its audit record has its id.
        self.assertEqual(actor.accept("what windows are open"), "1 windows: Mousepad.")
        (record,) = actor.runtime.audit.records
        first = record["task_id"]
        self.assertTrue(first)
        # The desktop snapshot taken after it (what a step's checkpoint keeps, Runtime.observed) carries that id.
        seen = actor.runtime.observed()
        assert seen is not None
        self.assertEqual((seen.task_id, seen.sources["task_id"]), (first, "store"))
        # The next utterance is a command of its own, with an id of its own.
        actor.accept("what windows are open")
        second = actor.runtime.audit.records[-1]["task_id"]
        self.assertTrue(second)
        self.assertNotEqual(second, first)
        # The same command as a one-step task (the orchestrator's path): a stored task id, and a checkpoint under it.
        said = actor.orchestrator.start("look", ["what windows are open"])
        self.assertTrue(said.startswith("Done, 1 steps."), said)
        (stored,) = actor.tasks.recent(1)
        self.assertTrue(stored.task_id)
        self.assertEqual(stored.status, "completed")
        checkpoint = stored.results[0]
        assert checkpoint is not None
        self.assertEqual((checkpoint.outcome, checkpoint.verified), ("succeeded", True))
        self.assertEqual(checkpoint.produced["title"], "notes.txt - Mousepad")
        third = actor.runtime.audit.records[-1]["task_id"]
        self.assertTrue(third)
        self.assertNotIn(third, {first, second})
        self.assertTrue(all(record["task_id"] for record in actor.runtime.audit.records))


class CaptureStopTests(unittest.TestCase):
    """A recorder that ignores SIGTERM must not survive and occupy the microphone (2026-12-19)."""

    def test_a_child_that_ignores_terminate_is_killed_without_raising(self) -> None:
        class Stubborn:
            def __init__(self) -> None:
                self.alive = True
                self.killed = False
                self.waits: list[float] = []

            def poll(self) -> int | None:
                return None if self.alive else 0

            def terminate(self) -> None:
                pass  # arecord in ALSA does this here: SIGTERM is ignored.

            def kill(self) -> None:
                self.killed = True
                self.alive = False

            def wait(self, timeout: float) -> int:
                self.waits.append(timeout)
                if self.alive:
                    raise subprocess.TimeoutExpired("arecord", timeout)
                return 0

        child = Stubborn()
        listen._stop(cast(subprocess.Popen[bytes], child))
        self.assertTrue(child.killed)
        self.assertEqual(child.waits, [0.5, 1.5])


if __name__ == "__main__":
    unittest.main()
