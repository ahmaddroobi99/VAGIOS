"""Voice OS records and says only what it knows (batch W5-C, honest-outcomes; the owner's rule that nothing is
reported as done or verified without evidence).

- A step that may have acted after its time limit is UNKNOWN: never FAILED, never tried again, and its reply does
  not offer to try again as if nothing had happened (A5).
- A capability whose result is its own reply is logged "reported", never "proved" (N-tasks-2).
- A Stop that comes while a step's effect runs is recorded on that step as may-have-acted, and a task says so in
  plain words (N-tasks-1).

Steps are fake capabilities on the fake desktop, or plain orchestrator hooks; nothing touches the real desktop.
"""

from __future__ import annotations

import ast
import tempfile
import time
import unittest
from pathlib import Path

from tests.faults import FAKE_CONTRACT
from tests.gateways import memory_gateway
from tests.test_authgate import _capability, _stop_during_the_sync, _task
from tests.test_m1 import Desk
from tests.test_m2 import step
from tests.test_supervise import Flaky, _spec
from voice_os import authgate, authz, contracts
from voice_os import runtime as runtime_module
from voice_os.cancel import CancelToken
from voice_os.contracts import STOPPED_PART_WAY, Outcome, classify, result_from_records
from voice_os.orchestrator import Hooks, Orchestrator
from voice_os.registry import Capability
from voice_os.runtime import PART_WAY_EVIDENCE, Runtime
from voice_os.task import Task
from voice_os.taskstore import TaskStore

# Every evidence string voice_os.runtime writes into a step's record, by whether the step may have acted. A new one
# fails test_every_runtime_evidence_string_is_named until it is put in one of these two sets.
MAY_HAVE_HAPPENED = frozenset({
    "timeout", "error", PART_WAY_EVIDENCE,
    # Stop came while the step's run had begun (Runtime._stopped): it may have acted before it saw the Stop.
    STOPPED_PART_WAY,
    # Its worker was refused its notes write after its limit: it did its work then (Runtime._once, Runtime._late).
    "outcome unknown after its time limit",
    # The rows a worker writes when it ends after its step was reported timed out (Runtime._late): one that finished
    # did act; one that stopped at its own check after the limit may have acted before it.
    "finished after its time limit; not verified", "ended after its time limit",
})
DID_NOT_ACT = frozenset({
    "spec no longer matches the registry", "target changed", "cancelled", "15s", "rejected", "unknown capability",
    "blocked", "dry run", "waiting", "target unavailable", "nothing to do", "read only", "effect log unavailable",
    "not run", "still running", "context stale", "gateway {}", "approval {}", "scheduled {} tier {}, now {} tier {}",
})


# What a capability's own check returned, where the runtime joins something to it ("{check}; finished after its time
# limit", Runtime._once): the walk cannot know the check's words, so it writes this mark in their place.
CHECK = "{check}"


def _strings(node: ast.AST, local: dict[str, set[str]] | None = None) -> set[str]:
    """The evidence strings an expression can be: its literals, both arms of a conditional, either side of an or, a
    runtime module constant it names, a name the same function sets to a string (``local``), an f-string as its
    literal parts with {} for each value, and a ``+`` as each left string joined to each right one, with CHECK for a
    side the walk cannot read (the capability's own check)."""
    local = local or {}
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.IfExp):
        return _strings(node.body, local) | _strings(node.orelse, local)
    if isinstance(node, ast.BoolOp):
        return set().union(*(_strings(value, local) for value in node.values))
    if isinstance(node, ast.JoinedStr):
        return {"".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _strings(node.left, local) or {CHECK}, _strings(node.right, local) or {CHECK}
        return {first + second for first in left for second in right}
    if isinstance(node, ast.Name):
        value = getattr(runtime_module, node.id, None)
        return {value} if isinstance(value, str) else set(local.get(node.id, ()))
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        value = getattr(getattr(runtime_module, node.value.id, None), node.attr, None)
        return {value} if isinstance(value, str) else set()
    return set()


def _local_strings(function: ast.FunctionDef) -> dict[str, set[str]]:
    """The strings each plain name of ``function`` is set to (``overdue = ""``, ``overdue = OVERDUE``)."""
    local: dict[str, set[str]] = {}
    for node in ast.walk(function):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    local.setdefault(target.id, set()).update(_strings(node.value))
    return local


def runtime_evidence() -> set[str]:
    """Collected from the code of voice_os.runtime, so a new evidence string cannot be forgotten: every ``evidence=``
    of a call, every assignment to ``evidence`` (alone or in a tuple), and the evidence each return of ``_once``
    gives (its third element). A string with CHECK in it is the capability's own check with the runtime's words
    joined to it."""
    tree = ast.parse(Path(runtime_module.__file__).read_text(encoding="utf-8"))
    found: set[str] = set()
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        local = _local_strings(function)
        for node in ast.walk(function):
            if isinstance(node, ast.Call):
                found |= set().union(*(_strings(word.value) for word in node.keywords if word.arg == "evidence"))
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "evidence":
                        found |= _strings(node.value)
                    elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                        found |= set().union(*(_strings(value) for name, value in zip(target.elts, node.value.elts, strict=False)
                                               if isinstance(name, ast.Name) and name.id == "evidence"))
            elif (function.name == "_once" and isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple)
                  and len(node.value.elts) == 3):
                found |= _strings(node.value.elts[2], local)
    return found


