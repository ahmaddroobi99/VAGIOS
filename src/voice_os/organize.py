"""Put a download where it belongs: "move my newest download to my documents folder", and "move it back".

Tier 2: the step waits for "approve", and the approval names the file. When
the command is planned, "newest" is replaced by that file's name, so the
grant covers exactly that file and a download that arrives in the meantime
is not the one moved. Only finished, visible, regular files directly in
~/Downloads move, and only into one of your home folders (voice_os.folders).
A file Firefox is still downloading (an empty
file at the final name beside name.part) is not finished. A file is never
replaced and no name is ever removed: the move is one renameat2 with
RENAME_NOREPLACE between folder descriptors reached with O_NOFOLLOW
(voice_os.filejournal.move_noreplace), after checking just before it that the
file at the old name is still the one stat'ed (device, inode, size,
modification time); on another disk nothing moves. When the file found at
the new name afterwards is not that one (another program saved over the old
name in the instant before), it gets its old name back and nothing is said
to be moved. Verified by the same file (device and inode) at the new place
and nothing left at the old one. "move it back" undoes the last move the
same way, after checking that the file there is still the one moved.
"""

from __future__ import annotations

import errno
import os
import stat
from pathlib import Path
from typing import Any

from voice_os import filejournal
from voice_os.fileplan import identity, opened, relative_to_home
from voice_os.folders import FOLDERS
from voice_os.homefiles import PARTIAL, arriving_beside, recent_downloads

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


# _move_file's reason when a different file was moved and its old name was taken again before it could go back.
STRAY = "stray"


def _stray(name: str, now_in: str, newer_in: str) -> str:
    """What is said when a different file was moved and could not be given its name back: where each file is."""
    return (f"{name} changed just before the move: another program had saved a different file under that name, and I "
            f"could not give it its name back, so that file is now {name} in {now_in}, and the {name} in {newer_in} "
            "is newer still. Nothing was deleted.")


def _move_file(home: Path, source: Path, target: Path, wanted: tuple[int, int, int, int] | None = None) -> str:
    """Give the file at ``source`` the name ``target`` (both inside home) in one step, never over an existing file and
    never removing a name; "" when done, else why not. ``wanted``: the identity (voice_os.fileplan.identity) the file
    must have just before the move; by default the one it has when this is called."""
    old, new = relative_to_home(home, source), relative_to_home(home, target)
    if old is None or new is None:
        return "it is not in your home folders"
    try:
        with opened(home, old.parent) as from_dir, opened(home, new.parent) as to_dir:
            info = os.stat(old.name, dir_fd=from_dir, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or (wanted is not None and identity(info) != wanted):
                return "changed"
            try:
                filejournal.move_noreplace(from_dir, old.name, to_dir, new.name)
            except FileExistsError:
                return "exists"
            after = os.stat(new.name, dir_fd=to_dir, follow_symlinks=False)
            if (after.st_dev, after.st_ino) != (info.st_dev, info.st_ino):
                # Saved over the old name in the instant before the move: that file gets its old name back.
                try:
                    filejournal.move_noreplace(to_dir, new.name, from_dir, old.name)
                except OSError:
                    # Its old name is taken again: that file stays at the new name (STRAY, said by the caller).
                    return STRAY
                return "changed"
    except OSError as error:
        if error.errno == errno.EEXIST:
            return "exists"
        return "other disk" if error.errno == errno.EXDEV else filejournal.why(error)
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
    try:
        names = set(os.listdir(source.parent))
    except OSError:
        return "I could not read your downloads folder, so I moved nothing."
    if arriving_beside(names, name):
        return f"{name} is still downloading, so I moved nothing."
    if not target_folder.is_dir() or target_folder.is_symlink():
        return f"You have no {to} folder."
    target = target_folder / name
    before = source.stat(follow_symlinks=False)
    ctx.cancel.check()
    problem = _move_file(home, source, target, identity(before))
    if problem == "exists":
        return f"There is already a file called {name} in your {to} folder, so I moved nothing."
    if problem == "changed":
        return f"{name} changed just before the move, so I moved nothing."
    if problem == STRAY:
        return _stray(name, f"your {to} folder", "your downloads folder")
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
    problem = _move_file(_home(ctx), Path(new), Path(old), identity(there))
    if problem == "exists":
        return f"A new {name} is in your downloads folder, so I did not move the old one back."
    if problem == "changed":
        return f"The {name} there changed just before the move, so I moved nothing."
    if problem == STRAY:
        return _stray(name, "your downloads folder", f"{Path(new).parent.name}")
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
