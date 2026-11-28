"""Every open is planned, checked, verified, and logged."""

from __future__ import annotations

import ast
import os
import signal
import subprocess
import tempfile
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os.apps import APPS
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.engine import Engine
from voice_os.parse import parse
from voice_os.policy import gate
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, Capability, tier_for
from voice_os.runtime import Runtime
from voice_os.session import Session
from voice_os.task import Step, Task
from tests.test_m1 import Desk

# The contract every capability states (voice_os.contracts); these fakes only stand in for one.
FAKE_CONTRACT = {"verify_level": "self_reported", "method": "read", "target_kind": "none",
                 "expects": "The fake step says what it did.", "effects": frozenset(),
                 "category": "search-information", "rollback": "", "reversible": "yes"}

ROOT = Path(__file__).resolve().parents[1]


def step(capability: str, arguments: dict, *, retry_limit: int = 0, idempotent: bool = True) -> Step:
    return Step(
        id=capability,
        capability=capability,
        arguments=arguments,
        expects="checked",
        timeout_s=2,
        retry_limit=retry_limit,
        idempotent=idempotent,
        recovery="Stop and say what failed.",
        on_cancel="Do not start the next step.",
    )


class PolicyTests(unittest.TestCase):
    def test_tiers_are_computed_in_code(self):
        self.assertEqual(tier_for("inspect_active_window", {}, CAPABILITIES), 0)
        self.assertEqual(tier_for("launch_application", {"app": "mousepad"}, CAPABILITIES), 1)
        self.assertEqual(tier_for("shell", {"command": "ls"}, CAPABILITIES), None)
        self.assertEqual(tier_for("launch_application", {"app": "mousepad", "sudo": "1"}, CAPABILITIES), 4)
        self.assertEqual(gate(0, read_only=True, dry_run=False), "allow")
        self.assertEqual(gate(1, read_only=True, dry_run=False), "block")
        self.assertEqual(gate(1, read_only=False, dry_run=True), "preview")
        self.assertEqual(gate(2, read_only=False, dry_run=False), "confirm")
        self.assertEqual(gate(3, read_only=False, dry_run=False), "confirm_echo")
        self.assertEqual(gate(4, read_only=False, dry_run=False), "block")


