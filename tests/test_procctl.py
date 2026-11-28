"""Process control for the allowlisted apps (voice_os.procctl), against a fake /proc, a fake signal sender and a
fake window ping.

No real process is read for a decision or signalled, and no real window is pinged: every process here is a
directory written by the test, the sender only records what it was asked to send, and the ping answers from a
table. The ping helper (voice_os.xping) runs only with the display variables removed, so it reaches no X server.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_controls import _actor
from tests.test_m1 import Desk
from voice_os import procctl, xping
from voice_os.apps import APPS
from voice_os.cancel import CancelToken
from voice_os.controls import Control, control_command
from voice_os.desktop import Desktop
from voice_os.parse import parse
from voice_os.registry import CAPABILITIES, tier_for
from tests.grants import with_grant

SRC = Path(__file__).resolve().parents[1] / "src"


class FakeProc:
    """A /proc of directories with stat, status and cmdline in the kernel's own formats."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.made: dict[int, dict] = {}

    def add(self, pid: int, comm: str, argv0: str = "", *, ppid: int = 1, state: str = "S", start: int = 5000,
            cpu: int = 0, uid: int | None = None, flags: int = 0x400000, title: str = "", tty: int = 0) -> None:
        """``title``: a command line the process rewrote into one string of words, as Firefox's content
        processes and VS Code's helpers do. ``tty``: the controlling terminal's device number (0: none)."""
        uid = os.getuid() if uid is None else uid
        self.made[pid] = {"comm": comm, "argv0": argv0, "ppid": ppid, "state": state, "start": start, "cpu": cpu,
                          "uid": uid, "flags": flags, "title": title, "tty": tty}
        folder = self.root / str(pid)
        folder.mkdir(parents=True, exist_ok=True)
        fields = [state, ppid, pid, pid, tty, -1, flags, 0, 0, 0, 0, cpu, 0, 0, 0, 20, 0, 4, 0, start, 1000, 100]
        (folder / "stat").write_text(f"{pid} ({comm}) " + " ".join(map(str, fields)) + "\n", encoding="utf-8")
        (folder / "status").write_text(f"Name:\t{comm}\nState:\t{state}\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n",
                                       encoding="utf-8")
        line = title.encode() + b"\0" if title else (argv0 or comm).encode() + b"\0--flag\0"
        (folder / "cmdline").write_bytes(b"" if state == "Z" else line)

    def _again(self, pid: int, **changes) -> None:
        made = {**self.made[pid], **changes}
        self.add(pid, made.pop("comm"), made.pop("argv0"), **made)

    def end(self, pid: int, *, zombie: bool = False) -> None:
        if zombie:
            self._again(pid, state="Z")
        else:
            shutil.rmtree(self.root / str(pid))
            self.made.pop(pid, None)

    def burn(self, pid: int, ticks: int) -> None:
        self._again(pid, cpu=self.made[pid]["cpu"] + ticks)


class AppDesk(Desk):
    """The window fake of the M1 tests, with the process each window names (_NET_WM_PID)."""

    def __init__(self) -> None:
        super().__init__()
        self.pids: dict[int, int] = {}

    def open(self, cls: str, title: str, pid: int) -> int:
        wid = self.add(cls, title)
        self.pids[wid] = pid
        return wid

    def close_of(self, pid: int) -> None:
        self.windows = [item for item in self.windows if self.pids.get(item["id"]) != pid]
        if self.active is not None and self.pids.get(self.active.id) == pid:
            self.active = None

    def pid(self, wid: int) -> int:
        return self.pids.get(wid, 0)


class Sender:
    """Records each signal. A process ends on SIGTERM unless it is stubborn, and always on SIGKILL."""

    def __init__(self, proc: FakeProc, desk: AppDesk, stubborn: set[int] | None = None, zombie: bool = False) -> None:
        self.proc, self.desk = proc, desk
        self.stubborn = stubborn or set()
        self.zombie = zombie
        self.sent: list[tuple[int, int, int]] = []

    def __call__(self, pid: int, number: int, start: int) -> str:
        self.sent.append((pid, number, start))
        if number == signal.SIGKILL or pid not in self.stubborn:
            self.proc.end(pid, zombie=self.zombie)
            self.desk.close_of(pid)
        return ""


def _short_waits(test: unittest.TestCase) -> None:
    for name, value in (("STOP_SECONDS", 0.3), ("FORCE_SECONDS", 0.3), ("SAMPLE_SECONDS", 1.0)):
        old = getattr(procctl, name)
        setattr(procctl, name, value)
        test.addCleanup(setattr, procctl, name, old)
    patcher = mock.patch.object(procctl, "_pause", lambda _seconds: None)
    patcher.start()
    test.addCleanup(patcher.stop)


