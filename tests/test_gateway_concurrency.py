"""GATE-2 step 9 (Ahmad's GATE-2 items): concurrency on one gateway and one effect log.

- Threads: a runtime step, a field phrase and an autopilot round decided and run at once, many times, on one gateway:
  no action's events cross another's ``correlation_id``, ``seq`` rises strictly, and no line is lost.
- The autopilot's round on a thread of its own, started with ``contextvars.copy_context``: its request carries its plan's
  task, its grant is held while the model is asked, and nothing of it is held after.
- Two processes appending to one ``effects.jsonl`` never interleave lines, and the reader reads both.

Child processes (corrected in fix round 1, the C2 review's M2): the typing paths (a field phrase, the writer's typing,
replacement and undo, the page draft, the listen path's dictator) start the desktop layer's helpers (xdotool, xclip),
which inside a phrase are tracked by the part's cancel token, have a time limit and fail the call when they do not
finish (test_typing_gateway.HelperTests: Stop, the time limit and SIGKILL on each path). An actor question's action, a
model request, a schedule's cancel and the add-on lookup start none of their own; the fix job's leased steps are runtime
steps, whose children GATE-1's ChildProcessTests cover.

Fakes only: temporary folders, stand-in models, child processes of the test's own.
"""

from __future__ import annotations

import contextvars
import json
import os
import subprocess
import sys
import threading
import time
import unittest
from unittest import mock

from tests.test_authgate import SRC, _folder
from voice_os import authgate, consent
from voice_os.approvals import Broker
from voice_os.assistant import Answer
from voice_os.authz import AuthorisationRequest

ROUNDS = 25


class Model:
    label, cloud = "fake-model at Fake Cloud", True

    def __init__(self) -> None:
        self.held: list[object] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        self.held.append(authgate.current())
        time.sleep(0.002)  # the request takes a moment, so the actions' bodies overlap
        return Answer(text="ok", model=self.label)