class RuntimeTests(unittest.TestCase):
    def test_unknown_capability_is_rejected_even_if_the_task_claims_tier_zero(self):
        runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
        task = Task("t", "Run a shell.", 0, [step("shell", {"command": "ls"})])
        self.assertEqual(runtime.execute(task), "I cannot do that.")
        self.assertEqual(runtime.audit.records[-1]["verified"], False)
        self.assertEqual(runtime.audit.records[-1]["evidence"], "unknown capability")

    def test_privileged_argument_is_blocked(self):
        spawned = []
        runtime = Runtime(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv), gateway=memory_gateway())
        task = Task("t", "Open Mousepad.", 0, [step("launch_application", {"app": "mousepad", "sudo": "1"})])
        self.assertEqual(runtime.execute(task), "I cannot do that.")
        self.assertEqual(spawned, [])

    def test_tier_two_waits_for_approve_and_yes_does_not_count(self):
        calls = []

        def run(arguments, _ctx):
            calls.append(arguments["text"])
            return "Saved."

        def verify(_arguments, _ctx, said):
            return said == "Saved.", "saved"

        capability = Capability(
            "save_note", 2, 2.0, 0, False, frozenset({"text"}), run, verify, **FAKE_CONTRACT)
        now = {"t": 0.0}
        runtime = Runtime(
            Desk(),
            CancelToken(),
            capabilities={**CAPABILITIES, "save_note": capability},
            clock=lambda: now["t"], gateway=memory_gateway())
        task = Task("note", "save the note", 2, [step("save_note", {"text": "hello"})])
        self.assertEqual(runtime.execute(task), "Say approve to save the note.")
        self.assertEqual(calls, [])
        self.assertEqual(runtime.approve("yes"), "Say approve or reject.")
        self.assertEqual(calls, [])
        self.assertEqual(runtime.approve("approve"), "Saved.")
        self.assertEqual(calls, ["hello"])
        self.assertTrue(runtime.audit.records[-1]["verified"])
        self.assertEqual(runtime.audit.records[-1]["approval"], "spoken")

    def test_approval_expires(self):
        calls = []
        capability = Capability(
            "save_note",
            2,
            2.0,
            0,
            False,
            frozenset({"text"}),
            lambda arguments, _ctx: calls.append(arguments) or "Saved.",
            lambda _a, _c, said: (said == "Saved.", "saved"), **FAKE_CONTRACT)
        now = {"t": 0.0}
        runtime = Runtime(
            Desk(),
            CancelToken(),
            capabilities={"save_note": capability},
            clock=lambda: now["t"], gateway=memory_gateway())
        runtime.execute(Task("note", "save the note", 2, [step("save_note", {"text": "hello"})]))
        now["t"] = 16
        self.assertEqual(runtime.approve("approve"), "That approval expired.")
        self.assertEqual(calls, [])

    def test_tier_three_needs_the_echo_phrase(self):
        calls = []
        capability = Capability(
            "submit_form",
            3,
            2.0,
            0,
            False,
            frozenset({"form"}),
            lambda arguments, _ctx: calls.append(arguments["form"]) or "Submitted.",
            lambda _a, _c, said: (said == "Submitted.", "submitted"), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"submit_form": capability}, gateway=memory_gateway())
        said = runtime.execute(Task("send", "submit the form", 3, [step("submit_form", {"form": "job"})]))
        self.assertEqual(said, "Say approve submit to submit the form.")
        self.assertEqual(runtime.approve("approve"), "Say approve submit.")
        self.assertEqual(calls, [])
        self.assertEqual(runtime.approve("approve submit"), "Submitted.")
        self.assertEqual(calls, ["job"])

    def test_reject_does_not_run(self):
        calls = []
        capability = Capability(
            "save_note",
            2,
            2.0,
            0,
            False,
            frozenset({"text"}),
            lambda arguments, _ctx: calls.append(1) or "Saved.",
            lambda _a, _c, said: (True, "saved"), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"save_note": capability}, gateway=memory_gateway())
        runtime.execute(Task("note", "save the note", 2, [step("save_note", {"text": "hello"})]))
        self.assertEqual(runtime.reject(), "Rejected.")
        self.assertEqual(runtime.approve("approve"), "There is nothing to approve.")
        self.assertEqual(calls, [])

    def test_cancel_stops_the_next_step(self):
        desk = Desk()
        token = CancelToken()
        spawned = []
        processes = []

        def spawn(argv):
            spawned.append(tuple(argv))
            token.cancel()
            proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
            processes.append(proc)
            return proc

        runtime = Runtime(desk, token, spawn=spawn, gateway=memory_gateway())
        task = Task(
            "two",
            "Open two apps.",
            1,
            [
                step("launch_application", {"app": "mousepad"}),
                step("launch_application", {"app": "terminal"}),
            ],
        )
        try:
            self.assertEqual(runtime.execute(task), "Stopped. It may have taken effect.")
            self.assertEqual(spawned, [APPS["mousepad"].launch])
            self.assertEqual(desk.activated, [])
            # The Mousepad that started stays running (REQ-P7-001.3); only the steps after it are stopped.
            with self.assertRaises(subprocess.TimeoutExpired):
                processes[0].wait(timeout=0.5)
        finally:
            for proc in processes:
                if proc.poll() is None:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)

    def test_a_failed_focus_retries_once(self):
        desk = Desk()
        desk.add("mousepad", "Mousepad", 10, 10)
        calls = {"n": 0}

        def activate(wid):
            calls["n"] += 1
            if calls["n"] == 1:
                desk.activated.append(wid)
                desk.active = Window(1, "Other", "other")
                return
            Desk.activate(desk, wid)

        desk.activate = activate
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("mousepad", "Untitled - Mousepad", 900, 700)
            return None

        runtime = Runtime(desk, CancelToken(), spawn=spawn, gateway=memory_gateway())
        said = runtime.command("open mousepad")
        self.assertEqual(said, "Mousepad is open.")
        self.assertEqual(calls["n"], 2)
        self.assertEqual(len(spawned), 1)
        self.assertTrue(runtime.audit.records[-1]["verified"])

    def test_timeout_cancels_before_the_next_step(self):
        tokens, ran = [], []

        def run(_arguments, ctx):
            tokens.append(ctx.cancel)
            while True:
                ctx.cancel.check()
                time.sleep(0.05)

        capability = Capability("wait", 1, 0.15, 0, False, frozenset(), run, lambda *_: (False, "no"), **FAKE_CONTRACT)
        later = Capability("later", 0, 2.0, 0, True, frozenset(), lambda *_: ran.append("later") or "Ran.",
                           lambda *_: (True, "ran"), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"wait": capability, "later": later}, gateway=memory_gateway())
        started = time.monotonic()
        said = runtime.execute(Task("wait", "Wait.", 1, [step("wait", {}), step("later", {})]))
        elapsed = time.monotonic() - started
        self.assertEqual(said, "That timed out.")
        self.assertLess(elapsed, 0.8)
        # The timed-out step's own token is cancelled, which ends its work, and the next step never runs. Since Phase 8
        # (task 9) the utterance's token is not: the spoken reply and the rest of the utterance go on.
        self.assertTrue(tokens[0].cancelled)
        self.assertEqual(ran, [])
        self.assertFalse(runtime.cancel.cancelled)
        self.assertFalse(runtime.audit.records[-1]["verified"])


