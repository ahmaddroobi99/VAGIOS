"""Read-only questions about your own files: "what did I download", "where is the file resume dot pdf".

Only the folders voice_os.folders names (Desktop, Documents, Downloads,
Pictures, Music, Videos), never a hidden file or folder, never a symbolic
link, and a search stops after SCAN_LIMIT entries, SCAN_DEPTH folders deep
or SCAN_SECONDS, saying so. Secret-looking names are said as "a private
file" and are never searched for. Nothing is opened, read, moved or
deleted; file names are spoken and not logged (the runtime keeps only how
long the answer was). "open that folder" afterwards opens the folder of
the one file found (voice_os.folders).
"""

from __future__ import annotations

import os
import time
from collections import deque
from pathlib import Path
from typing import Any

from voice_os.files import is_secret
from voice_os.folders import FOLDERS
from voice_os.patches import spoken_files

# This home (2026-10-31): 50,000–100,000 entries, 13 folders deep, 0.1 s warm; the limits leave room.
SCAN_LIMIT = 200_000
SCAN_DEPTH = 16
SCAN_SECONDS = 4.0
SHOWN = 3
# Browsers write these while a download is still arriving (Firefox .part, Chrome .crdownload).
PARTIAL = frozenset({".part", ".crdownload", ".partial", ".download"})
_PRUNE = frozenset({"node_modules", "__pycache__", "site-packages"})


def ago(seconds: float) -> str:
    if seconds < 60:
        return "just now"
    for size, name in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            count = int(seconds // size)
            if name == "day" and count == 1:
                return "yesterday"
            return f"{count} {name}{'s' if count != 1 else ''} ago"
    return "just now"


def _spoken_name(path: Path) -> str:
    return "a private file" if is_secret(path) else path.name


def arriving_beside(names: set[str], name: str) -> bool:
    """Whether ``name`` is a download still arriving: a browser's partial file itself, or the file at the final name
    that Firefox keeps (empty) beside name.part until the download ends. ``names``: every name in the folder."""
    return Path(name).suffix.lower() in PARTIAL or any(name + suffix in names for suffix in PARTIAL)


def recent_downloads(folder: Path) -> tuple[list[tuple[Path, float]], int]:
    """Finished downloads, newest first, with their change times; and how many are still arriving."""
    done: list[tuple[Path, float]] = []
    arriving = 0
    with os.scandir(folder) as scanned:
        entries = [entry for entry in scanned if not entry.name.startswith(".")]
    names = {entry.name for entry in entries}
    for entry in entries:
        if not entry.is_file(follow_symlinks=False):
            continue
        if Path(entry.name).suffix.lower() in PARTIAL:
            arriving += 1
            continue
        if arriving_beside(names, entry.name):
            # Counted once, by its partial file.
            continue
        try:
            done.append((Path(entry.path), entry.stat(follow_symlinks=False).st_mtime))
        except OSError:
            continue
    done.sort(key=lambda item: item[1], reverse=True)
    return done, arriving


def downloads_line(done: list[tuple[Path, float]], arriving: int, now: float) -> str:
    if not done:
        said = "There are no finished downloads in your downloads folder."
    else:
        shown = "; ".join(f"{_spoken_name(path)}, {ago(now - changed)}" for path, changed in done[:SHOWN])
        more = len(done) - SHOWN
        said = (f"Your newest download is {shown}." if len(done) == 1
                else f"Your newest downloads: {shown}{f'; and {more} more' if more > 0 else ''}.")
    if arriving:
        said += (" One download is still arriving." if arriving == 1
                 else f" {arriving} downloads are still arriving.")
    return said


def run_recent_downloads(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("downloads", None)
    folder = (getattr(ctx, "home", None) or Path.home()) / FOLDERS["downloads"]
    if not folder.is_dir():
        return "You have no downloads folder."
    ctx.cancel.check()
    try:
        done, arriving = recent_downloads(folder)
    except OSError:
        return "I could not read your downloads folder."
    ctx.notes["downloads"] = len(done)
    return downloads_line(done, arriving, time.time())


def verify_recent_downloads(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    count = ctx.notes.get("downloads")
    return isinstance(count, int), f"downloads folder listed; {count} finished files"


def find_in_home(home: Path, names: list[str], cancel: Any) -> tuple[list[Path], bool]:
    """Files in your home folders whose name is one of these (any letter case); and whether the search was cut short.

    Breadth first, so a stop at the limits has looked at the shallow folders, where people keep files, first.
    """
    wanted = {name.lower() for name in names}
    found: list[Path] = []
    seen = 0
    short = False
    end = time.monotonic() + SCAN_SECONDS
    queue = deque((home / folder, 0) for folder in FOLDERS.values() if folder)
    while queue:
        folder, depth = queue.popleft()
        cancel.check()
        if seen >= SCAN_LIMIT or time.monotonic() > end:
            return found, True
        try:
            with os.scandir(folder) as listing:
                entries = list(listing)
        except OSError:
            continue
        for entry in entries:
            seen += 1
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if entry.name in _PRUNE:
                        continue
                    if depth + 1 >= SCAN_DEPTH:
                        short = True
                    else:
                        queue.append((Path(entry.path), depth + 1))
                elif entry.is_file(follow_symlinks=False) and entry.name.lower() in wanted:
                    found.append(Path(entry.path))
            except OSError:
                continue
    return found, short


def _where(home: Path, path: Path) -> str:
    return path.parent.relative_to(home).as_posix()


def run_find_home_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("found_files", None)
    ctx.notes.pop("found_folder", None)
    candidates = spoken_files(arguments["file"])
    name = candidates[0]
    if not name or "/" in name:
        return "Say just the file name."
    if any(is_secret(Path(candidate)) for candidate in candidates):
        return "I do not look for secret files."
    home = getattr(ctx, "home", None) or Path.home()
    found, short = find_in_home(home, candidates, ctx.cancel)
    found.sort(key=lambda path: (len(path.parts), path.as_posix()))
    ctx.notes["found_files"] = len(found)
    limits = " I stopped before looking everywhere, so there may be more." if short else ""
    if not found:
        return f"I cannot find {name} in your home folders.{limits}"
    if len(found) == 1:
        path = found[0]
        try:
            changed = ago(time.time() - path.stat().st_mtime)
        except OSError:
            changed = ""
        ctx.notes["found_folder"] = str(path.parent)
        when = f", changed {changed}" if changed else ""
        return f"{path.name} is in {_where(home, path)}{when}. Say open that folder to see it.{limits}"
    places = ", ".join(f"in {_where(home, path)}" for path in found[:SHOWN])
    more = f", and {len(found) - SHOWN} more" if len(found) > SHOWN else ""
    return f"There are {len(found)} files called {found[0].name}: {places}{more}.{limits}"


def verify_find_home_file(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    count = ctx.notes.get("found_files")
    return isinstance(count, int), f"home folders searched; {count} matches"
