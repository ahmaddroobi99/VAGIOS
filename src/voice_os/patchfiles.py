"""Bounded file snapshots and directory-relative replacement for approved patches.

Directory file descriptors and O_NOFOLLOW prevent a substituted symlink from
redirecting a write. Identity and byte checks detect stale proposals. They do
not provide a compare-and-swap guarantee against an unrelated concurrent writer.
"""

from __future__ import annotations

import os
import stat
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from voice_os.cancel import CancelToken
from voice_os.files import SKIP_DIRS
from voice_os.authgate import require

MAX_BYTES = 12_000
Identity = tuple[int, int]


class FileChanged(ValueError):
    """The approved target cannot safely be read or replaced."""


@dataclass(frozen=True)
class Snapshot:
    root: Path
    relative: Path
    directories: tuple[Identity, ...]
    identity: Identity
    contents: bytes
    mode: int
    change_time_ns: int


def _identity(info: os.stat_result) -> Identity:
    return info.st_dev, info.st_ino


@contextmanager
def _parent(root: Path, relative: Path) -> Iterator[tuple[int, tuple[Identity, ...]]]:
    if relative.is_absolute() or not relative.parts or any(
        part in {"..", "."} or part in SKIP_DIRS for part in relative.parts
    ):
        raise FileChanged("The target is not an allowed project file.")
    opened: list[int] = []
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        opened.append(os.open(root, flags))
        for part in relative.parts[:-1]:
            opened.append(os.open(part, flags, dir_fd=opened[-1]))
        yield opened[-1], tuple(_identity(os.fstat(fd)) for fd in opened)
    finally:
        for fd in reversed(opened):
            os.close(fd)


def _read(parent: int, name: str) -> tuple[bytes, os.stat_result]:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_mode & (stat.S_ISUID | stat.S_ISGID):
            raise FileChanged("The target is not an ordinary source file.")
        if before.st_size > MAX_BYTES:
            raise FileChanged("The target is too large for a safe patch.")
        data = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
    if len(data) > MAX_BYTES or (before.st_mtime_ns, before.st_ctime_ns, before.st_size) != (
        after.st_mtime_ns, after.st_ctime_ns, after.st_size
    ):
        raise FileChanged("The target changed while it was read.")
    return data, after


def capture(root: Path, path: Path) -> Snapshot:
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise FileChanged("The target is outside the approved project.") from exc
    with _parent(root, relative) as (parent, directories):
        data, info = _read(parent, relative.name)
    return Snapshot(root, relative, directories, _identity(info), data, stat.S_IMODE(info.st_mode), info.st_ctime_ns)


def _check_file(snapshot: Snapshot, parent: int) -> None:
    data, info = _read(parent, snapshot.relative.name)
    if (data, _identity(info), stat.S_IMODE(info.st_mode), info.st_ctime_ns) != (
        snapshot.contents, snapshot.identity, snapshot.mode, snapshot.change_time_ns
    ):
        raise FileChanged("The target changed since it was captured.")


def check(snapshot: Snapshot) -> None:
    with _parent(snapshot.root, snapshot.relative) as (parent, directories):
        if directories != snapshot.directories:
            raise FileChanged("The project or target directory changed.")
        _check_file(snapshot, parent)


def replace(snapshot: Snapshot, data: bytes, cancel: CancelToken) -> Snapshot:
    """Replace only the captured file, returning its new identity for safe undo."""
    require("file_write", "patchfiles.replace")
    if len(data) > MAX_BYTES:
        raise FileChanged("The proposed file is too large for a safe patch.")
    cancel.check()
    with _parent(snapshot.root, snapshot.relative) as (parent, directories):
        if directories != snapshot.directories:
            raise FileChanged("The project or target directory changed.")
        _check_file(snapshot, parent)
        temporary = f".voice-os-{uuid.uuid4().hex}"
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        replaced = False
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fchmod(stream.fileno(), snapshot.mode)
                cancel.check()
                # Reopen the public path: a renamed parent/root must not leave a
                # valid-looking detached descriptor authorizing the replacement.
                check(snapshot)
                _check_file(snapshot, parent)
                cancel.check()
                os.replace(temporary, snapshot.relative.name, src_dir_fd=parent, dst_dir_fd=parent)
                replaced = True
                # Rename changes ctime. Keep the descriptor open so loss of
                # directory access cannot hide a completed write or its identity.
                info = os.fstat(stream.fileno())
            return Snapshot(snapshot.root, snapshot.relative, directories, _identity(info), data,
                            snapshot.mode, info.st_ctime_ns)
        finally:
            if not replaced:
                try:
                    os.unlink(temporary, dir_fd=parent)
                except OSError:
                    # Preserve the original cancellation/failure if permissions
                    # also prevent removal of our uncommitted temporary file.
                    pass


def capture_absent(root: Path, path: Path) -> Snapshot:
    """A snapshot of a file that does not exist yet, for a proposal that creates it."""
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise FileChanged("The target is outside the approved project.") from exc
    with _parent(root, relative) as (parent, directories):
        try:
            os.lstat(relative.name, dir_fd=parent)
        except FileNotFoundError:
            return Snapshot(root, relative, directories, (0, 0), b"", 0o644, 0)
    raise FileChanged("The new file already exists.")


def absent(snapshot: Snapshot) -> None:
    """Raise unless the folder is the one captured and the file still does not exist."""
    with _parent(snapshot.root, snapshot.relative) as (parent, directories):
        if directories != snapshot.directories:
            raise FileChanged("The project or target directory changed.")
        try:
            os.lstat(snapshot.relative.name, dir_fd=parent)
        except FileNotFoundError:
            return
    raise FileChanged("The new file already exists.")


def create(snapshot: Snapshot, data: bytes, cancel: CancelToken) -> Snapshot:
    """Create the captured absent file with ``data``; never replaces anything (O_EXCL, no links followed)."""
    require("file_write", "patchfiles.create")
    if len(data) > MAX_BYTES:
        raise FileChanged("The proposed file is too large for a safe patch.")
    cancel.check()
    with _parent(snapshot.root, snapshot.relative) as (parent, directories):
        if directories != snapshot.directories:
            raise FileChanged("The project or target directory changed.")
        cancel.check()
        fd = os.open(snapshot.relative.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     snapshot.mode, dir_fd=parent)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            info = os.fstat(stream.fileno())
        return Snapshot(snapshot.root, snapshot.relative, directories, _identity(info), data,
                        stat.S_IMODE(info.st_mode), info.st_ctime_ns)


def remove(snapshot: Snapshot, cancel: CancelToken) -> Snapshot:
    """Delete a file this change created, only while it is exactly as created; its absent snapshot."""
    require("file_write", "patchfiles.remove")
    cancel.check()
    with _parent(snapshot.root, snapshot.relative) as (parent, directories):
        if directories != snapshot.directories:
            raise FileChanged("The project or target directory changed.")
        _check_file(snapshot, parent)
        cancel.check()
        os.unlink(snapshot.relative.name, dir_fd=parent)
    return Snapshot(snapshot.root, snapshot.relative, directories, (0, 0), b"", snapshot.mode, 0)
