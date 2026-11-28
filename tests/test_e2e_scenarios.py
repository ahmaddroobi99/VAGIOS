"""AIOS integration certification, Phase 6: Ahmad's ten end-to-end acceptance scenarios, on fakes.

Each scenario drives Voice OS through its public entry points, as the window and ``voice-os listen`` do: an ``Actor``
(or the listen path's ``Engine``) built with fakes, the person's words given to ``Actor.accept`` (``Engine.handle``),
"approve" and "stop" among them, and a fresh cancel token for each utterance, as the window gives one. Each checks
three things: what the person hears (the reply), what changed (in the fakes and the temporary files), and the C2 effect
events the gateway wrote to a temporary ``state/effects.jsonl``, read back from the file on disk: requested,
authorized, attempted, then verified, failed or cancelled.

How each scenario is verified, and what it is not:

- AUTOMATED (fakes): the real actor, parser, runtime, registry capabilities, gateway, approvals broker, effect log,
  file journal, task store and memory store run unchanged; only the desktop, the browser, the program launcher and
  the language model are stand-ins (the fakes the rest of the suite uses).
- SIMULATED: a stand-in takes the place of something only real hardware or a real event gives: the window's Stop
  button (scenario 7 calls what the button calls) and a process killed part way through an effect (scenario 9 keeps
  the state folder as it was on disk at that instant, and a new actor starts on it).
- MANUAL-PENDING, and not claimed here: the microphone, the speakers, the real desktop, the person's real Firefox
  and a real cloud model. docs/HARDWARE_ACCEPTANCE_CHECKLIST.md holds those steps; only Ahmad's answers settle them.

Isolation (``Sandbox``): HOME, the XDG folders, the state folder and config/ (with its agent.txt, written per test)
are temporary; every Voice OS module's path constant and function default under state/ or config/ is pointed into
the sandbox; API-key variables are removed from the environment. A Python audit hook (``sys.addaudithook``) refuses,
and records, every process start and every socket connection or name lookup while a scenario runs, and records every
write outside the sandbox and the run's temporary folder; ``ScenarioCase`` fails a test that made any. The RFC-01 T6
sentinel (tests/gateway_sentinel.py) watches every capability: a run outside ``Gateway.executing`` with its own grant
fails the test. Nothing here opens a window, a browser or a server, calls a model, or touches a live file; the
capability that opens the console's page in a browser (open_console) is never driven.
"""

from __future__ import annotations

import contextlib
import ctypes.util
import importlib
import json
import os
import pkgutil
import shutil
import stat
import sys
import tempfile
import threading
import time
import types
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import voice_os
from voice_os import apps, authgate, authz, filejournal, paths
from voice_os.appcatalog import REMOTE
from voice_os.assistant import Answer
from voice_os.audit import AuditLog, redact
from voice_os.cancel import CancelToken, Cancelled
from voice_os.engine import Engine
from voice_os.ptt import Actor
from voice_os.session import Session

from tests import test_browse, test_dictation, test_m1, test_revision, test_voice_os
from tests.gateway_sentinel import watching

# The suite's own fakes (untyped test code): a desktop of windows, one with an editor's text and clipboard, one with
# Firefox's tabs and address bar, one for the file scenarios, and the listen path's installer and accessibility.
Desk: Any = test_m1.Desk
Editor: Any = test_revision.Editor
BrowserDesk: Any = test_browse.BrowserDesk
FileDesk: Any = test_dictation.Desk
FakeInstaller: Any = test_voice_os.FakeInstaller
NoA11y: Any = test_voice_os.NoA11y

ROOT = Path(__file__).resolve().parents[1]
# Never imported for a scenario: the entry points that start the window, the orb and the command line.
_NOT_LOADED = frozenset({"voice_os.__main__", "voice_os.panel", "voice_os.orb"})
# What a scenario's agent.txt says unless the scenario writes its own: nothing leaves this computer, no motion.
LOCAL_ONLY = ("autonomy auto\nproviders local\ncloud_page_text no\ncloud_command_output no\ncloud_screen_text no\n"
              "cloud_choice_text no\ncloud_files no\nanimate no\npage_fetch no\n")
# Process starts and network use the audit hook refuses (and records).
_PROCESS_EVENTS = frozenset({"subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.fork", "os.forkpty",
                             "os.spawn", "pty.spawn", "webbrowser.open"})
_NETWORK_EVENTS = frozenset({"socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
                             "socket.sendto", "socket.sendmsg"})
# Writes the audit hook checks: the event and the positions of its paths in the event's arguments.
_WRITE_EVENTS: dict[str, tuple[int, ...]] = {
    "os.mkdir": (0,), "os.rename": (0, 1), "os.remove": (0,), "os.rmdir": (0,), "shutil.rmtree": (0,),
    "shutil.move": (1,), "shutil.copyfile": (1,), "os.chmod": (0,), "os.utime": (0,), "os.symlink": (1,),
    "os.link": (1,), "os.truncate": (0,), "sqlite3.connect": (0,),
}
_DIR_FD_AT = {"os.mkdir": 2, "os.remove": 1, "os.rmdir": 1, "os.chmod": 2, "shutil.rmtree": 1}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

_ACTIVE: list[Sandbox] = []  # the sandbox of the scenario that runs now (the audit hook reads it)
_HOOKED: list[bool] = []


def _audit(event: str, arguments: tuple[Any, ...]) -> None:
    if _ACTIVE:
        _ACTIVE[-1].audited(event, arguments)


def _hook() -> None:
    """The audit hook, added once per process (an audit hook cannot be removed); inert outside a scenario."""
    if not _HOOKED:
        sys.addaudithook(_audit)
        _HOOKED.append(True)


def _load_voice_os() -> None:
    """Every top-level module of voice_os but the window's, so each path constant is pointed into the sandbox before
    a scenario imports it lazily."""
    for info in pkgutil.iter_modules(voice_os.__path__, "voice_os."):
        if info.name not in _NOT_LOADED and not info.ispkg:
            importlib.import_module(info.name)


