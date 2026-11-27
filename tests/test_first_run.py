"""What a person meets on a first run before Voice OS itself starts (W5-A; panel findings D1, D8 and A4).

Every test works in a throwaway tree and a throwaway home (XDG_DATA_HOME, XDG_CONFIG_HOME): no real menu or login
entry is written, no program but ``sh`` running the launcher is started, and no speech model is loaded.
"""

from __future__ import annotations

import contextlib
import io
import os
import pty
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import __main__ as cli

REPO = Path(__file__).resolve().parents[1]
LAUNCHER = REPO / "voice-os"


def _missing_line(tree: Path) -> str:
    """The launcher's own line when the tree has no .venv (voice-os, line 5)."""
    return (f"Missing {tree}/.venv. Create it with: python3 -m venv --system-site-packages .venv && "
            ".venv/bin/pip install -r requirements.txt")


class _Tree(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.tree = self.base / "tree"
        self.tree.mkdir()
        shutil.copy2(LAUNCHER, self.tree / "voice-os")
        self.env = {"HOME": str(self.base / "home"), "XDG_CONFIG_HOME": str(self.base / "config"),
                    "XDG_DATA_HOME": str(self.base / "data")}
        self.autostart = self.base / "config" / "autostart" / "voice-os.desktop"
        self.menu = self.base / "data" / "applications" / "voice-os.desktop"


class InstallTests(_Tree):
    """D1 (a): no entry is written for a launcher that cannot start."""

    def _cli(self, *argv: str) -> tuple[int, list[str]]:
        out = io.StringIO()
        with mock.patch("voice_os.paths.ROOT", self.tree), mock.patch.dict(os.environ, self.env), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cli.main(list(argv))
        return code, out.getvalue().splitlines()

    def test_install_without_the_venv_writes_nothing_and_says_what_to_run(self) -> None:
        for argv in (["install"], ["install", "--autostart"]):
            with self.subTest(argv=argv):
                code, lines = self._cli(*argv)
                self.assertEqual(code, 1, lines)
                self.assertEqual(lines, [_missing_line(self.tree), cli.NOT_INSTALLED])
                self.assertFalse(self.menu.exists())
                self.assertFalse(self.autostart.exists())
                self.assertFalse((self.base / "data").exists())
                self.assertFalse((self.base / "config").exists())

    def test_autostart_on_without_the_venv_writes_nothing(self) -> None:
        code, lines = self._cli("autostart", "on")
        self.assertEqual(code, 1, lines)
        self.assertEqual(lines, [_missing_line(self.tree), cli.NOT_INSTALLED])
        self.assertFalse(self.autostart.exists())
        self.assertFalse((self.base / "config").exists())

    def test_uninstall_and_autostart_off_and_status_work_without_the_venv(self) -> None:
        code, lines = self._cli("autostart", "status")
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, [f"Start at login is off. Entry: {self.autostart}"])
        code, lines = self._cli("autostart", "off")
        self.assertEqual((code, lines), (0, ["Layla will not start when you log in."]))
        code, lines = self._cli("uninstall")
        self.assertEqual((code, lines), (0, ["Layla will not start when you log in.",
                                             "Layla is not in the applications menu."]))

    def test_the_refusal_names_the_launchers_own_line(self) -> None:
        result = subprocess.run(["sh", str(self.tree / "voice-os"), "check"], capture_output=True, text=True,
                                timeout=30, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **self.env})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.splitlines()[0], _missing_line(self.tree))
        _code, lines = self._cli("install")
        self.assertEqual(lines[0], result.stderr.splitlines()[0])

    def test_with_the_venv_install_writes_both_entries_as_before(self) -> None:
        python = self.tree / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text("#!/bin/sh\n", encoding="utf-8")
        python.chmod(0o755)
        code, lines = self._cli("install", "--autostart")
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, ["Layla is in the applications menu.", "Layla will start when you log in."])
        self.assertIn(f"Exec={self.tree}/voice-os", self.menu.read_text(encoding="utf-8"))
        self.assertTrue(self.autostart.exists())
        # A .venv/bin/python that cannot run is the launcher's "missing" too.
        python.chmod(0o644)
        self.autostart.unlink()
        code, lines = self._cli("autostart", "on")
        self.assertEqual(code, 1, lines)
        self.assertFalse(self.autostart.exists())


