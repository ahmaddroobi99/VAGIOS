"""Every temp folder and file the tests make goes under one folder per pytest run, removed when the run ends.

About 60 test files make folders with tempfile.mkdtemp() and leave them, so each whole run left about 2,860 folders in
the system temp folder; on 2026-11-14 they had used up every inode of the /tmp tmpfs, and tests and tools failed with
"No space left on device" (tests/test_session_temp.py).

pytest_configure makes one folder where tempfile would have put the tests' own (under the caller's TMPDIR, else /tmp: on
the same filesystem and outside any git repository, which some tests rely on) and points tempfile, and TMPDIR, which the
processes a test starts inherit, at it. pytest_unconfigure puts both back and removes that folder with everything in it.
A run that is killed outright (SIGKILL) leaves its one folder behind.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import tempfile
from pathlib import Path

import pytest

PREFIX = "voice-os-tests-"
_RUN = pytest.StashKey[tuple[Path, str | None, str | None]]()


def pytest_configure(config: pytest.Config) -> None:
    folder = Path(tempfile.mkdtemp(prefix=PREFIX))
    config.stash[_RUN] = (folder, os.environ.get("TMPDIR"), tempfile.tempdir)
    os.environ["TMPDIR"] = str(folder)
    tempfile.tempdir = str(folder)


def pytest_unconfigure(config: pytest.Config) -> None:
    run = config.stash.get(_RUN, None)
    if run is None:
        return
    folder, environ, before = run
    if environ is None:
        os.environ.pop("TMPDIR", None)
    else:
        os.environ["TMPDIR"] = environ
    tempfile.tempdir = before
    remove(folder)


def remove(folder: Path) -> None:
    """The run's folder and everything in it. A test may leave a folder read-only or unreadable, so each folder under it
    is made its owner's to change before the removal; a symlink is never followed, since it may point at a real folder
    outside (shutil.rmtree removes the link itself)."""
    with contextlib.suppress(OSError):
        os.chmod(folder, 0o700)
    for root, folders, _files in os.walk(folder):
        for name in folders:
            path = os.path.join(root, name)
            if not os.path.islink(path):
                with contextlib.suppress(OSError):
                    os.chmod(path, 0o700)
    shutil.rmtree(folder, ignore_errors=True)
