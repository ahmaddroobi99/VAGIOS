"""One place that knows what waits for approval, and that each approval is spent once, on what was asked.

Four parts of Voice OS ask before acting: a runtime step of tier 2 or 3, a
form fill (tier 2) or submit (tier 3), the actor's own questions (run a
model's plan, resume a task, forget task history) and a draft revision.
Each asks through this broker. A request names who asks, the task and step,
the capability, a digest of its arguments and the tier; the words that grant
it follow from the tier alone: "approve" for 2, "approve submit" for 3, and
nothing ever grants tier 4. One request waits at a time: a new one
supersedes the old, which can then never be granted. A grant must come
before the deadline (counted again, once, from when the window has said the
reply that asks), for the request that is waiting, with the capability,
arguments and tier it was asked for, and is spent at once. Stop cancels
whatever waits. Every change is kept in a trail of ids, capabilities, tiers
and digests; arguments themselves are not written there, since they may
hold dictated text.

A lease is the one task-scoped approval: after an "approve" for a stated,
bounded job ("fix the failing tests of voice-os"), the steps that job needs
may run without asking again — only tier-2 capabilities from LEASABLE, only
for the one project named, at most ``uses`` times, until the deadline, and
never past Stop. Nothing of tier 3 or 4 is ever leased.
"""

from __future__ import annotations

import contextlib
import errno
import fcntl
import hashlib
import json
import os
import stat
import atexit
import threading
import time
import uuid
import weakref
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.paths import private_dir

# The words that grant each tier. Tier 4 has none, so nothing grants it.
PHRASES: dict[int, frozenset[str]] = {2: frozenset({"approve", "approve step"}), 3: frozenset({"approve submit"})}
# What a lease may cover: running a project's tests and applying or undoing a reviewed code change.
LEASABLE = frozenset({"run_tests", "apply_change", "undo_change"})
# Why a grant was refused: no such request waits, its time ran out, the wrong words, or the action changed.
GONE, EXPIRED, PHRASE, CHANGED = "gone", "expired", "phrase", "changed"
TRAIL_LIMIT = 256_000
# The fields of an ``unauthorised_effect`` line in the effect guard's own file (Broker.unauthorised; Ahmad's D1 record
# as voice_os.authgate.observation builds it, less its ``target`` fingerprint).
OBSERVED_FIELDS = ("ts", "event", "where", "kind", "decision", "mode", "owner", "capability", "effects", "grant_id",
                   "correlation_id", "approval", "verdict")


