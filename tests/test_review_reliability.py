"""Findings of the architecture and reliability review of 2026-11-25 that fit no other test file (batch
review-fixes-reliability). Read only: the sources are parsed and modules imported, and every subprocess is a fake:
nothing is listed, opened or recorded for real."""

from __future__ import annotations

import ast
import subprocess
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import listen

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"


def _imports(module: str) -> list[tuple[str, str]]:
    """Every (module, name) ``module``.py imports from voice_os, at any depth (inside a function too)."""
    tree = ast.parse((SRC / f"{module}.py").read_text(encoding="utf-8"))
    found: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("voice_os"):
            found.extend((node.module or "", alias.name) for alias in node.names)
        elif isinstance(node, ast.Import):
            found.extend((alias.name, "") for alias in node.names if alias.name.startswith("voice_os"))
    return found


class FilesAndDevtoolsTests(unittest.TestCase):
    """R6: voice_os.files imported voice_os.devtools inside a function (explain_report) while devtools imported five
    private helpers of files at its top: a dependency in both directions, hidden by the lazy import."""

    def test_files_does_not_import_devtools_at_any_depth(self) -> None:
        # Before this fix: ('voice_os.devtools', 'declared_in'), ('voice_os.devtools', 'declared_tests'), ...
        self.assertEqual([item for item in _imports("files") if "devtools" in item[0] or item[1] == "devtools"], [])

    def test_devtools_uses_only_public_names_of_files(self) -> None:
        names = [name for module, name in _imports("devtools") if module == "voice_os.files"]
        self.assertTrue(names)
        # Before this fix: _confined_file, _dependencies, _inside_file, _safe_text, _safe_text_from_file.
        self.assertEqual([name for name in names if name.startswith("_")], [])

    def test_the_names_other_modules_take_from_devtools_are_still_there(self) -> None:
        from voice_os import devtools, files

        # voice_os.patches and the tests ask devtools for what a project declares; it is read in files now.
        self.assertIs(devtools.declared_tests, files.declared_tests)
        self.assertIs(devtools.TestCommand, files.TestCommand)



LISTING = ("**** List of CAPTURE Hardware Devices ****\n"
           "card 0: sofhdadsp [sof-hda-dsp], device 0: HDA Analog (*) []\n"
           "  Subdevices: 1/1\n"
           "card 1: Webcam [USB Webcam], device 0: USB Audio [USB Audio]\n")


class CaptureListingTests(unittest.TestCase):
    """R11: `voice-os check` and the window's microphone choice list the microphones with `arecord -l`. It had no time
    limit, so a sound system that does not answer hung both; the speakers' listing (listen.playback_devices) has 5 s."""

    def _run(self, answer: Any) -> tuple[list[tuple[str, str]], list[dict[str, Any]]]:
        asked: list[dict[str, Any]] = []

        def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            asked.append({"argv": list(argv), **kwargs})
            if isinstance(answer, BaseException):
                raise answer
            return subprocess.CompletedProcess(argv, 0, stdout=answer, stderr="")

        with mock.patch.object(listen.subprocess, "run", side_effect=run), \
                mock.patch.object(listen.subprocess, "Popen", side_effect=AssertionError("nothing is started")):
            return listen.capture_devices(), asked

    def test_the_microphone_listing_has_a_time_limit(self) -> None:
        found, asked = self._run(LISTING)
        # Parsed as before, the better microphone first.
        self.assertEqual(found, [("plughw:1,0", "USB Webcam USB Audio"), ("plughw:0,0", "sof-hda-dsp HDA Analog")])
        self.assertEqual([item["argv"] for item in asked], [["arecord", "-l"]])
        # Before this fix: no timeout at all (KeyError here).
        self.assertEqual(asked[0]["timeout"], 5)
        self.assertFalse(asked[0].get("shell", False))

    def test_a_listing_that_does_not_answer_is_no_microphone_not_an_error(self) -> None:
        # Before this fix: subprocess.TimeoutExpired is not an OSError, so it would have left capture_devices.
        found, _asked = self._run(subprocess.TimeoutExpired(["arecord", "-l"], 5))
        self.assertEqual(found, [])
        found, _asked = self._run(FileNotFoundError(2, "No such file", "arecord"))
        self.assertEqual(found, [])

if __name__ == "__main__":
    unittest.main()
