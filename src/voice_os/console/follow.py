"""A text file read from its end and followed as it grows, as ``tail -n N -F`` does (GNU coreutils tail, follow by name).

A position in the file is a Cursor: the file's inode and a byte offset just after a complete line. ``tail`` reads the
last lines backwards in blocks and gives the cursor after them; a Follower started from that cursor gives every line
written after it, so a page that loads the history and then the stream misses nothing between the two.

Each poll stats the file by name:

- a different inode means the file was replaced (rotated, as voice_os.memwatch rotates memory.log to memory.log.1): the
  new file is read from its start and the batch says ``rotated``;
- a size below the cursor means the file was cut short (truncated): it is read again from its start and the batch says
  ``truncated``;
- no file means nothing yet (``missing`` once, when a file that was there is gone).

Only complete lines are given; a line still being written waits for its newline. A line longer than MAX_LINE is skipped
whole, and a line of only NUL bytes (what a crash during an append can leave) is dropped. The file is only read.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BLOCK = 64 * 1024
MAX_LINE = 1024 * 1024
# What one poll reads at most; the rest comes with the next poll.
MAX_READ = 4 * 1024 * 1024


@dataclass(frozen=True)
class Cursor:
    """A place in a file: its inode (0 when there was no file) and the byte offset after a complete line."""

    inode: int
    offset: int

    def text(self) -> str:
        return f"{self.inode}:{self.offset}"

    @classmethod
    def parse(cls, text: str) -> Cursor | None:
        """The cursor ``text()`` wrote, or None for anything else."""
        inode, _, offset = text.partition(":")
        if not (inode.isdigit() and offset.isdigit()) or len(text) > 48:
            return None
        return cls(int(inode), int(offset))


@dataclass(frozen=True)
class Batch:
    """New complete lines, the cursor after them, and why reading started again ("", rotated, truncated, missing)."""

    lines: list[str]
    cursor: Cursor
    reset: str = ""


def _clean(raw: bytes) -> str | None:
    text = raw.decode("utf-8", errors="replace").strip("\r\n\t \x00")
    return text or None


def tail(path: Path, count: int) -> tuple[list[str], Cursor]:
    """The last ``count`` complete lines of the file (oldest first) and the cursor after them.

    Read backwards in BLOCK-sized pieces until enough newlines are seen, so a long file is not read whole. A last line
    with no newline yet is left out (the cursor stays before it, so a Follower gives it once it is complete)."""
    try:
        handle = open(path, "rb")
    except OSError:
        return [], Cursor(0, 0)
    with handle:
        status = os.fstat(handle.fileno())
        if count <= 0:
            return [], Cursor(status.st_ino, status.st_size)
        data = b""
        position = status.st_size
        # count lines need count + 1 newlines: each line's own and the one before the first.
        while position > 0 and data.count(b"\n") <= count:
            step = min(BLOCK, position)
            position -= step
            handle.seek(position)
            data = handle.read(step) + data
        cut = data.rfind(b"\n")
        if cut < 0:
            # No complete line yet: the cursor stays where the first line will start.
            return [], Cursor(status.st_ino, position)
        pieces = data[:cut].split(b"\n")
        if position > 0:
            # Read from the middle of a line: that part is not a line.
            pieces = pieces[1:]
        lines = [text for text in (_clean(piece) for piece in pieces if len(piece) <= MAX_LINE) if text is not None]
        return lines[-count:], Cursor(status.st_ino, position + cut + 1)


@dataclass
class Follower:
    """Lines added to the file at ``path`` after ``cursor`` (the end of the file when no cursor is given)."""

    path: Path
    cursor: Cursor | None = None
    _inode: int = field(init=False, default=0)
    _offset: int = field(init=False, default=0)
    _buffer: bytes = field(init=False, default=b"")
    _skipping: bool = field(init=False, default=False)
    _seen: bool = field(init=False, default=False)

    def __post_init__(self) -> None:
        if self.cursor is not None:
            self._inode, self._offset = self.cursor.inode, self.cursor.offset
            self._seen = self.cursor.inode != 0
            return
        try:
            status = os.stat(self.path)
        except OSError:
            return
        self._inode, self._offset, self._seen = status.st_ino, status.st_size, True

    def position(self) -> Cursor:
        """The cursor after the last complete line given."""
        return Cursor(self._inode, self._offset - len(self._buffer))

    def poll(self) -> Batch:
        reset = ""
        try:
            status = os.stat(self.path)
        except OSError:
            if self._seen:
                self._seen = False
                self._inode, self._offset, self._buffer, self._skipping = 0, 0, b"", False
                return Batch([], self.position(), "missing")
            return Batch([], self.position())
        if status.st_ino != self._inode:
            # Replaced (or made for the first time): the new file from its start.
            reset = "rotated" if self._inode else ""
            self._inode, self._offset, self._buffer, self._skipping = status.st_ino, 0, b"", False
        elif status.st_size < self._offset:
            reset = "truncated"
            self._offset, self._buffer, self._skipping = 0, b"", False
        self._seen = True
        if status.st_size <= self._offset:
            return Batch([], self.position(), reset)
        try:
            with open(self.path, "rb") as handle:
                if os.fstat(handle.fileno()).st_ino != self._inode:
                    # Replaced between the stat and the open: the next poll starts on the new file.
                    return Batch([], self.position(), reset)
                handle.seek(self._offset)
                chunk = handle.read(min(status.st_size - self._offset, MAX_READ))
        except OSError:
            return Batch([], self.position(), reset)
        self._offset += len(chunk)
        lines: list[str] = []
        data = self._buffer + chunk
        pieces = data.split(b"\n")
        self._buffer = pieces.pop()
        for piece in pieces:
            if self._skipping:
                # The rest of a line that was too long.
                self._skipping = False
                continue
            if len(piece) > MAX_LINE:
                continue
            text = _clean(piece)
            if text is not None:
                lines.append(text)
        if len(self._buffer) > MAX_LINE:
            self._buffer, self._skipping = b"", True
        return Batch(lines, self.position(), reset)
