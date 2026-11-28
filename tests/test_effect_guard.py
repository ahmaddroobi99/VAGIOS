"""GATE-3 (RFC-01 A8, A9): the effect guard's static pins.

- Every effect primitive in ``authgate.PRIMITIVES`` calls ``require`` for each of its kinds, with its own ``where``, as
  its first statements (after its docstring), and no other function calls ``require`` (an AST walk of src).
- The exemptions, the internal entries and the per-kind modes equal literals, changed only in a reviewed commit that
  names the change (RFC-01 I-A5).
- Nothing in src sets the test recorder (``witness``); only authgate sets the trail's ``observer``.
"""

from __future__ import annotations

import ast
import functools
import unittest
from pathlib import Path

from tests.grants import granted
from voice_os import authgate

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"
# The effect guard's own file, beside the approvals trail (authgate.OBSERVED; the GATE-3 review's condition 3).
GUARD_FILE = "effect_guard.jsonl"


@functools.cache
def _functions() -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """Every function of src by "module.Qual.name" (a module path joined by dots, as ``where`` names it)."""
    found: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for path in sorted(SRC.rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)

        def visit(node: ast.AST, scope: list[str], module: str = module) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    visit(child, [*scope, child.name])
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[".".join([module, *scope, child.name])] = child
                    visit(child, [*scope, child.name])

        visit(ast.parse(path.read_text(encoding="utf-8")), [])
    return found


def _requires(function: ast.FunctionDef | ast.AsyncFunctionDef) -> list[tuple[str, str]]:
    """The leading ``require(kind, where)`` statements of a function, after its docstring."""
    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    found = []
    for statement in body:
        call = statement.value if isinstance(statement, ast.Expr) else None
        if not isinstance(call, ast.Call) or ast.unparse(call.func) not in {"require", "authgate.require"}:
            break
        found.append(tuple(ast.literal_eval(argument) for argument in call.args))
    return found  # type: ignore[return-value]


class PrimitiveTests(unittest.TestCase):
    def test_every_primitive_calls_require_first_with_its_kinds_and_its_where(self):
        functions = _functions()
        for where, kinds in authgate.PRIMITIVES.items():
            with self.subTest(where=where):
                self.assertIn(where, functions)
                self.assertEqual(_requires(functions[where]), [(kind, where) for kind in kinds])

    def test_require_is_called_only_by_the_primitives_and_only_with_their_own_where(self):
        functions = _functions()
        calls = []
        for name, function in functions.items():
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and ast.unparse(node.func) in {"require", "authgate.require"}:
                    calls.append((name, ast.literal_eval(node.args[1])))
        self.assertEqual(sorted({name for name, _where in calls}), sorted(authgate.PRIMITIVES))
        self.assertEqual([(name, where) for name, where in calls if name != where], [])

    def test_every_kind_is_one_of_the_contract_s(self):
        from voice_os.authz import EFFECT_KINDS

        self.assertLessEqual({kind for kinds in authgate.PRIMITIVES.values() for kind in kinds}, EFFECT_KINDS)
        self.assertLessEqual(set(authgate.EXEMPT), set(authgate.PRIMITIVES))


def _callers(name: str) -> set[str]:
    """Every src function that calls ``name`` (a plain name or an attribute's), as "module.Qual.name"."""
    found: set[str] = set()
    for where, function in _functions().items():
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == name:
                found.add(where)
    return found


def _references(name: str) -> set[str]:
    """Every src function, or module body, that names ``name`` (called or taken as a value)."""
    found: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)

        def visit(node: ast.AST, scope: list[str], module: str = module) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(child, [*scope, child.name])
                    continue
                # A name only assigned to (a local variable that happens to share it) is no reference.
                if getattr(child, "id", getattr(child, "attr", None)) == name and isinstance(
                        child, (ast.Name, ast.Attribute)) and not isinstance(getattr(child, "ctx", None), ast.Store):
                    found.add(".".join([module, *scope]))
                visit(child, scope)

        visit(ast.parse(path.read_text(encoding="utf-8")), [])
    return found