def _wait_for(condition, seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class TimeLimitTests(unittest.TestCase):
    def test_every_runtime_evidence_string_is_named(self):
        found = {evidence for evidence in runtime_evidence() if CHECK not in evidence}
        # The walk finds the strings this batch is about: if it found none, it would prove nothing.
        self.assertTrue({"timeout", "outcome unknown after its time limit", "ended after its time limit"} <= found)
        self.assertEqual(found - MAY_HAVE_HAPPENED - DID_NOT_ACT, set(),
                         "a new evidence string in voice_os.runtime: say whether the step may have acted")
        self.assertEqual(MAY_HAVE_HAPPENED & DID_NOT_ACT, set())

    def test_every_may_have_happened_evidence_is_unknown(self):
        for evidence in sorted(MAY_HAVE_HAPPENED):
            with self.subTest(evidence=evidence):
                record = {"capability": "x", "approval": "not_required", "verified": False, "evidence": evidence}
                self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_a_check_that_could_not_confirm_keeps_its_class_whatever_the_runtime_joins_to_it(self):
        # Round 1, C1: the runtime joins "; finished after its time limit" to the capability's own check. Every
        # evidence that says a check could not confirm a step (contracts._UNCONFIRMED) is still UNKNOWN with any
        # words the runtime joins to it, so the step is never tried again or offered as if nothing had happened; a
        # check that saw the step fail is still FAILED, and one that saw it done still SUCCEEDED.
        joined = {evidence for evidence in runtime_evidence() if CHECK in evidence}
        # The walk finds the join this finding is about: if it found none, it would prove nothing.
        self.assertIn(CHECK + "; finished after its time limit", joined)
        for shape in sorted(joined):
            for unconfirmed in sorted(contracts._UNCONFIRMED):
                with self.subTest(shape=shape, unconfirmed=unconfirmed):
                    record = {"capability": "x", "approval": "not_required", "verified": False,
                              "evidence": shape.replace(CHECK, unconfirmed)}
                    self.assertIs(classify(record), Outcome.UNKNOWN)
                    # A private capability's row keeps it too (its other evidence becomes a length).
                    self.assertEqual(contracts.private_evidence(record["evidence"]), record["evidence"])
            with self.subTest(shape=shape, check="failed"):
                failed = {"capability": "x", "approval": "not_required", "verified": False,
                          "evidence": shape.replace(CHECK, "title did not match")}
                self.assertIs(classify(failed), Outcome.FAILED)
                self.assertIs(classify({**failed, "verified": True}), Outcome.SUCCEEDED)

    def test_an_unconfirmed_check_after_the_limit_is_unknown_on_the_runtime_path(self):
        # The reviewer's probe on the real runtime: the run returns once its 0.1 s limit has cancelled its token
        # (inside the 0.4 s the runtime waits after it), and its own check could not confirm it.
        def run(_arguments: dict[str, str], ctx) -> str:
            _wait_for(lambda: ctx.cancel.cancelled)
            return "Pressed Enter."

        late = Capability("inspect_active_window", 0, 0.1, 0, False, frozenset(), run,
                          lambda *_: (False, "no read-back after Enter"), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": late}, gateway=memory_gateway())
        said = runtime.execute(Task("t", "Send it.", 0, [step("inspect_active_window", {})]))
        record = runtime.audit.records[-1]
        self.assertEqual(record["evidence"], "no read-back after Enter; finished after its time limit")
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertIs(result_from_records([record], said).outcome, Outcome.UNKNOWN)

    def test_a_step_unconfirmed_after_its_limit_is_neither_retried_nor_offered_again(self):
        # The reviewer's probes through the orchestrator: an idempotent tier 0 step is not run again by recovery, and
        # a send that may have gone is not offered "say resume the task to try again" nor marked failed (new).
        flaky = Flaky("The page did not load in time.", 1, _spec(tier=0),
                      evidence="nothing changed after click; finished after its time limit")
        store = TaskStore(None)
        said = flaky.orchestrator(store).start("goal", ["open git hub", "open its read me"])
        self.assertEqual((flaky.ran, flaky.slept), (["open git hub"], []))
        self.assertNotIn("try again", said)
        send = Flaky("I pressed Enter.", 1, _spec(capability="send_message", tier=2, idempotent=False),
                     evidence="no read-back after Enter; finished after its time limit")
        store = TaskStore(None)
        said = send.orchestrator(store).start("goal", ["send it", "open git hub"])
        self.assertEqual(send.ran, ["send it"])
        self.assertNotIn("resume the task to try again", said)
        self.assertIn("I could not confirm it, so I stopped and will not repeat it.", said)
        # Left "running" (may have happened): a resume warns before it, and never offers it again as not started.
        self.assertEqual(store.recent(1)[0].step_states, ["running", "pending"])

    def test_a_step_whose_notes_write_came_after_its_limit_is_unknown(self):
        def run(_arguments: dict[str, str], ctx) -> str:
            ctx.cancel.check()
            # Its work goes on until its 0.1 s limit cancels its token (no fixed sleep: round 1, C5), inside the 0.4 s
            # the runtime waits after the limit.
            _wait_for(lambda: ctx.cancel.cancelled)
            # Its work is done; the notes write after it is refused (StepNotes): what it did may have happened.
            ctx.notes["made"] = ("folder", "/tmp/never", "")
            return "Made the folder."

        slow = Capability("inspect_active_window", 0, 0.1, 0, False, frozenset(), run,
                          lambda *_: (True, ""), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": slow}, gateway=memory_gateway())
        said = runtime.execute(Task("t", "Make a folder.", 0, [step("inspect_active_window", {})]))
        self.assertIn("it may have finished just after", said)
        self.assertTrue(_wait_for(lambda: bool(runtime.audit.records)))
        self.assertEqual(runtime.audit.records[-1]["evidence"], "outcome unknown after its time limit")
        self.assertIs(result_from_records(runtime.audit.records, said).outcome, Outcome.UNKNOWN)

    def test_a_step_that_ran_out_of_time_is_not_retried(self):
        # An idempotent tier 0 step whose words would class it as a page that may load on a second try: the
        # orchestrator's recovery would try it again if it read FAILED.
        flaky = Flaky("The page did not load in time, and it may have finished just after.", 1, _spec(tier=0),
                      evidence="outcome unknown after its time limit")
        store = TaskStore(None)
        said = flaky.orchestrator(store).start("goal", ["open git hub", "open its read me"])
        self.assertEqual(flaky.ran, ["open git hub"])
        self.assertEqual(flaky.slept, [])
        self.assertNotIn("try again", said)
        self.assertNotIn("resume the task", said)
        self.assertIn("I could not confirm it, so I stopped and will not repeat it.", said)


def _file_log(case: unittest.TestCase) -> authgate.EffectLog:
    """An effect log in a temporary folder, so its events can be read back (a memory log keeps no file)."""
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return authgate.EffectLog(Path(folder.name) / authgate.EFFECTS_FILE)


class SelfReportedTests(unittest.TestCase):
    """A capability whose catalogue entry says its result is its own reply (verify_level self_reported) is logged
    "reported", never "proved"; a checked one's ok is still "proved" and a failed one's "not_proved" (N-tasks-2)."""

    def run_one(self, level: str, ok: bool) -> tuple[dict, dict]:
        log = _file_log(self)
        fake = Capability("inspect_active_window", 0, 2.0, 0, False, frozenset(), lambda *_: "Answered.",
                          lambda *_: (ok, "answered" if ok else "no answer"),
                          **{**FAKE_CONTRACT, "verify_level": level})
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": fake},
                          gateway=memory_gateway(effects=log))
        runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})]))
        [check] = [event for event in log.read() if event["event"] in {"verified", "verification_failed"}]
        return check, runtime.audit.records[-1]

    def test_a_self_reported_result_is_not_logged_as_proved(self):
        check, record = self.run_one("self_reported", True)
        self.assertEqual((check["event"], check["verification"], check["verify_level"]),
                         ("verified", "reported", "self_reported"))
        # The task record says it too: its reply is what it reported, no check saw it.
        self.assertEqual((record["verified"], record["proof"]), (True, "reported"))

    def test_a_checked_result_is_still_proved_and_a_failed_one_not_proved(self):
        check, record = self.run_one("effect", True)
        self.assertEqual((check["event"], check["verification"]), ("verified", "proved"))
        self.assertNotIn("proof", record)
        check, record = self.run_one("self_reported", False)
        self.assertEqual((check["event"], check["verification"]), ("verification_failed", "not_proved"))
        self.assertNotIn("proof", record)

    def test_the_vocabulary_has_the_new_word_and_old_lines_still_conform(self):
        self.assertEqual(authz.VERIFICATION, frozenset({"", "proved", "not_proved", "reported"}))
        check, _record = self.run_one("effect", True)
        for word in ("proved", "not_proved", "", "reported"):
            with self.subTest(word=word):
                self.assertTrue(authz.conforms({**check, "verification": word}))
        self.assertFalse(authz.conforms({**check, "verification": "fine"}))



