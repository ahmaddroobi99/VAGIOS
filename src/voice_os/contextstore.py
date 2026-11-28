"""What Voice OS remembers about the work in hand, kept on disk so "it", "that summary" and "open it again" mean the
same thing after a restart.

Three kinds of memory, kept apart:

- Session memory: ``Runtime.notes``, in memory, as before. Capabilities leave what they found there.
- Task context (this module): the notes on an allowlist (ITEMS) that still mean something after a restart: the folder
  and file in use, the last web search and its result titles, the page and the file last opened, the page summaries,
  and the file or folder last made. After every step the runtime runs, each item whose notes changed is cleaned by
  one sanitizer and written through to ``state/context.sqlite3`` with the task it belongs to, when it was remembered
  and when it expires (RETENTION_SECONDS after its last change or its last use by a step that read it, READS; each
  page summary RETENTION_SECONDS after it was made or last read, by a time kept with it in the file only). While a
  task of several steps runs, nothing a step of it read expires. The window restores them at start (a search made
  before the restart only as information, which never chooses a pick); the command line keeps them in memory, as it
  keeps tasks.
- Execution history: ``state/audit.jsonl`` (voice_os.audit, voice_os.recall). It is read, never copied here.

Never kept: window ids, the undo of a file move (the file operations keep their own journal), page text, dictated
words, and anything that looks secret. The sanitizer (clean_text, clean_path, clean_link) refuses text with a key,
token, password, cookie, secret environment variable, private key or credential-bearing address in it (the patterns
of voice_os.llm.scrub and _SECRET_VALUE below), keeps a web address only as voice_os.pagecontrol.source_link
rewrites it (no user name or password, no private query values) and refuses a path that voice_os.files.is_secret
flags in any part, or that passes through a hidden folder. An item the sanitizer refuses stays in the session only
and is deleted from the file, so an older value of it never lingers there.

The file is mode 600 in a 700 folder (voice_os.paths), opened with ``PRAGMA secure_delete=ON`` so a forgotten value
is overwritten with zeros in the file, not only unlinked from its table, carries a schema version
(``PRAGMA user_version``), and changes in one short transaction per step. A file SQLite cannot read, or whose
version is unknown, is renamed ``context.sqlite3.corrupt-<UTC time>`` (voice_os.paths.set_aside) and an empty one
started; ``problem`` says so, and the actor says it once.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.parse
from datetime import datetime, timezone
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from voice_os.paths import SET_ASIDE_SECONDS, open_private, prune_set_aside, set_aside, set_aside_copies, write_private
from voice_os.sessiononly import session_copy
from voice_os.authgate import require

if TYPE_CHECKING:
    from voice_os.files import ApprovedRoot
    from voice_os.report import AgentSettings

# How long a remembered item is kept after its last change or use. A week covers "yesterday's task" and the weekend.
RETENTION_SECONDS = 7 * 24 * 3600.0
RETENTION_SAID = "7 days"
SCHEMA = 2
# Notes this module adds: the page and the file last opened, for "open it again".
OPENED_PAGE = "opened_page"
OPENED_FILE = "opened_file"
MAX_TEXT = 300
MAX_SUMMARY = 6000
MAX_PATH = 1024
MAX_TITLES = 20
MAX_REPORTS = 20
# Steps that open a search result: a page whose title (and, when read, address) the step confirmed.
PAGE_PICKS = frozenset({"pick_result", "open_option"})
# The steps that read a remembered item to act on it, by item (REQ-P8-005.8): when one runs, the item's retention
# counts again from then, and while a task of several steps runs nothing a step of it read expires (ContextStore.use).
# Only steps that read the item whatever their arguments are here (each checked in its code); one whose item depends
# on its arguments says itself what it read (voice_os.remember.run_open_again).
READS: dict[str, frozenset[str]] = {
    "place": frozenset({"main_file", "open_file_here", "project_tech", "search_docs"}),
    "summaries": frozenset({"read_report", "save_report", "save_summary_file"}),
}

# Shapes of secrets beyond voice_os.llm.scrub's key shapes: a named secret with a value ("password: …", "token is
# …"), a cookie or bearer header, a user name and password inside an address, a private key block, a JSON web token,
# and cloud and chat tokens by their prefixes.
_SECRET_VALUE = re.compile(
    r"\b(?:pass(?:word|wd|phrase)?|pwd|secret|tokens?|api[_ -]?keys?|access[_ -]?keys?|private[_ -]?keys?|"
    r"client[_ -]?secret|auth(?:orization)?|bearer|cookies?|session[_ -]?(?:id|key|token))\b\s*(?:[:=]|\bis\b)\s*\S+"
    r"|\b(?:set-)?cookie\s*:|\bbearer\s+[A-Za-z0-9._~+/=-]{12,}"
    r"|[a-z][a-z0-9+.-]*://[^\s/@]*:[^\s/@]*@"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\."
    r"|\b(?:AKIA[0-9A-Z]{16}|github_pat_[A-Za-z0-9_]{20,}|gh[opsu]_[A-Za-z0-9]{20,}|xox[abprs]-[A-Za-z0-9-]{10,})",
    re.IGNORECASE,
)
# An environment variable that names a secret, with its value: "AWS_SECRET_ACCESS_KEY=…", "GITHUB_TOKEN = …".
_SECRET_ENV = re.compile(r"\b[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|COOKIE|CREDENTIALS?)[A-Z0-9_]*"
                         r"\s*=\s*\S+")


def clean_text(value: Any, limit: int = MAX_TEXT) -> str:
    """``value`` as text fit to keep on disk, or "" when it must not be kept: not text, empty, longer than ``limit``
    (refused, never cut), with control characters, or with anything shaped like a secret. voice_os.llm.scrub must
    leave it unchanged: text it would scrub held a key."""
    from voice_os.llm import scrub

    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text or len(text) > limit or any(ord(char) < 32 and char not in "\n\t" for char in text):
        return ""
    if scrub(text) != text or _SECRET_VALUE.search(text) or _SECRET_ENV.search(text):
        return ""
    return text


def clean_link(value: Any) -> str:
    """A web address as voice_os.pagecontrol.source_link keeps one (http or https, no user name or password, no
    query value whose name looks private), and clean of secrets; "" when there is no such address."""
    from voice_os.pagecontrol import source_link

    if not isinstance(value, str):
        return ""
    link = source_link(value)
    return link if link and clean_text(link, 2048) == link else ""


def clean_path(value: Any) -> str:
    """An absolute path fit to keep: no part of it is hidden or flagged by voice_os.files.is_secret, and its text is
    clean (clean_text); "" otherwise."""
    from voice_os.files import is_secret

    if not isinstance(value, str) or clean_text(value, MAX_PATH) != value:
        return ""
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts:
        return ""
    for part in path.parts[1:]:
        if part.startswith(".") or is_secret(Path(part)):
            return ""
    return value


def _host(link: str) -> str:
    try:
        host = urllib.parse.urlsplit(link).hostname or ""
    except ValueError:
        return ""
    return host.removeprefix("www.")


# ---------------------------------------------------------------------------------------------------------------
# The allowlist. Each item covers one or more note keys: clean() turns what the session holds into what may be kept
# (JSON values) or None for nothing; load() turns kept values back into notes; said() says them.


def _clean_place(raw: dict[str, Any]) -> dict[str, Any] | None:
    current = raw.get("place")
    if not isinstance(current, dict):
        return None
    kept = {key: clean_path(current.get(key)) for key in ("folder", "file")}
    kept = {key: value for key, value in kept.items() if value}
    return {"place": kept} if kept else None


def _load_place(values: dict[str, Any]) -> dict[str, Any]:
    return {"place": {key: str(value) for key, value in dict(values["place"]).items()}}


def _said_place(values: dict[str, Any]) -> str:
    current = values["place"]
    folder = f"the folder {Path(current['folder']).name}" if current.get("folder") else ""
    file = f"the file {Path(current['file']).name}" if current.get("file") else ""
    return " and ".join(part for part in (folder, file) if part) + " in use"


def _clean_search(raw: dict[str, Any]) -> dict[str, Any] | None:
    kept: dict[str, Any] = {}
    last = raw.get("last_search")
    if isinstance(last, (tuple, list)) and len(last) == 2 and isinstance(last[0], str):
        query = clean_text(last[1])
        if re.fullmatch(r"[a-z]{2,20}", last[0]) and query:
            kept["last_search"] = [last[0], query]
    titles = raw.get("results")
    if isinstance(titles, list) and 0 < len(titles) <= MAX_TITLES:
        cleaned = [clean_text(title) for title in titles]
        # One title that cannot be kept drops the list: numbers said with it would shift.
        if all(cleaned):
            kept["results"] = cleaned
    return kept or None


def _load_search(values: dict[str, Any]) -> dict[str, Any]:
    # The search itself is not put back in the session: a search from before a restart is information only, said by
    # "what do you remember" from what the file keeps. In the session, "last_search" lets voice_os.pagecontrol fetch
    # that query's results from the site and open one of them whatever Firefox shows, so only a search made in this
    # run may set it (the result titles too are information only: a pick reads the page again).
    loaded: dict[str, Any] = {}
    if "results" in values:
        loaded["results"] = [str(title) for title in values["results"]]
    return loaded


def _said_search(values: dict[str, Any]) -> str:
    parts = []
    if "last_search" in values:
        site, query = values["last_search"]
        where = {"web": "web", "youtube": "YouTube"}.get(site, site)
        parts.append(f"your {where} search for {query}")
    titles = values.get("results") or []
    if titles:
        parts.append(f"{len(titles)} result{'s' if len(titles) != 1 else ''} read, the first {titles[0]}")
    return ", with ".join(parts)


def _clean_page(raw: dict[str, Any]) -> dict[str, Any] | None:
    page = raw.get(OPENED_PAGE)
    if not isinstance(page, dict):
        return None
    title, link = clean_text(page.get("title")), clean_link(page.get("url"))
    # Without its address a page cannot be opened again after a restart, so nothing of it is kept.
    return {OPENED_PAGE: {"title": title, "url": link}} if title and link else None


def _load_page(values: dict[str, Any]) -> dict[str, Any]:
    page = values[OPENED_PAGE]
    return {OPENED_PAGE: {"title": str(page["title"]), "url": str(page["url"])}}


def _said_page(values: dict[str, Any]) -> str:
    page = values[OPENED_PAGE]
    host = _host(page["url"])
    return f"the page {page['title']}" + (f", at {host}" if host else "")


def _clean_file(raw: dict[str, Any]) -> dict[str, Any] | None:
    path = clean_path(raw.get(OPENED_FILE))
    return {OPENED_FILE: path} if path else None


def _load_file(values: dict[str, Any]) -> dict[str, Any]:
    return {OPENED_FILE: str(values[OPENED_FILE])}


def _folder_said(path: Path) -> str:
    """Where a file or folder is, as said: its folder's name, or "your home folder"."""
    return "your home folder" if path.parent == Path.home() or not path.parent.name else path.parent.name


