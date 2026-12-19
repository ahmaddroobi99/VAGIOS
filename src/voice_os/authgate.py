"""The authorisation boundary (RFC-01, docs/gios/rfcs/RFC-01-unified-authorization-gateway.md) and its effect log.

This module imports, of voice_os, only the leaf contract ``authz``, the broker ``approvals`` and ``paths`` (RFC-01 Q1,
§4.1; tests/test_authgate.py pins the set), so it never joins the runtime's import tangle.

``Gateway`` (unit A2) is the one place permission is decided: ``authorise`` (RFC-01 §4.3's fixed order, deny by
default), ``ask`` and ``confirm`` (the broker's question and the person's words), ``executing`` (the only way to act,
holding a grant), ``revoke`` and ``stop``. One gateway per process (I-A4): the actor makes it and hands it to the
runtime, the forms and the writer. The effect guard (``current``, ``require``, ``MODE``, ``PRIMITIVES``, §4.6) is at every effect primitive (GATE-3);
it does nothing until the person's config/agent.txt turns it on (``LIMIT``, ``limit``: "off" as shipped).

The effect log (C2 audit completeness, Ahmad 2026-11-18): ``EffectLog`` writes the events of voice_os.authz's
contract, schema ``aios.effect-event/2`` (the events, their fields, the lifecycle and what each event means as a
lifecycle_states.State are documented there, with the reader ``authz.outcomes``). Its policies:

- **File.** ``state/effects.jsonl``. Every production composition root passes it: the window (voice_os.panel),
  ``voice-os run`` (__main__.build_actor) and ``voice-os listen`` (voice_os.engine.Engine), so the window and the
  command line share it (the lock below). A log made with no file fails every durable write, so an effect then does
  not start (C2-2: a forgotten file fails closed); only ``EffectLog.memory()``, the parts' test-only defaults, keeps
  its events in memory (``EffectLog.events``) and lets effects run. Created mode 600 in folders made 700
  (voice_os.paths.private_dir); opened with O_APPEND, O_NOFOLLOW and O_NONBLOCK, and written only when it is a
  regular file of this user (a wider mode is made 600), read only so too, so a link, a FIFO or a device put in its
  place is refused and never waited on (C2-11); one JSON object per line, never rewritten or truncated. Read-only and
  dry-run sessions write it too: it is an audit sink (policy.AUDIT_SINKS).
- **Persistence failure.** ``attempted`` is written and fsync'd before its effect starts; when it cannot be, the effect
  does not start, the step fails closed saying ``UNRECORDED``, and the attempt gets a ``failed`` end (not started)
  as best it can, since its line may still reach the disk (C2-14). A failed write of any other event marks the log
  unhealthy (the effect, if any, has happened: a failed acknowledgement never means it did not), and the gateway then
  refuses every authorisation of tier 1 or more, or of tier 0 with declared effects, with the same sentence, before
  anything is asked, until a synced write succeeds again: an un-synced append that succeeds proves nothing (C2-6), so
  while the log is unhealthy each request's own ``requested`` is written synced, and is that write. A tier-0 read with
  no declared effect is allowed and recorded as best it can be. ``write`` never raises.
- **No wait on another writer.** A write waits for the log's locks (its own and the inter-process one, together) at
  most ``LOCK_WAIT`` (0.2 s), never longer, however long another writer holds them (a process stopped part way
  through a write, a hung disk), so Stop and the steps are never held up by another writer (the C2 re-check's N1).
  When the wait runs out the write fails closed: an ``attempted`` does not start its effect (``UNRECORDED``), and any
  event is kept back (at most ``KEPT``) and written, in its order, just before the next event that gets the locks,
  while the log reads unhealthy until a synced write succeeds. Past ``KEPT`` the oldest kept event is dropped and
  counted, and the next event written says how many (``authz.LOST``, the C2 re-check's R2). Kept events are written,
  synced, when the log is closed and when its process ends normally (atexit), within the same wait, so a kept end does
  not go with its process (R3; a kill still loses them, as it would an unsynced line). Stop never writes at all before
  its safety actions are done (``Gateway.stop_now``, then ``Gateway.write_stopped``).
- **Durability.** Only ``attempted`` is fsync'd, and the folder after the file is made and after a rotation's rename
  (C2-8); the other events are appended without one, so a power cut can lose the last of them, never the
  ``attempted`` of an effect that started. Such an action then reads as "attempted", and as "unknown" after the next
  start (below). The fsyncs come after the locks are let go and before ``write`` returns: they make durable what the
  write appended, in the file it went into, whatever another writer appended or renamed since (a rotated file keeps
  its data under its new name), so no writer waits for another's disk. Half a line left by a short write never
  swallows the next event: the next write starts on a line of its own, and the reader takes every whole event out of
  a line that holds a fragment (C2-4).
- **Concurrency.** Every write is one ``os.write`` of whole lines, through O_APPEND, under the log's own lock (its
  threads: a step's worker and the request's thread) and an inter-process lock, ``fcntl.flock`` on
  ``effects.jsonl.lock`` beside the file (mode 600), held across the size check, the rotation and the append (C2-9),
  and only those, so two processes never interleave lines or lose each other's rotation. ``seq`` is given under both
  locks as the line is appended, so it follows the file's order for one log.
- **Ordering.** ``seq`` counts up by one per event of a log (from 1) and ``pid`` and ``run`` name its writer: (pid,
  run, seq) orders one writer's events exactly; ``ts`` (UTC, milliseconds) orders writers. A reader must not rely on
  line order across a rotation (an attempt carried forward appears again, below).
- **Duplicates.** Every event has its own ``event_id`` (a random UUID); a reader collapses a repeated ``event_id``
  (a copied or carried line). A second end of one try (``correlation_id`` and ``attempt``) is never written over: the
  writer only appends, and ``authz.outcomes`` lists it as a conflict; ends of two tries are none (C2-3).
- **Crash recovery.** The first gateway of a log in a process reads its file (``EffectLog.recover_once``: once per
  log, however many gateways share it, the C2 re-check's N5). An ``attempted`` with no end of its try (completed,
  failed, cancelled, or an earlier ``recovered_unknown``) whose writer is gone (its ``pid`` no longer runs the process
  ``run`` names: another start time or boot, or, in this process, a log that was closed) belonged to a process that
  died or was killed while its effect may have been happening: one ``recovered_unknown`` event is appended for it,
  with that action's ids and contract, so its outcome reads "unknown" and the next start does not report it again.
  What was found open is looked at again under both locks, against the lines written since it was read, before
  anything is written, so two starts at once record one dead writer's attempt once (N2); a recovery that could not
  get the locks in time has not run, and the gateway tries again at its next decision (R4). An attempt whose writer
  still runs (the window, while ``voice-os run`` starts) is left alone (C2-9). ``recover`` reports only the events it
  wrote. Nothing is retried or undone. The writer's name has limits, none of which marks a live writer's attempt
  unknown (N8): a writer that died but is not yet reaped (a zombie) still has its start time, so its attempt waits,
  as "attempted", until it is reaped; a writer in another PID namespace or a sandbox names a pid this one cannot read
  as its own, and is taken as gone; every writer is this user's (the files must be), and a user can read their own
  processes.
- **Retention.** When a write would take the file past ``EFFECTS_LIMIT`` (2,000,000 bytes, about 4,000 events) it is
  renamed to ``effects.jsonl.1``, replacing the one before, and a new file begins: at most about 4 MB on disk, the
  newest events kept. The attempts with no end that only the replaced file held start the new one, so a long
  action keeps its ``attempted`` through any number of rotations (C2-14), and that file is synced before the write
  returns, since the one it replaced held their synced copy (the C2 re-check's R1). Recovery reads both files.
- **Redaction.** Every field is a name or an id of its own shape, a number or a member of a closed set
  (``authz.effect_event``; a value of another shape is left out whole, C2-12), and no event holds a digest of the
  arguments (C2-10). The composition roots also pass voice_os.audit.redact, the audit log's secret predicate, applied
  to every value (never to the keys) before an event is written; an event whose closed fields it would change is not
  written (C2-7).
"""

from __future__ import annotations

import atexit
import contextlib
import fcntl
import json
import os
import stat
import threading
import time
import uuid
import weakref
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from voice_os import authz
from voice_os.approvals import GONE, PHRASE, Broker, GuardFile, Request, digest
from voice_os.authz import (
    ALLOWED_SECONDS,
    LOST,
    MAX_USES,
    NEVER,
    OWNERS,
    AuthorisationRequest,
    Decision,
    Grant,
    Refusal,
    Scope,
    Verdict,
    Via,
    conforms,
    effect_event,
    unfinished,
    verdict_for,
)
from voice_os.paths import private_dir, sync_folder

EFFECTS_FILE = "effects.jsonl"
EFFECTS_LIMIT = 2_000_000
# Said when an action is refused because its record cannot be written (the step fails closed with it).
UNRECORDED = "I cannot keep a record of actions right now, so I will not act."
# The longest a write waits for the log's locks, in seconds, its own and the inter-process one together: a writer that
# holds them longer (another process stopped part way through a write, a hung disk) never holds up Stop's records or
# a step for more; the write then fails closed (the C2 re-check's N1).
LOCK_WAIT = 0.2
# How many events a lock that was not free in time keeps back, to be written before the next event that gets it.
KEPT = 256