class StopTests(unittest.TestCase):
    """A Stop that comes while a step's effect runs: its record names the step and says it may have acted, and the
    task says so in plain words; one that came before the step began says nothing of the kind (N-tasks-1)."""

    def runtime(self, cancel: CancelToken, stop_inside: bool) -> tuple[Runtime, list[str]]:
        acted: list[str] = []

        def run(_arguments: dict[str, str], ctx) -> str:
            acted.append("began")
            if stop_inside:
                cancel.cancel()  # the person says stop while the step's effect runs
            ctx.cancel.check()
            return "Looked."

        fake = Capability("inspect_active_window", 0, 2.0, 0, False, frozenset(), run, lambda *_: (True, "seen"),
                          **FAKE_CONTRACT)
        return Runtime(Desk(), cancel, capabilities={"inspect_active_window": fake}, gateway=memory_gateway()), acted

    def test_a_stop_during_a_step_is_recorded_on_that_step_as_may_have_acted(self):
        cancel = CancelToken()
        runtime, acted = self.runtime(cancel, stop_inside=True)
        said = runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})]))
        self.assertEqual((said, acted), ("Stopped. It may have taken effect.", ["began"]))
        record = runtime.audit.records[-1]
        self.assertEqual((record["step_id"], record["capability"]), ("inspect_active_window", "inspect_active_window"))
        self.assertEqual((record["verified"], record["evidence"]), (False, STOPPED_PART_WAY))
        self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_a_stop_that_races_the_end_of_a_step_is_may_have_acted(self):
        # Stop comes as the step's run returns: its effect is done, so the row is never a plain cancel.
        cancel = CancelToken()

        def run(_arguments: dict[str, str], _ctx) -> str:
            cancel.cancel()
            return "Looked."

        fake = Capability("inspect_active_window", 0, 2.0, 0, False, frozenset(), run, lambda *_: (True, "seen"),
                          **FAKE_CONTRACT)
        runtime = Runtime(Desk(), cancel, capabilities={"inspect_active_window": fake}, gateway=memory_gateway())
        self.assertEqual(runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})])),
                         "Stopped. It may have taken effect.")
        record = runtime.audit.records[-1]
        self.assertEqual((record["step_id"], record["verified"], record["evidence"]),
                         ("inspect_active_window", False, STOPPED_PART_WAY))
        self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_a_stop_before_a_step_began_is_still_a_plain_stop(self):
        cancel = CancelToken()
        runtime, acted = self.runtime(cancel, stop_inside=False)
        cancel.cancel()
        self.assertEqual(runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})])), "Stopped.")
        self.assertEqual(acted, [])
        record = runtime.audit.records[-1]
        self.assertEqual((record["step_id"], record["evidence"]), ("", "cancelled"))
        self.assertIs(classify(record), Outcome.CANCELLED)

    def test_a_stop_during_a_step_names_the_step_and_says_it_may_have_acted(self):
        cancel = CancelToken()
        runtime, acted = self.runtime(cancel, stop_inside=True)

        def run_step(words: str) -> tuple[str, list[dict]]:
            if words != "look at the window":
                return f"Did {words}.", [{"capability": "x", "verified": True, "outcome": f"Did {words}.", "tier": 0}]
            before = len(runtime.audit.records)
            said = runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})]))
            return said, list(runtime.audit.records)[before:]

        hooks = Hooks(run=run_step, cancelled=lambda: cancel.cancelled, waiting=lambda: False, drafting=lambda: False)
        store = TaskStore(None)
        said = Orchestrator(hooks, store).start("the demo", ["open firefox", "look at the window", "open git hub"])
        self.assertEqual(said, "Stopped during step 2 of 3. It may have taken effect.")
        self.assertEqual(acted, ["began"])
        task = store.recent(1)[0]
        # The step that may have acted is left "running" (may have happened), never "failed"; the task is cancelled
        # and, as before, not offered for resume.
        self.assertEqual((task.status, task.step_states), ("cancelled", ["verified", "running", "pending"]))
        self.assertIsNone(store.resumable())

    def test_a_stop_during_an_approved_step_names_it_says_it_may_have_acted_and_is_not_offered(self):
        # Round 1, C2 (the reviewer's probe): a task's tier 2 step waits for approve; the approve runs it, Stop comes
        # inside its run, and the task goes on through Orchestrator.after_approval with the approve's records, as
        # ptt._continue_task calls it (which says the approve's reply, then what after_approval returns).
        cancel = CancelToken()
        acted: list[str] = []

        def run(_arguments: dict[str, str], ctx) -> str:
            acted.append("began")
            cancel.cancel()  # the person says stop while the approved step's effect runs
            ctx.cancel.check()
            return "Saved."

        save = _capability("save_it", 2, run, effects=frozenset({"keys"}))
        runtime = Runtime(Desk(), cancel, capabilities={"save_it": save}, gateway=memory_gateway())

        def run_step(words: str) -> tuple[str, list[dict]]:
            if words != "save it":
                return f"Did {words}.", [{"capability": "x", "verified": True, "outcome": f"Did {words}.", "tier": 0}]
            before = len(runtime.audit.records)
            said = runtime.execute(_task("save_it", 2))
            return said, list(runtime.audit.records)[before:]

        store = TaskStore(None)
        orchestrator = Orchestrator(Hooks(run=run_step, cancelled=lambda: cancel.cancelled,
                                          waiting=lambda: runtime.pending is not None, drafting=lambda: False), store)
        asked = orchestrator.start("the demo", ["open firefox", "save it", "open git hub"])
        self.assertIn("Say approve to save it.", asked)
        before = len(runtime.audit.records)
        orchestrator.approving()
        said = runtime.approve("approve")
        records = list(runtime.audit.records)[before:]
        rest = orchestrator.after_approval(records, said)
        self.assertEqual(acted, ["began"])
        self.assertIn(STOPPED_PART_WAY, [record["evidence"] for record in records])
        self.assertIs(result_from_records(records, said).outcome, Outcome.UNKNOWN)
        self.assertEqual(f"{said} {rest}", "Stopped. It may have taken effect. That was step 2 of 3, save it. "
                                           "I did not run: open git hub.")
        task = store.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("cancelled", ["verified", "running", "pending"]))
        self.assertIsNone(store.resumable())

    def test_a_stop_the_gateway_sees_before_the_run_is_a_plain_stop(self):
        # Round 1, C3: Stop while the step's "attempted" is written, the gateway's last look before the run. The
        # run never began, so the row is the plain one with no step, CANCELLED, and the reply is "Stopped.".
        ran: list[str] = []
        note = _capability("note_it", 1, lambda _a, _c: ran.append("ran") or "Noted.")
        runtime = Runtime(Desk(), CancelToken(), capabilities={"note_it": note}, gateway=memory_gateway())
        stopper = _stop_during_the_sync(runtime.gateway, runtime.cancel)
        said = runtime.execute(_task("note_it", 1))
        stopper.join()
        self.assertEqual((said, ran), ("Stopped.", []))
        record = runtime.audit.records[-1]
        self.assertEqual((record["step_id"], record["approval"], record["evidence"]), ("", "cancelled", "cancelled"))
        self.assertIs(classify(record), Outcome.CANCELLED)


if __name__ == "__main__":
    unittest.main()
