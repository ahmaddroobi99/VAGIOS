"""Phase 12, first slice: schedules and a download trigger that live inside Voice OS (voice_os.schedules).

Everything here runs on a fake wall clock (a fixed zone, so no test depends on this computer's time zone) and in
temporary folders: the schedule file, the audit log and the Downloads folder the trigger watches. Nothing reaches
cron, systemd, the real home folder or a real window.
"""

from __future__ import annotations

import json
import os
import stat
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from tests.test_controls import _actor
from tests.test_windows import WindowDesk
from tests.test_browse import BrowserScreen
from voice_os import fuzzy
from voice_os import schedules as sched
from voice_os.cancel import CancelToken
from voice_os.schedules import Clock, keep_ticking

ZONE = timezone(timedelta(hours=-7), "MST")
# Sunday, November 8, 2026, 2:32 PM.
SUNDAY = datetime(2026, 11, 8, 14, 32, tzinfo=ZONE)


class Wall:
    """The wall clock the schedules read; tests move it."""

    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment

    def move(self, **delta: float) -> None:
        self.moment += timedelta(**delta)


def _book(folder: Path) -> list[dict]:
    return json.loads((folder / "schedules.json").read_text(encoding="utf-8"))["schedules"]


class Scheduled:
    """An actor with a schedule file, a fake wall clock and its own Downloads folder; what it says unasked is kept."""

    def __init__(self, folder: Path | None = None, *, moment: datetime = SUNDAY, windows: bool = False, desk=None,
                 zone=ZONE, **kwargs) -> None:
        self.folder = folder or Path(tempfile.mkdtemp())
        self.downloads = self.folder / "Downloads"
        self.downloads.mkdir(exist_ok=True)
        self.wall = Wall(moment)
        self.desk = WindowDesk() if windows else desk
        extra = {"screen": BrowserScreen(self.desk, {})} if windows else {}
        self.actor = _actor(self.desk, schedules=self.folder / "schedules.json", schedule_clock=Clock(zone, self.wall),
                            downloads=self.downloads, **extra, **kwargs)
        self.heard: list[str] = []
        self.actor.notify = self.heard.append

    def say(self, *phrases: str) -> str:
        said = ""
        for phrase in phrases:
            said = self.actor.accept(phrase)
        return said

    def tick(self) -> list[str]:
        before = len(self.heard)
        self.actor.tick_schedules()
        return self.heard[before:]