class Sandbox:
    """A temporary HOME, state folder and config/, the guards, and what they saw (``started``, ``connected``,
    ``outside``: each must stay empty)."""

    def __init__(self) -> None:
        self.base = Path(tempfile.mkdtemp(prefix="e2e-"))
        self.home, self.state, self.config = self.base / "home", self.base / "state", self.base / "config"
        for folder in ("Desktop", "Documents", "Downloads", "Pictures"):
            (self.home / folder).mkdir(parents=True)
        shutil.copytree(paths.ROOT / "config", self.config)
        self.agent(LOCAL_ONLY)
        self.started: list[str] = []
        self.connected: list[str] = []
        self.outside: list[str] = []
        self.allowed = (os.path.realpath(self.base), os.path.realpath(tempfile.gettempdir()))
        self._patches: list[Any] = []
        self.live_state = paths.STATE

    def agent(self, text: str) -> None:
        """config/agent.txt of this scenario."""
        (self.config / "agent.txt").write_text(text, encoding="utf-8")

    def remap(self, value: Any) -> Any:
        """``value`` pointed into the sandbox when it is a path under the checkout's state/ or config/ (or a tuple or
        list of them); otherwise ``value`` itself."""
        if isinstance(value, Path):
            for live, temporary in ((paths.STATE, self.state), (paths.ROOT / "config", self.config)):
                if value == live or live in value.parents:
                    return temporary / value.relative_to(live)
            return value
        if isinstance(value, (tuple, list)) and any(isinstance(item, Path) for item in value):
            changed = [self.remap(item) for item in value]
            if any(new is not old for new, old in zip(changed, value, strict=True)):
                return type(value)(changed)
        return value

    def start(self) -> None:
        _load_voice_os()
        keep = {name: value for name, value in os.environ.items()
                if not any(mark in name.upper() for mark in ("API_KEY", "TOKEN", "SECRET", "PASSWORD"))}
        keep.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / ".config"),
                    XDG_DATA_HOME=str(self.home / ".local" / "share"), XDG_CACHE_HOME=str(self.home / ".cache"),
                    XDG_STATE_HOME=str(self.home / ".local" / "state"))
        self._patches.append(mock.patch.dict(os.environ, keep, clear=True))
        for name, module in list(sys.modules.items()):
            if module is None or not (name == "voice_os" or name.startswith("voice_os.")):
                continue
            for attribute, value in list(vars(module).items()):
                new = self.remap(value)
                if new is not value:
                    self._patches.append(mock.patch.object(module, attribute, new))
                self._remap_inside(value, name)
        # The C library's name, as filejournal asks for it, without running ldconfig or a compiler to find it.
        self._patches.append(mock.patch.object(ctypes.util, "find_library",
                                               lambda name: {"c": "libc.so.6"}.get(name)))
        for patch in self._patches:
            patch.start()
        _hook()
        _ACTIVE.append(self)

    def _remap_inside(self, value: Any, module: str) -> None:
        """The defaults of the module's own functions, and its classes' path attributes and method defaults."""
        functions: list[types.FunctionType] = []
        if isinstance(value, types.FunctionType) and value.__module__ == module:
            functions.append(value)
        elif isinstance(value, type) and value.__module__ == module:
            for attribute, member in list(vars(value).items()):
                inner = getattr(member, "__func__", member)
                if isinstance(inner, types.FunctionType):
                    functions.append(inner)
                elif self.remap(member) is not member:
                    self._patches.append(mock.patch.object(value, attribute, self.remap(member)))
        for function in functions:
            if function.__defaults__ and any(self.remap(item) is not item for item in function.__defaults__):
                self._patches.append(mock.patch.object(
                    function, "__defaults__", tuple(self.remap(item) for item in function.__defaults__)))
            if function.__kwdefaults__ and any(self.remap(item) is not item
                                               for item in function.__kwdefaults__.values()):
                self._patches.append(mock.patch.object(
                    function, "__kwdefaults__",
                    {key: self.remap(item) for key, item in function.__kwdefaults__.items()}))

    def stop(self) -> None:
        if self in _ACTIVE:
            _ACTIVE.remove(self)
        for patch in reversed(self._patches):
            patch.stop()
        self._patches.clear()
        shutil.rmtree(self.base, ignore_errors=True)

    # -- the audit hook

    def audited(self, event: str, arguments: tuple[Any, ...]) -> None:
        if event in _PROCESS_EVENTS:
            self.started.append(f"{event} {arguments[:2]!r}")
            raise PermissionError(f"e2e scenarios start no process: {event} {arguments[:2]!r}")
        if event in _NETWORK_EVENTS:
            self.connected.append(f"{event} {arguments[1:3]!r}")
            raise OSError(f"e2e scenarios make no connection: {event}")
        if event == "open":
            path, mode, flags = (list(arguments) + [None, None, None])[:3]
            writes = (isinstance(mode, str) and any(mark in mode for mark in "wax+")) or (
                isinstance(flags, int) and bool(flags & _WRITE_FLAGS))
            if writes:
                self._check(event, path, None)
        elif event in _WRITE_EVENTS:
            at = _DIR_FD_AT.get(event)
            folder = arguments[at] if at is not None and at < len(arguments) else None
            for index in _WRITE_EVENTS[event]:
                if index < len(arguments):
                    self._check(event, arguments[index], folder)

    def _check(self, event: str, path: Any, folder: Any) -> None:
        if isinstance(path, int) or path is None:
            return
        try:
            text = os.fsdecode(path)
        except TypeError:
            return
        if event == "sqlite3.connect" and (text in {"", ":memory:"} or "mode=memory" in text):
            return
        if text == os.devnull or "__pycache__" in text:
            return
        if isinstance(folder, int) and not os.path.isabs(text):
            with contextlib.suppress(OSError):
                text = os.path.join(os.readlink(f"/proc/self/fd/{folder}"), text)
        resolved = os.path.realpath(text)
        if not any(resolved == root or resolved.startswith(root + os.sep) for root in self.allowed):
            self.outside.append(f"{event} {resolved}")


def _effects(path: Path) -> list[dict[str, Any]]:
    """The events in the effect log file, one JSON object per line, read from the disk."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="ascii").splitlines() if line.strip()]


def _by_action(events: list[dict[str, Any]], capability: str | None = None,
               owner: str | None = None) -> dict[str, list[str]]:
    """The event names of each action (correlation id), in the order written."""
    found: dict[str, list[str]] = {}
    for event in events:
        if (capability is None or event["capability"] == capability) and (owner is None or event["owner"] == owner):
            found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
    return found


def _robotics(home: Path) -> dict[str, Path]:
    """Three notes about robotics in the person's folders (the files "organize my robotics notes" finds)."""
    made = {"ideas": home / "Desktop" / "robotics ideas.txt", "plan": home / "Downloads" / "Robotics_Plan.md",
            "log": home / "Documents" / "old" / "robotics log.txt"}
    for name, path in made.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
    return made


FULL = ["requested", "authorized", "attempted", "completed", "verified"]
_DECIDED = {"authorized", "denied"}
_ENDS = {"completed", "failed", "cancelled", "recovered_unknown"}