class LauncherTests(_Tree):
    """D1 (b): a start from the menu or at login (no terminal) leaves the launcher's reason in state/logs/panel.log."""

    def _start(self, stdout: Any, stderr: Any) -> int:
        return subprocess.run(["sh", str(self.tree / "voice-os")], stdin=subprocess.DEVNULL, stdout=stdout,
                              stderr=stderr, timeout=30,
                              env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **self.env}).returncode

    def _menu_start(self) -> tuple[int, str]:
        err = self.base / "stderr.txt"
        with (self.base / "stdout.txt").open("w") as out, err.open("w") as errors:
            code = self._start(out, errors)
        return code, err.read_text(encoding="utf-8")

    def test_a_menu_start_without_the_venv_leaves_a_line_in_the_panel_log(self) -> None:
        code, err = self._menu_start()
        self.assertEqual(code, 1)
        # The message itself is unchanged.
        self.assertEqual(err.splitlines(), [_missing_line(self.tree)])
        log = self.tree / "state" / "logs" / "panel.log"
        dated = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} " + re.escape(_missing_line(self.tree)) + "$"
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], dated)
        self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(log.parent.stat().st_mode), 0o700)
        # Each start adds one line; the window's own lines stay.
        self.assertEqual(self._menu_start()[0], 1)
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2, lines)
        self.assertRegex(lines[1], dated)

    def test_a_log_that_cannot_be_written_changes_nothing_else(self) -> None:
        # state is a file here, so state/logs cannot be made.
        (self.tree / "state").write_text("not a folder\n", encoding="utf-8")
        code, err = self._menu_start()
        self.assertEqual(code, 1)
        self.assertEqual(err.splitlines(), [_missing_line(self.tree)])
        self.assertEqual((self.tree / "state").read_text(encoding="utf-8"), "not a folder\n")

    def test_a_start_from_a_terminal_writes_no_log(self) -> None:
        master, slave = pty.openpty()
        try:
            code = self._start(slave, slave)
            os.close(slave)
            slave = -1
            seen = os.read(master, 65536).decode("utf-8", "replace")
        finally:
            if slave >= 0:
                os.close(slave)
            os.close(master)
        self.assertEqual(code, 1)
        self.assertEqual(seen.splitlines(), [_missing_line(self.tree)])
        self.assertFalse((self.tree / "state").exists())


PANEL_HELP = "Show the orb and listen hands-free, unless you turned listening off. This is the default."


class HelpTests(_Tree):
    """D8: the words a person reads before the first start say what the start does."""

    def test_the_panel_help_names_the_orb_and_hands_free_listening(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            cli.main(["--help"])
        text = " ".join(out.getvalue().split())
        self.assertIn(f"panel {PANEL_HELP}", text)
        self.assertNotIn("push-to-talk window", text)

    def test_install_sh_says_it_only_adds_entries_and_needs_the_venv_first(self) -> None:
        script = REPO / "scripts" / "install.sh"
        comment = " ".join(line.lstrip("# ") for line in script.read_text(encoding="utf-8").splitlines()
                           if line.startswith("#") and not line.startswith("#!"))
        self.assertIn("It only adds the menu entry", comment)
        self.assertIn("python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt",
                      comment)
        # And it does what it says: without the .venv it adds nothing and the launcher's line says what to run.
        (self.tree / "scripts").mkdir()
        shutil.copy2(script, self.tree / "scripts" / "install.sh")
        result = subprocess.run(["sh", str(self.tree / "scripts" / "install.sh")], capture_output=True, text=True,
                                timeout=30, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **self.env})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.splitlines()[0], _missing_line(self.tree))
        self.assertFalse(self.menu.exists())


if __name__ == "__main__":
    unittest.main()