class CreateTests(unittest.TestCase):
    def test_a_reminder_in_twenty_minutes_says_exactly_when_and_is_kept_only_after_approve(self):
        box = Scheduled()
        self.assertEqual(box.say("remind me in twenty minutes to stretch"),
                         "At 2:52 PM today, in 20 minutes, I would remind you: stretch. Schedules run only while "
                         "Voice OS runs. Say approve to schedule it, or reject.")
        self.assertFalse((box.folder / "schedules.json").exists())
        self.assertEqual(box.say("approve"), "Scheduled. Schedule 1: remind you: stretch, today at 2:52 PM.")
        path = box.folder / "schedules.json"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        [kept] = _book(box.folder)
        self.assertEqual((kept["id"], kept["action"], kept["what"], kept["enabled"]), ("1", "say", "stretch", True))
        self.assertEqual(kept["when"], {"kind": "after", "at": "2026-11-08T14:52:00-07:00", "seconds": 1200, "event": ""})
        self.assertEqual((kept["created_at"], kept["next_run"], kept["last_run"]),
                         ("2026-11-08T14:32:00-07:00", "2026-11-08T14:52:00-07:00", ""))
        # The step is logged, verified from the file, at tier 1; what you asked to be reminded of is not logged.
        record = box.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                         ("create_schedule", 1, "spoken", True))
        self.assertEqual(record["arguments"], {"schedule": "1", "action": "say", "when": "after"})
        self.assertNotIn("stretch", json.dumps(box.actor.runtime.audit.records))
        self.assertNotIn("stretch", json.dumps(list(box.actor.approvals.history)))

    def test_reject_or_another_command_keeps_nothing(self):
        box = Scheduled()
        box.say("every weekday at nine read my notes")
        self.assertEqual(box.say("reject"), "Rejected. Nothing ran.")
        self.assertFalse((box.folder / "schedules.json").exists())
        self.assertEqual(box.say("approve"), "There is nothing to approve.")
        self.assertFalse((box.folder / "schedules.json").exists())

    def test_every_weekday_at_nine_starts_on_the_next_weekday_and_an_unknown_phrase_is_only_said(self):
        box = Scheduled()
        self.assertEqual(box.say("every weekday at nine read my notes"),
                         "Every weekday at 9:00 AM, starting tomorrow, I would remind you: read my notes. That is "
                         "not a command I know, so it would only be said. Schedules run only while Voice OS runs. "
                         "Say approve to schedule it, or reject.")
        self.assertEqual(box.say("approve"),
                         "Scheduled. Schedule 1: remind you: read my notes, every weekday at 9:00 AM, the next one "
                         "tomorrow.")
        [kept] = _book(box.folder)
        self.assertEqual(kept["when"], {"kind": "weekdays", "at": "09:00", "seconds": 0, "event": ""})
        self.assertEqual(kept["next_run"], "2026-11-09T09:00:00-07:00")
        # On a Friday evening the next weekday is Monday.
        friday = Scheduled(moment=datetime(2026, 11, 13, 18, 0, tzinfo=ZONE))
        self.assertTrue(friday.say("every weekday at nine read my notes").startswith(
            "Every weekday at 9:00 AM, starting on Monday, I would remind you: read my notes."))

    def test_a_command_is_a_task_and_the_preview_says_whether_it_will_ask_then(self):
        box = Scheduled(windows=True)
        self.assertEqual(box.say("at nine pm maximize firefox"),
                         "At 9:00 PM today, I would run: maximize firefox. It runs without asking, as when you say "
                         "it. Schedules run only while Voice OS runs. Say approve to schedule it, or reject.")
        box.say("reject")
        self.assertEqual(box.say("every day at nine thirty pm close vs code"),
                         "Every day at 9:30 PM, starting today, I would run: close vs code. It will ask you to say "
                         "approve each time, before it runs. Schedules run only while Voice OS runs. Say approve to "
                         "schedule it, or reject.")
        box.say("approve")
        [kept] = _book(box.folder)
        self.assertEqual((kept["action"], kept["what"], kept["when"]["kind"], kept["when"]["at"]),
                         ("run", "close vs code", "daily", "21:30"))

    def test_refused_and_tier_four_phrases_and_the_answer_words_are_never_scheduled(self):
        box = Scheduled()
        refusals = {
            "every day at nine run sudo apt update":
                "I cannot schedule that. I will not run system commands. Voice OS has no shell.",
            "in ten minutes format the disk": "I cannot schedule that. I will not format a disk.",
            "every day at nine approve": "I will not schedule approve: a schedule never answers for you.",
            "at five pm approve submit": "I will not schedule approve submit: a schedule never answers for you.",
            "every day at nine remind me in five minutes to stretch": "A schedule cannot set up another schedule.",
        }
        for phrase, said in refusals.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(box.say(phrase), said)
                self.assertIsNone(box.actor.approvals.current)
        self.assertFalse((box.folder / "schedules.json").exists())

    def test_a_time_that_cannot_be_read_is_asked_for_and_nothing_is_kept(self):
        box = Scheduled()
        self.assertEqual(box.say("remind me in zero minutes to stretch"),
                         "Say when, such as remind me in 20 minutes to stretch, or every weekday at 9 read my notes.")
        self.assertEqual(box.say("remind me in thirty days to stretch"), "I keep schedules for at most 7 days ahead.")
        self.assertIsNone(box.actor.approvals.current)

    def test_the_words_of_a_reminder_keep_their_own_in_and_at_and_the_day_said_after_them_counts(self):
        cases = {
            "remind me to call home tomorrow at nine":
                "At 9:00 AM tomorrow, I would remind you: call home.",
            "remind me to look at the stars at nine pm":
                "At 9:00 PM today, I would remind you: look at the stars.",
            "remind me to look in the box in ten minutes":
                "At 2:42 PM today, in 10 minutes, I would remind you: look in the box.",
            "remind me to stretch every weekday at nine":
                "Every weekday at 9:00 AM, starting tomorrow, I would remind you: stretch.",
            "remind me about the meeting at three":
                "At 3:00 PM today, I would remind you: the meeting.",
        }
        for phrase, preview in cases.items():
            with self.subTest(phrase=phrase):
                box = Scheduled()
                self.assertEqual(box.say(phrase), f"{preview} Schedules run only while Voice OS runs. Say approve to "
                                                  "schedule it, or reject.")
        box = Scheduled()
        self.assertEqual(box.say("remind me to stretch"),
                         "Say when, such as remind me in 20 minutes to stretch, or every weekday at 9 read my notes.")
        self.assertEqual(box.say("remind me today at nine to stretch"), "That time has already passed today.")
        self.assertIsNone(box.actor.approvals.current)

    def test_dry_run_and_read_only_keep_nothing(self):
        dry = Scheduled(dry_run=True)
        self.assertEqual(dry.say("every weekday at nine read my notes"),
                         "I would schedule this: every weekday at 9:00 AM, starting tomorrow, I would remind you: read "
                         "my notes. That is not a command I know, so it would only be said. Dry run keeps nothing.")
        locked = Scheduled(read_only=True)
        self.assertEqual(locked.say("every weekday at nine read my notes"),
                         "Read only mode will not schedule anything.")
        for box in (dry, locked):
            # A reminder in so many minutes is an in-memory one there (voice_os.everyday), which writes nothing
            # (review of 2026-11-14, tests/test_readonly_strict.py).
            self.assertEqual(box.say("remind me in twenty minutes to stretch"),
                             "I will remind you in 20 minutes to stretch. Reminders are lost if Voice OS closes.")
            self.assertIsNone(box.actor.approvals.current)
            self.assertFalse((box.folder / "schedules.json").exists())


