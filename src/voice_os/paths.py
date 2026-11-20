"""Project paths, and how Voice OS writes its own state: private, and whole after a crash.

Files Voice OS creates under state/ are mode 600 and the folders it creates are
mode 700, so other accounts on this computer cannot read what was said, typed,
seen or planned. A file or folder that already exists keeps its mode: these
helpers never change what they did not create.
"""

import contextlib
import os
import tempfile
import time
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


# How many copies of one state file set aside (set_aside) are kept for a look: the newest ones, whatever their age. A
# copy of the task history or the schedules is the only copy of what it held (those stores have no time limit), so it
# is never deleted by age. Copies of the memory file and its forgets file are also deleted SET_ASIDE_SECONDS after
# they were set aside (voice_os.contextstore): not kept longer than what they held would have been.
SET_ASIDE_KEEP = 3
SET_ASIDE_SECONDS = 7 * 24 * 3600.0
_SIDE_FILES = ("-journal", "-wal", "-shm")


def set_aside(path: Path, now: datetime | None = None, max_age: float = float("inf")) -> Path:
    """Move a state file that cannot be read out of the way, kept for a look later: ``<name>.corrupt-<UTC time>``,
    mode 600, with SQLite's journal files beside it (``-journal``, ``-wal``, ``-shm``) moved under the same new name,
    so a database made again at ``path`` never meets the old file's journal. Returns the new path.

    The copy's modification time becomes ``now`` (the time it was set aside, which prune_set_aside counts its age
    from), and the copies of ``path`` beyond the SET_ASIDE_KEEP newest, or ``max_age`` old (no age by default), are
    deleted."""
    moment = now or datetime.now(timezone.utc)
    stamp = moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = path.with_name(f"{path.name}.corrupt-{stamp}")
    number = 1
    while target.exists() or target.is_symlink():
        number += 1
        target = path.with_name(f"{path.name}.corrupt-{stamp}-{number}")
    os.rename(path, target)
    _private_file(target, moment.timestamp())
    for suffix in _SIDE_FILES:
        side = path.with_name(path.name + suffix)
        if side.exists() or side.is_symlink():
            moved = target.with_name(target.name + suffix)
            os.rename(side, moved)
            _private_file(moved, moment.timestamp())
    prune_set_aside(path, now=moment.timestamp(), max_age=max_age)
    return target


def set_aside_copies(path: Path) -> list[Path]:
    """The copies of ``path`` set_aside made that are still there (journal files beside them included)."""
    prefix = f"{path.name}.corrupt-"
    try:
        return sorted(entry for entry in path.parent.iterdir() if entry.name.startswith(prefix))
    except OSError:
        return []


def prune_set_aside(path: Path, *, now: float | None = None, max_age: float = float("inf"),
                    keep: int = SET_ASIDE_KEEP) -> int:
    """Delete the copies of ``path`` set_aside made that are ``max_age`` seconds old or older (by their modification
    time, the time they were set aside), and all but the ``keep`` newest; a copy's journal files go with it. A copy
    that cannot be deleted stays. ``keep`` 0 deletes every copy ("forget the context"). How many files went."""
    moment = time.time() if now is None else now
    groups: dict[str, list[Path]] = {}
    for copy in set_aside_copies(path):
        name = copy.name
        for suffix in _SIDE_FILES:
            name = name.removesuffix(suffix)
        groups.setdefault(name, []).append(copy)

    def changed(name: str) -> float:
        try:
            return os.lstat(path.with_name(name)).st_mtime
        except OSError:
            return max((_mtime(copy) for copy in groups[name]), default=0.0)

    newest = sorted(groups, key=lambda name: (changed(name), name), reverse=True)
    removed = 0
    for index, name in enumerate(newest):
        if index < keep and moment - changed(name) < max_age:
            continue
        for copy in groups[name]:
            try:
                copy.unlink()
            except OSError:
                continue
            removed += 1
    return removed


def _mtime(path: Path) -> float:
    try:
        return os.lstat(path).st_mtime
    except OSError:
        return 0.0


def _private_file(path: Path, moment: float) -> None:
    """Mode 600, and ``moment`` as its modification time, for a file this module just renamed; a link is left alone
    (chmod would change what it points at)."""
    if not path.is_symlink():
        os.chmod(path, 0o600)
        os.utime(path, (moment, moment))


def sync_folder(folder: Path) -> None:
    """fsync ``folder`` itself, so a file made or renamed in it is kept after a power cut; OSError when it cannot be
    opened or synced, so its caller knows (voice_os.authgate's effect log fails the write: the C2 re-check's N6).
    write_private's own folder sync stays best effort."""
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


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
