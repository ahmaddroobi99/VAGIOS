"""RFC-01 unit A2 (docs/gios/rfcs/RFC-01-unified-authorization-gateway.md §4, §6, §7): the authorisation gateway.

- Deny by default: a tier that is not an int from 0 to 4, an unknown owner or capability, an owner pair the table does
  not list or a code tier below it, a time limit not in ALLOWED_SECONDS, a revoked scope, and an exception inside the
  decision are each a block, with no grant and no question; each is recorded (``denied``; ``blocked`` in the
  approvals trail, BC-4).
- The decisions: the gate's verdict (verdict_for), an auto grant for an allow, the broker's question for an ask, a
  lease for a leased runtime step (never a schedule's), the registry's tier raising a code tier.
- ``confirm`` returns each broker refusal unchanged (gone, expired, phrase, changed) and "revoked"; a question it did
  not ask is gone.
- Grants (T3 and the capability-token property): a forged grant, a copy, a grant entered twice, an expired one, one
  revoked, and every live one after ``stop`` are refused; ``Grant(`` is made only in authgate.
- ``executing`` and the effect events (C2): ``attempted`` fsync'd before the body, and no body when it cannot be
  written; ``completed``, ``failed``, ``cancelled``; the grant held in the context only inside; an unhealthy log
  refuses tier >= 1 until a write succeeds; verified and verification_failed; rolled_back naming what it undid;
  concurrent actions never share a correlation id; a restart records an unknown outcome.
- I-A4 (T4): one gateway in an actor, shared by the runtime, the forms and the writer; Stop goes through it.
- T1: calls that change the broker directly are only in authgate and today's allowlisted sites, which only shrink.
- T7: authgate imports only authz, approvals and paths of voice_os; authz imports none.

Fakes only: nothing runs on the desktop, temporary folders only.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from collections import Counter
from pathlib import Path
from typing import Any
from unittest import mock

from tests.test_c0_ratchets import BROKER, BROKER_CHANGES, SRC, _count, _is
from voice_os import approvals, authgate, authz
from voice_os.approvals import Broker
from voice_os.audit import redact
from voice_os.authz import AuthorisationRequest, Grant, Scope, Verdict
from voice_os.cancel import CancelToken, Cancelled
from voice_os.contracts import Capability

# T1: the calls that change the broker directly (receiver named approvals or broker), outside authgate: 25 at A2, 21
# after A3 took the runtime's four off, 14 after A4 took the forms' seven, 11 after A5 took the writer's three. Each
# unit takes its own off (A6 the actor's, A10 the rest: the window's and the schedules' heard, the listen path's Stop);
# a new one fails.
# A6 took the actor's eight (its question, answer, refusal and lease) and the window's and the schedules' heard; Q2 the
# listen path's Stop. None is left.
LEGACY_BROKER_CALLS: dict[str, int] = {}
# Where the gate's rule is applied: the gateway, and policy.gate itself (which returns verdict_for); nowhere else
# since A3 (the runtime's call of policy.gate was the last).
LEGACY_GATE_CALLS: dict[str, int] = {}


def _folder(case: unittest.TestCase) -> Path:
    folder = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, folder, True)
    return folder


def _request(**changes: object) -> AuthorisationRequest:
    base: dict[str, object] = dict(owner="runtime", capability="open_app", tier=1, tier_source="registry",
                                   arguments={"app": "firefox"}, summary="Open Firefox.", seconds=15.0,
                                   read_only=False, dry_run=False, effects=frozenset({"spawn"}),
                                   category="desktop-app-control", reversible="yes", task_id="t1", step_id="s1")
    base.update(changes)
    return AuthorisationRequest(**base)  # type: ignore[arg-type]


TIERS = {"open_app": 1, "read_page": 0, "save_file": 2, "send_message": 3, "run_tests": 2, "submit_form": 3,
         "close_window": 1}


def _gateway(case: unittest.TestCase | None = None, *, trail: Path | None = None, **kw: object) -> authgate.Gateway:
    """A gateway with the test tiers; its effect log beside ``trail`` (a file), else the tests' memory log."""
    if "effects" not in kw:
        kw["effects"] = (authgate.EffectLog(trail.with_name(authgate.EFFECTS_FILE)) if trail is not None
                         else authgate.EffectLog.memory())
    return authgate.Gateway(Broker(trail=trail), registry_tier=lambda name: TIERS.get(name), **kw)  # type: ignore[arg-type]


def _events(gateway: authgate.Gateway, *names: str) -> list[dict[str, object]]:
    return [event for event in gateway.effects.events if not names or event["event"] in names]


class DenyByDefaultTests(unittest.TestCase):
    def test_each_unknown_or_unlisted_request_is_blocked_with_no_grant_and_no_question(self):
        def broken(_name: str) -> int | None:
            raise RuntimeError("registry unreadable")

        cases = {
            "tier None": (_request(tier=None), "unknown", None),
            "tier 5": (_request(tier=5), "unknown", None),
            "tier -1": (_request(tier=-1), "unknown", None),
            "tier '2'": (_request(tier="2"), "unknown", None),
            "tier True": (_request(tier=True), "unknown", None),
            "unknown owner": (_request(owner="stranger"), "unknown", None),
            "unknown capability": (_request(capability="format_disk"), "unknown", None),
            "unknown tier source": (_request(tier_source="model"), "unknown", None),
            "unlisted owner pair": (_request(owner="forms", capability="run_plan", tier_source="code", tier=2),
                                    "owner_tier", None),
            "code tier below the table": (_request(owner="forms", capability="submit_form", tier_source="code",
                                                   tier=2), "owner_tier", None),
            "bad seconds": (_request(seconds=16.0), "seconds", None),
            "registry raises": (_request(), "error", broken),
            "tier 4": (_request(tier=4), "tier4", None),
        }
        for name, (request, reason, registry) in cases.items():
            with self.subTest(case=name):
                gateway = authgate.Gateway(Broker(), registry_tier=registry or (lambda n: TIERS.get(n)))
                decision = gateway.authorise(request)
                self.assertEqual((decision.verdict, decision.reason), (Verdict.BLOCK, reason))
                self.assertIsNone(decision.grant)
                self.assertIsNone(decision.request)
                self.assertIsNone(gateway.broker.current)
                self.assertEqual([event["event"] for event in _events(gateway)], ["requested", "denied"])
                self.assertEqual(_events(gateway)[0]["correlation_id"], _events(gateway)[1]["correlation_id"])
                self.assertEqual(gateway.broker.history[-1]["event"], "blocked")

    def test_a_registry_tier_is_the_runtime_s_alone_and_never_below_the_registry(self):
        # M1 (auth review): another owner cannot choose a lower tier by saying "registry".
        gateway = _gateway()
        forms = gateway.authorise(_request(owner="forms", capability="submit_form", tier=0, effects=frozenset()))
        self.assertEqual((forms.verdict, forms.reason, forms.grant), (Verdict.BLOCK, "source", None))
        lowered = gateway.authorise(_request(capability="send_message", tier=0, effects=frozenset()))
        self.assertEqual((lowered.verdict, lowered.tier), (Verdict.ASK_NAMED, 3))
        self.assertIsNone(lowered.grant)
        self.assertEqual(gateway.authorise(_request(capability="open_app", tier=1)).verdict, Verdict.ALLOW)

    def test_a_revoked_scope_is_blocked_until_stop(self):
        gateway = _gateway()
        gateway.revoke(capability="open_app")
        self.assertEqual(gateway.authorise(_request()).reason, "revoked")
        self.assertEqual(gateway.authorise(_request(capability="read_page", tier=0)).verdict, Verdict.ALLOW)
        gateway.stop()
        self.assertEqual(gateway.authorise(_request()).verdict, Verdict.ALLOW)
        gateway.revoke(owner="forms")
        self.assertEqual(gateway.authorise(_request(owner="forms", capability="fill_form", tier_source="code",
                                                    tier=2)).reason, "revoked")


class DecisionTests(unittest.TestCase):
    def test_the_verdict_is_the_gate_s_for_every_tier_and_mode(self):
        names = {0: "read_page", 1: "open_app", 2: "save_file", 3: "send_message"}
        for tier, capability in names.items():
            for read_only in (False, True):
                for dry_run in (False, True):
                    with self.subTest(tier=tier, read_only=read_only, dry_run=dry_run):
                        decision = _gateway().authorise(_request(capability=capability, tier=tier,
                                                                 read_only=read_only, dry_run=dry_run))
                        expected = authz.verdict_for(tier, read_only=read_only, dry_run=dry_run, stores=False)
                        self.assertIs(decision.verdict, expected)

    def test_an_allow_gets_an_auto_grant_and_an_ask_waits_in_the_broker(self):
        gateway = _gateway()
        allowed = gateway.authorise(_request())
        self.assertIsInstance(allowed.grant, Grant)
        self.assertEqual((allowed.grant.via, allowed.grant.tier, allowed.grant.approval), ("auto", 1, "auto"))
        self.assertEqual(allowed.grant.scope, Scope("open_app", approvals.digest({"app": "firefox"})))
        asked = gateway.authorise(_request(capability="save_file", tier=2, owner="writer", tier_source="code")
                                  if False else _request(capability="send_message", tier=3))
        self.assertEqual(asked.verdict, Verdict.ASK_NAMED)
        self.assertIs(asked.request, gateway.broker.current)
        self.assertEqual((asked.request.tier, asked.request.owner), (3, "runtime"))
        self.assertIsNone(asked.grant)

    def test_a_deferred_ask_is_asked_with_the_prepared_arguments(self):
        gateway = _gateway()
        dropped: list[str] = []
        deferred = gateway.authorise(_request(capability="save_file", tier=2, ask_now=False))
        self.assertEqual((deferred.verdict, deferred.request, gateway.broker.current), (Verdict.ASK, None, None))
        asked = gateway.ask(deferred, arguments={"spec_digest": "abc"}, summary="Save.",
                            on_drop=lambda: dropped.append("dropped"))
        self.assertEqual(asked.request.digest, approvals.digest({"spec_digest": "abc"}))
        gateway.stop()
        self.assertEqual(dropped, ["dropped"])
        self.assertEqual(_events(gateway, "denied")[-1]["reason"], "dropped")

    def test_the_registry_raises_a_code_tier_and_the_table_s_contract_is_recorded(self):
        gateway = authgate.Gateway(Broker(), registry_tier=lambda name: 3 if name == "fill_form" else None)
        decision = gateway.authorise(_request(owner="forms", capability="fill_form", tier_source="code", tier=2,
                                              effects=frozenset(), category=""))
        self.assertEqual((decision.verdict, decision.tier), (Verdict.ASK_NAMED, 3))
        requested = _events(gateway, "requested")[0]
        self.assertEqual(requested["owner"], "forms")
        self.assertEqual(decision.asked.effects, frozenset({"type"}))
        self.assertEqual(decision.asked.category, "browser-interaction")

    def test_a_lease_covers_a_runtime_step_but_never_a_schedule_s_or_another_owner_s(self):
        broker = Broker()
        lease_question = broker.ask("actor", capability="lease", arguments={}, tier=2, summary="fix", seconds=30.0)
        self.assertEqual(broker.grant(lease_question, "approve", "lease", {}, 2), "")
        broker.open_lease(lease_question, project="voice-os", capabilities=approvals.LEASABLE, uses=3, seconds=60.0)
        gateway = authgate.Gateway(broker, registry_tier=lambda name: TIERS.get(name))
        unattended = gateway.ask(gateway.authorise(_request(capability="run_tests", tier=2, ask_now=False,
                                                            unattended=True)),
                                 arguments={"x": "1"}, summary="tests", project="voice-os")
        self.assertIsNotNone(unattended.request)
        gateway.stop()
        broker.lease = None
        broker.open_lease(lease_question, project="voice-os", capabilities=approvals.LEASABLE, uses=3, seconds=60.0)
        leased = gateway.ask(gateway.authorise(_request(capability="run_tests", tier=2, ask_now=False)),
                             arguments={"x": "1"}, summary="tests", project="voice-os")
        self.assertEqual((leased.verdict, leased.reason), (Verdict.ALLOW, "lease"))
        self.assertEqual((leased.grant.via, leased.grant.approval), ("lease", lease_question.request_id))
        self.assertEqual(broker.history[-1]["event"], "granted_auto")
        self.assertEqual(broker.lease.uses, 2)


class ConfirmTests(unittest.TestCase):
    def _asked(self, gateway: authgate.Gateway, **changes: object):
        return gateway.authorise(_request(capability="save_file", tier=2, **changes))

    def test_each_broker_refusal_is_returned_unchanged(self):
        now = [0.0]
        gateway = _gateway()
        decision = self._asked(gateway, clock=lambda: now[0])
        self.assertEqual(gateway.confirm(decision, "approve submit", {"app": "firefox"}, 2, "save_file").why,
                         approvals.PHRASE)
        self.assertIs(gateway.broker.current, decision.request)
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "chrome"}, 2, "save_file").why, approvals.CHANGED)
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "save_file").why, approvals.GONE)
        decision = self._asked(gateway)
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "firefox"}, 3, "save_file").why, approvals.CHANGED)
        decision = self._asked(gateway, clock=lambda: now[0])
        now[0] = 100.0
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "save_file").why, approvals.EXPIRED)
        self.assertEqual([event["reason"] for event in _events(gateway, "denied")], ["changed", "changed", "expired"])

    def test_the_right_words_give_a_spoken_grant_for_the_same_action(self):
        gateway = _gateway()
        decision = self._asked(gateway)
        grant = gateway.confirm(decision.request, "approve", {"app": "firefox"}, 2, "save_file")
        self.assertIsInstance(grant, Grant)
        self.assertEqual((grant.via, grant.approval, grant.decision_id), ("spoken", decision.request.request_id,
                                                                            decision.decision_id))
        self.assertEqual(_events(gateway, "authorized")[-1]["approval"], decision.request.request_id)

    def test_a_question_the_gateway_did_not_ask_is_gone(self):
        gateway = _gateway()
        request = gateway.broker.ask("actor", capability="lease", arguments={}, tier=2, summary="x", seconds=30.0)
        self.assertEqual(gateway.confirm(request, "approve", {}, 2, "lease").why, approvals.GONE)
        self.assertIs(gateway.broker.current, request)
        self.assertEqual(gateway.confirm(None, "approve", {}, 2, "lease").why, approvals.GONE)

    def test_a_scope_revoked_while_it_waits_is_refused_and_its_owner_forgets_it(self):
        gateway = _gateway()
        dropped: list[str] = []
        decision = self._asked(gateway, on_drop=lambda: dropped.append("dropped"))
        self.assertEqual(gateway.revoke(capability="save_file"), 1)
        self.assertEqual(dropped, ["dropped"])
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "save_file").why, approvals.GONE)
        self.assertEqual(gateway.broker.history[-1]["event"], "revoked")

    def test_reject_and_expiry_are_recorded(self):
        gateway = _gateway()
        decision = self._asked(gateway)
        self.assertTrue(gateway.reject(decision))
        self.assertFalse(gateway.reject(decision))
        self.assertEqual(_events(gateway, "denied")[-1]["reason"], "rejected")