def _said_file(values: dict[str, Any]) -> str:
    path = Path(values[OPENED_FILE])
    return f"the file {path.name} you opened, in {_folder_said(path)}"


def _clean_summaries(raw: dict[str, Any]) -> dict[str, Any] | None:
    kept: dict[str, Any] = {}
    summary = clean_text(raw.get("summary"), MAX_SUMMARY)
    if summary:
        kept["summary"] = summary
        link = clean_link(raw.get("summary_url"))
        if link:
            kept["summary_url"] = link
        stamp = _time(raw.get("summary_time"))
        if stamp is not None:
            kept["summary_time"] = stamp
    reports = raw.get("reports")
    if isinstance(reports, list):
        # Each entry's time, as the file keeps it (_stamped): only when there is one for every entry.
        stamps = raw.get("report_times")
        times = stamps if isinstance(stamps, list) and len(stamps) == len(reports) else []
        entries: list[list[str]] = []
        kept_times: list[float | None] = []
        first = max(0, len(reports) - MAX_REPORTS)
        for index, entry in enumerate(reports[first:], first):
            if not isinstance(entry, (tuple, list)) or len(entry) < 2:
                continue
            name, text = clean_text(entry[0]), clean_text(entry[1], MAX_SUMMARY)
            # A summary that cannot be kept is left out whole; the others stand on their own.
            if name and text:
                kept_entry = [name, text, clean_link(entry[2]) if len(entry) > 2 else ""]
                # The task (plan) it was made in, an id (voice_os.report.add_to_report): a plan continued after a
                # restart still saves its own summaries only.
                if len(entry) > 3 and isinstance(entry[3], str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", entry[3]):
                    kept_entry.append(entry[3])
                entries.append(kept_entry)
                kept_times.append(_time(times[index]) if times else None)
        if entries:
            kept["reports"] = entries
            if all(stamp is not None for stamp in kept_times):
                kept["report_times"] = kept_times
    return kept or None


# The times _stamped adds to the summaries item: on disk only, never in the session's notes.
_SUMMARY_TIMES = ("report_times", "summary_time")


def _time(value: Any) -> float | None:
    """A time as the file keeps one: a finite number of seconds; None for anything else."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) == float("inf"):
        return None
    return float(value)


def _without_times(values: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in values.items() if key not in _SUMMARY_TIMES}


def _stamped(values: dict[str, Any], before: dict[str, Any] | None, now: float) -> dict[str, Any]:
    """The summaries item's values with the time of each page summary (REQ-P8-005.8, S3 2026-11-11
    memory/report-summaries-outlive-retention): a summary ``before`` held keeps its time, a new one gets ``now``. Each
    expires RETENTION_SECONDS after its own time (ContextStore._expire_reports), not after the newest one's."""
    held: dict[str, float] = {}
    if before is not None:
        for entry, stamp in zip(before.get("reports") or [], before.get("report_times") or [], strict=False):
            held.setdefault(json.dumps(entry), float(stamp))
    stamped = _without_times(values)
    if "reports" in stamped:
        stamped["report_times"] = [held.get(json.dumps(entry), now) for entry in stamped["reports"]]
    if "summary" in stamped:
        same = before is not None and before.get("summary") == stamped["summary"] and "summary_time" in before
        stamped["summary_time"] = float(before["summary_time"]) if same and before is not None else now
    return stamped


def _fresh(values: dict[str, Any], since: float) -> dict[str, Any] | None:
    """The summaries item's values without the page summaries whose time is ``since`` or earlier; None when none is
    left."""
    kept = dict(values)
    reports, times = list(kept.pop("reports", [])), list(kept.pop("report_times", []))
    pairs = [(entry, stamp) for entry, stamp in zip(reports, times, strict=False) if stamp > since]
    if pairs:
        kept["reports"], kept["report_times"] = [entry for entry, _ in pairs], [stamp for _, stamp in pairs]
    if "summary" in kept and float(kept.get("summary_time", since)) <= since:
        for key in ("summary", "summary_url", "summary_time"):
            kept.pop(key, None)
    return kept if _without_times(kept) else None


def _renewed(values: dict[str, Any], now: float, since: float | None) -> dict[str, Any]:
    """The summaries item's values with each page summary's time made ``now`` (none later is moved back): all of them
    were read (ContextStore.use), so each counts its retention again from now. A summary whose own time was up by
    then (its time not after ``since``, as _fresh counts it) keeps its time, so expiry takes it (review r1 C1);
    ``since`` None renews every one (the running task read them before: _spared)."""
    def renew(stamp: Any) -> Any:
        return max(float(stamp), now) if since is None or float(stamp) > since else stamp

    renewed = dict(values)
    if isinstance(renewed.get("report_times"), list):
        renewed["report_times"] = [renew(stamp) for stamp in renewed["report_times"]]
    if "summary_time" in renewed:
        renewed["summary_time"] = renew(renewed["summary_time"])
    return renewed


def _load_summaries(values: dict[str, Any]) -> dict[str, Any]:
    loaded: dict[str, Any] = {}
    if "summary" in values:
        loaded["summary"] = str(values["summary"])
        loaded["summary_url"] = str(values.get("summary_url") or "")
    if "reports" in values:
        loaded["reports"] = [tuple(str(part) for part in entry[:4]) for entry in values["reports"]]
    return loaded


def _said_summaries(values: dict[str, Any]) -> str:
    reports = values.get("reports") or []
    if len(reports) > 1:
        return f"{len(reports)} page summaries, the last of {reports[-1][0]}"
    if reports:
        return f"the summary of {reports[-1][0]}"
    host = _host(str(values.get("summary_url") or ""))
    return "a page summary" + (f" of {host}" if host else "")


def _newest_summary(notes: dict[str, Any]) -> tuple[dict[str, Any] | None, bool]:
    """The newest page summary the session holds, as the part of the summaries item it is, and whether it is the
    report's last entry: the summary said last when the report does not hold it (key sentences, said without a
    model), else the report's last entry. (None, False) when there is neither. Nothing is changed."""
    summary = notes.get("summary")
    reports = notes["reports"] if isinstance(notes.get("reports"), list) else []
    last = reports[-1] if reports and isinstance(reports[-1], (tuple, list)) and len(reports[-1]) >= 2 else None
    if summary and (last is None or summary != last[1]):
        return {"summary": summary, "summary_url": notes.get("summary_url")}, False
    if last is not None:
        return {"reports": [last]}, True
    return None, False


def _clean_made(raw: dict[str, Any]) -> dict[str, Any] | None:
    kept: dict[str, Any] = {}
    made = raw.get("made")
    if isinstance(made, (tuple, list)) and len(made) >= 2 and made[0] in {"file", "folder"}:
        path = clean_path(made[1])
        # The text written into a file is on disk in that file; it is not copied here.
        if path:
            kept["made"] = [made[0], path]
    folder = clean_path(raw.get("made_folder"))
    if folder:
        kept["made_folder"] = folder
    return kept or None


def _load_made(values: dict[str, Any]) -> dict[str, Any]:
    loaded: dict[str, Any] = {}
    if "made" in values:
        kind, path = values["made"]
        loaded["made"] = (str(kind), str(path), "")
    if "made_folder" in values:
        loaded["made_folder"] = str(values["made_folder"])
    return loaded


def _said_made(values: dict[str, Any]) -> str:
    if "made" in values:
        kind, raw = values["made"]
        path = Path(raw)
        return f"the {kind} {path.name} you made in {_folder_said(path)}"
    return f"the folder {Path(values['made_folder']).name} you made"


@dataclass(frozen=True)
class Item:
    name: str
    keys: tuple[str, ...]
    clean: Callable[[dict[str, Any]], dict[str, Any] | None]
    load: Callable[[dict[str, Any]], dict[str, Any]]
    said: Callable[[dict[str, Any]], str]
    # What it is, said when its values may not be spoken or kept: "the page summaries".
    label: str