class ScenarioCase(unittest.TestCase):
    """One scenario's sandbox, guards and helpers; the checks every scenario ends with."""

    def setUp(self) -> None:
        # E2E_EVIDENCE=<folder>: each test's replies, effect events and approvals trail are written there as JSON
        # once its sandbox is gone (the evidence of a certification run); unset, nothing is written.
        self.evidence: dict[str, Any] = {}
        self.addCleanup(self._write_evidence, os.environ.get("E2E_EVIDENCE", ""))
        self.box = Sandbox()
        self.box.start()
        self.addCleanup(self.box.stop)
        sentinel = contextlib.ExitStack()
        self.sentinel = sentinel.enter_context(watching())
        self.addCleanup(sentinel.close)
        self.heard: list[tuple[str, str]] = []
        self.spawned: list[tuple[str, ...]] = []
        self.addCleanup(self._guards_held)
        self.addCleanup(self._collect_evidence)

    def _collect_evidence(self) -> None:
        self.evidence = {"test": self.id(), "doc": (self._testMethodDoc or "").split("\n")[0], "heard": self.heard,
                         "spawned": self.spawned, "effects": self.events(), "trail": self.trail(),
                         "guards": {"processes": self.box.started, "connections": self.box.connected,
                                    "writes_outside": self.box.outside, "t6": self.sentinel.violations,
                                    "t6_calls": self.sentinel.calls}}

    def _write_evidence(self, folder: str) -> None:
        if folder and self.evidence:
            target = Path(folder) / f"{self.id().rsplit('.', 2)[-2]}.{self._testMethodName}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(self.evidence, indent=1, default=str), encoding="utf-8")

    def _guards_held(self) -> None:
        self.assertEqual(self.box.started, [], "a scenario tried to start a process")
        self.assertEqual(self.box.connected, [], "a scenario tried to connect")
        self.assertEqual(self.box.outside, [], "a scenario wrote outside its sandbox")
        self.assertEqual(self.sentinel.violations, [], "a capability ran outside its own grant (RFC-01 T6)")

    # -- building and talking

    @property
    def effects_file(self) -> Path:
        return self.box.state / authgate.EFFECTS_FILE

    def actor(self, desk: Any, **options: Any) -> Actor:
        """An actor composed as the window composes it, over the sandbox's state folder: the effect log, the approvals
        trail, the audit log, the task store and the memory store are files there, and its home is the sandbox's."""
        state = self.box.state
        actor = Actor(desk, CancelToken(), effects=authgate.EffectLog(self.effects_file, redact=redact),
                      audit=AuditLog(state / "audit.jsonl"), approvals_log=state / "approvals.jsonl",
                      tasks=state / "tasks.sqlite3", context=state / "context.sqlite3",
                      **{"spawn": self.spawn_on(desk), **options})
        runtime: Any = actor.runtime
        runtime.home = self.box.home
        runtime.fileops_dir = state / "fileops"  # never the checkout's state/fileops (the live journal, D-10)
        actor.notify = lambda text: self.heard.append(("(notice)", text))
        return actor

    def spawn_on(self, desk: Any) -> Callable[[Any], None]:
        """A stand-in for starting a program: the program's window appears on the fake desktop."""
        windows = {"mousepad": ("mousepad", "Untitled 1 - Mousepad"),
                   "firefox": ("firefox", "New Tab — Mozilla Firefox"),
                   "xfce4-terminal": ("xfce4-terminal", "Voice OS terminal")}

        def spawn(argv: Any) -> None:
            self.spawned.append(tuple(argv))
            if argv[0] in windows and hasattr(desk, "add"):
                desk.add(*windows[argv[0]])

        return spawn

    def say(self, actor: Actor, words: str) -> str:
        """One utterance, as the window takes it: a fresh cancel token, then the actor's reply (what is heard)."""
        actor.use_cancel(CancelToken())
        said = actor.accept(words)
        self.heard.append((words, said))
        return said

    def events(self) -> list[dict[str, Any]]:
        return _effects(self.effects_file)

    def trail(self) -> list[tuple[str, str]]:
        path = self.box.state / "approvals.jsonl"
        if not path.exists():
            return []
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return [(str(row["event"]), str(row.get("capability", ""))) for row in rows]

    def files(self) -> list[str]:
        return sorted(str(path.relative_to(self.box.home)) for path in self.box.home.rglob("*") if path.is_file())

    # -- the C2 checks every scenario makes

    def check_log(self, events: list[dict[str, Any]], *, open_ok: frozenset[str] = frozenset()) -> None:
        """The contract of every event, the writer's order, and each action's lifecycle: a decision recorded for every
        request, an effect only after a grant, an end for every attempt (``open_ok`` may still be running), a proof
        only after a run that returned, and no two ends of one try."""
        self.assertTrue(events, "no effect event was written")
        last: dict[tuple[object, object], int] = {}
        for event in events:
            self.assertEqual(event["schema"], authz.EFFECT_EVENT_SCHEMA)
            self.assertTrue(authz.conforms(event), event)
            writer = (event["pid"], event["run"])
            self.assertGreater(event["seq"], last.get(writer, 0), "an event out of its writer's order")
            last[writer] = event["seq"]
            self.assertNotEqual(event["capability"], "open_console")
        _outcomes, conflicts = authz.outcomes(events)
        self.assertEqual(conflicts, {})
        for correlation, names in _by_action(events).items():
            with self.subTest(action=correlation, events=names):
                self.assertEqual(names[0], "requested")
                self.assertTrue(_DECIDED & set(names), "a request with no decision recorded")
                if "attempted" in names:
                    self.assertIn("authorized", names[:names.index("attempted")])
                    ended = _ENDS & set(names[names.index("attempted"):])
                    self.assertTrue(ended or correlation in open_ok, "an attempt with no end")
                for proof in ("verified", "verification_failed"):
                    if proof in names:
                        self.assertTrue({"completed", "cancelled"} & set(names[:names.index(proof)]))

    def outcome(self, events: list[dict[str, Any]], correlation: str) -> str:
        return authz.outcomes(events)[0][correlation]

    def only_action(self, events: list[dict[str, Any]], capability: str,
                    owner: str = "runtime") -> tuple[str, list[str]]:
        actions = _by_action(events, capability, owner)
        self.assertEqual(len(actions), 1, actions)
        return next(iter(actions.items()))

    def event(self, events: list[dict[str, Any]], correlation: str, name: str) -> dict[str, Any]:
        found = [event for event in events if event["correlation_id"] == correlation and event["event"] == name]
        self.assertEqual(len(found), 1, f"{name} of {correlation}")
        return found[0]


class SandboxTests(ScenarioCase):
    """The harness itself (not a scenario): the guards see what they are for, and nothing points at a live file."""

    def test_no_voice_os_path_points_at_the_checkout_s_state_or_config(self) -> None:
        live = (paths.ROOT / "state", paths.ROOT / "config")

        def is_live(value: Any) -> bool:
            return isinstance(value, Path) and any(value == root or root in value.parents for root in live)

        found = []
        for name, module in list(sys.modules.items()):
            if module is None or not name.startswith("voice_os"):
                continue
            for attribute, value in vars(module).items():
                if is_live(value):
                    found.append(f"{name}.{attribute}")
                if isinstance(value, types.FunctionType) and any(is_live(item) for item in value.__defaults__ or ()):
                    found.append(f"{name}.{attribute}()")
        self.assertEqual(found, [])
        self.assertEqual(paths.STATE, self.box.state)
        self.assertEqual(Path.home(), self.box.home)
        self.assertTrue(Path(voice_os.__file__).resolve().is_relative_to(ROOT), "testing another tree's code")

    def test_the_guards_refuse_a_process_and_a_connection_and_see_a_write_outside(self) -> None:
        import socket
        import subprocess

        with self.assertRaises(PermissionError):
            subprocess.run(["true"], check=False)
        with self.assertRaises(OSError), socket.socket() as connection:
            connection.connect(("127.0.0.1", 9))
        outside = ROOT / "e2e-guard-probe.txt"
        with contextlib.suppress(OSError):
            self.box.audited("open", (str(outside), "w", 0))  # what open() would report, without writing it
        self.assertEqual((len(self.box.started), len(self.box.connected), self.box.outside),
                         (1, 1, [f"open {outside}"]))
        self.box.started.clear()
        self.box.connected.clear()
        self.box.outside.clear()
        self.assertFalse(outside.exists())


class Scenario01VoiceCommandToVerifiedOSAction(ScenarioCase):
    def test_open_mousepad_is_launched_focused_verified_and_recorded(self) -> None:
        """Scenario 1, voice command to verified OS action. AUTOMATED (fakes): a fake desktop whose program launcher
        opens the window; the real actor, parser, registry capability (launch_application), gateway and effect log."""
        desk = Desk()
        actor = self.actor(desk)
        self.assertEqual(self.say(actor, "open mousepad"), "Mousepad is open.")
        self.assertEqual(self.spawned, [apps.APPS["mousepad"].launch])
        self.assertEqual((desk.active.cls, desk.active.title), ("mousepad", "Untitled 1 - Mousepad"))
        events = self.events()
        self.check_log(events)
        correlation, names = self.only_action(events, "launch_application")
        self.assertEqual(names, FULL)
        authorized = self.event(events, correlation, "authorized")
        self.assertEqual((authorized["tier"], authorized["approval"], authorized["reason"]), (1, "auto", "ok"))
        verified = self.event(events, correlation, "verified")
        self.assertEqual((verified["verification"], verified["verify_level"]), ("proved", "effect"))
        self.assertEqual(self.outcome(events, correlation), "verified")
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

        # A program that is not on the allowlist is refused by the words alone: nothing starts, nothing is attempted.
        self.assertEqual(self.say(actor, "open anydesk"), REMOTE)
        self.assertEqual(len(self.spawned), 1)
        self.assertEqual([event["event"] for event in self.events()].count("attempted"), 1)

    def test_the_listen_path_opens_mousepad_through_its_one_gateway(self) -> None:
        """Scenario 1 on the listen path (``voice-os listen``: Engine.handle with its wake word). AUTOMATED (fakes):
        the program launcher is a stand-in that opens the window on the fake desktop."""
        desk = Desk()
        heard: list[str] = []
        engine = Engine(heard.append, desktop=desk, session=Session.load(self.box.state / "session.json"),
                        installer=FakeInstaller(), a11y=NoA11y(), screen=None,
                        effects=authgate.EffectLog(self.effects_file, redact=redact),
                        approvals_log=self.box.state / "approvals.jsonl",
                        audit=AuditLog(self.box.state / "audit.jsonl"))
        with mock.patch.object(apps, "_default_spawn", self.spawn_on(desk)):
            self.assertTrue(engine.handle("good morning").ignore)  # no wake word: not for Voice OS
            said = engine.handle("computer open mousepad").say
        self.heard += [("good morning", "(ignored: no wake word)"), ("computer open mousepad", said)]
        self.assertEqual(said, "Mousepad is open.")
        self.assertEqual(self.spawned, [apps.APPS["mousepad"].launch])
        self.assertEqual(desk.active.cls, "mousepad")
        events = self.events()
        self.check_log(events)
        correlation, names = self.only_action(events, "launch_application")
        self.assertEqual(names, FULL)
        self.assertEqual(self.outcome(events, correlation), "verified")