class QuitTests(unittest.TestCase):
    def setUp(self):
        _short_waits(self)
        self.proc = FakeProc()
        self.desk = AppDesk()
        self.proc.add(4242, "mousepad", "/usr/bin/mousepad")
        self.wid = self.desk.open("mousepad", "Untitled 1 - Mousepad", 4242)
        self.actor = _actor(self.desk)
        self.actor.runtime.proc = self.proc.root

    def _sender(self, **kwargs) -> Sender:
        sender = Sender(self.proc, self.desk, **kwargs)
        self.actor.runtime.send_signal = sender
        return sender

    def test_quit_waits_for_approve_then_asks_politely_and_checks_proc(self):
        sender = self._sender()
        said = self.actor.accept("quit mousepad")
        self.assertEqual(said, "Say approve to quit Mousepad; unsaved work in it may be lost.")
        self.assertEqual(sender.sent, [])
        self.assertEqual(self.actor.accept("approve"), "Mousepad has quit: process 4242 ended.")
        self.assertEqual(sender.sent, [(4242, signal.SIGTERM, 5000)])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                         ("stop_app", 2, "spoken", True))
        self.assertEqual(record["evidence"], "1 process gone from /proc")

    def test_a_process_that_ended_but_was_not_collected_counts_as_ended(self):
        self._sender(zombie=True)
        self.actor.accept("quit mousepad")
        self.assertEqual(self.actor.accept("approve"), "Mousepad has quit: process 4242 ended.")
        self.assertTrue(self.actor.runtime.audit.records[-1]["verified"])

    def test_an_app_that_does_not_quit_is_forced_only_after_a_second_approve(self):
        sender = self._sender(stubborn={4242})
        self.actor.accept("quit mousepad")
        said = self.actor.accept("approve")
        self.assertEqual(said, "Mousepad is still running 0.3 seconds after I asked it to quit (process 4242). To end it "
                               "at once, say force quit mousepad, then approve submit; unsaved work in it will be lost.")
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "process 4242 still in /proc"))
        self.assertEqual(self.actor.accept("force quit mousepad"),
                         "Say approve submit to force Mousepad to quit at once; unsaved work in it will be lost.")
        self.assertEqual(len(sender.sent), 1)
        # SIGKILL is tier 3: a plain "approve" does not send it.
        self.assertEqual(self.actor.accept("approve"), "Say approve submit.")
        self.assertEqual(len(sender.sent), 1)
        self.assertEqual(self.actor.accept("approve submit"), "Forced Mousepad to quit: process 4242 ended.")
        self.assertEqual(sender.sent, [(4242, signal.SIGTERM, 5000), (4242, signal.SIGKILL, 5000)])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                         ("force_stop_app", 3, "spoken", True))

    def test_force_quit_is_never_the_first_signal(self):
        sender = self._sender()
        self.actor.accept("force quit mousepad")
        self.assertEqual(self.actor.accept("approve submit"), "Say quit mousepad first. I force an app to quit only when it did "
                                                       "not quit after I asked it to.")
        self.assertEqual(sender.sent, [])
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_a_force_quit_after_the_process_number_was_reused_signals_nothing(self):
        sender = self._sender(stubborn={4242})
        self.actor.accept("quit mousepad")
        self.actor.accept("approve")
        # The stubborn Mousepad ends by itself and a new process takes its number.
        self.proc.end(4242)
        self.proc.add(4242, "mousepad", "/usr/bin/mousepad", start=9999)
        self.actor.accept("force quit mousepad")
        self.assertEqual(self.actor.accept("approve submit"), "The Mousepad I asked to quit has ended. To stop the one open "
                                                       "now, say quit mousepad first.")
        self.assertEqual(sender.sent, [(4242, signal.SIGTERM, 5000)])
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_a_force_quit_after_the_app_ended_by_itself_says_so(self):
        sender = self._sender(stubborn={4242})
        self.actor.accept("quit mousepad")
        self.actor.accept("approve")
        self.proc.end(4242)
        self.desk.close_of(4242)
        self.actor.accept("force quit mousepad")
        self.assertEqual(self.actor.accept("approve submit"), "Mousepad has already quit.")
        self.assertEqual(len(sender.sent), 1)
        self.assertTrue(self.actor.runtime.audit.records[-1]["verified"])

    def test_stop_alone_still_cancels_a_waiting_quit(self):
        sender = self._sender()
        self.actor.accept("quit mousepad")
        self.assertEqual(self.actor.accept("stop"), "Stopped.")
        self.assertIsNone(self.actor.runtime.pending)
        self.actor.accept("approve")
        self.assertEqual(sender.sent, [])

    def test_restart_quits_then_opens_the_app_again_and_checks_the_new_process(self):
        self._sender()
        spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            spawned.append(tuple(argv))
            self.proc.add(5151, "mousepad", "/usr/bin/mousepad", start=7000)
            self.desk.open("mousepad", "Untitled 1 - Mousepad", 5151)

        self.actor.runtime.spawn = spawn
        self.assertEqual(self.actor.accept("restart mousepad"),
                         "Say approve to quit Mousepad and open it again; unsaved work in it may be lost.")
        self.assertEqual(self.actor.accept("approve"), "Mousepad has quit and opened again.")
        self.assertEqual(spawned, [("mousepad", "--disable-server", "-o", "window")])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("restart_app", True))
        self.assertIn("new process 5151 in front", record["evidence"])

    def test_restart_on_a_test_desktop_without_a_launcher_starts_nothing(self):
        self._sender()
        self.actor.runtime.spawn = None
        self.actor.accept("restart mousepad")
        self.assertEqual(self.actor.accept("approve"), "Mousepad has quit: process 4242 ended. I did not open it again: "
                                                       "no launcher is set for this desktop.")
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_quitting_files_says_that_its_windows_close_and_a_copy_in_progress_stops(self):
        # Thunar's one process runs every file manager window and its copies and moves ("Thunar --daemon", seen
        # 2026-11-02): the approve is asked with what ending it really ends.
        sender = self._sender()
        self.assertEqual(self.actor.accept("quit files"), "Say approve to quit Files; every file manager window closes "
                                                          "and a copy or move in progress stops.")
        self.assertEqual(sender.sent, [])
        self.actor.accept("reject")
        from voice_os.controls import goal_line

        self.assertEqual(goal_line("force_stop_app", {"app": "files"}), "force Files to quit at once; every file manager "
                                                                         "window closes and a copy or move in progress stops")
        self.assertEqual(goal_line("restart_app", {"app": "files"}), "quit Files and open it again; every file manager "
                                                                      "window closes and a copy or move in progress stops")

    def _vs_code_with_terminals(self) -> None:
        # VS Code's tree: the main process, its pty host (a code helper), two integrated terminals (bash on their own
        # pseudo-terminals) running Claude Code and a test run, and a Firefox it opened without a terminal.
        self.proc.add(5246, "code", "/usr/share/code/code")
        self.proc.add(5300, "code", ppid=5246, title="/usr/share/code/code --type=ptyHost")
        self.proc.add(6100, "bash", "/usr/bin/bash", ppid=5300, tty=34817)
        self.proc.add(6200, "claude", "claude", ppid=6100, tty=34817)
        self.proc.add(6101, "bash", "/usr/bin/bash", ppid=5300, tty=34818)
        self.proc.add(6300, "pytest", "/usr/bin/python3", ppid=6101, tty=34818)
        self.proc.add(7000, "firefox", "/snap/firefox/9137/usr/lib/firefox/firefox", ppid=5246)
        self.desk.open("code", "notes.py - OS - Visual Studio Code", 5246)

    WORK = "Ending Visual Studio Code also ends its 2 terminals and what runs in them, and a Claude Code session."

    def test_quitting_vs_code_names_its_terminals_and_the_sessions_in_them_before_the_approve(self):
        self._vs_code_with_terminals()
        sender = self._sender()
        self.assertEqual(self.actor.accept("quit vs code"),
                         f"{self.WORK} Say approve to quit Visual Studio Code; unsaved work in it may be lost.")
        self.assertEqual(sender.sent, [])
        self.assertEqual(self.actor.accept("approve"), "Visual Studio Code has quit: process 5246 ended.")
        self.assertEqual(sender.sent, [(5246, signal.SIGTERM, 5000)])
        self.assertEqual(procctl.terminal_work(self.proc.root, (), "vscode"), "")

    def test_restart_names_them_too_and_mousepad_without_terminals_names_none(self):
        self._vs_code_with_terminals()
        self._sender()
        self.assertEqual(self.actor.accept("restart vs code"),
                         f"{self.WORK} Say approve to quit Visual Studio Code and open it again; unsaved work in it may "
                         "be lost.")
        self.actor.accept("reject")
        self.assertEqual(self.actor.accept("quit mousepad"),
                         "Say approve to quit Mousepad; unsaved work in it may be lost.")

    def test_force_quit_is_tier_three_and_names_the_terminal_work_it_kills(self):
        self._vs_code_with_terminals()
        sender = self._sender(stubborn={5246})
        self.actor.accept("quit vs code")
        self.assertIn("say force quit vs code, then approve submit", self.actor.accept("approve"))
        self.assertEqual(self.actor.accept("force quit vs code"),
                         f"{self.WORK} Say approve submit to force Visual Studio Code to quit at once; unsaved work in "
                         "it will be lost.")
        self.assertEqual(self.actor.accept("approve"), "Say approve submit.")
        self.assertEqual(sender.sent, [(5246, signal.SIGTERM, 5000)])
        self.assertEqual(self.actor.accept("approve submit"), "Forced Visual Studio Code to quit: process 5246 ended.")
        self.assertEqual(sender.sent, [(5246, signal.SIGTERM, 5000), (5246, signal.SIGKILL, 5000)])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("force_stop_app", 3, True))

    def test_a_session_started_while_the_approve_waits_cancels_it(self):
        self._vs_code_with_terminals()
        sender = self._sender()
        self.actor.accept("quit vs code")
        # A Codex session starts in a third terminal before the approve: what was named is no longer all that ends.
        self.proc.add(6102, "bash", "/usr/bin/bash", ppid=5300, tty=34819)
        self.proc.add(6400, "codex", "codex", ppid=6102, tty=34819)
        self.assertEqual(self.actor.accept("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertEqual(sender.sent, [])

    def test_short_lived_programs_in_its_terminals_do_not_void_the_approve(self):
        # A build or an agent at work starts and ends programs all the time: the approve is bound to the terminals
        # and the agent sessions, not to each of them.
        self._vs_code_with_terminals()
        sender = self._sender()
        self.assertTrue(self.actor.accept("quit vs code").startswith(self.WORK))
        self.proc.end(6300)
        self.proc.add(6301, "rg", "/usr/bin/rg", ppid=6200, tty=34817)
        self.proc.add(6302, "git", "/usr/bin/git", ppid=6101, tty=34818)
        self.assertEqual(self.actor.accept("approve"), "Visual Studio Code has quit: process 5246 ended.")
        self.assertEqual(sender.sent, [(5246, signal.SIGTERM, 5000)])

    def test_an_agent_session_without_a_terminal_is_named_too(self):
        # The Claude Code and Codex extensions run their programs under VS Code's extension host, with no terminal:
        # they end with VS Code. A Codex started by Claude Code is part of that session's work, not a second one.
        self.proc.add(5246, "code", "/usr/share/code/code")
        self.proc.add(5400, "code", ppid=5246, title="/usr/share/code/code --type=extensionHost")
        self.proc.add(5500, "claude", "/home/u/.vscode/extensions/anthropic.claude-code/claude", ppid=5400)
        self.proc.add(5501, "node", "/usr/bin/node", ppid=5500)
        self.proc.add(5600, "codex", "codex", ppid=5400)
        self.proc.add(5601, "codex", "codex", ppid=5400)
        self.desk.open("code", "notes.py - OS - Visual Studio Code", 5246)
        self._sender()
        self.assertEqual(self.actor.accept("quit vs code"),
                         "Ending Visual Studio Code also ends a Claude Code session and 2 Codex sessions. Say approve "
                         "to quit Visual Studio Code; unsaved work in it may be lost.")

    def test_an_app_that_is_not_open_is_said_and_nothing_is_signalled(self):
        sender = self._sender()
        self.actor.accept("quit firefox")
        self.assertEqual(self.actor.accept("approve"), "Firefox is not open.")
        self.assertEqual(sender.sent, [])


class RefusalTests(unittest.TestCase):
    """Run directly with a plain context: each refusal happens before any signal."""

    def setUp(self):
        _short_waits(self)
        self.proc = FakeProc()
        self.desk = AppDesk()
        self.sent: list[tuple[int, int, int]] = []

    def _ctx(self, **extra) -> SimpleNamespace:
        values = {"desktop": self.desk, "notes": {}, "cancel": CancelToken(), "proc": self.proc.root, "spawn": None,
                  "send_signal": lambda pid, number, start: self.sent.append((pid, number, start)) or ""}
        values.update(extra)
        return SimpleNamespace(**values)

    def _run(self, app: str, capability=procctl.run_stop_app) -> str:
        return capability({"app": app}, self._ctx())

    def test_processes_that_are_never_signalled(self):
        cases = {
            # A window that names process 1, another user's program, a kernel thread, the desktop itself, a program
            # that is not the app's.
            1: ("mousepad", {}, "I will not stop Mousepad: process 1 is the system's own."),
            301: ("mousepad", {"uid": os.getuid() + 1}, "I will not stop Mousepad: process 301 belongs to another user."),
            302: ("mousepad", {"flags": 0x00200000}, "I will not stop Mousepad: process 302 is part of the system."),
            303: ("xfdesktop", {}, "Mousepad's window names process 303, which runs xfdesktop, not Mousepad, so I leave "
                                   "it alone."),
            304: ("bash", {}, "Mousepad's window names process 304, which runs bash, not Mousepad, so I leave it alone."),
        }
        for pid, (comm, extra, said) in cases.items():
            with self.subTest(pid=pid):
                self.desk = AppDesk()
                self.proc.add(pid, comm, f"/usr/bin/{comm}", **extra)
                self.desk.open("mousepad", "notes.txt - Mousepad", pid)
                self.assertEqual(self._run("mousepad"), said)
        self.assertEqual(self.sent, [])

    def test_a_session_program_is_refused_even_if_it_were_listed_as_an_apps_program(self):
        self.proc.add(305, "xfdesktop", "/usr/bin/xfdesktop")
        self.desk.open("mousepad", "notes.txt - Mousepad", 305)
        with mock.patch.dict(procctl.STOPPABLE, {"mousepad": ("mousepad", ("mousepad", "xfdesktop"))}):
            self.assertEqual(self._run("mousepad"), "I will not stop Mousepad: process 305 (xfdesktop) is part of the "
                                                    "desktop session.")
        self.assertEqual(self.sent, [])

    def test_the_app_voice_os_runs_inside_is_never_stopped(self):
        # Voice OS started from VS Code's terminal: VS Code is above it in the process tree.
        self.proc.add(5246, "code", "/usr/share/code/code")
        self.proc.add(6000, "bash", "/usr/bin/bash", ppid=5246)
        self.proc.add(os.getpid(), "python3", "/usr/bin/python3", ppid=6000)
        self.desk.open("code", "OS - Visual Studio Code", 5246)
        self.assertEqual(self._run("vs code"), "I will not stop Visual Studio Code: Voice OS itself runs inside Visual "
                                               "Studio Code.")
        self.assertEqual(self.sent, [])

    def test_only_the_apps_own_process_is_signalled_when_another_window_shares_its_title(self):
        # A Firefox page titled "Visual Studio Code ..." matches VS Code's title token; its process is Firefox's.
        self.proc.add(7000, "firefox", "/snap/firefox/9137/usr/lib/firefox/firefox")
        self.proc.add(5246, "code", "/usr/share/code/code")
        self.desk.open("firefox", "Visual Studio Code - Code Editing — Mozilla Firefox", 7000)
        self.desk.open("code", "notes.py - OS - Visual Studio Code", 5246)
        sender = Sender(self.proc, self.desk)
        said = procctl.run_stop_app({"app": "vs code"}, self._ctx(send_signal=sender))
        self.assertEqual(said, "Visual Studio Code has quit: process 5246 ended.")
        self.assertEqual(sender.sent, [(5246, signal.SIGTERM, 5000)])

    def test_thunar_runs_as_a_capitalised_daemon_and_is_still_the_file_manager(self):
        # Seen 2026-11-02: the file manager's process is "Thunar --daemon", and Firefox was started by it.
        self.proc.add(2659, "Thunar", "Thunar")
        self.proc.add(7000, "firefox", "/snap/firefox/9137/usr/lib/firefox/firefox", ppid=2659)
        self.desk.open("thunar", "Downloads - Thunar", 2659)
        found = procctl.read_proc(self.proc.root, 2659)
        assert found is not None
        self.assertTrue(procctl.runs_app(found, "files"))
        sender = Sender(self.proc, self.desk)
        said = procctl.run_stop_app({"app": "files"}, self._ctx(send_signal=sender))
        self.assertEqual(said, "Files has quit: process 2659 ended.")
        # Only the file manager: the Firefox it started is left running.
        self.assertEqual(sender.sent, [(2659, signal.SIGTERM, 5000)])
        self.assertTrue(procctl.alive(self.proc.root, 7000, 5000))

    def test_a_test_desktop_or_process_table_never_meets_the_real_sender_and_root_stops_nothing(self):
        self.proc.add(4242, "mousepad")
        self.desk.open("mousepad", "Untitled 1 - Mousepad", 4242)
        refusal = "No signal sender is set for this desktop, so I signal nothing."
        # A fake process table, and the real /proc with a fake desktop: neither reaches the real sender.
        self.assertEqual(procctl.run_stop_app({"app": "mousepad"}, self._ctx(send_signal=None)), refusal)
        self.assertEqual(procctl.run_stop_app({"app": "mousepad"}, self._ctx(send_signal=None, proc=None)), refusal)
        # The real sender is chosen only for the real desktop and the real /proc (nothing is sent here).
        real = procctl._system(SimpleNamespace(desktop=Desktop()))
        assert not isinstance(real, str)
        self.assertIs(real.send, procctl.send_signal)
        self.assertIsNone(procctl._pinger(self._ctx()))
        self.assertIs(procctl._pinger(SimpleNamespace(desktop=Desktop())), procctl.ping_windows)
        with mock.patch.object(procctl.os, "getuid", return_value=0):
            self.assertEqual(self._run("mousepad"), "Voice OS is running as root, so it stops no programs.")
        self.assertEqual(self.sent, [])

    def test_the_terminal_and_numbers_are_refused_and_kill_says_what_to_say(self):
        cases = {
            "quit the terminal": "I do not quit terminals",
            "force quit terminal": "I do not quit terminals",
            "kill process 1234": "I do not stop processes by number",
            "kill process twelve thirty four": "I do not stop processes by number",
            "terminate 4321": "I do not stop processes by number",
            "kill firefox": "Say quit firefox. If it does not quit, say force quit firefox.",
        }
        for phrase, said in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertTrue(found.refusal.startswith(said), found.refusal)

    def test_every_stoppable_app_is_an_allowlisted_app_and_its_program_is_the_one_voice_os_starts(self):
        self.assertNotIn("terminal", procctl.STOPPABLE)
        for key, (_word, programs) in procctl.STOPPABLE.items():
            with self.subTest(app=key):
                self.assertIn(key, APPS)
                self.assertEqual(programs[0], APPS[key].launch[0])
                self.assertFalse({program.casefold() for program in programs} & procctl.NEVER)


class ActorRefusalTests(unittest.TestCase):
    """The same refusals in the approval flow (voice_os.ptt): the approve of a quit or a restart signals nothing when
    the app's window names a process that is never signalled, the step is recorded unverified, and a force quit
    after such a refusal is not a second step (nothing was asked to quit), so SIGKILL never reaches it either."""

    def setUp(self):
        _short_waits(self)
        self.proc = FakeProc()

    def _ready(self, pid: int, comm: str, **extra):
        desk = AppDesk()
        self.proc.add(pid, comm, f"/usr/bin/{comm}", **extra)
        desk.open("mousepad", "notes.txt - Mousepad", pid)
        actor = _actor(desk)
        actor.runtime.proc = self.proc.root
        sender = Sender(self.proc, desk)
        actor.runtime.send_signal = sender
        return actor, sender

    def test_an_approved_quit_or_restart_signals_nothing_when_the_window_names_a_protected_process(self):
        cases = {
            # A window that names process 1, another user's program, a kernel thread, a program that is not the app's.
            1: ("mousepad", {}, "I will not stop Mousepad: process 1 is the system's own."),
            301: ("mousepad", {"uid": os.getuid() + 1}, "I will not stop Mousepad: process 301 belongs to another user."),
            302: ("mousepad", {"flags": 0x00200000}, "I will not stop Mousepad: process 302 is part of the system."),
            303: ("xfdesktop", {}, "Mousepad's window names process 303, which runs xfdesktop, not Mousepad, so I leave "
                                   "it alone."),
        }
        for pid, (comm, extra, said) in cases.items():
            for phrase, capability in (("quit mousepad", "stop_app"), ("restart mousepad", "restart_app")):
                with self.subTest(pid=pid, phrase=phrase):
                    actor, sender = self._ready(pid, comm, **extra)
                    self.assertTrue(actor.accept(phrase).startswith("Say approve to quit Mousepad"))
                    self.assertEqual(sender.sent, [])
                    self.assertEqual(actor.accept("approve"), said)
                    self.assertEqual(sender.sent, [])
                    record = actor.runtime.audit.records[-1]
                    self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                                     (capability, 2, "spoken", False))
                    # Nothing was asked to quit, so there is nothing to force: SIGKILL is never a first signal.
                    actor.accept("force quit mousepad")
                    self.assertTrue(actor.accept("approve submit").startswith("Say quit mousepad first."))
                    self.assertEqual(sender.sent, [])
                    self.assertTrue(procctl.alive(self.proc.root, pid, 5000))


class StatusTests(unittest.TestCase):
    def setUp(self):
        _short_waits(self)
        self.proc = FakeProc()
        self.desk = AppDesk()
        # Firefox's tree as seen 2026-11-02: the content processes sit under the fork server, and both rewrote
        # their command lines into one string of words.
        firefox = "/snap/firefox/7084/usr/lib/firefox/firefox"
        self.proc.add(7000, "firefox", firefox, cpu=500)
        self.proc.add(7005, "forkserver", ppid=7000, title=f"{firefox} -contentproc -ipcHandle 0 -signalPipe 1")
        self.proc.add(7010, "Isolated Web Co", ppid=7005, cpu=900,
                      title=f"{firefox} -contentproc -isForBrowser -appDir /snap/firefox/7084/usr/lib/firefox/browser 8 tab")
        self.proc.add(7020, "Socket Process", ppid=7000, title=f"{firefox} -contentproc -parentBuildID 1")
        self.proc.add(8000, "bash", ppid=1)
        self.wid = self.desk.open("firefox", "Robotics - Mozilla Firefox", 7000)
        self.actor = _actor(self.desk)
        self.actor.runtime.proc = self.proc.root

    def test_an_idle_app_is_said_with_its_cpu_and_the_limit_of_what_proc_can_show(self):
        said = self.actor.accept("is firefox responding")
        self.assertEqual(said, "Firefox is running and idle: 0 percent of one core, 4 processes. A frozen window can "
                               "look idle too; if it does not answer, say quit firefox.")
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                         ("app_status", 0, "not_required", True))
        self.assertEqual(record["evidence"], "1 main process read from /proc: state S, 0 percent of a core; ping: not asked")

    def test_a_busy_app_counts_its_content_processes_too(self):
        ticks = os.sysconf("SC_CLK_TCK")
        with mock.patch.object(procctl, "_pause", lambda _seconds: self.proc.burn(7010, ticks * 2)):
            said = self.actor.accept("is the browser frozen")
        self.assertTrue(said.startswith("Firefox is busy: 200 percent of one core over the last second, across 4 "
                                        "processes."), said)

    def test_a_rewritten_command_line_still_names_its_program(self):
        found = procctl.read_proc(self.proc.root, 7010)
        assert found is not None
        self.assertEqual((found.comm, found.program), ("Isolated Web Co", "firefox"))
        self.assertTrue(procctl.runs_app(found, "firefox"))
        self.proc.add(5300, "code", title="/usr/share/code/code --type=zygote --no-zygote-sandbox")
        helper = procctl.read_proc(self.proc.root, 5300)
        assert helper is not None
        self.assertEqual(helper.program, "code")

    def test_a_window_that_answers_the_ping_is_responding(self):
        asked: list[tuple[list[int], float]] = []
        self.actor.runtime.ping_windows = lambda windows, seconds: asked.append((windows, seconds)) or {self.wid: 12}
        said = self.actor.accept("is firefox responding")
        self.assertEqual(said, "Firefox is responding: its window answered in 12 milliseconds, and it is idle: 0 percent "
                               "of one core, 4 processes.")
        self.assertEqual(asked, [([self.wid], procctl.PING_SECONDS)])
        self.assertTrue(self.actor.runtime.audit.records[-1]["evidence"].endswith("ping: 1 answered, 0 silent"))

    def test_a_window_that_does_not_answer_is_not_responding_whatever_its_cpu(self):
        self.actor.runtime.ping_windows = lambda windows, seconds: {self.wid: "silent"}
        said = self.actor.accept("is firefox not responding")
        self.assertEqual(said, "Firefox is not responding: its window did not answer within 2 seconds, and it is idle: "
                               "0 percent of one core, 4 processes. If it stays stuck, say quit firefox.")
        ticks = os.sysconf("SC_CLK_TCK")
        with mock.patch.object(procctl, "_pause", lambda _seconds: self.proc.burn(7000, ticks)):
            said = self.actor.accept("is firefox stuck")
        self.assertTrue(said.startswith("Firefox is not responding: its window did not answer within 2 seconds, and it "
                                        "is busy: 100 percent of one core"), said)

    def test_the_cpu_share_is_counted_over_the_sample_alone_not_while_the_ping_waited(self):
        # A silent window keeps the ping waiting up to PING_SECONDS; the main process's work in that time is not part
        # of the second the share is said over. Here it used two seconds of CPU while the ping waited, then half a
        # core during the sample.
        ticks = os.sysconf("SC_CLK_TCK")

        def ping(windows, seconds):
            self.proc.burn(7000, ticks * 2)
            return {self.wid: "silent"}

        self.actor.runtime.ping_windows = ping
        with mock.patch.object(procctl, "_pause", lambda _seconds: self.proc.burn(7000, ticks // 2)):
            said = self.actor.accept("is firefox responding")
        self.assertEqual(said, "Firefox is not responding: its window did not answer within 2 seconds, and it is idle: "
                               "50 percent of one core, 4 processes. If it stays stuck, say quit firefox.")
        self.assertIn("50 percent of a core", self.actor.runtime.audit.records[-1]["evidence"])

    def test_a_window_that_cannot_be_asked_leaves_the_answer_to_proc(self):
        self.actor.runtime.ping_windows = lambda windows, seconds: {self.wid: "cannot"}
        self.assertTrue(self.actor.accept("is firefox responding").startswith("Firefox is running and idle"))
        self.actor.runtime.ping_windows = lambda windows, seconds: {}
        self.assertTrue(self.actor.accept("is firefox responding").startswith("Firefox is running and idle"))

    def test_the_programs_an_app_started_are_not_counted_as_the_app(self):
        # Thunar started Firefox (seen 2026-11-02): Firefox's work is not the file manager being busy.
        self.proc.add(2659, "Thunar", "Thunar")
        self.proc.add(7000, "firefox", "/snap/firefox/7084/usr/lib/firefox/firefox", ppid=2659, cpu=500)
        self.desk.open("thunar", "Downloads - Thunar", 2659)
        ticks = os.sysconf("SC_CLK_TCK")
        with mock.patch.object(procctl, "_pause", lambda _seconds: self.proc.burn(7010, ticks * 3)):
            said = self.actor.accept("is the file manager responding")
        self.assertEqual(said, "Files is running and idle: 0 percent of one core, 1 process. A frozen window can look "
                               "idle too; if it does not answer, say quit files.")

    def test_a_stopped_or_ended_process_is_said_plainly(self):
        self.proc.add(7000, "firefox", "/snap/firefox/7084/usr/lib/firefox/firefox", state="T")
        self.assertTrue(self.actor.accept("is firefox responding").startswith("Firefox is paused"))
        self.proc.add(7000, "firefox", state="Z")
        self.assertTrue(self.actor.accept("is firefox stuck").startswith("Firefox has ended"))
        self.assertEqual(self.actor.accept("is mousepad responding"), "Mousepad is not open.")


class SenderTests(unittest.TestCase):
    """The real sender (procctl.send_signal) with the pidfd calls replaced: os.pidfd_open hands out a descriptor of
    /dev/null and signal.pidfd_send_signal only records, so no process is signalled. /proc is a FakeProc."""

    def setUp(self):
        self.proc = FakeProc()
        self.proc.add(4242, "mousepad", "/usr/bin/mousepad", start=5000)
        self.opened: list[int] = []
        self.sent: list[tuple[int, int]] = []
        self.open_error: OSError | None = None
        self.send_error: OSError | None = None
        for target, fake in ((procctl.os, "pidfd_open"), (procctl.signal, "pidfd_send_signal")):
            patcher = mock.patch.object(target, fake, getattr(self, f"_{fake}"))
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(procctl, "PROC", self.proc.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _pidfd_open(self, pid: int) -> int:
        if self.open_error is not None:
            raise self.open_error
        handle = os.open(os.devnull, os.O_RDONLY)
        self.opened.append(handle)
        return handle

    def _pidfd_send_signal(self, handle: int, number: int) -> None:
        if self.send_error is not None:
            raise self.send_error
        self.sent.append((handle, number))

    def _closed(self) -> bool:
        for handle in self.opened:
            try:
                os.fstat(handle)
            except OSError:
                continue
            os.close(handle)
            return False
        return True

    @with_grant("signal")
    def test_the_signal_goes_through_the_pidfd_of_the_same_process(self):
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "")
        self.assertEqual(self.sent, [(self.opened[0], signal.SIGTERM)])
        self.assertTrue(self._closed())

    @with_grant("signal")
    def test_a_number_that_a_newer_process_took_is_never_signalled(self):
        # The process asked to quit ended and a new one took its number: the start time differs.
        self.proc.end(4242)
        self.proc.add(4242, "mousepad", "/usr/bin/mousepad", start=9999)
        self.assertEqual(procctl.send_signal(4242, signal.SIGKILL, 5000), "gone")
        self.proc.end(4242)
        self.assertEqual(procctl.send_signal(4242, signal.SIGKILL, 5000), "gone")
        self.assertEqual(self.sent, [])
        self.assertTrue(self._closed())

    @with_grant("signal")
    def test_an_ended_process_is_not_signalled(self):
        self.proc.end(4242, zombie=True)
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "gone")
        self.open_error = ProcessLookupError()
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "gone")
        self.assertEqual(self.sent, [])
        self.assertTrue(self._closed())

    @with_grant("signal")
    def test_a_refused_signal_says_why_and_the_pidfd_is_closed(self):
        self.send_error = PermissionError(1, "Operation not permitted")
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "it is not permitted")
        self.send_error = ProcessLookupError(3, "No such process")
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "gone")
        self.open_error = PermissionError(1, "Operation not permitted")
        self.assertEqual(procctl.send_signal(4242, signal.SIGTERM, 5000), "Operation not permitted")
        self.assertEqual(self.sent, [])
        self.assertEqual(len(self.opened), 2)
        self.assertTrue(self._closed())


