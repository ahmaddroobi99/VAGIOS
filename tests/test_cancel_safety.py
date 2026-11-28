"""REQ-P7-001: Stop, a step timeout and quitting Voice OS end the task's own helpers, never an application it opened.

The cancel token sends SIGTERM to every process group it tracks, then SIGKILL to one that ignores it (voice_os.cancel). Stop, Escape, the Stop button,
a step that runs past its time limit and the Voice OS window closing all cancel it. These tests start real processes
(``sleep`` in its own session, the way the launchers start Firefox, a terminal or an editor) and look at whether each
one is still running afterwards: an application a task opened must be; a helper the task started for itself (a
command, OCR, speech) must not be.
"""

from __future__ import annotations

import contextvars
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_appcatalog import Context as CatalogContext
from tests.test_appcatalog import Menu, _usual
from tests.test_m1 import Desk
from tests.test_m2 import step
from voice_os import commands, desktopitems, devtools, editor, fileagent, folderpick, folders, projectreport, projects
from voice_os.appcatalog import run_open_installed_app
from voice_os.apps import APPS, focus_or_launch
from voice_os.cancel import Cancelled, CancelToken
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.registry import CAPABILITIES, Capability
from voice_os.runtime import Runtime
from voice_os.sites import _HOSTS, open_https
from voice_os.task import Task
from tests.grants import with_grant

# The contract every capability states (voice_os.contracts); these fakes only stand in for one.
FAKE_CONTRACT = {"verify_level": "self_reported", "method": "read", "target_kind": "none",
                 "expects": "The fake step says what it did.", "effects": frozenset(),
                 "category": "search-information", "rollback": "", "reversible": "yes"}

# Found before any test narrows PATH (the app-menu fixture does).
SLEEP = shutil.which("sleep") or "/bin/sleep"
# Long enough for a SIGTERM'd sleep to be gone, so "still running" after it means it was not signalled.
GRACE = 0.5

WINDOWS = {
    "firefox": ("firefox", "Mozilla Firefox", 1200, 800),
    "terminal": ("xfce4-terminal", "Voice OS terminal", 900, 600),
    "mousepad": ("mousepad", "Untitled - Mousepad", 900, 700),
    "vscode": ("code", "Welcome - Visual Studio Code", 1200, 800),
    "files": ("thunar", "Home - File Manager", 900, 600),
    "task_manager": ("xfce4-taskmanager", "Task Manager", 900, 600),
}


