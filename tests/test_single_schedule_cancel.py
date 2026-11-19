"""Cancelling one named schedule: ("actor", "cancel_schedule"), a tier-1 gateway decision that asks nothing (GATE-2 E8).

Ahmad's brief: "Add regression cases for: 1. Existing schedule. 2. Nonexistent schedule. 3. Already-cancelled schedule.
4. Cancellation failure. 5. Authorization denial. 6. Cancellation interrupted by Stop. Verify that audit records
distinguish requested, attempted, completed, failed, and cancelled outcomes. Preserve existing user-facing behavior unless
the security contract requires an explicit change."

His five outcome names, as the code records them:

- requested: the effect log's ``requested`` (and, for a decision that refuses, the approvals trail's ``blocked`` or
  ``previewed``; a tier-1 cancel that is allowed asks nothing, so it writes no question to the trail);
- attempted: ``attempted``, written and synced before the schedule file is touched (C2: no attempted, no effect);
- completed: ``completed`` then ``verified`` (the file read back no longer holds the schedule), with the audit row
  ``cancel_schedule`` "Cancelled." verified true;
- failed: ``failed`` (the cancel did not happen), with the audit row "It was not cancelled." verified false;
- cancelled: ``cancelled`` (Stop came: "not_started" before the effect, "cancelled" while it ran);
- and a refusal before any of it: ``requested`` then ``denied`` with its reason (read_only, dry_run, stopped,
  unrecorded).

Everything runs in a temporary folder: the schedule file, the audit log, the effect log (an ``EffectLog`` on disk, read
back from its file) and the approvals trail; the wall clock is fixed. The schedules are made by voice and "approve", and
cancelled by voice. Where a disk is made to fail, block or race, it is the effect log's own ``sync`` (a constructor
argument), a folder's permissions, or a schedule store built from the public ``ScheduleBook`` and ``Scheduler``.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from unittest import mock

from tests.test_m1 import Desk
from voice_os import authz
from voice_os.audit import AuditLog, redact
from voice_os.report import load_settings as _settings
from voice_os.authgate import UNRECORDED, EffectLog
from voice_os.cancel import CancelToken
from voice_os.ptt import Actor
from voice_os.schedules import Clock, ScheduleBook, Scheduler

ZONE = timezone(timedelta(hours=2), "TZT")
NOW = datetime(2026, 11, 18, 9, 0, tzinfo=ZONE)
# Today's words, pinned where they are right.
CANCELLED_ONE = "Cancelled schedule 1: remind you: stretch, today at 9:20 AM."
NO_MATCH = "No schedule matches that. Say what is scheduled to hear them."
ONLY_TWO = "1 scheduled. Schedule 2: remind you: drink water, today at 9:30 AM."
BOTH = ("2 scheduled. Schedule 1: remind you: stretch, today at 9:20 AM. Schedule 2: remind you: drink water, today "
        "at 9:30 AM.")
STOPPED = "Stopped."
DONE = ["requested", "authorized", "attempted", "completed", "verified"]


class Box:
    """An actor with a schedule file, a fixed clock, an effect log on disk and an approvals trail, all in ``folder``.
    ``sync_hook`` and ``redact_hook`` run once, when armed: at the next synced write of the effect log (an
    ``attempted``), and when the next event naming cancel_schedule is written (its ``requested``)."""

    made = 0

    def __init__(self, test: unittest.TestCase, folder: Path | None = None, **modes: bool) -> None:
        if folder is None:
            held = tempfile.TemporaryDirectory()
            test.addCleanup(held.cleanup)
            folder = Path(held.name)
        self.folder = folder
        # No setting is read from the repository's config/agent.txt: a file of this folder, which sends nothing.
        agent = folder / "agent.txt"
        if not agent.exists():
            agent.write_text("autonomy auto\nproviders local\n", encoding="utf-8")
        for patcher in (mock.patch("voice_os.report.load_settings", lambda path=None: _settings(agent)),
                        mock.patch("voice_os.ptt.agent_settings", lambda path=None: _settings(agent))):
            patcher.start()
            test.addCleanup(patcher.stop)
        Box.made += 1
        self.effects_path = folder / f"effects-{Box.made}.jsonl"
        self.audit_path = folder / f"audit-{Box.made}.jsonl"
        self.trail_path = folder / f"approvals-{Box.made}.jsonl"
        self.sync_hook: Callable[[], None] | None = None
        self.redact_hook: Callable[[], None] | None = None
        self.sync_fails = False
        self.log = EffectLog(self.effects_path, redact=self._redact, sync=self._sync)
        self.actor = Actor(Desk(), CancelToken(), audit=AuditLog(self.audit_path), effects=self.log,
                           schedules=folder / "schedules.json", schedule_clock=Clock(ZONE, lambda: NOW),
                           downloads=folder / "Downloads", approvals_log=self.trail_path, **modes)
        self.heard: list[str] = []
        self.actor.notify = self.heard.append

    def _sync(self, descriptor: int) -> None:
        hook, self.sync_hook = self.sync_hook, None
        if hook is not None:
            hook()
        if self.sync_fails:
            raise OSError(5, "Input/output error")
        os.fsync(descriptor)

    def _redact(self, value: Any) -> Any:
        if value == "cancel_schedule" and self.redact_hook is not None:
            hook, self.redact_hook = self.redact_hook, None
            hook()
        return redact(value)

    def say(self, *phrases: str) -> str:
        said = ""
        for phrase in phrases:
            said = self.actor.accept(phrase)
        return said

    def seed(self) -> None:
        """Two schedules, made by voice and approve: 1 (stretch, 9:20) and 2 (drink water, 9:30)."""
        assert self.say("remind me in twenty minutes to stretch", "approve").startswith("Scheduled. Schedule 1:")
        assert self.say("remind me in thirty minutes to drink water", "approve").startswith("Scheduled. Schedule 2:")

    # What the files hold.

    def kept(self) -> list[str]:
        """The schedule ids the file holds."""
        return [str(item["id"]) for item in json.loads((self.folder / "schedules.json").read_text())["schedules"]]

    def cancels(self) -> dict[str, list[str]]:
        """Each cancel_schedule action in the effect log (its correlation id) and its events, in the order written."""
        found: dict[str, list[str]] = {}
        for event in self.log.read():
            if event.get("capability") == "cancel_schedule":
                found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
        return found

    def cancel_events(self) -> list[dict[str, object]]:
        return [event for event in self.log.read() if event.get("capability") == "cancel_schedule"]

    def audit_rows(self) -> list[dict[str, Any]]:
        if not self.audit_path.exists():
            return []
        rows = [json.loads(line) for line in self.audit_path.read_text().splitlines() if line.strip()]
        return [row for row in rows if row.get("capability") == "cancel_schedule"]

    def trail(self) -> list[dict[str, Any]]:
        if not self.trail_path.exists():
            return []
        lines = [json.loads(line) for line in self.trail_path.read_text().splitlines() if line.strip()]
        return [line for line in lines if line.get("capability") == "cancel_schedule"]


class _HeldBook(ScheduleBook):
    """The schedule file's store, whose next write can be held (it waits on ``release`` after setting ``entered``,
    while the test presses Stop, then writes as the real store does) or lost (``lose``: it returns as if written, and
    the disk keeps the old file, as a write a failing disk drops)."""

    def __init__(self, path: Path, clock: Clock) -> None:
        super().__init__(path, clock)
        self.hold: tuple[threading.Event, threading.Event] | None = None
        self.lose = False

    def save(self) -> None:
        hold, self.hold = self.hold, None
        if hold is not None:
            entered, release = hold
            entered.set()
            release.wait(10)
        if self.lose:
            return
        super().save()


def _store(box: Box) -> _HeldBook:
    """Give the actor's schedules a store of the same file that a test can hold or make lose its next write."""
    scheduler = box.actor.schedules.scheduler
    assert scheduler is not None
    book = _HeldBook(box.folder / "schedules.json", scheduler.clock)
    box.actor.schedules.scheduler = Scheduler(book, box.folder / "Downloads")
    return book


