"""Open one of your own folders in the file manager: "open my downloads folder". Only the folders listed here.

The folder must exist in your home folder; Thunar opens it (it is on the
allowlist as "files"), and the step is verified by a Thunar window in
front whose title names the folder. Nothing in the folder is read,
moved or deleted by Voice OS.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from voice_os.dictation import plain_title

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
    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_open_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("folder", None)
    name = arguments["folder"]
    path = folder_path(name, getattr(ctx, "home", None))
    if path is None:
        return f"You have no {name} folder."
    ctx.cancel.check()
    process = (ctx.spawn or _spawn)(("thunar", str(path)))
    if process is not None:
        ctx.cancel.track(process)
    shown = _shown(ctx.desktop, path.name)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _shown(ctx.desktop, path.name)
    if not shown:
        return f"Your {name} folder did not open."
    ctx.desktop.activate(shown[-1])
    active = ctx.desktop.active_window()
    if active is None or active.id != shown[-1]:
        return f"Your {name} folder is open but did not take focus."
    ctx.notes["folder"] = path.name
    return f"Your {name} folder is open."


def verify_open_folder(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    name = str(ctx.notes.get("folder", ""))
    active = ctx.desktop.active_window()
    title = plain_title(str(getattr(active, "title", "") or ""))
    return bool(name) and title.split(" - ")[0].strip() == name and said.endswith(" is open."), f"active title {title!r}"
