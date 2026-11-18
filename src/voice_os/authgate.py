"""The authorisation boundary (RFC-01, docs/gios/rfcs/RFC-01-unified-authorization-gateway.md) and its effect log.

This module imports, of voice_os, only the leaf contract ``authz``, the broker ``approvals`` and ``paths`` (RFC-01 Q1,
§4.1; tests/test_authgate.py pins the set), so it never joins the runtime's import tangle.

The effect log (C2 audit completeness, Ahmad 2026-11-18): ``EffectLog`` writes the events of voice_os.authz's
contract, schema ``aios.effect-event/1`` (the events, their fields, the lifecycle and what each event means as a
lifecycle_states.State are documented there, with the reader ``authz.outcomes``). Its policies:

- **File.** ``state/effects.jsonl``, beside the approvals trail (``Gateway`` puts it next to its broker's trail; a
  broker without a trail, as in the tests, keeps the events in memory only: ``EffectLog.events``). Created mode 600 in
  folders made 700 (voice_os.paths.private_dir), opened with O_APPEND and O_NOFOLLOW, one JSON object per line, never
  rewritten or truncated. Read-only and dry-run sessions write it too: it is an audit sink (policy.AUDIT_SINKS).
- **Persistence failure.** ``attempted`` is written and fsync'd before its effect starts; when it cannot be, the effect
  does not start and the step fails closed, saying ``UNRECORDED``. A failed write of any other event marks the log
  unhealthy (the effect, if any, has happened: a failed acknowledgement never means it did not), and the gateway then
  refuses every authorisation of tier 1 or more, or of tier 0 with declared effects, with the same sentence, until a
  write succeeds again (each refused request's own ``requested`` and ``denied`` writes are such writes); a tier-0 read
  with no declared effect is allowed and recorded as best it can be. ``write`` never raises.
- **Durability.** Only ``attempted`` is fsync'd; the other events are appended without one, so a power cut can lose
  the last of them, never the ``attempted`` of an effect that started. Such an action then reads as "attempted", and
  as "unknown" after the next start (below).
- **Concurrency.** One process: every write is one ``os.write`` of one whole line under the log's lock, through
  O_APPEND, so lines never interleave; a step's worker thread and the request's thread share the log. ``seq`` is
  given under the same lock, so it follows the file's order.
- **Ordering.** ``seq`` counts up by one per event in a process (from 1 at its start) and ``pid`` names the process:
  (pid, seq) orders one process's events exactly; ``ts`` (UTC, milliseconds) orders processes. A reader must not
  rely on line order across a rotation.
- **Duplicates.** Every event has its own ``event_id`` (a random UUID); a reader collapses a repeated ``event_id``
  (a copied line). A second end for one ``correlation_id`` is never written over: the writer only appends, and
  ``authz.outcomes`` lists it as a conflict.
- **Crash recovery.** A gateway whose log has a file reads it when it starts (``EffectLog.recover``): every
  ``attempted`` with no end (completed, failed, cancelled, or an earlier ``recovered_unknown``) belongs to a process
  that died or was killed while its effect may have been happening; for each, one ``recovered_unknown`` event is
  appended with that action's ids and contract, so its outcome reads "unknown" and the next start does not report it
  again. Nothing is retried or undone.
- **Retention.** When a write would take the file past ``EFFECTS_LIMIT`` (2,000,000 bytes, about 4,000 events) it is
  renamed to ``effects.jsonl.1``, replacing the one before, and a new file begins: at most about 4 MB on disk, the
  newest events kept. Recovery reads both files.
- **Redaction.** Every field is a name, an id, a number or a member of a closed set (``authz.effect_event``); the
  composition roots also pass voice_os.audit.redact, the audit log's secret predicate, which every event goes through
  before it is written (``redact``), as a second net.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from collections import deque
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os.authz import effect_event, unfinished
from voice_os.paths import private_dir

EFFECTS_FILE = "effects.jsonl"
EFFECTS_LIMIT = 2_000_000
# Said when an action is refused because its record cannot be written (the step fails closed with it).
UNRECORDED = "I cannot keep a record of actions right now, so I will not act."


class EffectLog:
    """Append effect events to ``path`` (None: in memory only)."""

    def __init__(self, path: Path | None, *, limit: int = EFFECTS_LIMIT, sync: Callable[[int], None] = os.fsync,
                 redact: Callable[[Any], Any] | None = None) -> None:
        self.path = path
        self.limit = limit
        self.healthy = True
        # The newest events of this process, written or not, for tests and readers in this process.
        self.events: deque[dict[str, object]] = deque(maxlen=1000)
        self._sync = sync
        self._redact = redact
        self._seq = 0
        self._lock = threading.Lock()

    @property
    def rotated(self) -> Path | None:
        """Where the file goes when it is full: effects.jsonl.1."""
        return None if self.path is None else self.path.with_name(self.path.name + ".1")

    def write(self, event: dict[str, object], *, durable: bool = False) -> bool:
        """Append ``event`` (its ``seq`` and ``pid`` given here) as one line; with ``durable``, fsync'd before this
        returns. Whether it reached the file (always True in memory). Never raises."""
        with self._lock:
            self._seq += 1
            event = {**event, "seq": self._seq, "pid": os.getpid()}
            try:
                if self._redact is not None:
                    event = self._redact(event)
                line = (json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii")
            except Exception:
                self.healthy = False
                return False
            self.events.append(event)
            if self.path is None:
                return True
            try:
                self._append(self.path, line, durable)
            except OSError:
                self.healthy = False
                return False
            self.healthy = True
            return True

    def read(self) -> list[dict[str, object]]:
        """Every event in the rotated file, then the file, in their order; unreadable lines skipped."""
        found: list[dict[str, object]] = []
        for path in (self.rotated, self.path):
            if path is None:
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for line in lines:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict):
                    found.append(event)
        return found

    def recover(self) -> list[dict[str, object]]:
        """At start: one ``recovered_unknown`` for every ``attempted`` the file holds with no end (crash recovery,
        above). The events written."""
        written = []
        for attempted in unfinished(self.read()):
            event = recovered(attempted)
            if event is not None:
                self.write(event)
                written.append(event)
        return written

    def _append(self, path: Path, line: bytes, durable: bool) -> None:
        private_dir(path.parent)
        try:
            size = os.lstat(path).st_size
        except FileNotFoundError:
            size = 0
        if size and size + len(line) > self.limit and self.rotated is not None:
            os.replace(path, self.rotated)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        try:
            # One write of the whole line: with O_APPEND it lands after every line before it, never inside one.
            written = os.write(descriptor, line)
            if written != len(line):
                raise OSError("short write to the effect log")
            if durable:
                self._sync(descriptor)
        finally:
            os.close(descriptor)


def recovered(attempted: Mapping[str, object]) -> dict[str, object] | None:
    """The ``recovered_unknown`` event for an ``attempted`` with no end, carrying its action's ids and contract; None
    when that event cannot be read as one of the contract's."""
    try:
        return effect_event(
            "recovered_unknown", ts=now(), event_id=uuid.uuid4().hex, reason="no_end", execution="unknown",
            authorization="granted", **{key: attempted.get(key) for key in _CARRIED})
    except (TypeError, ValueError):
        return None


# What a recovered_unknown keeps of its attempted event.
_CARRIED = ("correlation_id", "task_id", "step_id", "action_id", "owner", "capability", "tier", "effects", "category",
            "reversible", "rollback", "verdict", "approval", "digest", "grant_id")


def now() -> str:
    """The time an event is written: UTC, milliseconds."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