class InternalEntryTests(unittest.TestCase):
    """Voice OS's own effects (authgate.INTERNAL) reach no primitive a capability uses, and their callers are pinned,
    so the exemption cannot spread (GATE-3's brief §1): a new caller fails here until it is reviewed."""

    def test_the_internal_entries_are_pinned_by_literal(self):
        self.assertEqual(set(authgate.INTERNAL), {
            "cancel.CancelToken.cancel", "cancel.CancelToken.track", "cancel._kill", "cancel.end_group",
            "agentjobs.stop_all", "agentjobs.Board._watch", "agentjobs.Board._watch_adopted", "agentjobs.Board._finish",
            "agentjobs.Board._end_group",
            "console.cli.open_own", "lifecycle.raise_window", "extension.ExtensionInstaller._stop_ours", "speech",
            "listen", "screen"})
        self.assertTrue(all(reason for reason in authgate.INTERNAL.values()))
        self.assertEqual(set(authgate.INTERNAL) & set(authgate.PRIMITIVES), set())

    def test_the_callers_of_each_internal_entry_are_the_pinned_ones(self):
        pinned = {
            # A process is tracked only after a primitive started it, or by Voice OS's own helpers.
            "track": {"agents.run_open_agent", "commands.run_command", "desktop.Desktop._clip_read", "desktop.Desktop._run",
                      "devtools.execute_tests", "extension.ExtensionInstaller._open", "listen.record_held",
                      "nav.desktopconf.run_program", "pagecontrol._pick_fetched", "remember._open_page", "screen._run",
                      "speech._wait"},
            "end_group": {"commands.run_command", "desktop.Desktop._clip_read", "desktop.Desktop._run",
                          "devtools.execute_tests", "nav.desktopconf.run_program"},
            "open_own": {"console.cli.run"},
            "raise_window": {"panel.run_panel"},  # a second start: the running window comes forward (finding 5)
            "_stop_ours": {"extension.ExtensionInstaller._open", "extension.ExtensionInstaller.install_addon"},
            "_cancel": {"agentjobs.Board.cancel", "agentjobs.Board.start", "agentjobs.Board.stop_all",
                        # the pipeline's own ends of a job it started and cannot keep, or cannot go on with; _start:
                        # a job Stop or a cancel marked the pipeline against while it started (R7); cancel: a job
                        # handed over to a cancel whose own save failed, when its guarded Board.cancel refuses (N5)
                        "agentpipes.Pipelines.begin", "agentpipes.Pipelines._run", "agentpipes.Pipelines._start",
                        "agentpipes.Pipelines.cancel"},
            "_end_group": {"agentjobs.Board._watch", "agentjobs.Board._watch_adopted", "agentjobs.Board._finish",
                           "agentjobs.Board._cancel", "agentjobs.Board.start"},
        }
        for name, callers in pinned.items():
            with self.subTest(entry=name):
                found = _references(name) if name == "open_own" else _callers(name)
                if name == "_cancel":  # the job board's own; other classes have a _cancel of their own
                    found = {caller for caller in found if caller.startswith(("agentjobs.", "agentpipes."))}
                self.assertEqual(found, callers)


class UnguardedHelperTests(unittest.TestCase):
    """S4 of the review of 2026-11-27: media._output runs a program with no require of its own (R13); only its two
    doors may reach it: run_tool after its require, read_tool after is_read. A new caller fails here until reviewed."""

    def test_media_s_program_call_is_reached_only_through_run_tool_and_read_tool(self):
        self.assertEqual(_references("_output"), {"media.run_tool", "media.read_tool"})


