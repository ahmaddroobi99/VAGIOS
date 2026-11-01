"""Put a download where it belongs: "move my newest download to my documents folder", and "move it back".

Tier 2: the step waits for "approve", and the approval names the file. When
the command is planned, "newest" is replaced by that file's name, so the
grant covers exactly that file and a download that arrives in the meantime
is not the one moved. Only finished, visible, regular files directly in
~/Downloads move, and only into one of your home folders (voice_os.folders).
A file is never replaced: the move is a hard link at the new place, which
fails if a file of that name exists, then the removal of the old name; on
another disk nothing moves. Verified by the same file (device and inode)
at the new place and nothing left at the old one. "move it back" undoes the
last move the same way, after checking that the file there is still the
one moved.
"""

from __future__ import annotations

import errno
import os
from pathlib import Path
from typing import Any

from voice_os.folders import FOLDERS
from voice_os.homefiles import PARTIAL, recent_downloads

DESTINATIONS = frozenset(name for name in FOLDERS if name not in {"home", "downloads"})


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def newest_download(home: Path) -> str:
    """The newest finished download's name, or "" when there is none."""
    folder = home / FOLDERS["downloads"]
    if not folder.is_dir():
        return ""
    try:
        done, _arriving = recent_downloads(folder)
    except OSError:
        return ""
    return done[0][0].name if done else ""


def plain_name(name: str) -> bool:
    return (0 < len(name) <= 255 and "/" not in name and "\0" not in name and not name.startswith(".")
            and Path(name).suffix.lower() not in PARTIAL)


def _relink(source: Path, target: Path) -> str:
    """Move by hard link then unlink, never over an existing file; "" when done, else why not."""
    try:
        os.link(source, target, follow_symlinks=False)
    except FileExistsError:
        return "exists"
    except OSError as error:
        return "other disk" if error.errno == errno.EXDEV else (error.strerror or "error")
    try:
        os.unlink(source)
    except OSError as error:
        # The file is at both places; take the new name away again so nothing changed.
        os.unlink(target)
        return error.strerror or "error"
    return ""


def run_move_download(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("moved", None)
    name, to = arguments["file"], arguments["to"]
    home = _home(ctx)
    if not plain_name(name) or to not in DESTINATIONS:
        return "I can only move a finished download into one of your home folders."
    source = home / FOLDERS["downloads"] / name
    target_folder = home / FOLDERS[to]
    if not source.is_file() or source.is_symlink():
        return f"{name} is no longer in your downloads folder, so I moved nothing."
    if not target_folder.is_dir() or target_folder.is_symlink():
        return f"You have no {to} folder."
    target = target_folder / name
    before = source.stat()
    ctx.cancel.check()
    problem = _relink(source, target)
    if problem == "exists":
        return f"There is already a file called {name} in your {to} folder, so I moved nothing."
    if problem == "other disk":
        return f"Your {to} folder is on another disk, so I moved nothing."
    if problem:
        return f"I could not move {name}: {problem}. Nothing changed."
    ctx.notes["moved"] = (str(source), str(target), before.st_dev, before.st_ino)
    return f"Moved {name} to your {to} folder."


def verify_move(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    moved = ctx.notes.get("moved")
    if not isinstance(moved, tuple):
        return False, "nothing moved"
    old, new, device, inode = moved
    try:
        there = os.stat(new, follow_symlinks=False)
    except OSError:
        return False, "not at the new place"
    same = (there.st_dev, there.st_ino) == (device, inode)
    gone = not os.path.lexists(old)
    return same and gone and said.startswith("Moved "), f"same file at the new place: {same}; old name gone: {gone}"


def run_move_back(_arguments: dict[str, str], ctx: Any) -> str:
    moved = ctx.notes.get("moved")
    ctx.notes.pop("moved_back", None)
    if not isinstance(moved, tuple):
        return "There is no move to undo."
    old, new, device, inode = moved
    name = Path(new).name
    try:
        there = os.stat(new, follow_symlinks=False)
    except OSError:
        return f"{name} is no longer where I moved it, so I moved nothing."
    if (there.st_dev, there.st_ino) != (device, inode):
        return f"The {name} there is not the file I moved, so I moved nothing."
    ctx.cancel.check()
    problem = _relink(Path(new), Path(old))
    if problem == "exists":
        return f"A new {name} is in your downloads folder, so I did not move the old one back."
    if problem:
        return f"I could not move {name} back: {problem}. Nothing changed."
    ctx.notes.pop("moved", None)
    ctx.notes["moved_back"] = (old, new, device, inode)
    return f"Moved {name} back to your downloads folder."


def verify_move_back(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    back = ctx.notes.get("moved_back")
    if not isinstance(back, tuple):
        return False, "nothing moved back"
    old, new, device, inode = back
    try:
        there = os.stat(old, follow_symlinks=False)
    except OSError:
        return False, "not back in downloads"
    same = (there.st_dev, there.st_ino) == (device, inode)
    gone = not os.path.lexists(new)
    return same and gone and said.startswith("Moved "), f"same file back: {same}; moved name gone: {gone}"
