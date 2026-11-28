"""What Voice OS remembers, said and forgotten by voice, and "it" after a restart: "what do you remember (about this
task)", "forget that", "that is wrong", "clear this task context", "forget this project", "no the folder is …",
"open it again", "summarize it".

What is remembered is the task context of voice_os.contextstore: the session's notes on its allowlist, written
through to state/context.sqlite3 by the window. Capabilities, each tier computed here:

- recall_context (0): what is remembered, newest first, from the session and from the file (which items the file
  holds is read from it), what the session alone holds (options read, what you like, a move to undo), and, for the
  whole memory, the last actions from the audit log (voice_os.recall). An item last changed more than a day ago says
  its day ("from Sunday"). Private: the reply names titles and folders, so the audit log keeps only its length.
- forget_last (2): the newest remembered item, from the session and the file, and the same file or folder wherever
  another item names it (the file opened is also the file in use). For the page summaries, only the newest summary:
  the rest of the report stays.
- correct_wrong_memory (2), "that is wrong": forget_last, then asks what to remember instead.
- clear_task_context (2): the items of this task (contextstore.ContextStore.current_task), from both.
  "forget the context" (voice_os.fileagent) forgets everything, both too.
- forget_project_context (2), "forget this project": every item of the project in use (its scope, Phase 8
  REQ-P8-005.4), from both; another project's are left. With no project in use nothing is forgotten.

  These four ask first (tier 2 since I-8 of C1 §5.3; Ahmad, 2026-11-16: an irreversible forget requires explicit
  authorization). Each says what it will forget (its preview: the items as "what do you remember" names them, an
  item the sanitizer refused by its label only) and waits for "approve"; with nothing to forget it asks nothing.
  The approval is bound to the items previewed: their fingerprint (contextstore.fingerprint) is bound as the step's
  ``items`` argument before the question, and a forget whose items changed since, or that carries none, forgets
  nothing (contextstore.FORGET_CHANGED).
- correct_remembered_place (0), "no the folder is …", "use the … folder": the folder in use becomes the one visible
  folder of that spoken name (voice_os.folderpick.correction_folder); with none or several, nothing changes.
- open_again (1): the page or the file opened last, opened again through the paths that opened it: the page by its
  remembered address in a new Firefox tab, checked by its title (or, for a page whose title is not the result's, by
  the address Firefox then shows), as voice_os.pagecontrol opens a result it read from the site; the file through
  voice_os.fileagent.open_in_editor, checked by a window title. Bound before anything runs: "it" with both a page and
  a file remembered for this task is asked about, never guessed; nothing remembered, an item that expired, a page
  whose address was not read or a file that is gone are said, and nothing opens.
- summarize_it (0): "summarize this page", once the page in front is the page opened last; otherwise it says which
  page is in front and nothing is read.

Forgetting changes only what Voice OS remembers. The audit log of past actions (state/audit.jsonl) is kept, and the
replies say so.
"""

from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from voice_os.contextstore import (
    BY_NAME,
    FORGET_BOUND,
    FORGET_CHANGED,
    OPENED_FILE,
    OPENED_PAGE,
    RETENTION_SAID,
    fingerprint,
    forget_arguments_ok,
    forget_changed,
)
from voice_os.options import remember_place
from voice_os.cloudsend import BOUND as SENDS_BOUND, route_tier, sends_binder
from voice_os.packs import Match, Pack, PackCapability

RECALL = "recall_context"
FORGET_LAST = "forget_last"
CORRECT_WRONG = "correct_wrong_memory"
CLEAR_TASK = "clear_task_context"
FORGET_PROJECT = "forget_project_context"
OPEN_AGAIN = "open_again"
SUMMARIZE_IT = "summarize_it"
CORRECT_PLACE = "correct_remembered_place"
DONE_NOTE = "remember_done"
# Marks a forget_last that forgot only the newest part of an item (one page summary of the report).
PART = ":part"
# The window title "open it again" took for the page, checked again by verify.
SHOWN_NOTE = "remember_shown"
# Seconds for a page opened again to show its title; then, once a title changed, for the right one to settle.
OPEN_SECONDS = 15.0
SETTLE_SECONDS = 3.0
# Past actions said with "what do you remember".
HISTORY = 2
KEPT_LOG = "The log of past actions is kept."

