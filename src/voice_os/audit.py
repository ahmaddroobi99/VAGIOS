"""Append-only action log. Secret-looking fields are not stored."""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os.paths import append_private

# Records kept in memory; the file keeps them all. Past the limit the older half is dropped.
KEEP = 2000
_SECRET = re.compile(r"password|token|secret|api[_-]?key|authorization", re.IGNORECASE)


class AuditLog:
    def __init__(self, path: Path | None = None, source: str = ""):
        self.path = path
        # Where the commands come from, kept on every record when set: "command line" for `voice-os run`.
        self.source = source
        self.records: list[dict[str, Any]] = []
        if path is not None and path.is_file():
            self._load_last(path)
        # Every record appended or loaded so far, including ones dropped from memory.
        self.count = len(self.records)
        # A timed-out step's worker can append from its own thread while a request appends from another.
        self._lock = threading.Lock()

    def mark(self) -> int:
        """A position to pass to since() later."""
        return self.count

    def since(self, mark: int) -> list[dict[str, Any]]:
        """Records appended after mark (as many as are still in memory), without the rows a worker wrote late for
        an earlier step that timed out ("late", voice_os.runtime.Runtime._late): they are not this request's."""
        with self._lock:
            new = self.count - mark
            items = self.records[-new:] if new > 0 else []
        return [item for item in items if not item.get("late")]

    def append(self, record: dict[str, Any]) -> dict[str, Any]:
        payload = {"ts": _now(), **record}
        if self.source:
            payload.setdefault("source", self.source)
        clean: dict[str, Any] = redact(payload)
        with self._lock:
            self.records.append(clean)
            self.count += 1
            if len(self.records) > KEEP:
                # A long session must not grow without bound.
                del self.records[: len(self.records) - KEEP // 2]
            if self.path is not None:
                # Mode 600 when the log is new: it holds what was asked and done.
                append_private(self.path, json.dumps(clean, ensure_ascii=True) + "\n")
        return clean

    def last_failure(self) -> str:
        for item in reversed(self.records):
            if item.get("verified") is not False:
                continue
            outcome = str(item.get("outcome") or "").strip()
            if not outcome:
                continue
            evidence = str(item.get("evidence") or "").strip()
            if evidence and evidence not in outcome:
                return f"{outcome} Evidence: {evidence}."
            return outcome
        return "Nothing has failed."

    def latest(self) -> str:
        if not self.records:
            return "There is no log."
        item = self.records[-1]
        capability = item.get("capability") or "action"
        outcome = item.get("outcome") or ""
        verified = item.get("verified")
        return f"Last action: {capability}. {outcome} Verified {verified}."

    def _load_last(self, path: Path) -> None:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for line in reversed(lines):
            if not line.strip():
                continue
            try:
                self.records.append(json.loads(line))
            except json.JSONDecodeError:
                return
            return


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        clean: dict[Any, Any] = {}
        for key, item in value.items():
            if _SECRET.search(str(key)):
                clean[key] = "[redacted]"
            else:
                clean[key] = redact(item)
        return clean
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
