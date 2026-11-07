"""New folders and text files in your home folders: "create a folder called aios test in my home directory",
then "create a text file inside it" (or "… called notes dot txt inside it saying hello").

Tier 1, because nothing that exists is changed: a folder is made only where none of that name exists
(mkdir without exist_ok) and a file only with O_CREAT|O_EXCL|O_NOFOLLOW, mode 600. Places: your home folder or
one of the folders voice_os.folders names, or "it", the folder made just before in this session. Names are
plain words (spoken "dash", "underscore" and "dot" become - _ .), joined with "-", never hidden, never a path.
Verified by what is on disk afterwards: the folder exists as a directory; the file exists with exactly the
bytes written.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from voice_os.files import is_secret
from voice_os.folders import FOLDERS

MAX_NAME = 64
MAX_TEXT = 2000
# The line written in a saved summary where the page's web address could not be read.
NO_ADDRESS = "(web address not read)"
_SPOKEN = (("dash", "-"), ("underscore", "_"), ("dot", "."))


def spoken_name(words: str) -> str:
    """ "aios test" → "aios-test"; "notes dot txt" → "notes.txt"; "" when the result is not a plain name."""
    text = " ".join(words.split())
    for spoken, mark in _SPOKEN:
        text = re.sub(rf"\s*\b{spoken}\b\s*", mark, text)
    name = "-".join(text.split())
    if not name or len(name) > MAX_NAME or name.startswith((".", "-")) or not re.fullmatch(r"[a-z0-9._-]+", name):
        return ""
    if ".." in name or is_secret(Path(name)):
        return ""
    return name


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def _place(where: str, ctx: Any) -> tuple[Path | None, str]:
    home = _home(ctx)
    if where in {"it", "there", "that folder", "the new folder"}:
        made = ctx.notes.get("made_folder")
        if not made:
            return None, "Say which folder first: no folder was made in this session."
        path = Path(str(made))
        return (path, "") if path.is_dir() and not path.is_symlink() else (None, "The folder made earlier is gone.")
    if where not in FOLDERS:
        return None, "I can only make things in your home folder or one of its folders."
    path = home / FOLDERS[where] if FOLDERS[where] else home
    return (path, "") if path.is_dir() else (None, f"You have no {where} folder.")


def run_create_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("made", None)
    name = spoken_name(arguments["name"])
    if not name:
        return "Say a plain name for the folder: letters, numbers, dash or underscore."
    place, problem = _place(arguments["where"], ctx)
    if place is None:
        return problem
    target = place / name
    ctx.cancel.check()
    try:
        target.mkdir()
    except FileExistsError:
        return f"There is already something called {name} there, so I made nothing."
    except OSError as error:
        return f"I could not make the folder: {error.strerror or error}."
    ctx.notes["made_folder"] = str(target)
    ctx.notes["made"] = ("folder", str(target), "")
    where = "your home folder" if place == _home(ctx) else place.name
    return f"Made the folder {name} in {where}."


def run_create_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("made", None)
    name = spoken_name(arguments["name"])
    if name.endswith("-txt"):
        # "robotics summary txt" (the live planner, 2026-11-01) is robotics-summary.txt.
        name = name[:-4]
    if name and "." not in name:
        name += ".txt"
    if not name:
        return "Say a plain name for the file: letters, numbers, dash or underscore."
    # "-" is "no text" (an argument may not be empty): the file is made empty.
    given = arguments.get("text", "-")
    text = "" if given == "-" else " ".join(given.split())[:MAX_TEXT]
    data = (text + "\n").encode("utf-8") if text else b""
    place, problem = _place(arguments["where"], ctx)
    if place is None:
        return problem
    target = place / name
    ctx.cancel.check()
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        return f"There is already a file called {name} there, so I changed nothing."
    except OSError as error:
        return f"I could not make the file: {error.strerror or error}."
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    ctx.notes["made"] = ("file", str(target), data.decode("utf-8"))
    what = f" with {len(text.split())} words" if text else ", empty"
    return f"Made the file {name} in {place.name or 'your home folder'}{what}."


def verify_made(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    made = ctx.notes.get("made")
    if not isinstance(made, tuple):
        return False, "nothing made"
    kind, raw, content = made
    path = Path(raw)
    if kind == "folder":
        ok = path.is_dir() and not path.is_symlink()
        return ok and said.startswith("Made the folder"), f"folder {'exists' if ok else 'missing'}"
    try:
        same = path.is_file() and not path.is_symlink() and path.read_bytes() == content.encode("utf-8")
    except OSError:
        same = False
    return same and said.startswith("Made the file"), f"file bytes {'match' if same else 'differ'}"


def _gathered(ctx: Any) -> list[tuple[str, str, str]]:
    """The summaries "save the summaries" writes. Inside a task (an autopilot plan, a task of several steps) only the
    ones that task made (voice_os.report.add_to_report notes the task), so a new research goal never saves those of
    an earlier goal, kept in the session or remembered from before a restart. A single command, or a task that made
    none of its own, takes every kept summary."""
    from voice_os.report import report_entries, report_task, task_now

    kept = ctx.notes.get("reports")
    kept = kept if isinstance(kept, (list, tuple)) else []
    task = task_now(ctx)
    own = [entry for entry in kept if task and report_task(entry) == task]
    reports = report_entries(own or kept)
    last = ctx.notes.get("summary")
    if not reports and isinstance(last, str) and last:
        reports = [("Summary", last, str(ctx.notes.get("summary_url") or ""))]
    return reports


def preview_save_summary(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """What "save the summaries" will write, said before its approval: how many summaries, of which pages, how many
    words, and where; (sentence, False) when there is nothing to save, so no approval is asked."""
    reports = _gathered(ctx)
    if not reports:
        return "There is no summary yet. Open a page and say summarize this page first.", False
    count = len(reports)
    words = sum(len(summary.split()) for _name, summary, _url in reports)
    names = "; ".join(" ".join(str(name).split())[:60] for name, _summary, _url in reports[:5])
    more = f" and {count - 5} more" if count > 5 else ""
    where = arguments.get("where", "documents")
    return (f"The new file {arguments.get('name', 'summary')} in your {where} folder will hold {count} "
            f"summar{'ies' if count != 1 else 'y'} ({names}{more}), about {words} words; nothing is overwritten.",
            True)


def run_save_summary(arguments: dict[str, str], ctx: Any) -> str:
    """The page summaries of this session ("summarize this page") saved as a new text file in a home folder.

    One block per page: its title, its web address, its summary. An address that could not be read when the page
    was summarized (voice_os.pagecontrol.read_address) is written as NO_ADDRESS and said, never made up.
    """
    reports = _gathered(ctx)
    if not reports:
        ctx.notes.pop("made", None)
        return "There is no summary yet. Open a page and say summarize this page first."
    missing = sum(1 for _name, _summary, url in reports if not url)
    text = "\n\n".join(f"{name}\n{url or NO_ADDRESS}\n{summary}" for name, summary, url in reports)[:MAX_TEXT * 10]
    made = run_create_file({"name": arguments["name"], "where": arguments["where"], "text": "-"}, ctx)
    # A name already taken (the same research saved again) gets the next free number: never overwritten.
    for number in range(2, 10):
        if ctx.notes.get("made") or not made.startswith("There is already"):
            break
        made = run_create_file({"name": f"{arguments['name']} {number}", "where": arguments["where"], "text": "-"}, ctx)
    record = ctx.notes.get("made")
    if not isinstance(record, tuple):
        return made
    path = Path(record[1])
    data = (text + "\n").encode("utf-8")
    # The file was just made empty by this step (O_EXCL); its content is written through the same descriptor rules.
    fd = os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    ctx.notes["made"] = ("file", str(path), data.decode("utf-8"))
    count = len(reports)
    made = f"Made the file {path.name} in {path.parent.name} with {count} summar{'ies' if count != 1 else 'y'}"
    if not missing:
        return f"{made} and {'their' if count != 1 else 'its'} web address{'es' if count != 1 else ''}."
    if missing == count:
        return f"{made}. {'Their web addresses' if count != 1 else 'Its web address'} could not be read, so the file has none."
    return f"{made}. The web address of {missing} could not be read, so the file does not have it."
