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

Nothing is created, moved or deleted here, and a folder outside the home folder is never opened.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from voice_os.folders import OPEN_SECONDS, _shown, _spawn
from voice_os.options import KIND_FOLDER, Option, OptionSet, choose, plain_want, spoken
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


def match(phrase: str) -> Match:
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


def _spoken_form(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


def _model(ctx: Any) -> Any:
    from voice_os.choose import _model as model_of

    return model_of(ctx)


def _pick(arguments: dict[str, str], ctx: Any) -> tuple[OptionSet, Option, str] | str:
    want = arguments["want"]
    home = _home(ctx)
    options = folder_options(home)
    if not options:
        return "I found no folders on your desktop or in your home folder."
    from voice_os.choose import _shares_options

    model = _model(ctx)
    ctx.cancel.check()
    picked = choose(options, want, model, share_options=_shares_options(model))
    ctx.cancel.check()
    if isinstance(picked, str):
        return f"No folder name I can see fits {want}. Say what is on my desktop to hear the names."
    found = OptionSet(0, "", "your folders", KIND_FOLDER, "folders", "folders", tuple(options))
    ctx.notes[NOTE] = found
    ctx.notes[CHOICE] = (found, picked.option)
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
    process = (ctx.spawn or _spawn)(("thunar", str(real)))
    if process is not None:
        ctx.cancel.track(process)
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
    ctx.notes[NOTE] = found
    ctx.notes["options_said"] = min(5, len(options))
    ctx.notes[DONE_NOTE] = f"{len(options)} folders read inside {folder.name}"
    return spoken(found) + " Say open number one, or open the second one."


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
        PackCapability("find_folder", 0, frozenset({"want"}), run_find_folder, verify_done, _valid_want,
                       lambda arguments: f"Find the folder for {arguments.get('want', '')}.", timeout_s=60.0,
                       private=True),
        PackCapability("open_folder_for", 1, frozenset({"want"}), run_open_folder_for, verify_done, _valid_want,
                       lambda arguments: f"Open the folder for {arguments.get('want', '')}.", timeout_s=70.0,
                       private=True),
        PackCapability("list_subfolders", 0, frozenset({"name"}), run_list_subfolders, verify_done, _valid_name,
                       lambda arguments: f"List the folders inside {arguments.get('name', '')}.", timeout_s=10.0,
                       private=True),
    ),
    match=match,
    phrases=lambda: ("which folder has my projects", "open the folder for my projects", "what is inside lab projects",
                     "where do i keep my notes"),
    commands="which folder has my <what> | open the folder for my <what> | what is inside <folder>",
)
