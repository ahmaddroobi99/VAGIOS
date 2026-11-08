"""Open a project file in VS Code, at a line when you say one: "open the file app dot py at line twelve".

Only files of an approved project, found by name the way code changes find
them (voice_os.patches.find_file, one match or a question), never a secret
file. `code -g <file>:<line>` opens it in the window that has the project
open, so no key is pressed in the editor. The step is verified by a VS Code
window in front whose title names the file.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.contextstore import OPENED_FILE
from voice_os.dictation import plain_title
from voice_os.files import is_secret
from voice_os.patches import find_file, spoken_files
from voice_os.projects import OPEN_SECONDS, _spawn_code, resolve


def _file_windows(desktop: Any, name: str) -> list[int]:
    found = []
    for wid in desktop.windows_by_class("code"):
        try:
            if plain_title(str(desktop.title(wid) or "")).split(" - ")[0].strip() == name:
                found.append(wid)
        except Exception:
            continue
    return found


def run_open_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("open_file", None)
    root, problem = resolve({"project": arguments["project"]}, ctx)
    if root is None:
        return problem
    path = None
    for candidate in spoken_files(arguments["file"]):
        path, problem = find_file(root.path, candidate)
        if path is not None or problem.startswith("There are several"):
            break
    if path is None:
        return problem
    relative = str(path.relative_to(root.path))
    if is_secret(path):
        return f"{relative} looks like a secret file, so I will not open it."
    line = arguments["line"]
    target = f"{path}:{line}" if line != "0" else str(path)
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the editor (voice_os.cancel).
    (ctx.spawn or _spawn_code)(("code", "-g", target))
    shown = _file_windows(ctx.desktop, path.name)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _file_windows(ctx.desktop, path.name)
    if not shown:
        return f"{relative} did not open in VS Code."
    ctx.desktop.activate(shown[-1])
    active = ctx.desktop.active_window()
    if active is None or active.id != shown[-1]:
        return f"{relative} is open in VS Code but did not take focus."
    ctx.notes["project"] = root.name
    ctx.notes["open_file"] = path.name
    # The file last opened, for "open it again" (voice_os.contextstore).
    ctx.notes[OPENED_FILE] = str(path)
    where = f" at line {line}" if line != "0" else ""
    return f"{relative} is open in VS Code{where}."


def verify_open_file(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    name = str(ctx.notes.get("open_file", ""))
    active = ctx.desktop.active_window()
    title = plain_title(str(getattr(active, "title", "") or ""))
    shown = bool(name) and title.split(" - ")[0].strip() == name
    return shown and " is open in VS Code" in said, f"active title {title!r}" if title else said