class EffectLog:
    """Append effect events to ``path``. With no path, durable writes fail (an effect does not start), unless the log
    was made with ``memory()`` for the tests."""

    def __init__(self, path: Path | None, *, limit: int = EFFECTS_LIMIT, sync: Callable[[int], None] = os.fsync,
                 redact: Callable[[Any], Any] | None = None, memory: bool = False) -> None:
        self.path = path
        self.limit = limit
        self.healthy = True
        # The newest events of this process, written or not, for tests and readers in this process.
        self.events: deque[dict[str, object]] = deque(maxlen=1000)
        self._sync = sync
        self._redact = redact
        self._memory = memory
        self._seq = 0
        self._lock = threading.RLock()
        # Who writes: this process, by its boot and start, and this log (crash recovery, C2-9). Open while the log is.
        self.run = _new_run()
        _OPEN_RUNS.add(self.run)
        self._closing = weakref.finalize(self, _OPEN_RUNS.discard, self.run)
        self._lock_file: tuple[Path, int] | None = None
        self._held = 0
        # The events a lock kept out in time (write): their own lock, which nothing holds across a wait or a disk.
        self._kept: deque[dict[str, object]] = deque(maxlen=KEPT)
        self._kept_lock = threading.Lock()
        # How many kept events were dropped past KEPT since the last event written (R2), told by the next one.
        self._dropped = 0
        # Whether a recovery of this log has run in this process (recover_once).
        self._recovered = False
        _LOGS.add(self)

    @classmethod
    def memory(cls, *, redact: Callable[[Any], Any] | None = None) -> EffectLog:
        """A log that keeps its events in memory only and still lets effects run: for the tests, and the parts'
        test-only defaults (an actor, a runtime, a form or a writer built with no gateway or file; tests pin that no
        production composition root relies on them)."""
        return cls(None, redact=redact, memory=True)

    def close(self) -> None:
        """This log writes no more: the events it kept back are written first (``flush``, the C2 re-check's R3), then
        its run is no longer this process's (crash recovery treats its open attempts as a dead writer's), and its lock
        file is closed."""
        self.flush()
        self._closing()
        with self._lock:
            if self._lock_file is not None:
                os.close(self._lock_file[1])
                self._lock_file = None

    @property
    def rotated(self) -> Path | None:
        """Where the file goes when it is full: effects.jsonl.1."""
        return None if self.path is None else self.path.with_name(self.path.name + ".1")

    def write(self, event: dict[str, object], *, durable: bool = False) -> bool:
        """Append ``event`` (its ``seq``, ``pid`` and ``run`` given here) as one line; with ``durable``, fsync'd before
        this returns. Whether it reached the file (in memory: True, but False for a durable write to a log with no
        file not made for tests). Never raises, and never waits for the log's locks longer than LOCK_WAIT (the C2
        re-check's N1): an event they keep out is kept (KEPT at most) and written, in its order, just before the next
        event that gets them, and the log is unhealthy until a synced write succeeds (C2-6), so none is lost unseen."""
        try:
            event = dict(event)
            if self._redact is not None:
                # Values only: a key of the contract is never taken for a secret's name (``authorization`` is one to
                # the audit predicate), and a closed field must still hold a contract value after it (C2-7).
                event = {key: self._redact(value) for key, value in event.items()}
                if not conforms(event):
                    raise ValueError("the redaction changed a field of the contract")
            _event_line(event)
        except Exception:
            self.healthy = False
            return False
        self.events.append(event)
        return self._put(event, durable)

    def flush(self) -> bool:
        """Write the events kept back now, synced, waiting for the locks within LOCK_WAIT: what ``close`` and the
        process's normal end do, so a kept end does not go with its process (the C2 re-check's R3). Whether none is
        left."""
        with self._kept_lock:
            if not self._kept:
                return True
        if self.path is not None and not self.path.parent.is_dir():
            return False  # its folder is gone: there is nothing to write into
        return self._put(None, True)

    def _put(self, event: dict[str, object] | None, durable: bool) -> bool:
        """The events kept back, then ``event`` (None: the kept ones alone), in one append under both locks, waited
        for within LOCK_WAIT; then the syncs. What ``write`` and ``flush`` share."""
        deadline = time.monotonic() + LOCK_WAIT
        if not self._lock.acquire(timeout=LOCK_WAIT):
            # Another thread of this process held the log for the whole wait (itself waiting on another process).
            return self._keep(event)
        try:
            path = self.path
            if path is None:
                for each in self._batch(event)[0]:
                    self._number(each)
                if durable and not self._memory:
                    # No file was given: nothing can hold this record, so its effect must not start (C2-2).
                    self.healthy = False
                    return False
                return True
            try:
                with self._interprocess(path, deadline):
                    appended = self._append_kept(path, event)
            except TimeoutError:
                return self._keep(event)
            except OSError:
                self.healthy = False
                return False
        finally:
            self._lock.release()
        if appended is None:
            return True  # nothing was left to write
        descriptor, new, carried = appended
        # The disk's part, once both locks are let go, so no other writer (Stop's records among them) waits for it: the
        # fsync makes what this write appended durable in the file it went into, whatever another writer appended or
        # renamed since. A rotation that carried open attempts into a new file syncs it too: the file it replaced held
        # their synced copy (the C2 re-check's R1).
        synced = durable or carried
        try:
            if synced:
                self._sync(descriptor)
            if new:
                # A new file, or a rename at rotation, is kept only once its folder is synced (C2-8); a folder sync that
                # fails fails the write (the C2 re-check's N6).
                sync_folder(path.parent)
        except OSError:
            self.healthy = False
            return False
        finally:
            os.close(descriptor)
        if synced:
            # Only a synced write shows the disk keeps records again: an un-synced append can succeed while fsync fails
            # (a writeback error, C2-6).
            self.healthy = True
        return True

    def _keep(self, event: dict[str, object] | None) -> bool:
        """A lock was not free within LOCK_WAIT: ``event`` waits for the next write that gets it (past KEPT the oldest
        kept one is dropped, and counted: the C2 re-check's R2), and the log is unhealthy until a synced write
        succeeds. False: not written."""
        with self._kept_lock:
            if event is not None:
                if len(self._kept) == self._kept.maxlen:
                    self._dropped += 1
                self._kept.append(event)
        self.healthy = False
        return False

    def _batch(self, event: dict[str, object] | None) -> tuple[list[dict[str, object]], list[dict[str, object]], int]:
        """Take the events kept back, then ``event``: (all of them, the kept ones, how many were dropped before them).
        The first carries that count as ``lost`` (authz.LOST)."""
        with self._kept_lock:
            earlier = list(self._kept)
            self._kept.clear()
            lost, self._dropped = self._dropped, 0
        batch = [*earlier, *([] if event is None else [event])]
        if lost and batch:
            batch[0][LOST] = lost
        elif lost:
            with self._kept_lock:
                self._dropped += lost
        return batch, earlier, lost

    def _append_kept(self, path: Path, event: dict[str, object] | None) -> tuple[int, bool, bool] | None:
        """Append the events kept back, then ``event``, in one write, each numbered now; under both locks. None when
        there was nothing to write. A write that fails keeps the earlier ones back still, with the count of the
        dropped ones."""
        batch, earlier, lost = self._batch(event)
        if not batch:
            return None
        try:
            for each in batch:
                self._number(each)
            return self._append(path, b"".join(_event_line(each) for each in batch))
        except OSError:
            batch[0].pop(LOST, None)
            with self._kept_lock:
                room = (self._kept.maxlen or KEPT) - len(self._kept)
                self._dropped += lost + max(0, len(earlier) - room)
                self._kept.extendleft(reversed(earlier))
            raise

    def _number(self, event: dict[str, object]) -> None:
        """Give ``event`` its writer's fields as it is written: the next ``seq`` of this log, ``pid`` and ``run``."""
        self._seq += 1
        event.update(seq=self._seq, pid=os.getpid(), run=self.run)

    def read(self) -> list[dict[str, object]]:
        """Every event in the rotated file, then the file, in their order. A line that is not one whole event (half a
        line left by a short write, with the next event glued to it, C2-4) is searched for every whole event in it."""
        found: list[dict[str, object]] = []
        for path in (self.rotated, self.path):
            if path is None:
                continue
            found.extend(_events_of(path))
        return found

    def recover(self) -> list[dict[str, object]]:
        """At start: one ``recovered_unknown`` for every ``attempted`` the file holds with no end whose writer is gone
        (crash recovery, above). The events written (C2-14). What it found open is looked at again under both locks,
        against the lines written since it read them (both files again after a rotation), before it writes: two starts
        at once record one dead writer's attempt once (the C2 re-check's N2). A start that cannot get the locks within
        LOCK_WAIT records nothing; the next start does."""
        return self._recover()[1]

    def recover_once(self) -> list[dict[str, object]]:
        """``recover``, until one has run for this log in this process; then nothing: one recovery per log, however
        many gateways share it (the listen path makes one for each app it opens, the C2 re-check's N5). One that could
        not get the locks in time has not run, so the next call tries again (the C2 re-check's R4)."""
        if self._recovered:
            return []
        done, written = self._recover()
        if done:
            self._recovered = True
        return written

    @property
    def recovered(self) -> bool:
        """Whether a recovery of this log has run in this process (``recover_once``)."""
        return self._recovered

    def _recover(self) -> tuple[bool, list[dict[str, object]]]:
        """``recover``'s work: (whether it ran, the events it wrote). It has not run when it could not get the
        locks."""
        path = self.path
        if path is None:
            return True, []
        before = _end_of(path)
        # An attempt whose writer still runs is left: its end may yet come (C2-9).
        gone = [attempted for attempted in unfinished(self.read())
                if not writer_alive(attempted.get("pid"), attempted.get("run"))]
        if not gone:
            return True, []
        deadline = time.monotonic() + LOCK_WAIT
        if not self._lock.acquire(timeout=LOCK_WAIT):
            return False, []
        try:
            with self._interprocess(path, deadline):
                since = _written_since(path, before)
                later = self.read() if since is None else since
                ours = {id(attempted) for attempted in gone}
                written = []
                for attempted in unfinished([*gone, *later]):
                    event = recovered(attempted) if id(attempted) in ours else None
                    if event is not None and self.write(event):
                        written.append(event)
                return True, written
        except OSError:
            return False, []  # the lock was not free in time, or could not be taken
        finally:
            self._lock.release()

    @contextmanager
    def _interprocess(self, path: Path, deadline: float) -> Iterator[None]:
        """The lock every writer of ``path`` holds across a size check, a rotation and an append (C2-9): an exclusive
        ``flock`` on ``<path>.lock`` (mode 600, never through a link), waited for until ``deadline`` and no longer
        (TimeoutError, the C2 re-check's N1). Re-entrant within this log; its caller holds the log's own lock."""
        if self._held == 0:
            self._take(path.with_name(path.name + ".lock"), deadline)
        self._held += 1
        try:
            yield
        finally:
            self._held -= 1
            if self._held == 0 and self._lock_file is not None:
                fcntl.flock(self._lock_file[1], fcntl.LOCK_UN)

    def _take(self, lock_path: Path, deadline: float) -> None:
        """``flock`` ``lock_path`` for this log, trying without blocking until ``deadline`` (a blocking ``flock`` takes
        no time limit): every 0.1 ms at first, never less often than every 2 ms, since a waiter that sleeps longer lets
        a busy writer take the lock again and again. Its descriptor is kept between writes, and holds the lock only
        while it is the file at the path: one removed or replaced since it was opened locks nothing another writer
        opening the path locks, so it is opened again (the C2 re-check's N7)."""
        pause = 0.0001
        for _try in range(1000):  # bounded even if the clock stands still
            descriptor = self._lock_descriptor(lock_path)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                time.sleep(min(pause, left))
                pause = min(pause * 1.25, 0.002)
                continue
            if _same_file(descriptor, lock_path):
                return
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            self._lock_file = None
            os.close(descriptor)
            if time.monotonic() >= deadline:
                break
        raise TimeoutError("another writer holds the effect log's lock")

    def _lock_descriptor(self, lock_path: Path) -> int:
        """The open lock file at ``lock_path``: kept from an earlier write, or opened (mode 600, never through a link,
        only a regular file of this user, C2-11)."""
        if self._lock_file is not None and self._lock_file[0] == lock_path:
            return self._lock_file[1]
        if self._lock_file is not None:
            os.close(self._lock_file[1])
            self._lock_file = None
        private_dir(lock_path.parent)
        descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o600)
        try:
            _own_regular(descriptor)
        except OSError:
            os.close(descriptor)
            raise
        self._lock_file = (lock_path, descriptor)
        return descriptor

    def _append(self, path: Path, line: bytes) -> tuple[int, bool, bool]:
        """Append ``line`` (rotating first when it would take the file past the limit), under both locks: the descriptor
        it went through, left open for the syncs after the locks; whether the file is new (its folder is synced); and
        whether the rotation carried open attempts into it (it is synced too, R1)."""
        private_dir(path.parent)
        try:
            size = os.lstat(path).st_size
            new = False
        except FileNotFoundError:
            size, new = 0, True
        carried = False
        if size and size + len(line) > self.limit and self.rotated is not None:
            # The attempts with no end that only the file this rotation overwrites holds start the new file (the same
            # events, read once): a long action keeps its attempted however many rotations it outlasts (C2-14).
            older, newer = _events_of(self.rotated), _events_of(path)
            kept_there = {id(event) for event in older}
            open_there = [event for event in unfinished([*older, *newer]) if id(event) in kept_there]
            line = b"".join(_event_line(event) for event in open_there) + line
            os.replace(path, self.rotated)
            new, carried = True, bool(open_there)
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                             0o600)
        try:
            _own_regular(descriptor)
            # A file that does not end in a newline holds half a line (a short write before, C2-4): this line starts
            # on a line of its own, so the half line can never swallow it.
            end = os.fstat(descriptor).st_size
            if end and os.pread(descriptor, 1, end - 1) != b"\n":
                line = b"\n" + line
            # One write of the whole line: with O_APPEND it lands after every line before it, never inside one.
            written = os.write(descriptor, line)
            if written != len(line):
                with contextlib.suppress(OSError):
                    os.write(descriptor, b"\n")  # end the half line, as best it can be
                raise OSError("short write to the effect log")
        except BaseException:
            os.close(descriptor)
            raise
        return descriptor, new, carried


