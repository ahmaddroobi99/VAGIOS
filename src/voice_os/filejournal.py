"""Carry out an approved file plan, write ahead in a journal, verify each change, and put it all back (Phase 7, stage 4).

The move. Every move and rename is renameat2(2) with RENAME_NOREPLACE between two directory descriptors, each reached
through voice_os.fileplan.opened (O_NOFOLLOW at every level). The kernel gives the file its new name and takes the
old one away in one step and keeps the same inode, so the contents, times, mode and owner stay as they were; it fails
with EEXIST rather than replace anything, and with EXDEV across filesystems, so nothing is ever copied and deleted.
voice_os.organize's hard link then unlink is not used here: between its check of the old name and the unlink, a file
that another program saved over that name would lose its only name. No name of a file is ever unlinked in this
module. The one removal is of a folder a batch made, on undo, by rmdir, which fails unless the folder is empty.

The journal. One JSON-lines file per batch in state/fileops/ (mode 600, append only, each line flushed to the disk
before the next step): the plan first, then "intent" before each operation and "done" after it is verified, "failed"
and "stopped" when the batch ends early, "finished" at its end. Undo appends "undo-intent", "undo-done" or
"undo-failed" per file and "undone" at its end, so a batch can be put back after a restart. Just before each
operation its source is looked at again: when its identity (device, inode, size, modification time) is no longer the
plan's, the batch stops there and says how far it got. After a crash, an "intent" with no outcome is resolved by
where the file actually is (``recover``), and the batch counts as stopped part way. A "done" line is written only
after the folders' entries are flushed to the disk. When the file found at the new name is not the one meant (another
program saved over the old name in the instant before the move), it is given its old name back, or, when that fails,
recorded as "stray" with where it stayed.

One batch runs at a time across processes: the window and the command line share the lock state/fileops/lock.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import errno
import fcntl
import json
import os
import stat
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from voice_os.cancel import CancelToken, Cancelled
from voice_os.fileplan import Operation, Plan, identity, lookup, opened
from voice_os.paths import private_dir
from voice_os.authgate import require

RENAME_NOREPLACE = 1
# How many of the newest batches recovery looks at: only a batch that was running when Voice OS stopped can be cut off.
RECOVER_NEWEST = 50
_RENAMEAT2: Any = None


def _renameat2() -> Any:
    global _RENAMEAT2
    if _RENAMEAT2 is None:
        try:
            library = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6", use_errno=True)
            function = library.renameat2
        except (OSError, AttributeError):
            _RENAMEAT2 = False
            return None
        function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        function.restype = ctypes.c_int
        _RENAMEAT2 = function
    return _RENAMEAT2 or None


def move_noreplace(source_dir: int, source: str, target_dir: int, target: str) -> None:
    """Give the file ``source`` the name ``target`` in one step, never over an existing name; OSError otherwise."""
    require("file_write", "filejournal.move_noreplace")
    function = _renameat2()
    if function is None:
        raise OSError(errno.ENOSYS, "renameat2 is not available")
    if function(source_dir, os.fsencode(source), target_dir, os.fsencode(target), RENAME_NOREPLACE) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def why(error: OSError) -> str:
    """An OS error as a short plain reason."""
    return {
        errno.EACCES: "permission denied", errno.EPERM: "permission denied", errno.EXDEV: "it is on another disk",
        errno.EEXIST: "the new name is taken", errno.ELOOP: "a link is on the way",
        errno.ENOTDIR: "a link or a file is on the way", errno.ENOENT: "it or its folder is gone",
        errno.ENOSPC: "the disk is full", errno.EROFS: "the disk is read only",
        errno.ENOSYS: "this system cannot move a file without a risk of replacing another",
        errno.EINVAL: "this disk cannot move a file without a risk of replacing another",
        errno.ENOTEMPTY: "it is not empty",
    }.get(error.errno or 0, error.strerror or "an error")


def _stat(folder: int, name: str) -> os.stat_result | None:
    try:
        return os.stat(name, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return None


def _sync(*folders: int) -> None:
    """Flush folders' entries to the disk, so a "done" line never reaches it before the rename it records."""
    for folder in folders:
        try:
            os.fsync(folder)
        except OSError:
            pass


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