class Processes:
    """Every process a test starts, ended at cleanup whatever the test did."""

    def __init__(self, test: unittest.TestCase) -> None:
        self.started: list[subprocess.Popen[bytes]] = []
        test.addCleanup(self.end)

    def start(self) -> subprocess.Popen[bytes]:
        process = subprocess.Popen([SLEEP, "60"], start_new_session=True, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        self.started.append(process)
        return process

    def end(self) -> None:
        for process in self.started:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    pass
                process.wait(timeout=5)


class Launcher:
    """A spawn that starts a real process, as the real launchers do, then shows its window, or hears Stop."""

    def __init__(self, processes: Processes, desk: Desk | None = None, window: tuple | None = None,
                 stop: CancelToken | None = None) -> None:
        self.processes = processes
        self.desk = desk
        self.window = window
        # Cancelled right after the start: the user said stop while the program was starting.
        self.stop = stop
        self.argv: list[tuple[str, ...]] = []
        self.started: list[subprocess.Popen[bytes]] = []

    def __call__(self, argv):
        self.argv.append(tuple(argv))
        process = self.processes.start()
        self.started.append(process)
        if self.stop is not None:
            self.stop.cancel()
        if self.desk is not None and self.window is not None:
            self.desk.add(*self.window)
        return process


def running(process: subprocess.Popen[bytes]) -> bool:
    """Still running after the grace a SIGTERM needs."""
    try:
        process.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        return True
    return False


def ended(process: subprocess.Popen[bytes]) -> bool:
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        return False
    return True


def waiting(processes: Processes, started: dict, seconds: float) -> Capability:
    """A step that starts a helper of its own on the cancel token (a command, OCR) and works until stopped."""

    def run(_arguments, ctx):
        helper = processes.start()
        ctx.cancel.track(helper)
        started["helper"] = helper
        while True:
            ctx.cancel.check()
            time.sleep(0.02)

    return Capability("wait", 1, seconds, 0, False, frozenset(), run, lambda *_: (False, "not checked"), **FAKE_CONTRACT)


def runtime_for(desk: Desk, token: CancelToken, launcher: Launcher, wait: Capability, folder: str) -> Runtime:
    runtime = Runtime(desk, token, spawn=launcher,
                      capabilities={"launch_application": CAPABILITIES["launch_application"], "wait": wait}, gateway=memory_gateway())
    # An empty /proc stand-in: the memory check before a start passes whatever this machine has free.
    runtime.proc = Path(folder)
    return runtime


class StopLeavesOpenedAppsRunning(unittest.TestCase):
    """001.1, 001.3: Stop (also Escape, the Stop button and the window closing) cancels the task, not the app."""

    def test_stop_after_an_app_opened_leaves_it_running(self):
        for key in ("firefox", "terminal", "mousepad", "vscode", "files", "task_manager"):
            with self.subTest(app=key):
                desk, token = Desk(), CancelToken()
                launcher = Launcher(Processes(self), desk, WINDOWS[key])
                self.assertEqual(focus_or_launch(APPS[key], desk, token, spawn=launcher), f"{APPS[key].label} is open.")
                self.assertEqual(launcher.argv, [APPS[key].launch])
                token.cancel()
                with self.assertRaises(Cancelled):
                    token.check()
                self.assertTrue(running(launcher.started[0]), f"Stop ended the {APPS[key].label} it had opened")

    def test_stop_while_an_app_starts_does_not_focus_it_and_leaves_it_running(self):
        for key in ("firefox", "terminal", "mousepad"):
            with self.subTest(app=key):
                desk, token = Desk(), CancelToken()
                launcher = Launcher(Processes(self), desk, WINDOWS[key], stop=token)
                with self.assertRaises(Cancelled):
                    focus_or_launch(APPS[key], desk, token, spawn=launcher)
                # 001.2: nothing after the start runs; the window is not brought forward.
                self.assertEqual(desk.activated, [])
                self.assertTrue(running(launcher.started[0]), f"Stop ended the {APPS[key].label} as it started")

    def test_a_firefox_started_for_a_page_survives_stop(self):
        self.assertIn("github.com", _HOSTS)
        with tempfile.TemporaryDirectory() as folder:
            desk, token = Desk(), CancelToken()
            launcher = Launcher(Processes(self), desk, ("firefox", "GitHub - Mozilla Firefox", 1200, 800))
            said = open_https("https://github.com/", "GitHub", "GitHub", desk, token, spawn=launcher, proc=Path(folder))
            self.assertEqual(said, "GitHub is open.")
            # Firefox was closed, so this process is Firefox itself, with every window and tab it restores.
            self.assertEqual(launcher.argv, [("firefox", "--new-tab", "https://github.com/")])
            token.cancel()
            self.assertTrue(running(launcher.started[0]), "Stop ended the Firefox it had started")

            desk, token = Desk(), CancelToken()
            starting = Launcher(Processes(self), desk, ("firefox", "GitHub - Mozilla Firefox", 1200, 800), stop=token)
            with self.assertRaises(Cancelled):
                open_https("https://github.com/", "GitHub", "GitHub", desk, token, spawn=starting, proc=Path(folder))
            self.assertEqual(desk.activated, [])
            self.assertTrue(running(starting.started[0]), "Stop ended Firefox as it started")

    @with_grant("file_write")
    def test_every_launcher_leaves_what_it_started_running_when_stop_comes_during_the_start(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "home"
            for name in ("Documents", "Desktop/Projects", "demo"):
                (home / name).mkdir(parents=True)
            (home / "demo" / "app.py").write_text("print('hello')\n", encoding="utf-8")
            (home / "Documents" / "notes.txt").write_text("my notes\n", encoding="utf-8")
            library = FileLibrary((ApprovedRoot("demo", home / "demo"),))
            menu = Menu(self)
            _usual(menu)

            def ctx(token, launcher):
                return SimpleNamespace(files=library, notes={}, cancel=token, spawn=launcher, desktop=Desk(),
                                       dry_run=False, home=home, reports_dir=Path(folder) / "reports")

            def catalog(token, launcher):
                context = CatalogContext(Desk(), menu, launcher)
                context.cancel = token
                return run_open_installed_app({"name": "calculator"}, context)

            plenty = mock.patch.object(projects, "available_memory_bytes", return_value=6 * 1024 ** 3)
            self.addCleanup(plenty.stop)
            plenty.start()
            cases = {
                "a file in VS Code": lambda c: editor.run_open_file({"project": "demo", "file": "app.py", "line": "3"}, c),
                "a project in VS Code": lambda c: projects.run_open_project({"project": "demo"}, c),
                "a project summary in Mousepad": lambda c: projectreport.run_project_summary({"project": "demo"}, c),
                "a home folder in Thunar": lambda c: folders.run_open_folder({"folder": "documents"}, c),
                "a desktop folder in Thunar": lambda c: desktopitems.run_open_desktop_folder({"name": "projects"}, c),
                "a picked folder in Thunar": lambda c: folderpick.open_path(c, home / "Documents"),
                "a found file in its editor": lambda c: fileagent.open_in_editor(c, home / "Documents" / "notes.txt"),
            }
            for label, call in cases.items():
                with self.subTest(launcher=label):
                    token = CancelToken()
                    launcher = Launcher(Processes(self), stop=token)
                    with self.assertRaises(Cancelled):
                        call(ctx(token, launcher))
                    self.assertEqual(len(launcher.started), 1, launcher.argv)
                    self.assertTrue(running(launcher.started[0]), f"Stop ended {label} as it started")
            with self.subTest(launcher="an installed app from the menu"):
                token = CancelToken()
                launcher = Launcher(Processes(self), stop=token)
                with self.assertRaises(Cancelled):
                    catalog(token, launcher)
                self.assertEqual(launcher.argv, [("gtk-launch", "mate-calc")])
                self.assertTrue(running(launcher.started[0]), "Stop ended the installed app as it started")


class TimeoutLeavesOpenedAppsRunning(unittest.TestCase):
    """001.4, 001.5: a step past its time limit ends that step's helper, not the app an earlier step opened."""

    def test_a_timeout_in_a_later_step_ends_its_helper_and_not_the_app_an_earlier_step_opened(self):
        processes, started = Processes(self), {}
        desk, token = Desk(), CancelToken()
        launcher = Launcher(processes, desk, WINDOWS["mousepad"])
        with tempfile.TemporaryDirectory() as folder:
            runtime = runtime_for(desk, token, launcher, waiting(processes, started, 0.3), folder)
            task = Task("two", "Open Mousepad, then wait.", 1,
                        [step("launch_application", {"app": "mousepad"}), step("wait", {})])
            self.assertEqual(runtime.execute(task), "That timed out.")
        self.assertEqual(launcher.argv, [APPS["mousepad"].launch])
        self.assertEqual([record["evidence"] for record in runtime.audit.records][-1], "timeout")
        self.assertTrue(ended(started["helper"]), "the timed-out step's helper still runs")
        self.assertTrue(running(launcher.started[0]), "the timeout ended the Mousepad the first step opened")


class StopDuringAPlan(unittest.TestCase):
    """001.1, 001.2: Stop during a later step cancels it and every step after it; the app opened before stays."""

    def test_stop_during_a_later_step_stops_the_plan_and_leaves_the_opened_app_running(self):
        processes, started = Processes(self), {}
        desk, token = Desk(), CancelToken()
        launcher = Launcher(processes, desk, WINDOWS["mousepad"])

        def stop_when_the_helper_runs():
            end = time.monotonic() + 10
            while "helper" not in started and time.monotonic() < end:
                time.sleep(0.01)
            token.cancel()

        with tempfile.TemporaryDirectory() as folder:
            runtime = runtime_for(desk, token, launcher, waiting(processes, started, 10.0), folder)
            task = Task("three", "Open Mousepad, wait, open a terminal.", 1,
                        [step("launch_application", {"app": "mousepad"}), step("wait", {}),
                         step("launch_application", {"app": "terminal"})])
            stopper = threading.Thread(target=stop_when_the_helper_runs, daemon=True)
            stopper.start()
            self.assertEqual(runtime.execute(task), "Stopped. It may have taken effect.")
            stopper.join(5)
        self.assertEqual(task.status, "cancelled")
        self.assertEqual(runtime.audit.records[-1]["approval"], "cancelled")
        # The terminal step never ran.
        self.assertEqual(launcher.argv, [APPS["mousepad"].launch])
        self.assertTrue(ended(started["helper"]), "the stopped step's helper still runs")
        self.assertTrue(running(launcher.started[0]), "Stop ended the Mousepad the first step opened")


class RepeatedStop(unittest.TestCase):
    """001.6: a second and third Stop are safe, raise nothing and end nothing more."""

    def test_stopping_twice_is_safe_and_ends_only_the_helper(self):
        processes = Processes(self)
        desk, token = Desk(), CancelToken()
        launcher = Launcher(processes, desk, WINDOWS["mousepad"])
        self.assertEqual(focus_or_launch(APPS["mousepad"], desk, token, spawn=launcher), "Mousepad is open.")
        helper = processes.start()
        token.track(helper)
        token.cancel()
        token.cancel()
        self.assertTrue(ended(helper))
        token.cancel()
        for _ in range(2):
            with self.assertRaises(Cancelled):
                token.check()
        self.assertTrue(running(launcher.started[0]), "a repeated Stop ended the Mousepad the task had opened")
        # A helper started after Stop is ended at once.
        late = processes.start()
        token.track(late)
        self.assertTrue(ended(late))


class UnrelatedProcesses(unittest.TestCase):
    """001.7: cancellation touches only the task's own helpers: not your programs, not your files."""

    def test_stop_leaves_your_own_programs_and_files_alone(self):
        processes = Processes(self)
        yours = processes.start()
        with tempfile.TemporaryDirectory() as folder:
            notes = Path(folder) / "notes.txt"
            notes.write_text("unsaved work stays\n", encoding="utf-8")
            desk, token = Desk(), CancelToken()
            launcher = Launcher(processes, desk, WINDOWS["mousepad"])
            self.assertEqual(focus_or_launch(APPS["mousepad"], desk, token, spawn=launcher), "Mousepad is open.")
            helper = processes.start()
            token.track(helper)
            token.cancel()
            self.assertTrue(ended(helper))
            self.assertTrue(running(yours), "Stop ended a program the task never started")
            self.assertTrue(running(launcher.started[0]), "Stop ended the editor that holds your file")
            self.assertEqual(notes.read_text(encoding="utf-8"), "unsaved work stays\n")


# A helper that ignores SIGTERM, as a build or a dev server that traps it does, and leaves a mark every 20 ms.
STUBBORN = """import os, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
with open("pid", "w") as handle:
    handle.write(str(os.getpid()))
print("started", flush=True)
while True:
    with open("ticks", "a") as handle:
        handle.write(f"{time.time()}\\n")
    time.sleep(0.02)
"""


class StubbornHelpers(unittest.TestCase):
    """AGENTS.md section 4: Stop and a time limit end a helper that ignores SIGTERM too, and Stop's last side effect
    comes within 500 ms of it."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "stubborn.py").write_text(STUBBORN, encoding="utf-8")
        self.addCleanup(self.end_ours)
        patcher = mock.patch.object(commands, "LOGS", self.root / "logs")
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(devtools, "RUNS", self.root / "runs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def end_ours(self) -> None:
        """Ends the helper only when that process id is still this test's script (never another program)."""
        try:
            pid = int((self.root / "pid").read_text())
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
        except (OSError, ValueError):
            return
        if str(self.root).encode() in cmdline or b"stubborn.py" in cmdline:
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass

    def started(self) -> bool:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if (self.root / "ticks").exists():
                return True
            time.sleep(0.01)
        return False

    def last_tick(self) -> float:
        lines = (self.root / "ticks").read_text().split()
        return float(lines[-1])

    def gone(self) -> bool:
        pid = int((self.root / "pid").read_text())
        try:
            os.killpg(pid, 0)
        except OSError:
            return True
        return False

    def context(self, token: CancelToken) -> SimpleNamespace:
        return SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", self.root),)), notes={}, cancel=token,
                               desktop=None)

    def in_thread(self, work) -> tuple[threading.Thread, dict]:
        box: dict = {}

        def run() -> None:
            try:
                box["said"] = work()
            except Cancelled as stop:
                box["cancelled"] = str(stop) or True

        # The work runs on its own thread as a capability's step runs on the runtime's worker: in a copy of the
        # caller's context, so it holds the test's grant (a thread started without one holds nothing, BC-7).
        thread = threading.Thread(target=contextvars.copy_context().run, args=(run,), daemon=True)
        thread.start()
        return thread, box

    @with_grant("spawn")
    def test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second(self):
        token = CancelToken()
        ctx = self.context(token)
        thread, box = self.in_thread(lambda: commands.run_command({"project": "demo", "line": "python3 stubborn.py"},
                                                                  ctx))
        self.assertTrue(self.started())
        stopped = time.time()
        token.cancel()
        thread.join(3)
        self.assertFalse(thread.is_alive(), "Stop did not end a command that ignores SIGTERM")
        self.assertIn("cancelled", box)
        time.sleep(0.2)
        self.assertTrue(self.gone(), "the command's process group still runs after Stop")
        self.assertLess(self.last_tick() - stopped, 0.5, "the command went on acting more than 500 ms after Stop")

    @with_grant("spawn")
    def test_a_command_past_its_time_limit_that_ignores_sigterm_still_ends(self):
        ctx = self.context(CancelToken())
        with mock.patch.object(commands, "WORK_SECONDS", 0.3):
            thread, box = self.in_thread(
                lambda: commands.run_command({"project": "demo", "line": "python3 stubborn.py"}, ctx))
            thread.join(4)
        self.assertFalse(thread.is_alive(), "a command that ignores SIGTERM ran on past its time limit")
        self.assertEqual(box.get("said"), "python3 stubborn.py ran too long, so I stopped it.")
        self.assertTrue(self.gone())
        self.assertFalse(commands.verify_run_command({"line": "python3 stubborn.py"}, ctx, box["said"])[0])

    @with_grant("spawn")
    def test_a_test_run_past_its_time_limit_that_ignores_sigterm_still_ends(self):
        ctx = self.context(CancelToken())
        command = devtools.TestCommand(["python3", "stubborn.py"], "pytest")
        with mock.patch.object(devtools, "TEST_SECONDS", 0.3):
            thread, box = self.in_thread(lambda: devtools.execute_tests(ApprovedRoot("demo", self.root), command, ctx))
            thread.join(4)
        self.assertFalse(thread.is_alive(), "a test run that ignores SIGTERM ran on past its time limit")
        self.assertTrue(box["said"].timed_out)
        self.assertTrue(self.gone())

    def test_a_helper_that_ended_and_was_waited_for_is_not_signalled_by_a_later_stop(self):
        processes = Processes(self)
        token = CancelToken()
        helper = processes.start()
        token.track(helper)
        helper.kill()
        helper.wait(timeout=5)
        with mock.patch("voice_os.cancel.os.killpg") as killpg:
            token.cancel()
        killpg.assert_not_called()

    @with_grant("spawn")
    def test_a_finished_command_is_no_longer_tracked(self):
        (self.root / "a.txt").write_text("one\n")
        token = CancelToken()
        child = token.child()
        ctx = self.context(child)
        said = commands.run_command({"project": "demo", "line": "wc -l a.txt"}, ctx)
        self.assertIn("finished", said)
        devtools.execute_tests(ApprovedRoot("demo", self.root), devtools.TestCommand(["true"], "pytest"), ctx)
        self.assertEqual((token._groups, child._groups), ({}, {}), "a finished helper stays on the token")

    def test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second(self):
        process = subprocess.Popen(["python3", "stubborn.py"], cwd=self.root, start_new_session=True,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (self.end_ours(), process.wait(5)))
        token = CancelToken()
        token.track(process)
        self.assertTrue(self.started())
        stopped = time.time()
        token.cancel()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("Stop left running a helper that ignores SIGTERM")
        self.assertLess(self.last_tick() - stopped, 0.5, "the helper went on acting more than 500 ms after Stop")


if __name__ == "__main__":
    unittest.main()
