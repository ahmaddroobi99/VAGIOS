"""What a read-only or dry-run session keeps: in memory, for that session only (voice_os.policy.persists).

The owner's rule (Ahmad, 2026-11-14): neither mode makes a persistent change to protected state, while what is seen
or done stays available within the session. So each store is built in a session-only form from the start, and no
caller can get round it:

- ``session_copy``: a SQLite store's file (state/tasks.sqlite3, state/context.sqlite3) is read once, through a
  read-only connection (``mode=ro``: SQLite neither writes nor makes the file), into an in-memory database the store
  then uses for every read and write. What the file held is read as before; nothing goes back to it.
- voice_os.restricted: the autopilot reads a plan kept in state/autopilot.json but never writes or removes it, and
  the models write no telemetry (a module of its own: this one is imported by the stores, below the autopilot).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


def session_copy(path: Path) -> tuple[sqlite3.Connection, str]:
    """An in-memory copy of the SQLite file at ``path`` and "", read without changing it; a missing file is an empty
    database and is not made. A file that cannot be read (damaged, locked, not a database) gives an empty database and
    why, and is left as it is (never set aside, as an ordinary session would)."""
    memory = sqlite3.connect(":memory:", check_same_thread=False)
    if not (path.exists() or path.is_symlink()):
        return memory, ""
    try:
        source = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            checked = source.execute("PRAGMA quick_check").fetchone()
            if not checked or checked[0] != "ok":
                raise sqlite3.DatabaseError(f"quick_check: {checked}")
            source.backup(memory)
        finally:
            source.close()
    except (sqlite3.Error, OSError) as error:
        memory.close()
        return sqlite3.connect(":memory:", check_same_thread=False), f"{type(error).__name__}: {error}"[:200]
    return memory, ""