class FireTests(unittest.TestCase):
    def test_a_due_reminder_is_said_once_and_a_one_off_is_then_done(self):
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch", "approve")
        box.wall.move(minutes=19, seconds=59)
        self.assertEqual(box.tick(), [])
        box.wall.move(seconds=1)
        self.assertEqual(box.tick(), ["Reminder: stretch."])
        box.wall.move(minutes=5)
        self.assertEqual(box.tick(), [])
        [kept] = _book(box.folder)
        self.assertEqual((kept["enabled"], kept["next_run"], kept["last_run"]),
                         (False, "", "2026-11-08T14:52:00-07:00"))
        self.assertEqual(box.say("what is scheduled"), "Nothing is scheduled.")
        # Said, not logged, as the in-memory reminders were.
        self.assertNotIn("stretch", json.dumps(box.actor.runtime.audit.records))

    def test_a_due_task_runs_through_the_runtime_and_a_tier_two_step_waits_for_its_own_approve(self):
        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        box.say("at nine thirty pm close vs code", "approve")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Firefox is maximized."])
        self.assertEqual(box.desk.states[box.desk.wid], {"maximized_vert", "maximized_horz"})
        # The step's own row, then the schedule's run naming it (FireBindingTests).
        record, fired = box.actor.runtime.audit.records[-2:]
        self.assertEqual((record["capability"], record["verified"]), ("window_control", True))
        self.assertEqual((fired["capability"], fired["outcome"]), ("run_schedule", "ran"))
        box.wall.moment = SUNDAY.replace(hour=21, minute=30)
        self.assertEqual(box.tick(), ["Scheduled: close vs code. Say approve to close the window titled notes.py - OS - "
                                      "Visual Studio Code."])
        # The schedule approved nothing: the window is open and its own request waits for your approve.
        self.assertIn(box.desk.code, box.desk.stacking())
        self.assertIsNotNone(box.actor.runtime.pending)
        self.assertNotIn("granted", [event["event"] for event in box.actor.approvals.history
                                     if event["capability"] == "close_window"])
        box.wall.move(seconds=5)
        self.assertEqual(box.tick(), [])
        self.assertIn(box.desk.code, box.desk.stacking())
        self.assertEqual(box.say("approve"), "Closed the VS Code window.")
        self.assertNotIn(box.desk.code, box.desk.stacking())

    def test_nothing_runs_while_paused_while_a_question_waits_or_while_a_command_runs(self):
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch", "approve")
        box.wall.move(minutes=20)
        box.say("pause")
        self.assertEqual(box.tick(), [])
        box.say("resume listening")
        box.say("every weekday at nine read my notes")
        self.assertEqual(box.tick(), [])
        box.say("reject")
        # The window's own check (a command it runs, the button held, speech playing) holds it back too.
        box.actor.tick_schedules(ready=lambda: False)
        self.assertEqual(box.heard, [])
        # A tick that comes while a command runs does nothing; the next one does.
        during: list[list[str]] = []
        spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            spawned.append(tuple(argv))
            during.append(box.tick())
            box.actor.desktop.add("mousepad", "Untitled - Mousepad", 900, 700)
            return None

        box.actor.runtime.spawn = spawn
        self.assertEqual(box.say("open mousepad"), "Mousepad is open.")
        self.assertEqual((len(spawned), during), (1, [[]]))
        self.assertEqual(box.tick(), ["Reminder: stretch."])

    def test_an_unanswered_did_you_mean_holds_schedules_back_only_until_its_time_runs_out(self):
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch", "approve")
        box.wall.move(minutes=20)
        self.assertEqual(box.say("clothes this tab"), "Did you mean close this tab? Say yes or no.")
        self.assertEqual(box.tick(), [])
        later = time.monotonic() + fuzzy.SUGGEST_SECONDS + 1
        with mock.patch("voice_os.ptt.time.monotonic", return_value=later):
            self.assertEqual(box.tick(), ["Reminder: stretch."])

    def test_held_back_past_the_grace_time_it_is_reported_missed_and_not_run_late(self):
        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        box.say("pause")
        box.wall.moment = SUNDAY.replace(hour=21, minute=20)
        self.assertEqual(box.tick(), [])
        box.say("resume listening")
        self.assertEqual(box.tick(), ["Missed, not run late: run: maximize firefox, today at 9:00 PM."])
        self.assertEqual(box.desk.states[box.desk.wid], set())
        self.assertFalse(_book(box.folder)[0]["enabled"])

    def test_a_task_due_after_a_stop_still_runs(self):
        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        box.say("stop")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Firefox is maximized."])

    def test_the_window_loop_ticks_until_it_is_stopped(self):
        stop = threading.Event()
        ticks: list[int] = []

        def tick() -> None:
            ticks.append(1)
            if len(ticks) == 3:
                stop.set()

        keep_ticking(tick, stop, 0.001)
        self.assertEqual(len(ticks), 3)
        # A tick that fails does not end the loop.
        stop.clear()
        calls: list[int] = []

        def failing() -> None:
            calls.append(1)
            if len(calls) == 2:
                stop.set()
            raise RuntimeError("bad tick")

        keep_ticking(failing, stop, 0.001)
        self.assertEqual(len(calls), 2)


class StartTests(unittest.TestCase):
    def test_runs_missed_while_voice_os_was_off_are_reported_at_start_and_not_run_late(self):
        folder = Path(tempfile.mkdtemp())
        first = Scheduled(folder, windows=True)
        first.say("at nine pm maximize firefox", "approve")
        first.say("every weekday at nine read my notes", "approve")
        first.say("every day at nine thirty pm close vs code", "approve")
        # Voice OS was off from Sunday afternoon until Tuesday 10 AM.
        later = Scheduled(folder, moment=datetime(2026, 11, 10, 10, 0, tzinfo=ZONE), windows=True)
        self.assertEqual(later.tick(), [
            "While Voice OS was off, these did not run and will not run late: run: maximize firefox, on Sunday at "
            "9:00 PM; remind you: read my notes, 2 times; run: close vs code, 2 times."])
        self.assertEqual(later.desk.states[later.desk.wid], set())
        self.assertIn(later.desk.code, later.desk.stacking())
        self.assertIsNone(later.actor.runtime.pending)
        kept = {item["id"]: item for item in _book(folder)}
        self.assertFalse(kept["1"]["enabled"])
        self.assertEqual(kept["2"]["next_run"], "2026-11-11T09:00:00-07:00")
        self.assertEqual(kept["3"]["next_run"], "2026-11-10T21:30:00-07:00")
        self.assertEqual(later.tick(), [])

    def test_a_schedule_file_that_cannot_be_read_is_set_aside_and_said_once(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "schedules.json").write_text("{not json", encoding="utf-8")
        box = Scheduled(folder)
        aside = [path.name for path in folder.iterdir() if path.name.startswith("schedules.json.corrupt-")]
        self.assertEqual(len(aside), 1)
        said = box.say("what is scheduled")
        self.assertTrue(said.startswith(f"I could not read the schedules in schedules.json, so I set the file aside as "
                                        f"{aside[0]} and started with none."), said)
        self.assertTrue(said.endswith("Nothing is scheduled."), said)
        box.say("remind me in twenty minutes to stretch", "approve")
        self.assertEqual(len(_book(folder)), 1)


