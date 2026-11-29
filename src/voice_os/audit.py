"""Append-only action log. Secrets are not stored: neither fields named like one nor values shaped like one.

Every record passes redact before it is kept or written: a field whose key names a secret (password, token, …) is
replaced whole, and every string or bytes value and every key anywhere in the record (the spoken goal, arguments, outcomes, evidence, in
lists and nested maps) has what voice_os.files.scrub_text finds (the shared predicate of every cloud prompt: labelled
values, key and token prefixes, private key blocks, a password inside an address) replaced, as well as the value of a
private query parameter of an address (sig=, code=, X-Amz-Signature= …) and the word after a spoken secret's name
("password hunter2"). What it covers is recorded in docs/DECISIONS.md (2026-11-11, sec-s2-approvals-and-audit).
"""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os.contracts import classify
from voice_os.files import scrub_text
from voice_os.lifecycle_states import NOT_ACHIEVED, OUTCOME
from voice_os.paths import append_private

# Records kept in memory; the file keeps them all. Past the limit the older half is dropped.
KEEP = 2000
_SECRET = re.compile(r"password|token|secret|api[_-]?key|authorization", re.IGNORECASE)
REDACTED = "[redacted]"
# Query parameters of an address whose value grants access by itself: a signature, an OAuth code or state, a session,
# a one-time code, a key; the name may have a prefix (X-Amz-Signature, client_secret). Other parameters (q=, page=,
# keywords=) are kept.
_PRIVATE_QUERY = re.compile(
    r"(?i)([?&#;](?:[a-z0-9]+[_.-])*(?:sig|signature|credential|session|sessionid|sid|auth|otp|nonce|ticket|key|apikey"
    r"|code|state|jwt|token|secret|password|pass|pwd)=)[^&#\s\"']+"
)
# A secret's name said aloud, then its value: "password hunter2", "my api key is abc", "the token is abc". After the
# names that also start ordinary phrases (secret, token, pin) only "is" or "was" counts, and the words that usually
# follow a name without being a value ("password field", "password manager") are kept.
_SPOKEN = re.compile(
    r"(?i)\b((?:(?:password|passwd|pwd|passphrase|passcode|pass code|pin code|api key|access key)s?(?:\s+(?:is|was|=|:))?"
    r"|(?:secret|token|pin)s?\s+(?:is|was))\s+)"
    r"(?!(?:field|box|form|page|settings|setting|manager|prompt|dialog|input|reset|change|again|here|there|for|in|into"
    r"|on|from|the|a|an|and|or|please|now|it|that|this|window|screen|file|files|menu|tab|button|is|was|wrong|incorrect"
    r"|missing|required|saved|correct|right)\b)"
    r"[^\s.,;!?]+"
)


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
        """The newest record of something that failed. A step that waits for approval, a dry run's preview and a stop
        did not fail, so they are passed over."""
        for item in reversed(self.records):
            if item.get("verified") is not False:
                continue
            # Of these, only failed, blocked and unconfirmed (voice_os.lifecycle_states.NOT_ACHIEVED) are a failure.
            if OUTCOME[classify(item).value] not in NOT_ACHIEVED or item.get("evidence") == "dry run":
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
        """Keep the log's newest whole record, read from the end in pieces (C6, W5-D): never the whole log, which
        grows for the life of the install, and a last line that was only half written (a crash, a full disk) leaves
        the whole line before it. At most ``scan`` bytes are read; a log with no whole record in them keeps none."""
        import os

        piece, scan = 64 * 1024, 1024 * 1024
        try:
            with path.open("rb") as file:
                position = end = file.seek(0, os.SEEK_END)
                head = b""  # the start of the oldest line read so far, not yet known to be whole
                while position > 0 and end - position < scan:
                    size = min(piece, position)
                    position -= size
                    file.seek(position)
                    lines = (file.read(size) + head).split(b"\n")
                    # Unless the file's start was reached, the first line read may be the end of a longer one.
                    head = lines.pop(0) if position > 0 else b""
                    for line in reversed(lines):
                        try:
                            record = json.loads(line.decode("utf-8")) if line.strip() else None
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            continue  # torn, or not a record: the line before it
                        if isinstance(record, dict):
                            self.records.append(record)
                            return
        except OSError:
            return


def redact(value: Any) -> Any:
    """``value`` with every field named like a secret replaced and every string scrubbed (redact_text), at any depth."""
    if isinstance(value, dict):
        clean: dict[Any, Any] = {}
        for key, item in value.items():
            # A key may itself be a secret ({"ghp_…": 1}); it is scrubbed as a value is.
            name = redact_text(key) if isinstance(key, str) else key
            if _SECRET.search(str(key)):
                clean[name] = REDACTED
            else:
                clean[name] = redact(item)
        return clean
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, (bytes, bytearray)):
        # Kept as text (JSON has no bytes), scrubbed like any other.
        return redact_text(bytes(value).decode("utf-8", errors="replace"))
    return value


def redact_text(text: str) -> str:
    """``text`` with a private query value, a spoken secret's value and anything scrub_text finds replaced."""
    text = _PRIVATE_QUERY.sub(lambda found: found.group(1) + REDACTED, text)
    text = _SPOKEN.sub(lambda found: found.group(1) + REDACTED, text)
    return scrub_text(text)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