class Scenario02VoiceDrivenEditorOperation(ScenarioCase):
    def test_dictate_read_back_then_an_approved_revision_in_mousepad(self) -> None:
        """Scenario 2, voice-driven editor operation. AUTOMATED (fakes): a fake Mousepad holding its text and the
        clipboard; dictation is typed and read back by the writer, and a revision is previewed, then replaced only
        after "approve", under the gateway's spoken grant."""
        desk = Editor()
        actor = self.actor(desk)
        self.assertEqual(self.say(actor, "open mousepad"), "Mousepad is open.")
        wid = desk.active.id
        self.assertEqual(self.say(actor, "start writing"), "Writing in Mousepad.")
        self.assertEqual(self.say(actor, "write hello world period"), "Wrote that.")
        self.assertEqual(desk.body[wid], "Hello world.")
        self.assertEqual(self.say(actor, "read that"), "Hello world.")
        self.assertEqual(desk.clip, "secret-clipboard")  # the read-back put the clipboard back
        self.assertEqual(self.say(actor, "stop writing"), "Stopped writing.")

        desk.body[wid] = "hello  NASA . i work here"  # the person types a draft of their own
        preview = self.say(actor, "proofread that")
        self.assertEqual(preview, "Revision preview: Hello NASA. I work here Say approve within 15 seconds, or reject.")
        self.assertEqual(desk.body[wid], "hello  NASA . i work here")  # nothing changes before approve
        self.assertIn("Replaced", self.say(actor, "approve"))
        self.assertEqual(desk.body[wid], "Hello NASA. I work here")

        events = self.events()
        self.check_log(events)
        _typed, names = self.only_action(events, "type_text", owner="writer")
        self.assertEqual(names, FULL)
        replaced, names = self.only_action(events, "replace_text", owner="writer")
        self.assertEqual(names, FULL)
        authorized = self.event(events, replaced, "authorized")
        self.assertEqual((authorized["tier"], authorized["reason"]), (2, "spoken"))
        self.assertEqual(self.event(events, replaced, "requested")["verdict"], "confirm")
        self.assertEqual(self.outcome(events, replaced), "verified")
        self.assertEqual(self.trail(), [("requested", "replace_text"), ("granted", "replace_text")])
        # The draft's words reach no record (C2-10, C2-12): neither the effect log nor the audit log holds them.
        for name in (authgate.EFFECTS_FILE, "audit.jsonl", "approvals.jsonl"):
            self.assertNotIn("NASA", (self.box.state / name).read_text(encoding="utf-8"))


class FindingF1NeverAskedDecisionTests(ScenarioCase):
    """The e2e findings' F1: a decision that asks but is never asked (its caller found nothing to ask about) ends with
    ``denied``, reason ``released``, instead of a ``requested`` read as a question still waiting."""

    def test_a_proofread_that_finds_nothing_to_change_ends_its_decision(self) -> None:
        desk = Editor()
        actor = self.actor(desk)
        self.assertEqual(self.say(actor, "open mousepad"), "Mousepad is open.")
        wid = desk.active.id
        desk.body[wid] = "Hello world."
        self.assertEqual(self.say(actor, "proofread that"),
                         "No matching correction found. Offline cleanup only adjusts typography.")
        self.assertEqual(desk.body[wid], "Hello world.")
        events = self.events()
        self.check_log(events)
        replaced, names = self.only_action(events, "replace_text", owner="writer")
        self.assertEqual(names, ["requested", "denied"])
        denied = self.event(events, replaced, "denied")
        self.assertEqual((denied["reason"], denied["authorization"]), ("released", "refused"))
        self.assertNotEqual(authz.event_state(events[-1]), "waiting_approval")
        self.assertEqual(self.outcome(events, replaced), "not_attempted")
        # The approval still works afterwards: a draft that needs a correction is asked about and replaced.
        desk.body[wid] = "hello  world . again"
        self.assertTrue(self.say(actor, "proofread that").startswith("Revision preview: Hello world. Again"))
        self.assertIn("Replaced", self.say(actor, "approve"))
        events = self.events()
        self.check_log(events)
        self.assertEqual([names for names in _by_action(events, "replace_text", "writer").values()],
                         [["requested", "denied"], FULL])

    def test_a_runtime_step_with_nothing_to_do_ends_its_decision(self) -> None:
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk)
        # A tier-2 step that asks ("quit firefox", stop_app), whose preview finds nothing to do: before the fix its
        # decision stayed ``requested``.
        with mock.patch.object(actor.runtime, "_preview", return_value=("Firefox is not running.", False)):
            self.assertEqual(self.say(actor, "quit firefox"), "Firefox is not running.")
        events = self.events()
        self.check_log(events)
        actions = _by_action(events, "stop_app")
        self.assertEqual(list(actions.values()), [["requested", "denied"]])
        [action] = actions
        denied = self.event(events, action, "denied")
        self.assertEqual((denied["reason"], denied["authorization"]), ("released", "refused"))
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")
        # Without the stand-in the same step is asked as before, and its decision waits for the answer.
        self.assertEqual(self.say(actor, "quit firefox"), "Say approve to quit Firefox; unsaved work in it may be lost.")
        self.assertEqual(list(_by_action(self.events(), "stop_app").values())[1], ["requested"])

    def test_withdraw_ends_only_a_never_asked_decision_and_only_once(self) -> None:
        from voice_os.approvals import Broker
        from voice_os.authz import AuthorisationRequest, Verdict

        gateway = authgate.Gateway(Broker(), registry_tier={"replace_text": 2, "type_text": 1}.get,
                                   effects=authgate.EffectLog(self.effects_file))

        def request(read_only: bool = False) -> AuthorisationRequest:
            return AuthorisationRequest(owner="writer", capability="replace_text", tier=2, tier_source="code",
                                        arguments={}, summary="replace", seconds=15.0, read_only=read_only,
                                        dry_run=False, ask_now=False)

        decision = gateway.authorise(request())
        self.assertIn(decision.verdict, {Verdict.ASK, Verdict.ASK_NAMED})
        gateway.withdraw(decision)
        gateway.withdraw(decision)  # once only
        later = gateway.ask(decision, arguments={"x": "1"}, summary="replace")  # and never asked after it
        self.assertIsNone(later.request)
        self.assertIsNone(later.grant)
        events = self.events()
        self.assertEqual(_by_action(events)[decision.decision_id], ["requested", "denied", "denied"])
        self.assertEqual([event["reason"] for event in events if event["event"] == "denied"], ["released", "used"])
        # A question that was put is left alone: it still waits for its answer.
        asked = gateway.ask(gateway.authorise(request()), arguments={"x": "2"}, summary="replace")
        self.assertIsNotNone(asked.request)
        before = len(self.events())
        gateway.withdraw(asked)
        self.assertEqual(len(self.events()), before)
        self.assertIs(gateway.waiting("writer"), asked.request)
        # The decision object from before ``ask`` (no request on it) is not ended either: it was asked.
        pre_ask = gateway.authorise(request())
        put = gateway.ask(pre_ask, arguments={"x": "3"}, summary="replace")
        self.assertIsNotNone(put.request)
        before = len(self.events())
        gateway.withdraw(pre_ask)
        self.assertEqual(len(self.events()), before)
        self.assertIs(gateway.waiting("writer"), put.request)
        # A refusal already recorded (read-only) is not ended twice.
        blocked = gateway.authorise(request(read_only=True))
        before = len(self.events())
        gateway.withdraw(blocked)
        self.assertEqual(len(self.events()), before)
        # An allowed decision keeps its grant: withdraw writes nothing, and the grant is still live to be released.
        allowed = gateway.authorise(AuthorisationRequest(
            owner="writer", capability="type_text", tier=1, tier_source="code", arguments={}, summary="type",
            seconds=15.0, read_only=False, dry_run=False))
        self.assertIsNotNone(allowed.grant)
        before = len(self.events())
        gateway.withdraw(allowed)
        self.assertEqual(len(self.events()), before)
        gateway.release(allowed.grant)
        released = [event for event in self.events()[before:] if event["correlation_id"] == allowed.decision_id]
        self.assertEqual([(event["event"], event["reason"]) for event in released], [("denied", "released")])

    def test_a_stop_during_a_model_rewrite_ends_the_writers_decision_as_stopped(self) -> None:
        desk = Editor()
        actor = self.actor(desk)
        self.assertEqual(self.say(actor, "open mousepad"), "Mousepad is open.")
        desk.body[desk.active.id] = "Hello world."

        def stopped(_text: str) -> tuple[str, str]:
            raise Cancelled()

        with self.assertRaises(Cancelled):
            actor.writer.propose_revision(rewrite=stopped)
        events = self.events()
        self.check_log(events)
        replaced, names = self.only_action(events, "replace_text", owner="writer")
        self.assertEqual(names, ["requested", "denied"])
        self.assertEqual(self.event(events, replaced, "denied")["reason"], "stopped")

    def test_an_exception_before_a_runtime_steps_question_ends_its_decision(self) -> None:
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk)
        for raised, reason in ((RuntimeError("no snapshot"), "error"), (Cancelled(), "stopped")):
            with self.subTest(reason=reason):
                before = len(self.events())
                with mock.patch.object(actor.runtime, "_prepared_spec", side_effect=raised):
                    with contextlib.suppress(RuntimeError, Cancelled):
                        self.say(actor, "quit firefox")
                events = self.events()
                self.check_log(events)
                actions = _by_action(events[before:], "stop_app")
                self.assertEqual(list(actions.values()), [["requested", "denied"]])
                [action] = actions
                self.assertEqual(self.event(events, action, "denied")["reason"], reason)
                self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")


