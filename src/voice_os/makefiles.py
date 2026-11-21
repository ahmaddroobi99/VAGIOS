"""New folders and text files in your home folders: "create a folder called aios test in my home directory",
then "create a text file inside it" (or "… called notes dot txt inside it saying hello").

Tier 1, because nothing that exists is changed: a folder is made only where none of that name exists
(mkdir without exist_ok) and a file only with O_CREAT|O_EXCL|O_NOFOLLOW, mode 600. Places: your home folder or
one of the folders voice_os.folders names, or "it", the folder made just before in this session. Names are
plain words (spoken "dash", "underscore" and "dot" become - _ .), joined with "-", never hidden, never a path.
Verified by what is on disk afterwards: the folder exists as a directory; the file exists with exactly the
bytes written. A file whose text cannot be written (a full disk) is removed again, and why is kept for the check and
the audit log (WRITE_PROBLEM): the kind of error and its errno name, never a path.
"""

from __future__ import annotations

import errno
import os
import re
from pathlib import Path
from typing import Any, NamedTuple

from voice_os.files import is_secret
from voice_os.folders import FOLDERS
from voice_os.authgate import require

MAX_NAME = 64
MAX_TEXT = 2000
# The most characters a saved summary file holds; longer summaries are cut there, and the preview and reply say so.
MAX_SUMMARY = MAX_TEXT * 10
# Why the last file could not be written, for verify_made and so the audit log ("write failed: OSError ENOSPC, file
# removed"). A note of this session only (voice_os.contextstore does not keep it).
WRITE_PROBLEM = "write_problem"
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


def _write_new(target: Path, data: bytes) -> tuple[OSError | None, bool]:
    """Make ``target`` (O_CREAT|O_EXCL|O_NOFOLLOW, mode 600) and write ``data`` through that one descriptor, flushed
    to disk: (None, False) when it is written. When the write fails, the file this call made is removed again, so a
    full disk never leaves an empty or half-written file: (the error, True), or (the error, False) when it could not
    be removed or the name is no longer that file. The open's own errors (FileExistsError first) are raised."""
    require("file_write", "makefiles._write_new")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    made = os.fstat(fd)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as failed:
        try:
            now = os.lstat(target)
            if (now.st_dev, now.st_ino) != (made.st_dev, made.st_ino):
                return failed, False
            os.unlink(target)
        except OSError:
            return failed, False
        return failed, True
    return None, False


def _write_failed(name: str, place: Path, failed: OSError, removed: bool, ctx: Any) -> str:
    """What is said, and kept for the check, when a new file's text could not be written."""
    code = errno.errorcode.get(failed.errno, f"errno {failed.errno}") if failed.errno is not None else "no errno"
    ctx.notes[WRITE_PROBLEM] = f"write failed: {type(failed).__name__} {code}, file {'removed' if removed else 'left'}"
    why = failed.strerror or "the write failed"
    if removed:
        return f"I could not write {name}: {why}. I removed the unfinished file, so nothing was saved."
    return (f"I could not write {name}: {why}, and I could not remove the unfinished file from "
            f"{place.name or 'your home folder'}, so it may be empty or cut short.")


def _file_name(words: str) -> str:
    """The file a spoken name makes: plain words joined with "-", ".txt" added when there is no extension; "" when the
    words make no plain name."""
    name = spoken_name(words)
    if name.endswith("-txt"):
        # "robotics summary txt" (the live planner, 2026-11-01) is robotics-summary.txt.
        name = name[:-4]
    if name and "." not in name:
        name += ".txt"
    return name


def _new_folder(target: Path) -> None:
    """Make the folder ``target`` (never one that exists): the effect guard's file_write primitive."""
    require("file_write", "makefiles._new_folder")
    target.mkdir()


