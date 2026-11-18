"""The files of a project's working tree, read with caps and without following a symlink anywhere.

Inside a git work tree the list is ``git ls-files --cached --others --exclude-standard`` (tracked files and untracked
ones that are not ignored, as a commit of the tree would hold them); elsewhere it is a walk that skips version-control,
virtual-environment, dependency, cache and build folders and every hidden folder. Either way a path is read only when
``lstat`` says it is a regular file (a symlink is skipped, never followed), it has no ``..`` part, it lies under
``SKIP_DIRS``-free folders, and it is at most ``Limits.file_bytes``; the scan stops at ``Limits.files`` files or
``Limits.total_bytes`` bytes and says so.
"""

from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from voice_os.studio import gitcmd

SKIP_DIRS = frozenset({
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".mypy_cache",
    ".pytest_cache", ".ruff_cache", ".tox", ".nox", ".idea", ".next", ".nuxt", "site-packages", "target",
    "coverage", ".coverage", ".cache", ".eggs", ".gradle", ".terraform",
})


@dataclass(frozen=True)
class Limits:
    file_bytes: int = 1024 * 1024
    files: int = 20_000
    total_bytes: int = 96 * 1024 * 1024


DEFAULT_LIMITS = Limits()


@dataclass
class Scan:
    """Files read (relative '/'-separated path → bytes) and what was left out, by reason."""

    files: dict[str, bytes] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)
    truncated: bool = False

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1


def blob_id(data: bytes) -> str:
    """git's object id for a blob with this content (SHA-1 of ``blob <size>\\0<data>``)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def skipped_path(path: str) -> bool:
    """A relative path inside a folder the studio never reads (or with a ``..`` part)."""
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return True
    for part in parts[:-1]:
        if part in SKIP_DIRS or part.endswith(".egg-info") or (part.startswith(".") and part != ".github"):
            return True
    return False


def listed(root: Path, limits: Limits = DEFAULT_LIMITS) -> list[str]:
    """The relative paths of the files the working tree at ``root`` holds, sorted."""
    if gitcmd.toplevel(root) is not None:
        try:
            raw = gitcmd.run(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        except gitcmd.GitError:
            raw = b""
        names = sorted({name.decode("utf-8", "surrogateescape") for name in raw.split(b"\0") if name})
        if names:
            return [name for name in names if not skipped_path(name)]
    found: list[str] = []
    for folder, folders, files in os.walk(root, followlinks=False):
        here = Path(folder).relative_to(root).as_posix()
        folders[:] = sorted(name for name in folders if not skipped_path(f"{name}/x"))
        for name in sorted(files):
            found.append(name if here == "." else f"{here}/{name}")
            if len(found) > limits.files * 2:
                return found
    return found


def read_tree(root: Path, limits: Limits = DEFAULT_LIMITS) -> Scan:
    """Read the working tree at ``root`` within ``limits``."""
    scan = Scan()
    total = 0
    base = root.resolve()
    for name in listed(root, limits):
        if len(scan.files) >= limits.files:
            scan.truncated = True
            scan.skip("over the file count")
            break
        path = root / name
        try:
            info = os.lstat(path)
        except OSError:
            scan.skip("unreadable")
            continue
        if stat.S_ISLNK(info.st_mode):
            scan.skip("symlink")
            continue
        if not stat.S_ISREG(info.st_mode):
            scan.skip("not a regular file")
            continue
        if info.st_size > limits.file_bytes:
            scan.skip("over the size limit")
            continue
        if total + info.st_size > limits.total_bytes:
            scan.truncated = True
            scan.skip("over the total size")
            break
        if not _inside(base, path):
            scan.skip("outside the project")
            continue
        try:
            data = _read_regular(path, limits.file_bytes)
        except OSError:
            scan.skip("unreadable")
            continue
        total += len(data)
        scan.files[name] = data
    return scan


def _inside(base: Path, path: Path) -> bool:
    """Whether ``path``'s parent folder resolves inside ``base`` (a symlinked folder on the way would lead out)."""
    try:
        return path.parent.resolve().is_relative_to(base)
    except OSError:
        return False


def _read_regular(path: Path, most: int) -> bytes:
    """The file's bytes, opened with O_NOFOLLOW so a symlink swapped in after lstat is refused."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0))
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OSError("not a regular file")
        chunks: list[bytes] = []
        size = 0
        while size <= most:
            chunk = os.read(descriptor, 1 << 16)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        if size > most:
            raise OSError("grew over the size limit")
        return b"".join(chunks)
    finally:
        os.close(descriptor)