def _on_thread(work: Callable[[], str]) -> tuple[threading.Thread, dict[str, str]]:
    result: dict[str, str] = {}
    worker = threading.Thread(target=lambda: result.setdefault("said", work()), daemon=True)
    worker.start()
    return worker, result


def _hold() -> tuple[threading.Event, threading.Event, Callable[[], None]]:
    entered, release = threading.Event(), threading.Event()

    def wait() -> None:
        entered.set()
        release.wait(10)

    return entered, release, wait


class ExistingScheduleTests(unittest.TestCase):
    def test_an_existing_schedule_is_cancelled_and_recorded_requested_to_verified(self):
        """1. Existing schedule: "cancel schedule one" is said back as today ("Cancelled schedule 1: ..."), the file no
        longer holds it and still holds schedule 2; the effect log has one action, requested, authorized, attempted,
        completed, verified (tier 1, effect level), read as "verified"; one audit row names the schedule and the
        decision, "Cancelled.", verified; nothing was asked, so the approvals trail holds no question for it."""
        box = Box(self)
        box.seed()
        self.assertEqual(box.say("cancel schedule one"), CANCELLED_ONE)
        self.assertEqual(box.kept(), ["2"])
        self.assertEqual(box.say("what is scheduled"), ONLY_TWO)
        [(correlation, events)] = box.cancels().items()
        self.assertEqual(events, DONE)
        by_name = {str(event["event"]): event for event in box.cancel_events()}
        self.assertEqual({event["tier"] for event in box.cancel_events()}, {1})
        self.assertEqual({event["owner"] for event in box.cancel_events()}, {"actor"})
        self.assertEqual((by_name["attempted"]["execution"], by_name["completed"]["execution"]), ("started", "returned"))
        self.assertEqual((by_name["verified"]["verification"], by_name["verified"]["verify_level"]), ("proved", "effect"))
        outcomes, conflicts = authz.outcomes(box.log.read())
        self.assertEqual((outcomes[correlation], conflicts), ("verified", {}))
        [row] = box.audit_rows()
        self.assertEqual((row["arguments"], row["outcome"], row["verified"], row["approval"], row["tier"]),
                         ({"schedule": "1", "decision": correlation}, "Cancelled.", True, "not_required", 1))
        self.assertEqual(box.trail(), [])