class PingTests(unittest.TestCase):
    def test_the_helper_runs_isolated_with_plain_numbers_and_its_lines_are_read_strictly(self):
        calls: list[tuple[list[str], dict]] = []

        def run(argv, **options):
            calls.append((argv, options))
            return SimpleNamespace(returncode=0, stdout=b"11 15\n12 silent\n13 cannot\n99 4\nnoise\n11 maybe\n")

        self.assertEqual(procctl.ping_windows([11, 12, 13], 2.0, run=run), {11: 15, 12: "silent", 13: "cannot"})
        argv, options = calls[0]
        self.assertEqual(argv, [sys.executable, "-I", str(SRC / "voice_os" / "xping.py"), "2", "11", "12", "13"])
        self.assertNotIn("shell", options)
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertEqual(procctl.ping_windows([], 2.0, run=run), {})
        self.assertEqual(len(calls), 1)

    def test_a_helper_that_fails_or_cannot_start_asks_nothing(self):
        failed = SimpleNamespace(returncode=1, stdout=b"11 15\n")
        self.assertEqual(procctl.ping_windows([11], 2.0, run=lambda argv, **options: failed), {})

        def broken(argv, **options):
            raise subprocess.TimeoutExpired(argv, 7)

        self.assertEqual(procctl.ping_windows([11], 2.0, run=broken), {})

    @unittest.skipUnless(ctypes.sizeof(ctypes.c_long) == 8, "the offsets below are those of 64-bit Linux")
    def test_the_event_layouts_match_xlib(self):
        # From X11/Xlib.h, compiled with gcc on this laptop (2026-11-02).
        self.assertEqual(ctypes.sizeof(xping.Event), 192)
        self.assertEqual(ctypes.sizeof(xping.ClientMessage), 96)
        self.assertEqual([getattr(xping.ClientMessage, name).offset for name, _kind in xping.ClientMessage._fields_],
                         [0, 8, 16, 24, 32, 40, 48, 56])
        self.assertEqual(ctypes.sizeof(xping.ErrorEvent), 40)
        self.assertEqual([getattr(xping.ErrorEvent, name).offset for name, _kind in xping.ErrorEvent._fields_],
                         [0, 8, 16, 24, 32, 33, 34])

    def test_without_a_display_the_helper_asks_nothing_and_says_nothing(self):
        env = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY"}}
        done = subprocess.run([sys.executable, "-I", str(SRC / "voice_os" / "xping.py"), "0.2", "123"], env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False)
        self.assertEqual((done.returncode, done.stdout), (0, b""), done.stderr[-400:])
        bad = subprocess.run([sys.executable, "-I", str(SRC / "voice_os" / "xping.py"), "soon"], env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False)
        self.assertEqual(bad.returncode, 2)