def _event_line(event: Mapping[str, object]) -> bytes:
    return (json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii")


def _events_of(path: Path | None) -> list[dict[str, object]]:
    """Every event of the file at ``path`` (none when it is missing, or not a regular file of ours)."""
    text = _read_regular(path) if path is not None else None
    return [event for line in (text or "").splitlines() for event in _events_in(line)]


def _read_regular(path: Path) -> str | None:
    """The text of ``path`` when it is a regular file this user owns; never through a link, and never waiting on a FIFO
    or a device put in its place (C2-11). None otherwise."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode) or status.st_uid != os.getuid():
            return None
        chunks = []
        while chunk := os.read(descriptor, 1 << 16):
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8", errors="replace")
    except OSError:
        return None
    finally:
        os.close(descriptor)


def _same_file(descriptor: int, path: Path) -> bool:
    """Whether ``descriptor`` is the file at ``path`` now (its device and inode), never through a link."""
    try:
        held, named = os.fstat(descriptor), os.lstat(path)
    except OSError:
        return False
    return (held.st_dev, held.st_ino) == (named.st_dev, named.st_ino)


def _end_of(path: Path) -> tuple[int, int] | None:
    """Which file ``path`` is and how long: (its inode, its size); None when it is missing or not a regular file."""
    try:
        status = os.lstat(path)
    except OSError:
        return None
    return (status.st_ino, status.st_size) if stat.S_ISREG(status.st_mode) else None


def _written_since(path: Path, before: tuple[int, int] | None) -> list[dict[str, object]] | None:
    """The events of the lines written to ``path`` since it was ``before`` (_end_of), read from the start of the line
    that end fell in; None when it was no file then, or is another file now (a rotation since), or cannot be read."""
    if before is None:
        return None
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        status = os.fstat(descriptor)
        inode, size = before
        if (not stat.S_ISREG(status.st_mode) or status.st_uid != os.getuid() or status.st_ino != inode
                or status.st_size < size):
            return None
        back = max(0, size - 65536)
        os.lseek(descriptor, back, os.SEEK_SET)
        chunks = []
        while chunk := os.read(descriptor, 1 << 16):
            chunks.append(chunk)
    except OSError:
        return None
    finally:
        os.close(descriptor)
    data = b"".join(chunks)
    text = data[data.rfind(b"\n", 0, size - back) + 1:].decode("utf-8", errors="replace")
    return [event for line in text.splitlines() for event in _events_in(line)]


def _own_regular(descriptor: int) -> None:
    """Refuse to write into anything but a regular file this user owns; one made wider than 600 is made 600 (C2-11)."""
    status = os.fstat(descriptor)
    if not stat.S_ISREG(status.st_mode) or status.st_uid != os.getuid():
        raise OSError("the effect log is not a regular file of this user")
    if status.st_mode & 0o077:
        os.fchmod(descriptor, 0o600)


def _events_in(line: str) -> list[dict[str, object]]:
    """The events in one line of the file: the line itself when it is one, else every whole JSON object found in it
    from one of its braces (a reader resynchronises after half a line, C2-4)."""
    try:
        event = json.loads(line)
    except ValueError:
        event = None
    if isinstance(event, dict):
        return [event]
    decoder = json.JSONDecoder()
    found: list[dict[str, object]] = []
    start = line.find("{")
    while start != -1:
        try:
            item, end = decoder.raw_decode(line, start)
        except ValueError:
            start = line.find("{", start + 1)
            continue
        if isinstance(item, dict) and "event" in item:
            found.append(item)
        start = line.find("{", end)
    return found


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
_CARRIED = ("correlation_id", "attempt", "task_id", "step_id", "action_id", "owner", "capability", "tier", "effects",
            "category", "reversible", "rollback", "verdict", "approval", "grant_id")


def now() -> str:
    """The time an event is written: UTC, milliseconds."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# The runs of the logs open in this process (EffectLog.run): an attempt of one of them is not a dead writer's.
_OPEN_RUNS: set[str] = set()
# The logs of this process, so the events one kept back are written when the process ends (the C2 re-check's R3).
_LOGS: weakref.WeakSet[EffectLog] = weakref.WeakSet()


@atexit.register
def _flush_at_exit() -> None:
    """At the process's normal end (a kill skips it): each log's kept events, each within LOCK_WAIT. With several logs
    of one file, each writes its own in their order, log after log, so events of two can stand out of time order;
    each carries ``ts`` and its writer's (pid, run, seq), which order them (GATE-3 step 0)."""
    for log in list(_LOGS):
        log.flush()


def _boot() -> str:
    """This boot's id (Linux), short; "" when it cannot be read."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip().replace("-", "")[:12]
    except OSError:
        return ""


def _started(pid: int) -> str:
    """When process ``pid`` started, in clock ticks since boot (proc_pid_stat(5), field 22); "" when it is gone."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii", errors="replace")
    except OSError:
        return ""
    fields = stat[stat.rfind(")") + 2:].split()
    return fields[19] if len(fields) > 19 else ""


def _new_run() -> str:
    """A writer's name: this boot, this process's start, and a nonce of the log."""
    return f"{_boot()}-{_started(os.getpid())}-{uuid.uuid4().hex[:8]}"


def writer_alive(pid: object, run: object) -> bool:
    """Whether the writer of an event (its ``pid`` and ``run``) still runs: this process with that log open, or
    another process with that pid that started at that time in this boot. An event with no run (schema 1), or whose
    process cannot be read, is a gone writer's. Its limits (the C2 re-check's N8): a zombie (dead, not yet reaped)
    still runs by this test, so its attempt waits until it is reaped; a writer in another PID namespace or a sandbox
    names a pid this process cannot read as its own, and is taken as gone. Neither happens to a writer of this user's
    state folder here."""
    if type(pid) is not int or not isinstance(run, str) or run.count("-") < 2:
        return False
    boot, start, _nonce = run.split("-", 2)
    if boot != _boot() or not start:
        return False
    if pid == os.getpid():
        return run in _OPEN_RUNS
    return _started(pid) == start



# ------------------------------------------------------------------------------------------------- the effect guard
#
# RFC-01 §4.6 (GATE-3: A8, then A9): the grant a running effect holds, in a context variable that Gateway.executing
# sets, with the effect kinds it may use (never more than the grant declares) and a check that it is still live.
# ``require`` is the first statement of every effect primitive (``PRIMITIVES``; tests/test_effect_guard.py pins both).
# MODE says what it does when no live grant, or none for that kind, is held: "off" nothing, "observe" tell the
# observer and go on (A8, the measurement), "enforce" raise Unauthorised (A9, BC-6). Live means: the block of
# Gateway.executing that set it has not ended (a context copied into a thread keeps nothing after it), no Stop came
# since it began, and its scope was not revoked (RFC-01 §4.5: a worker "keeps running only until its next effect").
# What a process lets it do is capped by LIMIT, the person's setting, "off" unless config/agent.txt says otherwise.
# Rollback: the line `effect_guard off` in config/agent.txt (or none), then a restart. In the code: every MODES entry
# "off" (MODE alone does nothing: it covers only a kind MODES does not name); LIMIT's "off" below is only its value
# until ``limit`` sets it from that line at start, so editing it is no rollback either.

GuardMode = Literal["off", "observe", "enforce"]
# What ``require`` does for a kind the table below does not name (none today).
MODE: GuardMode = "enforce"
# A9 (RFC-01 BC-6, BC-7; Ahmad's D3), after the observe-mode compatibility gate of GATE-3's step 2: each kind's own
# mode, pinned by literal in tests/test_effect_enforce.py. Whatever it says, a process does no more than its LIMIT, the
# person's setting ("off" as shipped). Rollback, one line: a kind's mode back to "observe" (measured, never refused).
MODES: Mapping[str, GuardMode] = MappingProxyType({
    "keys": "enforce", "pointer": "enforce", "type": "enforce", "clipboard": "enforce", "spawn": "enforce",
    "signal": "enforce", "file_write": "enforce", "cloud_send": "enforce", "network": "enforce", "memory": "enforce",
    "schedule": "enforce",
})
# The most a process lets the guard do, whatever MODE or a kind's own mode says: "off" until its composition root
# reads the person's setting (config/agent.txt "effect_guard off|observe|enforce", voice_os.report.guard_setting; a
# missing or unreadable one reads "off") and passes it to ``limit``. So the running Voice OS neither observes nor
# refuses until the person says so, after enforcement is certified; the tests raise it to the code's own table
# (tests/conftest.py). Pinned by literal in tests/test_effect_guard.py.
LIMIT: GuardMode = "off"
_ORDER = {"off": 0, "observe": 1, "enforce": 2}
# How many Stops this process has seen, on any gateway (``stops``; Gateway.stop_now counts each, in memory).
_stops_seen = 0
# Effects that need no grant, by the primitive's "module.function" (reviewed like OWNER_TIERS, RFC-01 I-A5, and pinned
# by literal in tests/test_effect_guard.py): Stop's own key release, which runs after Stop removed every grant. Stop's
# other actions (its signals to the helpers and jobs Voice OS started) go through no primitive at all (``INTERNAL``).
EXEMPT: frozenset[str] = frozenset({"desktop.Desktop.release_modifiers"})
# Every effect primitive, "module.function" -> the kinds it requires, in order (Ahmad's D1 list: RFC-01 §4.6 and the
# sink reconciliation's §3). Each calls ``require`` once for each kind, with its own name, as its first statements;
# nothing else calls it (tests/test_effect_guard.py).
_POINTER = ("glide", "click", "point", "click_word", "press_button", "wheel", "scroll", "move", "resize", "activate",
            "maximize", "unmaximize", "minimize", "close_window")
PRIMITIVES: Mapping[str, tuple[str, ...]] = MappingProxyType({
    # keys
    "desktop.Desktop.key": ("keys",), "desktop.Desktop.key_repeat": ("keys",),
    "desktop.Desktop.release_modifiers": ("keys",), "a11y.activate_action": ("keys",),
    # pointer and windows
    **{f"desktop.Desktop.{name}": ("pointer",) for name in _POINTER},
    "a11y.press_action": ("pointer",), "a11y.grab_focus": ("pointer",),
    # typing
    "desktop.Desktop.type_text": ("type",), "desktop.Desktop.paste_text": ("type",), "desktop.Desktop.paste": ("type",),
    "a11y.set_text_contents": ("type",),
    # the clipboard
    "desktop.Desktop.set_clipboard_text": ("clipboard",), "desktop.Desktop.restore_clipboard": ("clipboard",),
    # processes: the programs opened for the person (untracked by design), the helpers that run long
    "sites._spawn": ("spawn",), "apps._default_spawn": ("spawn",), "folders._spawn": ("spawn",),
    "projects._spawn_code": ("spawn",), "projectreport._spawn": ("spawn",), "console.cli.open_in_browser": ("spawn",),
    "agents._spawn": ("spawn",), "lifecycle.start_power": ("spawn",),
    "extension.ExtensionInstaller._open": ("spawn",), "media.run_tool": ("spawn",), "devtools.execute_tests": ("spawn",),
    "commands._start": ("spawn",),
    # a coding agent: a process that sends the repository to its provider
    "agentjobs.Board.start": ("spawn", "cloud_send"),
    # signals to the person's programs and to the jobs a capability cancels
    "procctl.send_signal": ("signal",), "agentjobs.Board.cancel": ("signal",),
    # the person's files and settings
    "filejournal.move_noreplace": ("file_write",), "filejournal._make_folder": ("file_write",),
    "filejournal._remove_folder": ("file_write",), "patches._save_private": ("file_write",),
    "patchfiles.replace": ("file_write",), "patchfiles.create": ("file_write",), "patchfiles.remove": ("file_write",),
    "makefiles._write_new": ("file_write",), "makefiles._new_folder": ("file_write",),
    "report.run_save_report": ("file_write",), "projectreport.save_new": ("file_write",),
    "nav.jsonsettings.replace": ("file_write",), "nav.desktopconf.write": ("file_write",),
    # model requests: every provider attempt and retry, the Claude SDK's
    "llm.CloudModel._ask_model": ("cloud_send",), "llm.CloudModel._ask_prompt": ("cloud_send",),
    "assistant.Assistant.ask": ("cloud_send",), "assistant._create": ("cloud_send",),
    # the network
    "amo.search": ("network",), "webresults.fetch_text": ("network",), "commands._start_fetch": ("network",),
    # the person's schedules
    "schedules.Scheduler.add": ("schedule",), "schedules.Scheduler.cancel": ("schedule",),
    # what Voice OS keeps about the person, forgotten on the person's word
    "contextstore.ContextStore.forget": ("memory",), "contextstore.ContextStore.forget_summary": ("memory",),
    "contextstore.ContextStore.forget_all": ("memory",), "contextstore.ContextStore.forget_scope": ("memory",),
})
# Voice OS's own effects, which ask no grant (class C of the sink inventory, GATE-3's brief §1), by entry, each with
# why. None of them passes through a primitive a capability uses; tests/test_effect_guard.py pins each entry's callers,
# so the exemption cannot spread. The test session's audit hook (tests/guard_recorder.py) reads an effect under one of
# these as internal.
INTERNAL: Mapping[str, str] = MappingProxyType({
    "cancel.CancelToken.cancel": "Stop and a step's time limit: SIGTERM to the helpers Voice OS started for the task",
    "cancel.CancelToken.track": "a helper started after Stop is signalled at once, as cancel would have",
    "cancel._kill": "SIGKILL after the grace time to a helper cancel signalled, from its timer",
    "cancel.end_group": "a helper past its own time limit is ended: one Voice OS started and waits for",
    "agentjobs.stop_all": "Stop and Quit: the coding-agent jobs Voice OS started are ended",
    "agentjobs.Board._watch": "a job past its own time limit, or whose record failed, is ended by its watcher",
    "agentjobs.Board._watch_adopted": "a job adopted after a restart, past its time limit, is ended by its watcher",
    "agentjobs.Board._finish": "a job that ended is settled: what is left of its group is ended",
    "agentjobs.Board._end_group": "the second half of an end already decided (Board.cancel's guarded signal, Stop's "
                                  "or a time limit's): SIGKILL after the grace time, from its own thread",
    "console.cli.open_own": "the person's typed `voice-os console`: Voice OS's own console page in the browser",
    "lifecycle.raise_window": "a second start of the window brings Voice OS's own running window forward (xdotool "
                              "windowactivate of the window titled Layla), before any capability exists",
    "extension.ExtensionInstaller._stop_ours": "the Firefox the installer itself started is ended",
    "speech": "Voice OS's own voice: the speech engine and the player it starts and ends",
    "listen": "the microphone recorder Voice OS starts and ends while the person holds the key",
    "screen": "screen capture and OCR into Voice OS's own temporary files: it reads the screen",
})
# Approved actions that go on by themselves after their run returns, each later effect under its own grant again
# (``Gateway.continues`` and ``continuing``): a pipeline's later steps, each a coding agent's job, which the person
# approved with the pipeline. Reviewed like OWNER_TIERS (RFC-01 I-A5); pinned by literal in tests/test_effect_guard.py.
CONTINUED: frozenset[str] = frozenset({"start_agent_pipeline"})
# Told of every effect without a live grant of its kind, as an observation (``observation``): the guard's own file next
# to the process's approvals trail (``observe_into``: ``unauthorised_effect`` lines in state/effect_guard.jsonl, BC-4),
# which its gateway gives as it is made. Its own file, with its own size limit and one old copy, so the approvals
# history keeps its retention; written with one try of its lock, never a wait (the GATE-3 review's conditions 2, 3).
observer: Callable[[dict[str, str]], None] | None = None
OBSERVED = "effect_guard.jsonl"
# The test session's recorder (tests/guard_recorder.py, on only when VOICE_OS_GUARD_RECORD names its file): told of
# every guarded call, granted or not. Nothing in src sets it (tests/test_effect_guard.py).
witness: Callable[[dict[str, str]], None] | None = None
# Said when an effect's permission ended while it ran (enforce mode only, A9): part of it may have been done (BC-12).
PART_WAY = ("That stopped part way because its permission ended, so some of it may have been done. Check it before "
            "you ask again.")