class ListAndCancelTests(unittest.TestCase):
    def _three(self) -> Scheduled:
        box = Scheduled(windows=True)
        box.say("remind me tomorrow at nine to call home", "approve")
        box.say("every weekday at nine read my notes", "approve")
        box.say("remind me in twenty minutes to stretch", "approve")
        return box

    def test_what_is_scheduled_lists_each_with_its_next_run(self):
        box = self._three()
        self.assertEqual(box.say("what is scheduled"),
                         "3 scheduled. Schedule 1: remind you: call home, tomorrow at 9:00 AM. Schedule 2: remind you: "
                         "read my notes, every weekday at 9:00 AM, the next one tomorrow. Schedule 3: remind you: "
                         "stretch, today at 2:52 PM.")
        # The older words for reminders list the same.
        self.assertEqual(box.say("what reminders are set"), box.say("what is scheduled"))

    def test_cancel_by_time_asks_which_when_two_match_then_by_number_then_all(self):
        box = self._three()
        self.assertEqual(box.say("cancel the nine o clock reminder"),
                         "2 schedules match: schedule 1, remind you: call home, tomorrow at 9:00 AM; schedule 2, "
                         "remind you: read my notes, every weekday at 9:00 AM, the next one tomorrow. Say cancel "
                         "schedule 1 or cancel schedule 2.")
        self.assertEqual(len(_book(box.folder)), 3)
        self.assertEqual(box.say("cancel schedule two"),
                         "Cancelled schedule 2: remind you: read my notes, every weekday at 9:00 AM.")
        self.assertEqual([item["id"] for item in _book(box.folder)], ["1", "3"])
        self.assertEqual(box.say("cancel the nine o clock reminder"),
                         "Cancelled schedule 1: remind you: call home, tomorrow at 9:00 AM.")
        self.assertEqual(box.say("cancel the reminder at seven"), "No schedule matches that. Say what is scheduled to "
                                                                  "hear them.")
        # GATE-2's E8 (BC-10): cancelling them all asks first, naming them.
        self.assertEqual(box.say("cancel all reminders"), "That cancels 1 schedule: schedule 3, remind you: stretch, "
                                                          "today at 2:52 PM. Say approve to cancel it, or reject.")
        self.assertEqual(box.say("approve"), "Cancelled 1 schedule.")
        self.assertEqual(_book(box.folder), [])
        record = box.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["arguments"]["schedule"]),
                         ("cancel_schedule", 1, "3"))
        box.wall.move(minutes=30)
        self.assertEqual(box.tick(), [])

    def test_cancel_by_words(self):
        box = self._three()
        self.assertEqual(box.say("cancel the stretch reminder"),
                         "Cancelled schedule 3: remind you: stretch, today at 2:52 PM.")
        self.assertEqual([item["id"] for item in _book(box.folder)], ["1", "2"])


class DownloadTests(unittest.TestCase):
    def test_only_a_new_download_that_stopped_growing_is_named_once(self):
        box = Scheduled()
        (box.downloads / "old.pdf").write_bytes(b"old")
        # Firefox's empty placeholder and its .part file, for the download already under way.
        (box.downloads / "report.pdf").write_bytes(b"")
        (box.downloads / "report.pdf.part").write_bytes(b"x" * 10)
        self.assertEqual(box.say("when my download finishes tell me"),
                         "When your next download in Downloads finishes, I would tell you its name. Schedules run only "
                         "while Voice OS runs. Say approve to schedule it, or reject.")
        self.assertEqual(box.say("approve"), "Scheduled. Schedule 1: tell you when your download finishes.")
        (box.downloads / "report.pdf.part").write_bytes(b"x" * 20)
        (box.downloads / "movie.mkv.crdownload").write_bytes(b"x" * 5)
        (box.downloads / ".hidden").write_bytes(b"x")
        self.assertEqual(box.tick(), [])
        self.assertEqual(box.tick(), [])
        (box.downloads / "report.pdf.part").unlink()
        (box.downloads / "report.pdf").write_bytes(b"x" * 30)
        # Seen once at its size: it may still grow.
        self.assertEqual(box.tick(), [])
        self.assertEqual(box.tick(), ["Your download finished: report.pdf."])
        self.assertFalse(_book(box.folder)[0]["enabled"])
        (box.downloads / "next.zip").write_bytes(b"x")
        self.assertEqual(box.tick(), [])
        self.assertEqual(box.tick(), [])


class WithoutFileTests(unittest.TestCase):
    def test_an_actor_without_a_schedule_file_keeps_the_in_memory_reminders_and_says_where_schedules_live(self):
        actor = _actor()
        self.assertEqual(actor.accept("remind me in ten minutes to stretch"),
                         "I will remind you in 10 minutes to stretch. Reminders are lost if Voice OS closes.")
        self.assertEqual(actor.accept("every weekday at nine read my notes"),
                         "Schedules are kept by the Voice OS window, which runs them. Say this there.")
        self.assertIsNone(actor.approvals.current)


def _fired(box: Scheduled) -> list[dict]:
    """The audit rows of schedule runs and of what became of their questions."""
    return [record for record in box.actor.runtime.audit.records if record["capability"] == "run_schedule"]


