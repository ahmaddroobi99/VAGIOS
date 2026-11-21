"""RFC-01 unit A6 (GATE-2 of Phase 3): the actor's own questions and the fix job's lease through the gateway.

- E4 (RFC-01 §1): in read-only mode "forget my tasks" then "approve submit" deletes nothing; and the gateway itself
  refuses the question there, recorded, whatever the caller checked first.
- BC-1 and BC-2 (Ahmad, Q3, 2026-11-14), with F1's words: a question whose approve acts is refused in read-only and
  dry-run mode before it is asked; one whose approve only hands steps to the runtime (run_plan, resume_plan) is still
  asked (authz.DELEGATED_PAIRS). Every decision is recorded (C2).
- The question's action runs only inside ``Gateway.executing`` with the spoken grant of its own question; reject,
  expiry, Stop, a revoked scope and an unwritable record each run nothing, with today's words.
- The lease opens only from the lease question's own grant, inside its block; Stop ends it.
- Stop's order (safety first, records after) with the actor's question and the lease, while another process holds
  the effect log's lock.

Fakes only: nothing runs on the desktop, temporary folders only.
"""

from __future__ import annotations

import json
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_authgate import _folder, _hold_the_lock, _in_thread
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_readonly_confirm_gap import _stored_task
from voice_os import authgate, authz, policy
from voice_os.authz import AuthorisationRequest

READ_ONLY = "I am in read-only mode, so I changed nothing and did not ask."
DRY_RUN = "This is a dry run, so I changed nothing and did not ask."
EFFECT_QUESTIONS = ("forget_tasks", "create_schedule", "lease", "resume_task", "rewrite_draft")
DELEGATED = ("run_plan", "resume_plan")


def _logged_actor(case: unittest.TestCase, **mode: object):
    """An actor whose effect log and approvals trail are files in a temporary folder."""
    folder = _folder(case)
    actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE),
                   approvals_log=folder / "approvals.jsonl", **mode)
    return actor, folder


def _actor_events(actor, capability: str) -> list[dict[str, object]]:
    return [event for event in actor.gateway.effects.events
            if event["owner"] == "actor" and event["capability"] == capability]


def _trail(folder: Path) -> list[dict[str, object]]:
    path = folder / "approvals.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


class E4Tests(unittest.TestCase):
    """RFC-01 §1 E4: written first (GATE-2 step 1). At 34b7061 the first passes already (F1's own check refuses in
    read-only mode); the second fails there, since the gateway decided no actor question."""

    def test_e4_read_only_forget_then_approve_submit_deletes_nothing(self):
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=_stored_task(), read_only=True)
        said = [actor.accept("forget my tasks"), actor.accept("approve submit")]
        self.assertEqual(actor.tasks.count(), 1, f"read-only mode deleted stored tasks; replies: {said}")
        self.assertIsNone(actor.confirm_ticket)

    def test_e4_the_gateway_refuses_forget_in_read_only_and_records_it_whatever_the_caller_checked(self):
        actor, folder = _logged_actor(self, read_only=True)
        deleted: list[str] = []
        said = actor._ask_confirm("Say approve submit to delete 1 stored task, or reject.",
                                  lambda: deleted.append("deleted") or "Deleted.", "forget_tasks", {"tasks": ["t1"]})
        self.assertEqual(said, READ_ONLY)
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual((deleted, actor.gateway.waiting()), ([], None))
        events = _actor_events(actor, "forget_tasks")
        self.assertEqual([(event["event"], event["reason"]) for event in events],
                         [("requested", "ok"), ("denied", "read_only")])
        self.assertEqual((events[0]["tier"], events[0]["effects"], events[0]["category"]),
                         (3, ["memory"], "persistent-memory"))
        self.assertIn("blocked", [line["event"] for line in _trail(folder)])


