"""Which approved project is meant, and opening one in VS Code.

"This project" is the folder in the VS Code window under Voice OS, else the
GitHub repository in the Firefox window under it, else the last project used
in this session, else the only approved project. Every project is one of
config/approved-roots.txt: a folder or repository on screen that is not listed
is named back, never read.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

from voice_os.browse import repo_from_title
from voice_os.dictation import plain_title, window_in_use
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.stt import available_memory_bytes
from voice_os.authgate import require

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

    "app.py - ClassroomOS - Visual Studio Code" gives ["ClassroomOS"]. A title
    with one part is a folder with no editor open ("ClassroomOS - Visual Studio
    Code" gives ["ClassroomOS"]) or an editor with no folder ("Welcome - Visual
    Studio Code" and "notes.txt - Visual Studio Code" give []). A profile name,
    when one is shown, sits between the folder and the app name, so every part
    after the editor is a candidate.
    """
    text = plain_title(title)
    if not text.endswith(CODE_SUFFIX):
        return []
    parts = [part.strip() for part in text[: -len(CODE_SUFFIX)].split(" - ")]
    if len(parts) == 1:
        alone = parts[0].lstrip("● ").strip()
        return [] if _editor_only(alone) else [alone]
    names = []
    for part in reversed(parts[1:]):
        if part.endswith(" (Workspace)"):
            part = part[: -len(" (Workspace)")]
        if part.startswith("[") and "]" in part:
            part = part[part.index("]") + 1 :].strip()
        if part:
            names.append(part)
    return names


# Pages VS Code shows when no folder is open, as in "Welcome - Visual Studio Code".
_PAGES = frozenset({"Welcome", "Get Started", "Settings", "Keyboard Shortcuts", "Release Notes", "Running Extensions"})


def _editor_only(part: str) -> bool:
    """A lone title part that names an editor, not a folder: a file, an untitled buffer or a VS Code page."""
    return (
        not part
        or part in _PAGES
        or ": " in part
        or part.startswith("Untitled-")
        or re.search(r"\.\w{1,8}$", part) is not None
    )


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


def spoken_roots(library: FileLibrary, name: str) -> tuple[ApprovedRoot, ...]:
    """The approved roots a spoken name means as a whole (FileLibrary.spoken), with or without a last word such as
    "project"; more than one when the name is one project's and another's folder (resolve asks which)."""
    for said in _said_forms(name):
        found = library.spoken(said)
        if found:
            return found
    return ()


_LEADS = ("the ", "my ", "this ")


def _said_forms(name: str) -> list[str]:
    """A spoken name as said, then without a first "the", "my" or "this", then each without a last word such as
    "project": "my voice os repository" is tried as itself, "voice os repository", "my voice os" and "voice os"."""
    bare = next((name[len(lead):].strip() for lead in _LEADS if name.startswith(lead)), "")
    forms = [name, bare] if bare else [name]
    for form in list(forms):
        stem = next((form[: -len(word)].strip() for word in _KIND_WORDS if form.endswith(word)), "")
        if stem:
            forms.append(stem)
    return forms


# Letters the small speech model trades for each other in names.
_ALIKE = str.maketrans({"c": "k", "q": "k", "x": "k", "g": "k", "j": "k", "z": "s", "v": "f", "p": "b", "d": "t"})


def sound_key(text: str) -> str:
    """A rough sound of a name: its first letter, then its consonants, alike letters merged, repeats dropped."""
    letters = re.sub(r"[^a-z]", "", text.casefold())
    if not letters:
        return ""
    key = (letters[0] + re.sub(r"[aeiouyhw]", "", letters[1:])).translate(_ALIKE)
    return re.sub(r"(.)\1+", r"\1", key)


def _distance(left: str, right: str) -> int:
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        previous, row[0] = row[0], i
        for j, b in enumerate(right, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (a != b))
    return row[-1]


def sounds_like_root(library: FileLibrary, name: str) -> ApprovedRoot | None:
    """The one approved root a spoken name sounds like, for names the speech model bent.

    On synthetic speech "classroom os" came out as "classroom or was" and
    "close resume o s" (2026-10-31). Each root's listed name and folder name
    are compared by sound_key: up to three letters must match exactly, up to
    five may be one letter off, longer ones two; and the nearest root must be
    the only one that near. Used for spoken names only, never for names read
    from a window title.
    """
    spoken = sound_key(name)
    if not spoken:
        return None
    # A part of a name is no name (DIRECTIVE_10 Phase D): "classroom" is not classroomos, "os" is not voice-os.
    letters = re.sub(r"[^a-z0-9]", "", name.casefold())
    for root in library.roots:
        for whole in {re.sub(r"[^a-z0-9]", "", text.casefold()) for text in (root.name, root.path.name, *root.spoken_names)}:
            if letters != whole and letters in whole:
                return None
    scored: list[tuple[int, ApprovedRoot]] = []
    for root in library.roots:
        keys = {sound_key(root.name), sound_key(root.path.name)} - {""}
        allowed = [(_distance(spoken, key), key) for key in keys]
        best = min((gap for gap, key in allowed if gap <= (0 if len(key) <= 3 else 1 if len(key) <= 5 else 2)), default=None)
        if best is not None:
            scored.append((best, root))
    scored.sort(key=lambda item: item[0])
    if len(scored) == 1 or (len(scored) > 1 and scored[0][0] < scored[1][0]):
        return scored[0][1]
    return None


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
        if root is not None:
            return root, ""
        if not here.seen:
            # "Say which project. …": the project's name said next answers it (voice_os.projectask).
            from voice_os.projectask import note

            note(ctx, arguments)
        return None, unknown_line(here, library)
    found = spoken_roots(library, wanted)
    if len(found) > 1:
        # "… Say which project.": the project's name said next answers this too (voice_os.projectask).
        from voice_os.projectask import note

        note(ctx, arguments)
        listed = [item.name for item in found]
        return None, f"{wanted} could be {', '.join(listed[:-1])} or {listed[-1]}. Say which project."
    root = found[0] if found else sounds_like_root(library, _said_forms(wanted)[-1])
    if root is None:
        names = ", ".join(item.name for item in library.roots) or "none"
        shown = _said_forms(wanted)[-1] or wanted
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


def open_repo_of_this_command(ctx: Any) -> str:
    """For "switch to vs code" in the same command as a GitHub repository step, when no VS Code window shows it.

    "... open its read me, switch to vs code and explain the project
    architecture" means that repository: an approved one is opened in VS Code,
    and one that is not approved stops the command there, so the explanation is
    never about whichever project VS Code showed last. "" when no repository
    step ran earlier in this command.
    """
    repo, command = ctx.notes.get("repo"), ctx.notes.get("repo_command")
    if not (isinstance(repo, tuple) and len(repo) == 2) or not command or command != getattr(ctx, "command_key", ""):
        return ""
    root = find_root(ctx.files, str(repo[1]))
    if root is None:
        return f"{repo[1]} is not an approved project, so I will not open it in VS Code. Add it to config/approved-roots.txt."
    return run_open_project({"project": root.name}, ctx)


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
        # Not on the cancel token: Stop never ends the editor (voice_os.cancel).
        launcher(("code", str(root.path)))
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
    require("spawn", "projects._spawn_code")
    import subprocess

    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