class FireBindingTests(unittest.TestCase):
    """What an unattended run may do and what is recorded about it (security batch sec-s1-schedule-fire-binding)."""

    def _click_box(self) -> Scheduled:
        from tests.test_clicks import ClickDesk, FakeScreen, _word

        desk = ClickDesk()
        desk.add("voice-os voice-os", "Voice OS")
        wid = desk.add("git-cola git-cola", "Push to origin? - git-cola")
        desk.order = [wid, desk.order[0]]
        desk.active = wid
        return Scheduled(desk=desk, screen=FakeScreen([_word("Cancel", 10, 5, 1), _word("OK", 120, 5, 1)]))

    def test_a_generic_click_key_or_on_screen_pick_is_never_scheduled_and_open_firefox_still_is(self):
        # s1-scheduled-generic-click-unattended
        box = self._click_box()
        for phrase in ("at nine pm click ok", "every weekday at nine click continue", "at nine pm click the third "
                       "button", "at nine pm press enter", "at nine pm switch to the next tab"):
            with self.subTest(phrase=phrase):
                said = box.say(phrase)
                self.assertTrue(said.startswith("I will not schedule that: it clicks, presses keys or picks"), said)
                self.assertIsNone(box.actor.approvals.current)
        self.assertFalse((box.folder / "schedules.json").exists())
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        box.tick()
        self.assertEqual((box.desk.points, box.desk.clicks), ([], []))
        self.assertTrue(box.say("at ten pm open firefox").startswith("At 10:00 PM today, I would run: open firefox."))
        box.say("approve")
        self.assertEqual([(item["what"], item["capability"], item["tier"]) for item in _book(box.folder)],
                         [("open firefox", "launch_application", 1)])

    def test_a_click_written_into_the_file_by_hand_is_refused_when_it_falls_due(self):
        box = self._click_box()
        box.say("at nine pm open firefox", "approve")
        book = json.loads((box.folder / "schedules.json").read_text(encoding="utf-8"))
        book["schedules"][0].update(what="click ok", capability="click_control")
        (box.folder / "schedules.json").write_text(json.dumps(book), encoding="utf-8")
        later = Scheduled(box.folder, desk=box.desk, screen=box.actor.runtime.screen)
        later.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(later.tick(), ["Scheduled: click ok. It was not kept with the command you approved, so I did "
                                        "not run it. Schedule it again."])
        self.assertEqual(box.desk.clicks, [])
        [row] = _fired(later)
        self.assertEqual((row["arguments"], row["outcome"], row["verified"]),
                         ({"schedule": "1", "runs": "click_control"}, "refused", False))
        self.assertEqual(_book(box.folder)[0]["outcome"], "refused")

    def test_a_schedule_made_before_its_capability_was_kept_is_refused_not_replanned(self):
        # s2-schedule-stores-words-only: a file of the earlier format has words only.
        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        book = json.loads((box.folder / "schedules.json").read_text(encoding="utf-8"))
        for key in ("capability", "tier", "outcome"):
            del book["schedules"][0][key]
        (box.folder / "schedules.json").write_text(json.dumps(book), encoding="utf-8")
        later = Scheduled(box.folder, desk=box.desk, screen=box.actor.runtime.screen)
        later.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(later.tick(), ["Scheduled: maximize firefox. It was not kept with the command you approved, "
                                        "so I did not run it. Schedule it again."])
        self.assertEqual(box.desk.states[box.desk.wid], set())

    def test_words_that_mean_another_command_when_they_fall_due_are_refused_and_said(self):
        # s2-schedule-stores-words-only: the previewed capability and tier hold at fire time.
        from voice_os.runtime import plan

        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        spawned: list[tuple[str, ...]] = []
        box.actor.runtime.spawn = lambda argv: spawned.append(tuple(argv))
        # At nine the same words plan to another step (another planner, screen or file): opening Mousepad.
        box.actor.runtime.planner = lambda text: plan("open mousepad", box.actor.runtime.files)
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Its words now mean another command than the one "
                                      "you scheduled, so I did not run it."])
        self.assertEqual(spawned, [])
        step = [record for record in box.actor.runtime.audit.records if record["capability"] == "launch_application"]
        self.assertEqual([(record["approval"], record["verified"]) for record in step], [("rejected", False)])
        [row] = _fired(box)
        self.assertEqual((row["arguments"]["schedule"], row["outcome"]), ("1", "refused"))
        # A tier the registry gives now that is not the previewed one is refused too (here: the file says tier 1).
        box.actor.runtime.planner = lambda text: plan(text, box.actor.runtime.files)
        box.say("at nine thirty pm close vs code", "approve")
        book = json.loads((box.folder / "schedules.json").read_text(encoding="utf-8"))
        book["schedules"][1]["tier"] = 1
        (box.folder / "schedules.json").write_text(json.dumps(book), encoding="utf-8")
        later = Scheduled(box.folder, windows=True)
        later.wall.moment = SUNDAY.replace(hour=21, minute=30)
        self.assertEqual(later.tick(), ["Scheduled: close vs code. Its words now mean another command than the one "
                                        "you scheduled, so I did not run it."])
        self.assertIn(later.desk.code, later.desk.stacking())
        self.assertIsNone(later.actor.approvals.current)

    def test_a_scheduled_tier_two_step_asks_even_with_a_lease_open_and_its_run_is_audited(self):
        # s2-schedule-stores-words-only: a lease for an autofix job is not spent by a schedule.
        from tests import test_fixes
        from voice_os.files import load_library

        test_fixes.FixTests.setUp(self)
        box = Scheduled(desk=self.desk, files=load_library(self.root.parent / "roots.txt"), local_model=self.model)
        self.assertTrue(box.say("at nine pm run the tests of calc").endswith(
            "It will ask you to say approve each time, before it runs. Schedules run only while Voice OS runs. Say "
            "approve to schedule it, or reject."))
        box.say("approve")
        broker = box.actor.approvals
        granted = broker.ask("autofix", capability="lease", arguments={"project": "calc"}, tier=2, summary="job",
                             seconds=30)
        self.assertEqual(broker.grant(granted, "approve", "lease", {"project": "calc"}, 2), "")
        lease = broker.open_lease(granted, project="calc", capabilities=frozenset({"run_tests"}), uses=3,
                                  seconds=3600)
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        [said] = box.tick()
        self.assertTrue(said.startswith("Scheduled: run the tests of calc. Say approve to run the declared tests"), said)
        self.assertEqual(lease.uses, 3)
        self.assertNotIn("lease", " ".join(str(record["approval"]) for record in box.actor.runtime.audit.records))
        [row] = _fired(box)
        self.assertEqual((row["arguments"], row["tier"], row["outcome"], row["approval"]),
                         ({"schedule": "1", "runs": "run_tests"}, 2, "asked", "scheduled"))
        self.assertEqual(box.say("reject"), "Rejected.")
        box.tick()
        self.assertEqual([row["outcome"] for row in _fired(box)], ["asked", "rejected"])
        self.assertEqual(_book(box.folder)[0]["outcome"], "rejected")

    def test_a_one_off_whose_question_expires_is_recorded_and_said_not_consumed_silently(self):
        # s3-schedule-marked-ran-before-fire
        now = [1000.0]
        box = Scheduled(windows=True)
        box.actor.runtime.clock = lambda: now[0]
        box.say("at nine pm close vs code", "approve")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        [asked] = box.tick()
        self.assertTrue(asked.startswith("Scheduled: close vs code. Say approve to close"), asked)
        [kept] = _book(box.folder)
        self.assertEqual((kept["outcome"], kept["last_run"]), ("asked", "2026-11-08T21:00:00-07:00"))
        now[0] += 60
        box.wall.move(minutes=1)
        self.assertEqual(box.tick(), ["Schedule 1, close vs code: Nobody said approve in time, so it did not run."])
        self.assertIn(box.desk.code, box.desk.stacking())
        self.assertEqual([(row["outcome"], row["verified"]) for row in _fired(box)],
                         [("asked", False), ("expired", False)])
        self.assertEqual(_book(box.folder)[0]["outcome"], "expired")
        self.assertEqual(box.tick(), [])

    def test_an_approved_scheduled_step_is_recorded_as_approved_and_run(self):
        box = Scheduled(windows=True)
        box.say("at nine pm close vs code", "approve")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        box.tick()
        self.assertEqual(box.say("approve"), "Closed the VS Code window.")
        box.tick()
        self.assertEqual([(row["outcome"], row["verified"]) for row in _fired(box)],
                         [("asked", False), ("approved", True)])
        self.assertEqual(_book(box.folder)[0]["outcome"], "approved")

    def test_a_tier_one_run_writes_one_row_naming_the_schedule(self):
        box = Scheduled(windows=True)
        box.say("every day at nine pm maximize firefox", "approve")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Firefox is maximized."])
        [row] = _fired(box)
        self.assertEqual((row["arguments"], row["tier"], row["outcome"], row["verified"]),
                         ({"schedule": "1", "runs": "window_control"}, 1, "ran", True))
        self.assertTrue(row["evidence"].endswith("verified"), row["evidence"])
        self.assertNotIn("firefox", json.dumps(row))
        self.assertEqual(_book(box.folder)[0]["outcome"], "ran")


