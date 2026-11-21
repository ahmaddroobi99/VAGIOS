"""Read-only and dry-run mode make no persistent change to Voice OS's protected state (Ahmad, 2026-11-14).

The owner's table: in read-only mode memory is read, and nothing is added to the task history, no screen observation
is recorded in the context memory, no remembered entry is evicted or expired, no file is changed, no schedule is made,
cancelled or moved on, no task history is forgotten and no state-changing action runs. A dry run changes nothing
outside it either (it may build a proposed trace in memory). What is seen or done stays available in memory for the
session. The one exception is the security audit trail (voice_os.policy.AUDIT_SINKS: state/audit.jsonl and
state/approvals.jsonl), which may still be written.

Found before this batch (F1 had already closed the actor questions and the memory forgets): every task of several
steps was stored (orchestrator: TaskStore.create and move), the start marked open tasks interrupted in the file
(TaskStore.interrupt_open), the context memory recorded each step's observations and deleted expired rows
(ContextStore.after and _read), a paused autopilot plan was written to state/autopilot.json, and the schedule file
was set aside when unreadable, and moved on when a schedule fell due (ScheduleBook).

Each test runs one restricted session over a temporary state folder seeded by an ordinary one, and compares every
file in the folder, byte for byte, before and after. Nothing touches the real desktop, network or state folder.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests.test_autonomy import Scripted, _plan
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_remember import WIKI, MemoryTestCase
from tests.test_schedules import ZONE, Scheduled
from voice_os import paths, policy
from voice_os.agentjobs import Board, Job
from voice_os.assistant import LocalModel
from voice_os.contextstore import ContextStore
from voice_os.llm import PROVIDERS, CloudModel, ModelChain
from voice_os.restricted import SessionOnlyPilot, quiet
from voice_os.sessiononly import session_copy
from voice_os.taskstore import TaskStore

# The security audit trail, which the owner allows in both modes (voice_os.policy.AUDIT_SINKS).
SINKS = set(policy.AUDIT_SINKS)
MODES = ({"read_only": True}, {"dry_run": True})


def temporary(case: unittest.TestCase) -> Path:
    """A new empty folder, removed when ``case`` ends."""
    folder = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, folder, True)
    return folder


def state_in(case: unittest.TestCase, folder: Path) -> None:
    """Every module-level path under the real state/ folder (paths.STATE and the copies made from it: the agent jobs,
    command logs, usage log, model metrics, settings, debug logs, ...) points into ``folder`` while ``case`` runs."""
    real = paths.STATE
    for name, module in list(sys.modules.items()):
        if not (name == "voice_os" or name.startswith("voice_os.")):
            continue
        for attr, value in list(vars(module).items()):
            if isinstance(value, Path) and (value == real or real in value.parents):
                patch = mock.patch.object(module, attr, folder / value.relative_to(real))
                patch.start()
                case.addCleanup(patch.stop)


def files(folder: Path) -> dict[str, bytes]:
    """Every file under ``folder`` (by its path inside it) with its bytes."""
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def changed(before: dict[str, bytes], after: dict[str, bytes]) -> set[str]:
    """The files made, removed or changed, but for the audit sinks."""
    return {name for name in set(before) | set(after) if before.get(name) != after.get(name)} - SINKS


def _seeded_tasks(folder: Path, *, running: bool = False) -> Path:
    """tasks.sqlite3 in ``folder`` holding one completed task of two tier-0 steps and, with ``running``, one more left
    running (as an exit or crash leaves it)."""
    path = folder / "tasks.sqlite3"
    desk = BrowserDesk(["GitHub"])
    seed = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path)
    seed._run_steps(["what windows are open", "what windows are open"], goal="look twice")
    if running:
        store = TaskStore(path)
        task = store.create("left-running", "a task cut off", ["what windows are open"], [0], "spoken")
        store.move(task, "planned")
        store.move(task, "running")
    return path


class TaskHistoryTests(unittest.TestCase):
    """Add task-history record: read-only blocks it, a dry run only previews it; neither writes the task file."""

    def _session(self, **mode: bool) -> tuple[object, dict[str, bytes], dict[str, bytes], Path]:
        folder = temporary(self)
        path = _seeded_tasks(folder)
        before = files(folder)
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path, **mode)
        actor._run_steps(["what windows are open", "what windows are open"], goal="look again")
        return actor, before, files(folder), path

    def test_a_multi_step_run_adds_no_task_record_in_read_only_mode(self):
        actor, before, after, path = self._session(read_only=True)
        self.assertEqual(changed(before, after), set())
        self.assertEqual(TaskStore(path).count(), 1)

    def test_a_multi_step_run_adds_no_task_record_in_a_dry_run(self):
        actor, before, after, path = self._session(dry_run=True)
        self.assertEqual(changed(before, after), set())
        self.assertEqual(TaskStore(path).count(), 1)

    def test_no_task_file_is_made_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = temporary(self)
                desk = BrowserDesk(["GitHub"])
                actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=folder / "tasks.sqlite3", **mode)
                actor._run_steps(["what windows are open", "what windows are open"], goal="look twice")
                self.assertEqual(files(folder), {})

    def test_the_start_marks_no_stored_task_interrupted_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = temporary(self)
                path = _seeded_tasks(folder, running=True)
                before = files(folder)
                desk = BrowserDesk(["GitHub"])
                _actor(desk, screen=BrowserScreen(desk, {}), tasks=path, **mode)
                self.assertEqual(changed(before, files(folder)), set())
                self.assertEqual(TaskStore(path).get("left-running").status, "running")

    def test_ordinary_mode_still_stores_the_task_and_marks_the_cut_off_one_interrupted(self):
        # The control: the same session changes the file when no mode restricts it.
        actor, before, after, path = self._session()
        self.assertEqual(changed(before, after), {"tasks.sqlite3"})
        self.assertEqual(TaskStore(path).count(), 2)
        folder = temporary(self)
        path = _seeded_tasks(folder, running=True)
        desk = BrowserDesk(["GitHub"])
        self.assertEqual(_actor(desk, screen=BrowserScreen(desk, {}), tasks=path).interrupted_at_start, 1)
        self.assertEqual(TaskStore(path).get("left-running").status, "interrupted")


class CleanMemoryTestCase(MemoryTestCase):
    """MemoryTestCase whose temporary state folder and home are removed afterwards."""

    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(shutil.rmtree, self.state.parent, True)
        self.addCleanup(shutil.rmtree, self.home, True)


class ContextMemoryTests(CleanMemoryTestCase):
    """Record screen observations persistently, and evict or expire remembered entries: blocked in both modes."""

    def _seeded(self) -> dict[str, bytes]:
        self.actor().accept("open the second result")
        self.assertIn(WIKI.encode(), self.raw())
        return files(self.state)

    def test_reading_the_results_records_nothing_in_read_only_mode(self):
        before = self._seeded()
        actor = self.actor(read_only=True)
        said = actor.accept("read the results")
        self.assertTrue(said.startswith("I can see 3 results."), said)
        self.assertEqual(changed(before, files(self.state)), set())

    def test_reading_the_results_records_it_in_ordinary_mode(self):
        before = self._seeded()
        self.actor().accept("read the results")
        self.assertEqual(changed(before, files(self.state)), {"context.sqlite3"})

    def _expire_everything(self) -> None:
        with sqlite3.connect(self.state / "context.sqlite3") as db:
            db.execute("UPDATE items SET expires = ?", (time.time() - 60,))
        db.close()

    def test_an_expired_entry_is_not_deleted_from_the_file_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.setUp()
                self._seeded()
                self._expire_everything()
                before = files(self.state)
                actor = self.actor(**mode)
                actor.accept("what do you remember")
                self.assertEqual(changed(before, files(self.state)), set())

    def test_an_expired_entry_is_deleted_in_ordinary_mode(self):
        self._seeded()
        self._expire_everything()
        before = files(self.state)
        self.actor()
        self.assertEqual(changed(before, files(self.state)), {"context.sqlite3"})


class AutopilotPlanTests(unittest.TestCase):
    """A paused plan is kept in state/autopilot.json in ordinary mode only."""

    def _paused(self, **mode: bool) -> tuple[str, Path]:
        state = temporary(self)
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}),
                       agent_model=Scripted(_plan(["tell me what windows are open", "and again"],
                                                  {"part": 1, "do": "what windows are open"},
                                                  {"part": 2, "do": "what windows are open"})), **mode)
        actor.autopilot.store = state / "autopilot.json"
        run = actor.orchestrator.hooks.run

        def run_then_pause(step):
            said = run(step)
            actor.paused = True  # the window's Pause, pressed while the first step ran
            return said

        actor.orchestrator.hooks.run = run_then_pause
        said = actor.accept("autopilot tell me what windows are open and again")
        return said, state

    def test_read_only_mode_keeps_no_plan_file(self):
        said, state = self._paused(read_only=True)
        self.assertIn("Paused the plan after 1 of 2 steps", said)
        self.assertEqual(files(state), {})

    def test_ordinary_mode_keeps_the_paused_plan(self):
        said, state = self._paused()
        self.assertIn("Paused the plan after 1 of 2 steps", said)
        self.assertEqual(set(files(state)), {"autopilot.json"})


class ScheduleFileTests(unittest.TestCase):
    """Create or cancel schedules: blocked (read-only) or previewed (dry run); and the file is never set aside or moved
    on by a restricted session."""

    def _kept(self) -> Path:
        box = Scheduled(temporary(self))
        box.say("remind me in twenty minutes to stretch")
        self.assertEqual(box.say("approve"), "Scheduled. Schedule 1: remind you: stretch, today at 2:52 PM.")
        return box.folder

    def test_a_due_schedule_does_not_move_the_file_on_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept()
                before = files(folder)
                box = Scheduled(folder, **mode)
                box.wall.move(minutes=21)
                box.tick()
                self.assertEqual(changed(before, files(folder)), set())

    def test_an_unreadable_schedule_file_is_left_as_it_is_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = temporary(self)
                (folder / "schedules.json").write_text("not json", encoding="utf-8")
                before = files(folder)
                box = Scheduled(folder, **mode)
                self.assertIn("schedules", box.actor.notice)
                self.assertEqual(changed(before, files(folder)), set())

    def test_making_and_cancelling_change_nothing_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept()
                before = files(folder)
                box = Scheduled(folder, **mode)
                box.say("remind me in thirty minutes to drink water")
                box.say("approve")
                box.say("cancel schedule 1")
                box.say("approve")
                self.assertEqual(changed(before, files(folder)), set())

    def test_ordinary_mode_moves_a_due_schedule_on(self):
        folder = self._kept()
        before = files(folder)
        box = Scheduled(folder)
        box.wall.move(minutes=21)
        self.assertEqual(box.tick(), ["Reminder: stretch."])
        self.assertEqual(changed(before, files(folder)), {"schedules.json"})


class WholeSessionTests(CleanMemoryTestCase):
    """One restricted session over a full state folder: reads, a multi-step plan, a memory forget, forget task history,
    a schedule request and a schedule falling due. Only the audit sinks may change."""

    PHRASES = ("what do you remember", "read the results", "what windows are open", "where am i", "task history",
               "forget that", "forget my task history", "approve submit", "remind me in twenty minutes to stretch",
               "approve", "cancel schedule 1", "approve", "what do you remember about this task", "hands free on")

    def setUp(self) -> None:
        super().setUp()
        # Writers that use state/ itself (not a path given to the actor) write into this test's folder, where the
        # snapshot sees them.
        state_in(self, self.state)

    def _full_state(self) -> Scheduled:
        """An ordinary session leaves a task, a remembered page, a schedule and approvals in the state folder."""
        self.actor().accept("open the second result")
        _seeded_tasks(self.state)
        box = Scheduled(self.state, approvals_log=self.state / "approvals.jsonl")
        box.say("remind me in twenty minutes to stretch")
        box.say("approve")
        return box

    def _session(self, **mode: bool) -> tuple[dict[str, bytes], dict[str, bytes]]:
        box = self._full_state()
        before = self._everything()
        actor = self.actor(Scripted(_plan(["tell me what windows are open"],
                                          {"part": 1, "do": "what windows are open"})),
                           schedules=self.state / "schedules.json", schedule_clock=box.actor.schedules.scheduler.book.clock,
                           approvals_log=self.state / "approvals.jsonl", **mode)
        actor.autopilot.store = self.state / "autopilot.json"
        actor.notify = lambda line: None
        for phrase in self.PHRASES:
            actor.accept(phrase)
        actor.accept("autopilot tell me what windows are open")
        actor._run_steps(["what windows are open", "what windows are open"], goal="look twice")
        box.wall.move(minutes=21)
        actor.tick_schedules()
        return before, self._everything()

    def _everything(self) -> dict[str, bytes]:
        """The state folder's files, and the home folder's (as "home/...")."""
        return {**files(self.state), **{f"home/{name}": data for name, data in files(self.home).items()}}

    def test_a_read_only_session_changes_only_the_audit_sinks(self):
        before, after = self._session(read_only=True)
        self.assertEqual(changed(before, after), set())
        self.assertNotEqual(before.get("audit.jsonl"), after.get("audit.jsonl"))

    def test_a_dry_run_session_changes_only_the_audit_sinks(self):
        before, after = self._session(dry_run=True)
        self.assertEqual(changed(before, after), set())

    def test_an_ordinary_session_changes_the_protected_state(self):
        # The control: the same words, said in ordinary mode, change the task, context and schedule files.
        before, after = self._session()
        self.assertTrue({"tasks.sqlite3", "context.sqlite3", "schedules.json"} <= changed(before, after),
                        changed(before, after))


class PolicyTests(unittest.TestCase):
    def test_the_audit_sinks_are_named_and_only_ordinary_mode_persists(self):
        # The approvals trail is moved to approvals.old.jsonl when it grows past approvals.TRAIL_LIMIT.
        self.assertEqual(policy.AUDIT_SINKS, ("audit.jsonl", "approvals.jsonl", "approvals.old.jsonl",
                                              "effects.jsonl", "effects.jsonl.1", "effects.jsonl.lock",
                                              "approvals.jsonl.lock", "effect_guard.jsonl", "effect_guard.old.jsonl",
                                              "effect_guard.jsonl.lock"))
        self.assertTrue(policy.persists(read_only=False, dry_run=False))
        for read_only, dry_run in ((True, False), (False, True), (True, True)):
            self.assertFalse(policy.persists(read_only=read_only, dry_run=dry_run))
        self.assertTrue(policy.keeps(object()))
        self.assertFalse(policy.keeps(type("Ctx", (), {"read_only": True})()))
        self.assertFalse(policy.keeps(type("Ctx", (), {"dry_run": True})()))

    def test_a_restricted_actor_is_built_with_session_only_stores(self):
        for mode in ({}, *MODES):
            with self.subTest(mode=mode):
                folder = temporary(self)
                actor = _actor(BrowserDesk(["GitHub"]), tasks=folder / "tasks.sqlite3",
                               context=folder / "context.sqlite3", schedules=folder / "schedules.json", **mode)
                restricted = bool(mode)
                self.assertEqual(actor.persist, not restricted)
                self.assertEqual(actor.tasks.path is None, restricted)
                self.assertEqual((actor.memory.path is None, actor.memory.restricted), (restricted, restricted))
                self.assertEqual(isinstance(actor.autopilot, SessionOnlyPilot), restricted)
                self.assertEqual(actor.schedules.scheduler.book.persist, not restricted)
                if restricted:
                    self.assertEqual(files(folder), {})


class SessionMemoryTests(CleanMemoryTestCase):
    """What a restricted session sees or does stays available in memory for the session."""

    def test_the_session_still_holds_its_tasks_and_what_it_saw(self):
        self.actor().accept("open the second result")
        _seeded_tasks(self.state)
        before = files(self.state)
        actor = self.actor(read_only=True)
        actor._run_steps(["what windows are open", "what windows are open"], goal="look again")
        self.assertEqual(actor.tasks.count(), 2)
        self.assertEqual(TaskStore(self.state / "tasks.sqlite3").count(), 1)
        actor.accept("read the results")
        self.assertIn("search", actor.memory.entries)
        said = actor.accept("what do you remember")
        self.assertIn("the page Kalman filter - Wikipedia", said)
        self.assertIn("This session changes no files, so the memory file is left as it is.", said)
        self.assertEqual(changed(before, files(self.state)), set())

    def test_a_forget_that_waits_in_its_file_is_honoured_and_the_file_left(self):
        self.actor().accept("open the second result")
        (self.state / "context-forgets.json").write_text(json.dumps({"all": True, "scopes": [], "items": []}),
                                                         encoding="utf-8")
        before = files(self.state)
        said = self.actor(read_only=True).accept("what do you remember")
        self.assertTrue(said.startswith("I remember nothing yet."), said)
        self.assertEqual(changed(before, files(self.state)), set())


class DamagedFileTests(unittest.TestCase):
    """A file a restricted session cannot read is left as it is (an ordinary one sets it aside)."""

    def test_a_damaged_task_or_context_file_is_left_and_memory_starts_empty(self):
        for name, make in (("tasks.sqlite3", lambda path: TaskStore(path, persist=False)),
                           ("context.sqlite3", lambda path: ContextStore(path, persist=False))):
            with self.subTest(name=name):
                folder = temporary(self)
                (folder / name).write_bytes(b"not a database, but forty bytes or more of it")
                before = files(folder)
                store = make(folder / name)
                self.assertIn("This session changes no files, so I left it as it is", store.problem)
                self.assertEqual(files(folder), before)

    def test_the_session_only_task_store_works_in_memory_and_makes_no_file(self):
        folder = temporary(self)
        store = TaskStore(folder / "tasks.sqlite3", persist=False)
        task = store.create("t1", "a goal", ["what windows are open"], [0], "spoken")
        store.move(task, "planned")
        self.assertEqual((store.count(), store.get("t1").status), (1, "planned"))
        self.assertEqual(files(folder), {})


class HelperTests(unittest.TestCase):
    """Read-only operations trigger no persistence through telemetry, logs, settings or the agent jobs' folder."""

    def test_quiet_turns_off_the_model_telemetry_of_a_chain(self):
        folder = temporary(self)
        cloud = CloudModel(PROVIDERS[0], environ={}, usage=folder / "usage.jsonl")
        local = LocalModel(metrics=folder / "models.jsonl")
        chain = ModelChain([cloud, local], routes={"plan": [cloud, local]})
        self.assertIs(quiet(chain), chain)
        self.assertEqual((cloud.usage, local.manager.metrics), (None, None))
        self.assertIsNone(quiet(None))

    def test_a_restricted_actor_quiets_its_models_and_an_ordinary_one_does_not(self):
        for mode, kept in (({}, True), ({"read_only": True}, False), ({"dry_run": True}, False)):
            with self.subTest(mode=mode):
                folder = temporary(self)
                cloud = CloudModel(PROVIDERS[0], environ={}, usage=folder / "usage.jsonl")
                local = LocalModel(metrics=folder / "models.jsonl")
                _actor(BrowserDesk(["GitHub"]), agent_model=ModelChain([cloud]), local_model=local, **mode)
                self.assertEqual(cloud.usage is not None, kept)
                self.assertEqual(local.manager.metrics is not None, kept)

    def test_hands_free_said_in_a_restricted_session_saves_no_setting(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = temporary(self)
                with mock.patch("voice_os.ptt.STATE", folder):
                    actor = _actor(BrowserDesk(["GitHub"]), **mode)
                said = actor.accept("hands free on")
                self.assertIn("did not save the hands-free setting", said)
                self.assertEqual(files(folder), {})

    def test_a_tier_0_command_in_read_only_mode_keeps_no_log(self):
        from tests.test_commands import _Project

        class Case(_Project):
            def runTest(self) -> None:
                pass

        case = Case()
        case.setUp()
        self.addCleanup(case.doCleanups)
        (case.root / "notes.txt").write_text("hello", encoding="utf-8")
        actor = _actor(files=case.library, read_only=True)
        actor.runtime.notes["project"] = "demo"
        said = actor.accept("run command ls")
        self.assertIn("notes.txt", said)
        self.assertEqual(case.logs(), [])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("run_command", True))
        ordinary = _actor(files=case.library)
        ordinary.runtime.notes["project"] = "demo"
        ordinary.accept("run command ls")
        self.assertEqual(len(case.logs()), 1)

    def test_stop_in_the_read_only_voice_engine_saves_no_session_file(self):
        from voice_os.approvals import Broker
        from voice_os.authgate import EffectLog, Gateway
        from voice_os.dictate import Dictator
        from voice_os.session import Session

        for read_only, kept in ((True, False), (False, True)):
            with self.subTest(read_only=read_only):
                folder = temporary(self)
                session = Session(mode="dictation", path=folder / "session.json")
                gateway = Gateway(Broker(), effects=EffectLog.memory())  # the listen path's own (RFC-01 Q2)
                self.assertEqual(Dictator(None, None, None, session, gateway=gateway, read_only=read_only).stop(),
                                 "Stopped.")
                self.assertEqual(session.mode, "idle")
                self.assertEqual((folder / "session.json").exists(), kept)

    def test_a_restricted_jobs_board_settles_and_prunes_nothing(self):
        folder = temporary(self)
        jobs = folder / "jobs"
        writer = Board(jobs, home=folder)
        for job_id, state, days in (("old", "done", 40), ("left-running", "running", 1)):
            writer.save(Job(job_id, "codex", "1", str(folder), "demo", "r", state=state))
            stamp = time.time() - days * 24 * 3600
            os.utime(jobs / job_id / "job.json", (stamp, stamp))
        before = files(jobs)
        board = Board(jobs, home=folder, persist=False)
        self.assertEqual((board.recovered, board.pruned), (0, 0))
        self.assertEqual(files(jobs), before)
        self.assertEqual(sorted(path.name for path in jobs.iterdir()), ["left-running", "old"])