class CallerModeTests(unittest.TestCase):
    """GATE-2 fix round 1, the auth review's M-3: where a caller's own mode check answers before its question, the
    gateway still decides and records the refusal (denied read_only or dry_run), with the caller's words unchanged:
    E4's real phrases, a schedule's create, the fix job's lease and a phrase planned for a schedule in read-only."""

    def test_e4_the_real_phrases_are_refused_by_the_gateway_and_recorded(self):
        for mode, words in (({"read_only": True}, "I am in read-only mode, so I kept the 1 stored task. Nothing was "
                                                  "deleted."),
                            ({"dry_run": True}, "I would delete 1 stored task. This is a dry run, so nothing was "
                                                "deleted.")):
            with self.subTest(mode=mode):
                actor, _folder_ = _logged_actor(self, tasks=_stored_task(), **mode)
                said = [actor.accept("forget my tasks"), actor.accept("approve submit")]
                self.assertEqual(said, [words, "There is nothing to approve."])
                self.assertEqual(actor.tasks.count(), 1)
                self.assertEqual([(event["event"], event["reason"]) for event in _actor_events(actor, "forget_tasks")],
                                 [("requested", "ok"), ("denied", next(iter(mode)))])

    def test_a_schedule_s_create_is_refused_by_the_gateway_and_recorded(self):
        from tests.test_schedules import Scheduled

        for mode in ({"read_only": True}, {"dry_run": True}):
            with self.subTest(mode=mode):
                box = Scheduled(**mode)
                said = box.say("every weekday at nine read my notes")
                self.assertTrue(said.startswith("Read only mode" if "read_only" in mode else "I would schedule"), said)
                self.assertEqual([(event["event"], event["reason"]) for event in box.actor.gateway.effects.events
                                  if event["capability"] == "create_schedule"],
                                 [("requested", "ok"), ("denied", next(iter(mode)))])

    def test_the_fix_job_s_lease_is_refused_by_the_gateway_and_recorded(self):
        from tests import test_fixes

        for mode in ("read_only", "dry_run"):
            with self.subTest(mode=mode):
                test_fixes.FixTests.setUp(self)  # the calculator project, approved, open in VS Code
                if mode == "read_only":
                    self.actor.runtime.read_only = True
                else:
                    self.actor.dry_run = True
                self.assertEqual(self.actor.accept("fix the failing tests"),
                                 "I would fix the failing tests of calc. Dry run and read only mode change nothing.")
                self.assertEqual([(event["event"], event["reason"]) for event in self.actor.gateway.effects.events
                                  if event["capability"] == "lease"], [("requested", "ok"), ("denied", mode)])

    def test_a_phrase_planned_in_read_only_is_refused_by_the_gateway_and_recorded(self):
        actor, _folder_ = _logged_actor(self, read_only=True)
        self.assertEqual(actor.runtime.spec_for("close this window"), "I am in read-only mode, so I can only look and read.")
        self.assertEqual([(event["owner"], event["event"], event["reason"]) for event in actor.gateway.effects.events
                          if event["capability"] == "close_window"],
                         [("runtime", "requested", "ok"), ("runtime", "denied", "read_only")])