@dataclass(frozen=True, eq=False)
class Continuation:
    """A continued action's token (Gateway.continues): valid only by identity, in the table of the gateway that made it,
    as a grant is."""

    grant_id: str


@dataclass
class _Continued:
    """The gateway's own record of a continuation: its token, the grant, its kinds, the uses and time left, the Stop
    count when it was made, and the tries its action has made."""

    token: Continuation
    grant: Grant
    kinds: frozenset[str]
    uses: int
    expires_at: float
    stops: int
    attempts: int


@dataclass(frozen=True)
class _Held:
    """What the context holds while an effect runs: its grant, the kinds it may use, and whether it is still live."""

    grant: Grant
    kinds: frozenset[str]
    live: Callable[[], bool]
    # Whether Stop came since its block began (then its next effect is refused as Stop: Stopped).
    stopped: Callable[[], bool] = lambda: False


_CURRENT: ContextVar[_Held | None] = ContextVar("voice_os_grant", default=None)


class Refused(RuntimeError):
    """An effect the gateway did not let start. ``evidence``: what the step's audit record says. ``part_way``: True
    when it was raised inside the effect (the guard refused a later effect of a run that had started), so part of
    it may have been done; Gateway.executing sets it."""

    evidence = "refused"
    part_way = False


class Unauthorised(Refused):
    """No live grant covers the effect: never issued here, used up, expired or revoked."""

    evidence = "no live grant"


class Unrecorded(Refused):
    """The effect's ``attempted`` event could not be written, so it does not start (C2)."""

    evidence = "effect log unavailable"

    def __init__(self) -> None:
        super().__init__(UNRECORDED)


class Stopped(Refused):
    """Stop came before the effect started (its grant was removed by Stop, or Stop came while ``attempted`` was being
    written), so it did not run. Its caller says what it says for Stop."""

    evidence = "stopped"

    def __init__(self) -> None:
        super().__init__("Stopped.")


def stops() -> int:
    """How many Stops this process has seen, on any gateway. What was offered to the person outside a gateway's own
    records (a choice between add-on listings, voice_os.installcap) keeps the number it was made at and is not answered
    once it has moved: nothing that began before Stop goes on after it (RFC-01 §4.5; R12 of the review of 2026-11-25).
    A decision, a grant and a continuation are bound to their gateway's own count; this one is the process's, for a
    holder that has no gateway (a process has one gateway, I-A4)."""
    return _stops_seen


def current() -> tuple[Grant, frozenset[str]] | None:
    """The live grant the running effect holds, with the effect kinds it permits; None outside Gateway.executing,
    after Stop, after its scope was revoked, and in a context copied from one whose block has ended."""
    held = _CURRENT.get()
    return (held.grant, held.kinds) if held is not None and held.live() else None


def observation(kind: str, where: str, held: _Held | None, decision: str, mode: str) -> dict[str, str]:
    """One observation of an effect primitive (Ahmad's D1): the site (``where``), the operation (``kind``), the guard's
    decision ("granted"; else "no_grant", "not_live" or "kind", the grant held does not permit it), the calling
    capability (``owner``, ``capability``), its declared effects, the authorisation context (``grant_id``, the
    decision's ``correlation_id``, the ``approval``, the gateway's ``verdict``), the execution ``target`` and a
    timestamp. Names, kinds and ids only: never an argument's value, typed text, file contents or prompt text."""
    grant = held.grant if held is not None else None
    verdict = getattr(grant, "verdict", None)
    return {
        "event": "effect" if decision == "granted" else "unauthorised_effect", "ts": now(), "where": where,
        "kind": kind, "decision": decision, "mode": mode,
        "owner": grant.owner if grant is not None else "",
        "capability": grant.scope.capability if grant is not None else "",
        "effects": ",".join(sorted(held.kinds)) if held is not None else "",
        "grant_id": grant.grant_id if grant is not None else "",
        "correlation_id": grant.decision_id if grant is not None else "",
        "approval": grant.approval if grant is not None else "",
        "verdict": str(getattr(verdict, "value", verdict or "")),
        "target": grant.scope.target if grant is not None else "",
    }


def require(kind: str, where: str) -> None:
    """An effect primitive's check (``where``: "module.function", never an argument's value): it goes on under a live
    grant that permits ``kind``; otherwise the observer is told (``observation``) and, in enforce mode, Unauthorised is
    raised before the effect (Stopped, when Stop ended the grant while its action ran).

    Nothing but enforce mode's refusal can come out of it (the GATE-3 review's condition 5): a liveness check that
    cannot answer reads not live, and building the observation, the test witness and the observer are each contained,
    so in observe mode no failure of the guard's own can fail, or hold up, an effect."""
    wanted = MODES.get(kind, MODE)
    mode = wanted if _ORDER[wanted] <= _ORDER[LIMIT] else LIMIT
    if mode == "off" or where in EXEMPT:
        return
    held = _CURRENT.get()
    try:
        live = held is not None and held.live()
    except Exception:
        live = False  # a check that cannot answer lets nothing count as granted (enforce refuses; observe goes on)
    granted = live and held is not None and kind in held.kinds
    seen = witness
    if granted and seen is None:
        return
    decision = "granted" if granted else "no_grant" if held is None else "not_live" if not live else "kind"
    try:
        record: dict[str, str] | None = observation(kind, where, held, decision, mode)
    except Exception:
        record = None
    if seen is not None and record is not None:
        with contextlib.suppress(Exception):
            seen(record)
    if granted:
        return
    told = observer
    if told is not None and record is not None:
        with contextlib.suppress(Exception):
            told(record)
    if mode == "enforce":
        try:
            stop = held is not None and not live and held.stopped()
        except Exception:
            stop = False
        if stop:
            raise Stopped()  # Stop ended the grant while its action ran: said and recorded as Stop
        raise Unauthorised(f"{where}: {kind} without a live grant")


def limit(mode: str) -> None:
    """The most this process lets the guard do (``LIMIT``), as its composition root read it from the person's
    setting; anything but "observe" or "enforce" is "off"."""
    global LIMIT
    LIMIT = "observe" if mode == "observe" else "enforce" if mode == "enforce" else "off"


def observe_into(broker: Broker) -> None:
    """Make the guard's own file next to ``broker``'s trail (``OBSERVED``: state/effect_guard.jsonl beside
    state/approvals.jsonl) the process's record of effects without a live grant (``observer``, BC-4's
    ``unauthorised_effect``), while ``broker`` lives (held weakly). Its own writer (approvals.GuardFile: mode 600, never
    through a link, one old copy past its size limit) takes the file's lock with one try and never waits: a line it
    cannot write now is kept for the next one, at most TRAIL_KEPT (the GATE-3 review's conditions 2 and 3). A broker
    with no trail keeps none. The gateway does this as it is made: one per process (I-A4), so in a process with several
    (the tests') the newest one's file is told."""
    global observer
    try:
        held = weakref.ref(broker)
    except TypeError:
        return  # a stand-in that cannot be held weakly (a test's) keeps no record of these
    trail = getattr(broker, "trail", None)
    written = GuardFile(Path(trail).with_name(OBSERVED)) if trail is not None else None

    def told(record: dict[str, str]) -> None:
        if written is not None and held() is not None:
            written.write(record)

    observer = told


# ----------------------------------------------------------------------------------------------------- the gateway

ASKS = frozenset({Verdict.ASK, Verdict.ASK_NAMED})
# A grant lives this long past the time its caller says the action may take (``lifetime``), so it cannot be kept and
# spent later (RFC-01 §4.2: "auto grants live for the step's timeout + the worker's grace").
GRACE = 30.0


@dataclass
class _Live:
    """The gateway's own record of a live grant (the auth review's L8): its expiry, tier and effects are read from
    here, never from the token its holder keeps, so changing the token's fields changes nothing."""

    grant: Grant
    uses: int
    expires_at: float
    tier: int
    effects: frozenset[str]
    attempts: int = 0
    # The question its words granted it (its request id; "" for any other grant): the gateway's own copy, so a lease
    # opened from it is found by its block's end however many grants came since (the auth re-check's N-4).
    approval: str = ""
    # Its request said how long the action takes (a lifetime; a continuation's own seconds), so its expiry also bounds
    # its block (``executing``'s live). One that said nothing is bounded there by Stop, a revocation, its block's end
    # and its caller's token, and its expiry refuses it only before its block begins (C1 of the review of 2026-11-27).
    timed: bool = True