class ReviewFollowUpTests(unittest.TestCase):
    """The review of 2026-11-14: a live job adopted, a WAL database's side files, and what a restricted session's
    schedule check still says."""

    def test_a_restricted_board_does_not_adopt_a_live_job(self):
        from tests.test_agentjobs import SLEEPER, _gone, _kill, _orphan
        from voice_os import agentjobs

        folder = temporary(self)
        jobs = folder / "jobs"
        marker = f"marker-{os.getpid()}-{time.monotonic_ns()}"
        pid = _orphan(marker)
        self.addCleanup(_kill, pid)
        # Past its time limit: a board that adopted it would stop it, and write its answer and record when it ends.
        Board(jobs, home=folder).save(Job("live", "codex", "1", str(folder), "demo", "r", pid=pid,
                                          ticks=agentjobs._ticks(Path("/proc"), pid)[1],
                                          started=time.time() - agentjobs.JOB_SECONDS - 5,
                                          argv=[sys.executable, "-c", SLEEPER, marker]))
        before = files(jobs)
        board = Board(jobs, home=folder, persist=False)
        self.assertEqual(board.running(), [])
        time.sleep(1.5)
        self.assertFalse(_gone(pid), "a restricted board stopped a job it may not touch")
        _kill(pid)
        time.sleep(1.0)
        self.assertEqual(files(jobs), before)

    def _wal(self, folder: Path) -> tuple[Path, sqlite3.Connection]:
        """A WAL-mode database with one row checkpointed into it, and one more only in its -wal file (the writer
        still holds it open, as another Voice OS would)."""
        path = folder / "tasks.sqlite3"
        first = sqlite3.connect(path)
        first.execute("PRAGMA journal_mode=WAL")
        first.execute("CREATE TABLE t (x TEXT)")
        first.execute("INSERT INTO t VALUES ('kept')")
        first.commit()
        first.close()
        writer = sqlite3.connect(path)
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("INSERT INTO t VALUES ('in the wal')")
        writer.commit()
        self.addCleanup(writer.close)
        return path, writer

    def test_a_wal_database_is_copied_without_leaving_side_files(self):
        folder = temporary(self)
        path = folder / "tasks.sqlite3"
        made = sqlite3.connect(path)
        made.execute("PRAGMA journal_mode=WAL")
        made.execute("CREATE TABLE t (x TEXT)")
        made.execute("INSERT INTO t VALUES ('kept')")
        made.commit()
        made.close()
        before = files(folder)
        self.assertEqual(set(before), {"tasks.sqlite3"})
        copy, why = session_copy(path)
        self.assertEqual((why, copy.execute("SELECT x FROM t").fetchall()), ("", [("kept",)]))
        self.assertEqual(files(folder), before)

    def test_a_wal_database_with_a_live_wal_file_is_read_whole_and_left_as_it_is(self):
        folder = temporary(self)
        path, _writer = self._wal(folder)
        before = files(folder)
        self.assertIn("tasks.sqlite3-wal", before)
        copy, why = session_copy(path)
        self.assertEqual(why, "")
        self.assertEqual(sorted(copy.execute("SELECT x FROM t").fetchall()), [("in the wal",), ("kept",)])
        self.assertEqual(files(folder), before)