_RECALL_ALL = frozenset({"what do you remember", "what are you remembering", "what do you remember so far",
                         "what have you remembered"})
_RECALL_TASK = frozenset({"what do you remember about this task", "what do you remember about the task",
                          "what do you remember for this task", "what do you remember about this"})
_FORGET_LAST = frozenset({"forget that", "forget that one", "forget the last thing",
                          "forget the last thing you remembered"})
_CORRECT_WRONG = frozenset({"that is wrong", "that's wrong"})
_CLEAR_TASK = frozenset({"clear this task context", "clear the task context", "forget this task context",
                         "forget the task context", "clear the context of this task",
                         "forget what you remember about this task"})
_FORGET_PROJECT = frozenset({"forget this project", "forget what you remember about this project"})
# "no the folder is documents" as heard (speech has no comma), or typed with one; "use the documents folder".
_CORRECT_PLACE = re.compile(r"no,? the folder is (?P<named>.+)|use the (?P<used>.+) folder")
_AGAIN = {"open it again": "it", "open that again": "it", "reopen it": "it", "open the page again": "page",
          "open that page again": "page", "open the web page again": "page", "open the file again": "file",
          "open that file again": "file"}
_SUMMARIZE_IT = frozenset({"summarize it", "summarize that", "summarize that page"})
_OWN = frozenset({RECALL, FORGET_LAST, CLEAR_TASK, "recall_activity"})


def match(phrase: str) -> Match:
    if phrase in _RECALL_ALL:
        return RECALL, {"scope": "all"}
    if phrase in _RECALL_TASK:
        return RECALL, {"scope": "task"}
    if phrase in _FORGET_LAST:
        return FORGET_LAST, {}
    if phrase in _CORRECT_WRONG:
        return CORRECT_WRONG, {}
    if phrase in _CLEAR_TASK:
        return CLEAR_TASK, {}
    if phrase in _FORGET_PROJECT:
        return FORGET_PROJECT, {}
    if _CORRECT_PLACE.fullmatch(phrase):
        return CORRECT_PLACE, {"phrase": phrase}
    if phrase in _AGAIN:
        return OPEN_AGAIN, {"what": _AGAIN[phrase]}
    if phrase in _SUMMARIZE_IT:
        return SUMMARIZE_IT, {}
    return None


def _memory(ctx: Any) -> Any:
    return getattr(ctx, "memory", None)


def _page(notes: dict[str, Any]) -> dict[str, str] | None:
    page = notes.get(OPENED_PAGE)
    if isinstance(page, dict) and isinstance(page.get("title"), str) and page["title"]:
        return {"title": page["title"], "url": str(page.get("url") or "")}
    return None


def _file(notes: dict[str, Any]) -> Path | None:
    file = notes.get(OPENED_FILE)
    return Path(file) if isinstance(file, str) and file else None


def _short(title: str) -> str:
    from voice_os.pagecontrol import _short as short

    return short(title)


# ---------------------------------------------------------------------------------------------------------------
# What is remembered


def _session_only(notes: dict[str, Any]) -> list[str]:
    """What the session holds that is never kept on disk."""
    found = []
    options = notes.get("options")
    if options is not None and getattr(options, "options", None):
        found.append(f"the options I read last, from {getattr(options, 'where', 'a list')}")
    likes = notes.get("likes")
    if isinstance(likes, str) and likes:
        found.append(f"what you like: {likes}")
    if notes.get("moved"):
        found.append("the last move, which you can undo")
    return found


def _history(ctx: Any) -> list[str]:
    from voice_os.recall import recent_actions, tail_records

    audit = getattr(ctx, "audit", None)
    if audit is None:
        return []
    records = [record for record in tail_records(audit.path, audit.records) if record.get("capability") not in _OWN]
    return recent_actions(records, datetime.now().astimezone(), HISTORY)


def _apply_correction(phrase: str, notes: dict[str, Any], home: Path) -> str:
    """The folder in use becomes the one visible folder the phrase names; that folder, or "" when none or several
    have the name. Only the session changes here: the step's own write-through (Runtime._run, ContextStore.after)
    remembers it with the step's capability, task and verification."""
    found = _CORRECT_PLACE.fullmatch(" ".join(phrase.lower().split()))
    wanted = (found["named"] or found["used"] or "").strip() if found is not None else ""
    if wanted:
        from voice_os.folderpick import correction_folder

        option = correction_folder(wanted, home)
        if option is None:
            return ""
        # As any new folder does, the correction drops the old folder's file (REQ-P8-005.3).
        remember_place(notes, folder=Path(option.raw))
        return option.raw
    return ""