class PhraseTests(unittest.TestCase):
    def test_phrases_tiers_and_what_stays_as_it_was(self):
        cases = {
            "quit mousepad": ("stop_app", "mousepad", 2),
            "exit the vs code app": ("stop_app", "vs code", 2),
            "end the firefox process": ("stop_app", "firefox", 2),
            "can you quit my task manager please": ("stop_app", "task manager", 2),
            "force quit firefox": ("force_stop_app", "firefox", 3),
            "force mousepad to close": ("force_stop_app", "mousepad", 3),
            "restart the file manager": ("restart_app", "files", 2),
            "is vs code not responding": ("app_status", "vs code", 0),
        }
        for phrase, (capability, app, tier) in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertEqual((found.capability, found.arguments), (capability, {"app": app}))
                self.assertEqual(tier_for(found.capability, found.arguments, CAPABILITIES), tier)
        # "stop" alone cancels; media and window phrases keep their meaning; other programs are not named.
        self.assertEqual(parse("stop").name, "stop")
        self.assertEqual(parse("stop the music").name, "media_control")
        self.assertEqual(parse("close mousepad").name, "close_window")
        for phrase in ("stop", "pause", "stop the music", "close mousepad", "close firefox"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(procctl.match(phrase))
        for phrase in ("stop firefox", "quit vim", "quit", "is it responding", "quit smoking"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(control_command(phrase))
        # "exit" quits no program: "exit full screen" is the keys pack's F11 (voice_os.keyactions), never a stop.
        self.assertIsNone(procctl.match("exit full screen"))
        self.assertEqual(control_command("exit full screen"),
                         Control("key_action", {"action": "full_screen", "times": "1", "wid": "-", "class": "-",
                                                 "title": "-"}))


if __name__ == "__main__":
    unittest.main()