def digest(arguments: Mapping[str, Any]) -> str:
    """A short fingerprint of the arguments, so a grant cannot be spent on different ones."""
    return hashlib.sha256(json.dumps(dict(arguments), sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


@dataclass
class Request:
    request_id: str
    owner: str
    task_id: str
    step_id: str
    capability: str
    digest: str
    tier: int
    summary: str
    deadline: float
    clock: Callable[[], float]
    state: str = "waiting"
    on_drop: Callable[[], None] | None = None
    # How long it may wait, counted again from when the reply that asked has been said (Broker.heard), once.
    seconds: float = 0.0
    heard: bool = False

    @property
    def phrase(self) -> str:
        """What to say to grant it."""
        return "approve submit" if self.tier >= 3 else "approve"

    def expired(self) -> bool:
        return self.clock() > self.deadline


@dataclass
class Lease:
    """Tier-2 steps of one approved job in one project, a bounded number of times, until a deadline."""

    lease_id: str
    task_id: str
    project: str
    capabilities: frozenset[str]
    uses: int
    deadline: float
    clock: Callable[[], float]

    def live(self) -> bool:
        return self.uses > 0 and self.clock() <= self.deadline


class Broker:
    def __init__(self, trail: Path | None = None, *, lock_wait: float | None = None) -> None:
        self.trail = trail
        # How long a write waits for the trail's lock (TRAIL_LOCK_WAIT when None); 0.0: one try, never a wait (the
        # effect guard's own file, written on an effect's path: voice_os.authgate.observe_into).
        self.lock_wait = lock_wait
        self.current: Request | None = None
        self.lease: Lease | None = None
        # The last events, newest last, for tests and "why approval".
        self.history: deque[dict[str, Any]] = deque(maxlen=200)
        # The trail lines a caller holds back on this thread (cancel's ``hold``), else None.
        self._holding = threading.local()
        # Lines whose write found the trail's lock busy or failed, kept for the next write (the C2 re-check's N2), and
        # how many were dropped past TRAIL_KEPT since a line was last written, which the next one says (``lost``).
        self._kept: deque[dict[str, Any]] = deque()
        self._lost = 0
        self._kept_lock = threading.Lock()
        if trail is not None:
            _BROKERS.add(self)  # its kept lines are written at the process's normal end (flush)

    def ask(
        self,
        owner: str,
        *,
        capability: str,
        arguments: Mapping[str, Any],
        tier: int,
        summary: str,
        seconds: float,
        clock: Callable[[], float] = time.monotonic,
        task_id: str = "",
        step_id: str = "",
        on_drop: Callable[[], None] | None = None,
    ) -> Request:
        """A new request; whatever waited before is superseded and can no longer be granted."""
        if tier not in PHRASES:
            raise ValueError(f"tier {tier} is not approved by voice")
        self._drop("superseded")
        request = Request(uuid.uuid4().hex[:12], owner, task_id, step_id, capability, digest(arguments), tier,
                          summary, clock() + seconds, clock, on_drop=on_drop, seconds=seconds)
        self.current = request
        self._note(request, "requested")
        return request

    def heard(self, request: Request | None) -> bool:
        """A reply has been said in full, and ``request`` waited with time left when it began: its time to answer
        starts again from now, once.

        Listening pauses while Voice OS speaks, so a window counted from the moment of asking ran out while a long
        preview ("The new file … will hold 2 summaries …", a coding agent's plan) was still playing. Only the first
        reply said after the ask counts, so later replies cannot keep an old question alive, and a request whose
        time ran out before the reply began stays out of time."""
        if request is None or request is not self.current or request.state != "waiting" or request.heard:
            return False
        request.heard = True
        request.deadline = request.clock() + request.seconds
        self._note(request, "heard")
        return True

    def waiting(self, owner: str | None = None) -> Request | None:
        """The request that waits and has time left, if it is ``owner``'s (any owner when None)."""
        request = self.current
        if request is None or request.expired():
            return None
        if owner is not None and request.owner != owner:
            return None
        return request

    def grant(self, request: Request | None, phrase: str, capability: str, arguments: Mapping[str, Any],
              tier: int | None = None) -> str:
        """"" when ``phrase`` grants ``request`` for exactly this action now (and spends it); else why not."""
        if request is None or request is not self.current or request.state != "waiting":
            return GONE
        if request.expired():
            self._end(request, "expired")
            return EXPIRED
        if phrase not in PHRASES[request.tier]:
            # Still waiting: the person may say the right words.
            return PHRASE
        if capability != request.capability or digest(arguments) != request.digest or (
            tier is not None and tier != request.tier
        ):
            self._end(request, "refused")
            return CHANGED
        self._end(request, "granted")
        return ""

    def reject(self, request: Request | None) -> bool:
        """End ``request`` as rejected, when it is the one waiting; a request that is gone stays gone."""
        if request is None or request is not self.current:
            return False
        self._end(request, "expired" if request.expired() else "rejected")
        return True

    def cancel(self, reason: str = "stopped", *, hold: list[dict[str, Any]] | None = None) -> bool:
        """Stop: whatever waits is dropped, and its owner forgets it; a lease ends too. With ``hold``, the trail's
        lines for it are added there instead of written, for a caller that may not touch a file yet and writes them
        later (``write_held``): the gateway's Stop, whose first part needs no disk (the C2 re-check's R6)."""
        self._holding.lines = hold
        try:
            self.end_lease(reason)
            return self._drop(reason)
        finally:
            self._holding.lines = None

    def write_held(self, lines: Iterable[dict[str, Any]]) -> None:
        """Write the trail lines a caller held back (``cancel``'s ``hold``), in their order."""
        for line in lines:
            self._append(line)

    def open_lease(self, granted: Request, *, project: str, capabilities: frozenset[str], uses: int, seconds: float,
                   clock: Callable[[], float] = time.monotonic) -> Lease:
        """A lease, only from a request that was just granted for it; tier 2 capabilities only."""
        if granted.state != "granted" or granted.capability != "lease" or granted.tier != 2:
            raise ValueError("a lease needs its own granted tier-2 request")
        if not capabilities or not capabilities <= LEASABLE or uses <= 0 or not project:
            raise ValueError("a lease covers named tier-2 steps of one project, a bounded number of times")
        self.end_lease("replaced")
        self.lease = Lease(granted.request_id, granted.task_id, project, capabilities, uses, clock() + seconds, clock)
        self._note_lease("lease_opened")
        return self.lease

    def use_lease(self, capability: str, project: str, tier: int) -> str:
        """The lease id when the live lease covers this step (and one use is spent); "" otherwise."""
        lease = self.lease
        if lease is None or tier != 2 or capability not in lease.capabilities or project != lease.project:
            return ""
        if not lease.live():
            self.end_lease("expired" if lease.uses > 0 else "used_up")
            return ""
        lease.uses -= 1
        self._note_lease("lease_used", capability)
        return lease.lease_id

    def note(self, event: str, *, owner: str, capability: str, tier: int, digest: str = "", task: str = "",
             step: str = "", request: str = "", reason: str = "") -> None:
        """A decision the gateway made that no request of this broker records (RFC-01 §4.7, BC-4): ``blocked``,
        ``previewed``, ``revoked``, ``granted_auto`` (a leased step). The same fields as every line, ids, owner,
        capability, tier and digest only, and a reason from voice_os.authz.REASONS (a key added, never a sentence)."""
        line: dict[str, Any] = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, "request": request,
                                "owner": owner, "task": task, "step": step, "capability": capability, "tier": tier,
                                "digest": digest}
        if reason:
            line["reason"] = reason
        self._write(line)

    def unauthorised(self, record: Mapping[str, str]) -> None:
        """An effect primitive reached without a live grant of its kind (RFC-01 §4.6, BC-4: ``unauthorised_effect``),
        written to the effect guard's own file (voice_os.authgate.observe_into), never to the approvals trail: Ahmad's
        D1 fields as the guard gives them (``OBSERVED_FIELDS``: its time in UTC, the site, the operation, the decision,
        the mode, the owner and capability, its declared effects, the grant, decision and approval ids, the verdict).
        Names, kinds and ids only, never an argument's value; the observation's ``target`` fingerprint is not kept."""
        line: dict[str, Any] = {key: str(record.get(key, "")) for key in OBSERVED_FIELDS}
        line["event"] = "unauthorised_effect"
        self._write(line)

    def end_lease(self, reason: str = "ended") -> None:
        if self.lease is not None:
            self._note_lease(f"lease_{reason}")
            self.lease = None

    def _drop(self, reason: str) -> bool:
        """End what waits as ``reason`` and tell its owner (``on_drop``). A hook that raises is contained and recorded
        (``drop_hook_failed``, with the exception's class name only), so the drop, and every reset Stop does after it,
        still happens (the auth re-check's R2-1, round 3)."""
        request = self.current
        if request is None:
            return False
        self._end(request, reason)
        if request.on_drop is not None:
            try:
                request.on_drop()
            except Exception as error:
                line = self._line(request, "drop_hook_failed")
                line["error"] = type(error).__name__
                self._write(line)
        return True

    def _end(self, request: Request, state: str) -> None:
        request.state = state
        if self.current is request:
            self.current = None
        self._note(request, state)

    def _note_lease(self, event: str, capability: str = "") -> None:
        lease = self.lease
        if lease is None:
            return
        self._write({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, "request": lease.lease_id,
                     "owner": "lease", "task": lease.task_id, "step": "", "capability": capability,
                     "tier": 2, "digest": "", "uses_left": lease.uses})

    def _note(self, request: Request, event: str) -> None:
        self._write(self._line(request, event))

    @staticmethod
    def _line(request: Request, event: str) -> dict[str, Any]:
        return {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "event": event,
            "request": request.request_id,
            "owner": request.owner,
            "task": request.task_id,
            "step": request.step_id,
            "capability": request.capability,
            "tier": request.tier,
            "digest": request.digest,
        }

    def _taken(self, line: dict[str, Any] | None) -> list[dict[str, Any]]:
        """The lines kept back, then ``line``; the first says how many were dropped since one was last written."""
        with self._kept_lock:
            batch = [*self._kept, *([] if line is None else [line])]
            self._kept.clear()
            lost, self._lost = self._lost, 0
        if lost and batch:
            batch[0] = {**batch[0], "lost": lost}
        elif lost:
            with self._kept_lock:
                self._lost += lost
        return batch

    def flush(self) -> None:
        """Write the lines kept back while the lock was busy, as the next line would, within TRAIL_LOCK_WAIT: at the
        process's normal end, as the effect log writes its kept events (the C2 re-check 2's N2 residual). A line still
        kept out after it is lost with the process, as a kill loses it."""
        with self._kept_lock:
            if not self._kept:
                return
        self._append(None)

    def _keep(self, lines: list[dict[str, Any]], *, first: bool = False) -> None:
        """Keep ``lines`` for the next write that gets the lock (``first``: before those kept since, which are newer), at
        most TRAIL_KEPT: the oldest past that is dropped and counted."""
        with self._kept_lock:
            if lines and "lost" in lines[0]:
                head = dict(lines[0])
                self._lost += int(head.pop("lost"))
                lines = [head, *lines[1:]]
            if first:
                self._kept.extendleft(reversed(lines))
            else:
                self._kept.extend(lines)
            while len(self._kept) > TRAIL_KEPT:
                self._kept.popleft()
                self._lost += 1

    def _write(self, line: dict[str, Any]) -> None:
        self.history.append(line)
        held = getattr(self._holding, "lines", None)
        if held is not None:
            held.append(line)
            return
        self._append(line)

    def _append(self, line: dict[str, Any] | None) -> None:
        """One whole line at the end of the trail, and only into a regular file of this user: never through a link,
        never waiting on a FIFO or a device put in its place, a wider mode made 600 (the C2 re-check's R6, as C2-11 for
        the effect log). The window and ``voice-os listen`` both write it (BC-5), so the size check, the rotation and
        the append happen under an exclusive ``flock`` of ``<trail>.lock``, waited for at most TRAIL_LOCK_WAIT (GATE-2
        fix round 1, the C2 review's L3); a short write ends the half line it left and raises, as the effect log's does,
        so no other writer's line lands inside it, and the next line always starts on a line of its own (the C2
        re-check's L-a, round 3). A line it could not write (the lock busy past TRAIL_LOCK_WAIT, a trail it cannot write)
        is kept and written, in its order, before the next line that gets the lock (the C2 re-check's N2, as the effect
        log keeps its events); past TRAIL_KEPT the oldest is dropped, and the next line written says how many
        (``lost``). This never raises."""
        if self.trail is None:
            return
        try:
            private_dir(self.trail.parent)
            wait = TRAIL_LOCK_WAIT if self.lock_wait is None else self.lock_wait
            lock = _trail_lock(self.trail, time.monotonic() + wait)
        except OSError:
            lock = None
        if lock is None:
            self._keep([] if line is None else [line])
            return
        batch = self._taken(line)
        if not batch:  # a flush with nothing kept
            with contextlib.suppress(OSError):
                fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)
            return
        written, began = 0, False
        try:
            try:
                found = os.lstat(self.trail)
            except FileNotFoundError:
                found = None
            if found is not None and stat.S_ISREG(found.st_mode) and found.st_size > TRAIL_LIMIT:
                self.trail.replace(self.trail.with_suffix(".old.jsonl"))
            fd = os.open(self.trail, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
                         | os.O_CLOEXEC, 0o600)
            try:
                opened = os.fstat(fd)
                if not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.getuid():
                    raise OSError(errno.EPERM, "the trail is not a regular file of this user")
                if opened.st_mode & 0o077:
                    os.fchmod(fd, 0o600)
                for each in batch:
                    data = (json.dumps(each) + "\n").encode("utf-8")
                    if not written and opened.st_size and os.pread(fd, 1, opened.st_size - 1) != b"\n":
                        data = b"\n" + data  # a half line left before (a write that failed, a kill): this one is whole
                    began = True
                    _write_all(fd, data)
                    written, began = written + 1, False
            finally:
                os.close(fd)
        except OSError:
            # The line whose write failed is passed over, its half line ended (the C2 re-check's L-a); the lines after
            # it, or all of them when none was begun (a trail that could not be opened), wait for the next write.
            self._keep(batch[written + (1 if began else 0):], first=True)
        finally:
            with contextlib.suppress(OSError):
                fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)