class Scenario03BrowserNavigationAndVerification(ScenarioCase):
    def test_open_github_scroll_and_an_honest_failure_to_go_back(self) -> None:
        """Scenario 3, browser navigation and verification. AUTOMATED (fakes): a fake Firefox window with tabs and an
        address bar; the launcher opens GitHub in it. Each step is checked on the window's title; a step whose page did
        not change is said and recorded as not verified, never as done."""
        desk = BrowserDesk(["New Tab"])

        def firefox(argv: Any) -> None:
            self.spawned.append(tuple(argv))
            desk._show("GitHub")

        actor = self.actor(desk, spawn=firefox)
        self.assertEqual(self.say(actor, "open git hub"), "GitHub is open.")
        self.assertEqual(self.spawned, [("firefox", "--new-tab", "https://github.com/")])
        self.assertEqual(desk.title(desk.wid), "GitHub — Mozilla Firefox")
        self.assertEqual(self.say(actor, "scroll down"), "Scrolled down.")
        self.assertEqual(self.say(actor, "go back"), "There is no earlier page in this tab.")
        self.assertIn("alt+Left", desk.keys)
        self.assertEqual(desk.title(desk.wid), "GitHub — Mozilla Firefox")

        events = self.events()
        self.check_log(events)
        opened, names = self.only_action(events, "open_site")
        self.assertEqual(names, FULL)
        self.assertEqual(self.event(events, opened, "verified")["verify_level"], "effect")
        moves = _by_action(events, "page_control")
        self.assertEqual(list(moves.values()), [FULL, ["requested", "authorized", "attempted", "completed",
                                                       "verification_failed"]])
        back = list(moves)[1]
        self.assertEqual(self.event(events, back, "verification_failed")["reason"], "not_verified")
        self.assertEqual([self.outcome(events, key) for key in (opened, *moves)],
                         ["verified", "verified", "verification_failed"])


class Scenario04PersistentMemorySaveAndRecall(ScenarioCase):
    def test_what_is_remembered_survives_a_restart_is_recalled_reopened_and_forgotten_for_real(self) -> None:
        """Scenario 4, persistent memory save and recall. AUTOMATED (fakes): files in the sandbox's home, a fake
        document viewer, the real memory store (state/context.sqlite3 in the sandbox); "a restart" is a new actor over
        the same state folder, as after Voice OS starts again."""
        old = self.box.home / "Documents" / "Job" / "resume_old.pdf"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"%PDF old")
        os.utime(old, (time.time() - 86400 * 30, time.time() - 86400 * 30))
        newest = self.box.home / "Downloads" / "Resume_2026.pdf"
        newest.write_bytes(b"%PDF new")

        def viewer(desk: Desk) -> Callable[[Any], None]:
            def spawn(argv: Any) -> None:
                self.spawned.append(tuple(argv))
                desk.add("evince", f"{Path(argv[-1]).name} — Document Viewer")
            return spawn

        first_desk = Desk()
        first = self.actor(first_desk, spawn=viewer(first_desk))
        self.assertTrue(self.say(first, "find the latest version of my resume").startswith(
            "The newest is Resume_2026.pdf, in Downloads"))
        self.assertEqual(self.say(first, "open it"), "Resume_2026.pdf is open.")
        store = self.box.state / "context.sqlite3"
        self.assertIn(b"Resume_2026.pdf", store.read_bytes())
        self.assertEqual(stat.S_IMODE(store.stat().st_mode), 0o600)

        later_desk = Desk()
        later = self.actor(later_desk, spawn=viewer(later_desk))  # Voice OS started again
        recalled = self.say(later, "what do you remember")
        self.assertTrue(recalled.startswith("I remember, newest first: the file Resume_2026.pdf you opened, in "
                                            "Downloads"), recalled)
        self.assertEqual(self.say(later, "open it again"), "Resume_2026.pdf is open again.")
        self.assertEqual(self.spawned, [("xdg-open", str(newest))] * 2)
        # It asks first (I-8, tier 2): the question names what goes, and nothing is deleted before "approve".
        self.assertEqual(self.say(later, "forget that"),
                         "I will forget the file Resume_2026.pdf you opened, in Downloads; also Resume_2026.pdf as the "
                         "file in use. Say approve to Forget the last thing I remembered.")
        self.assertIn(b"Resume_2026.pdf", store.read_bytes())
        self.assertEqual(list(_by_action(self.events(), "forget_last").values()), [["requested"]])
        self.assertEqual(self.say(later, "approve"), "Forgotten: the file Resume_2026.pdf you opened, in "
                                                     "Downloads; also Resume_2026.pdf as the file in use. The "
                                                     "log of past actions is kept.")
        self.assertNotIn(b"Resume_2026", store.read_bytes())
        self.assertEqual(self.say(later, "open it again"), "I remember no page or file that I opened, so there is "
                                                           "nothing to open again.")
        self.assertEqual(len(self.spawned), 2)
        self.assertTrue(newest.exists() and old.exists())  # forgetting changes only what Voice OS remembers

        events = self.events()
        self.check_log(events)
        self.assertEqual(len({event["pid"] for event in events}), 1)
        self.assertEqual(len({event["run"] for event in events}), 2)  # two starts, one log file
        for capability in ("latest_file", "open_option", "recall_context", "open_again", "forget_last"):
            with self.subTest(capability=capability):
                for correlation, names in _by_action(events, capability).items():
                    self.assertEqual(names, FULL)
                    self.assertEqual(self.outcome(events, correlation), "verified")
        self.assertEqual(self.event(events, self.only_action(events, "open_again")[0], "authorized")["tier"], 1)
        # The forget's events are the gated ones: asked at tier 2, run under the spoken approval.
        forgot = self.only_action(events, "forget_last")[0]
        requested, authorized = self.event(events, forgot, "requested"), self.event(events, forgot, "authorized")
        self.assertEqual((requested["tier"], requested["verdict"]), (2, "confirm"))
        self.assertEqual(authorized["tier"], 2)
        # The grant names the question that was approved (a step that asks nothing says "auto").
        self.assertRegex(authorized["approval"], r"\A[0-9a-f]{12}\Z")