class ObserveTests(unittest.TestCase):
    """A8's observe mode: an effect with no live grant of its kind goes on and is recorded (Ahmad's D1, BC-4)."""

    def test_the_guard_s_own_file_records_an_unauthorised_effect_with_names_and_ids_only(self):
        # The GATE-3 review's condition 3: in a file of its own (authgate.OBSERVED), never the approvals trail.
        import json
        import tempfile
        from unittest import mock

        from tests.gateways import memory_gateway
        from voice_os.approvals import Broker

        with tempfile.TemporaryDirectory() as folder:
            trail = Path(folder) / "approvals.jsonl"
            gateway = memory_gateway(approvals=Broker(trail=trail))  # the file beside its broker's trail is told
            with mock.patch.object(authgate, "LIMIT", "observe"):
                authgate.require("keys", "desktop.Desktop.key")  # goes on: observe mode refuses nothing
            self.assertEqual(authgate.OBSERVED, GUARD_FILE)
            lines = [json.loads(line) for line in (Path(folder) / GUARD_FILE).read_text().splitlines()]
            approvals = trail.read_text() if trail.exists() else ""
        del gateway
        self.assertNotIn("unauthorised_effect", approvals)
        self.assertEqual(len(lines), 1)
        # Ahmad's D1 fields, less the observation's target fingerprint, which no file keeps.
        self.assertEqual(set(lines[0]), {"ts", "event", "where", "kind", "decision", "mode", "owner", "capability",
                                         "effects", "grant_id", "correlation_id", "approval", "verdict"})
        self.assertEqual({key: lines[0][key] for key in ("event", "where", "kind", "decision", "mode", "owner")},
                         {"event": "unauthorised_effect", "where": "desktop.Desktop.key", "kind": "keys",
                          "decision": "no_grant", "mode": "observe", "owner": ""})
        self.assertTrue(lines[0]["ts"].endswith("Z"))  # UTC

    def test_nothing_in_src_sets_the_witness_and_only_authgate_sets_the_observer(self):
        assigned: dict[str, set[str]] = {"witness": set(), "observer": set()}
        for path in sorted(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(
                    node, (ast.AnnAssign, ast.AugAssign)) else []
                for target in targets:
                    name = getattr(target, "attr", getattr(target, "id", ""))
                    if name in assigned:
                        assigned[name].add(path.stem)
        self.assertEqual(assigned, {"witness": {"authgate"}, "observer": {"authgate"}})


class ContinuationTests(unittest.TestCase):
    """GATE-3 step 2: an approved action that goes on by itself after its run returns (authgate.CONTINUED: a
    pipeline's later steps) holds its own grant again for each later effect, never more, never after Stop or a
    revocation (the measurement's agentpipes.Pipelines._run, which started jobs with no grant)."""

    def _granted(self, capability: str = "start_agent_pipeline", **options: object):
        from tests.gateways import memory_gateway
        from voice_os.authz import AuthorisationRequest

        gateway = memory_gateway(registry_tier=lambda _name: 0, **options)
        grant = gateway.authorise(AuthorisationRequest(
            owner="runtime", capability=capability, tier=0, tier_source="registry", arguments={}, summary="",
            seconds=15.0, read_only=False, dry_run=False, effects=frozenset({"spawn", "cloud_send"}))).grant
        return gateway, grant

    def test_the_constant_is_pinned(self):
        self.assertEqual(authgate.CONTINUED, frozenset({"start_agent_pipeline"}))

    def test_only_a_live_grant_of_a_continued_action_may_continue(self):
        gateway, grant = self._granted()
        self.assertIsNone(gateway.continues(1, 60.0))  # outside its block
        other, held = self._granted("start_agent_job")
        with other.executing(held):
            self.assertIsNone(other.continues(1, 60.0))  # not an action that continues
        with gateway.executing(grant):
            self.assertIsNone(gateway.continues(0, 60.0))
            self.assertIsNotNone(gateway.continues(1, 60.0))

    def test_each_later_effect_holds_the_same_grant_as_the_next_try_and_no_more_than_its_uses(self):
        gateway, grant = self._granted()
        with gateway.executing(grant):
            later = gateway.continues(2, 60.0)
        self.assertIsNone(authgate.current())
        for _use in range(2):
            with gateway.continuing(later):
                self.assertEqual(authgate.current(), (grant, frozenset({"spawn", "cloud_send"})))
                authgate.require("spawn", "agentjobs.Board.start")
        with self.assertRaises(authgate.Unauthorised):
            with gateway.continuing(later):
                self.fail("a third use")
        tries = [(event["event"], event["attempt"]) for event in gateway.effects.events
                 if event.get("grant_id") == grant.grant_id and event["event"] in {"attempted", "completed"}]
        self.assertEqual(tries, [("attempted", 1), ("completed", 1), ("attempted", 2), ("completed", 2),
                                 ("attempted", 3), ("completed", 3)])
        self.assertEqual(gateway.effects.events[-1]["reason"], "used")

    def test_stop_a_revocation_its_time_or_a_forged_token_refuse_it_before_anything_runs(self):
        from voice_os.authgate import Continuation

        clock = [0.0]
        for case in ("stopped", "revoked", "expired", "forged"):
            with self.subTest(case=case):
                gateway, grant = self._granted(clock=lambda: clock[0])
                with gateway.executing(grant):
                    later = gateway.continues(3, 60.0)
                if case == "stopped":
                    gateway.stop()
                elif case == "revoked":
                    gateway.revoke(capability="start_agent_pipeline")
                elif case == "expired":
                    clock[0] += 61.0
                else:
                    later = Continuation(grant.grant_id)
                ran = []
                with self.assertRaises(authgate.Refused):
                    with gateway.continuing(later):
                        ran.append("acted")
                self.assertEqual(ran, [])
                self.assertEqual((gateway.effects.events[-1]["event"], gateway.effects.events[-1]["reason"]),
                                 ("denied", case))
                clock[0] = 0.0


class LiveTests(unittest.TestCase):
    """Guard readiness (a), GATE3_REVIEW finding 6, FINAL_SECURITY_REVIEW S8: a grant held past its expiry, or past its
    step's own time limit, is not live, so an overdue worker's next effect is refused in enforce mode, never granted."""

    def _granted(self, clock, lifetime: float = 0.0):
        from tests.gateways import memory_gateway
        from voice_os.authz import AuthorisationRequest

        gateway = memory_gateway(registry_tier=lambda _name: 0, clock=clock)
        grant = gateway.authorise(AuthorisationRequest(
            owner="runtime", capability="start_agent_job", tier=0, tier_source="registry", arguments={}, summary="",
            seconds=15.0, read_only=False, dry_run=False, effects=frozenset({"spawn"}), lifetime=lifetime)).grant
        return gateway, grant

    def test_a_grant_past_its_expiry_is_not_live(self):
        from unittest import mock

        now = [0.0]
        # A runtime step's request names how long it may take (its tries times its timeout): it expires that long and
        # GRACE after it was made (D11 of the batch's decisions).
        gateway, grant = self._granted(lambda: now[0], lifetime=20.0)
        with mock.patch.object(authgate, "LIMIT", "enforce"), gateway.executing(grant):
            authgate.require("spawn", "agentjobs.Board.start")  # within its time: granted
            now[0] = 20.0 + authgate.GRACE - 1.0
            authgate.require("spawn", "agentjobs.Board.start")  # still within its lifetime and GRACE: granted
            now[0] = 20.0 + authgate.GRACE + 1.0
            with self.assertRaises(authgate.Unauthorised) as refused:
                authgate.require("spawn", "agentjobs.Board.start")
        self.assertNotIsInstance(refused.exception, authgate.Stopped)

    def test_a_grant_whose_request_named_no_lifetime_is_bounded_by_its_block_not_its_expiry(self):
        """C1 of the review of 2026-11-27: a request that names no lifetime (a consent send, a question's action) says
        nothing of how long its block takes, so its expiry (GRACE after it was made) refuses it before its block begins,
        never inside it; Stop and its token still end it there."""
        from unittest import mock

        now = [0.0]
        gateway, grant = self._granted(lambda: now[0])
        with mock.patch.object(authgate, "LIMIT", "enforce"), gateway.executing(grant):
            now[0] = authgate.GRACE + 40.0
            authgate.require("spawn", "agentjobs.Board.start")  # past its expiry, inside its block: granted
            gateway.stop()
            with self.assertRaises(authgate.Stopped):
                authgate.require("spawn", "agentjobs.Board.start")
        late, grant = self._granted(lambda: now[0])
        now[0] += authgate.GRACE + 1.0
        with self.assertRaises(authgate.Unauthorised):
            with late.executing(grant):
                self.fail("a grant past its expiry began its block")

    def test_a_grant_past_its_step_s_own_time_limit_is_not_live_and_a_stop_of_its_token_is_stop(self):
        from unittest import mock

        for answer, raised in (("timed_out", authgate.Unauthorised), (True, authgate.Stopped)):
            with self.subTest(answer=answer):
                said: list[object] = [False]
                gateway, grant = self._granted(lambda: 0.0)
                with mock.patch.object(authgate, "LIMIT", "enforce"), \
                        gateway.executing(grant, stopped=lambda said=said: said[0]):
                    authgate.require("spawn", "agentjobs.Board.start")
                    said[0] = answer
                    with self.assertRaises(raised) as refused:
                        authgate.require("spawn", "agentjobs.Board.start")
                if raised is authgate.Unauthorised:
                    self.assertNotIsInstance(refused.exception, authgate.Stopped)


class GuardSettingTests(unittest.TestCase):
    """The shipped guard does nothing until the person's config/agent.txt says "effect_guard observe" or "enforce"
    (authgate.LIMIT, report.read_guard): the running Voice OS is never observed or refused by code it was not told to
    run so; the tests raise the limit to the code's own table (tests/conftest.py)."""

    def test_the_shipped_limit_is_off_by_literal(self):
        tree = ast.parse((SRC / "authgate.py").read_text(encoding="utf-8"))
        shipped = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.AnnAssign)
                   and getattr(node.target, "id", "") == "LIMIT" and node.value is not None]
        self.assertEqual(shipped, ["off"])

    def test_the_setting_reads_off_unless_it_says_observe_or_enforce(self):
        import tempfile

        from voice_os.report import read_guard, settings_problem

        cases = {"": "off", "effect_guard observe\n": "observe", "effect-guard: enforce\n": "enforce",
                 "effect_guard on\n": "off", "effect_guard\n": "off",
                 # SEC-3: a line the strict reader refuses closes sharing, and no longer lowers a valid guard line.
                 "autonomy plan\nthis is no setting\neffect_guard enforce\n": "enforce"}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.txt"
            for text, mode in cases.items():
                path.write_text(text, encoding="utf-8")
                with self.subTest(text=text):
                    self.assertEqual(read_guard(path), mode)
            self.assertEqual(read_guard(Path(folder) / "missing.txt"), "off")
            path.write_text("effect_guard enforce\n", encoding="utf-8")
            self.assertEqual(settings_problem(path), "")  # a line the strict reader knows: nothing is CLOSED

    def test_a_guard_value_it_cannot_read_is_a_settings_problem_that_names_the_line(self):
        # SEC-3 (security review, 2026-11-25): "effect_guard enforcee" read as off, and nothing said so anywhere.
        import tempfile

        from voice_os.report import CLOSED, load_settings, read_guard, settings_problem

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.txt"
            for value in ("on", "enforcee", "yes", "", "enforce now"):
                line = f"effect_guard {value}".strip()
                path.write_text(f"autonomy plan\n{line}\n", encoding="utf-8")
                with self.subTest(line=line):
                    problem = settings_problem(path)
                    self.assertIn("line 2", problem)
                    self.assertIn(repr(line), problem)
                    self.assertEqual(load_settings(path), CLOSED)  # read strictly, like any line it cannot read
                    self.assertEqual(read_guard(path), "off")  # the guard is turned on only by a value it can read

    def test_the_limit_caps_what_the_guard_does(self):
        from unittest import mock

        with mock.patch.object(authgate, "MODE", "enforce"):
            for limit, refuses in (("off", False), ("observe", False), ("enforce", True)):
                with self.subTest(limit=limit), mock.patch.object(authgate, "LIMIT", limit):
                    if refuses:
                        with self.assertRaises(authgate.Unauthorised):
                            authgate.require("keys", "desktop.Desktop.key")
                    else:
                        authgate.require("keys", "desktop.Desktop.key")
        with mock.patch.object(authgate, "LIMIT", "enforce"):
            authgate.limit("anything else")
            self.assertEqual(authgate.LIMIT, "off")

    def test_each_composition_root_passes_the_person_s_setting_on(self):
        for where in ("__main__.build_actor", "panel.Panel.__init__", "engine.Engine.__init__"):
            with self.subTest(root=where):
                calls = [ast.unparse(node) for node in ast.walk(_functions()[where]) if isinstance(node, ast.Call)]
                self.assertIn("authgate.limit(guard_setting())", calls)