class ConcurrencyTests(unittest.TestCase):
    """The schedule thread against spoken commands, Stop and Quit (security batch sec-s2-schedule-concurrency-parsing)."""

    def test_a_command_said_while_a_scheduled_run_is_claimed_waits_and_approve_grants_its_own_question(self):
        # s2-schedule-claim-not-atomic: the tick's free check and its claim were apart (scheduler.ran, an fsync, ran
        # between them), so words accepted then ran beside the scheduled command and "approve" went to the later ask.
        box = Scheduled(windows=True)
        box.say("at nine pm close vs code", "approve")
        box.wall.moment = SUNDAY.replace(hour=21, minute=0)
        scheduler = box.actor.schedules.scheduler
        entered, release = threading.Event(), threading.Event()
        real = scheduler.ran

        def held(schedule):
            entered.set()
            release.wait(5)
            real(schedule)

        spoken: list[str] = []
        with mock.patch.object(scheduler, "ran", held):
            ticking = threading.Thread(target=box.tick)
            ticking.start()
            self.assertTrue(entered.wait(5))
            speaker = threading.Thread(target=lambda: spoken.append(box.actor.accept("close firefox")))
            speaker.start()
            speaker.join(0.5)
            self.assertTrue(speaker.is_alive(), f"words ran while a schedule's run was claimed: {spoken}")
            release.set()
            ticking.join(5)
            speaker.join(5)
        # The words came after the scheduled run had asked, and said its question in full: they wait behind it as
        # behind any waiting question, and nothing of them ran beside it.
        # The reply names the question that waits, which came unasked from a schedule (review should-fix 2).
        [reply] = spoken
        self.assertTrue(reply.startswith("Schedule 1 is waiting for your answer: close vs code. I am about to close"),
                        reply)
        self.assertIn("Visual Studio Code", reply)
        self.assertTrue(reply.endswith("Say approve or reject."), reply)
        self.assertIn(box.desk.wid, box.desk.stacking())
        self.assertEqual(box.say("reject"), "Rejected.")
        self.assertEqual(box.say("close firefox"), "Say approve to close the window titled New Tab — Mozilla Firefox.")
        box.say("approve")
        self.assertNotIn(box.desk.wid, box.desk.stacking())
        self.assertIn(box.desk.code, box.desk.stacking(), "approve granted the scheduled step's question")
        box.tick()
        self.assertEqual([row["outcome"] for row in _fired(box)], ["asked", "rejected"])

    def test_stop_during_a_scheduled_run_ends_the_tick_and_the_rest_are_said_not_run(self):
        # s2-stop-does-not-end-the-tick
        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        box.say("at nine oh one pm close vs code", "approve")
        ran: list[str] = []
        real = box.actor.runtime.command

        def command(words: str) -> str:
            ran.append(words)
            box.actor.halt()
            return real(words)

        box.actor.runtime.command = command
        box.wall.moment = SUNDAY.replace(hour=21, minute=2)
        said = box.tick()
        self.assertEqual(ran, ["maximize firefox"])
        self.assertEqual(said[-1], "Stopped, so these did not run: run: close vs code, today at 9:01 PM.")
        box.wall.move(seconds=5)
        self.assertEqual(box.tick(), [])
        self.assertEqual(ran, ["maximize firefox"])
        self.assertIn(box.desk.code, box.desk.stacking())
        kept = {item["id"]: item for item in _book(box.folder)}
        self.assertEqual((kept["2"]["enabled"], kept["2"]["outcome"]), (False, "stopped"))
        self.assertEqual([(row["arguments"]["schedule"], row["outcome"]) for row in _fired(box)][-1], ("2", "stopped"))

    def test_quitting_during_a_scheduled_run_cancels_the_token_it_holds_and_nothing_after_it_runs(self):
        # s2-stop-does-not-end-the-tick: the window cancelled its own token, which a run after a Stop no longer held.
        from types import SimpleNamespace

        from voice_os import panel

        box = Scheduled(windows=True)
        box.say("at nine pm maximize firefox", "approve")
        box.say("at nine oh one pm close vs code", "approve")
        # A Stop before the tick, through the window's token.
        earlier = CancelToken()
        box.actor.use_cancel(earlier)
        earlier.cancel()
        window = SimpleNamespace(_closed=False, _worker_alive=False, holding=False, speaking=False, cancel=earlier,
                                 actor=box.actor, _schedule_stop=threading.Event(), _worker_lock=threading.Lock(),
                                 _idle_board=lambda: None, _gtk=SimpleNamespace(main_quit=lambda: None))
        seen: list[tuple[str, bool, bool]] = []
        real = box.actor.runtime.command

        def command(words: str) -> str:
            panel.Panel._on_destroy(window)
            seen.append((words, box.actor.cancel.cancelled, box.actor.runtime.cancel.cancelled))
            return real(words)

        box.actor.runtime.command = command
        box.wall.moment = SUNDAY.replace(hour=21, minute=2)
        panel.Panel._schedule_turn(window)
        self.assertEqual(seen, [("maximize firefox", True, True)])
        self.assertIn(box.desk.code, box.desk.stacking())
        self.assertFalse(window._worker_alive)
        # Quit uses up nothing else that was due: the next start reports it missed (review should-fix 3).
        kept = {item["id"]: item for item in _book(box.folder)}
        self.assertEqual((kept["2"]["enabled"], kept["2"]["outcome"]), (True, ""))
        self.assertNotIn("stopped", [row["outcome"] for row in _fired(box)])
        later = Scheduled(box.folder, windows=True, moment=SUNDAY.replace(hour=21, minute=5))
        self.assertEqual(later.tick(), ["While Voice OS was off, these did not run and will not run late: run: close vs "
                                        "code, today at 9:01 PM."])
        self.assertIn(later.desk.code, later.desk.stacking())