class Scenario05ApprovalGatedFilesystemOperation(ScenarioCase):
    def test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it(self) -> None:
        """Scenario 5, approval-gated filesystem operation. AUTOMATED (fakes): real files in the sandbox's home, the
        real file planner and journal; a tier-2 change is previewed and waits, "yes" is not "approve", "reject" ends it,
        and only "approve" moves the files, each one checked."""
        files = _robotics(self.box.home)
        before = self.files()
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk)
        asked = self.say(actor, "organize my robotics notes")
        self.assertTrue(asked.startswith("Say approve to move 3 files into Documents/Robotics, a new folder."), asked)
        [listing] = list((self.box.state / "fileops").glob("plan-*.txt"))
        self.assertEqual(stat.S_IMODE(listing.stat().st_mode), 0o600)
        self.assertIn("Desktop/robotics ideas.txt  ->  Documents/Robotics/robotics ideas.txt",
                      listing.read_text(encoding="utf-8"))
        self.assertEqual(self.files(), before)
        self.assertNotEqual(self.say(actor, "yes"), "")
        self.assertEqual(self.files(), before)  # "yes" is not the approval word
        self.assertEqual(self.say(actor, "reject"), "Rejected.")
        self.assertEqual(self.files(), before)
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")

        self.assertTrue(self.say(actor, "organize my robotics notes").startswith("Say approve to move 3 files"))
        self.assertEqual(self.say(actor, "approve"), "Moved 3 files into Documents/Robotics. Say put everything "
                                                     "back to undo it.")
        self.assertEqual(self.files(), sorted(f"Documents/Robotics/{path.name}" for path in files.values()))
        for name, path in files.items():
            self.assertEqual((self.box.home / "Documents" / "Robotics" / path.name).read_text(encoding="utf-8"), name)

        events = self.events()
        self.check_log(events)
        actions = _by_action(events, "organize_files")
        self.assertEqual(list(actions.values()), [["requested", "denied"], FULL])
        rejected, approved = actions
        self.assertEqual(self.event(events, rejected, "denied")["reason"], "rejected")
        self.assertEqual(self.outcome(events, rejected), "not_attempted")
        authorized = self.event(events, approved, "authorized")
        self.assertEqual((authorized["tier"], authorized["reason"], authorized["category"]),
                         (2, "spoken", "filesystem"))
        self.assertEqual(self.outcome(events, approved), "verified")
        self.assertEqual(self.trail(), [("requested", "organize_files"), ("rejected", "organize_files"),
                                        ("requested", "organize_files"), ("granted", "organize_files")])

    def test_read_only_mode_refuses_before_asking_and_records_the_refusal(self) -> None:
        """Scenario 5 in read-only mode. AUTOMATED (fakes): the same request is refused before any question, nothing
        moves, and the gateway's refusal is in the effect log."""
        _robotics(self.box.home)
        before = self.files()
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk, read_only=True)
        said = self.say(actor, "organize my robotics notes")
        self.assertNotIn("approve", said.lower())
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")
        self.assertEqual(self.files(), before)
        events = self.events()
        self.check_log(events)
        self.assertEqual([names for names in _by_action(events, "organize_files").values()], [["requested", "denied"]])
        self.assertEqual([event["reason"] for event in events if event["event"] == "denied"], ["read_only"])
        self.assertNotIn("attempted", [event["event"] for event in events])


class Scenario06ReversibleChangeAndUndo(ScenarioCase):
    def test_a_file_change_is_put_back_after_a_restart_exactly_and_only_after_approve(self) -> None:
        """Scenario 6, successful reversible change and undo. AUTOMATED (fakes): real files in the sandbox's home; the
        change and its undo are each approved; the undo reads the journal after a restart (a new actor over the same
        state) and puts back the same files (same inode, same bytes) at their old names."""
        made = _robotics(self.box.home)
        identity = {path: (path.stat().st_ino, path.read_bytes()) for path in made.values()}
        before = self.files()
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        first = self.actor(desk)
        self.say(first, "organize my robotics notes")
        self.assertTrue(self.say(first, "approve").startswith("Moved 3 files into Documents/Robotics."))
        self.assertNotEqual(self.files(), before)

        later = self.actor(desk)  # Voice OS started again
        asked = self.say(later, "put everything back")
        self.assertTrue(asked.startswith("Say approve to put 3 files back where they were, and remove the folder "
                                         "Documents/Robotics if it is empty. This undoes organize my robotics notes"),
                        asked)
        self.assertFalse(all(path.exists() for path in made.values()))  # nothing goes back before approve
        self.assertEqual(self.say(later, "approve"), "Put 3 files back where they were, and removed the empty "
                                                     "folder Documents/Robotics.")
        self.assertEqual(self.files(), before)
        self.assertEqual({path: (path.stat().st_ino, path.read_bytes()) for path in made.values()}, identity)
        self.assertFalse((self.box.home / "Documents" / "Robotics").exists())
        self.assertEqual(self.say(later, "put everything back"), "There is no file change to put back.")

        events = self.events()
        self.check_log(events)
        changed, names = self.only_action(events, "organize_files")
        self.assertEqual(names, FULL)
        undone, names = self.only_action(events, "undo_files")
        self.assertEqual(names, FULL)
        self.assertEqual(self.event(events, undone, "authorized")["reason"], "spoken")
        # Each is proved on its own. The file undo does not name the change it undid by its correlation id (only the
        # writer's undo does so far, authz's rollback note), so the change still reads "verified", not "rolled_back".
        self.assertEqual((self.outcome(events, changed), self.outcome(events, undone)), ("verified", "verified"))
        self.assertEqual([event for event in events if event["event"] in {"rolled_back", "rollback_failed"}], [])