class RestrictedScheduleCheckTests(unittest.TestCase):
    """A restricted session's schedule check still says what writes nothing; it never fires a stored command or
    writes the file."""

    def _kept(self, *phrases: str, windows: bool = False) -> Path:
        folder = temporary(self)
        box = Scheduled(folder, windows=windows)
        for phrase in phrases:
            box.say(phrase, "approve")
        return folder

    def test_a_due_reminder_is_said_once_and_the_file_not_moved_on(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept("remind me in twenty minutes to stretch")
                before = files(folder)
                box = Scheduled(folder, **mode)
                box.wall.move(minutes=21)
                self.assertEqual(box.tick(), ["Reminder: stretch."])
                self.assertEqual(box.tick(), [])
                self.assertEqual(changed(before, files(folder)), set())

    def test_the_start_report_of_missed_runs_is_said_and_the_file_not_moved_on(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept("at nine pm maximize firefox", windows=True)
                before = files(folder)
                later = Scheduled(folder, moment=datetime(2026, 11, 10, 10, 0, tzinfo=ZONE), windows=True, **mode)
                self.assertEqual(later.tick(), ["While Voice OS was off, these did not run and will not run late: "
                                                "run: maximize firefox, on Sunday at 9:00 PM."])
                self.assertEqual(changed(before, files(folder)), set())

    def test_a_due_stored_command_is_not_run_and_said_so(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept("at nine pm maximize firefox", windows=True)
                before = files(folder)
                box = Scheduled(folder, windows=True, **mode)
                box.wall.move(hours=6, minutes=28, seconds=10)
                said = box.tick()
                self.assertEqual(said, ["Scheduled: maximize firefox. This session changes nothing, so it did not "
                                        "run."])
                self.assertEqual(box.desk.states[box.desk.wid], set())
                self.assertEqual(box.tick(), [])
                self.assertEqual(changed(before, files(folder)), set())

    def test_an_in_memory_reminder_still_works_in_a_window_session(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = temporary(self)
                box = Scheduled(folder, **mode)
                self.assertEqual(box.say("remind me in twenty minutes to stretch"),
                                 "I will remind you in 20 minutes to stretch. Reminders are lost if Voice OS closes.")
                self.assertEqual(files(folder), {})
                self.assertIn("stretch", box.say("what is scheduled"))

    def test_ordinary_mode_still_fires_the_stored_command(self):
        folder = self._kept("at nine pm maximize firefox", windows=True)
        box = Scheduled(folder, windows=True)
        box.wall.move(hours=6, minutes=28, seconds=10)
        box.tick()
        self.assertNotEqual(box.desk.states[box.desk.wid], set())


if __name__ == "__main__":
    unittest.main()
