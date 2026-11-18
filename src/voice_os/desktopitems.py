"""Folders on your desktop by name: "open the lab projects folder on my desktop", "what is on my desktop".

Only folders directly in ~/Desktop, never hidden ones. A spoken name matches a folder's name with dashes,
underscores and dots heard as spaces ("nafi job g i" is Nafi_Job_GI, "o s" is OS); when several folders
match, their names are said and nothing opens. Thunar opens the folder (it is on the app allowlist as "files")
and the step is verified by a Thunar window in front whose title names it, as for "open my downloads folder"
(voice_os.folders).

Launchers and other files on the desktop are never run or opened by name: a launcher runs whatever command it
holds ("Install Handy.desktop" here installs software), which no spoken word may start.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from voice_os.folders import OPEN_SECONDS, _shown, _spawn, verify_open_folder
from voice_os.packs import Match, Pack, PackCapability

MAX_SAID = 12


def _desktop(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home()) / "Desktop"


def desktop_folders(desktop: Path) -> list[Path]:
    """Visible folders directly on the desktop, by name; [] when there is no desktop folder."""
    try:
        found = [entry for entry in desktop.iterdir()
                 if not entry.name.startswith(".") and entry.is_dir() and not entry.is_symlink()]
    except OSError:
        return []
    return sorted(found, key=lambda entry: entry.name.casefold())


def spoken_form(name: str) -> str:
    """A folder name as it is heard: "Nafi_Job_GI" → "nafi job gi", "AIOS-main (2)" → "aios main 2"."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


def match_folder(words: str, folders: list[Path]) -> tuple[Path | None, str]:
    """The one folder the words name, or None and what to say. Spelled letters ("o s") also match ("os")."""
    heard = spoken_form(words)
    if not heard:
        return None, "Say the folder's name."
    joined = heard.replace(" ", "")
    exact = [folder for folder in folders
             if spoken_form(folder.name) == heard or spoken_form(folder.name).replace(" ", "") == joined]
    if len(exact) == 1:
        return exact[0], ""
    close = exact or [folder for folder in folders if spoken_form(folder.name).startswith(heard)
                      or spoken_form(folder.name).replace(" ", "").startswith(joined)]
    if len(close) == 1:
        return close[0], ""
    if close:
        names = ", ".join(folder.name for folder in close[:MAX_SAID])
        return None, f"Several folders on your desktop match: {names}. Say the whole name."
    return None, f"There is no folder called {words} on your desktop. Say what is on my desktop to hear the names."


def run_open_desktop_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("folder", None)
    path, problem = match_folder(arguments["name"], desktop_folders(_desktop(ctx)))
    if path is None:
        return problem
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
        return f"The folder {path.name} did not open."
    ctx.desktop.activate(shown[-1])
    active = ctx.desktop.active_window()
    if active is None or active.id != shown[-1]:
        return f"The folder {path.name} is open but did not take focus."
    ctx.notes["folder"] = path.name
    return f"The folder {path.name} is open."


def run_list_desktop(_arguments: dict[str, str], ctx: Any) -> str:
    """The folders on the desktop by name, and how many other things are there. Nothing is opened."""
    desktop = _desktop(ctx)
    folders = desktop_folders(desktop)
    try:
        others = [entry for entry in desktop.iterdir() if not entry.name.startswith(".") and not entry.is_dir()]
    except OSError:
        return "You have no desktop folder."
    ctx.notes["desktop_listed"] = [folder.name for folder in folders]
    if not folders:
        return f"There are no folders on your desktop, and {len(others)} other items."
    names = ", ".join(folder.name for folder in folders[:MAX_SAID])
    more = f", and {len(folders) - MAX_SAID} more" if len(folders) > MAX_SAID else ""
    count = f"{len(folders)} folder{'s' if len(folders) != 1 else ''}"
    what = "file or launcher" if len(others) == 1 else "files and launchers"
    files = (f" There {'is' if len(others) == 1 else 'are'} also {len(others)} {what}; I do not open those by name."
             if others else "")
    return (f"On your desktop: {count}: {names}{more}.{files} "
            f"Say, for example, open the {folders[0].name} folder on my desktop.")


def verify_list_desktop(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    listed = ctx.notes.get("desktop_listed")
    if not isinstance(listed, list):
        return False, said
    return said.startswith(("On your desktop", "There are no folders")), f"{len(listed)} folders listed"


# "open the lab projects folder on my desktop"; "open my desktop folder" stays the desktop itself (voice_os.folders).
_OPEN = re.compile(r"^(?:open|show) (?:me )?(?:the )?(?:(?:folder|directory) (?:called |named )?(?P<a>[a-z0-9][a-z0-9 ._-]{0,60}?)"
                   r"|(?P<b>[a-z0-9][a-z0-9 ._-]{0,60}?) (?:folder|directory)) (?:on|from) (?:my |the )?desktop$")
_LIST = frozenset({"what is on my desktop", "what's on my desktop", "what folders are on my desktop",
                   "list my desktop", "list the folders on my desktop", "what is on the desktop"})


def match(phrase: str) -> Match:
    found = _OPEN.match(phrase)
    if found:
        return "open_desktop_folder", {"name": (found.group("a") or found.group("b") or "").strip()}
    if phrase in _LIST:
        return "list_desktop", {}
    return None


def _name_ok(arguments: dict[str, str]) -> bool:
    name = arguments.get("name", "")
    return set(arguments) == {"name"} and 1 <= len(name) <= 60 and "/" not in name and ".." not in name


PACK = Pack(
    name="desktop folders",
    capabilities=(
        PackCapability(
            name="open_desktop_folder",
            tier=1,
            arguments=frozenset({"name"}),
            run=run_open_desktop_folder,
            verify=verify_open_folder,
            valid=_name_ok,
            goal=lambda arguments: f"Open the folder {arguments.get('name', '')} on your desktop in "
                       "the file manager.",
            timeout_s=15.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="folder",
            expects="A file manager window shows the desktop folder, in front.",
            retry_limit=0,
            effects=frozenset({"pointer", "spawn"}),
            category="filesystem", rollback="close_window", reversible="yes",
        ),
        PackCapability(
            name="list_desktop",
            tier=0,
            arguments=frozenset(),
            run=run_list_desktop,
            verify=verify_list_desktop,
            valid=lambda arguments: arguments == {},
            goal=lambda _arguments: "Say the folders on your desktop.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="folder",
            expects="The folders on the desktop are said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("what is on my desktop", "what folders are on my desktop"),
    commands="what is on my desktop | open the <name> folder on my desktop",
)