class ModeTests(unittest.TestCase):
    """BC-1 and BC-2, F1's words: every question whose approve acts, refused before it is asked and recorded."""

    def test_a_question_whose_approve_acts_is_refused_in_read_only_and_dry_run_and_recorded(self):
        for capability in EFFECT_QUESTIONS:
            for mode, words, reason in (({"read_only": True, "dry_run": False}, READ_ONLY, "read_only"),
                                        ({"read_only": False, "dry_run": True}, DRY_RUN, "dry_run")):
                with self.subTest(capability=capability, mode=mode):
                    actor, _folder_ = _logged_actor(self, **mode)
                    ran: list[str] = []
                    said = actor._ask_confirm("Say approve to go on, or reject.",
                                              lambda ran=ran: ran.append("ran") or "Ran.", capability, {})
                    self.assertEqual(said, words)
                    self.assertEqual(said, policy.question_refusal(capability, **mode))  # type: ignore[arg-type]
                    self.assertEqual((ran, actor.confirm_ticket, actor.gateway.waiting()), ([], None, None))
                    self.assertEqual([(event["event"], event["reason"]) for event in _actor_events(actor, capability)],
                                     [("requested", "ok"), ("denied", reason)])

    def test_a_question_that_only_hands_steps_to_the_runtime_is_still_asked_in_every_mode(self):
        self.assertEqual({action for _owner, action in authz.DELEGATED_PAIRS},
                         {name for name, kind in policy.ACTOR_QUESTIONS.items() if kind == policy.DELEGATED})
        for capability in DELEGATED:
            for mode in ({}, {"read_only": True}, {"dry_run": True}):
                with self.subTest(capability=capability, mode=mode):
                    actor, _folder_ = _logged_actor(self, **mode)
                    held: list[object] = []
                    said = actor._ask_confirm("Say approve to run it, or reject.",
                                              lambda held=held: held.append(authgate.current()) or "Ran.",
                                              capability, {})
                    self.assertEqual(said, "Say approve to run it, or reject.")
                    self.assertEqual(actor.accept("approve"), "Ran.")
                    grant, kinds = held[0]  # type: ignore[misc]
                    self.assertEqual((grant.owner, grant.scope.capability, grant.via), ("actor", capability, "spoken"))
                    self.assertEqual(kinds, authz.OWNER_CONTRACTS[("actor", capability)][0])
                    names = [event["event"] for event in _actor_events(actor, capability)]
                    # GATE-3 step 0 (entry 85, N-5): then what it proved; no task ran, so nothing was.
                    self.assertEqual(names, ["requested", "authorized", "attempted", "completed", "verification_failed"])


class AskAnswerTests(unittest.TestCase):
    """The question decided by the gateway, its action run under the spoken grant; the refusals with today's words."""

    def _ask(self, actor, capability: str = "resume_task", ran: list[object] | None = None) -> str:
        ran = [] if ran is None else ran
        return actor._ask_confirm("Say approve to resume it, or reject.",
                                  lambda: ran.append(authgate.current()) or "Resumed.", capability, {"task": "t1"})

    def test_an_approved_question_runs_its_action_under_its_own_grant_and_shares_one_correlation_id(self):
        actor, _folder_ = _logged_actor(self)
        ran: list[object] = []
        self.assertEqual(self._ask(actor, ran=ran), "Say approve to resume it, or reject.")
        self.assertEqual(actor.gateway.waiting().tier, 2)
        self.assertEqual(actor.accept("approve"), "Resumed.")
        grant, kinds = ran[0]  # type: ignore[misc]
        self.assertEqual((grant.owner, grant.scope.capability, grant.tier, kinds),
                         ("actor", "resume_task", 2, frozenset({"memory"})))
        events = _actor_events(actor, "resume_task")
        # GATE-3 step 0 (entry 85, N-5): then what it proved; task t1 is not stored, so its resume proved nothing.
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verification_failed"])
        self.assertEqual(len({event["correlation_id"] for event in events}), 1)
        self.assertIsNone(authgate.current())  # held only inside the block

    def test_reject_expiry_and_the_wrong_words_run_nothing_and_keep_their_words(self):
        actor, _folder_ = _logged_actor(self)
        ran: list[object] = []
        self._ask(actor, ran=ran)
        self.assertEqual(actor.accept("reject"), "Rejected. Nothing ran.")
        self._ask(actor, "forget_tasks", ran)
        self.assertEqual(actor.accept("approve"), "Say approve submit. Nothing has run.")
        with mock.patch("voice_os.approvals.Request.expired", return_value=True):
            self.assertEqual(actor.accept("approve submit"), "That question expired. Ask again.")
        self.assertEqual(ran, [])
        ends = [(event["capability"], event["reason"]) for event in actor.gateway.effects.events
                if event["event"] == "denied"]
        self.assertEqual(ends, [("resume_task", "rejected"), ("forget_tasks", "expired")])

    def test_stop_drops_the_question_and_a_question_asked_after_it_is_decided_afresh(self):
        actor, _folder_ = _logged_actor(self)
        ran: list[object] = []
        self._ask(actor, ran=ran)
        self.assertEqual(actor.accept("stop"), "Stopped.")
        actor.use_cancel(type(actor.cancel)())  # the window's next utterance has a token of its own
        actor.accept("approve")
        self.assertEqual((ran, actor.confirm_ticket), ([], None))
        self._ask(actor, ran=ran)
        self.assertEqual(actor.accept("approve"), "Resumed.")
        self.assertEqual(len(ran), 1)
        reasons = [event["reason"] for event in _actor_events(actor, "resume_task") if event["event"] == "denied"]
        self.assertEqual(reasons, ["dropped"])

    def test_a_record_that_cannot_be_written_runs_nothing(self):
        actor, _folder_ = _logged_actor(self)
        ran: list[object] = []
        self._ask(actor, ran=ran)

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        actor.gateway.effects._sync = broken
        self.assertEqual(actor.accept("approve"), authgate.UNRECORDED)
        self.assertEqual(ran, [])
        # And while the log is unhealthy, the next question is not even asked.
        self.assertEqual(self._ask(actor, ran=ran), authgate.UNRECORDED)
        self.assertIsNone(actor.gateway.waiting())

    def test_a_revoked_scope_is_refused_before_anything_is_asked_and_recorded(self):
        actor, folder = _logged_actor(self)
        actor.gateway.revoke(owner="actor")
        ran: list[object] = []
        self.assertEqual(self._ask(actor, ran=ran), policy.UNLISTED)
        self.assertEqual((ran, actor.gateway.waiting()), ([], None))
        self.assertEqual([event["reason"] for event in _actor_events(actor, "resume_task") if event["event"] == "denied"],
                         ["revoked"])
        self.assertIn("revoked", [line.get("reason") for line in _trail(folder) if line["event"] == "blocked"])


