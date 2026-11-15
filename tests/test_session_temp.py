"""tests/conftest.py: every temp folder the tests make goes under one folder per pytest run, removed when the run ends.

On 2026-11-14 the folders that about 60 test files make with tempfile.mkdtemp() and leave had used up every inode of the
/tmp tmpfs (about 2,860 folders per whole run), and tests and tools failed with "No space left on device".
"""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
    os.symlink(os.environ["OUTSIDE"], left / "link")
    handle, _name = tempfile.mkstemp()
    os.close(handle)
'''


class RunFolderTests(unittest.TestCase):
    def test_this_run_makes_its_temp_folders_in_its_own_run_folder(self):
        """tempfile, and the TMPDIR a process a test starts inherits, point at this run's folder."""
        here = Path(tempfile.gettempdir())
        self.assertTrue(here.name.startswith("voice-os-tests-"), here)
        self.assertEqual(os.environ.get("TMPDIR"), str(here))
        made = Path(tempfile.mkdtemp())
        self.addCleanup(made.rmdir)
        self.assertEqual(made.parent, here)

    def test_a_run_removes_what_its_tests_left_and_follows_no_symlink_out(self):
        """A pytest run whose test leaves a folder (a file, a read-only subfolder with a file in it, a symlink to a
        read-only folder outside) and a file leaves nothing in the temp folder it was given, once it ends; the folder
        the symlink points at keeps its file and its mode."""
        work = Path(tempfile.mkdtemp())
        base, outside, probe = work / "temp", work / "outside", work / "probe"
        for folder in (base, outside, probe):
            folder.mkdir()
        (outside / "keep.txt").write_text("kept", encoding="utf-8")
        outside.chmod(0o500)
        self.addCleanup(outside.chmod, 0o700)
        (probe / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (probe / "conftest.py").write_text(CONFTEST.read_text(encoding="utf-8"), encoding="utf-8")
        (probe / "test_probe.py").write_text(PROBE, encoding="utf-8")
        env = dict(os.environ, TMPDIR=str(base), EXPECT_BASE=str(base), OUTSIDE=str(outside))
        env.pop("PYTEST_ADDOPTS", None)
        done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(probe),
                               str(probe)], cwd=probe, env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("1 passed", done.stdout)
        self.assertEqual(sorted(path.name for path in base.iterdir()), [])
        self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o500)
        self.assertEqual((outside / "keep.txt").read_text(encoding="utf-8"), "kept")


if __name__ == "__main__":
    unittest.main()