class Journal:
    """One batch's journal, appended to and flushed to the disk line by line."""

    def __init__(self, path: Path, descriptor: int) -> None:
        self.path = path
        self.descriptor = descriptor

    @staticmethod
    def create(folder: Path, plan: Plan) -> Journal:
        private_dir(folder)
        path = folder / f"batch-{time.time_ns():020d}-{plan.plan_id}.jsonl"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC
        journal = Journal(path, os.open(path, flags, 0o600))
        journal.write({"event": "plan", "plan": plan.to_record()})
        _sync_folder(folder)
        return journal

    @staticmethod
    def reopen(path: Path) -> Journal:
        return Journal(path, os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC))

    def write(self, record: dict[str, Any]) -> None:
        data = (json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), **record}) + "\n").encode("utf-8")
        while data:
            data = data[os.write(self.descriptor, data):]
        os.fsync(self.descriptor)

    def close(self) -> None:
        if self.descriptor >= 0:
            os.close(self.descriptor)
            self.descriptor = -1


@dataclass
class Batch:
    """A batch as its journal tells it."""

    path: Path
    plan: Plan
    # Operation index → the identity (device, inode) verified at its new place; for a folder, the folder made.
    done: dict[int, tuple[int, int]] = field(default_factory=dict)
    failed: dict[int, str] = field(default_factory=dict)
    open: list[int] = field(default_factory=list)
    undone: set[int] = field(default_factory=set)
    undo_failed: dict[int, str] = field(default_factory=dict)
    undo_open: list[int] = field(default_factory=list)
    # "finished", "stopped", or "" while it runs or when a crash cut it off.
    ended: str = ""
    stopped_why: str = ""
    # Put back (as far as it could be) by an undo that ran to its end; an undo began (it may have been cut off).
    closed: bool = False
    undo_started: bool = False
    recovered: bool = False
    started: str = ""

    @property
    def batch_id(self) -> str:
        return self.plan.plan_id

    def files_done(self) -> list[int]:
        return [index for index in sorted(self.done) if self.plan.operations[index].kind in {"move", "rename"}]

    def files_planned(self) -> int:
        return len(self.plan.moves())

    def cut_off(self) -> bool:
        return bool(self.open or self.undo_open) or not self.ended


def batches(folder: Path) -> list[Path]:
    """Every batch journal, oldest first."""
    try:
        return sorted(path for path in folder.glob("batch-*.jsonl") if path.is_file() and not path.is_symlink())
    except OSError:
        return []


