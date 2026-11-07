"""Project paths, and how Voice OS writes its own state: private, and whole after a crash.

Files Voice OS creates under state/ are mode 600 and the folders it creates are
mode 700, so other accounts on this computer cannot read what was said, typed,
seen or planned. A file or folder that already exists keeps its mode: these
helpers never change what they did not create.
"""

import contextlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "state"
SESSION = STATE / "session.json"
AUDIT = STATE / "audit.jsonl"
_LARGE = ROOT / "models" / "vosk-model-en-us-0.22-lgraph"
_SMALL = ROOT / "models" / "vosk-model-small-en-us-0.15"
MODEL = _LARGE if (_LARGE / "conf").is_dir() else _SMALL
# Commands have to finish in 1.5 s. On this machine the 205 MB model does not.
COMMAND_MODEL = _SMALL
DEBUG = STATE / "debug"
SPOKEN_NAMES = ROOT / "config" / "spoken-names.txt"


def private_dir(path: Path) -> Path:
    """``path`` as a folder: every level that is missing is made mode 700. Folders that exist keep their mode.

    (Path.mkdir(parents=True) gives the missing parents the default mode, so each level is made here.)
    """
    missing: list[Path] = []
    current = path
    while not current.is_dir() and current.parent != current:
        missing.append(current)
        current = current.parent
    for folder in reversed(missing):
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            if not folder.is_dir():
                raise
    return path


def open_private(path: Path, flags: int = os.O_WRONLY | os.O_APPEND) -> int:
    """A descriptor for the file at ``path``, made mode 600 (in folders made 700) when it is new; a file that exists
    keeps its mode. The caller closes it."""
    private_dir(path.parent)
    return os.open(path, flags | os.O_CREAT, 0o600)


def append_private(path: Path, text: str, encoding: str = "utf-8") -> None:
    """Add ``text`` to the end of the file at ``path`` (made mode 600 when it is new)."""
    with os.fdopen(open_private(path), "a", encoding=encoding) as handle:
        handle.write(text)


def write_private(path: Path, text: str) -> None:
    """Replace the file at ``path`` with ``text`` in one step, mode 600.

    The text goes to a new file in the same folder, made 600 by mkstemp, flushed and synced to the disk, then
    os.replace puts it in place (rename is atomic on POSIX), and the folder is synced so the rename survives a power
    cut. A crash or a failed write leaves the old file whole, never a half-written one, and no temporary file
    behind.
    """
    private_dir(path.parent)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise
    _sync_folder(path.parent)


def set_aside(path: Path, now: datetime | None = None) -> Path:
    """Move a state file that cannot be read out of the way, kept for a look later: ``<name>.corrupt-<UTC time>``,
    mode 600, with SQLite's journal files beside it (``-journal``, ``-wal``, ``-shm``) moved under the same new name,
    so a database made again at ``path`` never meets the old file's journal. Returns the new path."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = path.with_name(f"{path.name}.corrupt-{stamp}")
    number = 1
    while target.exists() or target.is_symlink():
        number += 1
        target = path.with_name(f"{path.name}.corrupt-{stamp}-{number}")
    os.rename(path, target)
    _private_file(target)
    for suffix in ("-journal", "-wal", "-shm"):
        side = path.with_name(path.name + suffix)
        if side.exists() or side.is_symlink():
            moved = target.with_name(target.name + suffix)
            os.rename(side, moved)
            _private_file(moved)
    return target


def _private_file(path: Path) -> None:
    """Mode 600 for a file this module just renamed; a link is left alone (chmod would change what it points at)."""
    if not path.is_symlink():
        os.chmod(path, 0o600)


def _sync_folder(folder: Path) -> None:
    try:
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)