def run_create_folder(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("made", None)
    ctx.notes.pop(WRITE_PROBLEM, None)
    name = spoken_name(arguments["name"])
    if not name:
        return "Say a plain name for the folder: letters, numbers, dash or underscore."
    place, problem = _place(arguments["where"], ctx)
    if place is None:
        return problem
    target = place / name
    ctx.cancel.check()
    try:
        _new_folder(target)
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
    ctx.notes.pop(WRITE_PROBLEM, None)
    name = _file_name(arguments["name"])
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
        failed, removed = _write_new(target, data)
    except FileExistsError:
        return f"There is already a file called {name} there, so I changed nothing."
    except OSError as error:
        return f"I could not make the file: {error.strerror or error}."
    if failed is not None:
        return _write_failed(name, place, failed, removed, ctx)
    ctx.notes["made"] = ("file", str(target), data.decode("utf-8"))
    what = f" with {len(text.split())} words" if text else ", empty"
    return f"Made the file {name} in {place.name or 'your home folder'}{what}."


def already_made(capability: str, arguments: dict[str, str], ctx: Any) -> tuple[bool | None, str]:
    """After a restart cut off a create_folder or create_file step (voice_os.longtask): whether what it makes is there
    now (True), is not there in a folder that is (False), or cannot be told (None), and what was seen. Nothing is
    made or changed here. "it" (the folder made just before) is only known while this session's note of it is."""
    folder = capability == "create_folder"
    name = spoken_name(arguments.get("name", "")) if folder else _file_name(arguments.get("name", ""))
    where = arguments.get("where", "")
    made = ctx.notes.get("made_folder") if where in {"it", "there", "that folder", "the new folder"} else None
    if not name or (made is None and where not in FOLDERS):
        return None, ""
    place = Path(str(made)) if made is not None else (_home(ctx) / FOLDERS[where] if FOLDERS[where] else _home(ctx))
    if not place.is_dir() or place.is_symlink():
        return None, ""
    target = place / name
    kind = "folder" if folder else "file"
    shown = place.name or "your home folder"
    if os.path.lexists(target):
        right = target.is_dir() if folder else target.is_file()
        return (True, f"the {kind} {name} is in {shown} now") if right and not target.is_symlink() else (None, "")
    return False, f"there is no {kind} {name} in {shown}"


def verify_made(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    made = ctx.notes.get("made")
    if not isinstance(made, tuple):
        problem = ctx.notes.get(WRITE_PROBLEM)
        return False, problem if isinstance(problem, str) and problem else "nothing made"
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


class _Kept(NamedTuple):
    """A summary "save the summaries" would write, and whether it was made before the request that saves it: by an
    earlier goal or task, or, for a task that made none of its own, at all."""

    name: str
    summary: str
    url: str
    earlier: bool


def _gathered(ctx: Any) -> list[_Kept]:
    """The summaries "save the summaries" writes. Inside a task (an autopilot plan, a task of several steps) only the
    ones that task made (voice_os.report.add_to_report notes the task), so a new research goal never saves those of
    an earlier goal, kept in the session or remembered from before a restart. A single command takes every kept
    summary, those an earlier goal or task made marked as earlier; a task that made none of its own takes every kept
    one, all of them earlier. The preview says how many are earlier."""
    from voice_os.report import report_entries, report_task, task_now

    kept = ctx.notes.get("reports")
    valid = [entry for entry in kept if isinstance(entry, (tuple, list)) and len(entry) >= 2] if isinstance(
        kept, (list, tuple)) else []
    task = task_now(ctx)
    own = [entry for entry in valid if task and report_task(entry) == task]
    chosen = own or valid
    reports = [_Kept(name, summary, url, not own and bool(task or report_task(entry)))
               for entry, (name, summary, url) in zip(chosen, report_entries(chosen), strict=True)]
    last = ctx.notes.get("summary")
    if not reports and isinstance(last, str) and last:
        reports = [_Kept("Summary", last, str(ctx.notes.get("summary_url") or ""), bool(task))]
    return reports


def _summary_text(reports: list[_Kept]) -> tuple[str, bool]:
    """The text a summary file holds, and whether it was cut at MAX_SUMMARY characters."""
    text = "\n\n".join(f"{kept.name}\n{kept.url or NO_ADDRESS}\n{kept.summary}" for kept in reports)
    return text[:MAX_SUMMARY], len(text) > MAX_SUMMARY


def preview_save_summary(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """What "save the summaries" will write, said before its approval: how many summaries, of which pages, how many
    words, and where; (sentence, False) when there is nothing to save, so no approval is asked."""
    reports = _gathered(ctx)
    if not reports:
        return "There is no summary yet. Open a page and say summarize this page first.", False
    count = len(reports)
    words = sum(len(kept.summary.split()) for kept in reports)
    names = "; ".join(" ".join(str(kept.name).split())[:60] for kept in reports[:5])
    more = f" and {count - 5} more" if count > 5 else ""
    where = arguments.get("where", "documents")
    text, cut = _summary_text(reports)
    kept = f"; only its first {MAX_SUMMARY} characters, about {len(text.split())} words, are kept" if cut else ""
    return (f"The new file {arguments.get('name', 'summary')} in your {where} folder will hold {count} "
            f"summar{'ies' if count != 1 else 'y'} ({names}{more}){_earlier_said(reports)}, about {words} words"
            f"{kept}; nothing is overwritten.", True)


def _earlier_said(reports: list[_Kept]) -> str:
    """How many of the summaries to be saved were made before this request, said in the preview; "" for none."""
    earlier = sum(1 for kept in reports if kept.earlier)
    if not earlier:
        return ""
    if earlier < len(reports):
        return f", including {earlier} from earlier"
    return ", all from earlier" if earlier > 1 else ", from earlier"


def run_save_summary(arguments: dict[str, str], ctx: Any) -> str:
    """The page summaries of this session ("summarize this page") saved as a new text file in a home folder.

    One block per page: its title, its web address, its summary. An address that could not be read when the page
    was summarized (voice_os.pagecontrol.read_address) is written as NO_ADDRESS and said, never made up.
    """
    ctx.notes.pop("made", None)
    ctx.notes.pop(WRITE_PROBLEM, None)
    reports = _gathered(ctx)
    if not reports:
        return "There is no summary yet. Open a page and say summarize this page first."
    missing = sum(1 for kept in reports if not kept.url)
    text, cut = _summary_text(reports)
    data = (text + "\n").encode("utf-8")
    place, problem = _place(arguments["where"], ctx)
    if place is None:
        return problem
    ctx.cancel.check()
    # One open makes the file and writes its text (O_EXCL, never over anything). A name already taken (the same
    # research saved again) gets the next free number.
    for number in range(1, 10):
        name = _file_name(arguments["name"] if number == 1 else f"{arguments['name']} {number}")
        if not name:
            return "Say a plain name for the file: letters, numbers, dash or underscore."
        try:
            failed, removed = _write_new(place / name, data)
        except FileExistsError:
            continue
        except OSError as error:
            return f"I could not make the file: {error.strerror or error}."
        if failed is not None:
            return _write_failed(name, place, failed, removed, ctx)
        break
    else:
        return f"There is already a file called {name} there, so I changed nothing."
    path = place / name
    ctx.notes["made"] = ("file", str(path), data.decode("utf-8"))
    count = len(reports)
    made = f"Made the file {path.name} in {path.parent.name} with {count} summar{'ies' if count != 1 else 'y'}"
    kept = f" Only its first {MAX_SUMMARY} characters were kept." if cut else ""
    if not missing:
        return f"{made} and {'their' if count != 1 else 'its'} web address{'es' if count != 1 else ''}.{kept}"
    if missing == count:
        return (f"{made}. {'Their web addresses' if count != 1 else 'Its web address'} could not be read, so the file "
                f"has none.{kept}")
    return f"{made}. The web address of {missing} could not be read, so the file does not have it.{kept}"