class VoiceTests(unittest.TestCase):
    def test_focus_does_not_launch(self):
        spawned = []
        actor = Actor(Desk(), CancelToken(), spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("focus mousepad"), "Mousepad is not open.")
        self.assertEqual(spawned, [])
        self.assertEqual(parse("please focus the terminal").extra["mode"], "focus")

    def test_read_only_refuses_to_open_and_allows_the_title(self):
        desk = Desk()
        desk.active = Window(4, "Notes", "mousepad")
        spawned = []
        actor = Actor(desk, CancelToken(), read_only=True, spawn=lambda argv: spawned.append(argv), effects=memory_log())
        self.assertEqual(actor.accept("open mousepad"), "Read only mode will not open Mousepad.")
        self.assertEqual(spawned, [])
        self.assertEqual(actor.accept("read the screen"), "The window is Notes.")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_plan_and_log_are_spoken(self):
        desk = Desk()
        spawned = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("mousepad", "Untitled - Mousepad", 900, 700)
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("show the plan"), "There is no plan.")
        self.assertEqual(actor.accept("open the text editor"), "Mousepad is open.")
        self.assertIn("Open Mousepad", actor.accept("show the plan"))
        self.assertIn("verified", actor.accept("show the plan"))
        self.assertIn("launch_application", actor.accept("show the log"))

    def test_engine_read_only_does_not_touch_the_desktop(self):
        class Exploding:
            def windows_by_class(self, _cls):
                raise AssertionError("desktop used")

            def windows_by_name(self, _token):
                raise AssertionError("desktop used")

            def activate(self, _wid):
                raise AssertionError("desktop used")

            def active_window(self):
                raise AssertionError("desktop used")

        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(
                lambda _text: None,
                read_only=True,
                desktop=Exploding(),
                session=Session.load(Path(folder) / "session.json"),
                a11y=None,
                screen=object(), effects=memory_log())
            outcome = engine.handle("computer open mousepad")
        self.assertEqual(outcome.say, "Read only mode will not open Mousepad.")


class AuditTests(unittest.TestCase):
    def test_secrets_are_not_written(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.jsonl"
            log = AuditLog(path)
            log.append(
                {
                    "capability": "launch_application",
                    "arguments": {"app": "mousepad", "password": "hunter2"},
                    "outcome": "Mousepad is open.",
                }
            )
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("hunter2", text)
            self.assertIn("[redacted]", text)
            loaded = AuditLog(path)
            self.assertEqual(loaded.records[-1]["arguments"]["password"], "[redacted]")
            self.assertEqual(loaded.records[-1]["arguments"]["app"], "mousepad")


class IsolationTests(unittest.TestCase):
    def test_runtime_modules_do_not_import_the_network(self):
        for name in ("runtime.py", "registry.py", "policy.py", "audit.py", "task.py", "ptt.py"):
            source = (ROOT / "src" / "voice_os" / name).read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("voice_os.amo", source)
            tree = ast.parse(source)
            modules = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
            for module in modules:
                self.assertNotIn("urllib", module)
                self.assertNotIn("amo", module.split("."))


if __name__ == "__main__":
    unittest.main()