class NoSuchScheduleTests(unittest.TestCase):
    def test_a_schedule_that_does_not_exist_is_said_and_nothing_is_recorded_as_done(self):
        """2. Nonexistent schedule: "cancel schedule seven" is said back as today; nothing was formed to authorise, so
        no cancel action is in the effect log (no attempted, no verified), no audit row claims a cancellation, and
        the file is unchanged byte for byte."""
        box = Box(self)
        box.seed()
        before = (box.folder / "schedules.json").read_bytes()
        self.assertEqual(box.say("cancel schedule seven"), NO_MATCH)
        self.assertEqual((box.folder / "schedules.json").read_bytes(), before)
        self.assertEqual(box.cancels(), {})
        self.assertEqual(box.audit_rows(), [])
        self.assertEqual(box.say("what is scheduled"), BOTH)

    def test_a_schedule_already_cancelled_is_not_cancelled_again(self):
        """3. Already-cancelled schedule, said again: the second "cancel schedule one" is said back as today (no
        schedule matches), and adds no cancel action, no audit row and no change to the file."""
        box = Box(self)
        box.seed()
        self.assertEqual(box.say("cancel schedule one"), CANCELLED_ONE)
        before = (box.folder / "schedules.json").read_bytes()
        self.assertEqual(box.say("cancel schedule one"), NO_MATCH)
        self.assertEqual(len(box.cancels()), 1)
        self.assertEqual(len(box.audit_rows()), 1)
        self.assertEqual((box.folder / "schedules.json").read_bytes(), before)

    def test_two_cancels_of_one_schedule_record_one_cancellation(self):
        """3. Already-cancelled schedule, by a cancel that came first: two "cancel schedule one" are said at once (the
        first waits while its attempted is written). Only one of them cancelled the schedule; the other changed
        nothing, so exactly one reply says it cancelled schedule 1, one audit row is "Cancelled." verified, and one
        action reads "verified" (RFC-01 C2: outcomes are what was proved; a no-op is never verified)."""
        box = Box(self)
        box.seed()
        entered, release, wait = _hold()
        box.sync_hook = wait
        worker, first = _on_thread(lambda: box.say("cancel schedule one"))
        self.assertTrue(entered.wait(10))
        second = box.say("cancel schedule one")
        release.set()
        worker.join(20)
        replies = [first["said"], second]
        self.assertEqual(box.kept(), ["2"])
        self.assertEqual(sum(reply.startswith("Cancelled schedule 1") for reply in replies), 1, replies)
        rows = [row for row in box.audit_rows() if row["verified"] and row["arguments"]["schedule"] == "1"]
        self.assertEqual(len(rows), 1, box.audit_rows())
        outcomes = authz.outcomes(box.log.read())[0]
        self.assertEqual(sum(outcomes[correlation] == "verified" for correlation in box.cancels()), 1, box.cancels())


