"""Open a project file in VS Code, at a line when you say one: "open the file app dot py at line twelve".

Only files of an approved project, found by name the way code changes find
them (voice_os.patches.find_file, one match or a question), never a secret
file. `code -g <file>:<line>` opens it in the window that has the project
open, so no key is pressed in the editor. Evidence requires a new or changed
VS Code window whose title identifies both the file and requested workspace.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.contextstore import OPENED_FILE
from voice_os.dictation import plain_title
from voice_os.files import is_secret
from voice_os.patches import find_file, spoken_files
from voice_os.projects import OPEN_SECONDS, _spawn_code, code_folders, resolve


@dataclass(frozen=True)
class OpenedFile:
    arguments: tuple[tuple[str, str], ...]
    path: Path
    root: Path
    window_id: int
    title: str


def _window_titles(desktop: Any) -> dict[int, str | None]:
    found: dict[int, str | None] = {}
    for wid in desktop.windows_by_class("code"):
        try:
            found[wid] = plain_title(str(desktop.title(wid) or ""))
        except Exception:
            # An unreadable existing window is never mistaken for a newly opened one.
            found[wid] = None
    return found


def _matches_file(title: str, path: Path, root: Path) -> bool:
    # The workspace follows the editor; later parts can be a named VS Code profile.
    folders = code_folders(title)
    return title.split(" - ")[0].strip() == path.name and folders[-1:] == [root.name]


def _file_windows(desktop: Any, path: Path, root: Path, before: dict[int, str | None]) -> dict[int, str]:
    """Task 5's title evidence: exact filename/workspace, changed since before launch."""
    return {
        wid: title for wid, title in _window_titles(desktop).items()
        if title is not None and _matches_file(title, path, root)
        and (wid not in before or (before[wid] is not None and before[wid] != title))
    }


def run_open_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("open_file", None)
    root, problem = resolve({"project": arguments["project"]}, ctx)
    if root is None:
        return problem
    if any(other.path != root.path and other.path.name == root.path.name for other in ctx.files.roots):
        return f"Several approved projects share the workspace name {root.path.name}; I cannot identify its window."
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
    before = _window_titles(ctx.desktop)
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the editor (voice_os.cancel).
    (ctx.spawn or _spawn_code)(("code", "-g", target))
    ctx.cancel.check()
    shown = _file_windows(ctx.desktop, path, root.path, before)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _file_windows(ctx.desktop, path, root.path, before)
    if not shown:
        return f"I could not confirm that {relative} opened in the {root.path.name} VS Code workspace."
    if len(shown) > 1:
        return f"There are several matching VS Code windows for {relative}; I cannot confirm which opened it."
    wid, title = next(iter(shown.items()))
    ctx.cancel.check()
    ctx.desktop.activate(wid)
    active = ctx.desktop.active_window()
    if active is None or active.id != wid:
        return f"{relative} is open in VS Code but did not take focus."
    if plain_title(str(active.title or "")) != title:
        return f"The VS Code window changed before I could confirm {relative}."
    ctx.notes["project"] = root.name
    ctx.notes["open_file"] = OpenedFile(tuple(sorted(arguments.items())), path, root.path, wid, title)
    # The file last opened, for "open it again" (voice_os.contextstore).
    ctx.notes[OPENED_FILE] = str(path)
    where = f" at line {line}" if line != "0" else ""
    return f"{relative} is open in VS Code{where}."


def verify_open_file(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    opened = ctx.notes.get("open_file")
    active = ctx.desktop.active_window()
    title = plain_title(str(getattr(active, "title", "") or ""))
    shown = (
        isinstance(opened, OpenedFile) and opened.arguments == tuple(sorted(arguments.items()))
        and active is not None and active.id == opened.window_id and title == opened.title
        and active.id in ctx.desktop.windows_by_class("code")
        and _matches_file(title, opened.path, opened.root)
    )
    return shown and " is open in VS Code" in said, f"active title {title!r}" if title else said