ITEMS: tuple[Item, ...] = (
    Item("place", ("place",), _clean_place, _load_place, _said_place, "the folder and file in use"),
    Item("search", ("last_search", "results"), _clean_search, _load_search, _said_search,
         "the last search and its results"),
    Item("page", (OPENED_PAGE,), _clean_page, _load_page, _said_page, "the page I opened last"),
    Item("file", (OPENED_FILE,), _clean_file, _load_file, _said_file, "the file I opened last"),
    Item("summaries", ("summary", "summary_url", "reports"), _clean_summaries, _load_summaries, _said_summaries,
         "the page summaries"),
    Item("made", ("made", "made_folder"), _clean_made, _load_made, _said_made, "the file or folder I made last"),
)
BY_NAME = {item.name: item for item in ITEMS}
# In a change to the file (ContextStore._apply_scopes): every item of a scope, or every scope.
ALL = "*"
NOTE_KEYS = frozenset(key for item in ITEMS for key in item.keys)


# The longest forgets file read (context-forgets.json holds scope and item names only).
MAX_FORGETS_BYTES = 64 * 1024


def _read_forgets(where: Path) -> tuple[bool, set[str], set[tuple[str, str]]] | None:
    """What a forgets file asks: (clear every row, the scopes to clear, the (scope, item) rows to delete); None when
    it is too long, not JSON, or not exactly of that shape."""
    try:
        with open(where, "rb") as handle:
            data = handle.read(MAX_FORGETS_BYTES + 1)
        if len(data) > MAX_FORGETS_BYTES:
            return None
        kept = json.loads(data.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(kept, dict) or set(kept) != {"all", "scopes", "items"}:
        return None
    clear_all, scopes, items = kept["all"], kept["scopes"], kept["items"]
    if not isinstance(clear_all, bool) or not isinstance(scopes, list) or not isinstance(items, list):
        return None
    if not all(isinstance(scope, str) and scope for scope in scopes):
        return None
    if not all(isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], str) and pair[0]
               and isinstance(pair[1], str) and pair[1] in BY_NAME for pair in items):
        return None
    return clear_all, set(scopes), {(pair[0], pair[1]) for pair in items}


def refused(item: Item, raw: dict[str, Any]) -> str:
    """Why what the session holds of ``item`` is not kept on disk, as said: a page whose address was not read cannot be
    opened again after a restart; for anything else the sanitizer refused (a secret, or text too long), "it may hold a
    secret", as before."""
    page = raw.get(OPENED_PAGE)
    if item.name == "page" and isinstance(page, dict) and clean_text(page.get("title")) and not page.get("url"):
        return "I did not read its address, so it could not be opened again after a restart"
    return "it may hold a secret"


def _raw(item: Item, notes: dict[str, Any]) -> dict[str, Any]:
    return {key: notes[key] for key in item.keys if notes.get(key) not in (None, "", [], {}, ())}


def _mark(raw: dict[str, Any]) -> str:
    """What a change is told by: the session's values as written; "" for none."""
    return repr(raw) if raw else ""


def _path_key(value: Any) -> str:
    """A file or folder as compared: its path written one way; "" for anything that is not one."""
    return str(Path(value)) if isinstance(value, str) and value else ""


def named_paths(name: str, notes: dict[str, Any]) -> set[str]:
    """The files and folders an item names in the session: the folder and file in use, the file opened last, the file
    or folder made last. A page, a search and the summaries name none."""
    found: set[str] = set()
    if name == "place" and isinstance(notes.get("place"), dict):
        found.update(_path_key(notes["place"].get(key)) for key in ("folder", "file"))
    elif name == "file":
        found.add(_path_key(notes.get(OPENED_FILE)))
    elif name == "made":
        made = notes.get("made")
        if isinstance(made, (tuple, list)) and len(made) >= 2:
            found.add(_path_key(made[1]))
        found.add(_path_key(notes.get("made_folder")))
    return found - {""}


def _as(path: str, role: str) -> str:
    """An "also ..." part of a forget: the file or folder by its name and role, or by its role alone when the sanitizer
    refuses to keep it (clean_path: hidden, or named like a secret), so no reply says a name never kept (review r1
    C2)."""
    return f"{Path(path).name} as {role}" if clean_path(path) else role


def _taken(paths: set[str], notes: dict[str, Any]) -> tuple[list[str], list[str]]:
    """These files and folders taken out of every item in ``notes`` that still names one (the folder or file in use,
    the file opened, the file or folder made): what was taken, as said, and the items that changed. Only ``notes``
    itself is changed (its keys; never a value it holds), so a copy shows what would be taken."""
    taken: list[str] = []
    changed: list[str] = []
    current = notes.get("place")
    if isinstance(current, dict):
        kept = dict(current)
        for key, role in (("file", "the file in use"), ("folder", "the folder in use")):
            if _path_key(kept.get(key)) in paths:
                taken.append(_as(str(kept.pop(key)), role))
        if kept != current:
            if kept:
                notes["place"] = kept
            else:
                notes.pop("place", None)
            changed.append("place")
    if _path_key(notes.get(OPENED_FILE)) in paths:
        taken.append(_as(str(notes.pop(OPENED_FILE)), "the file I opened"))
        changed.append("file")
    made = notes.get("made")
    made_path = _path_key(made[1]) if isinstance(made, (tuple, list)) and len(made) >= 2 else ""
    if made_path in paths and isinstance(made, (tuple, list)):
        notes.pop("made", None)
        taken.append(_as(made_path, f"the {made[0]} you made"))
        changed.append("made")
    folder = _path_key(notes.get("made_folder"))
    if folder in paths:
        notes.pop("made_folder", None)
        if folder != made_path:
            taken.append(_as(folder, "the folder you made"))
        changed.append("made")
    return taken, changed


def _legacy_scope(name: str, value: str, roots: list[tuple[str, Path]]) -> str:
    """A schema 1 row's scope: the approved project whose folder holds a path the item names (REQ-P8-005.1), else
    "session:legacy"."""
    item = BY_NAME.get(name)
    try:
        values = json.loads(value)
        notes = item.load(values) if item is not None and isinstance(values, dict) else {}
    except (ValueError, TypeError, KeyError):
        return "session:legacy"
    paths = named_paths(name, notes)
    for root_name, folder in roots:
        try:
            if any(Path(path).resolve().is_relative_to(folder) for path in paths):
                return root_name
        except (OSError, ValueError):
            continue
    return "session:legacy"


def opened_page(capability: str, verified: bool, said: str, notes: dict[str, Any],
                before: dict[str, Any]) -> dict[str, str] | None:
    """The page a verified pick of a search result just opened (voice_os.pagecontrol): its title, and its address when
    the pick confirmed one (``pick_address``) or opened it from the site's own result (``pick_url`` with the fetched
    result it came from); None when the step opened no page. A GitHub repository pick and a pressed list item are not
    pages."""
    if not verified or capability not in PAGE_PICKS or not said.startswith(("Opened ", "Playing ")):
        return None
    if capability == "pick_result" and notes.get("pick_kind") == "repository":
        return None
    title = notes.get("pick")
    if not isinstance(title, str) or not title.strip():
        return None
    # open_option sets the pick only when it opened a search result.
    if capability == "open_option" and title == before.get("pick"):
        return None
    # A pick drops pick_address first and sets it only when the address confirmed the page: present, it is this one's.
    address = notes.get("pick_address")
    url = address if isinstance(address, str) else ""
    if not url:
        link, fetched = notes.get("pick_url"), notes.get("fetched")
        if (isinstance(link, str) and isinstance(fetched, tuple) and len(fetched) == 2
                and any(getattr(result, "url", None) == link and getattr(result, "title", None) == title
                        for result in fetched[1])):
            url = link
    return {"title": title, "url": url}


@dataclass
class Entry:
    item: str
    task: str
    created: float
    updated: float
    expires: float
    # The cleaned values kept on disk; None when the sanitizer refused them (kept in the session only).
    values: dict[str, Any] | None
    order: int
    scope: str = ""
    capability: str = ""
    action_id: str = ""
    audit_task_id: str = ""
    verified: bool = False
    # Why the sanitizer refused it, as said ("" when kept): refused().
    refused: str = ""

    @property
    def kept(self) -> bool:
        return self.values is not None

    def said(self) -> str:
        if self.values is None:
            return BY_NAME[self.item].label
        return BY_NAME[self.item].said(self.values)


_CREATE = ("CREATE TABLE items (scope TEXT NOT NULL, item TEXT NOT NULL, task TEXT NOT NULL, value TEXT NOT NULL, "
           "created REAL NOT NULL, updated REAL NOT NULL, expires REAL NOT NULL, capability TEXT NOT NULL, "
           "action_id TEXT NOT NULL, audit_task_id TEXT NOT NULL, verified INTEGER NOT NULL, "
           "PRIMARY KEY (scope, item))")


def _create(db: sqlite3.Connection) -> None:
    """The table, in an empty file, and its schema version."""
    db.execute(_CREATE.replace("CREATE TABLE items", "CREATE TABLE IF NOT EXISTS items", 1))
    db.execute(f"PRAGMA user_version = {SCHEMA}")


# The rows _read deletes before it reads any: a column not of the type the table was made with.
_DAMAGED = ("DELETE FROM items WHERE typeof(created) NOT IN ('integer', 'real') "
            "OR typeof(updated) NOT IN ('integer', 'real') OR typeof(expires) NOT IN ('integer', 'real') "
            "OR typeof(verified) != 'integer' OR typeof(scope) != 'text' OR typeof(item) != 'text' "
            "OR typeof(task) != 'text' OR typeof(value) != 'text' OR typeof(capability) != 'text' "
            "OR typeof(action_id) != 'text' OR typeof(audit_task_id) != 'text'")


