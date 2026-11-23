"""One approval broker: tiers decide the words, a grant is spent once on what was asked, Stop drops it."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import tests.test_agentjobs as agentjob_tests
from tests.test_assistant import FakeAssistant
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_m1 import Desk
from tests.test_m2 import step
from voice_os import panel
from voice_os.approvals import CHANGED, EXPIRED, GONE, PHRASE, Broker
from voice_os.assistant import Answer
from voice_os.cancel import CancelToken
from voice_os.registry import CAPABILITIES, Capability
from voice_os.runtime import Runtime
from voice_os.task import Task
from tests.grants import with_grant

# The contract every capability states (voice_os.contracts); these fakes only stand in for one.
FAKE_CONTRACT = {"verify_level": "self_reported", "method": "read", "target_kind": "none",
                 "expects": "The fake step says what it did.", "effects": frozenset(),
                 "category": "search-information", "rollback": "", "reversible": "yes"}


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _ask(broker: Broker, clock: Clock, tier: int = 2, arguments: dict | None = None, on_drop=None, owner: str = "runtime"):
    return broker.ask(owner, capability="save_note", arguments=arguments or {"text": "hello"}, tier=tier,
                      summary="save the note", seconds=15.0, clock=clock, task_id="t1", step_id="s1", on_drop=on_drop)


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.broker = Broker()

    def test_only_tiers_two_and_three_can_be_asked_for(self):
        for tier in (0, 1, 4, 5):
            with self.subTest(tier=tier):
                with self.assertRaises(ValueError):
                    _ask(self.broker, self.clock, tier=tier)
        self.assertIsNone(self.broker.waiting())

    def test_the_tier_decides_the_words(self):
        request = _ask(self.broker, self.clock, tier=3)
        self.assertEqual(request.phrase, "approve submit")
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 3), PHRASE)
        self.assertIs(self.broker.waiting(), request)
        self.assertEqual(self.broker.grant(request, "approve submit", "save_note", {"text": "hello"}, 3), "")
        request = _ask(self.broker, self.clock, tier=2)
        self.assertEqual(self.broker.grant(request, "approve submit", "save_note", {"text": "hello"}, 2), PHRASE)
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), "")

    def test_a_grant_is_spent_once(self):
        request = _ask(self.broker, self.clock)
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), "")
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertIsNone(self.broker.waiting())

    def test_a_grant_cannot_be_moved_to_other_arguments_another_capability_or_a_higher_tier(self):
        for capability, arguments, tier in (("save_note", {"text": "rm -rf"}, 2), ("send_message", {"text": "hello"}, 2),
                                            ("save_note", {"text": "hello"}, 3)):
            with self.subTest(capability=capability, arguments=arguments, tier=tier):
                request = _ask(self.broker, self.clock)
                self.assertEqual(self.broker.grant(request, "approve", capability, arguments, tier), CHANGED)
                # Refused once is refused for good: the right action cannot follow on the same grant.
                self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)

    def test_time_runs_out(self):
        request = _ask(self.broker, self.clock)
        self.clock.now = 15.5
        self.assertIsNone(self.broker.waiting())
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), EXPIRED)
        self.assertEqual(self.broker.history[-1]["event"], "expired")

    def test_a_new_request_supersedes_the_old_one_and_its_owner_forgets_it(self):
        dropped: list[str] = []
        first = _ask(self.broker, self.clock, on_drop=lambda: dropped.append("first"))
        second = _ask(self.broker, self.clock, arguments={"text": "other"}, owner="forms")
        self.assertEqual(dropped, ["first"])
        self.assertEqual(self.broker.grant(first, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertIs(self.broker.waiting("forms"), second)
        self.assertIsNone(self.broker.waiting("runtime"))

    def test_stop_drops_what_waits(self):
        dropped: list[str] = []
        request = _ask(self.broker, self.clock, on_drop=lambda: dropped.append("x"))
        self.assertTrue(self.broker.cancel())
        self.assertEqual(dropped, ["x"])
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertFalse(self.broker.cancel())

    def test_reject_ends_only_the_request_that_waits(self):
        old = _ask(self.broker, self.clock)
        new = _ask(self.broker, self.clock)
        self.assertFalse(self.broker.reject(old))
        self.assertFalse(self.broker.reject(None))
        self.assertIs(self.broker.waiting(), new)
        self.assertTrue(self.broker.reject(new))
        self.assertEqual(self.broker.grant(new, "approve", "save_note", {"text": "hello"}, 2), GONE)

    def test_the_time_to_answer_starts_once_when_the_question_has_been_said(self):
        request = _ask(self.broker, self.clock)
        # The reply that asked was still playing at the old deadline.
        self.clock.now = 40.0
        self.assertTrue(self.broker.heard(request))
        self.assertIs(self.broker.waiting(), request)
        self.assertEqual(self.broker.history[-1]["event"], "heard")
        # A later reply does not keep an old question alive: its time is counted once, from the end of its own reply.
        self.clock.now = 54.0
        self.assertFalse(self.broker.heard(request))
        self.clock.now = 55.5
        self.assertIsNone(self.broker.waiting())
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), EXPIRED)
        self.assertFalse(self.broker.heard(request))
        # A request that is not the one waiting (superseded, or none) is never given time.
        old = _ask(self.broker, self.clock)
        _ask(self.broker, self.clock)
        self.assertFalse(self.broker.heard(old))
        self.assertFalse(self.broker.heard(None))

    def test_the_trail_keeps_ids_and_digests_not_arguments(self):
        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        broker = Broker(trail=trail)
        request = _ask(broker, self.clock, arguments={"text": "my private words"})
        broker.grant(request, "approve", "save_note", {"text": "my private words"}, 2)
        lines = [json.loads(line) for line in trail.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([line["event"] for line in lines], ["requested", "granted"])
        self.assertEqual({line["request"] for line in lines}, {request.request_id})
        self.assertNotIn("private", trail.read_text(encoding="utf-8"))
        self.assertEqual(trail.stat().st_mode & 0o777, 0o600)


def _note_capability(calls: list[str], tier: int = 2) -> Capability:
    return Capability("save_note", tier, 2.0, 0, False, frozenset({"text"}),
                      lambda arguments, _ctx: calls.append(arguments["text"]) or "Saved.",
                      lambda _a, _c, said: (said == "Saved.", "saved"), **FAKE_CONTRACT)


class RuntimeBindingTests(unittest.TestCase):
    def setUp(self):
        self.calls: list[str] = []
        self.runtime = Runtime(Desk(), CancelToken(), capabilities={**CAPABILITIES, "save_note": _note_capability(self.calls)}, gateway=memory_gateway())

    def test_a_step_changed_after_the_question_does_not_run_on_the_old_approve(self):
        task = Task("note", "save the note", 2, [step("save_note", {"text": "hello"})])
        self.assertEqual(self.runtime.execute(task), "Say approve to save the note.")
        task.steps[0].arguments["text"] = "something else"
        self.assertEqual(self.runtime.approve("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.runtime.audit.records[-1]["evidence"], "approval changed")
        self.assertEqual(self.runtime.approve("approve"), "There is nothing to approve.")

    def test_a_step_whose_tier_rose_needs_a_new_question(self):
        task = Task("note", "save the note", 2, [step("save_note", {"text": "hello"})])
        self.runtime.execute(task)
        self.runtime.capabilities["save_note"] = _note_capability(self.calls, tier=3)
        self.assertEqual(self.runtime.approve("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertEqual(self.calls, [])

    def test_a_newer_question_takes_the_place_of_the_older_one(self):
        first = Task("one", "save the first note", 2, [step("save_note", {"text": "first"})])
        second = Task("two", "save the second note", 2, [step("save_note", {"text": "second"})])
        self.runtime.execute(first)
        self.runtime.execute(second)
        self.assertEqual(first.status, "cancelled")
        self.assertEqual(self.runtime.approve("approve"), "Saved.")
        self.assertEqual(self.calls, ["second"])

    def test_tier_four_is_never_asked(self):
        task = Task("x", "run sudo", 4, [step("save_note", {"text": "sudo"})])
        self.assertEqual(self.runtime.execute(task), "I cannot do that.")
        self.assertIsNone(self.runtime.approvals.waiting())
        self.assertEqual(self.calls, [])


class ActorTests(unittest.TestCase):
    def _actor(self, text: str):
        desk = BrowserDesk(["New Tab"])
        model = FakeAssistant(answer=Answer(text=text, model="stub", stop_reason="end_turn"))
        actor = _actor(desk, screen=BrowserScreen(desk, {}), local_model=model, spawn=lambda argv: desk._show("GitHub"))
        return desk, actor

    def test_stop_drops_a_waiting_plan_so_a_later_approve_runs_nothing(self):
        desk, actor = self._actor('{"steps": ["open git hub"]}')
        said = actor.accept("please get me over to the github website now")
        self.assertTrue(said.startswith("Plan with 1 step"), said)
        self.assertEqual(actor.approvals.waiting().owner, "actor")
        self.assertEqual(actor.accept("stop"), "Stopped.")
        actor.use_cancel(CancelToken())
        self.assertIsNone(actor.approvals.waiting())
        self.assertNotEqual(actor.accept("approve"), "Done, 1 steps. GitHub is open.")
        self.assertEqual(actor.tasks.count(), 0)
        self.assertEqual(actor.runtime.audit.records, [])

    def test_one_broker_serves_the_runtime_forms_writer_and_actor(self):
        _desk, actor = self._actor('{"steps": []}')
        self.assertIs(actor.runtime.approvals, actor.approvals)
        self.assertIs(actor.forms.approvals, actor.approvals)
        self.assertIs(actor.writer.approvals, actor.approvals)

    def test_a_plan_question_cannot_be_granted_after_it_expired(self):
        _desk, actor = self._actor('{"steps": ["open git hub"]}')
        actor.accept("please get me over to the github website now")
        ticket = actor.approvals.waiting()
        assert ticket is not None
        ticket.deadline = ticket.clock() - 1
        self.assertEqual(actor.accept("approve"), "That question expired. Ask again.")
        self.assertEqual(actor.tasks.count(), 0)


# Piper says about 13 characters a second: 52,780 bytes of 22,050 Hz 16-bit audio for "Firefox is open." (TESTLOG).
SPOKEN_CHARACTERS_A_SECOND = 13.0


class Spoken:
    """The window's two ways to hear and answer (panel.Panel._hands_free_act and _worker, held button), run on a
    stand-in window with no GTK. Its voice takes as long as Piper's, on the clock the approvals are timed by, and
    nothing can be heard while it speaks, as in the window."""

    def __init__(self, actor, clock: Clock) -> None:
        self.actor = actor
        self.clock = clock
        self.said: list[str] = []
        self.seconds: list[float] = []

    def _play(self, text: str, _token=None) -> None:
        self.said.append(text)
        self.seconds.append(len(text) / SPOKEN_CHARACTERS_A_SECOND)
        self.clock.now += self.seconds[-1]

    def _window(self, heard: str = "") -> SimpleNamespace:
        fake = SimpleNamespace(
            actor=self.actor, _closed=False, _worker_alive=False, _worker_lock=threading.Lock(), holding=True,
            cancel=None, speaking=False,
            _quiet_until=0.0, hands_free=None, _set_heard=lambda _text: None, _idle_show=lambda *_args: None,
            _idle_board=lambda: None, _orb_reply=lambda _text: False, _confirm=lambda _text: None,
            _resting=lambda: ("Idle", ""), _hint=lambda: "", _finish_worker=lambda: False,
            _listen_and_act=lambda _token: self.actor.accept(heard),
        )
        fake._speak = lambda text, token: panel.Panel._speak(fake, text, token)
        return fake

    def hands_free(self, heard: str) -> str:
        with mock.patch.object(panel, "speak", self._play), mock.patch("gi.repository.GLib.idle_add", return_value=1):
            panel.Panel._hands_free_act(self._window(), heard)
        return self.said[-1]

    def held(self, heard: str) -> str:
        with mock.patch.object(panel, "speak", self._play), mock.patch("gi.repository.GLib.idle_add", return_value=1):
            panel.Panel._worker(self._window(heard), CancelToken())
        return self.said[-1]


class SpokenQuestionTests(unittest.TestCase):
    """The time to answer a question starts when the reply that asks it has been said. Listening pauses while Voice OS
    speaks, so 15 seconds counted from the moment of asking ran out while a long preview was still playing."""

    def test_a_save_preview_longer_than_the_window_can_still_be_approved_after_it_is_said(self):
        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = _actor(Desk())
        actor.runtime.home = home
        clock = Clock()
        actor.runtime.clock = clock
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one"),
                                          ("Page two", "Second finding.", "https://example.org/two?q=robots")]
        spoken = Spoken(actor, clock)
        said = spoken.hands_free("save the summary to a text file called robotics findings")
        self.assertTrue(said.endswith("Say approve to Save the page summaries as a text file called robotics findings "
                                      "in your documents folder."), said)
        # The preview alone takes longer to say than the whole window.
        self.assertGreater(spoken.seconds[-1], 15.0)
        # Some seconds to press, speak and be understood.
        clock.now += 8.0
        said = spoken.hands_free("approve")
        self.assertEqual(said, "Made the file robotics-findings.txt in Documents with 2 summaries and their web "
                               "addresses.")
        self.assertTrue((home / "Documents" / "robotics-findings.txt").is_file())
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_the_window_still_closes_fifteen_seconds_after_the_question_was_said(self):
        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = _actor(Desk())
        actor.runtime.home = home
        clock = Clock()
        actor.runtime.clock = clock
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one")]
        spoken = Spoken(actor, clock)
        spoken.hands_free("save the summary to a text file called robotics findings")
        self.assertEqual(actor.runtime.pending_until, clock.now + 15.0)
        clock.now += 15.5
        self.assertEqual(spoken.hands_free("approve"), "That approval expired.")
        self.assertFalse((home / "Documents" / "robotics-findings.txt").exists())


class SpokenAgentPlanTests(agentjob_tests.Fixture):
    """The coding-agent plan (agentjobs.goal_start: agent, version, folder, path, request) is a long sentence before
    "approve submit"; held-button "approve submit" said after it must still find the question waiting."""

    @with_grant("signal")
    def test_approve_submit_said_after_the_plan_sentence_starts_the_job(self):
        clock = Clock()
        self.actor.runtime.clock = clock
        spoken = Spoken(self.actor, clock)
        said = spoken.held("ask codex to inspect my robotics repository and explain the failing tests")
        self.assertTrue(said.startswith("Say approve submit to send this request to Codex 0.166.0, read-only, in "
                                        "Robotics-Sim"), said)
        self.assertGreater(spoken.seconds[-1], 15.0)
        clock.now += 8.0
        said = spoken.held("approve submit")
        self.assertNotEqual(said, "That approval expired.")
        self.assertTrue(agentjob_tests._wait(lambda: self.record("codex") is not None), said)
        self.assertEqual(self.board.latest("codex").agent, "codex")



class TrailTwoWritersTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's L3: the window and ``voice-os listen`` both write state/approvals.jsonl
    (BC-5). Its size check, rotation and append happen under one inter-process lock, so two writers rotating at once
    lose nothing (its P6); and a short write ends its half line and raises instead of finishing after another writer's
    line (its P4c)."""

    def test_two_writers_rotating_at_once_lose_no_line(self):
        import os

        from voice_os import approvals

        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        window, listen = Broker(trail=trail), Broker(trail=trail)
        with mock.patch.object(approvals, "TRAIL_LIMIT", 400):
            for number in range(6):  # the trail just past its limit, with lines worth keeping
                window.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only",
                            task=f"kept{number}")
            before = [json.loads(line)["task"] for line in trail.read_text().splitlines()]
            real_lstat = os.lstat
            other: list[threading.Thread] = []

            def interleaved(path, *args, **kwargs):
                found = real_lstat(path, *args, **kwargs)
                if not other and Path(path) == trail:
                    # The other process writes now, between this writer's size check and its rotation.
                    other.append(threading.Thread(target=lambda: listen.note(
                        "previewed", owner="forms", capability="fill_form", tier=2, reason="dry_run", task="listen")))
                    other[0].start()
                    other[0].join(0.05)  # it waits for the lock this writer holds
                return found

            with mock.patch("voice_os.approvals.os.lstat", side_effect=interleaved):
                window.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only", task="window")
            other[0].join(5)
        old = trail.with_suffix(".old.jsonl")
        kept = [json.loads(line)["task"] for line in old.read_text().splitlines()] if old.exists() else []
        now = [json.loads(line)["task"] for line in trail.read_text().splitlines()]
        self.assertEqual([task for task in before if task not in kept + now], [])
        self.assertIn("window", now)
        self.assertIn("listen", now)

    def test_a_short_write_ends_its_line_and_another_writer_s_line_stays_whole(self):
        import os

        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        broker, other = Broker(trail=trail), Broker(trail=trail)  # the window's and the listen path's
        real_write = os.write
        state = {"n": 0}
        writer: list[threading.Thread] = []

        def short_then_other(fd: int, data) -> int:
            state["n"] += 1
            if state["n"] == 1:
                written = real_write(fd, bytes(data[:20]))
                # The other writer writes now, between this line's first part and the rest of it.
                writer.append(threading.Thread(target=lambda: other.note(
                    "previewed", owner="forms", capability="fill_form", tier=2, reason="dry_run")))
                writer[0].start()
                writer[0].join(0.05)
                return written
            return real_write(fd, data)

        with mock.patch("voice_os.approvals.os.write", side_effect=short_then_other):
            broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only")
            writer[0].join(5)
        whole = []
        for line in trail.read_text().splitlines():
            try:
                whole.append(json.loads(line)["event"])
            except ValueError:
                whole.append("torn")
        self.assertEqual(whole, ["torn", "previewed"])  # the half line is ended; the other writer's line is whole
        broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only")
        self.assertEqual(json.loads(trail.read_text().splitlines()[-1])["event"], "blocked")



