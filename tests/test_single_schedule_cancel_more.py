"""One named schedule's cancel ("cancel schedule one", ("actor", "cancel_schedule"), tier 1): Stop at each point of it,
the effect log's lock held by another process, and a crash part way through.

Written after B2 (tests/test_single_schedule_cancel.py), by the same rules: driven by voice through ``Actor.accept``, read
back from the files the code writes (the effect log, ``EffectLog.read`` and ``authz.outcomes``; the audit file; the
schedule file). Where a disk is made to block or fail it is the effect log's own ``sync`` (a constructor argument), the
schedule store built from the public ``ScheduleBook`` and ``Scheduler``, a second process that holds the log's lock, or
SIGKILL.

Ahmad: "Never assume missing completion evidence means execution did not occur." The coordinator's decision for the Stop
timings (GATE-2, after the C2 re-check's N6), which these tests take as the contract:

- Stop before the store write, so nothing was written: ``cancelled`` with execution ``not_started``.
- Stop after the write landed: ``cancelled``, then the write's own proof (``verified``, or ``verification_failed``), so
  the outcome reads the proof and the log still shows that Stop came.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest import mock

from tests.test_m1 import Desk
from voice_os import authz
from voice_os.audit import AuditLog, redact
from voice_os.authgate import LOCK_WAIT, UNRECORDED, EffectLog
from voice_os.cancel import CancelToken
from voice_os.ptt import Actor
from voice_os.report import load_settings as _settings
from voice_os.schedules import Clock, ScheduleBook, Scheduler

ZONE = timezone(timedelta(hours=2), "TZT")
NOW = datetime(2026, 11, 18, 9, 0, tzinfo=ZONE)
CANCELLED_ONE = "Cancelled schedule 1: remind you: stretch, today at 9:20 AM."
STOPPED = "Stopped."
EFFECTS = "effects.jsonl"
# Where the code under test lives, for the child processes of the crash tests (this export's src and the tests).
SRC = Path(__file__).resolve().parents[1] / "src"
ROOT = Path(__file__).resolve().parents[1]


class Store(ScheduleBook):
    """The schedule file's store, with three holds a test can arm, each once: ``on_read`` (the first ``enabled`` once
    ``inside`` is set, which the effect log sets when the cancel's ``attempted`` is synced: the match the cancel makes
    inside its grant, just before it writes), ``before_write`` (inside ``save``, before the file is replaced) and
    ``after_write`` (inside ``save``, once the file was replaced). Each is a function the store calls there."""

    def __init__(self, path: Path, clock: Clock) -> None:
        super().__init__(path, clock)
        self.inside = False
        self.on_read: Callable[[], None] | None = None
        self.before_write: Callable[[], None] | None = None
        self.after_write: Callable[[], None] | None = None

    def enabled(self) -> list[Any]:
        if self.inside and self.on_read is not None:
            hook, self.on_read = self.on_read, None
            hook()
        return super().enabled()

    def save(self) -> None:
        hook, self.before_write = self.before_write, None
        if hook is not None:
            hook()
        super().save()
        hook, self.after_write = self.after_write, None
        if hook is not None:
            hook()


class Shelf:
    """An actor with a schedule file and an effect log at fixed paths in ``folder`` (so another actor, or another
    process, can use the same ones), a fixed clock, and its audit file. ``sync_hook`` runs once, at the next synced
    write of the effect log (an ``attempted``); ``redact_hook`` once, when the next event's value ``attempted`` is about
    to be written."""

    made = 0

    def __init__(self, test: unittest.TestCase, folder: Path | None = None, *, store: bool = False) -> None:
        if folder is None:
            held = tempfile.TemporaryDirectory()
            test.addCleanup(held.cleanup)
            folder = Path(held.name)
        self.folder = folder
        agent = folder / "agent.txt"
        if not agent.exists():
            agent.write_text("autonomy auto\nproviders local\n", encoding="utf-8")
        for patcher in (mock.patch("voice_os.report.load_settings", lambda path=None: _settings(agent)),
                        mock.patch("voice_os.ptt.agent_settings", lambda path=None: _settings(agent))):
            patcher.start()
            test.addCleanup(patcher.stop)
        Shelf.made += 1
        self.audit_path = folder / f"audit-{Shelf.made}.jsonl"
        self.sync_hook: Callable[[], None] | None = None
        self.redact_hook: Callable[[], None] | None = None
        self.store: Store | None = None
        self.log = EffectLog(folder / EFFECTS, redact=self._redact, sync=self._sync)
        self.actor = Actor(Desk(), CancelToken(), audit=AuditLog(self.audit_path), effects=self.log,
                           schedules=folder / "schedules.json", schedule_clock=Clock(ZONE, lambda: NOW),
                           downloads=folder / "Downloads")
        test.addCleanup(self.log.close)
        if store:
            scheduler = self.actor.schedules.scheduler
            assert scheduler is not None
            self.store = Store(folder / "schedules.json", scheduler.clock)
            self.actor.schedules.scheduler = Scheduler(self.store, folder / "Downloads")

    def _sync(self, descriptor: int) -> None:
        os.fsync(descriptor)
        if self.store is not None:
            self.store.inside = True
        hook, self.sync_hook = self.sync_hook, None
        if hook is not None:
            hook()

    def _redact(self, value: Any) -> Any:
        if value == "attempted" and self.redact_hook is not None:
            hook, self.redact_hook = self.redact_hook, None
            hook()
        return redact(value)

    def say(self, *phrases: str) -> str:
        said = ""
        for phrase in phrases:
            said = self.actor.accept(phrase)
        return said

    def seed(self) -> None:
        assert self.say("remind me in twenty minutes to stretch", "approve").startswith("Scheduled. Schedule 1:")
        assert self.say("remind me in thirty minutes to drink water", "approve").startswith("Scheduled. Schedule 2:")

    def kept(self) -> list[str]:
        return [str(item["id"]) for item in json.loads((self.folder / "schedules.json").read_text())["schedules"]]

    def events(self) -> list[dict[str, object]]:
        return [event for event in EffectLog(self.folder / EFFECTS).read() if event.get("capability") == "cancel_schedule"]

    def cancels(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for event in self.events():
            found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
        return found

    def outcome(self, correlation: str) -> str:
        return authz.outcomes(EffectLog(self.folder / EFFECTS).read())[0][correlation]

    def audit_rows(self) -> list[dict[str, Any]]:
        rows = [json.loads(line) for line in self.audit_path.read_text().splitlines() if line.strip()] \
            if self.audit_path.exists() else []
        return [row for row in rows if row.get("capability") == "cancel_schedule"]


def _hold() -> tuple[threading.Event, threading.Event, Callable[[], None]]:
    entered, release = threading.Event(), threading.Event()

    def wait() -> None:
        entered.set()
        release.wait(10)

    return entered, release, wait


def _stop_during(test: unittest.TestCase, shelf: Shelf, entered: threading.Event,
                 release: threading.Event) -> str:
    """Say "cancel schedule one" on a thread of its own; once it is held at ``entered``, say "stop"; then let it go."""
    result: dict[str, str] = {}
    worker = threading.Thread(target=lambda: result.setdefault("said", shelf.say("cancel schedule one")), daemon=True)
    worker.start()
    test.assertTrue(entered.wait(10), "the cancel never reached the point Stop was to come at")
    test.assertEqual(shelf.say("stop"), STOPPED)
    release.set()
    worker.join(20)
    test.assertFalse(worker.is_alive())
    return result["said"]


class StopTimingTests(unittest.TestCase):
    """Stop at each point of a single cancel (the C2 re-check's N6): what the log says must tell them apart."""

    def test_stop_while_its_attempted_is_written_records_cancelled_not_started(self):
        """Stop timing 1, while the cancel's attempted is synced: the cancel never starts. Its events are requested,
        authorized, attempted, cancelled with execution not_started, read as "cancelled"; the schedule is still in the
        file, no audit row is written, and the reply is Stop's word."""
        shelf = Shelf(self)
        shelf.seed()
        entered, release, wait = _hold()
        shelf.sync_hook = wait
        said = _stop_during(self, shelf, entered, release)
        self.assertEqual(said, STOPPED)
        self.assertEqual(shelf.kept(), ["1", "2"])
        self.assertEqual(shelf.audit_rows(), [])
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled"])
        self.assertEqual(shelf.events()[-1]["execution"], "not_started")
        self.assertEqual(shelf.outcome(correlation), "cancelled")

    def test_stop_just_before_the_store_write_records_cancelled_not_started(self):
        """Stop timing 2, inside the grant just before the store write (while the cancel matches its schedule again
        there): nothing is written, so the record says it never started: requested, authorized, attempted, cancelled
        with execution not_started, read as "cancelled"; the file still holds the schedule, no audit row, and the reply
        is Stop's word."""
        shelf = Shelf(self, store=True)
        shelf.seed()
        assert shelf.store is not None
        entered, release, wait = _hold()
        shelf.store.inside = False  # set again by the cancel's own attempted, not by the seeding's writes
        shelf.store.on_read = wait
        said = _stop_during(self, shelf, entered, release)
        self.assertEqual(said, STOPPED)
        self.assertEqual(shelf.kept(), ["1", "2"])
        self.assertEqual(shelf.audit_rows(), [])
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled"])
        self.assertEqual(shelf.events()[-1]["execution"], "not_started")
        self.assertEqual(shelf.outcome(correlation), "cancelled")

    def test_stop_just_after_the_write_landed_records_cancelled_then_its_proof(self):
        """Stop timing 3, after the store's write landed and before it is read back: the schedule is cancelled, and the
        log shows both: requested, authorized, attempted, cancelled, verified, read as "verified" (the proof), with no
        conflict. The file no longer holds the schedule, the audit row says "Cancelled." verified, and the reply is
        today's for a cancelled schedule."""
        shelf = Shelf(self, store=True)
        shelf.seed()
        assert shelf.store is not None
        entered, release, wait = _hold()
        shelf.store.after_write = wait
        said = _stop_during(self, shelf, entered, release)
        self.assertEqual(shelf.kept(), ["2"])
        self.assertEqual(said, CANCELLED_ONE)
        [row] = shelf.audit_rows()
        self.assertEqual((row["outcome"], row["verified"]), ("Cancelled.", True))
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled", "verified"])
        outcomes, conflicts = authz.outcomes(EffectLog(shelf.folder / EFFECTS).read())
        self.assertEqual((outcomes[correlation], conflicts), ("verified", {}))

    def test_stop_while_the_write_is_in_flight_and_then_lands_records_cancelled_then_its_proof(self):
        """Stop while the store's write is in flight (B2 #13's timing), and the write then lands: as timing 3, Stop and
        the proof are both recorded (cancelled, then verified; read as "verified"), and the file, the audit row and the
        reply all say the schedule was cancelled. This is B2 #13's expected sequence under the decision."""
        shelf = Shelf(self, store=True)
        shelf.seed()
        assert shelf.store is not None
        entered, release, wait = _hold()
        shelf.store.before_write = wait
        said = _stop_during(self, shelf, entered, release)
        self.assertEqual(shelf.kept(), ["2"])
        self.assertEqual(said, CANCELLED_ONE)
        [row] = shelf.audit_rows()
        self.assertEqual((row["outcome"], row["verified"]), ("Cancelled.", True))
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled", "verified"])
        self.assertEqual(shelf.outcome(correlation), "verified")


_LOCKER = r"""
import fcntl, os, sys, time
path = sys.argv[1]
fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
sys.stdin.readline()                      # take the lock when the parent says so
fcntl.flock(fd, fcntl.LOCK_EX)
print("locked", flush=True)
sys.stdin.readline()                      # hold it until the parent says so
fcntl.flock(fd, fcntl.LOCK_UN)
print("released", flush=True)
"""


class OtherProcessTests(unittest.TestCase):
    """The effect log's lock (effects.jsonl.lock) held by another process while a schedule is cancelled: C2's bounded
    wait (authgate.LOCK_WAIT), and no effect without its attempted."""

    def _locker(self, shelf: Shelf) -> subprocess.Popen[str]:
        locker = subprocess.Popen([sys.executable, "-c", _LOCKER, str(shelf.folder / f"{EFFECTS}.lock")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (locker.kill(), locker.wait()))
        return locker

    def _lock(self, locker: subprocess.Popen[str]) -> None:
        assert locker.stdin is not None and locker.stdout is not None
        locker.stdin.write("lock\n")
        locker.stdin.flush()
        self.assertEqual(locker.stdout.readline().strip(), "locked")

    def _bounded(self, shelf: Shelf, locker: subprocess.Popen[str]) -> tuple[str, float]:
        """Say "cancel schedule one" on a thread of its own and wait for it at most 10 s (C2 bounds a write's wait to
        LOCK_WAIT, 0.2 s): what it said and how long it took. A cancel still waiting then fails the test, after the lock
        is let go so nothing is left hanging."""
        result: dict[str, str] = {}
        began = time.monotonic()
        worker = threading.Thread(target=lambda: result.setdefault("said", shelf.say("cancel schedule one")),
                                  daemon=True)
        worker.start()
        worker.join(10)
        took = time.monotonic() - began
        if worker.is_alive():
            self._unlock(locker)
            worker.join(10)
            self.fail("the cancel waited on the other process's lock: C2's wait is bounded")
        return result["said"], took

    def _unlock(self, locker: subprocess.Popen[str]) -> None:
        assert locker.stdin is not None and locker.stdout is not None
        locker.stdin.write("release\n")
        locker.stdin.flush()
        self.assertEqual(locker.stdout.readline().strip(), "released")

    def test_a_lock_held_for_the_whole_cancel_refuses_it_within_the_bounded_wait(self):
        """The lock is held by another process before "cancel schedule one": the decision's record cannot be written
        within the bounded wait, so nothing is attempted: the reply is C2's sentence, it comes within a few times
        LOCK_WAIT, the schedule is still in the file, and once the other process lets go the events kept back reach the
        file in order (requested, denied for unrecorded), read as "not_attempted", never as done."""
        shelf = Shelf(self)
        shelf.seed()
        locker = self._locker(shelf)
        self._lock(locker)
        said, took = self._bounded(shelf, locker)
        self.assertEqual(said, UNRECORDED)
        self.assertLess(took, max(5.0, 20 * LOCK_WAIT), "the cancel waited on the other process")
        self.assertEqual(shelf.kept(), ["1", "2"])
        self.assertEqual(shelf.cancels(), {}, "an event was written while another process held the lock")
        self._unlock(locker)
        self.assertTrue(shelf.log.flush())
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events, ["requested", "denied"])
        self.assertEqual(shelf.events()[-1]["reason"], "unrecorded")
        self.assertEqual(shelf.outcome(correlation), "not_attempted")
        self.assertEqual(shelf.audit_rows(), [])

    def test_a_lock_taken_as_the_attempt_is_written_stops_the_cancel_before_it_starts(self):
        """The other process takes the lock just as the cancel's attempted is to be written (after its grant): the
        attempted cannot be made durable within the bounded wait, so the cancel never starts: C2's sentence, the schedule
        still in the file, no audit row; once the lock is free the kept events reach the file, ending failed for
        unrecorded with execution not_started, read as "failed", never completed or verified."""
        shelf = Shelf(self)
        shelf.seed()
        locker = self._locker(shelf)
        shelf.redact_hook = lambda: self._lock(locker)
        said, took = self._bounded(shelf, locker)
        self.assertEqual(said, UNRECORDED)
        self.assertLess(took, max(5.0, 20 * LOCK_WAIT))
        self.assertEqual(shelf.kept(), ["1", "2"])
        self.assertEqual(shelf.audit_rows(), [])
        self._unlock(locker)
        self.assertTrue(shelf.log.flush())
        [(correlation, events)] = shelf.cancels().items()
        self.assertEqual(events[:2], ["requested", "authorized"])
        self.assertEqual(events[-1], "failed")
        self.assertNotIn("completed", events)
        self.assertNotIn("verified", events)
        failed = shelf.events()[-1]
        self.assertEqual((failed["reason"], failed["execution"]), ("unrecorded", "not_started"))
        self.assertEqual(shelf.outcome(correlation), "failed")


# The child of a crash test: an actor on the parent's folder (its schedule file and effect log) that says "cancel
# schedule one" and, at the point named by argv[2], says so on stdout and waits to be killed.
_CHILD = r"""
import os, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
folder, point = Path(sys.argv[1]), sys.argv[2]
from tests.test_m1 import Desk
from voice_os.audit import AuditLog, redact
from voice_os.authgate import EffectLog
from voice_os.cancel import CancelToken
from voice_os.ptt import Actor
from voice_os.report import load_settings
from voice_os.schedules import Clock, ScheduleBook, Scheduler
settings = lambda path=None: load_settings(folder / "agent.txt")
mock.patch("voice_os.report.load_settings", settings).start()
mock.patch("voice_os.ptt.agent_settings", settings).start()
zone = timezone(timedelta(hours=2), "TZT")
now = datetime(2026, 11, 18, 9, 0, tzinfo=zone)

def wait_for_kill(word):
    print(word, flush=True)
    time.sleep(60)

def sync(descriptor):
    os.fsync(descriptor)
    if point == "after-attempted":
        wait_for_kill("attempted")

class Store(ScheduleBook):
    def save(self):
        super().save()
        if point == "after-write":
            wait_for_kill("written")

log = EffectLog(folder / "effects.jsonl", redact=redact, sync=sync)
actor = Actor(Desk(), CancelToken(), audit=AuditLog(folder / "audit-child.jsonl"), effects=log,
              schedules=folder / "schedules.json", schedule_clock=Clock(zone, lambda: now),
              downloads=folder / "Downloads")
clock = actor.schedules.scheduler.clock
actor.schedules.scheduler = Scheduler(Store(folder / "schedules.json", clock), folder / "Downloads")
print("ready", flush=True)
print(actor.accept("cancel schedule one"), flush=True)
print("ended", flush=True)
"""


class CrashTests(unittest.TestCase):
    """A crash in the middle of a cancel: the child process that runs it is killed (SIGKILL) after its attempted is
    written and before its end event, once before the store write and once after it; then a new actor on the same
    state folder reads the log."""

    def _crash(self, point: str, marker: str) -> tuple[Shelf, str]:
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        folder = Path(held.name)
        seeding = Shelf(self, folder)
        seeding.seed()
        seeding.log.close()
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(SRC), str(ROOT)])}
        child = subprocess.Popen([sys.executable, "-c", _CHILD, str(folder), point], cwd=ROOT, env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (child.kill(), child.wait()))
        assert child.stdout is not None
        seen: list[str] = []
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            line = child.stdout.readline()
            if not line:
                break
            seen.append(line.strip())
            if line.strip() == marker:
                break
        if seen[-1:] != [marker]:
            child.kill()
            child.wait(10)
            assert child.stderr is not None
            self.fail(f"the child did not reach {marker}: {seen} {child.stderr.read()[-800:]}")
        child.send_signal(signal.SIGKILL)
        child.wait(10)  # reaped: a dead writer, never taken for a live one
        before = [event for event in EffectLog(folder / EFFECTS).read() if event.get("capability") == "cancel_schedule"]
        [correlation] = {str(event["correlation_id"]) for event in before}
        self.assertEqual([event["event"] for event in before], ["requested", "authorized", "attempted"])
        after = Shelf(self, folder)  # a new actor, and so a new gateway, on the same state folder
        return after, correlation

    def _assert_whole(self, shelf: Shelf, expected: list[str]) -> None:
        text = (shelf.folder / "schedules.json").read_text(encoding="utf-8")
        data = json.loads(text)  # whole: never a torn file
        self.assertEqual([str(item["id"]) for item in data["schedules"]], expected)
        self.assertEqual([path.name for path in shelf.folder.glob(".schedules.json.*")], [])

    def test_a_crash_after_the_attempted_and_before_the_write_reads_as_unknown_never_as_not_done(self):
        """Crash before the store write: the file is whole and still holds both schedules; the new gateway records the
        dead writer's attempt as recovered_unknown, so the cancel reads "unknown" (it may have happened), never
        not_attempted, failed or cancelled, which would read as not done; the new actor lists both schedules."""
        shelf, correlation = self._crash("after-attempted", "attempted")
        self._assert_whole(shelf, ["1", "2"])
        self.assertEqual(shelf.cancels()[correlation], ["requested", "authorized", "attempted", "recovered_unknown"])
        self.assertEqual(shelf.outcome(correlation), "unknown")
        listing = shelf.say("what is scheduled")
        self.assertTrue(listing.startswith("2 scheduled."), listing)

    def test_a_crash_after_the_write_and_before_the_end_reads_as_unknown_and_the_file_is_whole(self):
        """Crash after the store write landed and before its end event: the file is whole and holds only schedule 2;
        the cancel reads "unknown" (recovered_unknown), never as not done; the new actor lists only schedule 2, as the
        file holds."""
        shelf, correlation = self._crash("after-write", "written")
        self._assert_whole(shelf, ["2"])
        self.assertEqual(shelf.cancels()[correlation], ["requested", "authorized", "attempted", "recovered_unknown"])
        self.assertEqual(shelf.outcome(correlation), "unknown")
        listing = shelf.say("what is scheduled")
        self.assertTrue(listing.startswith("1 scheduled. Schedule 2:"), listing)


if __name__ == "__main__":
    unittest.main()