class Gateway:
    """The one place permission is decided and held (RFC-01 §4.3). Callers pass a request (``authorise``) and, when
    the decision asks, the person's words (``confirm``); they act only inside ``executing``, with the grant they were
    given. The spoken lines stay with the callers: the gateway returns decisions, never words.

    ``broker``: the store of the question that waits (voice_os.approvals.Broker), which the window and hands-free read
    (``waiting``, ``current``). ``registry_tier``: a registered capability's base tier, None for a name the registry
    does not have, given where the gateway is made, so this module does not import the registry. ``redact``: the audit
    log's secret predicate (voice_os.audit.redact), given the same way, for a default effect log. ``effects``: the effect
    log the composition root gives (state/effects.jsonl; with none, no effect can start); when it has a file, the
    gateway records the actions a crash left unknown as it starts (``EffectLog.recover``). ``consent_policy``: the
    person's configured consent for a model request (voice_os.consent.decide), given the same way; the gateway computes
    each request's consent with it (``consent``) and accepts no other (with none, no model request is authorised)."""

    def __init__(self, broker: Broker, *, registry_tier: Callable[[str], int | None] | None = None,
                 effects: EffectLog | None = None, redact: Callable[[Any], Any] | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 consent_policy: Callable[..., authz.Consent] | None = None) -> None:
        self.broker = broker
        # A registered capability's base tier; a gateway made with none (the tests') knows no capability until the
        # runtime it is given to sets its own (``registry_given``, voice_os.runtime).
        self.registry_tier: Callable[[str], int | None] = registry_tier or (lambda _name: None)
        self.registry_given = registry_tier is not None
        # The effect log the composition root gives; none given: a log with no file, which lets no effect start.
        self.effects = effects if effects is not None else EffectLog(None, redact=redact)
        self.clock = clock
        self._lock = threading.RLock()
        self._live: dict[str, _Live] = {}
        self._spent: deque[Grant] = deque(maxlen=256)
        # How many times Stop has come (RFC-01 §4.5): an authorisation, a confirm or an effect that began before the
        # last Stop issues nothing and starts nothing; and the grants Stop removed, so they are refused as stopped.
        self._stops = 0
        self._stopped_grants: deque[Grant] = deque(maxlen=256)
        # The grants revoke removed (refused as revoked, the auth review's L1), the decisions already asked (a
        # deferred decision is asked once, L7), and the grants whose run completed, which alone ``verified`` takes
        # (L8).
        self._revoked_grants: deque[Grant] = deque(maxlen=256)
        self._asked_once: deque[str] = deque(maxlen=256)
        self._ran: dict[str, Grant] = {}
        # The try each completed run was (C2-3), for its verify's event.
        self._attempt_ran: dict[str, int] = {}
        self._revoked: set[tuple[str | None, str | None]] = set()
        # The decision behind each question that waits, by its request id (for confirm's and reject's events).
        self._asked: dict[str, Decision] = {}
        # Stop's first part runs on this thread now (stop_now), and what its second part writes (write_stopped): the
        # ends of the questions it dropped, and the approvals-trail lines of that drop.
        self._stopping = threading.local()
        self._unsettled: list[tuple[Request, Decision, str]] = []
        self._trail: list[dict[str, Any]] = []
        # Actions that completed and declare a rollback: correlation id -> (owner, capability, its rollback), newest
        # last, for an undo that names one (rolled_back, the C2 review's C2-1; the owner since fix round 1's M-2).
        self._completed: dict[str, tuple[str, str, str]] = {}
        # The broker's request behind each spoken grant, newest last: a lease is opened from the lease question's own
        # granted request (open_lease).
        self._granted: dict[str, Request] = {}
        # The tasks whose model requests a consent authorised since the last Stop, and those a Stop ended: a stopped
        # task's later request is refused (GATE-2 step 4: the autopilot's next round after Stop).
        self._consented_tasks: set[str] = set()
        self._stopped_tasks: deque[str] = deque(maxlen=256)
        # The approved actions an undo's grant was derived from and spent, its draft begun to change (each once,
        # GATE-2's E7), and those an undo's grant holds now, not yet spent: target -> that grant's id (fix round 1).
        self._derived_from: deque[str] = deque(maxlen=256)
        self._deriving: dict[str, Grant | None] = {}
        # The consent policy the composition root gave, and the consents it made here that no request has used yet:
        # a request's consent is accepted only when it is one of these, by identity, and only once (the consent
        # review's M-1: a Consent made, copied or renamed anywhere else is refused, in every mode).
        self._consent_policy = consent_policy
        # Each consent with the owner and capability it was made for (the consent re-check's N-6).
        self._consents: deque[tuple[authz.Consent, str, str]] = deque(maxlen=64)
        # The model that answered each consented send while its block runs, by grant id (``answered``).
        self._answered: dict[str, str] = {}
        # The continuations of approved actions that go on by themselves (continues), by the id of their token.
        self._continued: dict[int, _Continued] = {}
        observe_into(broker)  # the guard's record of an effect without a live grant goes to this trail (BC-4)
        self.effects.recover_once()

    # -- reading what waits (the window, hands-free, the actor)

    @property
    def current(self) -> Request | None:
        return self.broker.current

    def waiting(self, owner: str | None = None) -> Request | None:
        return self.broker.waiting(owner)

    def heard(self, request: Request | None) -> bool:
        return self.broker.heard(request)

    # -- deciding

    def authorise(self, request: AuthorisationRequest) -> Decision:
        """RFC-01 §4.3's order: an unknown tier, owner or capability, an owner pair the table does not list (or a code
        tier below it), a time limit not in ALLOWED_SECONDS, a revoked scope, then the gate (verdict_for); and refused
        while the effect log cannot be written (C2). An allow gets an auto grant; a decision that asks is asked now
        (``request.ask_now``) or by ``ask`` once its caller has prepared what the question covers. An exception inside
        is a block ("error"). Every decision is recorded: ``requested``, then ``authorized`` or ``denied``."""
        decision_id = uuid.uuid4().hex[:16]
        stops = self._stops
        if self._unsettled or self._trail:
            self.write_stopped()  # a Stop whose caller raised between its two parts: its records come first
        if not self.effects.recovered:
            self.effects.recover_once()  # the start's recovery could not get the log's locks: tried again (R4)
        try:
            request = _contracted(request)
            # While the log is unhealthy, the request's own record is written synced: only that can show it healthy
            # again (C2-6), so a question is not asked on a disk that cannot keep its answer.
            self._write("requested", request, decision_id, tier=request.tier, verdict=_verdict_of(request),
                        durable=not self.effects.healthy)
            decision = replace(self._decide(request, decision_id, stops), generation=stops)
        except Exception:
            decision = Decision(Verdict.BLOCK, NEVER, "error", decision_id, asked=request, generation=stops)
        if decision.grant is None and decision.request is None and decision.verdict not in ASKS:
            try:
                self._refused(request, decision)
            except Exception:
                self.effects.healthy = False
        return decision

    def ask(self, decision: Decision, *, arguments: Mapping[str, Any], summary: str,
            on_drop: Callable[[], None] | None = None, project: str = "") -> Decision:
        """For a decision that asks and was not asked yet (``ask_now`` False): a lease that covers it (a runtime step,
        not a schedule's), else the question, bound to ``arguments`` (RFC-01 §4.3 steps 8 and 9). Anything else is
        returned as it is."""
        asked = decision.asked
        if decision.verdict not in ASKS or asked is None or decision.request is not None or decision.grant is not None:
            return decision
        request = replace(asked, arguments=arguments, summary=summary, on_drop=on_drop, project=project)
        with self._lock:
            again = decision.decision_id in self._asked_once
            self._asked_once.append(decision.decision_id)
        if again or decision.generation != self._stops:
            # Asked once only (two questions, or two lease uses, for one decision), and never after a Stop that came
            # since it was decided (the auth review's L7).
            later = replace(decision, verdict=Verdict.BLOCK, reason="used" if again else "stopped", asked=request)
            self._refused(request, later)
            return later
        try:
            later = self._ask(request, decision, decision.generation)
        except Exception:
            later = replace(decision, verdict=Verdict.BLOCK, reason="error", asked=request)
        if later.grant is None and later.request is None:
            self._refused(request, later)
        return later

    def confirm(self, waiting: Decision | Request | None, phrase: str, arguments_now: Mapping[str, Any],
                tier_now: int | None, capability_now: str) -> Grant | Refusal:
        """The person's words for the question that waits: Broker.grant with what the caller prepared again now, the
        arguments, the tier and the capability (RFC-01 §4.3); its refusal unchanged, or "revoked" or "stopped"; on
        success a spoken grant. A question the gateway did not ask is gone (deny by default). A tier the caller could
        not compute (None) is a changed action, never a tier left unchecked (the auth review's L5); a tier is raised as
        the decision raised it: to the capability's registered tier (L6)."""
        stops = self._stops
        request = waiting.request if isinstance(waiting, Decision) else waiting
        decision = self._asked.get(request.request_id) if request is not None else None
        if request is None or decision is None or decision.asked is None:
            return Refusal(GONE)
        if self._is_revoked(request.capability, request.owner):
            if self.broker.reject(request):
                self._settle(request, "revoked")
            return Refusal("revoked")
        tier = _NO_TIER if type(tier_now) is not int else tier_now
        try:
            registered = self.registry_tier(capability_now) if tier != _NO_TIER else None
        except Exception:
            tier, registered = _NO_TIER, None
        if registered is not None:
            tier = max(tier, registered)
        problem = self.broker.grant(request, phrase, capability_now, arguments_now, tier)
        if problem:
            if problem != PHRASE:
                self._settle(request, problem)
            return Refusal(problem)
        grant = self._issue(decision.asked, decision.decision_id, request.tier, "spoken", _digest(arguments_now),
                            verdict=decision.verdict, approval=request.request_id, stops=stops)
        if grant is None:
            # Stop came while the words were granted: nothing is issued after it (RFC-01 §4.5).
            self._settle(request, "stopped")
            return Refusal("stopped")
        with self._lock:
            self._asked.pop(request.request_id, None)
            self._granted[grant.grant_id] = request
            while len(self._granted) > 64:
                self._granted.pop(next(iter(self._granted)))
        return grant

    def reject(self, waiting: Decision | Request | None) -> bool:
        """End the question that waits as rejected (expired, when its time ran out), as Broker.reject."""
        request = waiting.request if isinstance(waiting, Decision) else waiting
        expired = request is not None and request.expired()
        done = self.broker.reject(request)
        if done and request is not None:
            self._settle(request, "expired" if expired else "rejected")
        return done

    # -- revoking

    def revoke(self, *, capability: str | None = None, owner: str | None = None) -> int:
        """Remove the live grants of ``capability`` and/or ``owner`` (both None: every one), drop a question of theirs
        that waits, end a lease that covers the capability, and refuse their scope from now on, until ``stop``
        (RFC-01 §4.5; no spoken phrase calls it, Q5). How many grants and questions it removed."""
        with self._lock:
            gone = [grant_id for grant_id, live in self._live.items()
                    if (capability is None or live.grant.scope.capability == capability)
                    and (owner is None or live.grant.owner == owner)]
            for grant_id in gone:
                self._revoked_grants.append(self._live.pop(grant_id).grant)
            self._revoked.add((capability, owner))
        removed = len(gone)
        waiting = self.broker.current
        if waiting is not None and (capability is None or waiting.capability == capability) and (
                owner is None or waiting.owner == owner):
            on_drop = waiting.on_drop
            if self.broker.reject(waiting):
                removed += 1
                # Its one end is revoked (the auth review's I2): settled first, so its dropped hook adds none.
                self._settle(waiting, "revoked")
                if on_drop is not None:
                    on_drop()
        lease = self.broker.lease
        covered = owner in {None, "runtime"} and (capability is None or capability in lease.capabilities) \
            if lease is not None else False
        # Revoking the lease's own scope (the actor's lease question) ends it too (the auth review's L-1).
        own = owner in {None, "actor"} and capability in {None, "lease"}
        if lease is not None and (covered or own):
            self.broker.end_lease("revoked")
        self.broker.note("revoked", owner=owner or "", capability=capability or "", tier=0)
        return removed

    # -- the lease (RFC-01 §4.4: the actor's fix loop)

    def open_lease(self, grant: Grant | None, *, project: str, capabilities: frozenset[str], uses: int,
                   seconds: float) -> None:
        """The task-scoped lease of a bounded job, opened only by the spoken grant of its own question (the actor's
        ``lease``) while that grant's block runs (``executing``): the job it covers runs inside that block. The broker's
        checks are kept unchanged (approvals.Broker.open_lease: tier 2, LEASABLE only, one project, bounded uses and
        time). Anything else is Unauthorised, and no lease opens."""
        held = _CURRENT.get()
        with self._lock:
            request = self._granted.get(grant.grant_id) if isinstance(grant, Grant) else None
        if (not isinstance(grant, Grant) or held is None or held.grant is not grant or not held.live()
                or grant.via != "spoken" or grant.owner != "actor" or grant.scope.capability != "lease"
                or request is None):
            raise Unauthorised("a lease opens only inside its own question's grant")
        self.broker.open_lease(request, project=project, capabilities=capabilities, uses=uses, seconds=seconds,
                               clock=self.clock)

    def end_lease(self, reason: str = "ended") -> None:
        """End the lease, if one is open (its job is done, or it is given up)."""
        self.broker.end_lease(reason)

    def release(self, grant: Grant | None, reason: str = "released") -> None:
        """Give up a grant its caller will not use (it returned before acting: a target gone or changed, a form not in
        focus, …): removed from the table, and, when it never ran, its action ends with ``denied`` and ``reason``
        ("released" or "changed"; the auth review's L2, the C2 review's C2-14)."""
        if not isinstance(grant, Grant):
            return
        with self._lock:
            live = self._live.get(grant.grant_id)
            if live is None or live.grant is not grant:
                return
            del self._live[grant.grant_id]
        if live.attempts == 0:
            self._grant_write("denied", grant, reason, authorization="refused")

    def stop(self, reason: str = "stopped") -> None:
        """Stop (RFC-01 §4.5): ``stop_now``, then ``write_stopped``. A caller with safety actions of its own
        (voice_os.ptt.Actor.halt) calls the two parts itself with its actions between them, so none of them waits for
        the effect log."""
        self.stop_now(reason)
        self.write_stopped()

    def stop_now(self, reason: str = "stopped") -> None:
        """Stop's first part, in memory only: it takes neither of the effect log's locks, so another writer that holds
        them (a slow disk, a process stopped part way through a write) cannot delay it (the C2 re-check's N1). The Stop
        count goes up (nothing that began before it issues a grant or starts an effect), every live grant is removed,
        the revoked scopes return to today's defaults, and what waits is dropped and its owner forgets it, with the
        lease (Broker.cancel). It writes no file at all: the end of each question it dropped, and the approvals-trail
        lines of the drop (the C2 re-check's R6), are written by ``write_stopped``."""
        global _stops_seen
        with self._lock:
            self._stops += 1
            _stops_seen += 1
            self._stopped_grants.extend(live.grant for live in self._live.values())
            self._live.clear()
            self._revoked.clear()
            self._stopped_tasks.extend(self._consented_tasks)
            self._consented_tasks.clear()
        self._stopping.now = True
        held: list[dict[str, Any]] = []
        try:
            self.broker.cancel(reason, hold=held)
        finally:
            self._stopping.now = False
            with self._lock:
                self._trail.extend(held)

    def write_stopped(self) -> None:
        """Stop's second part: the approvals-trail lines of its first part's drop (an append that never waits on a
        file put in the trail's place, approvals.Broker), then a ``denied`` for each question it dropped. Each write
        waits for the log at most EffectLog's LOCK_WAIT; one it could not make is kept and made by the next
        (EffectLog.write)."""
        with self._lock:
            unsettled, self._unsettled = self._unsettled, []
            trail, self._trail = self._trail, []
        self.broker.write_held(trail)
        for request, decision, reason in unsettled:
            self._denied(request, decision, reason)

    # -- acting

    @contextmanager
    def executing(self, grant: Grant | None, effect_scope: frozenset[str] | None = None, *,
                  stopped: Callable[[], bool | str] | None = None) -> Iterator[None]:
        """The only way to act (RFC-01 §4.3). The grant must be one this gateway issued and still live (not revoked,
        not expired, a use left), else Unauthorised (Stopped, when Stop removed it) and a ``denied``; one use is spent;
        ``attempted`` is written and fsync'd before the body runs, and when it cannot be the body does not run
        (Unrecorded, C2). Then, at the last moment before the body, Stop is looked for again: one that came while
        ``attempted`` was written (the gateway's own Stop, a revocation of its scope, or the caller's ``stopped``, its
        cancel token) means the body does not run: ``cancelled`` with execution ``not_started``, and Stopped; its reason
        is ``timed_out`` when ``stopped`` answers so (the step's own time limit), and a ``stopped`` that raises is a
        Stop (a check that cannot answer lets nothing start). The grant
        is held for the effect guard while the body runs, with ``effect_scope`` (the grant's declared effects when
        None; a wider scope is refused, ``scope``) and a check that it is still live; then ``completed``, ``failed``
        or ``cancelled``. A Refused raised inside the body (the guard refused a later effect) is marked ``part_way``
        and recorded ``failed`` with reason ``interrupted``: part of the effect may have been done."""
        scope = None if effect_scope is None else frozenset(effect_scope)
        with self._lock:
            reason, record = self._spend(grant, scope)
            stops = self._stops
        if reason:
            self._grant_write("denied", grant, reason, authorization="refused")
            if reason == "stopped":
                raise Stopped()
            raise Unauthorised(f"grant {reason}")
        assert isinstance(grant, Grant) and record is not None
        attempt = record.attempts  # this try's number (C2-3): every event of the try carries it
        attempted = self._grant_write("attempted", grant, "ok", execution="started", durable=True, attempt=attempt)
        if not attempted and _needs_record(record.tier, record.effects):
            # Its line may still reach the disk from the page cache: an end says it never began (C2-14), as best it can.
            self._grant_write("failed", grant, "unrecorded", execution="not_started", attempt=attempt)
            raise Unrecorded()
        with self._lock:
            moved = self._stops != stops or self._is_revoked(grant.scope.capability, grant.owner)
        why = "stopped" if moved else _asked_to_stop(stopped)
        if why:
            self._grant_write("cancelled", grant, why, execution="not_started", attempt=attempt)
            raise Stopped()
        active = [True]
        capability, owner = grant.scope.capability, grant.owner
        expires_at = record.expires_at if record.timed else float("inf")

        def live() -> bool:
            # Also not live past the grant's own expiry when its request said how long it takes (``_Live.timed``), or
            # once the caller's ``stopped`` answers (its token: Stop, or the step's own time limit), so an overdue
            # worker's next effect is never read as granted (GATE-3 review finding 6; FINAL_SECURITY_REVIEW S8).
            with self._lock:
                held = active[0] and self._stops == stops and not self._is_revoked(capability, owner)
            return held and self.clock() <= expires_at and not _asked_to_stop(stopped)

        def stopped_since() -> bool:
            with self._lock:
                moved = self._stops != stops
            return moved or _asked_to_stop(stopped) == "stopped"

        token = _CURRENT.set(_Held(grant, record.effects if scope is None else scope, live, stopped_since))
        try:
            yield
        except BaseException as error:
            cancelled = _cancelled(error)
            if isinstance(error, Stopped):
                # Stop came while it ran, and the guard refused its next effect (A9): what it did before stays done,
                # and it is recorded as Stop, never as a permission that ended part way.
                self._grant_write("cancelled", grant, "stopped", execution="cancelled", attempt=attempt)
            elif isinstance(error, Refused):
                error.part_way = True
                self._grant_write("failed", grant, "interrupted", execution="raised", attempt=attempt)
            elif cancelled and getattr(error, "may_have_acted", False):
                # Its work may have been done after its time limit (runtime.NotesRevoked): unknown, not cancelled.
                self._grant_write("cancelled", grant, "after_limit", execution="unknown", attempt=attempt)
            else:
                # What Stop met, as the action itself says it (cancel.Ended; the coordinator's N6 decision): nothing
                # done (not_started), or its effect done with its proof to follow (returned).
                execution = "cancelled" if cancelled else "raised"
                if cancelled and getattr(error, "started", True) is False:
                    execution = "not_started"
                elif cancelled and getattr(error, "returned", False) is True:
                    execution = "returned"
                self._grant_write("cancelled" if cancelled else "failed", grant,
                                  "cancelled" if cancelled else _failed_reason(error), execution=execution,
                                  attempt=attempt)
                if execution == "returned":
                    with self._lock:  # its proof may follow (verified), as after a run that completed
                        self._ran[grant.grant_id] = grant
                        self._attempt_ran[grant.grant_id] = attempt
            self._undo_ended(grant, proved=False, reason="cancelled" if cancelled else "raised", attempt=attempt)
            raise
        else:
            self._grant_write("completed", grant, "ok", execution="returned", attempt=attempt)
            with self._lock:
                self._ran[grant.grant_id] = grant
                self._attempt_ran[grant.grant_id] = attempt
                while len(self._ran) > 256:
                    self._attempt_ran.pop(self._ran.pop(next(iter(self._ran))).grant_id, None)
            if grant.rollback:
                with self._lock:
                    self._completed[grant.decision_id] = (grant.owner, grant.scope.capability, grant.rollback)
                    while len(self._completed) > 256:
                        self._completed.pop(next(iter(self._completed)))
        finally:
            active[0] = False
            _CURRENT.reset(token)
            self._lease_block_ended(grant, record)

    def continues(self, uses: int, seconds: float) -> Continuation | None:
        """Inside a grant's block, for an approved action that goes on by itself after its run returns (``CONTINUED``:
        a pipeline's later steps): its continuation, which ``continuing`` turns into the same grant again, held for
        its own effect kinds only, at most ``uses`` times within ``seconds``, and never after Stop or a revocation of
        its scope. None outside a live grant of such an action: nothing may continue then."""
        held = _CURRENT.get()
        if held is None or not held.live() or held.grant.scope.capability not in CONTINUED or uses < 1:
            return None
        continuation = Continuation(held.grant.grant_id)
        with self._lock:
            self._continued[id(continuation)] = _Continued(
                continuation, held.grant, held.kinds, uses, self.clock() + max(0.0, seconds), self._stops,
                self._attempts_of(held.grant))
            while len(self._continued) > 64:
                self._continued.pop(next(iter(self._continued)))
        return continuation

    @contextmanager
    def continuing(self, continuation: Continuation | None, *,
                   stopped: Callable[[], bool | str] | None = None) -> Iterator[None]:
        """The block of one later effect of a continued action (``continues``): its grant held again, as
        ``executing`` holds it (``attempted`` written first, the next try of the same action; then its end), for the
        kinds it held. Refused before anything runs, with a ``denied``, when it is not this gateway's continuation
        ("forged"), its uses are spent ("used"), its time is up ("expired"), Stop came since it was made ("stopped":
        Stopped) or its scope was revoked ("revoked")."""
        with self._lock:
            entry = self._continued.get(id(continuation)) if continuation is not None else None
            reason = "forged" if entry is None or entry.token is not continuation else (
                "stopped" if entry.stops != self._stops else
                "revoked" if self._is_revoked(entry.grant.scope.capability, entry.grant.owner) else
                "expired" if self.clock() > entry.expires_at else "used" if entry.uses <= 0 else "")
            if not reason and entry is not None:
                entry.uses -= 1
                # One more use of the same grant, by identity: executing spends it, and its try comes next.
                self._live[entry.grant.grant_id] = _Live(entry.grant, 1, entry.expires_at, entry.grant.tier,
                                                         entry.kinds, attempts=entry.attempts)
        if reason:
            self._grant_write("denied", entry.grant if entry is not None else None, reason, authorization="refused")
            if reason == "stopped":
                raise Stopped()
            raise Unauthorised(f"continuation {reason}")
        assert entry is not None
        try:
            with self.executing(entry.grant, stopped=stopped):
                yield
        finally:
            with self._lock:
                entry.attempts = self._attempts_of(entry.grant, entry.attempts + 1)

    def _attempts_of(self, grant: Grant, default: int = 1) -> int:
        """The tries ``grant`` has made (its live record's, else ``default``); under the lock."""
        live = self._live.get(grant.grant_id)
        return live.attempts if live is not None and live.grant is grant else default

    def _lease_block_ended(self, grant: Grant, record: _Live) -> None:
        """The lease question's block ended: a lease opened from its grant ends with it, so a job that forgot to end it
        leaves none open after its block (the auth review's L-1, the C2 review's L1). The question is the one on the
        grant's own record (the auth re-check's N-4)."""
        if grant.owner != "actor" or grant.scope.capability != "lease":
            return
        lease = self.broker.lease
        if record.approval and lease is not None and lease.lease_id == record.approval:
            self.broker.end_lease("ended")

    def verified(self, grant: Grant | None, *, ok: bool, level: str) -> None:
        """What the capability's own verify said after its run returned: ``verified`` or ``verification_failed``, with
        its level, and the verification "proved", or "reported" for a self-reported ok, or "not_proved"; for an undo,
        then ``rolled_back`` or ``rollback_failed`` naming the action it undid, when known."""
        if not isinstance(grant, Grant):
            return
        with self._lock:
            ran = self._ran.get(grant.grant_id)
            if ran is grant:
                del self._ran[grant.grant_id]
            attempt = self._attempt_ran.pop(grant.grant_id, 0) if ran is grant else 0
        if ran is not grant:
            return  # not a run this gateway completed (a copy, a forgery, or verified already): nothing is recorded
        # A capability whose result is its own reply (self_reported) is reported, never proved (N-tasks-2).
        verification = ("reported" if level == "self_reported" else "proved") if ok else "not_proved"
        self._grant_write("verified" if ok else "verification_failed", grant, "ok" if ok else "not_verified",
                          execution="returned", verification=verification, verify_level=level, attempt=attempt)
        self._undo_ended(grant, proved=ok, reason="ok" if ok else "not_verified", attempt=attempt)

    # -- inside

    def _decide(self, request: AuthorisationRequest, decision_id: str, stops: int) -> Decision:
        tier = request.tier
        if type(tier) is not int or not 0 <= tier <= NEVER or request.owner not in OWNERS:
            return Decision(Verdict.BLOCK, NEVER, "unknown", decision_id, asked=request)
        if request.tier_source == "code":
            # Read where it is decided, as the owners read it (authz.owner_tier), so the one table is the one in force.
            listed = authz.OWNER_TIERS.get((request.owner, request.capability))
            if listed is None or tier < listed:
                return Decision(Verdict.BLOCK, NEVER if listed is None else listed, "owner_tier", decision_id,
                                asked=request)
            registered = self.registry_tier(request.capability)
            if registered is not None:
                tier = max(tier, registered)
        elif request.tier_source == "registry":
            # Only the runtime's steps are tiered by the registry (registry.tier_for), and a step's tier never falls
            # below its capability's registered one (tier_for only raises it), so the gateway holds it to that floor:
            # a caller cannot choose a lower tier by saying "registry" (the auth review's M1).
            registered = self.registry_tier(request.capability)
            if registered is None:
                return Decision(Verdict.BLOCK, tier, "unknown", decision_id, asked=request)
            if request.owner != "runtime":
                return Decision(Verdict.BLOCK, tier, "source", decision_id, asked=request)
            tier = max(tier, registered)
        else:
            return Decision(Verdict.BLOCK, tier, "unknown", decision_id, asked=request)
        if request.seconds not in ALLOWED_SECONDS:
            return Decision(Verdict.BLOCK, tier, "seconds", decision_id, asked=request)
        if self._is_revoked(request.capability, request.owner):
            return Decision(Verdict.BLOCK, tier, "revoked", decision_id, asked=request)
        if request.tier_source == "code" and (request.owner, request.capability) in authz.CONSENT_PAIRS:
            return self._consented(request, decision_id, tier, stops)
        if request.tier_source == "code" and (request.owner, request.capability) in authz.DERIVED_PAIRS:
            return self._derived(request, decision_id, tier, stops)
        gated = _gated(request)
        verdict = verdict_for(tier, read_only=gated.read_only, dry_run=gated.dry_run, stores="memory" in request.effects)
        if verdict is Verdict.PREVIEW:
            return Decision(verdict, tier, "dry_run", decision_id, asked=request)
        if verdict is Verdict.BLOCK:
            return Decision(verdict, tier, "tier4" if tier >= NEVER else "read_only", decision_id, asked=request)
        if not self.effects.healthy and _needs_record(tier, request.effects):
            return Decision(Verdict.BLOCK, tier, "unrecorded", decision_id, asked=request)
        if verdict is Verdict.ALLOW:
            grant = self._issue(request, decision_id, tier, "auto", _digest(request.arguments), verdict=verdict,
                                approval="auto", stops=stops)
            if grant is None:
                return Decision(Verdict.BLOCK, tier, "stopped", decision_id, asked=request)
            return Decision(verdict, tier, "ok", decision_id, grant=grant, asked=request)
        decision = Decision(verdict, tier, "ok", decision_id, asked=request)
        return self._ask(request, decision, stops) if request.ask_now else decision

    def consent(self, model: Any, purpose: str, kinds: Iterable[str], *, owner: str,
                capability: str) -> authz.Consent | None:
        """The person's configured consent for one model request of ``purpose`` sending ``kinds`` to ``model``, computed
        now by the policy the composition root gave (voice_os.consent.decide), for ``owner``'s ``capability``. Only a
        consent made here is accepted, by identity and once, and only for a request of that owner, capability and
        purpose (``_consented``; the consent re-check's N-6); None when no policy was given (nothing is authorised)."""
        policy = self._consent_policy
        made = policy(model, purpose, kinds) if policy is not None else None
        if not isinstance(made, authz.Consent):
            return None
        with self._lock:
            self._consents.append((made, owner, capability))
        return made

    def _consented(self, request: AuthorisationRequest, decision_id: str, tier: int, stops: int) -> Decision:
        """A model request the person's configured consent authorises (authz.CONSENT_PAIRS, GATE-2 step 4): granted
        only for a consent this gateway's policy made for it (``consent``: by identity, once; the consent review's M-1),
        for this request's owner, capability and purpose (the consent re-check's N-6), that names this request's route
        and every kind of content it sends and refuses none; a task Stop ended is
        refused; never asked, in every mode (the configuration decides). The grant carries the route and the kinds, so
        the send can be bound to them."""
        consent = request.consent
        sends = frozenset(kind for kind in str(request.arguments.get("sends", "")).split(",") if kind)
        with self._lock:
            made = [(owner, capability) for held, owner, capability in self._consents if held is consent]
            if made:
                self._consents = deque((entry for entry in self._consents if entry[0] is not consent), maxlen=64)
            stopped = bool(request.task_id) and request.task_id in self._stopped_tasks
        # Made here for this request: its owner, capability and purpose (the consent re-check's N-6).
        made_here = bool(made) and made[0] == (request.owner, request.capability) and isinstance(
            consent, authz.Consent) and consent.purpose == request.arguments.get("purpose")
        if tier >= NEVER:
            return Decision(Verdict.BLOCK, tier, "tier4", decision_id, asked=request)
        if stopped:
            return Decision(Verdict.BLOCK, tier, "stopped", decision_id, asked=request)
        if request.read_only and (request.owner, request.capability) in authz.TYPED_SENDS:
            # Its answer would only be typed, which read-only refuses: nothing is sent (the consent review's I-1).
            return Decision(Verdict.BLOCK, tier, "read_only", decision_id, asked=request)
        if (not made_here or not isinstance(consent, authz.Consent) or consent.refused or not consent.route
                or consent.route != request.arguments.get("route") or not sends or not sends <= consent.kinds):
            return Decision(Verdict.BLOCK, tier, "no_consent", decision_id, asked=request)
        if not self.effects.healthy and _needs_record(tier, request.effects):
            return Decision(Verdict.BLOCK, tier, "unrecorded", decision_id, asked=request)
        grant = self._issue(request, decision_id, tier, "consent", _digest(request.arguments), verdict=Verdict.ALLOW,
                            approval="consent", stops=stops)
        if request.task_id:
            # Noted with the Stop count checked under the same lock (the consent review's L-5, the C2 review's M4): a
            # Stop that came while the grant was issued or its record written stops the task as well.
            with self._lock:
                if grant is None or self._stops != stops:
                    self._stopped_tasks.append(request.task_id)
                else:
                    self._consented_tasks.add(request.task_id)
        if grant is None:
            return Decision(Verdict.BLOCK, tier, "stopped", decision_id, asked=request)
        return Decision(Verdict.ALLOW, tier, "consent", decision_id, grant=grant, asked=request)

    def _derived(self, request: AuthorisationRequest, decision_id: str, tier: int, stops: int) -> Decision:
        """An undo authorised by the approved action it undoes (authz.DERIVED_PAIRS, GATE-2's E7): one single-use grant,
        only when the action the request names (``undoes_action``) is the owner's own approved action of the kind it
        may be derived from (authz.DERIVED_FROM), completed on this gateway and declaring this action as its rollback,
        and no undo derived from it began changing anything (``spend``) or holds a grant now; the mode's gate still
        applies. Otherwise refused ("changed": no such approved action; "used": its undo was spent, or is held), never
        asked. The derivation is reserved under the lock that checks it (the auth review's L-5) and given back when its
        undo changed nothing (``give_back``, the C2 review's M3)."""
        target = request.undoes_action
        with self._lock:
            original = self._completed.get(target) if target else None
        wanted = authz.DERIVED_FROM.get((request.owner, request.capability))
        if original is None or (original[0], original[1]) != wanted or original[2] != request.capability:
            return Decision(Verdict.BLOCK, tier, "changed", decision_id, asked=request)
        with self._lock:
            used = target in self._derived_from or target in self._deriving
        if used:
            return Decision(Verdict.BLOCK, tier, "used", decision_id, asked=request)
        verdict = verdict_for(tier, read_only=request.read_only, dry_run=request.dry_run)
        if verdict is Verdict.PREVIEW:
            return Decision(verdict, tier, "dry_run", decision_id, asked=request)
        if verdict is Verdict.BLOCK:
            return Decision(verdict, tier, "tier4" if tier >= NEVER else "read_only", decision_id, asked=request)
        if not self.effects.healthy and _needs_record(tier, request.effects):
            return Decision(Verdict.BLOCK, tier, "unrecorded", decision_id, asked=request)
        with self._lock:
            if target in self._derived_from or target in self._deriving:
                return Decision(Verdict.BLOCK, tier, "used", decision_id, asked=request)
            self._deriving[target] = None  # reserved before the grant is issued (L-5)
        grant: Grant | None = None
        try:
            grant = self._issue(request, decision_id, tier, "undo", _digest(request.arguments),
                                verdict=Verdict.ALLOW, approval=target, stops=stops)
        finally:
            with self._lock:
                if grant is None:
                    self._deriving.pop(target, None)  # none issued, whatever the reason (the auth re-check's N-3)
                else:
                    self._deriving[target] = grant  # the grant itself: spend and give_back match it by identity (N-2)
        if grant is None:
            return Decision(Verdict.BLOCK, tier, "stopped", decision_id, asked=request)
        return Decision(Verdict.ALLOW, tier, "undo", decision_id, grant=grant, asked=request)

    def answered(self, grant: Grant | None, model: str) -> None:
        """The model that answered a consented send, noted while its block runs for its ``completed`` event (fix round
        2: the consent re-check's view of entry 60, so the record names the recipient, in every mode)."""
        if isinstance(grant, Grant) and grant.via == "consent" and model:
            with self._lock:
                self._answered[grant.grant_id] = str(model)
                while len(self._answered) > 64:
                    self._answered.pop(next(iter(self._answered)))

    def spend(self, grant: Grant | None) -> None:
        """An undo derived from an approved action begins to change what it restores (GATE-2's E7): its derivation is
        spent, so no other undo is derived from that action (the C2 review's M3: only now, not when it was granted)."""
        if not isinstance(grant, Grant) or not grant.undoes_action:
            return
        with self._lock:
            if self._deriving.get(grant.undoes_action) is grant:
                del self._deriving[grant.undoes_action]
                self._derived_from.append(grant.undoes_action)

    def give_back(self, grant: Grant | None) -> None:
        """An undo whose derivation was not spent ended (refused before it changed anything, unrecorded, stopped): the
        approved action it named may be undone again, by a new derivation (the C2 review's M3)."""
        if not isinstance(grant, Grant) or not grant.undoes_action:
            return
        with self._lock:
            if self._deriving.get(grant.undoes_action) is grant:
                del self._deriving[grant.undoes_action]

    def _ask(self, request: AuthorisationRequest, decision: Decision, stops: int) -> Decision:
        tier = decision.tier
        if self._is_revoked(request.capability, request.owner):
            return replace(decision, verdict=Verdict.BLOCK, reason="revoked", asked=request)
        if not self.effects.healthy and _needs_record(tier, request.effects):
            return replace(decision, verdict=Verdict.BLOCK, reason="unrecorded", asked=request)
        if decision.verdict is Verdict.ASK and request.owner == "runtime" and not request.unattended:
            # A job approved as a whole (voice_os.autofix) may hold a lease for this tier-2 step in this project.
            leased = self.broker.use_lease(request.capability, request.project, tier)
            if leased:
                digest = _digest(request.arguments)
                grant = self._issue(request, decision.decision_id, tier, "lease", digest, verdict=decision.verdict,
                                    approval=leased, stops=stops)
                if grant is None:
                    return replace(decision, verdict=Verdict.BLOCK, reason="stopped", asked=request)
                self.broker.note("granted_auto", owner=request.owner, capability=request.capability, tier=tier,
                                 task=request.task_id, step=request.step_id, request=leased)
                return replace(decision, verdict=Verdict.ALLOW, reason="lease", grant=grant, lease=leased,
                               asked=request)
        on_drop = request.on_drop
        asked: list[Request] = []

        def dropped() -> None:
            if asked:
                self._settle(asked[0], "dropped")
            if on_drop is not None:
                on_drop()

        waiting = self.broker.ask(request.owner, capability=request.capability, arguments=request.arguments,
                                  tier=tier, summary=request.summary, seconds=request.seconds, clock=request.clock,
                                  task_id=request.task_id, step_id=request.step_id, on_drop=dropped)
        asked.append(waiting)
        waits = replace(decision, request=waiting, asked=request)
        with self._lock:
            self._asked[waiting.request_id] = waits
        return waits

    def _issue(self, request: AuthorisationRequest, decision_id: str, tier: int, via: Via, digest: str, *,
               verdict: Verdict, approval: str, stops: int) -> Grant | None:
        """A new live grant; None when Stop came since its authorisation or confirm began (``stops``)."""
        uses = max(1, min(request.uses, MAX_USES)) if via == "auto" else 1
        grant = Grant(uuid.uuid4().hex[:16], request.owner,
                      Scope(request.capability, digest, request.target, request.project), tier, via,
                      self.clock() + max(0.0, request.lifetime) + GRACE, uses, decision_id=decision_id,
                      approval=approval, verdict=verdict, effects=frozenset(request.effects),
                      category=request.category, reversible=request.reversible, rollback=request.rollback,
                      undoes_action=request.undoes_action, task_id=request.task_id, step_id=request.step_id,
                      action_id=request.action_id, route=request.consent.route if request.consent else "",
                      sends=request.consent.kinds if request.consent else frozenset())
        with self._lock:
            if self._stops != stops:
                return None
            now = self.clock()
            expired = [live for live in self._live.values() if now > live.expires_at]
            for live in expired:
                del self._live[live.grant.grant_id]
            self._live[grant.grant_id] = _Live(grant, uses, grant.expires_at, grant.tier, frozenset(grant.effects),
                                               approval=approval if via == "spoken" else "", timed=request.lifetime > 0)
        for live in expired:
            # Grants nobody used before they ran out (L2): ended, so the table does not grow for the session.
            if live.attempts == 0:
                self._grant_write("denied", live.grant, "expired", authorization="refused")
        self._grant_write("authorized", grant, via if via in {"lease", "spoken", "consent", "undo"} else "ok")
        return grant

    def _spend(self, grant: Grant | None, scope: frozenset[str] | None = None) -> tuple[str, _Live | None]:
        """Spend one use of ``grant`` and give its record, or why it may not act ("forged", "used", "stopped",
        "expired", "revoked", or "scope" for an effect scope wider than it declares, which spends nothing); under the
        lock."""
        live = self._live.get(grant.grant_id) if isinstance(grant, Grant) else None
        if live is None or live.grant is not grant:
            if any(removed is grant for removed in self._stopped_grants):
                return "stopped", None
            if any(removed is grant for removed in self._revoked_grants):
                return "revoked", None
            return "used" if any(spent is grant for spent in self._spent) else "forged", None
        assert grant is not None
        if self.clock() > live.expires_at:
            del self._live[grant.grant_id]
            return "expired", None
        if self._is_revoked(grant.scope.capability, grant.owner):
            return "revoked", None
        if scope is not None and not scope <= live.effects:
            return "scope", None
        live.uses -= 1
        live.attempts += 1
        if live.uses <= 0:
            del self._live[grant.grant_id]
            self._spent.append(grant)
        return "", live

    def _is_revoked(self, capability: str, owner: str) -> bool:
        return any((scope_capability is None or scope_capability == capability)
                   and (scope_owner is None or scope_owner == owner)
                   for scope_capability, scope_owner in self._revoked)

    def _undo_ended(self, grant: Grant, *, proved: bool, reason: str, attempt: int = 0) -> None:
        """An undo's run ended: ``rolled_back`` (proved) or ``rollback_failed``, naming in ``recovers`` the action its
        caller said it undoes (``undoes_action``), when this gateway completed that action and the action declared
        this capability as its rollback; nothing otherwise, and never for a step that names none (C2-1)."""
        target = grant.undoes_action
        if not target:
            return
        with self._lock:
            original = self._completed.get(target)
            if original is None or original[2] != grant.scope.capability:
                return
            if proved:
                del self._completed[target]
        self._grant_write("rolled_back" if proved else "rollback_failed", grant, reason,
                          execution="returned" if proved else "", verification="proved" if proved else "",
                          recovers=target, attempt=attempt)

    def _settle(self, request: Request, reason: str) -> None:
        """A question that ended without a grant: its ``denied``, now, or by Stop's second part when Stop's first part
        dropped it (stop_now)."""
        with self._lock:
            decision = self._asked.pop(request.request_id, None)
            if decision is not None and getattr(self._stopping, "now", False):
                self._unsettled.append((request, decision, reason))
                return
        if decision is None:
            return  # settled already (revoke's own end comes before its dropped hook), or never asked here
        self._denied(request, decision, reason)

    def withdraw(self, decision: Decision, reason: str = "released") -> None:
        """End a decision that asks and was never asked (``ask_now`` False, its caller returned before ``ask``: no
        change to propose, a target gone, a preview not ready): ``denied`` with ``reason``, so the effect log shows no
        question waiting that was never put (the e2e findings' F1), and it cannot be asked after. Anything else (a
        grant, a question put, a refusal) is left as it is: ``release`` ends a grant."""
        if decision.verdict not in ASKS or decision.asked is None or decision.request is not None \
                or decision.grant is not None:
            return
        with self._lock:
            if decision.decision_id in self._asked_once:
                return
            self._asked_once.append(decision.decision_id)
        if decision.generation != self._stops:
            reason = "stopped"  # a Stop came since it was decided: said as ``ask`` would have said it
        self._write("denied", decision.asked, decision.decision_id, tier=decision.tier, verdict=decision.verdict,
                    reason=reason, authorization="refused")

    def _denied(self, request: Request, decision: Decision, reason: str) -> None:
        asked = decision.asked
        self._safe(lambda: effect_event(
            "denied", ts=now(), event_id=uuid.uuid4().hex,
            correlation_id=decision.decision_id, owner=request.owner,
            capability=request.capability, tier=request.tier,
            verdict=decision.verdict, authorization="refused",
            approval=request.request_id, effects=asked.effects if asked else (),
            category=asked.category if asked else "", reversible=asked.reversible if asked else "",
            rollback=asked.rollback if asked else "", task_id=request.task_id, step_id=request.step_id,
            action_id=asked.action_id if asked else "", reason=reason))

    def _refused(self, request: AuthorisationRequest, decision: Decision) -> None:
        """A decision with neither a grant nor a question (block, preview): ``denied``, and, as BC-4 records it,
        ``blocked`` or ``previewed`` in the approvals trail (ids, owner, capability, tier, digest, reason only)."""
        self._write("denied", request, decision.decision_id, tier=decision.tier, verdict=decision.verdict,
                    reason=decision.reason, authorization="refused")
        # Its digest key stays and is empty: a digest of a refused step's own arguments would let a guess at them be
        # confirmed from the file (C2-10).
        self.broker.note("previewed" if decision.verdict is Verdict.PREVIEW else "blocked", owner=request.owner,
                         capability=request.capability, tier=decision.tier, task=request.task_id,
                         step=request.step_id, reason=decision.reason)

    def _write(self, event: str, request: AuthorisationRequest, decision_id: str, *, tier: object, verdict: object,
               reason: str = "ok", authorization: str = "", durable: bool = False) -> bool:
        return self._safe(lambda: effect_event(
            event, ts=now(), event_id=uuid.uuid4().hex, correlation_id=decision_id, owner=request.owner,
            capability=request.capability, tier=tier, verdict=verdict, authorization=authorization,
            effects=request.effects, category=request.category, reversible=request.reversible,
            rollback=request.rollback, task_id=request.task_id, step_id=request.step_id,
            action_id=request.action_id, reason=reason), durable=durable)

    def _grant_write(self, event: str, grant: Grant | None, reason: str, *, durable: bool = False,
                     authorization: str = "granted", attempt: int = 0, **more: str) -> bool:
        if not isinstance(grant, Grant):
            return self._safe(lambda: effect_event(event, ts=now(), event_id=uuid.uuid4().hex, reason=reason,
                                                   authorization=authorization))
        if grant.via == "consent" and event in {"authorized", "attempted"}:
            # Where a consented send may go and what it carries, on its record (the consent review's L-3).
            more = {**more, "route": grant.route, "sends": ",".join(sorted(grant.sends))}
        if grant.via == "consent" and event == "completed":
            with self._lock:
                answered = self._answered.pop(grant.grant_id, "")
            if answered:
                more = {**more, "model": answered}  # the model that answered it (fix round 2)
        return self._safe(lambda: effect_event(
            event, ts=now(), event_id=uuid.uuid4().hex, correlation_id=grant.decision_id, grant_id=grant.grant_id,
            owner=grant.owner, capability=grant.scope.capability, tier=grant.tier, verdict=grant.verdict,
            authorization=authorization, approval=grant.approval, effects=grant.effects, category=grant.category,
            reversible=grant.reversible, rollback=grant.rollback, task_id=grant.task_id, step_id=grant.step_id,
            action_id=grant.action_id, reason=reason, attempt=attempt, **more), durable=durable)

    def _safe(self, build: Callable[[], dict[str, object]], *, durable: bool = False) -> bool:
        """Build an event and write it; a build that fails (a code change outside the contract) is a failed write."""
        try:
            event = build()
        except Exception:
            self.effects.healthy = False
            return False
        return self.effects.write(event, durable=durable)