class StepTwoTests(unittest.TestCase):
    """GATE-3 step 2: what measurement 1 found, each with its fix."""

    def test_a_stop_during_one_model_s_answer_reaches_no_next_request(self):
        # Measurement 1: a Stop that came while one model answered reached the next model's guarded request (its grant
        # ended: not live). CloudModel.ask now meets Stop before every request.
        import dataclasses
        import urllib.error
        from unittest import mock

        from voice_os.cancel import CancelToken, Cancelled
        from voice_os.llm import PROVIDERS, Budget, CloudModel

        token = CancelToken()
        sent: list[str] = []

        def opener(request: object, timeout: float) -> object:
            sent.append("request")
            token.cancel()  # Stop comes while the first model answers, and it answers "busy"
            raise urllib.error.HTTPError("https://example.invalid", 429, "busy", {}, None)  # type: ignore[arg-type]

        provider = dataclasses.replace(PROVIDERS[0], fallbacks=("the-next-model",))
        model = CloudModel(provider, environ={provider.key_env: "k"}, opener=opener)
        guarded: list[dict[str, str]] = []
        with (granted("cloud_send"), mock.patch.object(authgate, "witness", guarded.append),
              self.assertRaises(Cancelled)):  # the send's own grant, as a consented request holds it
            model.ask("x", budget=Budget(cancel=token))
        self.assertEqual(sent, ["request"])
        self.assertEqual([record["where"] for record in guarded].count("llm.CloudModel._ask_model"), 1)

    def test_the_recorder_names_a_folder_relative_write_and_the_null_device(self):
        import os

        from tests.guard_recorder import Recorder, _relative_to_a_folder

        self.assertTrue(_relative_to_a_folder("os.remove", ("name", 5)))
        self.assertFalse(_relative_to_a_folder("os.remove", ("name", -1)))  # no dir_fd: -1 in the audit event
        self.assertTrue(_relative_to_a_folder("os.rename", ("a", "b", -1, 7)))
        self.assertFalse(_relative_to_a_folder("open", ("name", "w", 0)))
        self.assertEqual(Recorder("/nowhere/")._place(os.devnull), "devnull")