class Scenario07StopDuringAnActiveOperation(ScenarioCase):
    def test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back(self) -> None:
        """Scenario 7, stop during an active operation. SIMULATED: the window's Stop button (or Escape) is stood in for
        by what the button calls (panel.stop_now: the utterance's token, then Actor.halt), from another thread while
        the approved move runs; the files are real files in the sandbox's home. A spoken stop is not heard while a
        command runs (docs/USER_GUIDE.md), so the button is the path; its press on the real window is MANUAL-PENDING."""
        made = _robotics(self.box.home)
        before = self.files()
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk)
        self.say(actor, "organize my robotics notes")
        real = filejournal.move_noreplace
        moves: list[str] = []

        def stop_button() -> None:
            actor.cancel.cancel()
            actor.halt()

        def move_then_stop(*arguments: Any) -> Any:
            done = real(*arguments)
            moves.append("moved")
            if len(moves) == 1:
                pressed = threading.Thread(target=stop_button)
                pressed.start()
                pressed.join()
                moves.append("stop pressed")
            return done

        actor.use_cancel(CancelToken())
        with mock.patch.object(filejournal, "move_noreplace", move_then_stop):
            said = actor.accept("approve")
        self.heard += [("(Stop button, after the first file moved)", "(Actor.halt from another thread)"),
                       ("approve", said)]
        self.assertEqual(said, "Stopped after 1 of 3 files. The 1 done stays done; say put everything back to undo it.")
        self.assertEqual(moves, ["moved", "stop pressed"])  # no file moved after Stop
        self.assertEqual(sum(path.exists() for path in made.values()), 2)
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")

        events = self.events()
        self.check_log(events)
        stopped, names = self.only_action(events, "organize_files")
        self.assertEqual(names, ["requested", "authorized", "attempted", "cancelled"])
        self.assertEqual(self.event(events, stopped, "cancelled")["execution"], "cancelled")
        self.assertEqual(self.outcome(events, stopped), "cancelled")
        journal = [json.loads(line) for path in filejournal.batches(self.box.state / "fileops")
                   for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual((journal[-1]["event"], journal[-1]["why"]), ("stopped", "you said stop"))

        self.assertIn("It stopped early: you said stop.", self.say(actor, "what did you do with my files"))
        self.assertTrue(self.say(actor, "put everything back").startswith("Say approve to put 1 file back"))
        self.assertTrue(self.say(actor, "approve").startswith("Put 1 file back where it was"))
        self.assertEqual(self.files(), before)
        self.check_log(self.events())


class Scenario08CancellationWithoutUnwantedContinuation(ScenarioCase):
    def test_cancel_while_a_task_waits_for_approve_runs_none_of_it_then_or_later(self) -> None:
        """Scenario 8, cancellation without unwanted continuation. AUTOMATED (fakes): a spoken task of two steps whose
        first waits for approve; "cancel" ends the task: no step of it runs then, after a later "approve", or when the
        task is asked to resume, and no worker is left running."""
        _robotics(self.box.home)
        before = self.files()
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = self.actor(desk)
        threads = set(threading.enumerate())
        asked = self.say(actor, "organize my robotics notes then open firefox")
        self.assertTrue(asked.startswith("Say approve to move 3 files into Documents/Robotics"), asked)
        self.assertTrue(asked.endswith("After that, I continue with: open firefox."), asked)
        self.assertEqual(self.say(actor, "cancel"), "Stopped.")
        self.assertEqual(self.say(actor, "approve"), "There is nothing to approve.")
        self.assertEqual(self.say(actor, "resume the task"), "There is no interrupted task to resume.")
        self.assertEqual(self.say(actor, "what are you doing"), "Layla is idle.")
        time.sleep(0.5)  # anything still running would act in this time
        self.assertEqual(set(threading.enumerate()) - threads, set())
        self.assertEqual((self.files(), self.spawned), (before, []))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("cancelled", ["pending", "pending"]))

        events = self.events()
        self.check_log(events)
        dropped, names = self.only_action(events, "organize_files")
        self.assertEqual(names, ["requested", "denied"])
        self.assertEqual(self.event(events, dropped, "denied")["reason"], "dropped")
        self.assertEqual(self.outcome(events, dropped), "not_attempted")
        self.assertEqual(_by_action(events, "launch_application"), {})  # the second step was never even asked for
        self.assertEqual(self.trail(), [("requested", "organize_files"), ("stopped", "organize_files")])

    def test_a_cancelled_schedule_never_fires_when_its_time_comes_and_one_kept_still_does(self) -> None:
        """Scenario 8 for what runs later on its own: a schedule. AUTOMATED (fakes): a fake wall clock and desktop, the
        real schedule store (state/schedules.json in the sandbox) and its tick. Of two schedules made by voice and
        approved, the one cancelled by voice does nothing when its time comes; the one kept runs (the control)."""
        from tests.test_schedules import SUNDAY, ZONE, Wall
        from voice_os.schedules import Clock

        wall = Wall(SUNDAY)
        desk = Desk()
        actor = self.actor(desk, schedules=self.box.state / "schedules.json", schedule_clock=Clock(ZONE, wall),
                           downloads=self.box.home / "Downloads")
        for words in ("at nine pm open firefox", "at nine pm open mousepad"):
            self.assertIn("Say approve to schedule it", self.say(actor, words))
            self.assertTrue(self.say(actor, "approve").startswith("Scheduled. Schedule "))
        self.assertTrue(self.say(actor, "cancel schedule one").startswith("Cancelled schedule 1: run: open firefox"))
        book = json.loads((self.box.state / "schedules.json").read_text(encoding="utf-8"))["schedules"]
        self.assertEqual([item["id"] for item in book], ["2"])

        wall.moment = SUNDAY.replace(hour=21, minute=0)
        notices = len(self.heard)
        actor.tick_schedules()
        wall.moment = SUNDAY.replace(hour=23, minute=0)
        actor.tick_schedules()
        self.assertEqual([argv[0] for argv in self.spawned], ["mousepad"])  # never firefox
        self.assertEqual([text for who, text in self.heard[notices:] if who == "(notice)"],
                         ["Scheduled: open mousepad. Mousepad is open."])

        events = self.events()
        self.check_log(events)
        cancelled, names = self.only_action(events, "cancel_schedule", owner="actor")
        self.assertEqual(names, FULL)
        self.assertEqual(self.outcome(events, cancelled), "verified")
        self.assertEqual(list(_by_action(events, "create_schedule", owner="actor").values()),
                         [["requested", "authorized", "attempted", "completed", "verified"]] * 2)
        fired, names = self.only_action(events, "launch_application")
        self.assertEqual(names, FULL)  # the kept schedule's one run; the cancelled one has none


class _Died(BaseException):
    """The process ends here (a kill or a power cut): nothing it would write after this point reaches the disk."""


