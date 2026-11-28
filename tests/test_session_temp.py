"""tests/conftest.py: every temp folder the tests make goes under one folder per pytest run, removed when the run ends.

On 2026-11-14 the folders that about 60 test files make with tempfile.mkdtemp() and leave had used up every inode of the
/tmp tmpfs (about 2,860 folders per whole run), and tests and tools failed with "No space left on device".
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import mock

import pytest

CONFTEST = Path(__file__).with_name("conftest.py")

# The test an inner pytest run runs: it leaves what the leaking tests leave, and some that is harder to remove.
PROBE = '''
import os
import tempfile
from pathlib import Path


def test_it_leaves_folders_and_files_behind():
    here = Path(tempfile.gettempdir())
    assert here.name.startswith("voice-os-tests-") and here.parent == Path(os.environ["EXPECT_BASE"])
    assert os.environ["TMPDIR"] == str(here)
    left = Path(tempfile.mkdtemp())
    (left / "note.txt").write_text("left", encoding="utf-8")
    locked = left / "locked"
    locked.mkdir()
    (locked / "inside.txt").write_text("left", encoding="utf-8")
    locked.chmod(0o500)
    hidden = left / "hidden"
    (hidden / "deeper").mkdir(parents=True)
    (hidden / "deeper" / "inside.txt").write_text("left", encoding="utf-8")
    (hidden / "deeper").chmod(0o500)
    hidden.chmod(0o000)
    os.symlink(os.environ["OUTSIDE"], left / "link")
    handle, _name = tempfile.mkstemp()
    os.close(handle)
'''


def _hooks() -> ModuleType:
    """A separate copy of tests/conftest.py, so its hooks can be called here without touching the one pytest loaded."""
    spec = importlib.util.spec_from_file_location("session_temp_hooks", CONFTEST)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RunFolderTests(unittest.TestCase):
    def test_this_run_makes_its_temp_folders_in_its_own_run_folder(self):
        """tempfile, and the TMPDIR a process a test starts inherits, point at this run's folder."""
        here = Path(tempfile.gettempdir())
        self.assertTrue(here.name.startswith("voice-os-tests-"), here)
        self.assertEqual(os.environ.get("TMPDIR"), str(here))
        made = Path(tempfile.mkdtemp())
        self.addCleanup(made.rmdir)
        self.assertEqual(made.parent, here)

    def test_a_run_removes_only_what_its_tests_left_and_follows_no_symlink_out(self):
        """A pytest run whose test leaves a folder (a file, a read-only subfolder, an unreadable one, a symlink to a
        writable folder outside) and a file leaves the temp folder it was given as it found it, once it ends: the
        caller's own file stays, and the folder the symlink points at keeps its files and modes."""
        work = Path(tempfile.mkdtemp())
        base, outside, probe = work / "temp", work / "outside", work / "probe"
        for folder in (base, outside, probe):
            folder.mkdir()
        (base / "keep-me.txt").write_text("the caller's", encoding="utf-8")
        (outside / "keep.txt").write_text("kept", encoding="utf-8")
        (outside / "sub").mkdir()
        (outside / "sub" / "keep.txt").write_text("kept", encoding="utf-8")
        (outside / "sub").chmod(0o750)
        outside.chmod(0o755)
        (probe / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (probe / "conftest.py").write_text(CONFTEST.read_text(encoding="utf-8"), encoding="utf-8")
        (probe / "test_probe.py").write_text(PROBE, encoding="utf-8")
        # The probe's conftest is this tree's: it imports this tree's voice_os (GATE-3: it raises the effect guard's
        # limit for the test session), never whichever checkout the interpreter's own install points at.
        env = dict(os.environ, TMPDIR=str(base), EXPECT_BASE=str(base), OUTSIDE=str(outside),
                   PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
        env.pop("PYTEST_ADDOPTS", None)
        done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(probe),
                               str(probe)], cwd=probe, env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("1 passed", done.stdout)
        self.assertEqual(sorted(path.name for path in base.iterdir()), ["keep-me.txt"])
        self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o755)
        self.assertEqual(stat.S_IMODE((outside / "sub").stat().st_mode), 0o750)
        self.assertEqual((outside / "keep.txt").read_text(encoding="utf-8"), "kept")
        self.assertEqual((outside / "sub" / "keep.txt").read_text(encoding="utf-8"), "kept")

    def test_a_run_puts_tmpdir_and_tempfile_back_when_it_ends(self):
        """The hooks, called here on a copy: TMPDIR and tempfile point at a new run folder in between, and are as they
        were afterwards, with that folder gone."""
        hooks = _hooks()
        config = SimpleNamespace(stash=pytest.Stash())
        before = (os.environ.get("TMPDIR"), tempfile.tempdir)
        hooks.pytest_configure(config)
        try:
            inner = Path(tempfile.gettempdir())
            self.assertTrue(inner.name.startswith(hooks.PREFIX), inner)
            self.assertEqual(os.environ.get("TMPDIR"), str(inner))
            (Path(tempfile.mkdtemp()) / "left.txt").write_text("left", encoding="utf-8")
        finally:
            hooks.pytest_unconfigure(config)
        self.assertEqual((os.environ.get("TMPDIR"), tempfile.tempdir), before)
        self.assertFalse(os.path.lexists(inner))

    def test_a_run_folder_that_is_a_symlink_is_left_alone(self):
        """If the run folder's path is a symlink, it is not the folder the run made: nothing it points at is changed
        or removed, and the run says so."""
        hooks = _hooks()
        work = Path(tempfile.mkdtemp())
        real, link = work / "real", work / f"{hooks.PREFIX}link"
        (real / "deeper").mkdir(parents=True)
        (real / "deeper" / "keep.txt").write_text("kept", encoding="utf-8")
        (real / "deeper").chmod(0o500)
        self.addCleanup((real / "deeper").chmod, 0o700)
        real.chmod(0o755)
        link.symlink_to(real, target_is_directory=True)
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            hooks.remove(link)
        self.assertEqual(stat.S_IMODE(real.stat().st_mode), 0o755)
        self.assertEqual(stat.S_IMODE((real / "deeper").stat().st_mode), 0o500)
        self.assertEqual((real / "deeper" / "keep.txt").read_text(encoding="utf-8"), "kept")
        self.assertTrue(link.is_symlink())
        self.assertIn("symlink", said.getvalue())

    def test_a_run_folder_that_could_not_be_removed_is_said(self):
        """A removal that leaves something (a process a test started still writing there) is said in one line, not
        passed over in silence as the leftover folders were."""
        hooks = _hooks()
        folder = Path(tempfile.mkdtemp(prefix=hooks.PREFIX))
        self.addCleanup(lambda: folder.exists() and folder.rmdir())
        said = io.StringIO()
        with mock.patch.object(hooks.shutil, "rmtree"), contextlib.redirect_stderr(said):
            hooks.remove(folder)
        self.assertIn(str(folder), said.getvalue())


if __name__ == "__main__":
    unittest.main()
