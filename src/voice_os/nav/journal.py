"""The undo record of a changed setting: one JSON-lines file per kind, written ahead, read back by "undo".

Each change appends "intent" (what is about to change: the old and the new value) before it is made, then "done"
once the change was read back, or "failed"; an undo appends "undone". Every line is flushed and synced to the disk
before the next step (as voice_os.filejournal's journal), the file is mode 600 in a folder made 700
(voice_os.paths.open_private), and lines are only ever added. A change whose "intent" has no outcome (Voice OS
stopped in between) is reported as unsure, never undone blindly. Lines that cannot be read are skipped. Only the
newest MAX_BYTES of the file are read.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from voice_os.paths import open_private

MAX_BYTES = 1024 * 1024
_EVENTS = frozenset({"intent", "done", "failed", "undone"})


@dataclass
class Entry:
    """One change: its id, what the intent line said, and how far it got ("intent", "done", "failed", "undone")."""

    id: str
    record: dict[str, Any]
    state: str = "intent"
    at: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def append(path: Path, event: str, entry_id: str, /, **values: Any) -> None:
    """Add one line, synced to the disk before this returns."""
    if event not in _EVENTS:
        raise ValueError(f"unknown journal event {event!r}")
    line = json.dumps({"event": event, "id": entry_id, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **values},
                      ensure_ascii=False, sort_keys=True)
    descriptor = open_private(path)
    try:
        os.write(descriptor, (line + "\n").encode("utf-8"))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def entries(path: Path) -> list[Entry]:
    """Every change in the journal, oldest first."""
    try:
        with path.open("rb") as stream:
            size = stream.seek(0, os.SEEK_END)
            stream.seek(max(0, size - MAX_BYTES))
            data = stream.read()
    except OSError:
        return []
    found: dict[str, Entry] = {}
    for raw in data.decode("utf-8", errors="replace").splitlines():
        try:
            line = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(line, dict) or line.get("event") not in _EVENTS or not isinstance(line.get("id"), str):
            continue
        event, entry_id = line.pop("event"), line.pop("id")
        at = str(line.pop("at", ""))
        if event == "intent":
            found[entry_id] = Entry(entry_id, line, "intent", at)
        elif entry_id in found:
            held = found[entry_id]
            held.state = event
            held.extra.update(line)
    return list(found.values())


def latest(path: Path) -> Entry | None:
    """The newest change that may still be put back: done, or of unknown outcome (an intent with no outcome). A
    failed change and an undone one are passed over."""
    for entry in reversed(entries(path)):
        if entry.state in {"done", "intent"}:
            return entry
    return None