def _contracted(request: AuthorisationRequest) -> AuthorisationRequest:
    """A code request with its owner action's contract from the table (authz.OWNER_CONTRACTS), whatever the caller
    passed: what it does, its category and whether it can be undone are the table's, as its tier is."""
    try:
        contract = authz.OWNER_CONTRACTS.get((request.owner, request.capability))
    except TypeError:
        return request
    if request.tier_source != "code" or contract is None:
        return request
    effects, category, reversible = contract
    return replace(request, effects=frozenset(effects), category=category, reversible=reversible)


# A tier no capability has: what confirm hands the broker for a tier the caller could not compute, so it is CHANGED.
_NO_TIER = -1


def _needs_record(tier: int, effects: frozenset[str]) -> bool:
    """Whether an action may not run unrecorded: tier 1 or more, or any declared effect (C2)."""
    return tier >= 1 or bool(effects)


def _asked_to_stop(stopped: Callable[[], bool | str] | None) -> str:
    """What the caller's ``stopped`` answers now: "" to go on; "timed_out" when it says so (its step's own time limit,
    the auth re-check's N4); "stopped" for any other true answer, and when it raises (the auth re-check's N2)."""
    if stopped is None:
        return ""
    try:
        answer = stopped()
    except Exception:
        return "stopped"
    if not answer:
        return ""
    return "timed_out" if answer == "timed_out" else "stopped"


