"""What a read-only or dry-run session keeps: in memory, for that session only (voice_os.policy.persists).

The owner's rule (Ahmad, 2026-11-14): neither mode makes a persistent change to protected state, while what is seen
or done stays available within the session. So each store is built in a session-only form from the start, and no
caller can get round it:

- ``session_copy``: a SQLite store's file (state/tasks.sqlite3, state/context.sqlite3) is read once, through a
  read-only connection (``mode=ro``: SQLite neither writes nor makes the file; a WAL-mode file, for which SQLite would
  make -wal and -shm files, is read from a temporary copy instead), into an in-memory database the store then uses
  for every read and write. What the file held is read as before; nothing goes back to it.
- voice_os.restricted: the autopilot reads a plan kept in state/autopilot.json but never writes or removes it, and
  the models write no telemetry (a module of its own: this one is imported by the stores, below the autopilot).
"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
from pathlib import Path


def session_copy(path: Path) -> tuple[sqlite3.Connection, str]:
    """An in-memory copy of the SQLite file at ``path`` and "", read without changing it; a missing file is an empty
    database and is not made. A file that cannot be read (damaged, locked, not a database) gives an empty database and
    why, and is left as it is (never set aside, as an ordinary session would)."""
    memory = sqlite3.connect(":memory:", check_same_thread=False)
    if not (path.exists() or path.is_symlink()):
        return memory, ""
    try:
        if _wal(path):
            # SQLite opens a WAL database, even with mode=ro, by making its -wal and -shm files, which stay. So the
            # file and its -wal (what was written but not yet moved into it) are copied to a private temporary
            # folder, read there, and the copies removed.
            with tempfile.TemporaryDirectory(prefix="voice-os-read-") as folder:
                copy = Path(folder) / path.name
                shutil.copyfile(path, copy)
                wal = path.with_name(path.name + "-wal")
                if wal.exists():
                    shutil.copyfile(wal, copy.with_name(copy.name + "-wal"))
                _read_into(sqlite3.connect(copy, timeout=5), memory)
        else:
            _read_into(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5), memory)
    except (sqlite3.Error, OSError) as error:
        memory.close()
        return sqlite3.connect(":memory:", check_same_thread=False), f"{type(error).__name__}: {error}"[:200]
    return memory, ""



def _wal(path: Path) -> bool:
    """The file is a WAL-mode database: its header's write and read versions (bytes 18 and 19) are 2."""
    with open(path, "rb") as handle:
        header = handle.read(20)
    return len(header) == 20 and header[18] == 2 and header[19] == 2


def _read_into(source: sqlite3.Connection, memory: sqlite3.Connection) -> None:
    """``source``, checked by SQLite (PRAGMA quick_check), copied whole into ``memory``; ``source`` is closed."""
    try:
        checked = source.execute("PRAGMA quick_check").fetchone()
        if not checked or checked[0] != "ok":
            raise sqlite3.DatabaseError(f"quick_check: {checked}")
        source.backup(memory)
    finally:
        source.close()