class ThreadTests(unittest.TestCase):
    def test_three_kinds_of_action_at_once_never_cross_and_lose_no_line(self):
        folder = _folder(self)
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        gateway = authgate.Gateway(Broker(), registry_tier=lambda name: {"note_it": 1}.get(name), effects=log,
                                   consent_policy=consent.decide)
        model = Model()
        actor = mock.Mock(gateway=gateway, cancel=mock.Mock(cancelled=False), observed=frozenset(), autopilot=None,
                          runtime=mock.Mock(read_only=False, dry_run=False), dry_run=False)
        errors: list[BaseException] = []

        def step(owner: str, capability: str, tier: int, source: str) -> None:
            decision = gateway.authorise(AuthorisationRequest(
                owner=owner, capability=capability, tier=tier, tier_source=source, arguments={}, summary="",
                seconds=15.0, read_only=False, dry_run=False))  # type: ignore[arg-type]
            with gateway.executing(decision.grant):
                time.sleep(0.002)  # the effect takes a moment, so the actions' bodies overlap

        work = {
            "runtime step": lambda: step("runtime", "note_it", 1, "registry"),
            "field phrase": lambda: step("field", "dictate_text", 1, "code"),
            "autopilot round": lambda: consent.gated(actor, model, "autopilot_round", None).ask("round"),
        }

        def run(kind: str) -> None:
            try:
                for _ in range(ROUNDS):
                    work[kind]()
            except BaseException as error:  # noqa: B036 - reported to the test
                errors.append(error)

        threads = [threading.Thread(target=run, args=(kind,)) for kind in work for _copy in range(2)]
        with mock.patch("voice_os.report.load_settings", return_value=consent_settings()):
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(60)
        self.assertEqual(errors, [])
        lines = (folder / authgate.EFFECTS_FILE).read_text().splitlines()
        events = [json.loads(line) for line in lines]
        self.assertEqual(len(events), 6 * ROUNDS * 4)  # requested, authorized, attempted, completed each
        self.assertEqual([event["seq"] for event in events], list(range(1, len(events) + 1)))
        actions: dict[str, set[tuple[str, str]]] = {}
        for event in events:
            actions.setdefault(str(event["correlation_id"]), set()).add((str(event["owner"]), str(event["capability"])))
        self.assertEqual(len(actions), 6 * ROUNDS)
        self.assertTrue(all(len(pairs) == 1 for pairs in actions.values()))
        self.assertTrue(all(held is not None for held in model.held))
        # Fix round 1 (the C2 review's M6): each action's own events are exactly its sequence, every one after its
        # authorisation names its one grant, and no event of it was written with another action's grant.
        sequences: dict[str, list[str]] = {}
        grants: dict[str, set[str]] = {}
        for event in events:
            sequences.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
            if event.get("grant_id"):
                grants.setdefault(str(event["correlation_id"]), set()).add(str(event["grant_id"]))
        wrong = {key: found for key, found in sequences.items()
                 if found != ["requested", "authorized", "attempted", "completed"]}
        self.assertEqual(wrong, {})
        self.assertTrue(all(len(found) == 1 for found in grants.values()), grants)
        self.assertEqual(len({grant for found in grants.values() for grant in found}), 6 * ROUNDS)

    def test_an_autopilot_round_on_its_own_thread_carries_its_plan_and_holds_its_grant_only_while_it_asks(self):
        gateway = authgate.Gateway(Broker(), effects=authgate.EffectLog.memory(), consent_policy=consent.decide)
        model = Model()
        actor = mock.Mock(gateway=gateway, cancel=mock.Mock(cancelled=False), observed=frozenset(), autopilot=None,
                          runtime=mock.Mock(read_only=False, dry_run=False), dry_run=False)
        after: list[object] = []

        def round_() -> None:
            consent.gated(actor, model, "autopilot_round", None).for_purpose("plan").ask("round")
            after.append(authgate.current())

        # The plan's task is the autopilot's own (consent._task reads it), not a patched one (the C2 review's M6).
        actor.autopilot = mock.Mock(last=mock.Mock(task_id="plan42"))
        with mock.patch("voice_os.report.load_settings", return_value=consent_settings()):
            thread = threading.Thread(target=contextvars.copy_context().run, args=(round_,))
            thread.start()
            thread.join(30)
        grant, _kinds = model.held[0]  # type: ignore[misc]
        self.assertEqual((grant.scope.capability, grant.task_id), ("autopilot_round", "plan42"))
        self.assertEqual(after, [None])
        self.assertEqual({event["task_id"] for event in gateway.effects.events}, {"plan42"})


WRITER = """
import sys, uuid
from pathlib import Path
from voice_os import authgate, authz
log = authgate.EffectLog(Path(sys.argv[1]))
for number in range(int(sys.argv[2])):
    assert log.write(authz.effect_event("requested", ts=authgate.now(), event_id=uuid.uuid4().hex,
                                        correlation_id=f"{sys.argv[3]}{number}"))
"""


class ProcessTests(unittest.TestCase):
    def test_two_processes_appending_to_one_log_never_interleave_and_both_are_read(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        environment = {**os.environ, "PYTHONPATH": str(SRC.parent)}
        children = [subprocess.Popen([sys.executable, "-c", WRITER, str(path), "300", tag], env=environment)
                    for tag in ("a", "b")]
        self.assertEqual([child.wait(120) for child in children], [0, 0])
        lines = path.read_text().splitlines()
        events = [json.loads(line) for line in lines]  # every line one whole event
        self.assertEqual(len(events), 600)
        read = authgate.EffectLog(path).read()
        for tag in ("a", "b"):
            mine = [event for event in read if str(event["correlation_id"]).startswith(tag)]
            self.assertEqual(len(mine), 300)
            self.assertEqual([event["seq"] for event in mine], list(range(1, 301)))


def consent_settings():
    from voice_os.report import AgentSettings

    return AgentSettings()


if __name__ == "__main__":
    unittest.main()