def _cleaned(item: Item, value: str) -> dict[str, Any] | None:
    """What may be kept of a row's value: the item's sanitizer over it when it is a JSON object, else None. A value of
    any other shape (a list, a string, an object whose parts are not what the item writes) is None, never an error."""
    try:
        stored = json.loads(value)
        return item.clean(stored) if isinstance(stored, dict) else None
    except Exception:
        return None


def approved_roots() -> tuple[ApprovedRoot, ...]:
    """The approved project folders (config/approved-roots.txt, voice_os.files), read only to migrate a schema 1
    file."""
    from voice_os.files import load_library

    return load_library().roots


class ContextStore:
    """The task context, in ``path`` (state/context.sqlite3, for the window) or in memory (``path`` None).

    ``roots`` gives the approved project folders a schema 1 file's rows are assigned to when it is migrated (given in
    tests, as the clock is); it is called once, and only then.

    ``persist`` False (read-only and dry-run mode, voice_os.policy.persists): the file and its forgets file are read
    once (voice_os.sessiononly.session_copy) and never written, made, set aside or pruned, so nothing seen is recorded
    and no row is expired or evicted there; what is remembered then lives in memory for the session (``restricted``).
    """

    def __init__(self, path: Path | None, *, clock: Callable[[], float] = time.time,
                 task: Callable[[], str] | None = None, retention: float = RETENTION_SECONDS,
                 roots: Callable[[], Iterable[ApprovedRoot]] = approved_roots, persist: bool = True) -> None:
        self.path = path if persist else None
        # Read-only or dry run with a file: the file is read into memory below and left as it is.
        self.source = path
        self.restricted = path is not None and not persist
        self.clock = clock
        self.roots = roots
        # The task in progress: the id of a task of several steps or an autopilot plan, "" for single commands.
        self.task_source: Callable[[], str] = task or (lambda: "")
        self.retention = retention
        # Said once by the actor: the file could not be read and was set aside.
        self.problem = ""
        # The last write that failed ("" when none): what is remembered is then in the session only, and the changes
        # the file refused wait, merged (the last write of each item, its delete, a scope's or the whole file's
        # clearing), to be made first in the next transaction (_apply_scopes). The forgets among them are also kept
        # in a private file beside it (forgets_path, keys only), made at the next start before anything is read, so
        # a crash does not bring a forgotten item back.
        self.failed = ""
        self._pending: dict[tuple[str, str], Entry | None] = {}
        self._clear_scopes: set[str] = set()
        self._clear_all = False
        # Every (scope, item) a forget that waits must delete or rewrite: kept in forgets_path until a transaction
        # that makes it succeeds, even when a later write to the same item waits behind it (at a start the row is
        # deleted whole, before anything is read). ``_partial``: those a forget rewrote (a file name taken out of
        # another item), whose rest goes with them at a start, as the reply says (not_removed).
        self._forgets: set[tuple[str, str]] = set()
        self._partial: set[tuple[str, str]] = set()
        # The forgets that wait are in forgets_path.
        self.forgets_kept = False
        # How many files of damaged copies set aside the last forget_all deleted (said by "forget the context").
        self.copies_removed = 0
        # What is remembered, and what expired, by scope (scope_of): ``entries`` and ``expired`` are the current
        # scope's, the one the session's notes hold (enter).
        self._scoped: dict[str, dict[str, Entry]] = {}
        self._expired: dict[str, dict[str, str]] = {}
        # The files and folders each expired item named, by (scope, item): a file forgotten anywhere takes its
        # expired names with it (forget).
        self._expired_paths: dict[tuple[str, str], set[str]] = {}
        self._active_scope = self.scope_of({})
        self.entries: dict[str, Entry] = self._scoped.setdefault(self._active_scope, {})
        # Items that expired, by what they were, for "open it again" after a week.
        self.expired: dict[str, str] = self._expired.setdefault(self._active_scope, {})
        self._seen: dict[tuple[str, str], str] = {}
        # What each item was when it was loaded from the file (restore, enter), by scope: while the session still
        # holds that, it is remembered, not seen in this session (planner_notes).
        self._loaded: dict[tuple[str, str], str] = {}
        self._order = 0
        # The items, by (scope, item), a step of the task now running read (use), and that task's id: none of them
        # expires until another task, or none, runs (_spared).
        self._reads_task = ""
        self._reads: set[tuple[str, str]] = set()
        self._memory: sqlite3.Connection | None = None
        if path is not None and not persist:
            self._read_only_copy(path)
        self._open()

    # -- the file ---------------------------------------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        if self.path is None:
            if self._memory is None:
                self._memory = sqlite3.connect(":memory:", check_same_thread=False)
                self._memory.execute("PRAGMA secure_delete=ON")
            return self._memory
        # Made 600 (in a 700 folder) before SQLite opens it, at every connection: a file deleted while Voice OS runs
        # is made again private, not with the umask's mode as SQLite would make it. An empty file (new, or made again
        # here) gets the table, so the next write goes in; what the deleted file held is not written back.
        descriptor = open_private(self.path, os.O_WRONLY)
        try:
            empty = os.fstat(descriptor).st_size == 0
        finally:
            os.close(descriptor)
        db = sqlite3.connect(self.path, timeout=5)
        # Per connection: a deleted or replaced row's bytes are overwritten with zeros in the file.
        db.execute("PRAGMA secure_delete=ON")
        if empty:
            try:
                with db:
                    _create(db)
            except BaseException:
                db.close()
                raise
        return db

    @contextlib.contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """One short transaction: committed when the block ends, rolled back if it raises."""
        db = self._connect()
        try:
            with db:
                yield db
        finally:
            if self.path is not None:
                db.close()

    @property
    def forgets_path(self) -> Path | None:
        """state/context-forgets.json beside the file: the forgets the file refused, by scope and item name only."""
        return None if self.path is None else self.path.with_name(f"{self.path.stem}-forgets.json")

    def _moment(self) -> datetime:
        return datetime.fromtimestamp(self.clock(), timezone.utc)

    def _copied(self) -> list[Path]:
        """The files whose damaged copies voice_os.paths.set_aside keeps beside them: the memory file and the forgets
        file."""
        return [] if self.path is None or self.forgets_path is None else [self.path, self.forgets_path]

    def set_aside_left(self) -> list[Path]:
        """The damaged copies of the memory file and the forgets file still on disk."""
        return [copy for copied in self._copied() for copy in set_aside_copies(copied)]

    def _tell(self, problem: str) -> None:
        """One more thing to say once at start (problem): each is kept, none replaces another."""
        self.problem = f"{self.problem} {problem}" if self.problem else problem

    def _load_forgets(self) -> None:
        """The forgets a session could not make before it ended, made to wait as its own did. A file that is too
        long, not JSON, or not exactly {"all": bool, "scopes": [str], "items": [[str, item name]]} is set aside and
        nothing of it is used (memory is never cleared on a guess), and the person is told once (problem)."""
        where = self.forgets_path
        if where is None or not (where.exists() or where.is_symlink()):
            return
        found = _read_forgets(where)
        if found is None:
            with contextlib.suppress(OSError):
                set_aside(where, self._moment(), max_age=SET_ASIDE_SECONDS)
            self._tell(f"I could not read {where.name}, so I set it aside: something you asked me to forget may "
                       "still be remembered. Say forget the context to be sure.")
            return
        clear_all, scopes, items = found
        self._clear_all, self._clear_scopes = clear_all, scopes
        self._forgets = items
        self._pending = {key: None for key in items}
        self.forgets_kept = True

    def _keep_forgets(self) -> None:
        """The forgets that wait, in forgets_path (mode 600, written whole); the file removed when none wait."""
        where = self.forgets_path
        if where is None:
            return
        items = sorted(self._forgets)
        try:
            if self._clear_all or self._clear_scopes or items:
                write_private(where, json.dumps({"all": self._clear_all, "scopes": sorted(self._clear_scopes),
                                                 "items": items}))
                self.forgets_kept = True
            else:
                where.unlink(missing_ok=True)
                self.forgets_kept = False
        except OSError:
            self.forgets_kept = False

    def _forgotten_row(self, scope: str, item: str) -> bool:
        """A row a forget that waits still has to delete."""
        return self._clear_all or scope in self._clear_scopes or (scope, item) in self._forgets

    def _open(self) -> None:
        if self.path is not None:
            # Copies of a damaged file set aside earlier are kept SET_ASIDE_SECONDS, as long as what they held.
            for copied in self._copied():
                prune_set_aside(copied, now=self.clock(), max_age=SET_ASIDE_SECONDS)
            try:
                # Made 600 before SQLite opens it (SQLite would make it 644); its journal takes the same mode.
                os.close(open_private(self.path, os.O_WRONLY))
            except OSError as error:
                self._session_only(error)
            else:
                self._load_forgets()
                if self.waiting():
                    # Before anything is read: what was forgotten is not read back.
                    self._apply_scopes([])
        try:
            self._take_rows(self._read())
        except sqlite3.DatabaseError as error:
            if self.path is None and not self.restricted:
                raise
            if self.path is None:
                self._unread(error)
            elif isinstance(error, sqlite3.OperationalError):
                # Locked, or not openable: that is not a damaged file.
                self._session_only(error)
            else:
                # Damage SQLite itself reports (not a database, a failed quick_check, an unknown schema): the file is
                # set aside and nothing taken from it is kept. Rows of another shape never get here: _read deletes
                # them (_DAMAGED) and _cleaned ignores a value of another shape.
                try:
                    self._set_aside_damaged()
                except OSError as failed:
                    # The file could not be moved, or a new one made: it is left, and memory is this session's only.
                    self._session_only(failed)
            self._take_rows(self._read())
        except Exception as error:
            # Not damage SQLite reports (an OSError such as EMFILE, EACCES or ENOSPC, a ValueError, TypeError, KeyError
            # or AttributeError, an error in this code): the file is left as it is, as a locked one is.
            if self.path is None and not self.restricted:
                raise
            if self.path is None:
                self._unread(error)
            else:
                self._session_only(error)
            self._take_rows(self._read())
        for scope, gone in self._expired.items():
            for item in [item for item in gone if self._forgotten_row(scope, item)]:
                gone.pop(item)
        if self.waiting():
            self._apply_scopes([])

    def _read_only_copy(self, path: Path) -> None:
        """The file and the forgets that wait for it, read into memory without changing either (``restricted``)."""
        self._memory, why = session_copy(path)
        self._memory.execute("PRAGMA secure_delete=ON")
        if why:
            self._unread(why)
        where = path.with_name(f"{path.stem}-forgets.json")
        found = _read_forgets(where) if where.exists() else None
        if found is not None:
            self._clear_all, self._clear_scopes, self._forgets = found
            self._pending = {key: None for key in self._forgets}

    def _unread(self, why: object) -> None:
        """Read-only or dry run: the file could not be read, so it is left as it is and memory starts empty."""
        assert self.source is not None
        self._tell(f"I could not read what I remembered in {self.source.name} ({why}). This session changes no "
                   "files, so I left it as it is and remember in memory only.")
        self._let_go_held()
        self._memory = sqlite3.connect(":memory:", check_same_thread=False)
        self._memory.execute("PRAGMA secure_delete=ON")

    def _session_only(self, error: BaseException) -> None:
        """The file could not be opened or read for a reason that is not damage: it is left as it is, and this session
        remembers in memory only, saying why once."""
        assert self.path is not None
        self._tell(f"I could not open {self.path.name} ({error}), so what I remember now is kept for this session "
                   "only.")
        self.path = None
        self._let_go_held()

    def _set_aside_damaged(self) -> None:
        """A damaged file is set aside and an empty one started. When a forget still waited for it, the copy holds what
        the person asked to forget, and a damaged file cannot be edited: the copy is deleted instead, and said."""
        assert self.path is not None
        self._let_go_held()
        forgets = bool(self._clear_all or self._clear_scopes or self._forgets)
        aside = set_aside(self.path, self._moment(), max_age=SET_ASIDE_SECONDS)
        if forgets:
            failed: OSError | None = None
            for copy in [aside, *(aside.with_name(aside.name + suffix) for suffix in ("-journal", "-wal", "-shm"))]:
                try:
                    copy.unlink()
                except FileNotFoundError:
                    continue
                except OSError as error:
                    failed = failed or error
            if failed is None:
                self._tell(f"I could not read what I remembered in {self.path.name}, and it still held something you "
                           "asked me to forget, so I deleted it and started with nothing remembered.")
            else:
                self._tell(f"I could not read what I remembered in {self.path.name}, so I started with nothing "
                           f"remembered; it still held something you asked me to forget, and I could not delete it: "
                           f"{aside.name} is left ({failed}). Delete it yourself to forget what it holds.")
        else:
            self._tell(f"I could not read what I remembered in {self.path.name}, so I set the file aside as "
                       f"{aside.name} and started with nothing remembered.")
        os.close(open_private(self.path, os.O_WRONLY))

    def _take_rows(self, rows: list[tuple[str, str, str, str, float, float, float, str, str, str, int]]) -> None:
        for scope, item, task, value, created, updated, expires, capability, action_id, audit_task_id, verified in rows:
            if self._forgotten_row(scope, item):
                continue
            self._take(scope, item, task, value, created, updated, expires, capability, action_id, audit_task_id,
                       verified)

    def _let_go_held(self) -> None:
        """Nothing read from a file that failed half way is kept: what was taken, the names of what expired, and the
        rewrites of rows that wait (the forgets that wait stay)."""
        for remembered in self._scoped.values():
            remembered.clear()
        for gone in self._expired.values():
            gone.clear()
        self._expired_paths.clear()
        self._pending = {key: entry for key, entry in self._pending.items() if entry is None}

    def _read(self) -> list[tuple[str, str, str, str, float, float, float, str, str, str, int]]:
        """The rows that have not expired, after checking the file; expired rows are deleted first."""
        with self._db() as db:
            checked = db.execute("PRAGMA quick_check").fetchone()
            if not checked or checked[0] != "ok":
                raise sqlite3.DatabaseError(f"quick_check: {checked}")
            version = int(db.execute("PRAGMA user_version").fetchone()[0])
            tables = {str(row[0]) for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            if version == 0 and not tables:
                _create(db)
            elif version == 1 and "items" in tables:
                # One transaction: a migration cut short leaves the file at version 1, as it was.
                db.execute("BEGIN IMMEDIATE")
                legacy = db.execute("SELECT item, task, value, created, updated, expires FROM items").fetchall()
                db.execute("ALTER TABLE items RENAME TO items_v1")
                db.execute(_CREATE)
                roots = self._approved_roots()
                for item, task, value, created, updated, expires in legacy:
                    scope = _legacy_scope(str(item), str(value), roots)
                    db.execute("INSERT OR REPLACE INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (scope, item, task, value, created, updated, expires, "", "", "", 0))
                db.execute("DROP TABLE items_v1")
                db.execute(f"PRAGMA user_version = {SCHEMA}")
            elif version != SCHEMA or "items" not in tables:
                raise sqlite3.DatabaseError(f"unknown schema {version}")
            # A row of another shape (a time or a flag that is not a number, a column that is not text, as an edit by
            # hand or another program may leave) is deleted, as a value that does not clean is (_take).
            db.execute(_DAMAGED)
            now = self.clock()
            for scope, item, value in db.execute("SELECT scope, item, value FROM items WHERE expires <= ?",
                                                 (now,)).fetchall():
                self._expired.setdefault(str(scope), {})[str(item)] = self._said_raw(str(item), str(value))
                self._expired_paths[(str(scope), str(item))] = self._paths_raw(str(item), str(value))
            db.execute("DELETE FROM items WHERE expires <= ?", (now,))
            return [(str(row[0]), str(row[1]), str(row[2]), str(row[3]), float(row[4]), float(row[5]),
                     float(row[6]), str(row[7]), str(row[8]), str(row[9]), int(row[10]))
                    for row in db.execute("SELECT scope, item, task, value, created, updated, expires, capability, "
                                          "action_id, audit_task_id, verified FROM items ORDER BY updated").fetchall()]

    def _approved_roots(self) -> list[tuple[str, Path]]:
        """The approved roots, by name and resolved folder; none when they cannot be read."""
        try:
            return [(str(root.name), Path(root.path).resolve()) for root in self.roots()]
        except Exception:
            return []

    def _said_raw(self, name: str, value: str) -> str:
        item = BY_NAME.get(name)
        if item is None:
            return ""
        values = _cleaned(item, value)
        return item.said(values) if values is not None else item.label

    def _paths_raw(self, name: str, value: str) -> set[str]:
        item = BY_NAME.get(name)
        values = _cleaned(item, value) if item is not None else None
        return named_paths(name, item.load(values)) if item is not None and values is not None else set()

    def _take(self, scope: str, name: str, task: str, value: str, created: float, updated: float,
              expires: float, capability: str, action_id: str, audit_task_id: str, verified: int) -> None:
        """One row read at start: cleaned again (a row that no longer passes is deleted, one that changed is written
        back cleaned), then held as remembered."""
        item = BY_NAME.get(name)
        try:
            stored = json.loads(value)
        except (ValueError, RecursionError):
            stored = None
        values = _cleaned(item, value) if item is not None else None
        if item is not None and item.name == "summaries" and values is not None:
            # A row written before each summary had its time: every summary takes the row's first time (the oldest
            # it can be), so none is kept longer than it was said. Those whose time is up are let go here.
            if not all(key in values for key, part in (("report_times", "reports"), ("summary_time", "summary"))
                       if part in values):
                values = _stamped(values, None, created)
            values = _fresh(values, self.clock() - self.retention)
        if item is None or values is None:
            self._apply([], [name], scope=scope)
            return
        self._order += 1
        entry = Entry(name, task, created, updated, expires, values, self._order, scope, capability, action_id,
                  audit_task_id, bool(verified))
        self._scoped.setdefault(scope, {})[name] = entry
        if values != stored:
            self._apply([entry], [], scope=scope)

    def scope_of(self, notes: dict[str, Any]) -> str:
        """What a memory row belongs to: the current project name or a session scope for everything else."""
        project = notes.get("project")
        text = str(project).strip() if isinstance(project, str) else ""
        return text or "session:legacy"

    def _apply(self, writes: list[Entry], deletes: list[str], *, scope: str | None = None) -> None:
        """Write and delete rows in one transaction. A failure keeps the session as it is and says why later."""
        self._apply_scopes([(scope or self._active_scope, writes, deletes)])

    def _merge(self, changes: list[tuple[str, list[Entry], list[str]]],
               rewritten: Iterable[tuple[str, str]] = ()) -> None:
        """These changes join the ones that wait, merged: a scope's (or the file's) clearing drops what waited for it
        and is made before the rest; of each item only its last write or its delete is left. Each delete, and each
        item a forget ``rewritten``, is also a forget that waits (_forgets)."""
        for key in rewritten:
            self._forgets.add(key)
            self._partial.add(key)
        for scope, writes, deletes in changes:
            for name in deletes:
                if scope == ALL:
                    self._clear_all = True
                    self._clear_scopes.clear()
                    self._pending.clear()
                    self._forgets.clear()
                    self._partial.clear()
                elif name == ALL:
                    self._clear_scopes.add(scope)
                    self._pending = {key: entry for key, entry in self._pending.items() if key[0] != scope}
                    self._forgets = {key for key in self._forgets if key[0] != scope}
                    self._partial = {key for key in self._partial if key[0] != scope}
                else:
                    self._pending[(scope, name)] = None
                    self._forgets.add((scope, name))
            for entry in writes:
                self._pending[(entry.scope, entry.item)] = entry

    def waiting(self) -> int:
        """How many changes wait for the file: one per item, scope cleared, or the whole file."""
        return len(self._pending) + len(self._clear_scopes) + int(self._clear_all)

    def _apply_scopes(self, changes: list[tuple[str, list[Entry], list[str]]],
                      rewritten: Iterable[tuple[str, str]] = ()) -> None:
        """For each scope, its rows to write and the items to delete, all in one transaction with the changes that
        wait (_merge). ALL as an item deletes every row of the scope, ALL as the scope every row of the file. When the
        file refuses, all of them wait for the next transaction, and the forgets among them are kept (_keep_forgets)."""
        forgets = self.forgets_path
        # The file may be there although forgets_kept is not (a rewrite of it failed): a success removes it anyway.
        had_forgets = self.forgets_kept or (forgets is not None and (forgets.exists() or forgets.is_symlink()))
        self._merge(changes, rewritten)
        if not self.waiting():
            return
        try:
            with self._db() as db:
                if self._clear_all:
                    db.execute("DELETE FROM items")
                for scope in sorted(self._clear_scopes):
                    db.execute("DELETE FROM items WHERE scope = ?", (scope,))
                for (scope, name), entry in self._pending.items():
                    if entry is None:
                        db.execute("DELETE FROM items WHERE scope = ? AND item = ?", (scope, name))
                    else:
                        db.execute("INSERT OR REPLACE INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (entry.scope, entry.item, entry.task, json.dumps(entry.values, sort_keys=True),
                                    entry.created, entry.updated, entry.expires, entry.capability, entry.action_id,
                                    entry.audit_task_id, int(entry.verified)))
            self.failed = ""
            self._pending, self._clear_scopes, self._clear_all = {}, set(), False
            self._forgets, self._partial = set(), set()
            if had_forgets:
                self._keep_forgets()
        except (sqlite3.Error, OSError) as error:
            self.failed = f"{type(error).__name__}: {error}"[:200]
            self._keep_forgets()

    def stored(self, *, scope: str | None = None) -> dict[str, tuple[str, dict[str, Any]]]:
        """What the file holds now, by item: (task, values). Read from the file itself, for "what do you remember"."""
        try:
            with self._db() as db:
                rows = db.execute("SELECT item, task, value FROM items WHERE scope = ?",
                                  (scope or self._active_scope,)).fetchall()
        except (sqlite3.Error, OSError) as error:
            self.failed = f"{type(error).__name__}: {error}"[:200]
            return {}
        found: dict[str, tuple[str, dict[str, Any]]] = {}
        for name, task, value in rows:
            try:
                values = json.loads(value)
            except ValueError:
                continue
            if isinstance(values, dict):
                found[str(name)] = (str(task), values)
        return found

    # -- the session ------------------------------------------------------------------------------------------------

    def _point(self, scope: str) -> None:
        self._active_scope = scope
        self.entries = self._scoped.setdefault(scope, {})
        self.expired = self._expired.setdefault(scope, {})

    def restore(self, notes: dict[str, Any]) -> int:
        """Put what the file kept back into the session's notes; how many items."""
        self._point(self.scope_of(notes))
        for entry in self.entries.values():
            if entry.values is not None:
                item = BY_NAME[entry.item]
                notes.update(item.load(entry.values))
                self._seen[(self._active_scope, entry.item)] = _mark(_raw(item, notes))
                self._loaded[(self._active_scope, entry.item)] = _mark(_raw(item, notes))
        return sum(1 for entry in self.entries.values() if entry.kept)

    def enter(self, notes: dict[str, Any]) -> None:
        """The scope ``notes`` name (scope_of) becomes the current one. When it is another project, the notes no longer
        hold what was remembered for the scope they leave (it stays remembered there, in the file), and they get the new
        scope's remembered items, loaded as at start (restore: a search is information only), each item at most once:
        so an item is never offered or written in another project than its own (REQ-P8-005.5). An item that changed
        since it was last seen, as one the step that brought the project into use opened, stays: it is the new
        project's, and the step's own write-through (sync) writes it there. What the sanitizer refused is in no file,
        so it does not come back. Nothing is written here; the runtime enters before every command, and sync does."""
        scope = self.scope_of(notes)
        old = self._active_scope
        if scope == old:
            return
        self._point(scope)
        for item in ITEMS:
            raw = _raw(item, notes)
            if raw and _mark(raw) != self._seen.get((old, item.name), ""):
                continue
            for key in item.keys:
                notes.pop(key, None)
            entry = self.entries.get(item.name)
            if entry is not None and entry.values is not None:
                notes.update(item.load(entry.values))
                self._loaded[(scope, item.name)] = _mark(_raw(item, notes))
            elif entry is not None:
                self.entries.pop(item.name)
            self._seen[(scope, item.name)] = _mark(_raw(item, notes))
        self.expire(notes)

    def before(self, notes: dict[str, Any]) -> dict[str, Any]:
        """What a step is compared with afterwards (opened_page)."""
        return {"pick": notes.get("pick")}

    def after(self, capability: str, verified: bool, said: str, notes: dict[str, Any], before: dict[str, Any], *,
              audit_task_id: str = "", action_id: str = "") -> None:
        """After a step: the page it opened is noted, then every changed item is written through. Never raises: what
        cannot be remembered on disk stays in the session, and ``failed`` says why."""
        try:
            page = opened_page(capability, verified, said, notes, before)
            if page is not None:
                notes[OPENED_PAGE] = page
            self.use([name for name, readers in READS.items() if capability in readers], notes)
            self.sync(notes, capability=capability, verified=verified, audit_task_id=audit_task_id,
                      action_id=action_id)
        except Exception as error:  # the step's own result must reach the person whatever happens here
            self.failed = f"{type(error).__name__}: {error}"[:200]

    def sync(self, notes: dict[str, Any], *, capability: str = "", verified: bool = False, action_id: str = "",
             audit_task_id: str = "") -> int:
        """Write through every item whose notes changed since they were last seen, into the current scope (enter: a
        project brought into use by this step is entered first); how many changed."""
        now = self.clock()
        self.enter(notes)
        self.expire(notes, now)
        scope = self._active_scope
        writes: list[Entry] = []
        deletes: list[str] = []
        task: str | None = None
        for item in ITEMS:
            raw = _raw(item, notes)
            mark = _mark(raw)
            seen_key = (scope, item.name)
            if mark == self._seen.get(seen_key, ""):
                continue
            self._seen[seen_key] = mark
            if not raw:
                # The session let it go: so does the file.
                if self.entries.pop(item.name, None) is not None:
                    deletes.append(item.name)
                continue
            if task is None:
                task = self.current_task(active_only=True)
            values = item.clean(raw)
            old = self.entries.get(item.name)
            if values is not None and item.name == "summaries":
                values = _stamped(values, old.values if old is not None else None, now)
            created = old.created if old is not None and old.task == task else now
            self._order += 1
            entry = Entry(item.name, task, created, now, now + self.retention, values, self._order, scope,
                          capability, action_id, audit_task_id, verified, refused(item, raw) if values is None else "")
            self.entries[item.name] = entry
            self.expired.pop(item.name, None)
            self._expired_paths.pop((scope, item.name), None)
            if values is None:
                deletes.append(item.name)
            else:
                writes.append(entry)
        self._apply(writes, deletes, scope=scope)
        return len(writes) + len(deletes)

    def use(self, names: Iterable[str], notes: dict[str, Any]) -> None:
        """A step read these items of the scope in use to act on them (REQ-P8-005.8): each one the session holds counts
        its retention again from now (the page summaries each by its own time, _renewed), and while a task of several
        steps or a plan runs none of them expires (_spared). The renewal waits for the step's own write-through (after,
        sync), so a step still changes the file in one transaction. What the file does not keep (refused) is renewed in
        the session only. An item whose time was up before this use, and that no step of the running task read before,
        is not renewed: expiry takes it (review r1 C1; no step had expired it yet, as on a window left open for days)."""
        now = self.clock()
        task = self.current_task(active_only=True)
        if task != self._reads_task:
            self._reads_task, self._reads = task, set()
        spared = {name for scope, name in self._reads if scope == self._active_scope} if task else set()
        renewed: list[Entry] = []
        for name in dict.fromkeys(names):
            entry = self.entries.get(name)
            if entry is None or not _raw(BY_NAME[name], notes):
                continue
            if entry.expires <= now and name not in spared:
                continue
            if task:
                self._reads.add((self._active_scope, name))
            entry.expires = max(entry.expires, now + self.retention)
            if entry.values is not None:
                if name == "summaries":
                    entry.values = _renewed(entry.values, now, None if name in spared else now - self.retention)
                renewed.append(entry)
        if renewed:
            self._merge([(self._active_scope, renewed, [])])

    def _spared(self) -> set[str]:
        """The items of the scope in use a step of the task now running read (use): none of them expires while it
        runs. With no task running, or another one, none is spared."""
        task = self.current_task(active_only=True)
        if not task or task != self._reads_task:
            self._reads_task, self._reads = task, set()
            return set()
        return {name for scope, name in self._reads if scope == self._active_scope}

    def expire(self, notes: dict[str, Any], now: float | None = None) -> list[str]:
        """Items whose time is up leave the session and the file, but not one the running task read (_spared); their
        names."""
        moment = self.clock() if now is None else now
        spared = self._spared()
        gone = [entry for entry in self.entries.values() if entry.expires <= moment and entry.item not in spared]
        for entry in gone:
            self.expired[entry.item] = entry.said()
            values = entry.values
            self._expired_paths[(self._active_scope, entry.item)] = (
                named_paths(entry.item, BY_NAME[entry.item].load(values)) if values is not None else set())
        self._drop([entry.item for entry in gone], notes)
        if "summaries" not in spared:
            self._expire_reports(notes, moment)
        return [entry.item for entry in gone]

    def _expire_reports(self, notes: dict[str, Any], moment: float) -> None:
        """The page summaries whose own time is up leave the session's report and the file; the rest stay, with their
        times (_stamped). A summary the session holds that the file does not (refused, or not written yet) is left."""
        entry = self.entries.get("summaries")
        if entry is None or entry.values is None:
            return
        fresh = _fresh(entry.values, moment - self.retention)
        if fresh == entry.values:
            return
        gone = [part for part in entry.values.get("reports") or [] if part not in (fresh or {}).get("reports", [])]
        reports = notes.get("reports")
        if gone and isinstance(reports, list):
            left = [part for part in reports if (_clean_summaries({"reports": [part]}) or {}).get("reports", [None])[0]
                    not in gone]
            if left:
                notes["reports"] = left
            else:
                notes.pop("reports", None)
        if "summary" in entry.values and (fresh is None or "summary" not in fresh):
            notes.pop("summary", None)
            notes.pop("summary_url", None)
        writes, deletes = self._rewritten(["summaries"], notes)
        self._apply(writes, deletes)

    def _let_go(self, names: list[str], notes: dict[str, Any]) -> None:
        """These items leave the session's notes and what is remembered (the file is changed by the caller)."""
        for name in names:
            for key in BY_NAME[name].keys:
                notes.pop(key, None)
            self.entries.pop(name, None)
            self._seen[(self._active_scope, name)] = ""

    def _drop(self, names: list[str], notes: dict[str, Any]) -> None:
        self._let_go(names, notes)
        self._apply([], names)

    def _rewritten(self, names: list[str], notes: dict[str, Any]) -> tuple[list[Entry], list[str]]:
        """The rows to write and delete for what the session now holds of these items, after something was taken out
        of them: each keeps its task and times (nothing is remembered anew), and one left empty is let go."""
        writes: list[Entry] = []
        deletes: list[str] = []
        for name in dict.fromkeys(names):
            item, entry = BY_NAME[name], self.entries.get(name)
            if entry is None:
                # Not written through yet: the step's own sync writes what is left.
                continue
            raw = _raw(item, notes)
            self._seen[(self._active_scope, name)] = _mark(raw)
            before = entry.values
            entry.values = item.clean(raw) if raw else None
            if entry.values is not None and name == "summaries":
                entry.values = _stamped(entry.values, before, self.clock())
            if not raw:
                self.entries.pop(name, None)
            if entry.values is None:
                deletes.append(name)
            else:
                writes.append(entry)
        return writes, deletes

    def _unname(self, paths: set[str], notes: dict[str, Any]) -> tuple[list[str], list[Entry], list[str]]:
        """These files and folders taken out of every item that still names one (the folder or file in use, the file
        opened, the file or folder made): what was taken, as said, and the rows to write and delete. What is left of
        an item keeps its task and times: nothing is remembered anew."""
        taken, changed = _taken(paths, notes)
        writes, deletes = self._rewritten(changed, notes)
        return taken, writes, deletes

    def would_forget(self, names: list[str], notes: dict[str, Any]) -> list[str]:
        """What ``forget`` would say for these items, changing nothing (the preview of a forget, I-8): what they are,
        then "also …" for a file or folder one of them names that another item names too."""
        said = [self.entries[name].said() for name in names if name in self.entries]
        known = [name for name in names if name in BY_NAME]
        paths = {path for name in known for path in named_paths(name, notes)}
        let_go = {key for name in known for key in BY_NAME[name].keys}
        taken, _changed = _taken(paths, {key: value for key, value in notes.items() if key not in let_go})
        return said + [f"also {part}" for part in taken]

    def would_forget_summary(self, notes: dict[str, Any]) -> list[str]:
        """What ``forget_summary`` would say, changing nothing."""
        if "summaries" not in self.entries:
            return []
        part, _in_report = _newest_summary(notes)
        if part is None:
            return self.would_forget(["summaries"], notes)
        kept = _clean_summaries(part)
        return [_said_summaries(kept) if kept else "the last page summary"]

    def everything(self) -> list[Entry]:
        """Every remembered item, of every scope: what ``forget_all`` forgets."""
        return [entry for remembered in self._scoped.values() for entry in remembered.values()]

    def forget(self, names: list[str], notes: dict[str, Any]) -> list[str]:
        """Forget these items in the session and in the file, in one transaction; what they were, as said. A file or
        folder one of them names is forgotten with it wherever another item names it too (the file opened is also the
        file in use): said after them, as "also …"."""
        require("memory", "contextstore.ContextStore.forget")
        said = [self.entries[name].said() for name in names if name in self.entries]
        known = [name for name in names if name in BY_NAME]
        paths = {path for name in known for path in named_paths(name, notes)}
        self._let_go(known, notes)
        for name in known:
            self.expired.pop(name, None)
        for (scope, name), named in list(self._expired_paths.items()):
            if named & paths:
                self._expired.get(scope, {}).pop(name, None)
                self._expired_paths.pop((scope, name))
        taken, writes, deletes = self._unname(paths, notes) if paths else ([], [], [])
        elsewhere = self._unname_elsewhere(paths) if paths else []
        changes = [(self._active_scope, writes, [*known, *deletes]), *elsewhere]
        self._apply_scopes(changes, [(entry.scope, entry.item) for _scope, rows, _deletes in changes for entry in rows])
        return said + [f"also {part}" for part in taken]

    def _unname_elsewhere(self, paths: set[str]) -> list[tuple[str, list[Entry], list[str]]]:
        """These files and folders taken out of every other scope's items too, as _unname takes them out of the
        session's (Phase 7: a forgotten file is forgotten wherever it is remembered): each scope's rows to write and
        delete. Those scopes' items are changed in the session's memory of them, so entering one later finds none."""
        active = self._active_scope
        changes: list[tuple[str, list[Entry], list[str]]] = []
        try:
            for scope in [name for name in self._scoped if name != active]:
                self._point(scope)
                held: dict[str, Any] = {}
                for entry in self.entries.values():
                    if entry.values is not None:
                        held.update(BY_NAME[entry.item].load(entry.values))
                _taken, writes, deletes = self._unname(paths, held)
                changes.append((scope, writes, deletes))
        finally:
            self._point(active)
        return changes

    def forget_summary(self, notes: dict[str, Any]) -> list[str]:
        """The newest page summary only, in the session and in the file: the summary said last when the report does
        not hold it (key sentences, said without a model), else the report's last entry, with the summary said last
        when it is that entry's. The rest of the report stays, with its task and times. What was forgotten, as said."""
        require("memory", "contextstore.ContextStore.forget_summary")
        if "summaries" not in self.entries:
            return []
        part, in_report = _newest_summary(notes)
        if part is None:
            return self.forget(["summaries"], notes)
        if in_report:
            reports = list(notes["reports"])[:-1]
            if reports:
                notes["reports"] = reports
            else:
                notes.pop("reports", None)
        # The summary said last goes with it: its own, or the entry's.
        notes.pop("summary", None)
        notes.pop("summary_url", None)
        kept = _clean_summaries(part)
        writes, deletes = self._rewritten(["summaries"], notes)
        self._apply_scopes([(self._active_scope, writes, deletes)], [(entry.scope, entry.item) for entry in writes])
        return [_said_summaries(kept) if kept else "the last page summary"]

    def written(self, name: str, notes: dict[str, Any]) -> bool:
        """The file holds exactly what may be kept of what the session holds for this item (no row when that is
        nothing), read from the file itself, and no write failed."""
        item = BY_NAME[name]
        raw = _raw(item, notes)
        values = item.clean(raw) if raw else None
        held = self.stored(scope=self._active_scope).get(name)
        expected = None if values is None else json.loads(json.dumps(values, sort_keys=True))
        found = _without_times(held[1]) if held is not None else None
        return not self.failed and found == expected

    def forget_all(self, notes: dict[str, Any]) -> list[str]:
        """Forget every item, in the session and in the file (rows of any item, known or not)."""
        require("memory", "contextstore.ContextStore.forget_all")
        said = [entry.said() for entry in self.ordered()]
        names = [item.name for item in ITEMS]
        for name in names:
            for key in BY_NAME[name].keys:
                notes.pop(key, None)
            self._seen[(self._active_scope, name)] = ""
        # Every scope's, and the names of what expired: the current one's dicts stay the ones ``entries`` and
        # ``expired`` are.
        for remembered in self._scoped.values():
            remembered.clear()
        for gone in self._expired.values():
            gone.clear()
        self._expired_paths.clear()
        self._apply_scopes([(ALL, [], [ALL])])
        # The copies of a damaged memory file set aside hold remembered items too: they go with the rest.
        self.copies_removed = sum(prune_set_aside(copied, keep=0) for copied in self._copied())
        return said

    def age(self, name: str) -> float | None:
        """How long ago this item of the scope in use was last changed, in seconds; None when it is not held."""
        entry = self.entries.get(name)
        return None if entry is None else max(0.0, self.clock() - entry.updated)

    def remembered_only(self, name: str, notes: dict[str, Any]) -> bool:
        """True while the session holds an item exactly as it was loaded from the file: it was remembered, not seen
        or made in this session (or in this project since it was entered)."""
        loaded = self._loaded.get((self._active_scope, name), "")
        return bool(loaded) and loaded == _mark(_raw(BY_NAME[name], notes))

    def not_removed(self, *, one: bool) -> str:
        """After a forget: "" when the file holds none of it, else what a reply says instead of "Forgotten" (the
        session let it go; the file refused, and the next write-through tries again, _apply_scopes)."""
        if not self.failed:
            return ""
        them, they = ("it", "it") if one else ("them", "they")
        where = self.path.name if self.path is not None else "memory"
        if self.forgets_kept:
            whole = sorted({BY_NAME[name].label + self._in_scope(scope) for scope, name in self._partial
                            if name in BY_NAME})
            rest = (f" If that has to wait for the start, I will forget all of {' and '.join(whole)} then."
                    if whole else "")
            return (f"here, but I could not remove {them} from {where} ({self.failed}) yet. I will remove {them} after "
                    f"your next command, or when I start again.{rest}")
        return (f"here, but I could not remove {them} from {where} ({self.failed}), so {they} may come back after a "
                "restart. I will try again after your next command.")

    def _in_scope(self, scope: str) -> str:
        """Where an item is, said after its label when it is not the current scope's."""
        if scope == self._active_scope:
            return ""
        return " outside any project" if scope.startswith("session:") else f" in project {scope}"

    def holds_nothing(self) -> bool:
        """True when the file holds no row of any scope, read from the file itself, and nothing waits to be written
        (for "forget the context")."""
        try:
            with self._db() as db:
                count = int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0])
        except (sqlite3.Error, OSError) as error:
            self.failed = f"{type(error).__name__}: {error}"[:200]
            return False
        return count == 0 and not self.waiting() and not any(self._scoped.values()) and not self.set_aside_left()

    def run_only(self) -> bool:
        """True when nothing is kept on disk: the command line's memory, or the window's when its file could not be
        opened. What it forgets is forgotten for this run only, and the memory file is not changed."""
        return self.path is None

    # -- questions --------------------------------------------------------------------------------------------------

    def ordered(self, task: str | None = None, *, scope: str | None = None) -> list[Entry]:
        """What is remembered, newest first; only the items of ``task`` and/or ``scope`` when given."""
        if scope is None:
            found = [entry for entry in self.entries.values() if task is None or entry.task == task]
        else:
            buckets = self._scoped.get(scope, {})
            found = [entry for entry in buckets.values() if task is None or entry.task == task]
        return sorted(found, key=lambda entry: (entry.updated, entry.order), reverse=True)

    def newest(self, *, scope: str | None = None) -> Entry | None:
        found = self.ordered(scope=scope)
        return found[0] if found else None

    def forget_scope(self, scope: str, notes: dict[str, Any]) -> list[str]:
        """Forget every item of one scope (REQ-P8-005.4), in the session when it is the current one and in the file
        (every row of that scope, known item or not), and the names of its expired items; other scopes are left as
        they are. What was forgotten, as said, newest first."""
        require("memory", "contextstore.ContextStore.forget_scope")
        remembered = self._scoped.get(scope, {})
        said = [entry.said() for entry in self.ordered(scope=scope)]
        for name in list(remembered):
            if scope == self._active_scope:
                for key in BY_NAME[name].keys:
                    notes.pop(key, None)
            self._seen[(scope, name)] = ""
        remembered.clear()
        self._expired.get(scope, {}).clear()
        self._expired_paths = {key: named for key, named in self._expired_paths.items() if key[0] != scope}
        self._apply_scopes([(scope, [], [ALL])])
        return said

    def current_task(self, *, active_only: bool = False) -> str:
        """"This task": the task of several steps or plan in progress; with none, the task of the newest item."""
        try:
            active = str(self.task_source() or "")
        except Exception:
            active = ""
        if active or active_only:
            return active
        newest = self.newest()
        return newest.task if newest is not None else ""