def run_correct_place(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    home = Path(getattr(ctx, "home", None) or Path.home())
    target = _apply_correction(arguments["phrase"], ctx.notes, home)
    if not target:
        return "I could not find exactly one visible folder with that name, so I left the remembered folder unchanged."
    ctx.notes[DONE_NOTE] = target
    return f"I will use {Path(target).name} as the folder in use."


def verify_correct_place(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = ctx.notes.get(DONE_NOTE)
    if not isinstance(target, str):
        return False, said
    place = ctx.notes.get("place")
    matched = isinstance(place, dict) and place.get("folder") == target and Path(target).is_dir()
    return matched, f"the folder in use is {Path(target).name}"


def run_recall_context(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    memory = _memory(ctx)
    if memory is None:
        return "I keep no memory here."
    memory.expire(ctx.notes)
    about_task = arguments["scope"] == "task"
    entries = memory.ordered(memory.current_task() if about_task else None)
    on_disk = memory.stored()
    # A readable row may still hold the old value while its replacement waits for a write lock.
    # Compare this scope's actual task and cleaned values, not just item names or a global write failure.
    kept = {entry.item for entry in entries
            if entry.kept and on_disk.get(entry.item) == (entry.task, entry.values)}
    parts = []
    for entry in entries:
        said = entry.said()
        if memory.clock() - entry.updated > 24 * 60 * 60:
            day = datetime.fromtimestamp(entry.updated).astimezone().strftime("%A")
            said += f" (from {day})"
        if not entry.kept:
            said += f" (for this session only: {entry.refused or 'it may hold a secret'})"
        elif entry.item not in kept:
            said += " (for this session only: it could not be written)"
        parts.append(said)
    if parts:
        head = "About this task I remember" if about_task else "I remember"
        lines = [f"{head}, newest first: {'; '.join(parts)}."]
        if kept:
            them = "them" if len(kept) > 1 else "it"
            if getattr(memory, "restricted", False):
                # Read-only or dry run (voice_os.policy.persists): the memory file is read, never changed.
                lines.append("This session changes no files, so the memory file is left as it is.")
            else:
                lines.append(f"I keep {them} for {RETENTION_SAID}." if not memory.run_only()
                             else f"I keep {them} for this run only, not in the memory file.")
    else:
        lines = ["I remember nothing about this task." if about_task else "I remember nothing yet."]
    extra = _session_only(ctx.notes)
    if extra:
        lines.append(f"For this session only: {'; '.join(extra)}.")
    if not about_task:
        done = _history(ctx)
        if done:
            lines.append("Lately: " + "; ".join(done) + ".")
    ctx.notes[DONE_NOTE] = f"{len(entries)} remembered, {len(on_disk)} in the file, {len(extra)} for the session only"
    return " ".join(lines)


def verify_done(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, done) if isinstance(done, str) else (False, said)


def _gone_everywhere(ctx: Any, names: list[str]) -> bool:
    memory = _memory(ctx)
    if memory is None:
        return False
    on_disk = memory.stored()
    return not memory.failed and all(name not in memory.entries and name not in on_disk for name in names)


def _forgotten(memory: Any) -> str:
    """"Forgotten", and "for this run only" when the memory is not on disk (the command line keeps its own, and the
    window's file is not changed)."""
    return "Forgotten for this run only" if memory.run_only() else "Forgotten"


def _things(count: int) -> str:
    return f"{count} thing{'' if count == 1 else 's'}"


def _held(ctx: Any) -> list[Any]:
    """What the forgets of the scope in use are bound to: every item remembered for it, as it is now."""
    memory = _memory(ctx)
    return [] if memory is None else memory.ordered()


def _held_project(ctx: Any) -> list[Any]:
    """What "forget this project" is bound to: every item of the project the notes name."""
    memory = _memory(ctx)
    return [] if memory is None else memory.ordered(scope=memory.scope_of(ctx.notes))


def bind_forget(arguments: dict[str, str], ctx: Any) -> str:
    """Before a forget is asked about: the fingerprint of what it would forget from becomes its ``items`` argument,
    so "approve" covers those items as they were previewed and nothing that changed since. Always ""."""
    arguments[FORGET_BOUND] = fingerprint(_held(ctx))
    return ""


def bind_forget_project(arguments: dict[str, str], ctx: Any) -> str:
    arguments[FORGET_BOUND] = fingerprint(_held_project(ctx))
    return ""


def preview_forget_last(_arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """What "forget that" will forget, said before its approval; nothing remembered is said and not asked about."""
    memory = _memory(ctx)
    newest = None if memory is None else memory.newest()
    if newest is None:
        return "I remember nothing, so there is nothing to forget.", False
    said = (memory.would_forget_summary(ctx.notes) if newest.item == "summaries"
            else memory.would_forget([newest.item], ctx.notes))
    return f"I will forget {'; '.join(said)}.", True


def preview_clear_task(_arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    memory = _memory(ctx)
    if memory is None:
        return "I keep no memory here.", False
    entries = memory.ordered(memory.current_task())
    if not entries:
        return "I remember nothing about this task, so there is nothing to clear.", False
    said = memory.would_forget([entry.item for entry in entries], ctx.notes)
    return f"I will forget {_things(len(entries))} I remembered for this task: {'; '.join(said)}.", True


def preview_forget_project(_arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    memory = _memory(ctx)
    if memory is None:
        return "I keep no memory here.", False
    if not str(ctx.notes.get("project", "")).strip():
        return "I do not know which project is current, so nothing was forgotten.", False
    scope = memory.scope_of(ctx.notes)
    entries = memory.ordered(scope=scope)
    if entries:
        return (f"I will forget {_things(len(entries))} I remember for the project {scope}: "
                f"{'; '.join(entry.said() for entry in entries)}."), True
    if memory.expired:
        # Nothing is remembered, but what expired is still known by name ("open it again" says it): that goes.
        return (f"I remember nothing for the project {scope} now. I will forget the names of "
                f"{_things(len(memory.expired))} whose time was up."), True
    return "I remember nothing for this project, so there is nothing to forget.", False


def run_forget_last(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    if forget_changed(arguments, _held(ctx)):
        return FORGET_CHANGED
    memory = _memory(ctx)
    newest = None if memory is None else memory.newest()
    if newest is None:
        return "I remember nothing, so there is nothing to forget."
    if newest.item == "summaries":
        # The newest page summary only: the report's other summaries stay.
        said = memory.forget_summary(ctx.notes)
    else:
        # With it, the same file or folder wherever another item names it ("also …", voice_os.contextstore).
        said = memory.forget([newest.item], ctx.notes)
    refused = memory.not_removed(one=True)
    if refused:
        # Not verified: the file still holds it until a write-through succeeds.
        return f"I forgot {'; '.join(said)} {refused} {KEPT_LOG}"
    ctx.notes[DONE_NOTE] = newest.item + (PART if newest.item in memory.entries else "")
    return f"{_forgotten(memory)}: {'; '.join(said)}. {KEPT_LOG}"


def run_correct_wrong(arguments: dict[str, str], ctx: Any) -> str:
    said = run_forget_last(arguments, ctx)
    # "Forgotten:" or "Forgotten for this run only:"; not a forget the file refused ("I forgot … here, but").
    if said.startswith("Forgotten"):
        return said.replace(f". {KEPT_LOG}", f". What should I remember instead? {KEPT_LOG}")
    return said


def verify_correct_wrong(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return verify_forget_last(arguments, ctx, said)


def verify_forget_last(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    memory = _memory(ctx)
    if not isinstance(done, str) or memory is None:
        return False, said
    name = done.removesuffix(PART)
    if name != done:
        # Only its newest part was forgotten: the rest is in the file as it is in the session.
        if name not in BY_NAME or not memory.written(name, ctx.notes):
            return False, said
        return True, f"the rest of {name} is in the file as in the session"
    if not _gone_everywhere(ctx, [name]):
        return False, said
    return True, f"{name} is in neither the session nor the file"


def run_clear_task(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    if forget_changed(arguments, _held(ctx)):
        return FORGET_CHANGED
    memory = _memory(ctx)
    if memory is None:
        return "I keep no memory here."
    entries = memory.ordered(memory.current_task())
    if not entries:
        return "I remember nothing about this task, so there is nothing to clear."
    said = memory.forget([entry.item for entry in entries], ctx.notes)
    refused = memory.not_removed(one=False)
    if refused:
        return f"I cleared what I remembered for this task: {'; '.join(said)} {refused} {KEPT_LOG}"
    ctx.notes[DONE_NOTE] = ",".join(entry.item for entry in entries)
    run_only = " for this run only" if memory.run_only() else ""
    return f"Cleared{run_only} what I remembered for this task: {'; '.join(said)}. {KEPT_LOG}"


def verify_clear_task(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    names = ctx.notes.get(DONE_NOTE)
    if not isinstance(names, str) or not _gone_everywhere(ctx, names.split(",")):
        return False, said
    return True, f"{names} in neither the session nor the file"


def run_forget_project(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    if forget_changed(arguments, _held_project(ctx)):
        return FORGET_CHANGED
    memory = _memory(ctx)
    if memory is None:
        return "I keep no memory here."
    if not str(ctx.notes.get("project", "")).strip():
        ctx.notes[DONE_NOTE] = ""
        return "I do not know which project is current, so nothing was forgotten."
    scope = memory.scope_of(ctx.notes)
    said = memory.forget_scope(scope, ctx.notes)
    refused = memory.not_removed(one=False)
    if refused:
        return f"I forgot for this project {'; '.join(said) or 'what I remembered'} {refused} {KEPT_LOG}"
    ctx.notes[DONE_NOTE] = scope
    if not said:
        return "I remember nothing for this project, so there is nothing to forget."
    run_only = ", for this run only" if memory.run_only() else ""
    return f"Forgotten for this project{run_only}: {'; '.join(said)}. {KEPT_LOG}"


def verify_forget_project(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    scope = ctx.notes.get(DONE_NOTE)
    memory = _memory(ctx)
    if not isinstance(scope, str) or memory is None:
        return False, said
    if not scope:
        return True, "no project selected; memory unchanged"
    empty = not memory.ordered(scope=scope) and not memory.stored(scope=scope)
    return empty and not memory.failed, f"project scope {scope} is empty"


# ---------------------------------------------------------------------------------------------------------------
# "open it again", "summarize it"


def bind_open_again(arguments: dict[str, str], ctx: Any) -> str:
    """"it" becomes the page or the file opened last; "" when bound, else what to say (nothing is opened)."""
    memory = _memory(ctx)
    if memory is not None:
        memory.expire(ctx.notes)
    page, file = _page(ctx.notes), _file(ctx.notes)
    what = arguments.get("what", "")
    if what == "it" and page is not None and file is not None:
        what = _this_tasks(memory)
        if not what:
            return (f"Do you mean the page {_short(page['title'])}, or the file {file.name}? Say open the page "
                    "again, or open the file again.")
    elif what == "it":
        what = "page" if page is not None else "file" if file is not None else ""
    if not what or (what == "page" and page is None) or (what == "file" and file is None):
        return _missing(memory, what)
    if what == "page" and page is not None and not page["url"]:
        return (f"I did not read the address of {_short(page['title'])} when it opened, so I cannot open it "
                "again. Say read the results, then open it by its number.")
    if what == "file" and file is not None and not file.is_file():
        return f"{file.name} is gone, so I did not open it."
    arguments["what"] = what
    return ""


def _this_tasks(memory: Any) -> str:
    """With a page and a file remembered: the one of them this task opened, when only one is; else ""."""
    if memory is None:
        return ""
    task = memory.current_task()
    mine = [name for name in ("page", "file") if name in memory.entries and memory.entries[name].task == task]
    return mine[0] if len(mine) == 1 else ""


def _missing(memory: Any, what: str) -> str:
    kinds = ("page",) if what == "page" else ("file",) if what == "file" else ("page", "file")
    expired = [memory.expired[kind] for kind in kinds if memory is not None and kind in memory.expired]
    if expired:
        return f"I kept {expired[0]} for {RETENTION_SAID}, and that time is up, so I no longer know it."
    noun = {"page": "page", "file": "file"}.get(what, "page or file")
    return f"I remember no {noun} that I opened, so there is nothing to open again."


def run_open_again(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    ctx.notes.pop(SHOWN_NOTE, None)
    if arguments["what"] not in {"page", "file"}:
        # Bound before it runs (bind_open_again); unbound, nothing is guessed.
        return "Say open the page again, or open the file again."
    if arguments["what"] == "file":
        file = _file(ctx.notes)
        if file is None:
            return "I remember no file that I opened."
        if file.is_file():
            # A file that is gone is not opened, so it is not a use (review r1 C5).
            _used(ctx, "file")
        return _open_file(ctx, file)
    page = _page(ctx.notes)
    if page is None or not page["url"]:
        return "I remember no page address to open again."
    _used(ctx, "page")
    return _open_page(ctx, page)


def _used(ctx: Any, name: str) -> None:
    """The remembered item this step read to act on counts its retention again from now (REQ-P8-005.8,
    voice_os.contextstore.ContextStore.use)."""
    memory = _memory(ctx)
    if memory is not None:
        memory.use([name], ctx.notes)


def _open_file(ctx: Any, file: Path) -> str:
    from voice_os.fileagent import open_in_editor

    if not file.is_file():
        return f"{file.name} is gone, so I did not open it."
    problem = open_in_editor(ctx, file)
    if problem:
        return problem
    remember_place(ctx.notes, file=file)
    ctx.notes[DONE_NOTE] = f"a window's title names {file.name}"
    return f"{file.name} is open again."


def _is_page(expected: str, title: str, before: str | None) -> bool:
    """A Firefox window title shows the remembered page: its page name is the page's title (voice_os.pagecontrol
    same_title), or it changed since before and resembles it as an opened result does. A title that did not change
    must be the page itself: the results page it came from resembles it too ("kalman filter at DuckDuckGo")."""
    from voice_os.pagecontrol import opened_result, page_name, same_title

    if not title:
        return False
    return same_title(expected, page_name(title)) or (title != before and opened_result(expected, title))


def _reported_place(ctx: Any, wid: int, url: str) -> bool:
    """The Bridge add-on reports this window's page at the remembered address (no key is pressed for it)."""
    from voice_os.pagecontrol import same_place, source_link

    reported = getattr(getattr(ctx, "screen", None), "page_address", None)
    if not url or not callable(reported):
        return False
    try:
        link = source_link(str(reported(wid) or ""))
    except Exception:
        return False
    return bool(link) and same_place(url, link)


def _open_page(ctx: Any, page: dict[str, str]) -> str:
    """The page's address in a new Firefox tab, as voice_os.pagecontrol opens a result read from the site, then a
    Firefox window whose title is the page's; a page that names itself otherwise (a document) by the address shown."""
    from voice_os.pagecontrol import _firefox_windows, _focus, _title, page_name, pick_tier, read_address, \
        replay_link, same_place, target_browser
    from voice_os.sites import _spawn

    title, url = page["title"], replay_link(page["url"])
    if not url or pick_tier({"destination": url}) >= 3:
        # Only an https page, by host and path, opens again on "again"; never a file download (s3-download-navigation-tier-1).
        return f"I open only a remembered https page again, so I did not open {_short(title)}."
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return "Firefox is not open. Say open firefox, then open it again."
    windows = [wid, *[other for other in _firefox_windows(desktop) if other != wid]]
    before = {candidate: _title(desktop, candidate) or "" for candidate in windows}
    ctx.cancel.check()
    process = (ctx.spawn or _spawn)(("firefox", "--new-tab", url))
    if process is not None:
        ctx.cancel.track(process)
    end = time.monotonic() + OPEN_SECONDS
    shown: tuple[int, str] | None = None
    changed: tuple[int, str] | None = None
    while time.monotonic() < end and shown is None:
        ctx.cancel.check()
        for candidate in [wid, *_firefox_windows(desktop)]:
            now = _title(desktop, candidate) or ""
            if now and now != before.get(candidate):
                if changed is None:
                    # A title changed: the page has SETTLE_SECONDS to become the remembered one.
                    end = min(end, time.monotonic() + SETTLE_SECONDS)
                changed = (candidate, now)
            if _is_page(title, now, before.get(candidate)):
                shown = (candidate, now)
                break
        else:
            time.sleep(0.15)
    if shown is not None:
        _focus(desktop, shown[0])
        ctx.notes[DONE_NOTE] = f"a Firefox window shows {page_name(shown[1])}"
        ctx.notes[SHOWN_NOTE] = shown[1]
        return f"Opened {_short(page_name(shown[1]))} again."
    if changed is None:
        return f"{_short(title)} did not open again."
    # A document names itself, not the result: the address Firefox shows can still confirm it.
    _focus(desktop, changed[0])
    actual, _why = read_address(ctx, changed[0])
    if actual and same_place(url, actual):
        ctx.notes[DONE_NOTE] = f"the address {actual} is the remembered one"
        return f"Opened {_short(title)} again, at {actual}."
    return f"A different page opened: {_short(page_name(changed[1]))}."


def verify_open_again(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    if not isinstance(done, str):
        return False, said
    if arguments.get("what") == "file":
        return said.endswith(" is open again."), done
    if done.startswith("the address"):
        return said.startswith("Opened "), done
    page = _page(ctx.notes)
    shown = ctx.notes.get(SHOWN_NOTE)
    active = ctx.desktop.active_window()
    title = "" if active is None else str(active.title or "")
    # The window in front still shows the title the run took for the page.
    return page is not None and said.startswith("Opened ") and isinstance(shown, str) and title == shown, title


def bind_summarize_it(_arguments: dict[str, str], ctx: Any) -> str:
    """"it" is the page opened last: summarized only while it is the page in front, by its title or by the address
    the Bridge add-on reports for it."""
    from voice_os.pagecontrol import _title, page_name, target_browser

    memory = _memory(ctx)
    if memory is not None:
        memory.expire(ctx.notes)
    page = _page(ctx.notes)
    if page is None:
        return ("I remember no page that I opened, so I do not know which page you mean. Say summarize this page "
                "for the page in front.")
    wid = target_browser(ctx.desktop)
    front = (_title(ctx.desktop, wid) or "") if wid is not None else ""
    if wid is None or not front:
        return f"Firefox is not open, so {_short(page['title'])} is not in front. Say open it again first."
    if not _is_page(page["title"], front, front) and not _reported_place(ctx, wid, page["url"]):
        return (f"The page in front is {_short(page_name(front))}, not {_short(page['title'])}, the page I opened "
                "last. Say open it again first, or summarize this page.")
    return ""


def run_summarize_it(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.codehelp import run_summarize_page

    return run_summarize_page(arguments, ctx)


def verify_summarize_it(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    from voice_os.codehelp import verify_summarize_page

    return verify_summarize_page(arguments, ctx, said)


PACK = Pack(
    name="remembered context",
    capabilities=(
        PackCapability(
            name=RECALL,
            tier=0,
            arguments=frozenset({"scope"}),
            run=run_recall_context,
            verify=verify_done,
            valid=lambda arguments: set(arguments) == {"scope"} and arguments["scope"] in {"all", "task"},
            goal=lambda arguments: ("Say what I remember about this task." if arguments.get("scope") == "task"
                                          else "Say what I remember."),
            timeout_s=5.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="none",
            expects="What Voice OS remembers is said.",
            retry_limit=0,
            effects=frozenset(),
            category="persistent-memory", rollback="", reversible="yes",
        ),
        PackCapability(
            name=FORGET_LAST,
            # Tier 2 since I-8: it says what it will forget and waits for "approve".
            tier=2,
            arguments=frozenset(),
            run=run_forget_last,
            verify=verify_forget_last,
            valid=forget_arguments_ok,
            preview=preview_forget_last,
            bind=bind_forget,
            bound_arguments=frozenset({FORGET_BOUND}),
            goal=lambda _arguments: "Forget the last thing I remembered.",
            timeout_s=5.0,
            # What was forgotten is named in the reply: the audit log keeps its length only.
            private=True,
            idempotent=False,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="The newest remembered item is gone from the session and the file.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="no",
        ),
        PackCapability(
            name=CLEAR_TASK,
            # Tier 2 since I-8: it says what it will forget and waits for "approve".
            tier=2,
            arguments=frozenset(),
            run=run_clear_task,
            verify=verify_clear_task,
            valid=forget_arguments_ok,
            preview=preview_clear_task,
            bind=bind_forget,
            bound_arguments=frozenset({FORGET_BOUND}),
            goal=lambda _arguments: "Forget what I remembered for this task.",
            timeout_s=5.0,
            # What was forgotten is named in the reply: the audit log keeps its length only.
            private=True,
            idempotent=False,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="The task's remembered items are gone from the session and the file.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="no",
        ),
        PackCapability(
            name=CORRECT_WRONG,
            # Tier 2 since I-8: it says what it will forget and waits for "approve".
            tier=2,
            arguments=frozenset(),
            run=run_correct_wrong,
            verify=verify_correct_wrong,
            valid=forget_arguments_ok,
            preview=preview_forget_last,
            bind=bind_forget,
            bound_arguments=frozenset({FORGET_BOUND}),
            goal=lambda _arguments: "Correct the last thing I remembered.",
            timeout_s=5.0,
            # What was forgotten is named in the reply: the audit log keeps its length only.
            private=True,
            idempotent=False,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="The newest remembered item is gone from the session and the file.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="no",
        ),
        PackCapability(
            name=FORGET_PROJECT,
            # Tier 2 since I-8: it says what it will forget and waits for "approve".
            tier=2,
            arguments=frozenset(),
            run=run_forget_project,
            verify=verify_forget_project,
            valid=forget_arguments_ok,
            preview=preview_forget_project,
            bind=bind_forget_project,
            bound_arguments=frozenset({FORGET_BOUND}),
            goal=lambda _arguments: "Forget what I remember for this project.",
            timeout_s=5.0,
            # What was forgotten is named in the reply: the audit log keeps its length only.
            private=True,
            idempotent=False,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="Nothing remembered for the current project is left in the session or the file.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="no",
        ),
        PackCapability(
            name=CORRECT_PLACE,
            tier=0,
            arguments=frozenset({"phrase"}),
            run=run_correct_place,
            verify=verify_correct_place,
            valid=lambda arguments: set(arguments) == {"phrase"} and bool(arguments["phrase"]),
            goal=lambda arguments: f"Correct the remembered folder using '{arguments.get('phrase', '')}'.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="The folder in use is the one named.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="partial",
        ),
        PackCapability(
            name=OPEN_AGAIN,
            tier=1,
            arguments=frozenset({"what"}),
            run=run_open_again,
            verify=verify_open_again,
            valid=lambda arguments: set(arguments) == {"what"} and arguments["what"] in {"it", "page", "file"},
            goal=lambda arguments: {"page": "Open the page I opened last again.",
                                          "file": "Open the file I opened last again."}.get(
                                              arguments.get("what", ""), "Open what I opened last again."),
            timeout_s=25.0,
            idempotent=False,
            bind=bind_open_again,
            verify_level="effect",
            method="subprocess",
            target_kind="site",
            expects="The remembered {what} is open again, in front.",
            retry_limit=0,
            effects=frozenset({"clipboard", "keys", "network", "pointer", "spawn"}),
            category="browser-navigation", rollback="", reversible="yes",
        ),
        PackCapability(
            name=SUMMARIZE_IT,
            tier=0,
            arguments=frozenset(),
            run=run_summarize_it,
            verify=verify_summarize_it,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Summarize the page I opened last.",
            timeout_s=170.0,
            idempotent=False,
            private=True,
            bind=sends_binder(SUMMARIZE_IT, bind_summarize_it),
            verify_level="self_reported",
            method="model",
            target_kind="tab",
            expects="A summary of the remembered page, in front, is said.",
            retry_limit=0,
            tier_of=route_tier,
            bound_arguments=SENDS_BOUND,
            effects=frozenset({"clipboard", "cloud_send", "keys", "pointer"}),
            category="search-information", rollback="", reversible="partial",
        ),
    ),
    match=match,
    # Speakable words only (the small model drops a word it does not know): a folder's name is not a grammar word, so
    # the corrections are in the planner's commands below, not here.
    phrases=lambda: ("what do you remember", "what do you remember about this task", "forget that", "that is wrong",
                     "clear this task context", "forget this project", "open it again", "open the page again",
                     "open the file again", "summarize it"),
    commands=("what do you remember | what do you remember about this task | forget that | that is wrong | "
              "clear this task context | "
            "forget this project | no the folder is <name> | use the <name> folder | open it again | "
            "open the page again | open the file again | summarize it"),
)
