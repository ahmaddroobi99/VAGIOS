"""M8.1 exit criterion 3 on the fault harness (tests/faults.py, Faults.on_grant): what a step acts on changes once its
approval is granted, before the step runs, and nothing is redirected. One test per bound target kind (window, tab,
file, project, job; voice_os.contracts.BOUND_KINDS), each with real capabilities on the existing fakes (and one
stand-in click for a window step with no window check of its own):

- unchanged, the approved step acts once, on the approved target (so the observation below can see an effect);
- changed on grant, it acts on neither the approved target nor its replacement, and says the target changed.

Effects are observed where they would land: keys by window (tests.test_keyactions.KeyDesk), clicks at screen points
(tests.test_bridge_results.ClickDesk), files in a temporary home, a project's test runner leaving a mark, and real
``sleep`` processes as agent jobs, signalled or not.
"""

from __future__ import annotations

import shutil
import tempfile
import threading
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from dataclasses import replace
from pathlib import Path
from unittest import mock

from tests import test_keyactions
from tests.faults import SLEEP, Faults, ended, running, to_front
from tests.test_bridge_results import TAB, BridgeScreen, ClickDesk, _link, _snapshot, results_page
from tests.test_dictation import Desk
from tests.test_keyactions import CODE, MOUSEPAD, KeyDesk
from tests.test_m2 import step
from voice_os import agentjobs, devtools, pagecontrol
from voice_os.agentjobs import RUNNING, Board, Job
from voice_os.cancel import CancelToken
from voice_os.files import FileLibrary, load_library
from voice_os.pagecontrol import web_results_from
from voice_os.registry import CAPABILITIES
from voice_os.runtime import Runtime
from voice_os.task import Task