class TrailKeptTests(unittest.TestCase):
    """GATE-2 fix round 2, the C2 re-check's N2 and N4: a line whose write finds the trail's lock busy is kept and
    written, in its order, before the next one, and drops past the bound are counted; a wider lock file is made 600."""

    @staticmethod
    def _note(broker: Broker, task: str) -> None:
        broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only", task=task)

    def test_a_line_the_busy_lock_kept_out_is_written_before_the_next_and_drops_are_counted(self):
        import fcntl
        import os

        from voice_os import approvals

        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        broker = Broker(trail=trail)
        self._note(broker, "before")
        held = os.open(trail.with_name(trail.name + ".lock"), os.O_RDWR)
        fcntl.flock(held, fcntl.LOCK_EX)  # another process holds the trail's lock (a writer stopped part way)
        try:
            with mock.patch.object(approvals, "TRAIL_LOCK_WAIT", 0.01), mock.patch.object(approvals, "TRAIL_KEPT", 2):
                for task in ("while-1", "while-2", "while-3"):
                    self._note(broker, task)
                self.assertEqual([json.loads(line)["task"] for line in trail.read_text().splitlines()], ["before"])
                fcntl.flock(held, fcntl.LOCK_UN)
                self._note(broker, "after")
        finally:
            os.close(held)
        lines = [json.loads(line) for line in trail.read_text().splitlines()]
        self.assertEqual([(line["task"], line.get("lost")) for line in lines],
                         [("before", None), ("while-2", 1), ("while-3", None), ("after", None)])

    def test_a_kept_line_is_written_when_the_process_ends_normally(self):
        # Fix round 3 (the C2 re-check 2's N2 residual, its P17a): one phrase of "voice-os run" keeps a line while the
        # window holds the lock, and ends; the line is written at its normal end, as the effect log's kept events are.
        import fcntl
        import os
        import subprocess
        import sys

        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        self._note(Broker(trail=trail), "before")
        held = os.open(trail.with_name(trail.name + ".lock"), os.O_RDWR)
        fcntl.flock(held, fcntl.LOCK_EX)
        child = subprocess.Popen([sys.executable, "-c", (
            "import sys\nfrom pathlib import Path\nfrom voice_os.approvals import Broker\n"
            f"broker = Broker(trail=Path({str(trail)!r}))\n"
            "broker.note('blocked', owner='forms', capability='fill_form', tier=2, reason='read_only', task='kept')\n"
            "print('kept', flush=True)\nsys.stdin.read()\n")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": "src"})
        try:
            self.assertEqual(child.stdout.readline().strip(), "kept")  # the line waits: the lock is held
            self.assertEqual([json.loads(line)["task"] for line in trail.read_text().splitlines()], ["before"])
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)
            os.close(held)
        child.communicate("", timeout=20)  # it ends normally
        self.assertEqual([json.loads(line)["task"] for line in trail.read_text().splitlines()], ["before", "kept"])

    def test_a_wider_lock_file_is_made_600(self):
        import os
        import stat

        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        lock = trail.with_name(trail.name + ".lock")
        lock.write_text("")
        os.chmod(lock, 0o644)
        self._note(Broker(trail=trail), "one")
        self.assertEqual(stat.S_IMODE(os.stat(lock).st_mode), 0o600)
        self.assertEqual(len(trail.read_text().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