# ---------------------------------------------------------------------------------------------------------------
# A forget asks first (I-8 of C1 §5.3; Ahmad's Q6, 2026-11-16). Its approval is bound to the items as they were
# previewed: the capability's binder writes their fingerprint as the step's FORGET_BOUND argument before the question,
# and the forget compares it again when it runs (voice_os.remember, voice_os.fileagent).

FORGET_BOUND = "items"
FORGET_CHANGED = "What I remember changed since I asked, so I forgot nothing. Say it again."
_FINGERPRINT = re.compile(r"[0-9a-f]{16}")


def fingerprint(entries: Iterable[Entry]) -> str:
    """These items as they are now, as 16 hex characters of the SHA-256 of each one's scope, name, task, times and
    kept values. Never the words: it is a step's argument, which the audit log and the effect log keep."""
    rows = sorted((entry.scope, entry.item, entry.task, entry.created, entry.updated,
                   json.dumps(entry.values, sort_keys=True)) for entry in entries)
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()[:16]


def forget_arguments_ok(arguments: dict[str, str]) -> bool:
    """A forget takes no spoken argument; the one its binder adds is a fingerprint."""
    return set(arguments) <= {FORGET_BOUND} and all(_FINGERPRINT.fullmatch(value) for value in arguments.values())


def forget_changed(arguments: dict[str, str], entries: Iterable[Entry]) -> bool:
    """True when a forget may not run: it carries no fingerprint (never bound), or the items are no longer the ones
    its question previewed."""
    return arguments.get(FORGET_BOUND) != fingerprint(entries)