class GrantTests(unittest.TestCase):
    def test_a_forged_grant_or_a_copy_is_refused_and_nothing_runs(self):
        gateway = _gateway()
        real = gateway.authorise(_request()).grant
        forged = Grant("0" * 16, "runtime", Scope("open_app", "x"), 1, "auto", float("inf"))
        for grant in (forged, dataclasses.replace(real), None, "grant"):
            with self.subTest(grant=type(grant).__name__), self.assertRaises(authgate.Unauthorised):
                with gateway.executing(grant):  # type: ignore[arg-type]
                    self.fail("ran without a grant")
        self.assertEqual({event["reason"] for event in _events(gateway, "denied")}, {"forged"})
        with gateway.executing(real):
            pass

    def test_a_grant_is_spent_once_unless_it_was_given_more_uses(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        with gateway.executing(grant):
            pass
        with self.assertRaises(authgate.Unauthorised), gateway.executing(grant):
            self.fail("ran twice")
        self.assertEqual(_events(gateway, "denied")[-1]["reason"], "used")
        twice = gateway.authorise(_request(uses=2)).grant
        for _ in range(2):
            with gateway.executing(twice):
                pass
        with self.assertRaises(authgate.Unauthorised), gateway.executing(twice):
            pass
        self.assertEqual(gateway.authorise(_request(uses=99)).grant.uses, authz.MAX_USES)

    def test_stop_revoke_and_expiry_refuse_live_grants(self):
        now = [0.0]
        gateway = _gateway(clock=lambda: now[0])
        stopped, revoked, expiring = (gateway.authorise(_request()).grant for _ in range(3))
        gateway.revoke(capability="open_app")
        with self.assertRaises(authgate.Unauthorised), gateway.executing(revoked):
            pass
        gateway.stop()
        for grant in (stopped, expiring):
            with self.assertRaises(authgate.Unauthorised), gateway.executing(grant):
                pass
        late = gateway.authorise(_request(lifetime=5.0)).grant
        now[0] = 5.0 + authgate.GRACE + 0.1
        with self.assertRaises(authgate.Unauthorised), gateway.executing(late):
            pass
        self.assertEqual(_events(gateway, "denied")[-1]["reason"], "expired")

    def test_grants_are_made_only_in_authgate(self):
        made = []
        for path in sorted(SRC.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "Grant":
                    made.append(path.relative_to(SRC).as_posix())
        self.assertEqual(set(made), {"authgate.py"})


class ExecutingTests(unittest.TestCase):
    def test_attempted_is_synced_before_the_body_and_the_grant_is_held_only_inside(self):
        # C2-13 (C2 review): the attempted line is on the disk and synced before the body runs, and only it is synced.
        order: list[str] = []
        path = _folder(self) / authgate.EFFECTS_FILE
        gateway = _gateway(effects=authgate.EffectLog(path, sync=lambda _fd: order.append(
            "synced " + json.loads(path.read_text().splitlines()[-1])["event"])))
        grant = gateway.authorise(_request()).grant
        self.assertIsNone(authgate.current())
        with gateway.executing(grant, frozenset({"spawn"})):
            order.append("body")
            self.assertEqual(authgate.current(), (grant, frozenset({"spawn"})))
            self.assertEqual(_events(gateway)[-1]["event"], "attempted")
        self.assertEqual(order, ["synced attempted", "body"])
        self.assertIsNone(authgate.current())
        self.assertEqual([event["event"] for event in _events(gateway)],
                         ["requested", "authorized", "attempted", "completed"])
        self.assertEqual({event["correlation_id"] for event in _events(gateway)}, {grant.decision_id})

    def test_a_durable_attempted_that_cannot_be_written_stops_the_effect(self):
        gateway = _gateway(trail=_folder(self) / "approvals.jsonl")
        grant = gateway.authorise(_request()).grant

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        gateway.effects._sync = broken
        ran: list[str] = []
        with self.assertRaises(authgate.Unrecorded) as raised, gateway.executing(grant):
            ran.append("ran")
        self.assertEqual((ran, str(raised.exception)), ([], authgate.UNRECORDED))
        self.assertFalse(gateway.effects.healthy)

    def test_after_a_lost_end_tier_one_is_refused_until_a_write_succeeds_and_the_outcome_is_not_failed(self):
        folder = _folder(self)
        gateway = _gateway(trail=folder / "approvals.jsonl")
        grant = gateway.authorise(_request()).grant
        effect: list[str] = []
        real_append = gateway.effects._append
        with gateway.executing(grant):
            effect.append("happened")
            gateway.effects._append = mock.Mock(side_effect=OSError("disk full"))  # type: ignore[method-assign]
        self.assertEqual(effect, ["happened"])
        self.assertFalse(gateway.effects.healthy)
        found, _conflicts = authz.outcomes(gateway.effects.read())
        self.assertEqual(found[grant.decision_id], "attempted")
        refused = gateway.authorise(_request())
        self.assertEqual((refused.verdict, refused.reason), (Verdict.BLOCK, "unrecorded"))
        read = gateway.authorise(_request(capability="read_page", tier=0, effects=frozenset()))
        self.assertEqual(read.verdict, Verdict.ALLOW)
        gateway.effects._append = real_append  # type: ignore[method-assign]
        gateway.authorise(_request(capability="read_page", tier=0, effects=frozenset()))
        self.assertTrue(gateway.effects.healthy)
        self.assertEqual(gateway.authorise(_request()).verdict, Verdict.ALLOW)

    def test_a_raise_is_failed_and_a_stop_part_way_is_cancelled_and_both_go_on_up(self):
        gateway = _gateway()
        for error, event in ((ValueError("broken"), "failed"), (Cancelled(), "cancelled")):
            grant = gateway.authorise(_request()).grant
            partial: list[str] = []
            with self.subTest(event=event), self.assertRaises(type(error)):
                with gateway.executing(grant):
                    partial.append("half the effect")
                    raise error
            self.assertEqual(partial, ["half the effect"])
            self.assertEqual(_events(gateway)[-1]["event"], event)
            self.assertEqual(authz.outcomes(_events(gateway))[0][grant.decision_id], event)
            self.assertIsNone(authgate.current())

    def test_verify_s_answer_and_an_undo_that_names_exactly_the_action_it_undid(self):
        # C2-1 (C2 review): a rollback is recorded only for an undo that names its action, which declared it.
        gateway = _gateway()
        first, second = (gateway.authorise(_request(capability="open_app", rollback="close_window")).grant
                         for _ in range(2))
        for grant in (first, second):
            with gateway.executing(grant):
                pass
            gateway.verified(grant, ok=True, level="effect")
        undo = gateway.authorise(_request(capability="close_window", undoes_action=first.decision_id)).grant
        with gateway.executing(undo):
            pass
        gateway.verified(undo, ok=True, level="effect")
        rolled = _events(gateway, "rolled_back")
        self.assertEqual([(event["correlation_id"], event["recovers"]) for event in rolled],
                         [(undo.decision_id, first.decision_id)])
        found, conflicts = authz.outcomes(_events(gateway))
        self.assertEqual((found[first.decision_id], found[second.decision_id], found[undo.decision_id], conflicts),
                         ("rolled_back", "verified", "verified", {}))
        failing = gateway.authorise(_request(capability="close_window", undoes_action=second.decision_id)).grant
        with gateway.executing(failing):
            pass
        gateway.verified(failing, ok=False, level="effect")
        last = _events(gateway)[-2:]
        self.assertEqual([event["event"] for event in last], ["verification_failed", "rollback_failed"])
        self.assertEqual(last[1]["recovers"], second.decision_id)
        self.assertEqual(authz.outcomes(_events(gateway))[0][second.decision_id], "verified")

    def test_an_undo_that_names_an_action_it_does_not_undo_claims_nothing(self):
        gateway = _gateway()
        opened = gateway.authorise(_request(capability="open_app", rollback="close_window")).grant
        with gateway.executing(opened):
            pass
        gateway.verified(opened, ok=True, level="effect")
        for undo in (_request(capability="read_page", tier=0, effects=frozenset(), undoes_action=opened.decision_id),
                     _request(capability="close_window", undoes_action="0" * 16),
                     _request(capability="close_window")):
            grant = gateway.authorise(undo).grant
            with gateway.executing(grant):
                pass
            gateway.verified(grant, ok=True, level="effect")
        self.assertEqual(_events(gateway, "rolled_back", "rollback_failed"), [])
        self.assertEqual(authz.outcomes(_events(gateway))[0][opened.decision_id], "verified")

    def test_concurrent_actions_never_share_a_correlation_id(self):
        gateway = _gateway()
        grants: dict[int, Grant] = {}

        def act(number: int) -> None:
            grant = gateway.authorise(_request(step_id=f"s{number}")).grant
            grants[number] = grant
            with gateway.executing(grant):
                self.assertIs(authgate.current()[0], grant)
            gateway.verified(grant, ok=True, level="effect")

        threads = [threading.Thread(target=act, args=(number,)) for number in range(16)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        by_step: dict[str, set[str]] = {}
        for event in _events(gateway):
            by_step.setdefault(str(event["step_id"]), set()).add(str(event["correlation_id"]))
        self.assertEqual({step: len(ids) for step, ids in by_step.items()}, {f"s{n}": 1 for n in range(16)})
        self.assertEqual(len({grant.decision_id for grant in grants.values()}), 16)
        seqs = [event["seq"] for event in _events(gateway)]
        self.assertEqual(sorted(seqs), list(range(1, len(seqs) + 1)))
        self.assertEqual(set(authz.outcomes(_events(gateway))[0].values()), {"verified"})

    def test_a_restart_records_an_attempt_with_no_end_as_unknown_and_a_copied_line_is_read_once(self):
        folder = _folder(self)
        first = _gateway(trail=folder / "approvals.jsonl")
        grant = first.authorise(_request()).grant
        with self.assertRaises(KeyboardInterrupt), first.executing(grant):
            first.effects._append = mock.Mock(side_effect=OSError("killed"))  # type: ignore[method-assign]
            raise KeyboardInterrupt
        first.effects.close()  # the process that wrote it is gone (C2-9: recovery takes a gone writer's attempts only)
        path = folder / authgate.EFFECTS_FILE
        lines = path.read_text().splitlines()
        path.write_text("\n".join([*lines, lines[-1]]) + "\n")
        second = _gateway(trail=folder / "approvals.jsonl")
        recovered = [event for event in second.effects.events if event["event"] == "recovered_unknown"]
        self.assertEqual([event["correlation_id"] for event in recovered], [grant.decision_id])
        self.assertEqual(authz.outcomes(second.effects.read()), ({grant.decision_id: "unknown"}, {}))
        third = _gateway(trail=folder / "approvals.jsonl")
        self.assertFalse([event for event in third.effects.events if event["event"] == "recovered_unknown"])


CHILD_WRITER = """
import os, sys, time
from pathlib import Path
from voice_os import authgate, authz
from voice_os.approvals import Broker
log = authgate.EffectLog(Path(sys.argv[1]))
gateway = authgate.Gateway(Broker(), registry_tier=lambda name: 1, effects=log)
grant = gateway.authorise(authz.AuthorisationRequest(owner="runtime", capability="open_app", tier=1,
    tier_source="registry", arguments={"app": "x"}, summary="", seconds=15.0, read_only=False, dry_run=False,
    effects=frozenset({"spawn"}), category="desktop-app-control", reversible="yes")).grant
with gateway.executing(grant):
    Path(sys.argv[2]).write_text(grant.decision_id)
    time.sleep(60)
"""


def _child_inside_executing(case: unittest.TestCase, folder: Path) -> tuple[subprocess.Popen[bytes], str]:
    """A Voice OS-like process inside Gateway.executing, its attempted written; and its action's correlation id."""
    marker = folder / "marker"
    child = subprocess.Popen([sys.executable, "-c", CHILD_WRITER, str(folder / authgate.EFFECTS_FILE), str(marker)],
                             env={**os.environ, "PYTHONPATH": str(SRC.parent)})
    case.addCleanup(lambda: (child.poll() is None and child.kill(), child.wait(10)))
    for _ in range(400):
        if marker.exists() and marker.read_text():
            break
        time.sleep(0.05)
    return child, marker.read_text()


class DurableLogTests(unittest.TestCase):
    """C2-2 and C2-9 (C2 review): every production composition root records effects in a file, and only the tests'
    memory log lets an effect run without one; every writer of the file holds one lock; recovery takes the attempts
    of a writer that is gone, never of one that still runs."""

    def test_a_gateway_given_no_effect_log_lets_no_effect_start(self):
        gateway = authgate.Gateway(Broker(), registry_tier=lambda name: TIERS.get(name))
        grant = gateway.authorise(_request()).grant
        ran: list[str] = []
        with self.assertRaises(authgate.Unrecorded), gateway.executing(grant):
            ran.append("ran")
        self.assertEqual(ran, [])
        self.assertFalse(authgate.EffectLog(None).write(authz.effect_event("attempted"), durable=True))
        self.assertTrue(authgate.EffectLog.memory().write(authz.effect_event("attempted"), durable=True))

    def test_every_production_composition_root_gives_a_durable_effect_log(self):
        # src's composition roots (C2-2) and every script that drives the real desktop (it calls Desktop(): the C2
        # re-check's N3) give each part they build its effect log or a gateway, never None, which is the parts'
        # test-only memory default; EffectLog.memory() is called only by those defaults.
        roots = [*_MODULES, *((f"scripts/{name}", tree) for name, tree in _SCRIPTS if _drives_the_desktop(tree))]
        self.assertLessEqual({"scripts/field_check", "scripts/slice_demo"}, {module for module, _tree in roots})
        missing = [site for module, tree in roots for site in roots_without_a_log(module, tree)]
        memory = {module for module, tree in roots for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "memory"
                  and getattr(getattr(node.func, "value", None), "id", "") == "EffectLog"}
        self.assertEqual(missing, [], "pass the composition root's EffectLog(state/effects.jsonl) or its gateway")
        # RFC-01 A10: no part has a memory default any more; the one memory log left in src is build_actor's for a
        # desktop its caller gives (a test's), chosen at that root, never for the real desktop.
        self.assertEqual(memory, {"__main__"})
        probe = ast.parse("Actor(Desktop(), token, effects=None)\nRuntime(desk, token, gateway=None, effects=None)\n"
                          "Engine(say)\nActor(desk, token, effects=log)\nRuntime(desk, token, **parts)\n")
        self.assertEqual([site.split(":")[2] for site in roots_without_a_log("probe", probe)],
                         ["Actor", "Runtime", "Engine"])

    def test_the_command_line_and_the_listen_path_write_the_state_folder_s_file(self):
        from tests.test_autonomy import _command_line, cli
        from tests.test_browse import BrowserDesk
        from voice_os.engine import Engine
        from voice_os.session import Session

        state = _folder(self)
        with _command_line(state, BrowserDesk(["New Tab"])):
            actor = cli.build_actor()
        self.assertEqual(actor.gateway.effects.path, state / authgate.EFFECTS_FILE)
        log = authgate.EffectLog(state / authgate.EFFECTS_FILE)
        engine = Engine(lambda _text: None, desktop=object(), session=Session.load(state / "session.json"), a11y=None,
                        screen=object(), installer=object(), effects=log)
        self.assertIs(engine._actions().gateway.effects, log)

    def test_two_writers_rotating_at_once_keep_the_rotated_file(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        first, second = authgate.EffectLog(path), authgate.EffectLog(path)

        def event(number: int) -> dict[str, object]:
            return authz.effect_event("requested", ts=authgate.now(), event_id=f"{number:032d}",
                                      correlation_id=f"c{number}")

        for number in range(4):
            self.assertTrue(first.write(event(number)))
        first.limit = second.limit = path.stat().st_size + 100
        before = len(first.read())
        real_lstat = os.lstat
        paused, go = threading.Event(), threading.Event()

        def lstat(target, *args, **kwargs):
            found = real_lstat(target, *args, **kwargs)
            if threading.current_thread().name == "second" and not paused.is_set():
                paused.set()
                go.wait(5)
            return found

        big = {**event(10_001), "task_id": "t" * 80, "step_id": "s" * 80, "action_id": "a" * 80}
        # The first writer waits for the second here on purpose: longer than LOCK_WAIT, which would let it give up.
        with mock.patch("os.lstat", side_effect=lstat), mock.patch.object(authgate, "LOCK_WAIT", 10.0):
            other = threading.Thread(target=lambda: second.write({**big, "event_id": "b" * 32}), name="second")
            other.start()
            paused.wait(5)
            mine = threading.Thread(target=lambda: first.write({**big, "event_id": "a" * 32}))
            mine.start()
            time.sleep(0.2)  # without the shared lock, the first writer would rotate here, under the second
            go.set()
            other.join(5)
            mine.join(5)
        self.assertGreaterEqual(len(first.read()), before + 2)

    def test_a_second_gateway_leaves_a_running_action_alone(self):
        folder = _folder(self)
        live = _gateway(trail=folder / "approvals.jsonl")
        grant = live.authorise(_request()).grant
        with live.executing(grant):
            other = _gateway(trail=folder / "approvals.jsonl")
            self.assertEqual(_events(other, "recovered_unknown"), [])
        self.assertEqual(authz.outcomes(live.effects.read()), ({grant.decision_id: "completed"}, {}))

    def test_another_process_s_attempt_is_left_while_it_runs_and_recovered_once_it_is_killed(self):
        folder = _folder(self)
        child, correlation = _child_inside_executing(self, folder)
        self.assertEqual(authgate.EffectLog(folder / authgate.EFFECTS_FILE).recover(), [])
        os.kill(child.pid, signal.SIGKILL)
        child.wait(10)
        recovered = authgate.EffectLog(folder / authgate.EFFECTS_FILE).recover()
        self.assertEqual([event["correlation_id"] for event in recovered], [correlation])
        self.assertEqual(authz.outcomes(authgate.EffectLog(folder / authgate.EFFECTS_FILE).read())[0][correlation],
                         "unknown")

    def test_a_reused_pid_or_an_attempt_with_no_writer_name_is_a_gone_writer_s(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path)
        boot = log.run.split("-")[0]
        for correlation, pid, run in (("reused", os.getpid(), f"{boot}-1-0000beef"),
                                      ("another", 1, f"{boot}-999999999-0000beef"), ("unnamed", os.getpid(), "")):
            event = authz.effect_event("attempted", ts=authgate.now(), event_id=os.urandom(16).hex(),
                                       correlation_id=correlation, capability="open_app", tier=1)
            line = json.dumps({**event, "seq": 1, "pid": pid, "run": run})
            with open(path, "a", encoding="ascii") as handle:
                handle.write(line + "\n")
        self.assertEqual(sorted(event["correlation_id"] for event in authgate.EffectLog(path).recover()),
                         ["another", "reused", "unnamed"])


class AttemptTests(unittest.TestCase):
    """C2-3 (C2 review): each try of a step is its own attempt, so a retried step is no conflict, and a crash in its
    second try reads unknown and is recovered."""

    @staticmethod
    def _launcher(runs: list[str]) -> Capability:
        """As registry.launch_application: tier 1, idempotent, one retry; the first run "did not open." """

        def run(_arguments, _ctx):
            runs.append("spawn")
            return "Firefox did not open." if len(runs) == 1 else "Opened Firefox."

        return Capability("launch_application", 1, 2.0, 1, True, frozenset(), run,
                          lambda _a, _c, said: (said == "Opened Firefox.", "seen"), verify_level="effect",
                          method="read", target_kind="none", expects="It is open.", effects=frozenset({"spawn"}),
                          category="desktop-app-control", rollback="", reversible="yes")

    @staticmethod
    def _retried() -> Any:
        from voice_os.task import Step, Task

        return Task("launch", "launch firefox", 1, [Step(id="launch-1", capability="launch_application",
                                                        arguments={}, expects="open", timeout_s=2, retry_limit=1,
                                                        idempotent=True, recovery="Stop.", on_cancel="Stop.")])

    def _runtime(self, runs: list[str], path: Path | None = None):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        effects = authgate.EffectLog(path) if path is not None else None
        return Runtime(Desk(), CancelToken(), capabilities={"launch_application": self._launcher(runs)}, gateway=memory_gateway(effects=effects))

    def test_a_retried_step_is_two_attempts_and_no_conflict(self):
        runs: list[str] = []
        runtime = self._runtime(runs)
        self.assertEqual(runtime.execute(self._retried()), "Opened Firefox.")
        self.assertEqual(runs, ["spawn", "spawn"])
        events = list(runtime.gateway.effects.events)
        self.assertEqual([(event["event"], event["attempt"]) for event in events], [
            ("requested", 0), ("authorized", 0), ("attempted", 1), ("completed", 1), ("verification_failed", 1),
            ("attempted", 2), ("completed", 2), ("verified", 2)])
        self.assertEqual(authz.outcomes(events), ({events[0]["correlation_id"]: "verified"}, {}))

    def test_a_crash_during_the_second_try_reads_unknown_and_is_recovered(self):
        runs: list[str] = []
        folder = _folder(self)
        runtime = self._runtime(runs, folder / authgate.EFFECTS_FILE)
        runtime.execute(self._retried())
        runtime.gateway.effects.close()  # the process that wrote it is gone
        lines = (folder / authgate.EFFECTS_FILE).read_text().splitlines()
        second = [index for index, line in enumerate(lines) if json.loads(line)["event"] == "attempted"][1]
        crashed = _folder(self)
        # What a process killed during the second try leaves: everything up to that try's durable attempted.
        (crashed / authgate.EFFECTS_FILE).write_text("\n".join(lines[: second + 1]) + "\n")
        restarted = _gateway(trail=crashed / "approvals.jsonl")
        correlation = json.loads(lines[second])["correlation_id"]
        recovered = _events(restarted, "recovered_unknown")
        self.assertEqual([(event["correlation_id"], event["attempt"]) for event in recovered], [(correlation, 2)])
        self.assertEqual(authz.outcomes(restarted.effects.read()), ({correlation: "unknown"}, {}))

    def test_two_ends_of_one_attempt_are_a_conflict_and_ends_of_two_are_not(self):
        def event(name: str, attempt: int) -> dict[str, object]:
            return authz.effect_event(name, ts=authgate.now(), event_id=os.urandom(16).hex(), correlation_id="c1",
                                      attempt=attempt)

        found, conflicts = authz.outcomes([event("attempted", 1), event("completed", 1), event("failed", 1)])
        self.assertEqual(conflicts, {"c1": ["completed", "failed"]})
        found, conflicts = authz.outcomes([event("attempted", 1), event("failed", 1), event("attempted", 2),
                                           event("completed", 2), event("verified", 2)])
        self.assertEqual((found, conflicts), ({"c1": "verified"}, {}))
        found, _conflicts = authz.outcomes([event("attempted", 1), event("completed", 1), event("verified", 1),
                                            event("attempted", 2)])
        self.assertEqual(found, {"c1": "attempted"})
        self.assertEqual([item["attempt"] for item in authz.unfinished([event("attempted", 1), event("completed", 1),
                                                                         event("attempted", 2)])], [2])


class TornLineTests(unittest.TestCase):
    """C2-4 (C2 review): half a line left by a short write never swallows the next event, and the reader finds a
    whole event glued to a fragment."""

    def test_a_durable_attempted_after_a_torn_line_is_seen_and_recovered(self):
        folder = _folder(self)
        first = _gateway(trail=folder / "approvals.jsonl")
        grant = first.authorise(_request()).grant
        real_write = os.write
        calls: list[int] = []

        def short_once(descriptor: int, data: bytes) -> int:
            if not calls:
                calls.append(1)
                return real_write(descriptor, data[: len(data) // 2])
            return real_write(descriptor, data)

        with mock.patch("os.write", side_effect=short_once):
            # Another thread's event hits a short write (ENOSPC part way): half a line is left in the file.
            self.assertFalse(first.effects.write(authz.effect_event(
                "completed", ts=authgate.now(), event_id=os.urandom(16).hex(), correlation_id="other")))
        with self.assertRaises(KeyboardInterrupt), first.executing(grant):
            # The effect has started after its durable attempted; then the process dies before its end.
            first.effects._append = mock.Mock(side_effect=OSError("killed"))  # type: ignore[method-assign]
            raise KeyboardInterrupt
        first.effects.close()
        second = _gateway(trail=folder / "approvals.jsonl")
        self.assertIn(grant.decision_id, [event["correlation_id"] for event in _events(second, "recovered_unknown")])
        self.assertEqual(authz.outcomes(second.effects.read())[0][grant.decision_id], "unknown")

    def test_the_reader_finds_a_whole_event_after_a_fragment_and_a_write_after_one_starts_a_line(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        whole = authz.effect_event("attempted", ts=authgate.now(), event_id="a" * 32, correlation_id="c1", attempt=1)
        path.write_text('{"schema":"aios.effect-event/2","event":"comp' + json.dumps(whole) + "\n")
        self.assertEqual([event["event_id"] for event in authgate.EffectLog(path).read()], ["a" * 32])
        path.write_text('{"schema":"aios.effect-event/2","event":"comp')
        log = authgate.EffectLog(path)
        self.assertTrue(log.write(whole))
        self.assertEqual(path.read_text().splitlines()[1], json.dumps(log.events[-1], separators=(",", ":")))
        self.assertEqual([event["event_id"] for event in log.read()], ["a" * 32])


class AfterTheLimitTests(unittest.TestCase):
    """C2-5 (C2 review): work done after the time limit reads unknown, and a cancel after an attempt is never read as
    "did not happen" (cancelled: it may have partly happened; not_started only when it never began)."""

    def test_work_done_after_the_time_limit_reads_unknown_not_cancelled(self):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        def run(_arguments, ctx):
            time.sleep(0.35)  # past the 0.2 s limit, within the 0.4 s grace
            ctx.notes["done"] = True  # the work happened; this write raises NotesRevoked
            return "Done."

        slow = Capability("slow_it", 1, 0.2, 0, False, frozenset(), run, lambda _a, _c, said: (bool(said), "seen"),
                          verify_level="effect", method="read", target_kind="none", expects="done",
                          effects=frozenset({"file_write"}), category="filesystem", rollback="", reversible="no")
        runtime = Runtime(Desk(), CancelToken(), capabilities={"slow_it": slow}, clock=lambda: 0.0, gateway=memory_gateway())
        said = runtime.execute(_task("slow_it", 1))
        self.assertIn("may have finished", said)
        end = _events(runtime.gateway)[-1]
        self.assertEqual((end["event"], end["execution"], end["reason"]), ("cancelled", "unknown", "after_limit"))
        self.assertEqual(authz.event_state(end), "unconfirmed")
        self.assertEqual(list(authz.outcomes(_events(runtime.gateway))[0].values()), ["unknown"])

    def test_a_cancel_part_way_and_one_before_the_effect_are_told_apart(self):
        part_way = authz.effect_event("cancelled", execution="cancelled", reason="cancelled")
        before = authz.effect_event("cancelled", execution="not_started", reason="stopped")
        self.assertEqual((authz.event_state(part_way), authz.event_state(before)), ("cancelled", "cancelled"))
        self.assertNotEqual(part_way["execution"], before["execution"])


class MediumFindingTests(unittest.TestCase):
    """The C2 review's mediums: C2-6, C2-7, C2-8, C2-10."""

    def test_c2_6_after_a_failed_fsync_nothing_is_allowed_or_asked_until_a_synced_write_succeeds(self):
        gateway = _gateway(trail=_folder(self) / "approvals.jsonl")

        def broken(_fd: int) -> None:
            raise OSError(5, "Input/output error")

        gateway.effects._sync = broken
        grant = gateway.authorise(_request()).grant
        with self.assertRaises(authgate.Unrecorded), gateway.executing(grant):
            self.fail("ran")
        again = gateway.authorise(_request())
        asked = gateway.authorise(_request(capability="save_file", tier=2))
        self.assertEqual((again.verdict, again.reason), (Verdict.BLOCK, "unrecorded"))
        self.assertEqual((asked.verdict, asked.reason, asked.request), (Verdict.BLOCK, "unrecorded", None))
        self.assertIsNone(gateway.broker.current)
        gateway.effects._sync = os.fsync  # the disk keeps records again: the next request's synced record shows it
        self.assertEqual(gateway.authorise(_request()).verdict, Verdict.ALLOW)

    def test_c2_7_the_production_redaction_keeps_every_contract_field(self):
        token = "ghp_" + "a1B2c3D4" * 5
        path = _folder(self) / authgate.EFFECTS_FILE
        gateway = _gateway(effects=authgate.EffectLog(path, redact=redact))
        grant = gateway.authorise(_request(step_id=token)).grant
        with gateway.executing(grant):
            pass
        on_disk = gateway.effects.read()
        self.assertEqual({event["authorization"] for event in on_disk}, {"", "granted"})
        self.assertTrue(all(authz.conforms(event) for event in on_disk))
        self.assertNotIn(token, path.read_text())
        mangled = authgate.EffectLog(path, redact=lambda value: "[redacted]" if value == "granted" else value)
        self.assertFalse(mangled.write(authz.effect_event("attempted", authorization="granted")))

    def test_c2_8_the_folder_is_synced_when_the_file_is_made_and_when_it_is_rotated(self):
        folder = _folder(self)
        synced: list[str] = []
        real_fsync = os.fsync

        def record(descriptor: int) -> None:
            synced.append(os.readlink(f"/proc/self/fd/{descriptor}"))
            real_fsync(descriptor)

        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE, sync=record, limit=1500)
        event = authz.effect_event("attempted", ts=authgate.now(), event_id="e" * 32, correlation_id="c1", attempt=1)
        with mock.patch("os.fsync", side_effect=record):
            for _ in range(5):
                self.assertTrue(log.write(event, durable=True))
        self.assertTrue((folder / "effects.jsonl.1").exists())
        self.assertGreaterEqual(synced.count(str(folder)), 2)

    def test_c2_10_no_record_carries_a_digest_of_the_arguments(self):
        folder = _folder(self)
        gateway = _gateway(trail=folder / "approvals.jsonl")
        arguments = {"query": "my secret plans"}
        grant = gateway.authorise(_request(arguments=arguments)).grant
        with gateway.executing(grant):
            pass
        gateway.authorise(_request(arguments=arguments, read_only=True))
        written = (folder / authgate.EFFECTS_FILE).read_text() + (folder / "approvals.jsonl").read_text()
        self.assertNotIn(approvals.digest(arguments), written)
        self.assertNotIn("digest", authz.EVENT_FIELDS)
        self.assertEqual(json.loads((folder / "approvals.jsonl").read_text().splitlines()[-1])["digest"], "")


class LowRecordTests(unittest.TestCase):
    """The C2 review's lows: C2-11 (what the log opens), C2-12 (names), C2-14 (record gaps)."""

    def test_c2_11_a_fifo_in_the_log_s_place_does_not_hang_the_start_and_a_wider_file_is_tightened(self):
        folder = _folder(self)
        os.mkfifo(folder / "effects.jsonl.1")
        started: list[authgate.Gateway] = []
        opener = threading.Thread(target=lambda: started.append(_gateway(trail=folder / "approvals.jsonl")),
                                  daemon=True)
        opener.start()
        opener.join(5)
        self.assertEqual(len(started), 1, "the gateway's start hung on a FIFO")
        path = folder / authgate.EFFECTS_FILE
        path.write_text("")
        path.chmod(0o644)
        self.assertTrue(started[0].effects.write(authz.effect_event("requested")))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        (folder / "effects.jsonl.1").unlink()
        os.mkfifo(path.with_name("elsewhere"))
        path.unlink()
        path.symlink_to(path.with_name("elsewhere"))
        self.assertFalse(started[0].effects.write(authz.effect_event("requested")))

    def test_c2_12_a_name_or_id_that_is_not_one_is_left_out_whole(self):
        event = authz.effect_event("requested", capability="open the door, then type my password hunter2",
                                   task_id="a b\nc", step_id="x" * 500, correlation_id="c1; rm -rf",
                                   owner="Runtime!", approval="auto")
        self.assertEqual((event["capability"], event["task_id"], event["step_id"], event["correlation_id"],
                          event["owner"], event["approval"]), ("", "", "", "", "", "auto"))
        for word in ("door", "password", "hunter2", "rm"):
            self.assertNotIn(word, json.dumps(event))
        kept = authz.effect_event("requested", capability="open_app", task_id="a1b2c3-1", step_id="open_app-1",
                                  correlation_id="0f" * 8, ts="2026-11-18T09:00:00.000Z")
        self.assertEqual((kept["capability"], kept["task_id"], kept["step_id"], kept["correlation_id"], kept["ts"]),
                         ("open_app", "a1b2c3-1", "open_app-1", "0f" * 8, "2026-11-18T09:00:00.000Z"))

    def test_c2_14_an_open_attempt_outlasts_two_rotations(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path, limit=2_500)
        attempted = authz.effect_event("attempted", ts=authgate.now(), event_id="a" * 32, correlation_id="long",
                                       capability="run_tests", tier=2, attempt=1)
        self.assertTrue(log.write(attempted, durable=True))
        for number in range(30):
            log.write(authz.effect_event("requested", ts=authgate.now(), event_id=f"{number:032d}",
                                         correlation_id=f"c{number}"))
        self.assertTrue(path.with_name("effects.jsonl.1").exists())
        self.assertIn("a" * 32, [event["event_id"] for event in log.read()])
        log.close()
        self.assertEqual([event["correlation_id"] for event in authgate.EffectLog(path).recover()], ["long"])

    def test_c2_14_recovery_reports_only_what_it_wrote_and_a_failed_attempt_gets_an_end(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        dead = authgate.EffectLog(path)
        dead.write(authz.effect_event("attempted", ts=authgate.now(), event_id="b" * 32, correlation_id="gone",
                                      attempt=1), durable=True)
        dead.close()
        failing = authgate.EffectLog(path)
        failing._append = mock.Mock(side_effect=OSError("disk full"))  # type: ignore[method-assign]
        self.assertEqual(failing.recover(), [])
        gateway = _gateway(effects=authgate.EffectLog(path, sync=mock.Mock(side_effect=OSError("eio"))))
        grant = gateway.authorise(_request()).grant
        with self.assertRaises(authgate.Unrecorded), gateway.executing(grant):
            self.fail("ran")
        end = _events(gateway)[-1]
        self.assertEqual((end["event"], end["execution"], end["reason"]), ("failed", "not_started", "unrecorded"))


class C2RecheckTests(unittest.TestCase):
    """The C2 re-check's lows at ``51d79ae``: N2 (two starts at once), N4 (names and ids keep their shapes), N5 (one
    recovery per log), N6 (a failed folder sync), N7 (a lock file removed or replaced). N3 is the composition-root
    pin in DurableLogTests; N8 is the writer-identity limits, in authgate's docstrings."""

    def _event(self, number: int, name: str = "requested") -> dict[str, object]:
        return authz.effect_event(name, ts=authgate.now(), event_id=f"{number:032d}", correlation_id=f"c{number}")

    def test_n2_two_starts_at_once_record_one_dead_writer_s_attempt_once(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        dead = authgate.EffectLog(path)
        self.assertTrue(dead.write(authz.effect_event("attempted", ts=authgate.now(), event_id="d" * 32,
                                                      correlation_id="gone", capability="open_app", tier=1,
                                                      attempt=1), durable=True))
        dead.close()
        both_read = threading.Barrier(2, timeout=5)
        real_read = authgate.EffectLog.read

        def read(log: authgate.EffectLog) -> list[dict[str, object]]:
            found = real_read(log)
            both_read.wait()  # each start has read the file before either writes
            return found

        recovered: list[list[dict[str, object]]] = []
        with mock.patch.object(authgate.EffectLog, "read", read):
            starts = [threading.Thread(target=lambda log=log: recovered.append(log.recover()))
                      for log in (authgate.EffectLog(path), authgate.EffectLog(path))]
            for start in starts:
                start.start()
            for start in starts:
                start.join(10)
        events = authgate.EffectLog(path).read()
        self.assertEqual([event["correlation_id"] for event in events if event["event"] == "recovered_unknown"],
                         ["gone"])
        self.assertEqual(sorted(len(found) for found in recovered), [0, 1])
        self.assertEqual(authz.outcomes(events), ({"gone": "unknown"}, {}))

    def test_n4_every_registered_name_owner_pair_and_generated_id_keeps_its_shape(self):
        from tests.test_action_specs import _browser
        from voice_os.installcap import browser_capabilities
        from voice_os.orchestrator import _stamped

        def kept(**fields: object) -> bool:
            event = authz.effect_event("attempted", **fields)
            return all(event[name] == value for name, value in fields.items())

        lost = [f"capability {name}" for name, capability in browser_capabilities().items()
                if not kept(capability=name, rollback=capability.rollback, verify_level=capability.verify_level)]
        lost += [f"owner pair {owner}:{action}" for owner, action in authz.OWNER_TIERS
                 if not kept(owner=owner, capability=action)]
        lost += [f"owner {owner}" for owner in authz.OWNERS if not kept(owner=owner)]
        self.assertEqual(lost, [], "a name outside its shape is written as \"\" on every event (authz._SHAPES)")
        # The ids the code makes, through the code that makes them: a stored step's run (its task's id, its step's,
        # and its action id "<task id>:<index>" from the orchestrator), the gateway's decision, grant and event ids,
        # and a question's request id.
        _desk, actor = _browser()
        task_id = "0f1e2d3c4b5a"  # the orchestrator's own ids are uuid4().hex[:12]
        stamped = _stamped(task_id, [actor.runtime.spec_for("open git hub")])[0]
        self.assertEqual(actor.runtime.run_spec(stamped), "GitHub is open.")
        record = actor.runtime.audit.records[-1]
        mine = [event for event in actor.gateway.effects.events if event["task_id"] == record["task_id"]]
        self.assertEqual([event["event"] for event in mine],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        for event in mine:
            self.assertEqual((event["step_id"], event["action_id"]), (record["step_id"], f"{task_id}:0"))
            self.assertTrue(event["event_id"] and event["correlation_id"])
        self.assertTrue(all(event["grant_id"] for event in mine[1:]))
        gateway = _gateway()
        decision = gateway.authorise(_request(capability="save_file", tier=2))
        grant = gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "save_file")
        authorized = _events(gateway, "authorized")[-1]
        self.assertEqual((authorized["approval"], authorized["grant_id"], authorized["correlation_id"]),
                         (decision.request.request_id, grant.grant_id, decision.decision_id))

    def test_n5_the_listen_path_recovers_its_log_once_however_many_apps_it_opens(self):
        from tests.test_m1 import Desk
        from voice_os.engine import Engine
        from voice_os.session import Session

        folder = _folder(self)
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        reads: list[int] = []
        real_read = authgate.EffectLog.read

        def read(own: authgate.EffectLog) -> list[dict[str, object]]:
            reads.append(1)
            return real_read(own)

        with mock.patch.object(authgate.EffectLog, "read", read):
            engine = Engine(lambda _text: None, read_only=True, desktop=Desk(),
                            session=Session.load(folder / "session.json"), a11y=None, screen=object(), effects=log)
            for _ in range(3):
                self.assertEqual(engine.handle("computer open mousepad").say, "Read only mode will not open Mousepad.")
        self.assertEqual(len(reads), 1, "one recovery of the log, not one for each app opened")
        self.assertEqual(authgate.EffectLog(folder / authgate.EFFECTS_FILE).recover_once(), [])

    def test_n6_a_folder_sync_that_fails_fails_the_write_that_made_or_rotated_the_file(self):
        folder = _folder(self)
        path = folder / authgate.EFFECTS_FILE
        real_fsync = os.fsync

        def folders_fail(descriptor: int) -> None:
            if os.path.isdir(f"/proc/self/fd/{descriptor}"):
                raise OSError(5, "Input/output error")
            real_fsync(descriptor)

        log = authgate.EffectLog(path, limit=1500)
        with mock.patch("os.fsync", side_effect=folders_fail):
            made = log.write(self._event(0))
        self.assertEqual((made, log.healthy), (False, False), "the file was made and its folder not synced")
        self.assertTrue(log.write(self._event(1), durable=True))
        self.assertTrue(log.healthy)
        results = []
        with mock.patch("os.fsync", side_effect=folders_fail):
            for number in range(2, 60):
                results.append(log.write(self._event(number)))
                if path.with_name("effects.jsonl.1").exists():
                    break
        self.assertTrue(path.with_name("effects.jsonl.1").exists())
        self.assertEqual((results[-1], all(results[:-1]), log.healthy), (False, True, False))

    def test_n7_a_lock_file_removed_or_replaced_is_opened_again_so_writers_still_exclude_each_other(self):
        for how in ("replaced", "removed"):
            with self.subTest(how=how):
                folder = _folder(self)
                log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
                self.assertTrue(log.write(self._event(1)))  # its lock file is open now
                lock = folder / "effects.jsonl.lock"
                if how == "replaced":
                    other = folder / "other.lock"
                    other.write_text("")
                    other.chmod(0o600)
                    os.replace(other, lock)
                else:
                    lock.unlink()
                release = _hold_the_lock(self, folder)  # another writer locks the file at the path now
                self.assertFalse(log.write(self._event(2)), "it wrote while another writer held the lock")
                release()
                self.assertTrue(log.write(self._event(3), durable=True))
                self.assertEqual([event["event_id"] for event in log.read()],
                                 [f"{number:032d}" for number in (1, 2, 3)])


SPAWNING = """A capability whose run starts its own helper (sleep), tracked by its step's token, and waits for it."""


class ChildProcessTests(unittest.TestCase):
    """C2-13 (C2 review), edge case 7 (a): a step's own child process killed by Stop, by its time limit and by an
    external SIGKILL: the step's run ends cancelled or failed, never completed or verified; its grant is spent; the
    child is reaped. (b), the Voice OS-like process killed inside executing, is
    DurableLogTests.test_another_process_s_attempt_is_left_while_it_runs_and_recovered_once_it_is_killed."""

    def _runtime(self, timeout: float = 5.0):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        children: list[int] = []

        def run(_arguments, ctx):
            helper = subprocess.Popen(["sleep", "30"], start_new_session=True)
            ctx.cancel.track(helper)
            children.append(helper.pid)
            code = helper.wait()
            ctx.cancel.check()
            if code < 0:
                raise RuntimeError(f"its helper was killed by signal {-code}")
            return "Done."

        capability = Capability("spawn_it", 1, timeout, 0, False, frozenset(), run,
                                lambda _a, _c, said: (said == "Done.", "seen"), verify_level="effect", method="read",
                                target_kind="none", expects="done", effects=frozenset({"spawn"}),
                                category="agent-orchestration", rollback="", reversible="no")
        return Runtime(Desk(), CancelToken(), capabilities={"spawn_it": capability}, gateway=memory_gateway()), children

    def _wait_for(self, condition, seconds: float = 10.0) -> None:
        deadline = time.monotonic() + seconds
        while not condition() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(condition())

    def _ended(self, runtime, children: list[int], expected: set[str]) -> None:
        self._wait_for(lambda: _events(runtime.gateway)[-1]["event"] in expected)
        names = [event["event"] for event in _events(runtime.gateway)]
        self.assertNotIn("completed", names)
        self.assertNotIn("verified", names)
        self.assertEqual(runtime.gateway._live, {})
        with self.assertRaises(ChildProcessError):
            os.waitpid(children[0], os.WNOHANG)  # reaped: no zombie left
        self.assertFalse(Path(f"/proc/{children[0]}").exists())

    def test_stop_kills_the_child_and_the_run_ends_cancelled(self):
        runtime, children = self._runtime()
        said: list[str] = []
        worker = threading.Thread(target=lambda: said.append(runtime.execute(_task("spawn_it", 1))))
        worker.start()
        self._wait_for(lambda: bool(children))
        runtime.cancel.cancel()
        worker.join(15)
        self.assertEqual(said, ["Stopped. It may have taken effect."])  # its run had begun (honest-outcomes H7)
        self._ended(runtime, children, {"cancelled"})

    def test_the_time_limit_kills_the_child_and_the_run_ends_cancelled(self):
        runtime, children = self._runtime(timeout=0.5)
        self.assertEqual(runtime.execute(_task("spawn_it", 1)), "That timed out.")
        self._ended(runtime, children, {"cancelled"})

    def test_an_external_sigkill_of_the_child_ends_the_run_failed(self):
        runtime, children = self._runtime()
        said: list[str] = []
        worker = threading.Thread(target=lambda: said.append(runtime.execute(_task("spawn_it", 1))))
        worker.start()
        self._wait_for(lambda: bool(children))
        os.kill(children[0], signal.SIGKILL)
        worker.join(15)
        self.assertEqual(said, ["That did not finish."])
        self._ended(runtime, children, {"failed"})


class TrailTests(unittest.TestCase):
    """BC-4: blocked and previewed decisions in state/approvals.jsonl, keys only added, no argument or summary."""

    def test_blocked_and_previewed_are_written_with_ids_and_digest_only(self):
        trail = _folder(self) / "approvals.jsonl"
        gateway = _gateway(trail=trail)
        gateway.authorise(_request(read_only=True, summary="Type my password hunter2."))
        gateway.authorise(_request(dry_run=True))
        lines = [json.loads(line) for line in trail.read_text().splitlines()]
        self.assertEqual([line["event"] for line in lines], ["blocked", "previewed"])
        self.assertEqual([line["reason"] for line in lines], ["read_only", "dry_run"])
        self.assertEqual(set(lines[0]) - {"reason"}, set(gateway.broker.history[0]) - {"reason"})
        self.assertNotIn("hunter2", trail.read_text() + (trail.with_name(authgate.EFFECTS_FILE)).read_text())
        self.assertNotIn("firefox", trail.read_text() + (trail.with_name(authgate.EFFECTS_FILE)).read_text())


class OneGatewayTests(unittest.TestCase):
    """I-A4 (T4): an actor makes one gateway and every part of it holds that one."""

    def test_the_runtime_forms_and_writer_share_the_actor_s_gateway_and_stop_goes_through_it(self):
        from tests.test_browse import BrowserDesk
        from tests.test_controls import _actor

        actor = _actor(BrowserDesk(["GitHub"]))
        self.assertIsInstance(actor.gateway, authgate.Gateway)
        self.assertIs(actor.runtime.gateway, actor.gateway)
        self.assertIs(actor.forms.gateway, actor.gateway)
        self.assertIs(actor.writer.gateway, actor.gateway)
        self.assertIs(actor.approvals, actor.gateway.broker)
        self.assertIs(actor.runtime.approvals, actor.gateway.broker)
        grant = actor.gateway.authorise(_request(capability="launch_application", tier=1)).grant
        self.assertIsInstance(grant, Grant)
        actor.halt()
        with self.assertRaises(authgate.Stopped), actor.gateway.executing(grant):
            pass


class RuntimeTests(unittest.TestCase):
    """A3: the runtime authorises, asks, confirms and acts through the gateway, and its steps' events (C2)."""

    def _runtime(self, *capabilities: Capability, **kw: object):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        now = {"t": 0.0}
        made = {key: kw.pop(key) for key in ("effects", "approvals") if key in kw}
        kw.setdefault("gateway", memory_gateway(**made))
        runtime = Runtime(Desk(), CancelToken(), capabilities={c.name: c for c in capabilities},
                          clock=lambda: now["t"], **kw)  # type: ignore[arg-type]
        return runtime, now

    def _names(self, runtime, correlation: str | None = None) -> list[str]:
        return [str(event["event"]) for event in runtime.gateway.effects.events
                if correlation is None or event["correlation_id"] == correlation]

    def test_an_allowed_step_runs_under_its_grant_and_every_event_shares_its_correlation_id(self):
        held = []
        save = _capability("note_it", 1, lambda _a, _c: held.append(authgate.current()) or "Noted.")
        runtime, _now = self._runtime(save)
        self.assertEqual(runtime.execute(_task("note_it", 1)), "Noted.")
        self.assertEqual(held[0][0].scope.capability, "note_it")
        self.assertEqual(held[0][1], frozenset({"file_write"}))
        events = list(runtime.gateway.effects.events)
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual(len({event["correlation_id"] for event in events}), 1)
        self.assertEqual((events[-1]["verify_level"], events[1]["approval"]), ("effect", "auto"))
        self.assertEqual(runtime.audit.records[-1]["approval"], "not_required")

    def test_an_asked_step_runs_on_the_spoken_grant_of_its_own_question(self):
        ran = []
        save = _capability("save_it", 2, lambda _a, _c: ran.append("ran") or "Noted.")
        runtime, _now = self._runtime(save)
        self.assertEqual(runtime.execute(_task("save_it", 2)), "Say approve to save it.")
        request = runtime.ticket
        self.assertIs(request, runtime.gateway.current)
        self.assertEqual(runtime.approve("approve"), "Noted.")
        authorized = [event for event in runtime.gateway.effects.events if event["event"] == "authorized"][0]
        self.assertEqual((authorized["approval"], authorized["reason"]), (request.request_id, "spoken"))
        self.assertEqual(self._names(runtime), ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual(runtime.audit.records[-1]["approval"], "spoken")

    def test_an_approval_that_expires_before_the_step_runs_nothing(self):
        ran = []
        runtime, now = self._runtime(_capability("save_it", 2, lambda _a, _c: ran.append("ran") or "Noted."))
        runtime.execute(_task("save_it", 2))
        now["t"] = 16.0
        self.assertEqual(runtime.approve("approve"), "That approval expired.")
        self.assertEqual(ran, [])
        self.assertEqual(self._names(runtime), ["requested", "denied"])
        self.assertEqual(authz.outcomes(runtime.gateway.effects.events)[0].popitem()[1], "not_attempted")

    def test_a_desktop_that_changed_after_the_approval_is_not_attempted(self):
        from voice_os.snapshot import STALE_LINE

        ran = []
        runtime, _now = self._runtime(_capability("save_it", 2, lambda _a, _c: ran.append("ran") or "Noted."))
        runtime.execute(_task("save_it", 2))
        self.assertIsNotNone(runtime.pending.steps[0].seen)
        with mock.patch("voice_os.runtime.drift", return_value=True):
            self.assertEqual(runtime.approve("approve"), STALE_LINE)
        self.assertEqual(ran, [])
        # The grant it never used ends its action (the C2 review's C2-14; the auth review's L2).
        self.assertEqual(self._names(runtime), ["requested", "authorized", "denied"])
        self.assertEqual(runtime.gateway.effects.events[-1]["reason"], "changed")
        self.assertEqual(authz.outcomes(runtime.gateway.effects.events)[0].popitem()[1], "not_attempted")

    def test_no_record_no_effect_and_an_unhealthy_log_refuses_the_next_step_before_it_runs(self):
        ran = []
        runtime, _now = self._runtime(_capability("note_it", 1, lambda _a, _c: ran.append("ran") or "Noted."),
                                      _capability("look_it", 0, lambda _a, _c: "Looked.", effects=frozenset()))
        runtime.gateway.effects.path = _folder(self) / authgate.EFFECTS_FILE

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        runtime.gateway.effects._sync = broken
        self.assertEqual(runtime.execute(_task("note_it", 1)), authgate.UNRECORDED)
        self.assertEqual(ran, [])
        self.assertEqual(runtime.audit.records[-1]["evidence"], "effect log unavailable")
        runtime.gateway.effects.path = None
        runtime.gateway.effects.healthy = False
        self.assertEqual(runtime.execute(_task("note_it", 1)), authgate.UNRECORDED)
        self.assertEqual((ran, runtime.audit.records[-1]["approval"]), ([], "rejected"))
        self.assertEqual(runtime.execute(_task("look_it", 0)), "Looked.")

    def test_a_stop_part_way_is_cancelled_and_said_as_before(self):
        partial = []

        def run(_arguments, _ctx):
            partial.append("half")
            raise Cancelled()

        runtime, _now = self._runtime(_capability("note_it", 1, run))
        self.assertEqual(runtime.execute(_task("note_it", 1)), "Stopped. It may have taken effect.")
        self.assertEqual(partial, ["half"])
        self.assertEqual(self._names(runtime)[-2:], ["attempted", "cancelled"])

    def test_a_step_whose_capability_is_another_s_rollback_rolls_nothing_back(self):
        # C2-1 (C2 review): "open GitHub" then "scroll down" (page_control, open_site's declared rollback, which also
        # scrolls) leaves the site verified; so does show then hide. No step names the action it undoes in src yet.
        # (Named after them: the registry's own argument rules for page_control are not what this is about.)
        runtime, _now = self._runtime(
            _capability("open_page", 1, lambda _a, _c: "Opened GitHub.", rollback="move_page"),
            _capability("move_page", 1, lambda _a, _c: "Scrolled down.", rollback="move_page"),
            _capability("show_it", 1, lambda _a, _c: "Shown.", rollback="hide_it"),
            _capability("hide_it", 1, lambda _a, _c: "Hidden.", rollback="show_it"))
        for name in ("open_page", "move_page", "show_it", "hide_it"):
            runtime.execute(_task(name, 1))
        found, conflicts = authz.outcomes(runtime.gateway.effects.events)
        self.assertEqual((sorted(found.values()), conflicts), (["verified"] * 4, {}))
        self.assertEqual(_events(runtime.gateway, "rolled_back", "rollback_failed"), [])

    def test_the_t6_sentinel_sees_a_run_without_a_grant(self):
        from tests.gateway_sentinel import watching

        with watching() as sentinel:
            outside = _capability("note_it", 1, lambda _a, _c: "Noted.")
            runtime, _now = self._runtime(outside)
            runtime.execute(_task("note_it", 1))
            self.assertEqual((sentinel.calls, sentinel.violations), (1, []))
            outside.run({}, runtime)
            self.assertEqual(sentinel.violations, ["note_it: run with no grant"])
        self.assertFalse(getattr(outside.run, "_t6", False))


def _slow_sync(entered: threading.Event, release: threading.Event):
    """An fsync that waits: Stop can come while ``attempted`` is being written (the auth review's H1)."""
    def sync(_fd: int) -> None:
        entered.set()
        release.wait(5)

    return sync


def _stop_during_the_sync(gateway: authgate.Gateway, cancel: CancelToken) -> threading.Thread:
    """Another thread presses Stop while the effect's ``attempted`` is synced, as Actor.halt does: the gateway's
    Stop, then the cancel token."""
    folder = Path(tempfile.mkdtemp())
    gateway.effects.path = folder / authgate.EFFECTS_FILE
    entered, release = threading.Event(), threading.Event()
    gateway.effects._sync = _slow_sync(entered, release)

    def press_stop() -> None:
        entered.wait(5)
        gateway.stop("stopped")
        cancel.cancel()
        release.set()

    stopper = threading.Thread(target=press_stop)
    stopper.start()
    return stopper


class StopTests(unittest.TestCase):
    """H1 (auth review): Stop wins over an effect that has not started, however late it comes before the effect: while
    ``attempted`` is synced, between a grant's issue and its use, or while a decision is made."""

    def test_a_stop_during_the_attempted_fsync_keeps_a_runtime_step_from_running(self):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        ran: list[str] = []
        capability = _capability("note_it", 1, lambda _a, _c: ran.append("ran") or "Noted.")
        runtime = Runtime(Desk(), CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        stopper = _stop_during_the_sync(runtime.gateway, runtime.cancel)
        said = runtime.execute(_task("note_it", 1))
        stopper.join()
        self.assertEqual((said, ran), ("Stopped.", []))
        names = [(event["event"], event["reason"], event["execution"]) for event in runtime.gateway.effects.events]
        self.assertEqual(names[-2:], [("attempted", "ok", "started"), ("cancelled", "stopped", "not_started")])
        self.assertNotIn("completed", [name for name, _reason, _execution in names])
        self.assertEqual(runtime.audit.records[-1]["approval"], "cancelled")

    def test_a_stop_during_the_attempted_fsync_keeps_a_form_submit_from_pressing(self):
        from tests.test_form_fill_target import _session

        session, current, _writes, audit = _session()
        session.cancel = CancelToken()
        session.sleep = lambda _seconds: None
        pressed: list[str] = []
        current[0].buttons[0].press = lambda: pressed.append("pressed") or True
        self.assertEqual(session.handle("submit"), "Say approve submit to submit the form. I have not submitted it.")
        stopper = _stop_during_the_sync(session.gateway, session.cancel)
        said = session.confirm_submit()
        stopper.join()
        self.assertEqual((said, pressed), ("Stopped. I have not submitted the form.", []))
        self.assertEqual((audit.records[-1]["evidence"], audit.records[-1]["verified"]), ("cancelled", False))

    def test_a_stop_during_the_attempted_fsync_keeps_a_fill_and_a_revision_from_acting(self):
        from tests.test_form_fill_target import FILL, _session
        from tests.test_revision import setup

        session, _current, writes, _audit = _session()
        session.cancel = CancelToken()
        session.handle(FILL)
        stopper = _stop_during_the_sync(session.gateway, session.cancel)
        self.assertEqual(session.approve_fill(), "Stopped.")
        stopper.join()
        self.assertEqual(writes, [])
        desk, wid, actor = setup()
        original = desk.body[wid]
        actor.accept("proofread that")
        stopper = _stop_during_the_sync(actor.gateway, actor.cancel)
        result = actor.writer.approve_revision()
        stopper.join()
        self.assertEqual((result.said, result.evidence), ("Stopped.", "cancelled"))
        self.assertEqual(desk.body[wid], original)

    def test_a_grant_issued_while_stop_runs_does_not_survive_it(self):
        gateway = _gateway()
        decision = gateway.authorise(_request(capability="save_file", tier=2))
        real_grant = gateway.broker.grant

        def grant_then_stop(*args, **kwargs):
            problem = real_grant(*args, **kwargs)
            gateway.stop()  # the Stop button on another thread, between the broker's grant and the gateway's issue
            return problem

        gateway.broker.grant = grant_then_stop  # type: ignore[method-assign]
        refused = gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "save_file")
        self.assertEqual(refused, authz.Refusal("stopped"))
        self.assertEqual(gateway._live, {})
        self.assertEqual(_events(gateway)[-1]["reason"], "stopped")

    def test_an_allow_decided_while_stop_runs_issues_no_grant(self):
        gateway = _gateway()

        def tier_then_stop(name: str) -> int | None:
            gateway.stop()  # Stop while the decision is made
            return TIERS.get(name)

        gateway.registry_tier = tier_then_stop
        decision = gateway.authorise(_request())
        self.assertEqual((decision.verdict, decision.reason, decision.grant), (Verdict.BLOCK, "stopped", None))
        self.assertEqual(gateway._live, {})

    def test_a_grant_stop_removed_is_refused_as_stopped_and_its_effect_does_not_start(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        gateway.stop()
        ran: list[str] = []
        with self.assertRaises(authgate.Stopped), gateway.executing(grant):
            ran.append("ran")
        self.assertEqual(ran, [])
        self.assertEqual((_events(gateway)[-1]["event"], _events(gateway)[-1]["reason"]), ("denied", "stopped"))


# Another process holding the effect log's lock: it locks, says so, then sleeps (or is stopped by the test).
HOLDER = """
import fcntl, os, sys, time
descriptor = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o600)
fcntl.flock(descriptor, fcntl.LOCK_EX)
open(sys.argv[2], "w").write("held")
time.sleep(120)
"""


def _hold_the_lock(case: unittest.TestCase, folder: Path, *, stopped: bool = False):
    """Another process that holds ``folder``'s effect log lock (as a writer in the middle of a write does), asleep, or
    stopped with SIGSTOP (Ctrl+Z part way through a write); the function that ends it, which the cleanup calls too."""
    marker = folder / "held"
    holder = subprocess.Popen([sys.executable, "-c", HOLDER, str(folder / "effects.jsonl.lock"), str(marker)])

    def release() -> None:
        if holder.poll() is None:
            holder.kill()  # SIGKILL ends a stopped process too
        holder.wait(10)

    case.addCleanup(release)
    for _ in range(400):
        if marker.exists():
            break
        time.sleep(0.025)
    if stopped:
        os.kill(holder.pid, signal.SIGSTOP)
    return release


def _in_thread(work) -> tuple[threading.Thread, list[object]]:
    """``work`` on a thread of its own, started; what it returned or raised, once it has."""
    done: list[object] = []

    def run() -> None:
        try:
            done.append(work())
        except BaseException as error:  # noqa: B036 - reported to the test
            done.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, done


class StopNeverWaitsTests(unittest.TestCase):
    """The C2 re-check's N1 (the auth re-check's N3): another process that holds the effect log's lock, asleep or
    stopped, never delays Stop's safety actions, and no step starts after Stop; every wait for the lock is bounded and
    then fails closed (an ``attempted`` starts nothing); what could not be written is written once the lock is free,
    and until then the log reads unhealthy; and the next request then runs as usual."""

    BOUND = 0.5  # seconds: far longer than Stop's part in memory, far shorter than a holder that never lets go

    def _actor(self, folder: Path, waiting: str):
        from tests.test_form_fill_target import FILL, _field
        from tests.test_revision import setup
        from voice_os.forms import Button, Snapshot

        writes: list[tuple[str, str, str]] = []
        form = Snapshot("Application", 50, [_field(writes, "First name", required=True)],
                        [Button("Submit", lambda: True)], window="Original form", window_id="0x101")
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        _desk, _wid, actor = setup(effects=log, inspect=lambda: form, command_line=lambda _pid: "form-app")
        if waiting == "a fill":
            self.assertIn("Say approve to fill.", actor.forms.handle(FILL))
        elif waiting == "a revision":
            self.assertIn("Say approve", actor.accept("proofread that"))
        asked = [event["correlation_id"] for event in log.events
                 if event["event"] == "requested" and event["owner"] in {"forms", "writer"}]
        return actor, log, asked

    def test_halt_cancels_revokes_stops_jobs_and_lets_keys_go_at_once_while_another_process_holds_the_lock(self):
        for waiting, stopped in (("nothing", False), ("a fill", False), ("a revision", False), ("a fill", True)):
            with self.subTest(waiting=waiting, holder="stopped" if stopped else "asleep"):
                folder = _folder(self)
                actor, log, asked = self._actor(folder, waiting)
                released: list[float] = []
                actor.desktop.release_modifiers = lambda released=released: released.append(time.monotonic())
                jobs: list[float] = []
                # A step about to start (a tier-1 capability the actor's registry holds).
                grant = actor.gateway.authorise(_request(capability="launch_application")).grant
                release = _hold_the_lock(self, folder, stopped=stopped)

                def step(grant=grant, actor=actor) -> str:
                    with actor.gateway.executing(grant, stopped=lambda: actor.cancel.cancelled):
                        return "ran"

                worker, outcome = _in_thread(step)
                time.sleep(0.05)  # its attempted now waits for the lock
                with mock.patch("voice_os.agentpipes.stop_all", side_effect=lambda _ctx, jobs=jobs: jobs.append(1) or 0):
                    started = time.monotonic()
                    halter, _halted = _in_thread(actor.halt)
                    while time.monotonic() - started < self.BOUND and not (
                            actor.cancel.cancelled and released and jobs):
                        time.sleep(0.005)
                    took = time.monotonic() - started
                    safe = {"token cancelled": actor.cancel.cancelled, "keys let go": bool(released),
                            "jobs stopped": bool(jobs), "nothing waits": actor.gateway.waiting() is None}
                    release()  # the holder lets go
                    halter.join(10)
                    worker.join(10)
                safe["no step started after Stop"] = "ran" not in outcome
                self.assertEqual(safe, dict.fromkeys(safe, True))
                self.assertLess(took, self.BOUND)
                self.assertFalse(halter.is_alive() or worker.is_alive())
                # The lock is free: the next request runs as usual, and what Stop ended is on record.
                again = actor.gateway.authorise(_request(capability="launch_application", step_id="s2"))
                ran: list[str] = []
                with actor.gateway.executing(again.grant):
                    ran.append("ran")
                self.assertEqual(ran, ["ran"])
                self.assertTrue(log.healthy)
                events = log.read()
                found = authz.outcomes(events)[0]
                self.assertEqual(found[again.decision_id], "completed")
                self.assertIn(found[grant.decision_id], {"failed", "cancelled"})
                for correlation in asked:
                    self.assertEqual([event["reason"] for event in events if event["correlation_id"] == correlation
                                      and event["event"] == "denied"], ["dropped"])

    def test_an_attempted_that_cannot_get_the_lock_in_time_starts_nothing_and_is_written_once_it_is_free(self):
        folder = _folder(self)
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        gateway = _gateway(effects=log)
        grant = gateway.authorise(_request()).grant
        release = _hold_the_lock(self, folder)
        ran: list[str] = []

        def step() -> None:
            with gateway.executing(grant):
                ran.append("ran")

        started = time.monotonic()
        worker, outcome = _in_thread(step)
        worker.join(4 * self.BOUND)
        took, waited = time.monotonic() - started, worker.is_alive()
        healthy = log.healthy
        release()
        worker.join(10)
        self.assertFalse(waited, "the attempted waited for the lock with no limit")
        self.assertLess(took, 2 * self.BOUND)
        self.assertEqual((ran, [type(error) for error in outcome]), ([], [authgate.Unrecorded]))
        self.assertFalse(healthy)
        # Free again: the next write writes what was kept back first, in order, and the synced request heals the log.
        self.assertEqual(gateway.authorise(_request(step_id="s2")).verdict, Verdict.ALLOW)
        self.assertTrue(log.healthy)
        events = log.read()
        mine = [(event["event"], event["reason"], event["execution"]) for event in events
                if event["correlation_id"] == grant.decision_id]
        self.assertEqual(mine[-2:], [("attempted", "ok", "started"), ("failed", "unrecorded", "not_started")])
        self.assertEqual([event["seq"] for event in events], list(range(1, len(events) + 1)))

    def test_a_write_waits_a_bounded_time_for_either_lock_and_keeps_its_event_until_the_next_write(self):
        cases = ("another process holds the file lock", "another thread of this process holds the log")
        for case in cases:
            with self.subTest(case=case):
                folder = _folder(self)
                log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
                if case == cases[0]:
                    release = _hold_the_lock(self, folder)
                else:
                    holding, letting_go = threading.Event(), threading.Event()

                    def hold(log=log, holding=holding, letting_go=letting_go) -> None:
                        with log._lock:
                            holding.set()
                            letting_go.wait(10)

                    holder = threading.Thread(target=hold, daemon=True)
                    holder.start()
                    holding.wait(5)

                    def release(letting_go=letting_go, holder=holder) -> None:
                        letting_go.set()
                        holder.join(10)

                first = authz.effect_event("denied", ts=authgate.now(), event_id="1" * 32, correlation_id="c1",
                                           reason="dropped")
                writer, written = _in_thread(lambda log=log, first=first: log.write(first))
                writer.join(4 * self.BOUND)
                waited = writer.is_alive()
                release()
                writer.join(10)
                self.assertFalse(waited, "the write waited for the lock with no limit")
                self.assertEqual(written, [False])
                self.assertFalse(log.healthy)
                second = authz.effect_event("requested", ts=authgate.now(), event_id="2" * 32, correlation_id="c2")
                self.assertTrue(log.write(second, durable=True))
                self.assertTrue(log.healthy)
                self.assertEqual([(event["event_id"], event["seq"]) for event in log.read()],
                                 [("1" * 32, 1), ("2" * 32, 2)])

    def test_each_owner_s_reject_and_the_listen_path_s_stop_forget_first_and_wait_only_a_bounded_time(self):
        from tests.test_form_fill_target import FILL, _session
        from tests.test_m1 import Desk
        from tests.test_revision import setup
        from voice_os.engine import Engine
        from voice_os.runtime import Runtime
        from voice_os.session import Session

        def a_step_waits(runtime) -> None:
            runtime.capabilities = {**runtime.capabilities, "note_it": _capability("note_it", 2, lambda _a, _c: "Noted.")}
            self.assertEqual(runtime.execute(_task("note_it", 2)), "Say approve to note it.")

        for case in ("forms", "writer", "runtime", "listen path"):
            with self.subTest(case=case):
                folder = _folder(self)
                log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
                token = CancelToken()
                if case == "forms":
                    session, _current, _writes, _audit = _session()
                    session.gateway = _gateway(effects=log)
                    self.assertIn("Say approve to fill.", session.handle(FILL))
                    clear, broker = session.clear, session.gateway.broker

                    def forgotten(session=session) -> bool:
                        return session.pending is None and session.fill_ticket is None
                elif case == "writer":
                    _desk, _wid, actor = setup(effects=log)
                    self.assertIn("Say approve", actor.accept("proofread that"))
                    clear, broker = actor.writer.reject_revision, actor.gateway.broker

                    def forgotten(actor=actor) -> bool:
                        return actor.writer.revision is None and actor.writer.ticket is None
                elif case == "runtime":
                    runtime = Runtime(Desk(), token, gateway=memory_gateway(effects=log))
                    a_step_waits(runtime)
                    clear, broker = runtime.reject, runtime.gateway.broker

                    def forgotten(runtime=runtime) -> bool:
                        return runtime.pending is None and runtime.ticket is None
                else:
                    engine = Engine(lambda _text: None, desktop=Desk(), session=Session.load(folder / "session.json"),
                                    a11y=None, screen=object(), installer=object(), effects=log)
                    runtime = engine._actions()
                    runtime.cancel = token
                    a_step_waits(runtime)
                    clear, broker = (lambda engine=engine: engine.handle("stop", follow=True)), runtime.gateway.broker

                    def forgotten(runtime=runtime, token=token) -> bool:
                        return runtime.pending is None and token.cancelled
                asked = [event["correlation_id"] for event in log.events if event["event"] == "requested"][-1]
                release = _hold_the_lock(self, folder)
                started = time.monotonic()
                clearing, _cleared = _in_thread(clear)
                while time.monotonic() - started < self.BOUND and not (forgotten() and broker.current is None):
                    time.sleep(0.005)
                took, state, gone = time.monotonic() - started, forgotten(), broker.current is None
                clearing.join(4 * self.BOUND)
                returned = not clearing.is_alive()
                release()
                clearing.join(10)
                self.assertEqual((state, gone, returned), (True, True, True))
                self.assertLess(took, self.BOUND)
                # Once the lock is free, the question's end is written before the next event.
                self.assertTrue(log.write(authz.effect_event("requested", ts=authgate.now(), event_id="f" * 32,
                                                             correlation_id="next"), durable=True))
                self.assertIn("denied", [event["event"] for event in log.read() if event["correlation_id"] == asked])


class StopOrderMarkerTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's M5: Stop's order is asserted, not bounded in time. Each safety action leaves a
    marker, and so does every record write (the effect log's ``write``, the approvals trail's ``_append``); every safety
    marker must come before the first record (its mutations X14, records written inside stop_now, and X18, the listen
    path's token cancelled after its records, passed the time-bounded tests)."""

    def _marking(self, marks: list[tuple[str, str]]):
        real_write, real_append = authgate.EffectLog.write, approvals.Broker._append

        def write(log: authgate.EffectLog, event: dict[str, object], *, durable: bool = False) -> bool:
            marks.append(("record", str(event.get("event"))))
            return real_write(log, event, durable=durable)

        def append(broker: Broker, line: dict[str, Any]) -> None:
            marks.append(("record", "trail"))
            real_append(broker, line)

        return (mock.patch.object(authgate.EffectLog, "write", write),
                mock.patch.object(approvals.Broker, "_append", append))

    @staticmethod
    def _marked(token: CancelToken, marks: list[tuple[str, str]]) -> None:
        real = token.cancel

        def cancel() -> None:
            marks.append(("safety", "token"))
            real()

        token.cancel = cancel  # type: ignore[method-assign]

    def _safety_first(self, marks: list[tuple[str, str]], safety: tuple[str, ...]) -> None:
        first = next((index for index, (kind, _what) in enumerate(marks) if kind == "record"), len(marks))
        for name in safety:
            self.assertIn(("safety", name), marks)
            self.assertLess(marks.index(("safety", name)), first, marks)
        self.assertLess(first, len(marks), "Stop's records were written too")

    def test_halt_marks_every_safety_action_before_any_record(self):
        from tests.test_revision import setup

        folder = _folder(self)
        _desk, _wid, actor = setup(effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE),
                                   approvals_log=folder / "approvals.jsonl")
        self.assertIn("Say approve", actor.accept("proofread that"))  # a question waits: Stop drops it
        marks: list[tuple[str, str]] = []
        self._marked(actor.cancel, marks)
        actor.desktop.release_modifiers = lambda: marks.append(("safety", "keys"))
        write, append = self._marking(marks)
        with write, append, mock.patch("voice_os.agentpipes.stop_all",
                                       side_effect=lambda _ctx: marks.append(("safety", "jobs")) or 0):
            actor.halt()
        self._safety_first(marks, ("token", "jobs", "keys"))

    def test_the_listen_path_s_stop_cancels_the_step_s_token_before_any_record(self):
        from tests.test_m1 import Desk
        from voice_os.engine import Engine
        from voice_os.session import Session

        folder = _folder(self)
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        engine = Engine(lambda _text: None, desktop=Desk(), session=Session.load(folder / "session.json"),
                        a11y=None, screen=object(), installer=object(), effects=log)
        runtime = engine._actions()
        token = CancelToken()
        runtime.cancel = token
        runtime.capabilities = {**runtime.capabilities, "note_it": _capability("note_it", 2, lambda _a, _c: "Noted.")}
        self.assertEqual(runtime.execute(_task("note_it", 2)), "Say approve to note it.")
        marks: list[tuple[str, str]] = []
        self._marked(token, marks)
        write, append = self._marking(marks)
        with write, append:
            self.assertEqual(engine.handle("stop", follow=True).say, "Stopped.")
        self._safety_first(marks, ("token",))


class StopFirstPartTests(unittest.TestCase):
    """Review round 3 (both re-checks at ``d24bb36``): the C2 re-check's R6, Stop's first part writes no file, not even
    the approvals trail, and the trail is never waited on; the auth re-check's R2-1, a dropped question's hook that
    raises skips none of halt's safety actions."""

    BOUND = 0.5  # seconds

    def test_r6_a_fifo_in_the_trail_s_place_never_holds_up_halt_s_safety_actions(self):
        from tests.test_revision import setup

        folder = _folder(self)
        trail = folder / "approvals.jsonl"
        _desk, _wid, actor = setup(effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE), approvals_log=trail)
        self.assertIn("Say approve", actor.accept("proofread that"))  # a question waits; its lines are in the trail
        trail.unlink()
        os.mkfifo(trail)  # put in the trail's place: a writer's plain open waits for a reader
        released: list[int] = []
        jobs: list[int] = []
        actor.desktop.release_modifiers = lambda: released.append(1)
        with mock.patch("voice_os.agentpipes.stop_all", side_effect=lambda _ctx: jobs.append(1) or 0):
            started = time.monotonic()
            halter, _halted = _in_thread(actor.halt)
            while time.monotonic() - started < self.BOUND and not (actor.cancel.cancelled and jobs and released):
                time.sleep(0.005)
            safe = {"token cancelled": actor.cancel.cancelled, "jobs stopped": bool(jobs), "keys let go": bool(released),
                    "nothing waits": actor.gateway.waiting() is None}
            halter.join(4 * self.BOUND)
            stuck = halter.is_alive()
            reader = os.open(trail, os.O_RDONLY | os.O_NONBLOCK)  # lets a writer stuck in its open go
            try:
                halter.join(10)
            finally:
                os.close(reader)
        self.assertEqual(safe, dict.fromkeys(safe, True))
        self.assertFalse(stuck, "halt waited on the FIFO in the trail's place")
        self.assertTrue(stat.S_ISFIFO(os.lstat(trail).st_mode))

    def test_r6_the_trail_is_written_only_into_a_regular_file_of_this_user_and_never_waited_on(self):
        folder = _folder(self)
        trail = folder / "approvals.jsonl"
        broker = Broker(trail=trail)

        def note() -> None:
            broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only")

        os.mkfifo(trail)
        writer, _done = _in_thread(note)
        writer.join(4 * self.BOUND)
        hung = writer.is_alive()
        reader = os.open(trail, os.O_RDONLY | os.O_NONBLOCK)  # lets a writer stuck in its open go
        try:
            writer.join(10)
        finally:
            os.close(reader)
        self.assertFalse(hung, "the trail's open waited on a FIFO")
        trail.unlink()
        elsewhere = folder / "elsewhere"
        elsewhere.write_text("")
        trail.symlink_to(elsewhere)
        note()
        self.assertEqual(elsewhere.read_text(), "")  # never through a link
        trail.unlink()
        trail.write_text("")
        trail.chmod(0o644)
        note()
        self.assertEqual(stat.S_IMODE(trail.stat().st_mode), 0o600)  # a wider mode is made 600
        self.assertEqual(json.loads(trail.read_text().splitlines()[-1])["event"], "blocked")

    def test_r2_1_a_dropped_question_s_hook_that_raises_skips_none_of_halt_s_safety_actions(self):
        from tests.test_revision import setup

        folder = _folder(self)
        trail = folder / "approvals.jsonl"
        _desk, _wid, actor = setup(effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE), approvals_log=trail)
        # Dictation is on and Voice OS is speaking when Stop comes.
        self.assertTrue(actor.writer.start().verified)
        actor.phase = "speaking"

        def broken() -> None:
            raise RuntimeError("a waiting question's own hook that raises")

        decision = actor.gateway.authorise(AuthorisationRequest(
            owner="forms", capability="fill_form", tier=2, tier_source="code", arguments={}, summary="fill the form",
            seconds=15.0, read_only=False, dry_run=False, on_drop=broken))
        self.assertIsNotNone(decision.request)
        released: list[int] = []
        jobs: list[int] = []
        actor.desktop.release_modifiers = lambda: released.append(1)
        with mock.patch("voice_os.agentpipes.stop_all", side_effect=lambda _ctx: jobs.append(1) or 0):
            actor.halt()  # GATE-1's residual: the broker contains the hook, so halt neither raises nor skips a reset
        self.assertEqual((actor.cancel.cancelled, jobs, released, actor.gateway.waiting()), (True, [1], [1], None))
        self.assertEqual((actor.writer.drafting, actor.field.drafting, actor.page.drafting, actor.phase),
                         (False, False, False, "idle"))
        # Stop's second part ran in halt: the question's end is written, and the hook's failure is on the trail
        # (its class name only).
        self.assertEqual([event["reason"] for event in actor.gateway.effects.events
                          if event["correlation_id"] == decision.decision_id and event["event"] == "denied"],
                         ["dropped"])
        lines = [json.loads(line) for line in trail.read_text().splitlines()]
        failed = [line for line in lines if line["event"] == "drop_hook_failed"]
        self.assertEqual([(line["request"], line["error"]) for line in failed],
                         [(decision.request.request_id, "RuntimeError")])
        self.assertNotIn("hook that raises", trail.read_text())
        # Nothing typed after it: a later utterance is a command again, not dictation.
        self.assertFalse(actor.writer.drafting)

    def test_r2_1_a_raising_hook_is_contained_by_the_broker_on_every_drop(self):
        broker = Broker()

        def broken() -> None:
            raise ValueError("hook")

        first = broker.ask("actor", capability="lease", arguments={}, tier=2, summary="q", seconds=30.0,
                           on_drop=broken)
        second = broker.ask("actor", capability="lease", arguments={}, tier=2, summary="q", seconds=30.0,
                            on_drop=broken)  # supersedes the first: its hook raises, the new question still waits
        self.assertEqual((first.state, broker.current), ("superseded", second))
        self.assertTrue(broker.cancel("stopped"))
        self.assertEqual((second.state, broker.current), ("stopped", None))
        self.assertEqual([line["event"] for line in broker.history if line["event"] == "drop_hook_failed"],
                         ["drop_hook_failed", "drop_hook_failed"])

    def test_l_a_a_short_write_ends_its_half_line_and_the_next_line_is_whole(self):
        # The C2 re-check's L-a (round 3): the trail took one os.write and ignored its count, so the next line was glued
        # to the half one. GATE-2 fix round 1 (the C2 review's L3): a short write is no longer finished by more writes
        # (another writer's line could land between them); it ends its half line and raises, as the effect log's
        # does, and the line is passed over.
        trail = _folder(self) / "approvals.jsonl"
        broker = Broker(trail=trail)
        real = os.write
        calls: list[int] = []

        def short(fd: int, data: bytes) -> int:
            calls.append(len(data))
            return real(fd, bytes(data[:7]))  # at most 7 bytes a call

        with mock.patch("voice_os.approvals.os.write", side_effect=short):
            broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only")
        broker.note("previewed", owner="forms", capability="fill_form", tier=2, reason="dry_run")
        self.assertEqual(len(calls), 2)  # the one write, then the end of its half line
        lines = trail.read_text().splitlines()
        with self.assertRaises(ValueError):
            json.loads(lines[0])
        self.assertEqual([json.loads(line)["event"] for line in lines[1:]], ["previewed"])

    def test_l_a_a_write_that_fails_part_way_ends_its_half_line_and_never_raises(self):
        trail = _folder(self) / "approvals.jsonl"
        broker = Broker(trail=trail)
        broker.note("blocked", owner="forms", capability="fill_form", tier=2, reason="read_only")
        real = os.write
        state = {"calls": 0}

        def full(fd: int, data: bytes) -> int:
            state["calls"] += 1
            if state["calls"] == 1:
                return real(fd, bytes(data[:10]))  # part of the line, then the disk is full
            raise OSError(28, "No space left on device")

        with mock.patch("voice_os.approvals.os.write", side_effect=full):
            broker.note("previewed", owner="forms", capability="fill_form", tier=2, reason="dry_run")  # never raises
        self.assertEqual(broker.history[-1]["event"], "previewed")
        broker.note("revoked", owner="forms", capability="fill_form", tier=0)
        lines = trail.read_text().splitlines()
        # The torn line stands alone: the line after it is whole and starts a line of its own.
        self.assertEqual(json.loads(lines[0])["event"], "blocked")
        self.assertEqual(json.loads(lines[-1])["event"], "revoked")
        self.assertEqual(len(lines), 3)
        with self.assertRaises(ValueError):
            json.loads(lines[1])


# A Voice OS-like process whose last end is kept back while another process holds the log's lock, then which ends
# (normally, or closing its log first) once the lock is free again (the C2 re-check's R3).
KEEPER = """
import sys, time, uuid
from pathlib import Path
from voice_os import authgate, authz
path = Path(sys.argv[1])
folder = path.parent
log = authgate.EffectLog(path)


def event(name):
    return authz.effect_event(name, ts=authgate.now(), event_id=uuid.uuid4().hex, correlation_id="run1", attempt=1,
                              capability="open_app", tier=1)


def wait_for(name):
    while not (folder / name).exists():
        time.sleep(0.01)


assert log.write(event("attempted"), durable=True)
(folder / "attempted").write_text("1")
wait_for("held")
assert not log.write(event("completed"))
(folder / "kept").write_text("1")
wait_for("free")
if sys.argv[2] == "close":
    log.close()
"""


class KeptAndCarriedTests(unittest.TestCase):
    """Review round 3: the C2 re-check's R3 (kept events written at close and at exit), R1 (a rotation that carries an
    open attempt syncs the new file), R2 (events dropped past KEPT are counted on the next written event) and R4 (a
    recovery that could not get the locks is tried again)."""

    def _wait_for(self, marker: Path) -> None:
        for _ in range(1200):
            if marker.exists():
                return
            time.sleep(0.025)
        self.fail(f"{marker.name} never came")

    def _event(self, number: int, name: str = "requested") -> dict[str, object]:
        return authz.effect_event(name, ts=authgate.now(), event_id=f"{number:032d}", correlation_id=f"c{number}")

    def test_r3_events_kept_back_are_written_when_the_log_closes_or_its_process_ends(self):
        for how in ("exit", "close"):
            with self.subTest(how=how):
                folder = _folder(self)
                path = folder / authgate.EFFECTS_FILE
                child = subprocess.Popen([sys.executable, "-c", KEEPER, str(path), how],
                                         env={**os.environ, "PYTHONPATH": str(SRC.parent)})
                self.addCleanup(lambda child=child: (child.poll() is None and child.kill(), child.wait(10)))
                self._wait_for(folder / "attempted")
                release = _hold_the_lock(self, folder)  # it says "held" once it holds the lock
                self._wait_for(folder / "kept")
                release()
                (folder / "free").write_text("1")
                self.assertEqual(child.wait(60), 0)
                self.assertEqual(authz.outcomes(authgate.EffectLog(path).read())[0]["run1"], "completed")

    def test_r1_a_rotation_that_carries_an_open_attempt_syncs_the_new_file(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        synced: list[str] = []

        def record(descriptor: int) -> None:
            synced.append(os.readlink(f"/proc/self/fd/{descriptor}"))
            os.fsync(descriptor)

        log = authgate.EffectLog(path, limit=2_500, sync=record)
        self.assertTrue(log.write(authz.effect_event("attempted", ts=authgate.now(), event_id="a" * 32,
                                                     correlation_id="long", capability="run_tests", tier=2,
                                                     attempt=1), durable=True))
        synced.clear()
        for number in range(40):
            self.assertTrue(log.write(self._event(number)))  # never durable themselves
        self.assertTrue(path.with_name("effects.jsonl.1").exists())
        self.assertIn(str(path), synced, "the file a rotation carried the open attempt into was never synced")
        self.assertIn("long", [event["correlation_id"] for event in log.read() if event["event"] == "attempted"])

    def test_r2_events_dropped_past_the_bound_are_counted_on_the_next_written_event(self):
        folder = _folder(self)
        with mock.patch.object(authgate, "KEPT", 5), mock.patch.object(authgate, "LOCK_WAIT", 0.02):
            log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
            self.assertTrue(log.write(self._event(0)))
            release = _hold_the_lock(self, folder)
            written = [log.write(self._event(number)) for number in range(1, 9)]  # 8 kept back: room for 5
            release()
            self.assertTrue(log.write(self._event(9), durable=True))
        self.assertEqual(written, [False] * 8)
        events = log.read()
        self.assertEqual([event["event_id"] for event in events],
                         [f"{number:032d}" for number in (0, 4, 5, 6, 7, 8, 9)])
        self.assertEqual([event.get("lost", 0) for event in events], [0, 3, 0, 0, 0, 0, 0])
        self.assertTrue(log.healthy)

    def test_r4_a_start_whose_recovery_could_not_get_the_lock_recovers_at_its_next_decision(self):
        folder = _folder(self)
        path = folder / authgate.EFFECTS_FILE
        dead = authgate.EffectLog(path)
        self.assertTrue(dead.write(authz.effect_event("attempted", ts=authgate.now(), event_id="d" * 32,
                                                      correlation_id="gone", capability="open_app", tier=1,
                                                      attempt=1), durable=True))
        dead.close()
        release = _hold_the_lock(self, folder)
        gateway = _gateway(effects=authgate.EffectLog(path))  # its start's recovery cannot get the lock
        self.assertEqual(authz.outcomes(authgate.EffectLog(path).read())[0]["gone"], "attempted")
        release()
        gateway.authorise(_request())  # the next decision tries again
        self.assertEqual(authz.outcomes(authgate.EffectLog(path).read())[0]["gone"], "unknown")


class GuardTests(unittest.TestCase):
    """M3 (auth review): the effect guard (RFC-01 §4.6) asks whether the grant is still live, holds no kind the grant
    does not declare, keeps nothing in a copied context after its block, and a refusal part way is never said as
    "not run"."""

    def test_the_exemptions_are_pinned_by_literal_and_the_guard_enforces(self):
        # GATE-3, A8: procctl.send_signal is a primitive now (stop_app, restart_app, force_stop_app act under their
        # grant), and Stop's own entries reach no primitive (authgate.INTERNAL); only Stop's key release stays exempt.
        self.assertEqual(authgate.EXEMPT, frozenset({"desktop.Desktop.release_modifiers"}))
        self.assertEqual((authgate.MODE, authgate.LIMIT), ("enforce", "enforce"))  # A9; the tests raise the limit

    def test_off_mode_checks_nothing(self):
        told: list[dict[str, str]] = []
        with mock.patch.object(authgate, "LIMIT", "off"), mock.patch.object(authgate, "observer", told.append):
            authgate.require("keys", "desktop.Desktop.key")
        self.assertEqual(told, [])

    def test_enforce_mode_needs_a_live_grant_holding_that_kind(self):
        gateway = _gateway()
        grant = gateway.authorise(_request(effects=frozenset({"spawn"}))).grant
        with mock.patch.object(authgate, "MODE", "enforce"):
            with self.assertRaises(authgate.Unauthorised):
                authgate.require("spawn", "commands.run_command")
            authgate.require("keys", "desktop.Desktop.release_modifiers")
            with gateway.executing(grant):
                authgate.require("spawn", "commands.run_command")
                with self.assertRaises(authgate.Unauthorised):
                    authgate.require("keys", "desktop.Desktop.key")

    def test_after_a_revoke_inside_the_block_the_next_effect_is_refused_part_way_and_after_stop_as_stop(self):
        # GATE-3 step 2 (A9's preparation): a grant Stop ended refuses the next effect as Stop (Stopped: "Stopped.",
        # recorded cancelled), never as a permission that ended part way; BC-12's part way stays for a revocation.
        for name, end, refused, part_way, last in (
                ("stop", lambda gateway: gateway.stop(), authgate.Stopped, False, ("cancelled", "stopped")),
                ("revoke", lambda gateway: gateway.revoke(capability="open_app"), authgate.Unauthorised, True,
                 ("failed", "interrupted"))):
            with self.subTest(end=name):
                gateway = _gateway()
                grant = gateway.authorise(_request()).grant
                with mock.patch.object(authgate, "MODE", "enforce"), self.assertRaises(authgate.Refused) as raised:
                    with gateway.executing(grant):
                        authgate.require("spawn", "commands.run_command")
                        end(gateway)
                        self.assertIsNone(authgate.current())
                        authgate.require("spawn", "commands.run_command")
                self.assertIs(type(raised.exception), refused)
                self.assertIs(raised.exception.part_way, part_way)
                self.assertEqual((_events(gateway)[-1]["event"], _events(gateway)[-1]["reason"]), last)

    def test_a_context_copied_inside_the_block_holds_nothing_after_it(self):
        import contextvars

        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        with gateway.executing(grant):
            copied = contextvars.copy_context()
            self.assertIsNotNone(copied.run(authgate.current))
        self.assertIsNone(copied.run(authgate.current))
        with mock.patch.object(authgate, "MODE", "enforce"), self.assertRaises(authgate.Unauthorised):
            copied.run(authgate.require, "spawn", "commands.run_command")

    def test_a_scope_wider_than_the_grant_declares_is_refused_and_spends_nothing(self):
        gateway = _gateway()
        grant = gateway.authorise(_request(effects=frozenset({"spawn"}))).grant
        with self.assertRaises(authgate.Unauthorised), gateway.executing(grant, frozenset(authz.EFFECT_KINDS)):
            self.fail("ran with a wider scope")
        self.assertEqual(_events(gateway)[-1]["reason"], "scope")
        with gateway.executing(grant, frozenset({"spawn"})):
            self.assertEqual(authgate.current(), (grant, frozenset({"spawn"})))

    def test_observe_mode_tells_the_observer_of_an_effect_without_a_live_grant_and_goes_on(self):
        gateway = _gateway()
        grant = gateway.authorise(_request(effects=frozenset({"spawn"}))).grant
        told: list[dict[str, str]] = []
        with mock.patch.object(authgate, "LIMIT", "observe"), mock.patch.object(authgate, "observer", told.append):
            authgate.require("keys", "desktop.Desktop.key")
            with gateway.executing(grant):
                authgate.require("spawn", "commands.run_command")
                gateway.stop()
                authgate.require("spawn", "commands.run_command")
        self.assertEqual([{key: record[key] for key in ("event", "where", "kind", "owner", "decision")} for record in told],
                         [{"event": "unauthorised_effect", "where": "desktop.Desktop.key", "kind": "keys", "owner": "",
                           "decision": "no_grant"},
                          {"event": "unauthorised_effect", "where": "commands.run_command", "kind": "spawn",
                           "owner": "runtime", "decision": "not_live"}])
        # Ahmad's D1: each observation names the site, the capability, its declared effects, the authorisation
        # context, the target, the decision, the operation, the correlation id and the time; no argument's value.
        self.assertEqual(set(told[1]), {"event", "ts", "where", "kind", "decision", "mode", "owner", "capability",
                                        "effects", "grant_id", "correlation_id", "approval", "verdict", "target"})
        self.assertEqual((told[1]["grant_id"], told[1]["correlation_id"]), (grant.grant_id, grant.decision_id))

    def test_a_refusal_part_way_through_a_run_is_not_said_as_not_run(self):
        from tests.test_m1 import Desk
        from voice_os.contracts import Outcome, classify
        from voice_os.runtime import Runtime

        partial: list[str] = []

        def run(_arguments, _ctx):
            partial.append("half the effect")
            raise authgate.Unauthorised("desktop.Desktop.key: keys without a live grant")

        capability = _capability("note_it", 1, run)
        runtime = Runtime(Desk(), CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        said = runtime.execute(_task("note_it", 1))
        self.assertEqual((partial, said), (["half the effect"], authgate.PART_WAY))
        self.assertNotIn("did not run", said)
        record = runtime.audit.records[-1]
        self.assertEqual(record["evidence"], "permission ended part way")
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertEqual((_events(runtime.gateway)[-1]["event"], _events(runtime.gateway)[-1]["reason"]),
                         ("failed", "interrupted"))


class LowFindingTests(unittest.TestCase):
    """The auth review's low findings L1–L8 and I2, each as it should be."""

    def test_l1_a_revoked_or_stopped_grant_is_recorded_as_such_not_as_forged(self):
        gateway = _gateway()
        stopped = gateway.authorise(_request(capability="read_page", tier=0, effects=frozenset())).grant
        revoked = gateway.authorise(_request()).grant
        gateway.revoke(capability="open_app")
        with self.assertRaises(authgate.Unauthorised), gateway.executing(revoked):
            pass
        gateway.stop()
        with self.assertRaises(authgate.Stopped), gateway.executing(stopped):
            pass
        self.assertEqual([event["reason"] for event in _events(gateway, "denied")], ["revoked", "stopped"])

    def test_l2_unused_and_expired_grants_are_released_with_an_end(self):
        now = [0.0]
        gateway = _gateway(clock=lambda: now[0])
        for _ in range(50):
            gateway.authorise(_request())
        now[0] = 10_000.0
        gateway.authorise(_request(capability="read_page", tier=0, effects=frozenset()))
        self.assertEqual(len(gateway._live), 1)
        self.assertEqual(len([event for event in _events(gateway, "denied") if event["reason"] == "expired"]), 50)
        released = gateway.authorise(_request()).grant
        gateway.release(released, "changed")
        self.assertNotIn(released.grant_id, gateway._live)
        self.assertEqual((_events(gateway)[-1]["event"], _events(gateway)[-1]["reason"]), ("denied", "changed"))
        found, _conflicts = authz.outcomes(_events(gateway))
        self.assertEqual(found[released.decision_id], "not_attempted")

    def test_l2_a_runtime_step_that_returns_before_acting_releases_its_grant(self):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        capability = _capability("show_it", 1, lambda _a, _c: "Shown.")
        object.__setattr__(capability, "target_kind", "window")
        object.__setattr__(capability, "locate", lambda _a, _c: "There is no such window.")
        runtime = Runtime(Desk(), CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        self.assertEqual(runtime.execute(_task("show_it", 1)), "There is no such window.")
        self.assertEqual(runtime.gateway._live, {})
        self.assertEqual((_events(runtime.gateway)[-1]["event"], _events(runtime.gateway)[-1]["reason"]),
                         ("denied", "released"))

    def test_l3_a_step_refused_at_the_effect_is_classed_blocked(self):
        from tests.test_m1 import Desk
        from voice_os.contracts import Outcome, classify
        from voice_os.runtime import Runtime

        ran: list[str] = []
        capability = _capability("note_it", 1, lambda _a, _c: ran.append("ran") or "Noted.")
        runtime = Runtime(Desk(), CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        runtime.gateway.effects.path = _folder(self) / authgate.EFFECTS_FILE

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        runtime.gateway.effects._sync = broken
        self.assertEqual(runtime.execute(_task("note_it", 1)), authgate.UNRECORDED)
        self.assertEqual(ran, [])
        self.assertIs(classify(runtime.audit.records[-1]), Outcome.BLOCKED)
        self.assertIs(classify({"approval": "spoken", "evidence": "no live grant", "verified": False}),
                      Outcome.BLOCKED)

    def test_l4_authorise_blocks_a_malformed_request_as_an_error(self):
        gateway = _gateway()
        decision = gateway.authorise(_request(effects=None))
        self.assertEqual((decision.verdict, decision.reason, decision.grant), (Verdict.BLOCK, "error", None))

    def test_l5_confirm_checks_the_tier_and_the_capability_it_is_given(self):
        gateway = _gateway()
        decision = gateway.authorise(_request(capability="send_message", tier=3))
        self.assertEqual(gateway.confirm(decision, "approve submit", {"app": "firefox"}, None, "send_message"),
                         authz.Refusal(approvals.CHANGED))
        decision = gateway.authorise(_request(capability="save_file", tier=2))
        with self.assertRaises(TypeError):
            gateway.confirm(decision, "approve", {"app": "firefox"}, 2)  # type: ignore[call-arg]
        self.assertEqual(gateway.confirm(decision, "approve", {"app": "firefox"}, 2, "open_app"),
                         authz.Refusal(approvals.CHANGED))

    def test_l6_a_code_tier_the_registry_raised_is_confirmed_at_the_raised_tier(self):
        gateway = authgate.Gateway(Broker(), registry_tier=lambda name: 3 if name == "fill_form" else None)
        decision = gateway.authorise(_request(owner="forms", capability="fill_form", tier_source="code", tier=2))
        self.assertEqual((decision.verdict, decision.tier), (Verdict.ASK_NAMED, 3))
        grant = gateway.confirm(decision, "approve submit", {"app": "firefox"}, authz.owner_tier("forms", "fill_form"),
                                "fill_form")
        self.assertIsInstance(grant, Grant)
        self.assertEqual(grant.tier, 3)

    def test_l7_a_deferred_decision_is_asked_once_and_never_after_stop(self):
        broker = Broker()
        lease_question = broker.ask("actor", capability="lease", arguments={}, tier=2, summary="fix", seconds=30.0)
        broker.grant(lease_question, "approve", "lease", {}, 2)
        broker.open_lease(lease_question, project="voice-os", capabilities=approvals.LEASABLE, uses=3, seconds=60.0)
        gateway = authgate.Gateway(broker, registry_tier=lambda name: TIERS.get(name))
        deferred = gateway.authorise(_request(capability="run_tests", tier=2, ask_now=False))
        one = gateway.ask(deferred, arguments={"x": "1"}, summary="t", project="voice-os")
        two = gateway.ask(deferred, arguments={"x": "2"}, summary="t", project="voice-os")
        self.assertIsInstance(one.grant, Grant)
        self.assertEqual((two.verdict, two.reason, two.grant), (Verdict.BLOCK, "used", None))
        self.assertEqual(broker.lease.uses, 2)
        gateway = _gateway()
        deferred = gateway.authorise(_request(capability="save_file", tier=2, ask_now=False))
        gateway.stop()
        late = gateway.ask(deferred, arguments={"spec_digest": "x"}, summary="Save.")
        self.assertEqual((late.verdict, late.reason, late.request), (Verdict.BLOCK, "stopped", None))
        self.assertIsNone(gateway.broker.current)

    def test_l8_the_holder_cannot_lengthen_its_grant_and_verified_takes_only_a_run(self):
        import math

        now = [0.0]
        gateway = _gateway(clock=lambda: now[0])
        grant = gateway.authorise(_request(lifetime=1.0)).grant
        now[0] = 1_000.0
        object.__setattr__(grant, "expires_at", math.inf)
        with self.assertRaises(authgate.Unauthorised), gateway.executing(grant):
            pass
        self.assertEqual(_events(gateway, "denied")[-1]["reason"], "expired")
        gateway = _gateway()
        real = gateway.authorise(_request()).grant
        with gateway.executing(real):
            pass
        forged = Grant("f" * 16, "runtime", Scope("open_app", "x"), 1, "auto", math.inf, decision_id=real.decision_id)
        gateway.verified(forged, ok=True, level="effect")
        gateway.verified(dataclasses.replace(real), ok=True, level="effect")
        self.assertEqual(authz.outcomes(_events(gateway))[0][real.decision_id], "completed")
        gateway.verified(real, ok=True, level="effect")
        gateway.verified(real, ok=False, level="effect")
        self.assertEqual(authz.outcomes(_events(gateway)), ({real.decision_id: "verified"}, {}))

    def test_i2_revoking_a_waiting_question_ends_it_once(self):
        gateway = _gateway()
        dropped: list[str] = []
        decision = gateway.authorise(_request(capability="save_file", tier=2, on_drop=lambda: dropped.append("x")))
        gateway.revoke(capability="save_file")
        denied = [(event["reason"], event["correlation_id"]) for event in _events(gateway, "denied")]
        self.assertEqual(denied, [("revoked", decision.decision_id)])
        self.assertEqual(dropped, ["x"])


class AuthRecheckTests(unittest.TestCase):
    """The auth re-check at ``51d79ae``: L6 (pinned), N1, N2 and N4."""

    def test_l6_no_owner_action_is_registered_above_its_table_tier(self):
        # An owner confirms with its table tier's words ("approve" for tier 2) and speaks that tier's prompt, so a
        # registered tier above the table's would raise its question to words the owner never passes: the question
        # would wait unanswerable (latent: today only submit_form is registered, at 3, its table tier).
        from voice_os.installcap import browser_capabilities

        registered = browser_capabilities()
        above = {f"{owner}:{action}": (registered[action].tier, tier)
                 for (owner, action), tier in authz.OWNER_TIERS.items()
                 if action in registered and registered[action].tier > tier}
        self.assertEqual(above, {}, "(registered, table): register it at its table tier or below, or change the table")
        self.assertIn("submit_form", registered)  # the pin holds a pair today

    def test_n1_a_stop_between_the_writer_s_decision_and_its_question_is_said_as_stop(self):
        from tests.test_revision import setup

        desk, wid, actor = setup()
        original = desk.body[wid]

        def rewrite_then_stop(text: str) -> tuple[str, str]:
            actor.gateway.stop()  # the Stop button while a model rewrites the draft
            return text.upper(), ""

        result = actor.writer.propose_revision(rewrite=rewrite_then_stop)
        self.assertEqual((result.said, result.evidence), ("Stopped.", "cancelled"))
        self.assertIsNone(actor.gateway.waiting())
        self.assertIsNone(actor.writer.ticket)
        self.assertEqual(desk.body[wid], original)

    def test_n2_a_stopped_check_that_raises_is_a_stop_and_ends_its_attempt(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant

        def broken() -> bool:
            raise RuntimeError("the check could not answer")

        ran: list[str] = []
        with self.assertRaises(authgate.Stopped), gateway.executing(grant, stopped=broken):
            ran.append("ran")
        self.assertEqual(ran, [])
        end = _events(gateway)[-1]
        self.assertEqual((end["event"], end["reason"], end["execution"]), ("cancelled", "stopped", "not_started"))
        self.assertEqual(authz.unfinished(_events(gateway)), [])

    def test_n4_a_step_s_own_time_limit_while_its_attempted_is_synced_is_recorded_as_timed_out(self):
        from tests.test_m1 import Desk
        from voice_os.runtime import Runtime

        ran: list[str] = []
        capability = dataclasses.replace(_capability("note_it", 1, lambda _a, _c: ran.append("ran") or "Noted."),
                                         timeout_s=0.3)
        runtime = Runtime(Desk(), CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        runtime.gateway.effects.path = _folder(self) / authgate.EFFECTS_FILE
        runtime.gateway.effects._sync = lambda _fd: time.sleep(0.5)  # past the step's limit, within its grace
        self.assertEqual(runtime.execute(_task("note_it", 1)), "That timed out.")
        self.assertEqual(ran, [])
        ends = [(event["reason"], event["execution"]) for event in runtime.gateway.effects.events
                if event["event"] == "cancelled"]
        self.assertEqual(ends, [("timed_out", "not_started")])


class FormsTests(unittest.TestCase):
    """A4: a form's fill and submit are decided, asked, confirmed and run through the gateway, with their events; the
    words in read-only and dry-run mode are today's (BC-3 holds already: read-only refuses before the ask)."""

    def _session(self, **mode: bool):
        from tests.test_form_fill_target import _session

        session, current, writes, audit = _session()
        session.read_only, session.dry_run = mode.get("read_only", False), mode.get("dry_run", False)
        return session, current, writes, audit

    def _names(self, session) -> list[str]:
        return [str(event["event"]) for event in session.gateway.effects.events]

    def test_a_fill_runs_under_its_spoken_grant_and_records_each_step(self):
        from tests.test_form_fill_target import FILL

        session, current, writes, _audit = self._session()
        held = []
        field = current[0].fields[0]
        setter = field.set_text
        field.set_text = lambda text: held.append(authgate.current()) or setter(text)
        self.assertIn("approve", session.handle(FILL).lower())
        self.assertIs(session.fill_ticket, session.gateway.current)
        self.assertEqual(session.approve_fill(), "Filled First name. I did not submit.")
        self.assertEqual(writes, [("previewed", "First name", "Ada")])
        self.assertEqual(held[0][0].scope.capability, "fill_form")
        self.assertEqual(held[0][1], frozenset({"type"}))
        self.assertEqual(self._names(session), ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual({event["owner"] for event in session.gateway.effects.events}, {"forms"})
        self.assertEqual(session.gateway.effects.events[0]["effects"], ["type"])

    def test_restricted_modes_keep_their_words_ask_nothing_and_are_recorded(self):
        from tests.test_form_fill_target import FILL

        for mode, said, trail in (({"read_only": True}, "Read only mode will not fill the form.", "blocked"),
                                  ({"dry_run": True}, "The form would not change.", "previewed")):
            with self.subTest(mode=mode):
                session, _current, writes, _audit = self._session(**mode)
                self.assertIn(said, session.handle(FILL))
                self.assertEqual((session.fill_ticket, session.gateway.current, writes), (None, None, []))
                self.assertEqual(session.approvals.history[-1]["event"], trail)
                self.assertEqual(self._names(session), ["requested", "denied"])

    def test_a_submit_presses_under_its_grant_and_restricted_modes_keep_their_words(self):
        for mode, said, trail in (({"read_only": True}, "Read only mode will not submit the form.", "blocked"),
                                  ({"dry_run": True}, "The form would not be submitted.", "previewed")):
            with self.subTest(mode=mode):
                session, _current, _writes, _audit = self._session(**mode)
                self.assertEqual(session.handle("submit"), said)
                self.assertEqual((session.submit_ticket, session.gateway.current), (None, None))
                self.assertEqual(session.approvals.history[-1]["event"], trail)
        session, current, _writes, _audit = self._session()
        held = []
        current[0].buttons[0].press = lambda: held.append(authgate.current()) or True
        self.assertEqual(session.handle("submit"), "Say approve submit to submit the form. I have not submitted it.")
        session.confirm_submit()
        self.assertEqual(held[0][0].scope.capability, "submit_form")
        self.assertEqual(held[0][0].tier, 3)
        self.assertEqual(self._names(session)[:4], ["requested", "authorized", "attempted", "completed"])
        self.assertIn(self._names(session)[4], {"verified", "verification_failed"})

    def test_a_form_that_changed_after_the_approval_is_not_attempted(self):
        from dataclasses import replace

        from tests.test_form_fill_target import FILL, _replacement

        session, current, writes, _audit = self._session()
        session.handle(FILL)
        current[0] = replace(current[0], fields=_replacement(writes, Email=("text", False, "")))
        self.assertIn("changed", session.approve_fill())
        self.assertEqual(writes, [])
        self.assertEqual(self._names(session), ["requested", "authorized", "denied"])
        self.assertEqual(session.gateway.effects.events[-1]["reason"], "changed")
        self.assertEqual(list(authz.outcomes(session.gateway.effects.events)[0].values()), ["not_attempted"])

    def test_a_fill_whose_attempt_cannot_be_recorded_changes_nothing(self):
        from tests.test_form_fill_target import FILL

        session, _current, writes, _audit = self._session()
        session.handle(FILL)
        session.gateway.effects.path = _folder(self) / authgate.EFFECTS_FILE

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        session.gateway.effects._sync = broken
        self.assertEqual(session.approve_fill(), authgate.UNRECORDED)
        self.assertEqual(writes, [])


class WriterTests(unittest.TestCase):
    """A5: the draft revision is decided before Mousepad is touched, asked, confirmed and run through the gateway."""

    def test_a_revision_replaces_the_draft_under_its_spoken_grant(self):
        from tests.test_revision import setup

        desk, wid, actor = setup()
        held = []
        paste = desk.paste_text
        desk.paste_text = lambda text, *a, **k: held.append(authgate.current()) or paste(text, *a, **k)
        self.assertIn("approve", actor.accept("proofread that").lower())
        self.assertIn("Replaced", actor.accept("approve"))
        self.assertEqual(desk.body[wid], "Hello NASA. I work here")
        self.assertEqual(held[-1][0].scope.capability, "replace_text")
        writer = [event for event in actor.gateway.effects.events if event["owner"] == "writer"]
        self.assertEqual([event["event"] for event in writer],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual(len({event["correlation_id"] for event in writer}), 1)
        self.assertNotIn("NASA", json.dumps(list(actor.gateway.effects.events)))

    def test_restricted_modes_keep_their_words_and_touch_nothing(self):
        from tests.test_revision import setup

        for mode, trail in (({"read_only": True}, "blocked"), ({"dry_run": True}, "previewed")):
            with self.subTest(mode=mode):
                desk, wid, actor = setup(**mode)
                before = (desk.body[wid], list(desk.keys))
                result = actor.writer.propose_revision()
                self.assertEqual(result.said, "Revision preview is disabled in dry-run or read-only mode.")
                self.assertEqual((desk.body[wid], desk.keys), before)
                self.assertIsNone(actor.gateway.current)
                self.assertEqual(actor.approvals.history[-1]["event"], trail)

    def test_a_revision_whose_attempt_cannot_be_recorded_leaves_the_draft(self):
        from tests.test_revision import setup

        desk, wid, actor = setup()
        original = desk.body[wid]
        actor.accept("proofread that")
        actor.gateway.effects.path = _folder(self) / authgate.EFFECTS_FILE

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        actor.gateway.effects._sync = broken
        self.assertEqual(actor.writer.approve_revision().said, authgate.UNRECORDED)
        self.assertEqual(desk.body[wid], original)


def _capability(name: str, tier: int, run, *, effects: frozenset[str] = frozenset({"file_write"}),
                rollback: str = "") -> Capability:
    return Capability(name, tier, 2.0, 0, False, frozenset(), run, lambda _a, _c, said: (bool(said), "seen"),
                      verify_level="effect", method="read", target_kind="none", expects="It is done.",
                      effects=effects, category="filesystem", rollback=rollback,
                      reversible="yes" if rollback or not effects else "no")


def _task(name: str, tier: int):
    from voice_os.task import Step, Task

    return Task(name, name.replace("_", " "), tier, [Step(id=name, capability=name, arguments={}, expects="done",
                                                          timeout_s=2, retry_limit=0, idempotent=False,
                                                          recovery="Stop.", on_cancel="Stop.")])


def _names_broker(annotation: ast.AST | None) -> bool:
    return annotation is not None and "Broker" in ast.unparse(annotation).replace("|", " ").split()


def _is_broker_made(value: ast.AST | None) -> bool:
    return isinstance(value, ast.Call) and (
        (isinstance(value.func, ast.Name) and value.func.id == "Broker")
        or (isinstance(value.func, ast.Attribute) and value.func.attr == "Broker"))


def direct_broker_calls(module: str, tree: ast.Module) -> Counter[str]:
    """T1's count of the calls that change a broker directly, keyed "module:Class.function:method": through a receiver
    named approvals or broker (C0's rule), the class itself (``Broker.grant(…)``), a name bound to ``Broker(...)`` or
    annotated ``Broker`` in the same function, or an attribute that is ever set to ``Broker(...)`` or annotated
    ``Broker`` in the module (the auth review's M2)."""
    attributes: set[str] = set()
    names: dict[str, set[str]] = {}
    nodes = list(_scoped_nodes(tree))
    for scope, node in nodes:
        local = names.setdefault(scope, set())
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inner = ".".join(part for part in (scope if scope != "<module>" else "", node.name) if part)
            for argument in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                if _names_broker(argument.annotation):
                    names.setdefault(inner, set()).add(argument.arg)
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign) and _is_broker_made(node.value):
            targets = list(node.targets)
        elif isinstance(node, ast.AnnAssign) and (_is_broker_made(node.value) or _names_broker(node.annotation)):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Name):
                local.add(target.id)
            elif isinstance(target, ast.Attribute):
                attributes.add(target.attr)
    found: Counter[str] = Counter()
    for scope, node in nodes:
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in BROKER_CHANGES):
            continue
        receiver = node.func.value
        direct = (_is("broker", BROKER, receiver, module, scope) if module in _KNOWN else
                  isinstance(receiver, (ast.Name, ast.Attribute)) and (
                      getattr(receiver, "id", "") in BROKER or getattr(receiver, "attr", "") in BROKER))
        direct = direct or (isinstance(receiver, ast.Name) and (receiver.id == "Broker" or receiver.id in names.get(
            scope, set()))) or (isinstance(receiver, ast.Attribute) and (receiver.attr == "Broker"
                                                                       or receiver.attr in attributes))
        if direct:
            found[":".join(part for part in (module, scope if scope != "<module>" else "", node.func.attr)
                           if part)] += 1
    return found


def _scoped_nodes(tree: ast.AST, scope: tuple[str, ...] = ()):
    for child in ast.iter_child_nodes(tree):
        yield ".".join(scope) or "<module>", child
        named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        yield from _scoped_nodes(child, scope + (child.name,) if named else scope)


# The gateway's own private names (the auth review's M2): nothing outside authgate.py reads, calls or imports them.
# The seven the review names, the ones added since, and every other private name of the module (so a new one is
# covered as it lands). A name another module also defines for itself (``_asked``, ``_live`` …) is a finding only on
# something that is a gateway: an attribute or name called ``gateway`` or ``Gateway``, or one bound to ``Gateway(...)``
# or annotated ``Gateway``; one only the gateway defines is a finding anywhere.
GATEWAY_PRIVATE = frozenset({"_issue", "_spend", "_live", "_asked", "_revoked", "_done", "_CURRENT", "_stops",
                             "_stopped_grants", "_spent", "_settle", "_grant_write", "_undo_ended", "_decide", "_ask",
                             "_is_revoked", "_Live", "_safe"})


def gateway_private_names() -> tuple[frozenset[str], frozenset[str]]:
    """(the gateway's private names, those of them no other module defines for itself)."""
    tree = ast.parse((SRC / "authgate.py").read_text(encoding="utf-8"))
    own = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    own |= {target.attr for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign))
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
            if isinstance(target, ast.Attribute)}
    own |= {target.id for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
            if isinstance(target, ast.Name)}
    defined_elsewhere: set[str] = set()
    for module, other in _MODULES:
        if module == "authgate":
            continue
        for node in ast.walk(other):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                defined_elsewhere.add(node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    defined_elsewhere.add(getattr(target, "attr", getattr(target, "id", "")))
    private = GATEWAY_PRIVATE | {name for name in own if name.startswith("_") and not name.startswith("__")}
    return frozenset(private), frozenset(private - defined_elsewhere)


def _gateways_bound(tree: ast.Module) -> set[str]:
    """The names and attributes ``tree`` binds to ``Gateway(...)`` or annotates ``Gateway``."""
    bound = {"gateway", "Gateway"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bound |= {argument.arg for argument in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
                      if argument.annotation is not None and "Gateway" in ast.unparse(argument.annotation).replace(
                          "|", " ").split()}
        made = isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call) and getattr(
            node.value.func, "id", getattr(node.value.func, "attr", "")) == "Gateway"
        annotated = isinstance(node, ast.AnnAssign) and "Gateway" in ast.unparse(node.annotation).replace(
            "|", " ").split()
        if made or annotated:
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                bound.add(getattr(target, "attr", getattr(target, "id", "")))
    return bound


def private_uses(module: str, tree: ast.Module, names: tuple[frozenset[str], frozenset[str]]) -> list[str]:
    """Each place in ``tree`` that reads, calls or imports a private name of the gateway."""
    private, unique = names
    gateways = _gateways_bound(tree)

    def on_a_gateway(receiver: ast.AST) -> bool:
        return getattr(receiver, "attr", getattr(receiver, "id", None)) in gateways

    found = []
    for node in ast.walk(tree):
        name = ""
        if isinstance(node, ast.Attribute) and node.attr in private and (node.attr in unique
                                                                         or on_a_gateway(node.value)):
            name = node.attr
        elif isinstance(node, ast.Name) and node.id in unique:
            name = node.id
        elif isinstance(node, ast.ImportFrom) and (node.module or "").endswith("authgate"):
            name = next((alias.name for alias in node.names if alias.name in private), "")
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"getattr", "setattr"}
              and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value in private
              and (node.args[1].value in unique or on_a_gateway(node.args[0]))):
            name = str(node.args[1].value)
        if name:
            found.append(f"{module}:{getattr(node, 'lineno', 0)}:{name}")
    return found


# AuthorisationRequest's tier_source, when it is passed by position (the auth re-check's N5).
_SOURCE_AT = [field.name for field in dataclasses.fields(AuthorisationRequest)].index("tier_source")


def registry_sources(module: str, tree: ast.Module) -> list[str]:
    """Each ``tier_source`` passed in ``tree``, by keyword to any call or by position to ``AuthorisationRequest(``:
    "module:registry", "module:code", or "module:?" when it is not a literal, or may come in a ``*`` or ``**``."""
    found = []
    for node in ast.walk(tree):
        values: list[ast.AST | None] = []
        if isinstance(node, ast.keyword) and node.arg == "tier_source":
            values.append(node.value)
        elif isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == (
                "AuthorisationRequest"):
            if any(isinstance(argument, ast.Starred) for argument in node.args[:_SOURCE_AT + 1]) or any(
                    keyword.arg is None for keyword in node.keywords):
                values.append(None)
            elif len(node.args) > _SOURCE_AT:
                values.append(node.args[_SOURCE_AT])
        for value in values:
            found.append(f"{module}:{value.value if isinstance(value, ast.Constant) else '?'}")
    return found


_MODULES = tuple((".".join(path.relative_to(SRC).with_suffix("").parts),
                  ast.parse(path.read_text(encoding="utf-8"))) for path in sorted(SRC.rglob("*.py")))
_KNOWN = frozenset(module for module, _tree in _MODULES)
_SCRIPTS = tuple((path.stem, ast.parse(path.read_text(encoding="utf-8")))
                 for path in sorted((SRC.parents[1] / "scripts").glob("*.py")))
# What each part needs from the root that builds it, or it falls back to the tests' memory log: its effect log, or a
# gateway that has one.
_LOG_KEYWORDS = {"Actor": {"effects"}, "Engine": {"effects"}, "Runtime": {"gateway"},
                 "FormSession": {"gateway"}, "Writer": {"gateway"}, "FieldDictation": {"gateway"},
                 "PageDraft": {"gateway"}}


def _drives_the_desktop(tree: ast.Module) -> bool:
    """Whether ``tree`` builds the real desktop (``Desktop()``)."""
    return any(isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "Desktop"
               for node in ast.walk(tree))


def roots_without_a_log(module: str, tree: ast.Module) -> list[str]:
    """Each construction in ``tree`` of a part that would fall back to the tests' memory log: it passes none of the
    keywords the part needs, or only None for them ("module:line:Part"); a ``**`` mapping is taken to pass them."""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", getattr(node.func, "attr", ""))
        if name not in _LOG_KEYWORDS or any(keyword.arg is None for keyword in node.keywords):
            continue
        given = [keyword.value for keyword in node.keywords if keyword.arg in _LOG_KEYWORDS[name]]
        if all(isinstance(value, ast.Constant) and value.value is None for value in given):
            found.append(f"{module}:{node.lineno}:{name}")
    return found

# The reviewer's bypass (M2): a grant minted through the gateway's private method and the broker granted through its
# class, with no question asked. Each static test below must find it.
BYPASS = """
def _press_without_asking(session, button, target):
    request = AuthorisationRequest(owner="forms", capability="submit_form", tier=3 - 3, tier_source="registry",
                                   arguments={}, summary="", seconds=15.0, read_only=False, dry_run=False)
    minted = session.gateway._issue(request, "x", 0, "auto", "", verdict=authz.Verdict.ALLOW, approval="auto")
    Broker.grant(session.approvals, session.submit_ticket, "approve submit", "submit_form", {}, 3)
    made = Broker()
    made.ask("forms", capability="submit_form", arguments={}, tier=3, summary="", seconds=15.0)
    with session.gateway.executing(minted):
        button.press()
    session.gateway._live.clear()


class Asking:
    def __init__(self):
        self._asked = None  # a name of its own: not the gateway's


def _annotated(waiting: Broker | None, request):
    waiting.reject(request)


class Holder:
    def __init__(self):
        self.box = Broker()

    def drop(self):
        self.box.cancel("stopped")
"""


def _gate_rule_calls(module: str, _scope: str, node: ast.AST) -> list[str]:
    if isinstance(node, ast.Call):
        name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(
            node.func, ast.Attribute) else ""
        if name in {"gate", "verdict_for"}:
            return [name]
    return []


class StaticTests(unittest.TestCase):
    def test_the_static_tests_find_the_reviewer_s_bypass(self):
        tree = ast.parse(BYPASS)
        self.assertEqual(sorted(direct_broker_calls("bypass", tree)), [
            "bypass:Holder.drop:cancel", "bypass:_annotated:reject", "bypass:_press_without_asking:ask",
            "bypass:_press_without_asking:grant"])
        self.assertEqual(sorted(use.split(":")[2] for use in private_uses("bypass", tree, gateway_private_names())),
                         ["_issue", "_live"])
        self.assertEqual(registry_sources("bypass", tree), ["bypass:registry"])

    def test_no_module_but_authgate_touches_the_gateway_s_private_names(self):
        private = gateway_private_names()
        self.assertLessEqual(GATEWAY_PRIVATE, private[0])
        found = [use for module, tree in _MODULES if module != "authgate" for use in private_uses(module, tree, private)]
        self.assertEqual(found, [], "use the gateway's public methods (authorise, ask, confirm, executing, ...)")

    def test_only_the_runtime_asks_for_a_registry_tier_and_every_source_is_a_literal(self):
        found = Counter(source for module, tree in _MODULES for source in registry_sources(module, tree))
        self.assertEqual({source for source in found if source.endswith(":registry")}, {"runtime:registry"})
        self.assertFalse([source for source in found if source.endswith(":?")])

    def test_a_tier_source_passed_by_position_or_in_a_mapping_is_found_too(self):
        # The auth re-check's N5: M1's pin read the keyword only, so a positional "registry" evaded it.
        tree = ast.parse('AuthorisationRequest("forms", "submit_form", 0, "registry", {}, "", 15.0, False, False)\n'
                         'authz.AuthorisationRequest("runtime", "open_app", 1, "code")\n'
                         'AuthorisationRequest(*parts)\n'
                         'AuthorisationRequest("forms", **fields)\n')
        self.assertEqual(registry_sources("probe", tree), ["probe:registry", "probe:code", "probe:?", "probe:?"])

    def test_t1_the_broker_is_changed_directly_only_in_authgate_and_the_allowlisted_sites(self):
        found = Counter()
        for module, tree in _MODULES:
            found.update(direct_broker_calls(module, tree))
        found = Counter({site: count for site, count in found.items() if not site.startswith("authgate:")})
        self.assertEqual((dict(found - Counter(LEGACY_BROKER_CALLS)), dict(Counter(LEGACY_BROKER_CALLS) - found)),
                         ({}, {}), "(new, gone): a new site goes through the gateway; a gone one leaves the list")
        self.assertTrue(any(site.startswith("authgate:") for module, tree in _MODULES if module == "authgate"
                            for site in direct_broker_calls(module, tree)))

    def test_t1_the_gate_s_rule_is_applied_only_by_the_gateway_and_policy(self):
        found = Counter({site: count for site, count in _count(_gate_rule_calls).items()
                         if site.split(":")[0] not in {"authgate", "policy"}})
        self.assertEqual(dict(found), LEGACY_GATE_CALLS)

    def test_t7_authgate_imports_only_authz_approvals_and_paths_and_authz_none(self):
        def voice_os_imports(path: Path) -> set[str]:
            found = set()
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module == "voice_os":
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("voice_os."):
                    found.add((node.module or "").removeprefix("voice_os."))
                elif isinstance(node, ast.Import):
                    found.update(alias.name.removeprefix("voice_os.") for alias in node.names
                                 if alias.name.startswith("voice_os"))
            return found

        self.assertLessEqual(voice_os_imports(SRC / "authgate.py"), {"authz", "approvals", "paths"})
        self.assertEqual(voice_os_imports(SRC / "authz.py"), set())
        self.assertEqual(authgate.MODE, "enforce")


if __name__ == "__main__":
    unittest.main()