class GuardFile:
    """The effect guard's own file (voice_os.authgate.observe_into: state/effect_guard.jsonl), written as the approvals
    trail is (Broker's writer: mode 600, never through a link, its own TRAIL_LIMIT and one old copy, lines kept while
    its lock is busy), but with one try of its lock, never a wait, since it is written on an effect's path (the GATE-3
    review's condition 2). It asks nothing: its writer is never handed out, so it is no second approvals broker."""

    def __init__(self, path: Path) -> None:
        self._writer = Broker(trail=path, lock_wait=0.0)

    def write(self, record: Mapping[str, str]) -> None:
        """One ``unauthorised_effect`` line (Broker.unauthorised); a line it cannot write now waits for the next."""
        self._writer.unauthorised(record)


# How long a writer of the trail waits for another's lock (the effect log's LOCK_WAIT): a writer holds it only for one
# size check, rotation and append.
TRAIL_LOCK_WAIT = 0.2
# How many lines a writer keeps while it cannot write them (the effect log's KEPT): past that the oldest is dropped,
# and counted on the next line written (the C2 re-check's N2).
TRAIL_KEPT = 256
# The brokers that write a trail, for the lines they keep back at the process's normal end (flush).
_BROKERS: weakref.WeakSet[Broker] = weakref.WeakSet()