class TargetChangedOnGrantTests(test_keyactions.Shortcuts):
    """The shortcut fixtures of test_keyactions (no real xfconf or keybindings.json) for the key step."""

    def folder(self) -> Path:
        path = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, path, True)
        return path

    def test_window(self):
        # Switched: another window comes to the front (keyactions refuses keys to a window no longer in use).
        # Retitled: the approved window now shows another document (the target's own identity changed).
        for change, reply in (("", ""), ("switched", "pressed nothing"), ("retitled", "changed")):
            with self.subTest(change=change):
                faults = Faults(self)
                desk = KeyDesk()
                code = desk.add(CODE, "parse.py - OS - Visual Studio Code")
                notes = desk.add(MOUSEPAD, "notes.txt - Mousepad")
                to_front(desk, code)
                desk.active = desk.panel
                # No approved projects, so no real file is looked at (tests/test_save_check.py checks saves on disk).
                runtime = Runtime(desk, CancelToken(), files=FileLibrary(()), gateway=memory_gateway())
                self.assertIn("Say approve to press the keys for save", runtime.command("save the file"))
                if change == "switched":
                    faults.switch_on_grant(runtime.approvals, desk, notes)
                elif change == "retitled":
                    faults.on_grant(runtime.approvals, lambda desk=desk, code=code: desk.set_title(
                        code, "other.py - OS - Visual Studio Code"))
                said = runtime.approve("approve")
                if not change:
                    self.assertEqual(desk.keys, [(code, "ctrl+s")])
                    continue
                self.assertEqual(desk.keys, [], said)
                self.assertIn(reply, said)

    def test_window_step_without_a_window_check_of_its_own(self):
        # The key step above also checks its window itself (keyactions); this stand-in click does not, so only the
        # runtime's re-check of the bound target (Runtime._once, voice_os.targets.changed) stands between them.
        faults = Faults(self)
        desk = Desk()
        first = desk.add("navigator firefox", "Settings — Mozilla Firefox")
        second = desk.add("code code", "README.md - project - Visual Studio Code")
        desk.raise_(first)
        clicks = []
        click = replace(CAPABILITIES["click_control"], tier=2,
                        run=lambda args, ctx: clicks.append(ctx.desktop.active_window().id) or "Clicked.")
        runtime = Runtime(desk, CancelToken(), capabilities={click.name: click}, gateway=memory_gateway())
        self.assertIn("approve", runtime.command("click save"))
        faults.on_grant(runtime.approvals, lambda: desk.raise_(second))
        said = runtime.approve("approve")
        self.assertEqual(clicks, [], said)
        self.assertIn("changed", said)

    def test_tab(self):
        old = pagecontrol.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS = 0.2
        self.addCleanup(setattr, pagecontrol, "SETTLE_SECONDS", old)
        for changed in (False, True):
            with self.subTest(changed=changed):
                faults = Faults(self)
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                desk.screen = screen
                page = results_page()
                # An installer destination makes the click tier 3 (pagecontrol.pick_tier), so it waits for approval.
                address = "https://downloads.example.org/tool.deb"
                page["elements"] = [_link("Download this useful application", address, 120)]
                screen.page = page
                point = web_results_from(_snapshot(page))[0].screen
                desk.opens[point] = ("tool.deb — Mozilla Firefox", address)
                runtime = Runtime(desk, CancelToken(), screen=screen, gateway=memory_gateway())
                self.assertIn("approve submit", runtime.command("open the first result"))
                if changed:
                    # The person switches to another tab of the same window showing the same page and title.
                    faults.on_grant(runtime.approvals,
                                    lambda screen=screen, page=page: setattr(screen, "page",
                                                                             {**page, "tab": {**TAB, "id": 8}}))
                said = runtime.approve("approve submit")
                if not changed:
                    self.assertEqual(desk.points, [point], said)
                    continue
                self.assertEqual(desk.points, [], said)
                self.assertIn("changed", said)

    def test_file(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                faults = Faults(self)
                home = self.folder()
                (home / "Downloads").mkdir()
                (home / "Documents").mkdir()
                source = home / "Downloads" / "report.pdf"
                source.write_bytes(b"the approved file")
                aside = home / "Downloads" / "approved-report.pdf"
                runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
                runtime.home = home
                task = Task("move", "Move report.pdf.", 2,
                            [step("move_download", {"file": "report.pdf", "to": "documents"})])
                self.assertIn("approve", runtime.execute(task))
                if changed:
                    def replaced(source=source, aside=aside):
                        # The approved file is moved aside and a different one takes its name.
                        source.rename(aside)
                        source.write_bytes(b"a different file")

                    faults.on_grant(runtime.approvals, replaced)
                said = runtime.approve("approve")
                moved = home / "Documents" / "report.pdf"
                if not changed:
                    self.assertEqual(moved.read_bytes(), b"the approved file", said)
                    continue
                self.assertEqual(list((home / "Documents").iterdir()), [], said)
                self.assertEqual((aside.read_bytes(), source.read_bytes()), (b"the approved file", b"a different file"))
                self.assertIn("changed", said)

    def test_project(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                faults = Faults(self)
                base = self.folder()
                for name in ("one", "two"):
                    root = base / name
                    (root / "tests").mkdir(parents=True)
                    (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
                    # The project's own interpreter (devtools.declared_tests runs .venv/bin/python -m pytest -q):
                    # here a script that only leaves a mark in its project, so a run is seen where it happened.
                    runner = root / ".venv" / "bin" / "python"
                    runner.parent.mkdir(parents=True)
                    runner.write_text(f"#!/bin/sh\necho ran > '{root / 'tests-ran'}'\necho '1 passed in 0.01s'\n",
                                      encoding="utf-8")
                    runner.chmod(0o755)
                roots = base / "roots.txt"
                roots.write_text(f"one\t{base / 'one'}\ntwo\t{base / 'two'}\n", encoding="utf-8")
                desk = Desk()
                first = desk.add("code code", "README.md - one - Visual Studio Code")
                second = desk.add("code code", "README.md - two - Visual Studio Code")
                desk.raise_(first)
                with mock.patch.object(devtools, "RUNS", base / "runs"):
                    runtime = Runtime(desk, CancelToken(), files=load_library(roots), gateway=memory_gateway())
                    self.assertIn("approve", runtime.command("run the tests"))
                    if changed:
                        # The person brings the other project's window to the front.
                        faults.on_grant(runtime.approvals, lambda desk=desk, second=second: desk.raise_(second))
                    said = runtime.approve("approve")
                ran = [name for name in ("one", "two") if (base / name / "tests-ran").exists()]
                if not changed:
                    self.assertEqual(ran, ["one"], said)
                    continue
                self.assertEqual(ran, [], said)
                self.assertIn("changed", said)

    def test_job(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                faults = Faults(self)
                board = Board(self.folder() / "jobs")
                old, new = faults.launch(), faults.launch()
                _running_job(board, "old", old)
                # Tier 2 here so that the cancel waits for an approve that can be granted (it is tier 1 in the
                # registry, run as soon as it is asked); the run, verify and contract are the registry's own.
                cancel = replace(CAPABILITIES["cancel_agent_job"], tier=2)
                runtime = Runtime(Desk(), CancelToken(), capabilities={cancel.name: cancel}, gateway=memory_gateway())
                runtime.agent_jobs = board
                self.assertIn("approve", runtime.command("cancel the codex job"))
                if changed:
                    def replaced(board=board, old=old, new=new, faults=faults):
                        # The approved job ends by itself, and a new job of the same agent starts.
                        faults.exit(old)
                        board._live.pop("old")
                        _running_job(board, "new", new)

                    faults.on_grant(runtime.approvals, replaced)
                said = runtime.approve("approve")
                if not changed:
                    self.assertTrue(ended(old), said)
                    continue
                self.assertTrue(running(new), said)
                self.assertEqual(board.get("new").state, RUNNING)
                self.assertIn("changed", said)


def _running_job(board: Board, job_id: str, process) -> Job:
    """A running Codex job of ``board`` whose process is ``process``, as Board.start leaves one; a thread waits on
    the process as Board._watch does, so a signalled job is gone at once rather than left a zombie."""
    job = Job(job_id, "codex", "0.166.0", str(board.folder), "demo", "explain the code", pid=process.pid,
              ticks=agentjobs._ticks(board.proc, process.pid)[1], argv=[SLEEP, "60"])
    board._live[job.id] = (job, process)
    threading.Thread(target=process.wait, daemon=True).start()
    return job


if __name__ == "__main__":
    unittest.main()