class Scenario09RecoveryAfterAnInterruptedTask(ScenarioCase):
    def test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve(self) -> None:
        """Scenario 9, recovery after an interrupted task. SIMULATED: Voice OS "dies" while step 2 of a spoken task
        starts its effect (after its ``attempted`` was synced): the state folder is kept exactly as it is on disk at
        that instant, and the process's own log is closed, as its end leaves it. A new actor starts on that folder, as
        Voice OS does after a crash. Fakes for the desktop and the launcher."""
        desk = Desk()
        crashed = self.box.base / "state-at-crash"
        died: list[bool] = []

        def launcher(argv: Any) -> None:
            if argv[0] == "firefox" and not died:
                died.append(True)
                shutil.copytree(self.box.state, crashed)  # what the disk holds when the process ends here
                raise _Died()
            self.spawn_on(desk)(argv)

        first = self.actor(desk, spawn=launcher)
        before = threading.excepthook

        def ended_here(details: Any) -> None:  # the step's worker thread is where the process "ends"
            if not isinstance(details.exc_value, _Died):
                before(details)

        with mock.patch.object(threading, "excepthook", ended_here), contextlib.suppress(_Died):
            first.use_cancel(CancelToken())
            first.accept("open mousepad then open firefox then open the terminal")  # its reply is never heard
        self.heard.append(("open mousepad then open firefox then open the terminal",
                           "(the process ends during step 2; the state folder is kept as the disk holds it)"))
        self.assertTrue(died)
        first.gateway.effects.close()  # the process that wrote the log is gone

        at_crash = _effects(crashed / authgate.EFFECTS_FILE)
        launches = _by_action(at_crash, "launch_application")
        self.assertEqual(list(launches.values()), [FULL, ["requested", "authorized", "attempted"]])
        cut = list(launches)[1]
        self.assertEqual(self.outcome(at_crash, cut), "attempted")  # it may have happened

        # Voice OS starts again on the folder the crash left.
        self.box.state = crashed
        later_desk = Desk()
        later_desk.add("mousepad", "Untitled 1 - Mousepad")  # step 1's window is still open
        later = self.actor(later_desk, spawn=self.spawn_on(later_desk))
        self.assertEqual(later.interrupted_at_start, 1)
        self.assertEqual(later.resume_hint(), "A task was interrupted: say “Layla, resume the task”.")
        self.spawned.clear()
        asked = self.say(later, "resume the task")
        self.assertEqual(asked, "Task: open mousepad open firefox open the terminal. 1 of 3 steps are done. Step 2, "
                                "open firefox, was running when it stopped and may have happened; check it first. Say "
                                "approve to continue from step 2, or reject.")
        self.assertEqual(self.spawned, [])  # the step that may have happened waits for approve
        self.assertEqual(self.say(later, "approve"), "Done, the last 2 of 3 steps. Firefox is open. Terminal is open.")
        self.assertEqual([argv[0] for argv in self.spawned], ["firefox", "xfce4-terminal"])
        stored = later.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("completed", ["verified"] * 3))

        events = _effects(crashed / authgate.EFFECTS_FILE)
        self.check_log(events)
        recovered = self.event(events, cut, "recovered_unknown")
        self.assertEqual((recovered["reason"], recovered["capability"]), ("no_end", "launch_application"))
        self.assertEqual(self.outcome(events, cut), "unknown")
        again = [key for key in _by_action(events, "launch_application") if key not in launches]
        self.assertEqual([self.outcome(events, key) for key in again], ["verified", "verified"])
        resumed, names = self.only_action(events, "resume_task", owner="actor")
        # A question's action that returns words ends at what it proved, never a bare "completed" (GATE-3 step 0,
        # entry 85's N-5): the resumed task ended completed, so "verified" at the task level.
        self.assertEqual(names, ["requested", "authorized", "attempted", "completed", "verified"])
        proof = self.event(events, resumed, "verified")
        self.assertEqual((proof["verification"], proof["verify_level"]), ("proved", "task"))
        self.assertEqual(self.event(events, resumed, "authorized")["reason"], "spoken")
        # One recovery, however often the log is read again (a second start records nothing new).
        self.assertEqual(authgate.EffectLog(crashed / authgate.EFFECTS_FILE).recover(), [])


class _CloudModel:
    """A stand-in cloud model: what it was asked, and the grant each request was sent under."""

    def __init__(self) -> None:
        self.label, self.cloud = "fake-model at Fake Cloud", True
        self.asked: list[tuple[str, Any]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: Any) -> Answer:
        self.asked.append((prompt, authgate.current()))
        return Answer(text="About 520,000 people.", model=self.label, asked="fake:model-1")


class Scenario10GatewayToCapabilityWithConsentBoundaries(ScenarioCase):
    def test_a_tier_3_question_runs_only_on_its_own_words_once_under_its_own_grant(self) -> None:
        """Scenario 10, gateway-to-capability execution with preserved consent boundaries: the approval boundary.
        AUTOMATED (fakes): deleting the stored task history is tier 3; "approve" is not its word, "approve submit"
        runs it once, under the spoken grant of that question, and a second "approve submit" finds nothing to
        approve. Every capability on the way ran under its own grant (the T6 sentinel)."""
        desk = Desk()
        actor = self.actor(desk)
        self.assertTrue(self.say(actor, "open mousepad then open firefox").startswith("Done, 2 steps."))
        self.assertEqual(actor.tasks.count(), 1)
        asked = self.say(actor, "forget my task history")
        self.assertIn("approve submit", asked)
        self.assertNotEqual(self.say(actor, "approve"), "")
        self.assertEqual(actor.tasks.count(), 1)  # "approve" is not a tier-3 approval
        done = self.say(actor, "approve submit")
        self.assertEqual(actor.tasks.count(), 0, done)
        self.assertEqual(self.say(actor, "approve submit"), "There is nothing to approve.")
        self.assertGreater(self.sentinel.calls, 0)

        events = self.events()
        self.check_log(events)
        forgot, names = self.only_action(events, "forget_tasks", owner="actor")
        # Ends at what it proved (GATE-3 step 0, entry 85's N-5): none of the forgotten tasks is stored any more.
        self.assertEqual(names, ["requested", "authorized", "attempted", "completed", "verified"])
        proof = self.event(events, forgot, "verified")
        self.assertEqual((proof["verification"], proof["verify_level"]), ("proved", "effect"))
        requested, authorized = self.event(events, forgot, "requested"), self.event(events, forgot, "authorized")
        self.assertEqual((requested["tier"], requested["verdict"]), (3, "confirm_echo"))
        self.assertEqual((authorized["reason"], authorized["category"]), ("spoken", "persistent-memory"))
        self.assertEqual([event for event, capability in self.trail() if capability == "forget_tasks"][-1], "granted")

    def test_a_question_reaches_a_cloud_model_only_as_config_agent_txt_allows(self) -> None:
        """Scenario 10, the consent boundary for model requests. AUTOMATED (fakes): a stand-in cloud model and the
        sandbox's config/agent.txt. With a cloud provider listed, the spoken question goes, words only, under a consent
        grant naming its route and what it sends, recorded; with "providers local" nothing is sent."""
        model = _CloudModel()
        self.box.agent("autonomy auto\nproviders openrouter\ncloud_page_text no\ncloud_screen_text no\n"
                       "cloud_files no\nanimate no\npage_fetch no\n")
        actor = self.actor(BrowserDesk(["GitHub"]), local_model=model)
        self.assertEqual(self.say(actor, "what is the population of lyon"), "About 520,000 people.")
        [(prompt, held)] = model.asked
        grant, kinds = held
        self.assertEqual(prompt, "what is the population of lyon")
        self.assertEqual((grant.owner, grant.scope.capability, grant.via, grant.route, grant.sends),
                         ("actor", "answer_question", "consent", "fake-model at Fake Cloud", frozenset({"words"})))
        self.assertEqual(kinds, frozenset({"cloud_send"}))
        self.assertIsNone(actor.gateway.waiting())  # the configuration decides; nothing is asked

        events = self.events()
        self.check_log(events)
        sent, names = self.only_action(events, "answer_question", owner="actor")
        self.assertEqual(names, ["requested", "authorized", "attempted", "completed"])
        authorized = self.event(events, sent, "authorized")
        self.assertEqual((authorized["reason"], authorized["route"], authorized["sends"]),
                         ("consent", "fake-model at Fake Cloud", "words"))
        self.assertEqual(self.event(events, sent, "completed")["model"], "fake:model-1")
        self.assertNotIn("lyon", self.effects_file.read_text(encoding="ascii"))

        self.box.agent(LOCAL_ONLY)  # the person keeps everything on this computer
        said = self.say(actor, "what is the population of lyon")
        self.assertIn("needs a language model", said)
        self.assertEqual(len(model.asked), 1)  # nothing more was sent
        self.assertEqual(len(_by_action(self.events(), "answer_question", owner="actor")), 1)


def _scenario_tests() -> Iterator[str]:
    """The scenario tests by name (for the report)."""
    module = sys.modules[__name__]
    for name, value in sorted(vars(module).items()):
        if isinstance(value, type) and issubclass(value, ScenarioCase) and name.startswith("Scenario"):
            for test in sorted(vars(value)):
                if test.startswith("test_"):
                    yield f"{name}::{test}"


if __name__ == "__main__":
    unittest.main()
