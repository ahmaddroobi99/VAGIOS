"""The live log: each audit record as one voice → action → effect trace, and the feed of new ones.

A trace is the record as the page shows it, nothing added from elsewhere: the words (``goal``), the capability and its
arguments, the tier, the approval, the outcome, whether it was verified and the evidence, and, once capabilities declare
them (C1, docs/gios/phase-c/C1_ACTION_REGISTRY.md), ``effects``, ``category``, ``reversible``, ``rollback``,
``step_tier`` and ``contract_schema``. ``status`` is the outcome class voice_os.contracts.classify gives the record, the
same judgement the runtime makes.

A private capability's record holds only lengths ("Said 42 characters; the words are not kept.", "Private evidence: 42
characters."); the trace keeps them as they are, marked ``private``, and nothing here looks for the words elsewhere.

Records are untrusted text (a goal can hold a page's words): the trace is data for JSON, and the page puts every field
in the document as text, never as markup. Long strings are clipped (MAX_TEXT, MAX_ARGUMENT) so one record cannot make
the page slow.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from voice_os.console.follow import Cursor, Follower, tail
from voice_os.console.sources import Sources
from voice_os.contracts import classify

MAX_TEXT = 2000
MAX_ARGUMENT = 500
MAX_ARGUMENTS = 40
MAX_EXTRA = 12
MAX_PANEL_LINE = 1000
RECENT_MOST = 1000
# The keys a trace shows by name; any other key of a record goes into ``extra``.
_TEXT_KEYS = ("ts", "task_id", "action_id", "step_id", "goal", "capability", "target_identity", "approval", "outcome",
              "evidence", "source", "category", "reversible", "rollback")
_FLAG_KEYS = ("verified", "dry_run", "read_only", "late")
_NUMBER_KEYS = ("tier", "step_tier", "contract_schema")
_KNOWN = frozenset({*_TEXT_KEYS, *_FLAG_KEYS, *_NUMBER_KEYS, "arguments", "effects"})
# What voice_os.runtime.Runtime._log and voice_os.contracts.private_evidence write for a private capability.
_PRIVATE_OUTCOME = re.compile(r"^(?:Said|Read) \d+ characters")
_PRIVATE_EVIDENCE = "Private evidence: "
_PANEL_TIME = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:?\d\d)?)\s+(.*)$")


def clip(value: Any, limit: int = MAX_TEXT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def is_private(record: Mapping[str, Any]) -> bool:
    """True for the record of a private capability: it holds lengths, not words."""
    return bool(_PRIVATE_OUTCOME.match(str(record.get("outcome") or ""))) or str(
        record.get("evidence") or "").startswith(_PRIVATE_EVIDENCE)


def trace(record: Mapping[str, Any]) -> dict[str, Any]:
    """The record as one trace for the page: the named fields, clipped; ``status``; ``private``; other keys in
    ``extra``. Fields the record does not have are left out (an older record has no effects)."""
    item: dict[str, Any] = {}
    for key in _TEXT_KEYS:
        if record.get(key) not in (None, ""):
            item[key] = clip(record[key])
    for key in _FLAG_KEYS:
        if isinstance(record.get(key), bool):
            item[key] = record[key]
    for key in _NUMBER_KEYS:
        number = _number(record.get(key))
        if number is not None:
            item[key] = number
    arguments = record.get("arguments")
    if isinstance(arguments, Mapping):
        item["arguments"] = {clip(key, 80): clip(value, MAX_ARGUMENT)
                             for key, value in list(arguments.items())[:MAX_ARGUMENTS]}
    effects = record.get("effects")
    if isinstance(effects, str):
        effects = [effects]
    if isinstance(effects, (list, tuple, set, frozenset)):
        item["effects"] = sorted({clip(kind, 40) for kind in effects})
    extra = {key: clip(value, MAX_ARGUMENT) for key, value in record.items()
             if isinstance(key, str) and key not in _KNOWN}
    if extra:
        item["extra"] = dict(list(extra.items())[:MAX_EXTRA])
    item["status"] = classify(record).value
    item["private"] = is_private(record)
    return item


def parse_record(line: str) -> dict[str, Any] | None:
    """The JSON object on one line of the audit log, or None for a line that is not one."""
    try:
        value = json.loads(line)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def panel_line(line: str) -> dict[str, str]:
    """One line of the Voice OS window's log: its time when it starts with one, its text, and a level (warning for
    the speech engine's warnings, else info)."""
    found = _PANEL_TIME.match(line)
    when, text = (found.group(1), found.group(2)) if found else ("", line)
    level = "warning" if text.startswith(("WARNING", "ERROR", "Traceback")) or " error" in text.lower() else "info"
    return {"ts": when, "text": clip(text, MAX_PANEL_LINE), "level": level}


def recent(sources: Sources, count: int) -> dict[str, Any]:
    """The last ``count`` traces and runtime log lines, with the cursors a stream continues from."""
    count = max(1, min(count, RECENT_MOST))
    lines, cursor = tail(sources.audit, count)
    traces: list[dict[str, Any]] = []
    skipped = 0
    for line in lines:
        record = parse_record(line)
        if record is None:
            skipped += 1
            continue
        traces.append(trace(record))
    panel, panel_cursor = tail(sources.panel_log, min(count, 200))
    return {"traces": traces, "skipped": skipped, "cursor": cursor.text(),
            "panel": [panel_line(line) for line in panel], "panel_cursor": panel_cursor.text()}


@dataclass
class LiveFeed:
    """New traces from the audit log and new lines of the runtime log, from the given cursors (or the files' ends)."""

    sources: Sources
    audit_from: Cursor | None = None
    panel_from: Cursor | None = None
    _audit: Follower = field(init=False)
    _panel: Follower = field(init=False)

    def __post_init__(self) -> None:
        self._audit = Follower(self.sources.audit, self.audit_from)
        self._panel = Follower(self.sources.panel_log, self.panel_from)

    def cursors(self) -> dict[str, str]:
        return {"cursor": self._audit.position().text(), "panel_cursor": self._panel.position().text()}

    def poll(self) -> list[tuple[str, dict[str, Any]]]:
        """Events since the last poll, as (kind, data): ``reset`` (a file was replaced, cut short or removed),
        ``trace`` and ``panel``."""
        events: list[tuple[str, dict[str, Any]]] = []
        audit = self._audit.poll()
        if audit.reset:
            events.append(("reset", {"file": "audit", "why": audit.reset}))
        for line in audit.lines:
            record = parse_record(line)
            if record is not None:
                events.append(("trace", trace(record)))
        panel = self._panel.poll()
        if panel.reset:
            events.append(("reset", {"file": "panel", "why": panel.reset}))
        events.extend(("panel", panel_line(line)) for line in panel.lines)
        return events