class FailureTests(unittest.TestCase):
    def _fail_the_write(self, box: Box) -> str:
        """Say "cancel schedule one" while the schedule file's folder cannot be written (a real failed write)."""
        os.chmod(box.folder, 0o500)
        try:
            return box.say("cancel schedule one")
        finally:
            os.chmod(box.folder, 0o700)

    def test_a_failed_write_is_said_and_the_schedule_stays_kept(self):
        """4. Cancellation failure, what the person hears and the audit row: the write fails; the reply says so as
        today, the schedule is still in the file and still listed, and the audit row says it was not cancelled."""
        box = Box(self)
        box.seed()
        said = self._fail_the_write(box)
        self.assertEqual(said, "I could not change the schedules: Permission denied.")
        self.assertEqual(box.kept(), ["1", "2"])
        self.assertEqual(box.say("what is scheduled"), BOTH)
        [row] = box.audit_rows()
        self.assertEqual((row["outcome"], row["verified"]), ("It was not cancelled.", False))

    def test_a_failed_write_is_recorded_failed_not_completed(self):
        """4. Cancellation failure, the effect log: the cancel did not happen, so its action ends "failed" after its
        attempted: requested, authorized, attempted, failed, read as "failed"; never "completed", which reads as
        done (RFC-01 C2: outcomes are what was proved; the brief: a failure is not recorded as completed)."""
        box = Box(self)
        box.seed()
        self._fail_the_write(box)
        [(correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "failed"])
        self.assertEqual(authz.outcomes(box.log.read())[0][correlation], "failed")

    def test_a_write_that_did_not_reach_the_disk_is_not_verified(self):
        """4. Cancellation failure that the read-back finds: the store's write returns but the disk still holds the
        schedule; the reply says it could not confirm it, the audit row says it was not cancelled, and the action is
        completed then verification_failed, read as "verification_failed": never "verified" (C2: only what the
        capability's own check proved)."""
        box = Box(self)
        box.seed()
        _store(box).lose = True
        said = box.say("cancel schedule one")
        self.assertEqual(said, "I could not confirm that: schedules.json still holds schedule 1.")
        self.assertEqual(box.kept(), ["1", "2"])
        [row] = box.audit_rows()
        self.assertEqual((row["outcome"], row["verified"]), ("It was not cancelled.", False))
        [(correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "completed", "verification_failed"])
        self.assertEqual(authz.outcomes(box.log.read())[0][correlation], "verification_failed")


class DenialTests(unittest.TestCase):
    """5. Authorisation denial for a tier-1 action: the mode, an effect log that cannot record, and Stop first."""

    def _restricted(self, **mode: bool) -> Box:
        made = Box(self)
        made.seed()
        return Box(self, folder=made.folder, **mode)

    def test_read_only_mode_refuses_and_records_the_refusal(self):
        """5. Denial, read-only mode: said as today; the gateway records requested then denied for read_only (no grant,
        no attempted), the approvals trail has its "blocked" line, the file is unchanged and no audit row claims a
        cancellation."""
        box = self._restricted(read_only=True)
        self.assertEqual(box.say("cancel schedule one"), "Read only mode will not cancel schedules.")
        [(_correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "denied"])
        denied = box.cancel_events()[-1]
        self.assertEqual((denied["reason"], denied["verdict"], denied["authorization"]), ("read_only", "block", "refused"))
        self.assertEqual([(line["event"], line.get("reason")) for line in box.trail()], [("blocked", "read_only")])
        self.assertEqual(box.kept(), ["1", "2"])
        self.assertEqual(box.audit_rows(), [])

    def test_a_dry_run_previews_and_records_the_preview(self):
        """5. Denial, dry-run mode: said as today; requested then denied for dry_run (verdict preview), the trail's
        "previewed" line, the file unchanged."""
        box = self._restricted(dry_run=True)
        self.assertEqual(box.say("cancel schedule one"), "This is a dry run, so I cancelled no schedule.")
        [(_correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "denied"])
        denied = box.cancel_events()[-1]
        self.assertEqual((denied["reason"], denied["verdict"]), ("dry_run", "preview"))
        self.assertEqual([(line["event"], line.get("reason")) for line in box.trail()], [("previewed", "dry_run")])
        self.assertEqual(box.kept(), ["1", "2"])
        self.assertEqual(box.audit_rows(), [])

    def test_an_effect_log_that_cannot_record_stops_the_cancel_before_it_starts(self):
        """5. Denial, C2's unrecorded rule: the attempted cannot be made durable (the disk fails its fsync), so the
        cancel never starts: C2's sentence is said, the file still holds the schedule, the action ends failed, not
        started, for that reason, and no audit row is written. While the disk still fails, the next cancel is refused
        before anything is attempted."""
        box = Box(self)
        box.seed()
        box.sync_fails = True
        self.assertEqual(box.say("cancel schedule one"), UNRECORDED)
        self.assertEqual(box.kept(), ["1", "2"])
        self.assertEqual(box.audit_rows(), [])
        [(_correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "failed"])
        failed = box.cancel_events()[-1]
        self.assertEqual((failed["reason"], failed["execution"]), ("unrecorded", "not_started"))
        self.assertEqual(box.say("cancel schedule two"), UNRECORDED)
        self.assertEqual(box.kept(), ["1", "2"])
        later = list(box.cancels().values())[1:]
        self.assertTrue(later and all("attempted" not in events for events in later), box.cancels())

    def test_stop_before_the_decision_refuses_the_cancel(self):
        """5. Denial, Stop before the decision: Stop is said while the cancel is being decided (its requested is being
        written); no grant is issued after it: requested then denied for "stopped", the trail's "blocked" line, the
        reply is Stop's word, and the file still holds the schedule."""
        box = Box(self)
        box.seed()
        entered, release, wait = _hold()
        box.redact_hook = wait
        worker, result = _on_thread(lambda: box.say("cancel schedule one"))
        self.assertTrue(entered.wait(10))
        self.assertEqual(box.say("stop"), STOPPED)
        release.set()
        worker.join(20)
        self.assertEqual(result["said"], STOPPED)
        self.assertEqual(box.kept(), ["1", "2"])
        [(_correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "denied"])
        self.assertEqual(box.cancel_events()[-1]["reason"], "stopped")
        self.assertEqual([(line["event"], line.get("reason")) for line in box.trail()], [("blocked", "stopped")])
        self.assertEqual(box.audit_rows(), [])