def _failed_reason(error: BaseException) -> str:
    """A run's ``failed`` reason: "raised", or what a consented send that no model answered says of where its request
    went (``unreached``, ``sent_no_answer``; voice_os.consent._Unanswered, the C2 re-check 2's N5)."""
    reason = getattr(error, "failed_reason", "")
    return reason if reason in {"unreached", "sent_no_answer"} else "raised"


def _cancelled(error: BaseException) -> bool:
    """Whether ``error`` is a cancel: voice_os.cancel.Cancelled or a subclass (NotesRevoked), known by its class's name
    so this module need not import voice_os.cancel (RFC-01 T7)."""
    return any(kind.__name__ == "Cancelled" for kind in type(error).__mro__)


def _gated(request: AuthorisationRequest) -> AuthorisationRequest:
    """``request`` as the gate sees it: a question whose approve only hands steps to the runtime (authz.DELEGATED_PAIRS)
    in no restricted mode, since the runtime decides each step it hands on in the session's own mode (RFC-01 BC-1: still
    asked in read-only and dry-run mode); any other unchanged."""
    if request.tier_source == "code" and (request.owner, request.capability) in authz.DELEGATED_PAIRS:
        return replace(request, read_only=False, dry_run=False)
    return request


def _verdict_of(request: AuthorisationRequest) -> str:
    """The verdict ``requested`` names: what the gate would say of its tier and mode (block for a tier not one)."""
    request = _gated(request)
    if request.tier_source == "code" and (request.owner, request.capability) in authz.CONSENT_PAIRS:
        return Verdict.ALLOW.value if type(request.tier) is int and 0 <= request.tier < NEVER else Verdict.BLOCK.value
    tier = request.tier
    if type(tier) is not int or not 0 <= tier <= NEVER:
        return Verdict.BLOCK.value
    return verdict_for(tier, read_only=request.read_only, dry_run=request.dry_run,
                       stores="memory" in request.effects).value


def _digest(arguments: Mapping[str, Any]) -> str:
    try:
        return digest(arguments)
    except Exception:
        return ""