def load(path: Path) -> Batch | None:
    """The batch its journal describes; None when the journal is unreadable or does not start with its plan."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    records: list[dict[str, Any]] = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
    if not records or records[0].get("event") != "plan":
        return None
    try:
        batch = Batch(path, Plan.from_record(records[0]["plan"]), started=str(records[0].get("time", "")))
    except (KeyError, TypeError, ValueError):
        return None
    count = len(batch.plan.operations)
    for record in records[1:]:
        event = record.get("event")
        index = record.get("index", -1)
        if event in {"stopped", "finished"}:
            batch.ended = str(event)
            batch.stopped_why = str(record.get("why", ""))
            continue
        if event == "undone":
            batch.closed = True
            continue
        if not isinstance(index, int) or not 0 <= index < count:
            continue
        _apply(batch, str(event), index, record)
    return batch


def _apply(batch: Batch, event: str, index: int, record: dict[str, Any]) -> None:
    pair = (int(record.get("device", 0)), int(record.get("inode", 0)))
    if event == "intent" and index not in batch.open:
        batch.open.append(index)
    elif event in {"done", "failed"}:
        if index in batch.open:
            batch.open.remove(index)
        if event == "done":
            batch.done[index] = pair
        else:
            batch.failed[index] = str(record.get("why", ""))
    elif event == "undo-intent":
        batch.undo_started = True
        if index not in batch.undo_open:
            batch.undo_open.append(index)
    elif event in {"undo-done", "undo-failed"}:
        batch.undo_started = True
        if index in batch.undo_open:
            batch.undo_open.remove(index)
        if event == "undo-done":
            batch.undone.add(index)
        else:
            batch.undo_failed[index] = str(record.get("why", ""))
    elif event == "recovered":
        batch.recovered = True
        state = record.get("state")
        if record.get("phase") == "undo":
            batch.undo_started = True
            if index in batch.undo_open:
                batch.undo_open.remove(index)
            if state == "done":
                batch.undone.add(index)
            else:
                batch.undo_failed[index] = str(state)
        else:
            if index in batch.open:
                batch.open.remove(index)
            if state == "done":
                batch.done[index] = pair
            else:
                batch.failed[index] = str(state)


@contextmanager
def locked(folder: Path) -> Iterator[bool]:
    """Hold the batch lock while the block runs; False (and nothing held) when another batch holds it."""
    private_dir(folder)
    descriptor = os.open(folder / "lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
    finally:
        os.close(descriptor)


@dataclass
class Outcome:
    path: Path
    # Indexes of the operations done and verified, in order.
    done: list[int]
    # Why the batch stopped early, and the file it stopped at; "" when every operation was done.
    why: str = ""
    name: str = ""
    # True when you said stop before the operations ran out: the caller says what was done, then stops (Cancelled).
    stopped: bool = False


def execute(plan: Plan, folder: Path, cancel: CancelToken) -> Outcome:
    """Carry the plan out in order, each operation written ahead and verified; stop at the first surprise, or when you
    say stop (Outcome.stopped: the caller raises Cancelled once it has said how far the batch got)."""
    home = Path(plan.home)
    expected = {name: (device, inode) for name, device, inode in plan.folders}
    made: dict[str, tuple[int, int]] = {}
    journal = Journal.create(folder, plan)
    done: list[int] = []
    try:
        for index, operation in enumerate(plan.operations):
            try:
                cancel.check()
            except Cancelled:
                journal.write({"event": "stopped", "index": index, "why": "you said stop"})
                return Outcome(journal.path, done, "you said stop", stopped=True)
            if operation.kind == "folder":
                reason = _make_folder(home, operation, index, journal, made)
            else:
                reason = _move(home, operation, index, journal, expected, made)
            if reason:
                journal.write({"event": "stopped", "index": index, "why": reason})
                return Outcome(journal.path, done, reason, PurePosixPath(operation.source or operation.destination).name)
            done.append(index)
        journal.write({"event": "finished", "done": len(done)})
        return Outcome(journal.path, done)
    finally:
        journal.close()


def _make_folder(home: Path, operation: Operation, index: int, journal: Journal,
                 made: dict[str, tuple[int, int]]) -> str:
    require("file_write", "filejournal._make_folder")
    target = PurePosixPath(operation.destination)
    intended = False
    try:
        with opened(home, target.parent) as parent:
            journal.write({"event": "intent", "index": index})
            intended = True
            # The mode of any folder you make: what the umask leaves of 777.
            os.mkdir(target.name, 0o777, dir_fd=parent)
            info = os.stat(target.name, dir_fd=parent, follow_symlinks=False)
    except FileExistsError:
        journal.write({"event": "failed", "index": index, "why": "it exists already"})
        return f"the folder {target} appeared after the plan was made"
    except OSError as error:
        if intended:
            _settle(home, journal, operation, index)
        return f"the folder {target} could not be made: {why(error)}"
    made[str(target)] = (info.st_dev, info.st_ino)
    try:
        with opened(home, target.parent) as parent:
            _sync(parent)
    except OSError:
        pass
    journal.write({"event": "done", "index": index, "device": info.st_dev, "inode": info.st_ino})
    return ""


def _move(home: Path, operation: Operation, index: int, journal: Journal,
          expected: dict[str, tuple[int, int]], made: dict[str, tuple[int, int]]) -> str:
    source, target = PurePosixPath(operation.source), PurePosixPath(operation.destination)
    name = source.name
    intended = False
    try:
        with opened(home, source.parent) as from_dir, opened(home, target.parent) as to_dir:
            info = _stat(from_dir, source.name)
            if info is None:
                return f"{name} is gone since the plan was made"
            if not stat.S_ISREG(info.st_mode) or identity(info) != (
                operation.device, operation.inode, operation.size, operation.mtime_ns
            ):
                return f"{name} changed since the plan was made"
            there = os.fstat(to_dir)
            wanted = made.get(str(target.parent)) or expected.get(str(target.parent))
            if wanted is None or (there.st_dev, there.st_ino) != wanted:
                return f"the folder {target.parent} changed since the plan was made"
            if _stat(to_dir, target.name) is not None:
                return f"the name {target.name} was taken after the plan was made"
            journal.write({"event": "intent", "index": index})
            intended = True
            try:
                move_noreplace(from_dir, source.name, to_dir, target.name)
            except OSError as error:
                journal.write({"event": "failed", "index": index, "why": why(error)})
                return f"{name} could not be moved: {why(error)}"
            after = _stat(to_dir, target.name)
            if after is None or (after.st_dev, after.st_ino) != (operation.device, operation.inode):
                # Another program put a different file at the old name in the instant before the move: it goes back.
                stray = _put_back_stray(to_dir, target, from_dir, source.name, after)
                journal.write({"event": "failed", "index": index, "why": "changed while it was moved", **stray})
                if stray:
                    return f"{name} changed while it was moved, and a file stayed at {target}"
                return f"{name} changed while it was moved"
            old = _stat(from_dir, source.name)
            if old is not None and (old.st_dev, old.st_ino) == (after.st_dev, after.st_ino):
                journal.write({"event": "failed", "index": index, "why": "the old name still holds it"})
                return f"{name} still has its old name"
            _sync(to_dir, from_dir)
            journal.write({"event": "done", "index": index, "device": after.st_dev, "inode": after.st_ino})
            return ""
    except OSError as error:
        if intended:
            _settle(home, journal, operation, index)
        return f"{name} could not be reached safely: {why(error)}"


def _put_back_stray(at_dir: int, at: PurePosixPath, back_dir: int, back: str,
                    found: os.stat_result | None) -> dict[str, Any]:
    """Give a file that is not the one meant its name back; {} when done or nothing is there, else where it stayed
    (written to the journal as "stray", so the journal says where it is)."""
    if found is None:
        return {}
    try:
        move_noreplace(at_dir, at.name, back_dir, back)
        return {}
    except OSError:
        return {"stray": str(at), "stray_device": found.st_dev, "stray_inode": found.st_ino}


def _where(home: Path, operation: Operation, done: tuple[int, int] | None = None) -> tuple[str, tuple[int, int]]:
    """Where an operation left its file (or folder): "done", "not done" or "lost", and the identity found."""
    if operation.kind == "folder":
        try:
            info = lookup(home, PurePosixPath(operation.destination))
        except OSError:
            return "not done", (0, 0)
        return ("done", (info.st_dev, info.st_ino)) if stat.S_ISDIR(info.st_mode) else ("not done", (0, 0))
    wanted = done or (operation.device, operation.inode)
    for place, state in ((operation.destination, "done"), (operation.source, "not done")):
        try:
            info = lookup(home, PurePosixPath(place))
        except OSError:
            continue
        if (info.st_dev, info.st_ino) == wanted:
            return state, wanted
    return "lost", (0, 0)


def _settle(home: Path, journal: Journal, operation: Operation, index: int) -> None:
    state, (device, inode) = _where(home, operation)
    journal.write({"event": "recovered", "phase": "do", "index": index, "state": state, "device": device,
                   "inode": inode})


def recover(folder: Path) -> list[Batch]:
    """Resolve every batch a crash cut off, by where its files are now; those batches, as their journals now read.
    Nothing is moved: only the journal learns what happened. Call it holding ``locked``."""
    found: list[Batch] = []
    for path in batches(folder)[-RECOVER_NEWEST:]:
        batch = load(path)
        if batch is None or not batch.cut_off():
            continue
        home = Path(batch.plan.home)
        journal = Journal.reopen(path)
        try:
            for index in list(batch.open):
                _settle(home, journal, batch.plan.operations[index], index)
            for index in list(batch.undo_open):
                operation = batch.plan.operations[index]
                if operation.kind == "folder":
                    try:
                        lookup(home, PurePosixPath(operation.destination))
                        state = "not done"
                    except FileNotFoundError:
                        state = "done"
                    except OSError:
                        state = "lost"
                else:
                    back = Operation(operation.kind, operation.destination, operation.source)
                    state, _found = _where(home, back, batch.done.get(index))
                journal.write({"event": "recovered", "phase": "undo", "index": index, "state": state})
            if not batch.ended:
                journal.write({"event": "stopped", "why": "Voice OS stopped before the batch finished"})
        finally:
            journal.close()
        again = load(path)
        if again is not None:
            found.append(again)
    return found


def latest_undoable(folder: Path) -> Batch | None:
    """The newest batch that is not put back yet and has a change done."""
    for path in reversed(batches(folder)):
        batch = load(path)
        if batch is None or batch.closed:
            continue
        if any(index not in batch.undone for index in batch.done):
            return batch
    return None


def latest(folder: Path) -> Batch | None:
    for path in reversed(batches(folder)):
        batch = load(path)
        if batch is not None:
            return batch
    return None


def _back_check(home: Path, operation: Operation, done: tuple[int, int]) -> str:
    """Why a moved file cannot go back to its old name now; "" when it can."""
    now, back = PurePosixPath(operation.destination), PurePosixPath(operation.source)
    try:
        info = lookup(home, now)
    except FileNotFoundError:
        return "no longer where it was moved"
    except OSError as error:
        return f"could not be reached safely: {why(error)}"
    if (info.st_dev, info.st_ino) != done or not stat.S_ISREG(info.st_mode):
        return "another file has its name now"
    if (info.st_size, info.st_mtime_ns) != (operation.size, operation.mtime_ns):
        return "changed since it was moved"
    try:
        lookup(home, back)
        return "its old name is taken"
    except FileNotFoundError:
        pass
    except OSError as error:
        return f"its old folder could not be reached safely: {why(error)}"
    try:
        folder = lookup(home, back.parent) if back.parent.parts else os.stat(home)
    except OSError:
        return "its old folder is gone"
    if not stat.S_ISDIR(folder.st_mode):
        return "its old folder is gone"
    return ""


def undo_operations(batch: Batch) -> tuple[list[Operation], list[tuple[str, str]]]:
    """What putting the batch back would do, newest change first, and what must stay (with why)."""
    home = Path(batch.plan.home)
    operations: list[Operation] = []
    folders: list[Operation] = []
    kept: list[tuple[str, str]] = []
    for index in sorted(batch.done, reverse=True):
        if index in batch.undone:
            continue
        operation = batch.plan.operations[index]
        device, inode = batch.done[index]
        if operation.kind == "folder":
            try:
                info = lookup(home, PurePosixPath(operation.destination))
            except OSError:
                continue
            if stat.S_ISDIR(info.st_mode) and (info.st_dev, info.st_ino) == (device, inode):
                folders.append(Operation("unfolder", operation.destination, "", device, inode, index=index))
            continue
        reason = _back_check(home, operation, (device, inode))
        if reason:
            kept.append((operation.destination, reason))
            continue
        operations.append(Operation(operation.kind, operation.destination, operation.source, device, inode,
                                    operation.size, operation.mtime_ns, index))
    return operations + folders, kept


@dataclass
class UndoOutcome:
    restored: list[Operation]
    removed: list[str]
    kept: list[tuple[str, str]]
    # True when you said stop before every file was back (see Outcome.stopped).
    stopped: bool = False


def execute_undo(plan: Plan, batch: Batch, cancel: CancelToken) -> UndoOutcome:
    """Put the batch back as the undo plan says, each file checked again just before; a file that cannot go back stays
    where it is and is listed. Stop leaves the rest for the next "put everything back"."""
    home = Path(plan.home)
    journal = Journal.reopen(batch.path)
    outcome = UndoOutcome([], [], [])
    try:
        for operation in plan.operations:
            try:
                cancel.check()
            except Cancelled:
                journal.write({"event": "undo-stopped", "why": "you said stop"})
                outcome.stopped = True
                return outcome
            if operation.kind == "unfolder":
                reason = _remove_folder(home, operation, journal)
                if reason:
                    outcome.kept.append((operation.source, reason))
                else:
                    outcome.removed.append(operation.source)
                continue
            reason = _move_back(home, operation, journal)
            if reason:
                outcome.kept.append((operation.source, reason))
            else:
                outcome.restored.append(operation)
        journal.write({"event": "undone", "restored": len(outcome.restored), "removed": outcome.removed,
                       "kept": [[path, reason] for path, reason in plan.skipped + tuple(outcome.kept)]})
        return outcome
    finally:
        journal.close()


def _move_back(home: Path, operation: Operation, journal: Journal) -> str:
    """``operation`` runs from where the file is now (source) to where it was (destination)."""
    now, back = PurePosixPath(operation.source), PurePosixPath(operation.destination)
    intended = False
    try:
        with opened(home, now.parent) as from_dir, opened(home, back.parent) as to_dir:
            info = _stat(from_dir, now.name)
            if info is None:
                return "no longer where it was moved"
            if not stat.S_ISREG(info.st_mode) or identity(info) != (
                operation.device, operation.inode, operation.size, operation.mtime_ns
            ):
                return "changed since it was moved"
            if _stat(to_dir, back.name) is not None:
                return "its old name is taken"
            journal.write({"event": "undo-intent", "index": operation.index})
            intended = True
            try:
                move_noreplace(from_dir, now.name, to_dir, back.name)
            except OSError as error:
                journal.write({"event": "undo-failed", "index": operation.index, "why": why(error)})
                return why(error)
            after = _stat(to_dir, back.name)
            if after is None or (after.st_dev, after.st_ino) != (operation.device, operation.inode):
                stray = _put_back_stray(to_dir, back, from_dir, now.name, after)
                journal.write({"event": "undo-failed", "index": operation.index, "why": "changed while it was moved",
                               **stray})
                return f"changed while it was moved, and a file stayed at {back}" if stray else \
                    "changed while it was moved"
            _sync(to_dir, from_dir)
            journal.write({"event": "undo-done", "index": operation.index, "device": after.st_dev,
                           "inode": after.st_ino})
            return ""
    except OSError as error:
        if intended:
            reverse = Operation(operation.kind, now.as_posix(), back.as_posix(), operation.device, operation.inode)
            state, _found = _where(home, reverse)
            journal.write({"event": "recovered", "phase": "undo", "index": operation.index, "state": state})
        return f"could not be reached safely: {why(error)}"


def _remove_folder(home: Path, operation: Operation, journal: Journal) -> str:
    """Remove the folder the batch made, only while it is that folder and empty."""
    require("file_write", "filejournal._remove_folder")
    folder = PurePosixPath(operation.source)
    try:
        with opened(home, folder.parent) as parent:
            info = _stat(parent, folder.name)
            if info is None:
                return "it is gone"
            if not stat.S_ISDIR(info.st_mode) or (info.st_dev, info.st_ino) != (operation.device, operation.inode):
                return "it is not the folder made"
            journal.write({"event": "undo-intent", "index": operation.index})
            try:
                os.rmdir(folder.name, dir_fd=parent)
            except OSError as error:
                journal.write({"event": "undo-failed", "index": operation.index, "why": why(error)})
                return why(error)
            _sync(parent)
            journal.write({"event": "undo-done", "index": operation.index})
            return ""
    except OSError as error:
        return f"could not be reached safely: {why(error)}"


def verified(batch: Batch, indexes: list[int]) -> tuple[int, int]:
    """Of the operations given, how many are at their new place now with their old name gone; and how many given."""
    home = Path(batch.plan.home)
    good = 0
    for index in indexes:
        operation = batch.plan.operations[index]
        if index not in batch.done:
            continue
        state, found = _where(home, operation, batch.done[index])
        if state != "done" or found != batch.done[index]:
            continue
        if operation.kind in {"move", "rename"}:
            try:
                old = lookup(home, PurePosixPath(operation.source))
                if (old.st_dev, old.st_ino) == found:
                    continue
            except OSError:
                pass
        good += 1
    return good, len(indexes)


def verified_back(batch: Batch, operations: list[Operation]) -> tuple[int, int]:
    """Of the files an undo put back, how many are at their old name again with the moved name gone."""
    home = Path(batch.plan.home)
    good = 0
    for operation in operations:
        state, _found = _where(home, operation)
        if state == "done":
            good += 1
    return good, len(operations)