class StopTests(unittest.TestCase):
    """6. Cancellation interrupted by Stop."""

    def test_stop_while_the_attempt_is_recorded_keeps_the_schedule(self):
        """6. Stop before the effect: Stop is said while the cancel's attempted is being written; the cancel does not
        start: the reply is Stop's word, the file still holds the schedule, the action ends cancelled, not started,
        and no audit row claims a cancellation."""
        box = Box(self)
        box.seed()
        entered, release, wait = _hold()
        box.sync_hook = wait
        worker, result = _on_thread(lambda: box.say("cancel schedule one"))
        self.assertTrue(entered.wait(10))
        self.assertEqual(box.say("stop"), STOPPED)
        release.set()
        worker.join(20)
        self.assertEqual(result["said"], STOPPED)
        self.assertEqual(box.kept(), ["1", "2"])
        [(_correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled"])
        self.assertEqual(box.cancel_events()[-1]["execution"], "not_started")
        self.assertEqual(box.audit_rows(), [])

    def test_stop_while_the_schedule_file_is_written_is_recorded_cancelled(self):
        """6. Stop during the effect: the store's write is held while Stop is said, then finishes. Stop came while the
        action ran, so its record says so ("cancelled" after its attempted, as an action Stop ends while it runs is,
        voice_os.cancel.Ended, the C2 review's M1), and the write that then landed is proved by its read-back
        ("verified" after it: the coordinator's N6 decision), so the log tells it apart from a cancel that never ran
        and reads "verified"; what the reply and the audit row say agrees with the file."""
        box = Box(self)
        box.seed()
        book = _store(box)
        entered, release, _wait = _hold()
        book.hold = (entered, release)
        worker, result = _on_thread(lambda: box.say("cancel schedule one"))
        self.assertTrue(entered.wait(10))
        self.assertEqual(box.say("stop"), STOPPED)
        release.set()
        worker.join(20)
        gone = "1" not in box.kept()
        [row] = box.audit_rows()
        self.assertEqual(row["verified"], gone)
        self.assertEqual(result["said"].startswith("Cancelled schedule 1") or result["said"] == STOPPED, True,
                         result["said"])
        if not gone:
            self.assertFalse(result["said"].startswith("Cancelled"), result["said"])
        [(correlation, events)] = box.cancels().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled", "verified"] if gone
                         else ["requested", "authorized", "attempted", "cancelled"])
        self.assertEqual(authz.outcomes(box.log.read())[0][correlation], "verified" if gone else "cancelled")


if __name__ == "__main__":
    unittest.main()
