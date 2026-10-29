"""Append-only action log. Secret-looking fields are not stored."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

_SECRET = re.compile(r"password|token|secret|api[_-]?key|authorization", re.IGNORECASE)


class AuditLog:
    def __init__(self, path: Path | None = None):
        self.path = path
        self.records: list[dict] = []
        if path is not None and path.is_file():
            self._load_last(path)

    def append(self, record: dict) -> dict:
        payload = {"ts": _now(), **record}
        clean = redact(payload)
        self.records.append(clean)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(clean, ensure_ascii=True) + "\n")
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


def redact(value):
    if isinstance(value, dict):
        clean = {}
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
