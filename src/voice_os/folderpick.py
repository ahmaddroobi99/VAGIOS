"""Your folders by what they are for: "which folder has my robotics work", "open the folder for my thesis", "what is
inside lab projects". The reasoning layer's second slice: the options are folders, not a list on the screen.

The folders considered are the visible ones on the desktop and in the home folder, and one level inside each of
those, never hidden ones, links, or tool folders (node_modules, caches, virtual environments); at most MAX_FOLDERS.
A folder is described by where it is and the names of up to CHILD_NAMES things inside it, so a folder whose files say
"thesis" can be found by that word. Choosing is voice_os.options: folder and file names are yours, so they reach a
cloud model only with ``cloud_choice_text yes`` in config/agent.txt; otherwise only your words go to the model and
the names are matched here.

Capabilities:

- find_folder (0): the folder that fits, said with where it is; "open it" then opens it (voice_os.choose).
- open_folder_for (1): the same pick, opened in the file manager at once and checked by the Thunar window's title,
  as "open my documents folder" is (voice_os.folders).
- list_subfolders (0): the folders inside a folder named as it is heard ("lab projects" is Lab Projects), numbered,
  so "open number two" opens one.

- list_here (0): the folders inside the folder the file manager in use shows ("what folders are here"), numbered;
  "open number two" then moves that same window there.
- open_here (1): "go into robotics sim", "open the src folder here": the file manager in use moves into that
  folder of the one it shows, in the same window. The folder it shows is read from Thunar's location box
  (Ctrl+L shows it; read through accessibility, 2026-11-03), and the move puts the new path in that box and
  activates it, as Enter there would; the window's title then names the folder. "go up a folder" and "go back a
  folder" are keys (voice_os.keyactions).

Nothing is created, moved or deleted here, and a folder outside the home folder is never opened.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from voice_os.folders import OPEN_SECONDS, _shown, _spawn
from voice_os.options import KIND_FOLDER, Option, OptionSet, choose, plain_want, remember_place, spoken
from voice_os.cloudsend import BOUND as SENDS_BOUND, route_tier, sends_binder
from voice_os.packs import Match, Pack, PackCapability

MAX_FOLDERS = 400
CHILD_NAMES = 10
_SKIP = frozenset({"node_modules", "__pycache__", "venv", ".venv", "site-packages", "dist", "build", "snap",
                   "target", "lost+found"})
NOTE = "options"
CHOICE = "choice"
DONE_NOTE = "option_done"

_FIND = (
    re.compile(r"^(?:which|what) folder (?:has|holds|contains|is for|keeps|did i put) (?:my |the |all my )?"
               r"(?P<want>.+?)(?: in)?$"),
    re.compile(r"^where (?:do i keep|did i put|did i save|have i put) (?:my |the |all my )?(?P<want>.+)$"),
    re.compile(r"^find (?:the|a|my) folder (?:for|with|that has|where i keep|of|about) (?:my |the )?(?P<want>.+)$"),
)
_OPEN = re.compile(r"^(?:open|show me|take me to) (?:the|a) folder (?:for|with|that has|where i keep|where i put|of|"
                   r"about) (?:my |the |all my )?(?P<want>.+)$")
_LIST = (
    re.compile(r"^what(?:'s| is) (?:inside|in) (?:the |my )?(?P<name>(?!(?:the |this )?list$).+?)(?: folder)?$"),
    re.compile(r"^(?:list|read|show me) the (?:subfolders|sub folders|folders) (?:in|inside|of) (?:the |my )?"
               r"(?P<name>.+?)(?: folder)?$"),
    re.compile(r"^what (?:subfolders|sub folders|folders) (?:are|does) (?:there )?(?:in|inside )?(?:the |my )?"
               r"(?P<name>.+?)(?: folder)?(?: have)?$"),
)


_HERE = frozenset({"what folders are here", "what is in this folder", "what folders are in this folder",
                   "list the folders here", "read the folders here", "what folders are in here",
                   "which folders are here"})
_INTO = (
    re.compile(r"^(?:go into|go in to|enter|step into) (?:the )?(?P<name>[a-z0-9][a-z0-9 ._'-]{0,60}?)"
               r"(?: folder| directory)?$"),
    re.compile(r"^(?:open|go to) (?:the )?(?P<name>[a-z0-9][a-z0-9 ._'-]{0,60}?) (?:folder|directory) here$"),
    re.compile(r"^open (?:the )?(?P<name>[a-z0-9][a-z0-9 ._'-]{0,60}?) here$"),
)
# Claimed while a file manager window is in use and the name is one of its folders: "open robotics sim".
_OPEN_NAME = re.compile(r"^(?:open|go to) (?:the )?(?P<name>[a-z0-9][a-z0-9 ._'-]{0,60}?)(?: folder| directory)?$")


def match(phrase: str) -> Match:
    if phrase in _HERE:
        return "list_here", {}
    for pattern in _INTO:
        found = pattern.match(phrase)
        if found:
            return "open_here", {"name": " ".join(found.group("name").split())}
    found = _OPEN.match(phrase)
    if found:
        want = plain_want(found.group("want"))
        return ("open_folder_for", {"want": want}) if want else None
    for pattern in _FIND:
        found = pattern.match(phrase)
        if found:
            want = plain_want(found.group("want"))
            return ("find_folder", {"want": want}) if want else None
    for pattern in _LIST:
        found = pattern.match(phrase)
        if found:
            name = " ".join(found.group("name").split())
            return ("list_subfolders", {"name": name}) if re.fullmatch(r"[a-z0-9 ._'-]{1,60}", name) else None
    return None


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def _children(folder: Path) -> list[Path]:
    try:
        found = [entry for entry in folder.iterdir()
                 if not entry.name.startswith(".") and entry.name not in _SKIP and not entry.is_symlink()]
    except OSError:
        return []
    return sorted(found, key=lambda entry: entry.name.casefold())


def _where(path: Path, home: Path) -> str:
    parent = path.parent
    if parent == home:
        return "in your home folder"
    if parent == home / "Desktop":
        return "on your desktop"
    inside = parent.relative_to(home)
    if inside.parts[0] == "Desktop":
        return f"in {parent.name}, on your desktop"
    return f"in {parent.name}" if len(inside.parts) == 1 else f"in {'/'.join(inside.parts)}"


def folder_options(home: Path) -> list[Option]:
    """Folders on the desktop and in the home folder, then one level inside each, described by where they are and
    what they hold; at most MAX_FOLDERS."""
    first: list[Path] = []
    for base in (home / "Desktop", home):
        first += [entry for entry in _children(base) if entry.is_dir() and entry != home / "Desktop"]
    found: list[Path] = list(dict.fromkeys(first))
    for folder in first:
        if len(found) >= MAX_FOLDERS:
            break
        found += [entry for entry in _children(folder) if entry.is_dir()][: max(0, MAX_FOLDERS - len(found))]
    options: list[Option] = []
    for number, folder in enumerate(dict.fromkeys(found), start=1):
        inside = [child.name for child in _children(folder)[:CHILD_NAMES]]
        holds = f"; holds {', '.join(inside)}" if inside else "; empty"
        options.append(Option(number, folder.name, f"{_where(folder, home)}{holds}", str(folder), "folder"))
    return options


def correction_folder(name: str, home: Path) -> Option | None:
    """Resolve a spoken correction only when one visible folder has that exact spoken name."""
    wanted = _spoken_form(name)
    matches = [option for option in folder_options(home) if _spoken_form(option.name) == wanted]
    return matches[0] if len(matches) == 1 else None


def _spoken_form(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


# Words for the kind of thing asked for, not its name: "my robotics simulation project" is "robotics simulation".
_KIND_WORDS = re.compile(r"\b(?:project|projects|folder|folders|directory|directories|repo|repository|work|stuff|files)\b")


def _pick(arguments: dict[str, str], ctx: Any) -> tuple[OptionSet, Option, str] | str:
    want = " ".join(_KIND_WORDS.sub(" ", arguments["want"]).split()) or arguments["want"]
    home = _home(ctx)
    options = folder_options(home)
    if not options:
        return "I found no folders on your desktop or in your home folder."
    from voice_os.choose import _bound_list, _model, _shares_options

    # The words always may go; the folder list only as the step's bound "sends" names it (cloudsend.SENDS, I-1).
    model, problem = _model(ctx, arguments)
    if problem:
        return problem
    ctx.cancel.check()
    picked = choose(options, want, model, share_options=_shares_options(model) and _bound_list(arguments, KIND_FOLDER))
    ctx.cancel.check()
    if isinstance(picked, str):
        return f"No folder name I can see fits {want}. Say what is on my desktop to hear the names."
    found = OptionSet(0, "", "your folders", KIND_FOLDER, "folders", "folders", tuple(options))
    ctx.notes[NOTE] = found
    ctx.notes[CHOICE] = (found, picked.option)
    remember_place(ctx.notes, folder=Path(picked.option.raw))
    how = "" if picked.how == "model" else " I matched your words; the folder names did not leave this computer."
    return found, picked.option, f"{picked.why}{how}"


def _where_said(option: Option) -> str:
    return option.detail.split(";")[0]


def run_find_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    picked = _pick(arguments, ctx)
    if isinstance(picked, str):
        return picked
    _found, option, why = picked
    ctx.notes[DONE_NOTE] = f"picked {option.name} of the folders"
    return f"Probably {option.name}, {_where_said(option)}. {why} Say open it to see it."


def open_path(ctx: Any, path: Path) -> str:
    """Open a folder inside the home folder in Thunar and check its window: "" when it is in front, else why not."""
    home = _home(ctx).resolve()
    try:
        real = path.resolve()
    except OSError:
        return f"The folder {path.name} is not there any more."
    if not real.is_dir() or not real.is_relative_to(home) or any(part.startswith(".") for part in
                                                                  real.relative_to(home).parts):
        return f"The folder {path.name} is not one of your visible folders, so I did not open it."
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the file manager (voice_os.cancel).
    (ctx.spawn or _spawn)(("thunar", str(real)))
    shown = _shown(ctx.desktop, real.name)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _shown(ctx.desktop, real.name)
    if not shown:
        return f"The folder {real.name} did not open."
    ctx.desktop.activate(shown[-1])
    active = ctx.desktop.active_window()
    if active is None or active.id != shown[-1]:
        return f"The folder {real.name} is open but did not take focus."
    ctx.notes["folder"] = real.name
    return ""


def run_open_folder_for(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    picked = _pick(arguments, ctx)
    if isinstance(picked, str):
        return picked
    _found, option, why = picked
    problem = open_path(ctx, Path(option.raw))
    if problem:
        return problem
    ctx.notes[DONE_NOTE] = f"a Thunar window titled {option.name} is in front"
    return f"Opened {option.name}, {_where_said(option)}. {why}"


def run_list_subfolders(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    heard = _spoken_form(arguments["name"])
    joined = heard.replace(" ", "")
    home = _home(ctx)
    named = [option for option in folder_options(home)
             if _spoken_form(option.name) == heard or _spoken_form(option.name).replace(" ", "") == joined]
    if not named:
        return f"I see no folder called {arguments['name']} on your desktop or in your home folder."
    if len({option.raw for option in named}) > 1:
        places = "; ".join(f"{option.name} {_where_said(option)}" for option in named[:4])
        return f"Several folders are called that: {places}. Say open the folder for, and what it holds."
    folder = Path(named[0].raw)
    inside = [entry for entry in _children(folder) if entry.is_dir()]
    if not inside:
        files = len(_children(folder))
        return f"{folder.name} has no folders inside, and {files} file{'' if files == 1 else 's'}."
    options = tuple(Option(number, entry.name, f"in {folder.name}", str(entry), "folder")
                    for number, entry in enumerate(inside, start=1))
    found = OptionSet(0, "", folder.name, KIND_FOLDER, "folders", folder.name, options)
    remember_place(ctx.notes, folder=folder)
    ctx.notes[NOTE] = found
    ctx.notes["options_said"] = min(5, len(options))
    ctx.notes[DONE_NOTE] = f"{len(options)} folders read inside {folder.name}"
    return spoken(found) + " Say open number one, or open the second one."


# --- the file manager window in use ---


def _thunar(ctx: Any) -> Any:
    """The file manager window in use (Thunar), or None."""
    from voice_os.dictation import window_in_use

    target = window_in_use(ctx.desktop)
    if target is None:
        return None
    try:
        return target if "thunar" in str(ctx.desktop.wm_class(target.wid)).casefold() else None
    except Exception:
        return None


def _shown_folder(ctx: Any, wid: int) -> tuple[Path, str] | str:
    """The folder the window shows and the exact text of its location box, which Ctrl+L shows; else why not."""
    from voice_os.keyactions import _bring_to_front
    from voice_os.dictation import window_in_use

    target = window_in_use(ctx.desktop)
    if target is None or target.wid != wid or not _bring_to_front(ctx.desktop, target):
        return "The file manager did not come to the front."
    reader = getattr(ctx.screen, "location", None)
    if reader is None:
        return "I cannot read the file manager's location."
    text = reader(wid)
    if text is None:
        ctx.desktop.key("ctrl+l")
        time.sleep(0.4)
        text = reader(wid)
    if not text:
        return "I cannot read which folder the file manager shows."
    folder = Path(text)
    if not folder.is_dir():
        return "The file manager's location is not a folder I can see."
    return folder, text


def _subfolders(folder: Path) -> list[Path]:
    return [entry for entry in _children(folder) if entry.is_dir()]


def _named(folders: list[Path], name: str) -> Path | str:
    heard = _spoken_form(name)
    joined = heard.replace(" ", "")
    exact = [folder for folder in folders
             if _spoken_form(folder.name) in {heard} or _spoken_form(folder.name).replace(" ", "") == joined]
    close = exact or [folder for folder in folders if _spoken_form(folder.name).startswith(heard)]
    if len(close) == 1:
        return close[0]
    if close:
        return f"Several folders here start with {name}: {', '.join(folder.name for folder in close[:6])}. Say the whole name."
    return f"There is no folder called {name} here."


def go_into(ctx: Any, wid: int, path: Path) -> str:
    """Move the file manager window to ``path`` (a visible folder inside home), checked by its title; "" when done."""
    from voice_os.a11y import PRESSED

    home = _home(ctx).resolve()
    real = path.resolve()
    if not real.is_dir() or not real.is_relative_to(home) or any(part.startswith(".") for part in
                                                                  real.relative_to(home).parts):
        return f"{path.name} is not one of your visible folders, so I did not go there."
    shown = _shown_folder(ctx, wid)
    if isinstance(shown, str):
        return shown
    _folder, text = shown
    mover = getattr(ctx.screen, "go_location", None)
    status = mover(wid, text, str(real) + "/") if mover is not None else "missing"
    if status != PRESSED:
        return f"I could not move the file manager to {real.name}."
    end = time.monotonic() + OPEN_SECONDS
    while time.monotonic() < end:
        ctx.cancel.check()
        title = str(ctx.desktop.title(wid) or "")
        if title.split(" - ")[0].strip() == real.name:
            ctx.notes["folder"] = real.name
            return ""
        time.sleep(0.2)
    return f"I put {real.name} in the location, but the window did not show it."


def run_list_here(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    target = _thunar(ctx)
    if target is None:
        return "Use this in the file manager. To hear your folders, say what is on my desktop."
    shown = _shown_folder(ctx, target.wid)
    if isinstance(shown, str):
        return shown
    folder, _text = shown
    ctx.desktop.key("Escape")
    remember_place(ctx.notes, folder=folder)
    inside = _subfolders(folder)
    if not inside:
        return f"{folder.name} has no folders inside."
    options = tuple(Option(number, entry.name, f"in {folder.name}", str(entry), "folder")
                    for number, entry in enumerate(inside, start=1))
    found = OptionSet(target.wid, str(ctx.desktop.title(target.wid) or ""), folder.name, KIND_FOLDER, "folders",
                      str(folder), options)
    ctx.notes[NOTE] = found
    ctx.notes["options_said"] = min(5, len(options))
    ctx.notes[DONE_NOTE] = f"{len(options)} folders read inside {folder.name}"
    return spoken(found) + " Say go into, and a name, or open number one."


def run_open_here(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    target = _thunar(ctx)
    if target is None:
        return "Use this in the file manager. Say open the folder for, and what it holds, to find one anywhere."
    shown = _shown_folder(ctx, target.wid)
    if isinstance(shown, str):
        return shown
    folder, _text = shown
    picked = _named(_subfolders(folder), arguments["name"])
    if isinstance(picked, str):
        ctx.desktop.key("Escape")
        return picked
    problem = go_into(ctx, target.wid, picked)
    if problem:
        return problem
    remember_place(ctx.notes, folder=picked)
    ctx.notes[DONE_NOTE] = f"the file manager's title is now {picked.name}"
    return f"In {picked.name}."


def claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """"open robotics sim" while the file manager in use shows a folder by that name: go into it there."""
    found = _OPEN_NAME.match(phrase)
    if found is None or _thunar(ctx) is None:
        return None
    name = " ".join(found.group("name").split())
    title = str(ctx.desktop.title(_thunar(ctx).wid) or "").split(" - ")[0].strip()
    # The folder shown is named by the title; its folders are looked up on the disk only when that name is unique.
    candidates = [folder for folder in folder_options(_home(ctx)) if folder.name == title]
    if len(candidates) != 1:
        return None
    if isinstance(_named(_subfolders(Path(candidates[0].raw)), name), Path):
        return "open_here", {"name": name}
    return None


def verify_done(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, done) if isinstance(done, str) else (False, said)


def _valid_want(arguments: dict[str, str]) -> bool:
    want = arguments.get("want", "")
    return set(arguments) == {"want"} and bool(want) and plain_want(want) == want


def _valid_name(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"name"} and re.fullmatch(r"[a-z0-9 ._'-]{1,60}", arguments["name"]) is not None


PACK = Pack(
    name="folders by meaning",
    capabilities=(
        PackCapability(
            name="find_folder",
            tier=0,
            arguments=frozenset({"want"}),
            run=run_find_folder,
            verify=verify_done,
            valid=_valid_want,
            goal=lambda arguments: f"Find the folder for {arguments.get('want', '')}.",
            timeout_s=60.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="none",
            expects="The folder that fits best is said.",
            retry_limit=0,
            bind=sends_binder("find_folder"),
            tier_of=route_tier,
            bound_arguments=SENDS_BOUND,
            effects=frozenset({"cloud_send"}),
            category="filesystem", rollback="", reversible="partial",
        ),
        PackCapability(
            name="open_folder_for",
            tier=1,
            arguments=frozenset({"want"}),
            run=run_open_folder_for,
            verify=verify_done,
            valid=_valid_want,
            goal=lambda arguments: f"Open the folder for {arguments.get('want', '')}.",
            timeout_s=70.0,
            private=True,
            idempotent=False,
            verify_level="self_reported",
            method="subprocess",
            target_kind="folder",
            expects="A file manager window shows the folder that fits, in front.",
            retry_limit=0,
            bind=sends_binder("open_folder_for"),
            tier_of=route_tier,
            bound_arguments=SENDS_BOUND,
            effects=frozenset({"cloud_send", "pointer", "spawn"}),
            category="desktop-app-control", rollback="", reversible="partial",
        ),
        PackCapability(
            name="list_subfolders",
            tier=0,
            arguments=frozenset({"name"}),
            run=run_list_subfolders,
            verify=verify_done,
            valid=_valid_name,
            goal=lambda arguments: f"List the folders inside {arguments.get('name', '')}.",
            timeout_s=10.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="folder",
            expects="The folders inside {name} are said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="list_here",
            tier=0,
            arguments=frozenset(),
            run=run_list_here,
            verify=verify_done,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "List the folders in the folder the file manager shows.",
            timeout_s=10.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="folder",
            expects="The folders in the file manager's folder are said.",
            retry_limit=0,
            effects=frozenset({"keys", "pointer"}),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="open_here",
            tier=1,
            arguments=frozenset({"name"}),
            run=run_open_here,
            verify=verify_done,
            valid=_valid_name,
            goal=lambda arguments: f"Go into the folder {arguments.get('name', '')} in the file manager.",
            timeout_s=15.0,
            idempotent=False,
            verify_level="self_reported",
            method="subprocess",
            target_kind="folder",
            expects="A file manager window shows {name}, in front.",
            retry_limit=0,
            effects=frozenset({"keys", "pointer", "spawn"}),
            category="desktop-app-control", rollback="key_action", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("which folder has my projects", "open the folder for my projects", "what is inside lab projects",
                     "where do i keep my notes", "what folders are here", "go into projects"),
    commands=("which folder has my <what> | open the folder for my <what> | what is inside <folder> | "
              "what folders are here | go into <folder>"),
    claim=claim,
)