class ObserveContainmentTests(unittest.TestCase):
    """The GATE-3 review's conditions 2, 3 and 5 (finding 2, 3 and 8): observe mode never waits on the effect's path,
    never crowds the approvals history out, and nothing of the guard's own can fail an effect."""

    def _gateway(self, folder: str):
        from tests.gateways import memory_gateway
        from voice_os.approvals import Broker

        return memory_gateway(approvals=Broker(trail=Path(folder) / "approvals.jsonl"))

    @staticmethod
    def _held(folder: str, *names: str) -> list[int]:
        """The locks of ``names`` (files in ``folder``), taken as another writer would hold them."""
        import fcntl
        import os

        held = []
        for name in names:
            descriptor = os.open(Path(folder) / f"{name}.lock", os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            held.append(descriptor)
        return held

    @staticmethod
    def _free(held: list[int]) -> None:
        import fcntl
        import os

        for descriptor in held:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def test_an_observation_never_waits_for_a_lock_and_is_written_by_the_next_one_that_gets_it(self):
        import json
        import tempfile
        import time
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            gateway = self._gateway(folder)
            held = self._held(folder, "approvals.jsonl", GUARD_FILE)
            try:
                with mock.patch.object(authgate, "LIMIT", "observe"):
                    began = time.monotonic()
                    for _call in range(10):
                        authgate.require("keys", "desktop.Desktop.key")
                    took = time.monotonic() - began
            finally:
                self._free(held)
            path = Path(folder) / GUARD_FILE
            kept = path.exists()
            with mock.patch.object(authgate, "LIMIT", "observe"):
                authgate.require("pointer", "desktop.Desktop.click")
            lines = [json.loads(line) for line in path.read_text().splitlines()]
        del gateway
        # One try of the lock each, never TRAIL_LOCK_WAIT (0.2 s) per call: ten calls took far less than one wait.
        self.assertLess(took, 0.1)
        self.assertFalse(kept)
        self.assertEqual([line["where"] for line in lines], ["desktop.Desktop.key"] * 10 + ["desktop.Desktop.click"])

    def test_stop_is_not_held_up_by_observations_while_the_trail_locks_are_held(self):
        # The review's finding 3: a pipeline starts a step's job under Pipelines._lock, which Stop's
        # Pipelines.stop_all takes too; two observations there (a start's spawn and cloud_send with no grant) each
        # waited up to TRAIL_LOCK_WAIT for the trail's lock, so Stop waited with them, on the window's thread.
        import gc
        import tempfile
        import threading
        import time
        from types import SimpleNamespace
        from unittest import mock

        from voice_os import agentpipes

        with tempfile.TemporaryDirectory() as folder:
            gateway = self._gateway(folder)
            pipes = agentpipes.Pipelines(SimpleNamespace(folder=Path(folder) / "jobs", persist=False))  # type: ignore[arg-type]
            inside, took = threading.Event(), []

            def a_step_starts() -> None:
                with pipes._lock:
                    inside.set()
                    authgate.require("spawn", "agentjobs.Board.start")
                    authgate.require("cloud_send", "agentjobs.Board.start")

            held = self._held(folder, "approvals.jsonl", GUARD_FILE)
            collecting = gc.isenabled()
            gc.disable()  # a collector pause is not the guard's cost (decisions entry 2)
            try:
                with mock.patch.object(authgate, "LIMIT", "observe"):
                    step = threading.Thread(target=a_step_starts)
                    step.start()
                    self.assertTrue(inside.wait(5))
                    began = time.monotonic()
                    pipes.stop_all()
                    took.append(time.monotonic() - began)
                    step.join(5)
            finally:
                if collecting:
                    gc.enable()
                self._free(held)
        del gateway
        self.assertLess(took[0], 0.1)  # it was at least 2 x TRAIL_LOCK_WAIT = 0.4 s

    def test_the_approvals_trail_keeps_its_retention(self):
        # The review's finding 2: observations shared state/approvals.jsonl, so 1,600-2,200 of them left no older
        # approval record. Now the guard's own file rotates at its own limit, and the trail keeps every line.
        import tempfile
        from unittest import mock

        from voice_os import approvals

        with tempfile.TemporaryDirectory() as folder:
            gateway = self._gateway(folder)
            trail = Path(folder) / "approvals.jsonl"
            gateway.broker.note("revoked", owner="runtime", capability="open_app", tier=1)
            before = trail.read_bytes()
            with mock.patch.object(authgate, "LIMIT", "observe"), mock.patch.object(approvals, "TRAIL_LIMIT", 2_000):
                for _call in range(40):
                    authgate.require("keys", "desktop.Desktop.key")
            self.assertEqual(trail.read_bytes(), before)
            self.assertFalse(trail.with_suffix(".old.jsonl").exists())
            observed = Path(folder) / GUARD_FILE
            self.assertTrue(observed.with_suffix(".old.jsonl").exists())
            self.assertLessEqual(observed.stat().st_size, 2_000 + 400)
        del gateway

    def test_the_observe_branch_never_fails_an_effect(self):
        # The review's finding 8 / condition 5: building the record, the witness, the observer and the liveness check
        # are each contained; only enforce mode's refusal ever comes out of require.
        from unittest import mock

        from tests.gateways import memory_gateway

        def fails(*_args: object, **_kwargs: object) -> bool:
            raise RuntimeError("the guard's own failure")

        for name in ("observer", "observation", "witness"):
            with self.subTest(raising=name):
                with mock.patch.object(authgate, name, fails), mock.patch.object(authgate, "LIMIT", "observe"):
                    authgate.require("keys", "desktop.Desktop.key")  # goes on
                with mock.patch.object(authgate, name, fails), mock.patch.object(authgate, "MODE", "enforce"):
                    with self.assertRaises(authgate.Unauthorised):
                        authgate.require("keys", "desktop.Desktop.key")
        from voice_os.authz import AuthorisationRequest

        gateway = memory_gateway(registry_tier=lambda _name: 0)
        grant = gateway.authorise(AuthorisationRequest(
            owner="runtime", capability="open_app", tier=0, tier_source="registry", arguments={}, summary="",
            seconds=15.0, read_only=False, dry_run=False, effects=frozenset({"keys"}))).grant
        token = authgate._CURRENT.set(authgate._Held(grant, frozenset({"keys"}), fails, fails))
        try:
            with self.subTest(raising="live"):
                with mock.patch.object(authgate, "LIMIT", "observe"):
                    authgate.require("keys", "desktop.Desktop.key")  # a check that cannot answer: not live, goes on
                with mock.patch.object(authgate, "MODE", "enforce"), self.assertRaises(authgate.Unauthorised):
                    authgate.require("keys", "desktop.Desktop.key")
        finally:
            authgate._CURRENT.reset(token)
