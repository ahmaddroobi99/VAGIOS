"""`./voice-os check` (next-steps A-1, base SPEC-4.3.1, next-steps I-5 check part, aios-spec CAP-0001).

Every probe is a fake: no program is started, no device opened, no sound played, and nothing under the real state/,
config/ or home folder is read. The check only reads; these tests pin what it prints and its exit code.
"""

from __future__ import annotations

import builtins
import contextlib
import importlib.machinery
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import __main__ as cli
from voice_os import listen
from voice_os.assistant import Assistant
from voice_os.llm import PROVIDERS, default_chain
from voice_os.sysinfo import inspect_host

TOOLS = ("arecord", "xdotool", "tesseract", "xclip", "espeak", "firefox", "import")
# This laptop's readings (docs/ENV.md): an i3-N305, about 7.4 GiB, Intel graphics only.
CPUINFO = "processor\t: 0\nvendor_id\t: GenuineIntel\nmodel name\t: Intel(R) Core(TM) i3-N305\n"
MEMINFO = "MemTotal:        7791700 kB\nMemFree:          500000 kB\nMemAvailable:    3600000 kB\n"
LSPCI = (
    "0000:00:00.0 Host bridge [0600]: Intel Corporation Device [8086:461c]\n"
    "0000:00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-N [UHD Graphics] [8086:46d0]\n"
    "0000:00:1f.3 Multimedia audio controller [0401]: Intel Corporation Alder Lake-N PCH High Definition Audio "
    "Controller [8086:54c8]\n"
)
# Built at run time, as tests/test_audit_log.py builds its token: an invented key, never a real one.
SENTINEL = "sk-" + "SENTINEL-0123456789abcdef"


def _this_laptop() -> Any:
    return inspect_host(cpuinfo=lambda: CPUINFO, lscpu=lambda: "", meminfo=lambda: MEMINFO, lspci=lambda: LSPCI,
                        nvidia_smi=lambda: "", vram=lambda _slot: None)


def _found(name: str) -> types.ModuleType:
    """A stand-in package that importlib.util.find_spec reports as found."""
    module = types.ModuleType(name)
    module.__spec__ = importlib.machinery.ModuleSpec(name, None)
    return module


def _gi(available: bool) -> dict[str, Any]:
    """Stand-ins for gi and gi.repository, so the test never loads GTK or connects to a display."""
    if not available:
        return {"gi": None, "gi.repository": None}
    gi = types.ModuleType("gi")
    gi.require_version = lambda _name, _version: None  # type: ignore[attr-defined]
    repository = types.ModuleType("gi.repository")
    repository.Gtk = types.ModuleType("Gtk")  # type: ignore[attr-defined]
    gi.repository = repository  # type: ignore[attr-defined]
    return {"gi": gi, "gi.repository": repository}