@atexit.register
def _flush_at_exit() -> None:
    """At the process's normal end (a kill skips it): each broker's kept trail lines, each within TRAIL_LOCK_WAIT.
    With several brokers on one trail, each writes its own kept lines in their order, broker after broker, so lines of
    two brokers can stand out of time order there; every line carries its ``time``, which orders them (the C2 re-check
    4's information; GATE-3 step 0: acceptable as it is)."""
    for broker in list(_BROKERS):
        broker.flush()


def _trail_lock(trail: Path, deadline: float) -> int | None:
    """An exclusive ``flock`` of ``<trail>.lock`` (mode 600, never through a link, only a regular file of this user),
    tried without blocking until ``deadline``; its descriptor, or None when it was not free in time."""
    lock_path = trail.with_name(trail.name + ".lock")
    descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o600)
    found = os.fstat(descriptor)
    if not stat.S_ISREG(found.st_mode) or found.st_uid != os.getuid():
        os.close(descriptor)
        return None
    if found.st_mode & 0o077:
        try:
            os.fchmod(descriptor, 0o600)  # a wider mode made 600, as effects.jsonl.lock is (the C2 re-check's N4)
        except OSError:
            os.close(descriptor)
            raise
    pause = 0.0001
    for _try in range(1000):  # bounded even if the clock stands still
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return descriptor
        except BlockingIOError:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            time.sleep(min(pause, left))
            pause = min(pause * 1.25, 0.002)
    os.close(descriptor)
    return None


def _write_all(fd: int, data: bytes) -> None:
    """Write ``data`` to ``fd`` in one write; one that fails, takes none of it, or takes only part of it raises OSError
    after ending the half line it left (best effort), so no other writer's line lands inside it and the next line is
    not glued to it (GATE-2 fix round 1, the C2 review's L3: a short write is no longer finished by a second one)."""
    written = 0
    try:
        written = os.write(fd, data)
        if written != len(data):
            raise OSError(errno.EIO, "the trail took only part of the line")
    except OSError:
        if 0 < written < len(data):
            with contextlib.suppress(OSError):
                os.write(fd, b"\n")
        raise
