"""Open one of your own folders in the file manager: "open my downloads folder". Only the folders listed here.

The folder must exist in your home folder; Thunar opens it (it is on the
allowlist as "files"), and the step is verified by a Thunar window in
front whose title names the folder. Nothing in the folder is read,
moved or deleted by Voice OS. "open that folder" (folder "found") opens the
folder of the one file the last "where is the file …" found
(voice_os.homefiles), still only inside your home folder and never a
hidden one.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from voice_os.dictation import plain_title
from voice_os.authgate import require

FOLDERS = {"home": "", "documents": "Documents", "downloads": "Downloads", "desktop": "Desktop",
           "pictures": "Pictures", "music": "Music", "videos": "Videos"}
OPEN_SECONDS = 10.0


def folder_path(name: str, home: Path | None = None) -> Path | None:
    if name not in FOLDERS:
        return None
    base = home or Path.home()
    path = base / FOLDERS[name] if FOLDERS[name] else base
    return path if path.is_dir() else None


def _shown(desktop: Any, name: str) -> list[int]:
    found = []
    for wid in desktop.windows_by_class("thunar"):
        try:
            if plain_title(str(desktop.title(wid) or "")).split(" - ")[0].strip() == name:
                found.append(wid)
        except Exception:
            continue
    return found


def _spawn(argv: tuple[str, ...]) -> Any:
    require("spawn", "folders._spawn")
    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def found_folder(ctx: Any) -> Path | None:
    """The folder of the file the last search found, while it is still a visible folder inside home."""
    raw = str(ctx.notes.get("found_folder", ""))
    if not raw:
        return None
    home = (getattr(ctx, "home", None) or Path.home()).resolve()
    try:
        path = Path(raw).resolve()
    except OSError:
        return None
    if not path.is_dir() or not path.is_relative_to(home) or path == home:
        return None
    if any(part.startswith(".") for part in path.relative_to(home).parts):
        return None
    return path


def run_open_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("folder", None)
    name = arguments["folder"]
    if name == "found":
        path = found_folder(ctx)
        if path is None:
            return "No file was found to show. Say where is the file, and its name."
        # The folder's name stays out of the audit log, as the file's did.
        name = "folder"
        opened = "The folder is open."
    else:
        path = folder_path(name, getattr(ctx, "home", None))
        if path is None:
            return f"You have no {name} folder."
        name = f"{name} folder"
        opened = f"Your {name} is open."
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the file manager (voice_os.cancel).
    (ctx.spawn or _spawn)(("thunar", str(path)))
    shown = _shown(ctx.desktop, path.name)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _shown(ctx.desktop, path.name)
    if not shown:
        return f"The {name} did not open."
    ctx.desktop.activate(shown[-1])
    active = ctx.desktop.active_window()
    if active is None or active.id != shown[-1]:
        return f"The {name} is open but did not take focus."
    ctx.notes["folder"] = path.name
    return opened


def verify_open_folder(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    name = str(ctx.notes.get("folder", ""))
    active = ctx.desktop.active_window()
    title = plain_title(str(getattr(active, "title", "") or ""))
    shown = bool(name) and title.split(" - ")[0].strip() == name and said.endswith(" is open.")
    if arguments.get("folder") == "found":
        return shown, "the found file's folder is in front" if shown else "the found file's folder is not in front"
    return shown, f"active title {title!r}"