class Rig:
    """What `check` sees, every part a fake. Change a field before ``run``."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.missing: set[str] = set()
        self.command_model = True
        self.speech_model = True
        self.microphones = [("plughw:1,0", "HD Pro Webcam C920 USB Audio")]
        self.speakers = ["sof-hda-dsp HDA Analog"]
        self.host = _this_laptop()
        self.environ = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0.0"}
        self.accessibility = True
        self.gtk = True
        # The speech recognizer and the Claude library, found by their import spec (stand-ins, never imported).
        self.recognizer = True
        self.claude_library = True
        self.guard = "off"

    def _model(self, name: str, present: bool) -> Path:
        path = self.folder / name
        if present:
            (path / "conf").mkdir(parents=True, exist_ok=True)
        return path

    @contextlib.contextmanager
    def patched(self) -> Iterator[None]:
        which = {tool: f"/usr/bin/{tool}" for tool in TOOLS if tool not in self.missing}
        modules = {"pyatspi": types.ModuleType("pyatspi") if self.accessibility else None, **_gi(self.gtk),
                   "vosk": _found("vosk") if self.recognizer else None,
                   "anthropic": _found("anthropic") if self.claude_library else None}
        library = types.SimpleNamespace(roots=[types.SimpleNamespace(name="classroomos", path="/projects/classroomos")])
        with contextlib.ExitStack() as stack:
            enter = stack.enter_context
            enter(mock.patch.object(cli, "SESSION", self.folder / "state" / "session.json"))
            enter(mock.patch.object(cli, "COMMAND_MODEL", self._model("small", self.command_model)))
            enter(mock.patch.object(cli, "MODEL", self._model("large", self.speech_model)))
            enter(mock.patch.object(cli.shutil, "which", side_effect=lambda tool: which.get(tool)))
            enter(mock.patch.object(cli, "voice_label", return_value="Layla (en_US-amy-medium)"))
            enter(mock.patch.object(cli, "capture_devices", return_value=list(self.microphones)))
            enter(mock.patch.object(cli, "playback_devices", return_value=list(self.speakers)))
            enter(mock.patch.object(cli, "inspect_host", return_value=self.host))
            enter(mock.patch.dict(os.environ, self.environ, clear=True))
            enter(mock.patch.dict(sys.modules, modules))
            # _check_optional's readers: the approved projects, the model chain, the sharing settings, Claude's key,
            # the window's settings and the login entry, each from this test's folder or a fake.
            enter(mock.patch("voice_os.files.load_library", return_value=library))
            enter(mock.patch.object(cli, "agent_chain", side_effect=lambda: self.chain()))
            enter(mock.patch("voice_os.report.load_settings", return_value=types.SimpleNamespace(cloud_files=False)))
            enter(mock.patch("voice_os.report.settings_problem", return_value=""))
            enter(mock.patch("voice_os.report.guard_setting", return_value=self.guard))
            enter(mock.patch("voice_os.assistant.Assistant", side_effect=lambda: Assistant(
                environ={"ANTHROPIC_API_KEY": SENTINEL}, key_file=self.folder / "no-key-file")))
            enter(mock.patch("voice_os.paths.STATE", self.folder / "state"))
            enter(mock.patch("voice_os.lifecycle.hands_free_wanted", return_value=False))
            enter(mock.patch("voice_os.lifecycle.autostart_enabled", return_value=False))
            yield

    def chain(self) -> Any:
        """The real chain of every cloud provider, each with the sentinel as its key, and no local model."""
        environ = {provider.key_env: SENTINEL for provider in PROVIDERS}
        return default_chain(environ=environ, key_file=self.folder / "no-key-file", local=None, overrides={},
                             usage=self.folder / "usage.jsonl")

    def run(self) -> tuple[int, list[str], str]:
        out, err = io.StringIO(), io.StringIO()
        with self.patched(), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli._check()
        return code, out.getvalue().splitlines(), err.getvalue()


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.rig = Rig(self.folder)

    def test_every_line_is_printed_and_exit_is_0_when_all_is_present(self) -> None:
        code, lines, err = self.rig.run()
        self.assertEqual(code, 0, lines)
        self.assertEqual(err, "")
        expected = [
            f"Session file: {self.folder / 'state' / 'session.json'}",
            f"Command model: {self.folder / 'small'}",
            f"Speech model: {self.folder / 'large'}",
            *(f"{tool}: /usr/bin/{tool}" for tool in TOOLS),
            "Voice: Layla (en_US-amy-medium)",
            "Microphone: HD Pro Webcam C920 USB Audio (plughw:1,0)",
            "Speaker: sof-hda-dsp HDA Analog",
            "Desktop session: X11",
            "CPU: Intel(R) Core(TM) i3-N305",
            "RAM: 7.4 GiB",
            "GPU: Intel Corporation Alder Lake-N [UHD Graphics] (integrated)",
            "Discrete GPU: none",
            "Tier: C (no discrete GPU with at least 8 GB of VRAM)",
            "Accessibility: available",
            "GTK: available",
            "Speech recognizer (vosk): available",
            "Claude library (anthropic): available",
            "Approved projects: classroomos (/projects/classroomos)",
        ]
        self.assertEqual(lines[:len(expected)], expected)
        rest = lines[len(expected):]
        self.assertTrue(rest[0].startswith("Model (config/agent.txt, config/cloud-models.txt): "), rest)
        self.assertEqual(rest[1:], [
            "Project files may go to a cloud model (cloud_files): no",
            "Sharing (config/agent.txt): as written",
            "Effect guard (config/agent.txt): off",
            "Claude (ask claude to ...): key set",
            "Hands-free listening: off (hold the button to talk)",
            "Start at login: off",
        ])

    def test_the_guard_s_mode_is_printed(self) -> None:
        # SEC-3 (security review, 2026-11-25): a person who turns the effect guard on can see whether it is on.
        for mode in ("off", "observe", "enforce"):
            with self.subTest(mode=mode):
                self.rig.guard = mode
                code, lines, _err = self.rig.run()
                self.assertEqual(code, 0, lines)
                self.assertIn(f"Effect guard (config/agent.txt): {mode}", lines)

    def test_a_missing_tool_model_or_microphone_exits_1(self) -> None:
        cases: dict[str, tuple[str, str]] = {
            "tool": ("missing", "xdotool: MISSING"),
            "command model": ("command_model", "Command model: missing at {folder}/small"),
            "speech model": ("speech_model", "Speech model: missing. Download requires explicit approval."),
            "microphone": ("microphones", "Microphone: none listed"),
            "gtk": ("gtk", "GTK: MISSING"),
        }
        for name, (field, template) in cases.items():
            with self.subTest(name=name):
                folder = Path(tempfile.mkdtemp())
                line = template.format(folder=folder)
                rig = Rig(folder)
                if field == "missing":
                    rig.missing = {"xdotool"}
                else:
                    setattr(rig, field, [] if field == "microphones" else False)
                code, lines, _err = rig.run()
                self.assertEqual(code, 1, lines)
                self.assertIn(line, lines)
        # Accessibility is optional: without it the check still passes.
        self.rig.accessibility = False
        code, lines, _err = self.rig.run()
        self.assertEqual(code, 0, lines)
        self.assertIn("Accessibility: not available, field resume will use the keyboard", lines)

    def test_no_key_value_is_ever_printed(self) -> None:
        code, lines, err = self.rig.run()
        self.assertEqual(code, 0, lines)
        printed = "\n".join(lines) + err
        self.assertNotIn(SENTINEL, printed)
        self.assertNotIn(SENTINEL[3:15], printed)
        # The chain was really asked: it names a provider whose key is set, never the key.
        model = next(line for line in lines if line.startswith("Model (config/agent.txt"))
        self.assertIn("answers.", model)

    def test_wayland_is_warned_and_x11_is_not(self) -> None:
        self.rig.environ = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0"}
        code, lines, _err = self.rig.run()
        warning = ("Desktop session: Wayland. Voice OS needs an X11 session: xdotool, wmctrl and xprop do not work "
                   "on Wayland.")
        self.assertIn(warning, lines)
        # A warning: the tools and devices decide the exit code.
        self.assertEqual(code, 0, lines)
        self.rig.environ = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0.0"}
        _code, lines, _err = self.rig.run()
        self.assertIn("Desktop session: X11", lines)
        self.assertFalse(any("Wayland" in line for line in lines), lines)
        # No session type at all (a text console): said, not guessed.
        self.rig.environ = {}
        _code, lines, _err = self.rig.run()
        self.assertIn("Desktop session: unknown (XDG_SESSION_TYPE is not set). Voice OS needs an X11 session.", lines)

    def test_no_speaker_is_said(self) -> None:
        self.rig.speakers = []
        code, lines, _err = self.rig.run()
        self.assertIn("Speaker: No speaker is available; replies are shown only.", lines)
        # Replies still show in the window, so a missing speaker does not fail the check.
        self.assertEqual(code, 0, lines)
        self.rig.speakers = ["alsa_output.pci-0000_00_1f.3.analog-stereo", "sof-hda-dsp HDMI1"]
        _code, lines, _err = self.rig.run()
        self.assertIn("Speaker: alsa_output.pci-0000_00_1f.3.analog-stereo", lines)
        self.assertIn("Speaker: sof-hda-dsp HDMI1", lines)
        self.assertFalse(any("No speaker" in line for line in lines))

    def test_the_host_tier_is_printed_and_an_unreadable_host_exits_1(self) -> None:
        self.rig.host = inspect_host(cpuinfo=lambda: CPUINFO, lscpu=lambda: "", meminfo=lambda: "",
                                     lspci=lambda: LSPCI, nvidia_smi=lambda: "", vram=lambda _slot: None)
        code, lines, _err = self.rig.run()
        self.assertIn("RAM: unreadable", lines)
        self.assertIn("Tier: none (the memory total could not be read)", lines)
        self.assertEqual(code, 1, lines)


class RecognizerTests(unittest.TestCase):
    """D2 (panel lens D): the speech recognizer (vosk) is required; the Claude library (anthropic) is only reported.

    Both are found by their import spec, as ``Assistant.ready`` finds anthropic: no model is loaded and neither package
    is imported. In the rig, ``sys.modules[name] = None`` is a package that cannot be imported.
    """

    FIX = "Run: .venv/bin/pip install -r requirements.txt"

    def _run(self, *, vosk: bool, anthropic: bool) -> tuple[int, list[str]]:
        rig = Rig(Path(tempfile.mkdtemp()))
        rig.recognizer, rig.claude_library = vosk, anthropic
        code, lines, _err = rig.run()
        return code, lines

    def test_a_missing_vosk_fails_the_check_and_names_the_fix(self) -> None:
        code, lines = self._run(vosk=False, anthropic=True)
        self.assertEqual(code, 1, lines)
        self.assertIn(f"Speech recognizer (vosk): MISSING. {self.FIX}", lines)
        self.assertNotIn("Speech recognizer (vosk): available", lines)
        code, lines = self._run(vosk=True, anthropic=True)
        self.assertEqual(code, 0, lines)
        self.assertIn("Speech recognizer (vosk): available", lines)

    def test_a_missing_anthropic_is_said_and_never_fails_the_check(self) -> None:
        code, lines = self._run(vosk=True, anthropic=False)
        self.assertEqual(code, 0, lines)
        self.assertIn(f"Claude library (anthropic): MISSING; “ask claude” answers need it. {self.FIX}", lines)
        _code, lines = self._run(vosk=True, anthropic=True)
        self.assertIn("Claude library (anthropic): available", lines)

    def test_the_check_imports_neither_package(self) -> None:
        real = builtins.__import__

        def refuse(name: str, *args: Any, **kwargs: Any) -> Any:
            if name.split(".")[0] in {"vosk", "anthropic"}:
                raise AssertionError(f"check imported {name}")
            return real(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=refuse):
            code, lines = self._run(vosk=True, anthropic=True)
        self.assertEqual(code, 0, lines)
        self.assertIn("Speech recognizer (vosk): available", lines)


class SpeakerTests(unittest.TestCase):
    """listen.playback_devices: the sound server's sinks, else ALSA's playback list. Only lists; plays nothing."""

    def _run(self, answers: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
        asked: list[list[str]] = []

        def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            asked.append(list(argv))
            self.assertFalse(kwargs.get("shell", False))
            self.assertLessEqual(kwargs.get("timeout", 99), 10)
            answer = answers.get(argv[0])
            if isinstance(answer, BaseException):
                raise answer
            code, text = answer if answer is not None else (1, "")
            return subprocess.CompletedProcess(argv, code, stdout=text, stderr="")

        with mock.patch.object(listen.subprocess, "run", side_effect=run), \
                mock.patch.object(listen.subprocess, "Popen", side_effect=AssertionError("nothing is started")):
            found = listen.playback_devices()
        return found, asked

    def test_pactl_sinks_are_listed_and_the_dummy_sink_is_not(self) -> None:
        sinks = ("55\talsa_output.pci-0000_00_1f.3.analog-stereo\tPipeWire\ts32le 2ch 48000Hz\tSUSPENDED\n"
                 "56\tauto_null\tPipeWire\ts16le 2ch 44100Hz\tIDLE\n")
        found, asked = self._run({"pactl": (0, sinks)})
        self.assertEqual(found, ["alsa_output.pci-0000_00_1f.3.analog-stereo"])
        self.assertEqual(asked, [["pactl", "list", "short", "sinks"]])

    def test_without_pactl_aplay_lists_the_playback_devices(self) -> None:
        listing = ("**** List of PLAYBACK Hardware Devices ****\n"
                   "card 0: sofhdadsp [sof-hda-dsp], device 0: HDA Analog (*) []\n"
                   "  Subdevices: 1/1\n"
                   "card 0: sofhdadsp [sof-hda-dsp], device 3: HDMI1 (*) []\n")
        found, asked = self._run({"pactl": FileNotFoundError(2, "No such file", "pactl"), "aplay": (0, listing)})
        self.assertEqual(found, ["sof-hda-dsp HDA Analog", "sof-hda-dsp HDMI1"])
        self.assertEqual(asked, [["pactl", "list", "short", "sinks"], ["aplay", "-l"]])

    def test_nothing_listed_is_no_speaker(self) -> None:
        found, _asked = self._run({"pactl": FileNotFoundError(2, "No such file", "pactl"),
                                   "aplay": (1, "aplay: device_list:279: no soundcards found...\n")})
        self.assertEqual(found, [])
        found, _asked = self._run({"pactl": (0, "56\tauto_null\tPipeWire\ts16le 2ch 44100Hz\tIDLE\n")})
        self.assertEqual(found, [])
        self.assertEqual(listen.NO_SPEAKER, "No speaker is available; replies are shown only.")


if __name__ == "__main__":
    unittest.main()
