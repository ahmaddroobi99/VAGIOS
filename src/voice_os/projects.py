"""Which approved project is meant, and opening one in VS Code.

"This project" is the folder in the VS Code window under Voice OS, else the
GitHub repository in the Firefox window under it, else the last project used
in this session, else the only approved project. Every project is one of
config/approved-roots.txt: a folder or repository on screen that is not listed
is named back, never read.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from voice_os.browse import repo_from_title
from voice_os.dictation import plain_title, window_in_use
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.stt import available_memory_bytes

CODE_SUFFIX = " - Visual Studio Code"
# "switch to vs code" this soon after a repository opened on GitHub brings that project's window.
RECENT_REPO_SECONDS = 300.0
# A new VS Code window took about 700 MiB on 2026-10-30 (2.2 GB free became 1.5 GB).
OPEN_FLOOR_MIB = 1200
OPEN_SECONDS = 30.0


@dataclass(frozen=True)
class Here:
    """The approved project in view (``root``) and what the screen showed (``seen``)."""

    root: str = ""
    seen: str = ""
    where: str = ""


def code_folders(title: str) -> list[str]:
    """Folder candidates in a VS Code title, nearest the app name first.

    "app.py - ClassroomOS - Visual Studio Code" gives ["ClassroomOS", "app.py"];
    "Welcome - Visual Studio Code" names no folder. A profile name, when one is
    shown, sits between the folder and the app name, so every part is a candidate.
    """
    text = plain_title(title)
    if not text.endswith(CODE_SUFFIX):
        return []
    parts = [part.strip() for part in text[: -len(CODE_SUFFIX)].split(" - ")]
    if len(parts) < 2:
        return []
    names = []
    for part in reversed(parts[1:]):
        if part.endswith(" (Workspace)"):
            part = part[: -len(" (Workspace)")]
        if part.startswith("[") and "]" in part:
            part = part[part.index("]") + 1 :].strip()
        if part:
            names.append(part)
    return names


_KIND_WORDS = (" project", " folder", " repository", " repo")


def find_root(library: FileLibrary, name: str) -> ApprovedRoot | None:
    """An approved root by its listed name or its folder name, with or without a last word such as "project"."""
    found = library.named(name) or library.by_folder(name)
    if found is None:
        for word in _KIND_WORDS:
            if name.endswith(word):
                stem = name[: -len(word)].strip()
                return (library.named(stem) or library.by_folder(stem)) if stem else None
    return found


def current_project(desktop: Any, library: FileLibrary, last: str = "") -> Here:
    try:
        target = window_in_use(desktop) if desktop is not None else None
    except Exception:
        target = None
    if target is not None and target.kind == "code":
        folders = code_folders(target.title)
        for folder in folders:
            root = find_root(library, folder)
            if root is not None:
                return Here(root.name, folder, "VS Code")
        if folders:
            return Here("", folders[0], "VS Code")
    if target is not None and target.kind == "browser":
        found = repo_from_title(target.title)
        if found is not None:
            root = find_root(library, found[1])
            return Here(root.name if root else "", found[1], "GitHub")
    if last and library.named(last) is not None:
        return Here(last, last, "last used")
    if len(library.roots) == 1:
        return Here(library.roots[0].name, library.roots[0].name, "only")
    return Here()


def unknown_line(here: Here, library: FileLibrary) -> str:
    """What to say when no approved project is in view."""
    if here.seen:
        return f"{here.seen} is not an approved project, so I will not read it. Add it to config/approved-roots.txt."
    names = ", ".join(root.name for root in library.roots) or "none"
    return f"Say which project. Approved projects are {names}."


def resolve(arguments: dict[str, str], ctx: Any) -> tuple[ApprovedRoot | None, str]:
    """The approved root a capability's ``project`` argument means, or None and what to say."""
    library: FileLibrary = ctx.files
    wanted = arguments.get("project", "this")
    if wanted == "this":
        here = current_project(getattr(ctx, "desktop", None), library, str(ctx.notes.get("project", "")))
        root = library.named(here.root) if here.root else None
        return (root, "") if root is not None else (None, unknown_line(here, library))
    root = find_root(library, wanted)
    if root is None:
        names = ", ".join(item.name for item in library.roots) or "none"
        shown = next((wanted[: -len(word)] for word in _KIND_WORDS if wanted.endswith(word)), wanted).strip() or wanted
        return None, f"{shown} is not an approved project. Approved projects are {names}."
    return root, ""


def _code_windows(desktop: Any, folder: str) -> list[int]:
    found = []
    for wid in desktop.windows_by_class("code"):
        try:
            if folder in code_folders(str(desktop.title(wid) or "")):
                found.append(wid)
        except Exception:
            continue
    return found


def window_for_recent_repo(ctx: Any) -> int | None:
    """The VS Code window showing the repository opened on GitHub in the last five minutes, when one is open.

    "go to my classroom os repository ... switch to vs code" then lands on
    ClassroomOS rather than on whichever VS Code window was used last.
    """
    repo, at = ctx.notes.get("repo"), ctx.notes.get("repo_at")
    if not (isinstance(repo, tuple) and len(repo) == 2 and isinstance(at, float)):
        return None
    if time.monotonic() - at > RECENT_REPO_SECONDS:
        return None
    root = find_root(ctx.files, str(repo[1]))
    shown = _code_windows(ctx.desktop, root.path.name if root is not None else str(repo[1]))
    return shown[-1] if shown else None


def run_open_project(arguments: dict[str, str], ctx: Any) -> str:
    """Open an approved project's folder in VS Code, or bring its window forward."""
    root, problem = resolve(arguments, ctx)
    if root is None:
        return problem
    desktop = ctx.desktop
    folder = root.path.name
    ctx.notes["project"] = root.name
    ctx.notes["project_folder"] = folder
    shown = _code_windows(desktop, folder)
    if not shown:
        free = available_memory_bytes()
        if free is not None and free // (1024 * 1024) < OPEN_FLOOR_MIB:
            return (
                f"Memory is too low to open another VS Code window: {free // (1024 * 1024)} MiB free, "
                f"{OPEN_FLOOR_MIB} needed. Close something first."
            )
        ctx.cancel.check()
        launcher = ctx.spawn or _spawn_code
        process = launcher(("code", str(root.path)))
        if process is not None:
            ctx.cancel.track(process)
        end = time.monotonic() + OPEN_SECONDS
        while not shown and time.monotonic() < end:
            ctx.cancel.check()
            time.sleep(0.25)
            shown = _code_windows(desktop, folder)
        if not shown:
            return f"{root.name} did not open in VS Code."
    wid = shown[-1]
    desktop.activate(wid)
    active = desktop.active_window()
    if active is None or active.id != wid:
        return f"{root.name} is open in VS Code but did not take focus."
    return f"{root.name} is open in VS Code."


def verify_open_project(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    folder = str(ctx.notes.get("project_folder", ""))
    active = ctx.desktop.active_window()
    title = str(getattr(active, "title", "") or "")
    shown = bool(folder) and folder in code_folders(title)
    return shown and said.endswith(" is open in VS Code."), f"active title {plain_title(title)!r}" if title else said


def _spawn_code(argv: tuple[str, ...]) -> Any:
    import subprocess

    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