class ParserTests(unittest.TestCase):
    def test_a_command_that_begins_in_the_second_is_not_taken_for_a_schedule(self):
        # s3-schedule-parser-hijacks-commands
        clock = Clock(ZONE, Wall(SUNDAY))
        for phrase in ("in the second tab click save", "in the second window type hello", "in the first hour tab "
                       "close it", "in the minute view open settings"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(sched.understand(phrase, clock))
                self.assertNotEqual(Scheduled().say(phrase), sched.ASK_WHEN)
        # A delay that reads is still a schedule, and one that does not after "remind me" is still asked for.
        self.assertIsInstance(sched.understand("in ten minutes maximize firefox", clock), sched.Request)
        self.assertEqual(sched.understand("remind me in the minutes to stretch", clock), sched.ASK_WHEN)

    def test_a_delay_that_cannot_be_read_is_still_asked_for_and_never_planned(self):
        # Review should-fix 1: only an amount with no quantity word ("the", "next" and an ordinal) is a command.
        clock = Clock(ZONE, Wall(SUNDAY))
        for phrase in ("in a few minutes open firefox", "in a couple of minutes close firefox", "in two and a half "
                       "hours open the terminal", "in some minutes open firefox", "in zero minutes open firefox"):
            with self.subTest(phrase=phrase):
                self.assertEqual(sched.understand(phrase, clock), sched.ASK_WHEN)
                box = Scheduled(windows=True)
                self.assertEqual(box.say(phrase), sched.ASK_WHEN)
                self.assertEqual(box.actor.runtime.audit.records, [])


class BookTests(unittest.TestCase):
    def test_a_cancelled_schedules_number_is_never_given_again_even_after_a_restart(self):
        # s3-schedule-ids-reused
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch", "approve")
        box.say("remind me in thirty minutes to drink water", "approve")
        self.assertEqual(box.say("cancel schedule two"), "Cancelled schedule 2: remind you: drink water, today at "
                                                         "3:02 PM.")
        self.assertEqual(box.say("remind me in forty minutes to call home", "approve"),
                         "Scheduled. Schedule 3: remind you: call home, today at 3:12 PM.")
        box.say("cancel all reminders", "approve")
        later = Scheduled(box.folder)
        self.assertEqual(later.say("remind me in ten minutes to stand up", "approve"),
                         "Scheduled. Schedule 4: remind you: stand up, today at 2:42 PM.")
        self.assertEqual(box.say("cancel schedule three"), sched.NO_MATCH)

    def test_a_bad_last_id_falls_back_to_the_highest_id_and_keeps_every_schedule(self):
        # Review should-fix 5.
        for bad in ("7", -1, 10 ** 7, True):
            with self.subTest(last_id=bad):
                box = Scheduled()
                box.say("remind me in twenty minutes to stretch", "approve")
                book = json.loads((box.folder / "schedules.json").read_text(encoding="utf-8"))
                book["last_id"] = bad
                (box.folder / "schedules.json").write_text(json.dumps(book), encoding="utf-8")
                later = Scheduled(box.folder)
                self.assertEqual(later.actor.schedules.problem, "")
                self.assertEqual(later.say("remind me in ten minutes to stand up", "approve"),
                                 "Scheduled. Schedule 2: remind you: stand up, today at 2:42 PM.")
                self.assertEqual([item["id"] for item in _book(box.folder)], ["1", "2"])


class DownloadRestartTests(unittest.TestCase):
    def test_a_download_that_finished_while_voice_os_was_off_is_named_once_at_start(self):
        # s3-download-trigger-after-restart
        folder = Path(tempfile.mkdtemp())
        first = Scheduled(folder)
        old = first.downloads / "old.pdf"
        old.write_bytes(b"old")
        os.utime(old, (SUNDAY.timestamp() - 3600,) * 2)
        first.say("when my download finishes tell me", "approve")
        # Voice OS is off; a download finishes, another is still under way.
        report = first.downloads / "report.pdf"
        report.write_bytes(b"x" * 30)
        os.utime(report, (SUNDAY.timestamp() + 3600,) * 2)
        (first.downloads / "movie.mkv.crdownload").write_bytes(b"x")
        later = Scheduled(folder, moment=SUNDAY + timedelta(hours=2))
        self.assertEqual(later.tick(), ["While Voice OS was off, your download finished: report.pdf."])
        self.assertFalse(_book(folder)[0]["enabled"])
        (later.downloads / "next.zip").write_bytes(b"x")
        self.assertEqual(later.tick() + later.tick(), [])

    def test_at_start_a_file_still_being_written_waits_for_the_watch_and_many_names_are_capped(self):
        # Review should-fix 4.
        folder = Path(tempfile.mkdtemp())
        first = Scheduled(folder)
        first.say("when my download finishes tell me", "approve")
        growing = first.downloads / "big.iso"
        growing.write_bytes(b"x")
        later = Scheduled(folder, moment=SUNDAY + timedelta(hours=2))
        self.assertEqual(later.tick(), [])
        self.assertTrue(_book(folder)[0]["enabled"])
        growing.write_bytes(b"x" * 10)
        self.assertEqual(later.tick(), [])
        self.assertEqual(later.tick(), ["Your download finished: big.iso."])
        # Many finished while off: the first three are named, then how many more.
        folder = Path(tempfile.mkdtemp())
        first = Scheduled(folder)
        first.say("when my download finishes tell me", "approve")
        for name in ("a.pdf", "b.pdf", "c.pdf", "d.pdf", "e.pdf"):
            path = first.downloads / name
            path.write_bytes(b"x")
            os.utime(path, (SUNDAY.timestamp() + 3600,) * 2)
        later = Scheduled(folder, moment=SUNDAY + timedelta(hours=2))
        self.assertEqual(later.tick(), ["While Voice OS was off, your downloads finished: a.pdf, b.pdf, c.pdf and 2 "
                                        "more."])

    def test_a_trigger_still_waiting_after_a_restart_names_the_next_download(self):
        # s3-p12-test-gaps: a restart with a live trigger.
        folder = Path(tempfile.mkdtemp())
        first = Scheduled(folder)
        first.say("when my download finishes tell me", "approve")
        later = Scheduled(folder, moment=SUNDAY + timedelta(hours=1))
        self.assertEqual(later.tick(), [])
        self.assertTrue(_book(folder)[0]["enabled"])
        (later.downloads / "next.zip").write_bytes(b"x")
        self.assertEqual(later.tick(), [])
        self.assertEqual(later.tick(), ["Your download finished: next.zip."])
        self.assertFalse(_book(folder)[0]["enabled"])


class RepeatAndDaylightTests(unittest.TestCase):
    """s3-p12-test-gaps: a real zone's rules (America/Denver) and repeated runs through Scheduler.ran."""

    def test_a_daily_nine_oclock_schedule_runs_at_nine_local_on_both_sides_of_each_change(self):
        denver = ZoneInfo("America/Denver")
        for before, after, offsets in ((datetime(2026, 10, 31, 9, 0), datetime(2026, 11, 1, 9, 0), ("-06:00", "-07:00")),
                                       (datetime(2027, 3, 13, 9, 0), datetime(2027, 3, 14, 9, 0), ("-07:00", "-06:00"))):
            with self.subTest(change=after.date().isoformat()):
                start = (before - timedelta(hours=21)).replace(tzinfo=denver)
                box = Scheduled(moment=start, zone=denver)
                box.say("every day at nine read my notes", "approve")
                self.assertEqual(_book(box.folder)[0]["next_run"], f"{before.isoformat()}{offsets[0]}")
                for day, offset in ((before, offsets[0]), (after, offsets[1])):
                    box.wall.moment = (day - timedelta(minutes=1)).replace(tzinfo=denver)
                    self.assertEqual(box.tick(), [])
                    box.wall.moment = day.replace(tzinfo=denver)
                    self.assertEqual(box.tick(), ["Reminder: read my notes."])
                    [kept] = _book(box.folder)
                    self.assertEqual(kept["last_run"], f"{day.isoformat()}{offset}")
                following = after + timedelta(days=1)
                self.assertEqual(_book(box.folder)[0]["next_run"], f"{following.isoformat()}{offsets[1]}")
                # Nine local is a different hour of UTC on each side.
                self.assertEqual(datetime.fromisoformat(f"{before.isoformat()}{offsets[0]}").utcoffset()
                                 != datetime.fromisoformat(f"{after.isoformat()}{offsets[1]}").utcoffset(), True)

    def test_a_weekday_command_runs_on_each_weekday_and_skips_the_weekend(self):
        # Friday, November 13, 2026.
        box = Scheduled(windows=True, moment=datetime(2026, 11, 13, 8, 0, tzinfo=ZONE))
        box.say("every weekday at nine maximize firefox", "approve")
        box.wall.moment = datetime(2026, 11, 13, 9, 0, tzinfo=ZONE)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Firefox is maximized."])
        self.assertEqual(_book(box.folder)[0]["next_run"], "2026-11-16T09:00:00-07:00")
        box.desk.states[box.desk.wid] = set()
        for day in (14, 15):
            box.wall.moment = datetime(2026, 11, day, 9, 0, tzinfo=ZONE)
            self.assertEqual(box.tick(), [])
        box.wall.moment = datetime(2026, 11, 16, 9, 0, tzinfo=ZONE)
        self.assertEqual(box.tick(), ["Scheduled: maximize firefox. Firefox is maximized."])
        self.assertEqual([row["outcome"] for row in _fired(box)], ["ran", "ran"])
        self.assertEqual(_book(box.folder)[0]["next_run"], "2026-11-17T09:00:00-07:00")


if __name__ == "__main__":
    unittest.main()