def _everything(ctx: Any) -> list[Entry]:
    memory = getattr(ctx, "memory", None)
    return memory.everything() if memory is not None else []


def _set_aside_left(ctx: Any) -> list[Path]:
    """The damaged copies of the memory file still on disk, which "forget the context" deletes with the rest."""
    left = getattr(getattr(ctx, "memory", None), "set_aside_left", None)
    return list(left()) if callable(left) else []


def preview_forget_all(_arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """What "forget the context" will forget, said before its approval: a count, never a name (its replies name no
    item), and the damaged copies set aside when there are any, in its reply's words (review r1 S2)."""
    count = len(_everything(ctx))
    copies = ", and the damaged copies of the memory file I had set aside" if _set_aside_left(ctx) else ""
    return (f"I will forget everything I keep about the work in hand: {count} remembered item"
            f"{'' if count == 1 else 's'}, and this session's folder, file, options and likes{copies}."), True


def _all_bound(ctx: Any) -> str:
    """The fingerprint "forget the context" is bound to: every item's, and with damaged copies on disk, their names
    and sizes too (review r1 S2); with none, exactly the items' fingerprint."""
    bound = fingerprint(_everything(ctx))
    copies: list[tuple[str, int]] = []
    for copy in _set_aside_left(ctx):
        try:
            size = copy.stat().st_size
        except OSError:
            size = -1
        copies.append((copy.name, size))
    if not copies:
        return bound
    return hashlib.sha256(json.dumps([bound, sorted(copies)]).encode("utf-8")).hexdigest()[:16]


def bind_forget_all(arguments: dict[str, str], ctx: Any) -> str:
    arguments[FORGET_BOUND] = _all_bound(ctx)
    return ""


def forget_all_changed(arguments: dict[str, str], ctx: Any) -> bool:
    return arguments.get(FORGET_BOUND) != _all_bound(ctx)


def age_said(seconds: float) -> str:
    """An item's age as the planner is told it (REQ-P8-005.2): "under a minute old", "5 minutes old", "1 day old"."""
    for unit, size in (("day", 24 * 3600), ("hour", 3600), ("minute", 60)):
        if seconds >= size:
            count = int(seconds // size)
            return f"{count} {unit}{'' if count == 1 else 's'} old"
    return "under a minute old"


def _aged(memory: ContextStore, name: str) -> str:
    """The age said after an item the planner is given from memory, such as " (3 days old)"; "" when the store does
    not hold it. No colon: a line's kind is read from what comes before its first one (voice_os.consent)."""
    age = memory.age(name)
    return "" if age is None else f" ({age_said(age)})"


def planner_notes(notes: dict[str, Any], memory: ContextStore | None, *, cloud: bool,
                  settings: AgentSettings) -> list[str]:
    """The result titles and the page summary as the autopilot's observation gives them (voice_os.ptt Actor._observe):
    what was loaded from the file and not seen again is labelled remembered, not on the screen, with its age (it may be
    a week old; REQ-P8-005.2).
    For a ``cloud`` planner, the titles only with cloud_choice_text or cloud_page_text (as voice_os.choose gives search
    results to a cloud model) and the summary, derived from page text, only with cloud_page_text."""
    titles = not cloud or settings.cloud_choice_text or settings.cloud_page_text
    page_text = not cloud or settings.cloud_page_text
    lines: list[str] = []
    results = notes.get("results")
    if titles and isinstance(results, list) and results:
        listed = " | ".join(f"{number}. {title}" for number, title in enumerate(results[:10], 1))
        if memory is not None and memory.remembered_only("search", notes):
            lines.append(f"Results remembered from earlier{_aged(memory, 'search')}, not on the screen: {listed}")
        else:
            lines.append(f"Video results seen: {listed}")
    summary = notes.get("summary")
    if page_text and isinstance(summary, str) and summary:
        if memory is not None and memory.remembered_only("summaries", notes):
            lines.append(f"Page summary remembered from earlier{_aged(memory, 'summaries')}, not on the screen: "
                         f"{summary}")
        else:
            lines.append(f"Last page summary: {summary}")
    return lines