class LeaseTests(unittest.TestCase):
    """The fix job's lease (RFC-01 §4.4): opened only by the lease question's own spoken grant, inside its block."""

    def _leased_step(self, actor) -> authz.Decision:
        return actor.gateway.authorise(AuthorisationRequest(
            owner="runtime", capability="run_tests", tier=2, tier_source="registry", arguments={"project": "calc"},
            summary="run the tests", seconds=15.0, read_only=False, dry_run=False, project="calc"))

    def _job(self, actor, seen: list[object]):
        def job() -> str:
            actor.gateway.open_lease(actor.last_granted, project="calc", capabilities=frozenset({"run_tests"}), uses=2,
                                     seconds=60.0)
            try:
                decision = self._leased_step(actor)
                seen.append(decision)
                return "Leased."
            finally:
                actor.gateway.end_lease("done")
        return job

    def test_the_lease_opens_inside_its_question_s_grant_and_covers_the_job_s_steps(self):
        actor, folder = _logged_actor(self)
        seen: list[object] = []
        actor._ask_confirm("Say approve to let me, or reject.", self._job(actor, seen), "lease",
                           {"job": "fix the failing tests", "project": "calc"})
        self.assertEqual(actor.accept("approve"), "Leased.")
        decision = seen[0]
        self.assertEqual((decision.verdict, decision.reason, decision.grant.via),  # type: ignore[attr-defined]
                         (authz.Verdict.ALLOW, "lease", "lease"))
        self.assertIsNone(actor.approvals.lease)  # ended with the job
        events = [line["event"] for line in _trail(folder)]
        self.assertLess(events.index("lease_opened"), events.index("lease_used"))
        self.assertIn("lease_done", events)
        lease_events = _actor_events(actor, "lease")
        # GATE-3 step 0 (entry 85, N-5): the job's proof is the project's last test run, and this job ran none.
        self.assertEqual([event["event"] for event in lease_events],
                         ["requested", "authorized", "attempted", "completed", "verification_failed"])
        self.assertEqual(len({event["correlation_id"] for event in lease_events}), 1)

    def test_no_lease_opens_outside_its_question_s_block_or_from_another_grant(self):
        actor, _folder_ = _logged_actor(self)
        seen: list[object] = []
        actor._ask_confirm("Say approve to resume it, or reject.", lambda: seen.append(actor.last_granted) or "ok",
                           "resume_task", {"task": "t1"})
        actor.accept("approve")
        other = seen[0]
        for grant in (other, None):
            with self.subTest(grant=grant), self.assertRaises(authgate.Unauthorised):
                actor.gateway.open_lease(grant, project="calc", capabilities=frozenset({"run_tests"}), uses=1,
                                         seconds=60.0)
        self.assertIsNone(actor.approvals.lease)
        self.assertNotEqual(self._leased_step(actor).reason, "lease")

    def test_a_revoked_or_unrecordable_lease_question_opens_no_lease(self):
        for case in ("revoked", "unrecorded"):
            with self.subTest(case=case):
                actor, _folder_ = _logged_actor(self)
                seen: list[object] = []
                if case == "revoked":
                    actor.gateway.revoke(capability="lease")
                    said = actor._ask_confirm("Say approve to let me, or reject.", self._job(actor, seen), "lease", {})
                    self.assertEqual(said, policy.UNLISTED)
                else:
                    actor._ask_confirm("Say approve to let me, or reject.", self._job(actor, seen), "lease", {})
                    actor.gateway.effects._sync = lambda _fd: (_ for _ in ()).throw(OSError("disk full"))
                    self.assertEqual(actor.accept("approve"), authgate.UNRECORDED)
                self.assertEqual((seen, actor.approvals.lease), ([], None))


class OutcomeTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's M1: a question's action that Stop ended reads cancelled, not completed (its
    P2a: the fix job stopped part way)."""

    def test_a_lease_job_stop_ended_part_way_reads_cancelled(self):
        for stop in (False, True):
            with self.subTest(stop=stop):
                actor, _folder_ = _logged_actor(self)

                def job(actor=actor, stop=stop) -> str:
                    actor.gateway.open_lease(actor.last_granted, project="calc", capabilities=frozenset({"run_tests"}),
                                             uses=2, seconds=60.0)
                    try:
                        if stop:
                            actor.halt()  # the person says stop while the job runs
                        return "Stopped." if actor.cancel.cancelled else "The tests of calc pass now."
                    finally:
                        actor.gateway.end_lease("done")

                actor._ask_confirm("Say approve to let me, or reject.", job, "lease", {"job": "fix", "project": "calc"})
                said = actor.accept("approve")
                lease = _actor_events(actor, "lease")
                outcome = authz.outcomes(actor.gateway.effects.events)[0][str(lease[-1]["correlation_id"])]
                # GATE-3 step 0 (entry 85, N-5): its words are not its proof; no passing test run is noted.
                self.assertEqual((said, outcome), ("Stopped.", "cancelled") if stop
                                 else ("The tests of calc pass now.", "verification_failed"))


class LeaseBlockTests(unittest.TestCase):
    """GATE-2 fix round 1, the auth review's L-1 and the C2 review's L1: the lease lives only inside its question's
    block, and revoking its own scope ends it."""

    def _leased_step(self, actor) -> authz.Decision:
        return actor.gateway.authorise(AuthorisationRequest(
            owner="runtime", capability="run_tests", tier=2, tier_source="registry", arguments={"project": "calc"},
            summary="run the tests", seconds=15.0, read_only=False, dry_run=False, project="calc"))

    def test_a_job_that_forgets_to_end_its_lease_leaves_none_open_after_its_block(self):
        actor, folder = _logged_actor(self)
        kept: list[object] = []

        def job() -> str:
            actor.gateway.open_lease(actor.last_granted, project="calc", capabilities=frozenset({"run_tests"}),
                                     uses=3, seconds=60.0)
            kept.append(actor.last_granted)
            return "Leased."  # no end_lease

        actor._ask_confirm("Say approve to let me, or reject.", job, "lease", {"job": "fix", "project": "calc"})
        self.assertEqual(actor.accept("approve"), "Leased.")
        self.assertIsNone(actor.approvals.lease)
        self.assertNotEqual(self._leased_step(actor).reason, "lease")
        self.assertIn("lease_ended", [line["event"] for line in _trail(folder)])
        # The lease question's own grant, once its block is over, opens none again.
        with self.assertRaises(authgate.Unauthorised):
            actor.gateway.open_lease(kept[0], project="calc", capabilities=frozenset({"run_tests"}), uses=1,  # type: ignore[arg-type]
                                     seconds=60.0)
        self.assertIsNone(actor.approvals.lease)

    def test_the_lease_ends_with_its_block_after_many_other_questions(self):
        # Fix round 2 (the auth re-check's N-4): the lease's request is found on its grant's own record, not in the
        # table of the newest 64 spoken grants, which more than 64 questions approved during the job push it out of.
        actor, _folder_ = _logged_actor(self)

        def job() -> str:
            actor.gateway.open_lease(actor.last_granted, project="calc", capabilities=frozenset({"run_tests"}),
                                     uses=3, seconds=60.0)
            actor.gateway._granted.clear()  # as after 65 other questions approved while the job ran
            return "Leased."  # no end_lease

        actor._ask_confirm("Say approve to let me, or reject.", job, "lease", {"job": "fix", "project": "calc"})
        self.assertEqual(actor.accept("approve"), "Leased.")
        self.assertIsNone(actor.approvals.lease)

    def test_revoking_the_lease_s_own_scope_ends_it(self):
        for scope in ({"owner": "actor"}, {"capability": "lease"}, {"owner": "actor", "capability": "lease"}):
            with self.subTest(scope=scope):
                actor, _folder_ = _logged_actor(self)
                seen: list[object] = []

                def job(actor=actor, seen=seen, scope=scope) -> str:
                    actor.gateway.open_lease(actor.last_granted, project="calc", capabilities=frozenset({"run_tests"}),
                                             uses=3, seconds=60.0)
                    actor.gateway.revoke(**scope)
                    seen.append(self._leased_step(actor))
                    return "done"

                actor._ask_confirm("Say approve to let me, or reject.", job, "lease", {"job": "fix", "project": "calc"})
                actor.accept("approve")
                self.assertNotEqual(seen[0].reason, "lease")  # type: ignore[attr-defined]
                self.assertIsNone(actor.approvals.lease)

    def test_a_revoked_lease_question_is_refused_on_record(self):
        actor, _folder_ = _logged_actor(self)
        actor.gateway.revoke(capability="lease")
        self.assertEqual(actor._ask_confirm("Say approve to let me, or reject.", lambda: "ran", "lease", {}),
                         policy.UNLISTED)
        self.assertEqual([(event["event"], event["reason"]) for event in _actor_events(actor, "lease")],
                         [("requested", "ok"), ("denied", "revoked")])


class StopOrderTests(unittest.TestCase):
    """Every Stop path A6 touches keeps GATE-1's order (safety first, records after) while another process holds the
    effect log's lock: the actor's question and an open lease are gone at once, and their ends are written later."""

    BOUND = 0.5

    def test_halt_drops_the_question_and_ends_the_lease_at_once_while_the_lock_is_held(self):
        actor, folder = _logged_actor(self)
        actor._ask_confirm("Say approve to resume it, or reject.", lambda: "Resumed.", "resume_task", {"task": "t1"})
        question = _actor_events(actor, "resume_task")[0]["correlation_id"]
        # An open lease, as the fix job holds one while it runs.
        lease = actor.gateway.broker.ask("actor", capability="lease", arguments={}, tier=2, summary="job", seconds=30.0)
        actor.gateway.broker.grant(lease, "approve", "lease", {}, 2)
        actor.gateway.broker.open_lease(lease, project="calc", capabilities=frozenset({"run_tests"}), uses=2,
                                        seconds=60.0)
        released: list[int] = []
        actor.desktop.release_modifiers = lambda: released.append(1)
        release = _hold_the_lock(self, folder)
        with mock.patch("voice_os.agentpipes.stop_all", side_effect=lambda _ctx: 0):
            started = time.monotonic()
            halter, _halted = _in_thread(actor.halt)
            while time.monotonic() - started < self.BOUND and not (
                    actor.cancel.cancelled and released and actor.approvals.lease is None):
                time.sleep(0.005)
            took = time.monotonic() - started
            safe = {"token": actor.cancel.cancelled, "keys": bool(released), "lease": actor.approvals.lease is None,
                    "question": actor.confirm_ticket is None and actor.gateway.waiting() is None}
            release()
            halter.join(10)
        self.assertEqual(safe, dict.fromkeys(safe, True))
        self.assertLess(took, self.BOUND)
        self.assertEqual(actor.accept("approve"), "Stopped.")
        actor.use_cancel(type(actor.cancel)())
        actor._ask_confirm("Say approve to resume it, or reject.", lambda: "Resumed.", "resume_task", {"task": "t2"})
        events = actor.gateway.effects.read()
        self.assertEqual([event["reason"] for event in events
                          if event["correlation_id"] == question and event["event"] == "denied"], ["dropped"])
        self.assertIn("lease_stopped", [line["event"] for line in _trail(folder)])


class QuestionProofTests(unittest.TestCase):
    """GATE-3 step 0 (decisions entry 85, the auth re-check's N-5): an actor question whose action returns only words
    ends at what it proved, read back from Voice OS's own state, never at a bare "completed": a fix job that fixed
    nothing is not proved; forgetting is proved when the tasks are gone; a task's run when it ended completed; a
    rewrite when its proposal is held."""

    def _approved(self, capability: str, action, arguments: dict[str, object]) -> tuple[list[str], str]:
        actor, _folder_ = _logged_actor(self)
        self.actor = actor
        actor._ask_confirm("Say approve, or reject.", lambda: action(actor), capability, arguments)
        actor.accept("approve")
        events = _actor_events(actor, capability)
        return [str(event["event"]) for event in events], str(events[-1].get("verify_level", ""))

    def test_the_fix_job_is_proved_only_when_the_tests_pass_after_it(self):
        from voice_os.devtools import TestRun

        for passed, end in ((True, "verified"), (False, "verification_failed")):
            with self.subTest(passed=passed):
                def job(actor, passed=passed):
                    actor.runtime.notes["tests"] = TestRun("calc", "pytest", 0 if passed else 1, 0.1,
                                                          "1 passed" if passed else "1 failed",
                                                          failed=[] if passed else ["t"])
                    return "Round 1 did not help (1 still failing). I put it back." if not passed else "Pass now."

                events, level = self._approved("lease", job, {"job": "fix the failing tests", "project": "calc"})
                self.assertEqual(events[-2:], ["completed", end])
                self.assertEqual(level, "effect")

    def test_the_fix_job_cannot_reuse_an_earlier_passing_test_run(self):
        from voice_os.autofix import FixLoop
        from voice_os.devtools import TestRun

        for project in ("calc", "another-project"):
            with self.subTest(earlier_project=project):
                actor, _folder_ = _logged_actor(self)
                actor.runtime.notes["tests"] = TestRun(project, "pytest", 0, 0.1, "1 passed")
                loop = FixLoop(lambda _phrase: ("The test runner could not start.", []), actor.runtime.notes,
                               lambda: False)
                actor._ask_confirm("Say approve, or reject.", lambda loop=loop: loop.go("calc"), "lease",
                                   {"job": "fix the failing tests", "project": "calc"})
                self.assertIn("I could not run the tests of calc", actor.accept("approve"))
                events = _actor_events(actor, "lease")
                self.assertEqual([event["event"] for event in events][-2:],
                                 ["completed", "verification_failed"])

    def test_the_fix_job_cannot_use_a_fresh_passing_run_of_another_project(self):
        from voice_os.devtools import TestRun

        def job(actor):
            actor.runtime.notes["tests"] = TestRun("another-project", "pytest", 0, 0.1, "1 passed")
            return "Tests passed."

        events, level = self._approved("lease", job, {"job": "fix the failing tests", "project": "calc"})
        self.assertEqual((events[-2:], level), (["completed", "verification_failed"], "effect"))

    def test_forgetting_is_proved_when_the_tasks_are_gone(self):
        for deleted, end in ((True, "verified"), (False, "verification_failed")):
            with self.subTest(deleted=deleted):
                def forget(actor, deleted=deleted):
                    ids = actor.tasks.ids()
                    return f"Deleted {actor.tasks.forget(ids) if deleted else 0} stored tasks."

                actor, _folder_ = _logged_actor(self)
                actor.tasks.create("t-old", "look", ["what windows are open"], [0], "sentence")
                ids = actor.tasks.ids()
                actor._ask_confirm("Say approve, or reject.", lambda forget=forget, actor=actor: forget(actor),
                                   "forget_tasks", {"tasks": ids})
                actor.accept("approve submit")  # deleting stored data is tier 3
                self.assertEqual([event["event"] for event in _actor_events(actor, "forget_tasks")][-2:],
                                 ["completed", end])

    def test_a_task_s_run_is_proved_when_it_ended_completed(self):
        for capability in ("resume_task", "run_plan", "resume_plan"):
            for status, end in (("completed", "verified"), ("failed", "verification_failed")):
                with self.subTest(capability=capability, status=status):
                    def run(actor, status=status, capability=capability):
                        task = actor.tasks.create(f"t-{capability}-{status}", "look", ["what windows are open"], [0],
                                                  "sentence")
                        for state in ("planned", "running", *(("verifying",) if status == "completed" else ()), status):
                            actor.tasks.move(actor.tasks.get(task.task_id), state)
                        return "Ran."

                    events, level = self._approved(capability, run, {"task": "t1"})
                    self.assertEqual((events[-2:], level), (["completed", end], "task"))
        events, _level = self._approved("run_plan", lambda _actor: "Nothing ran.", {"plan": "x"})
        self.assertEqual(events[-2:], ["completed", "verification_failed"])  # no task ran: nothing proved

    def test_a_task_is_not_proved_when_either_snapshot_cannot_be_read(self):
        for unreadable in ("before", "after"):
            with self.subTest(unreadable=unreadable):
                actor, _folder_ = _logged_actor(self)
                task = actor.tasks.create("t-old", "look", ["what windows are open"], [0], "sentence")
                for state in ("planned", "running", "verifying", "completed"):
                    actor.tasks.move(actor.tasks.get(task.task_id), state)
                recent = actor.tasks.recent(20)
                snapshots = [OSError("Task store could not be read."), recent] if unreadable == "before" else \
                            [recent, OSError("Task store could not be read.")]
                actor._ask_confirm("Say approve, or reject.", lambda: "Nothing ran.", "run_plan", {"plan": "x"})
                with mock.patch.object(actor.tasks, "recent", side_effect=snapshots):
                    self.assertEqual(actor.accept("approve"), "Nothing ran.")
                events = _actor_events(actor, "run_plan")
                self.assertEqual([event["event"] for event in events][-2:],
                                 ["completed", "verification_failed"])

    def test_a_rewrite_is_proved_when_its_proposal_is_held(self):
        for held, end in ((True, "verified"), (False, "verification_failed")):
            with self.subTest(held=held):
                def rewrite(actor, held=held):
                    if held:
                        actor.writer.revision = object()
                    return "Here is the proposal."

                events, _level = self._approved("rewrite_draft", rewrite, {"phrase": "proofread", "route": "local"})
                self.assertEqual(events[-2:], ["completed", end])


if __name__ == "__main__":
    unittest.main()
