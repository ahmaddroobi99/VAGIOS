"""File-open evidence and X11 window identities, without driving the desktop."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_dictation import Desk
from voice_os import editor
from voice_os.cancel import CancelToken
from voice_os.contextstore import OPENED_FILE
from voice_os.desktop import Desktop, Window
from voice_os.files import ApprovedRoot, FileLibrary

CODE = "code com.microsoft.vscode"


class FileWindowTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        for project in ("Alpha", "Beta"):
            (self.base / project).mkdir()
            (self.base / project / "README.md").write_text(f"# {project}\n", encoding="utf-8")
        self.desk = Desk()
        self.other = self.desk.add(CODE, "README.md - Beta - Visual Studio Code")
        self.desk.raise_(self.other)
        self.spawned = []
        self.ctx = SimpleNamespace(
            desktop=self.desk, notes={}, cancel=CancelToken(), spawn=self.spawned.append,
            files=FileLibrary(tuple(ApprovedRoot(name.lower(), self.base / name) for name in ("Alpha", "Beta"))),
        )
        self.arguments = {"project": "alpha", "file": "README.md", "line": "0"}
        deadline = patch.object(editor, "OPEN_SECONDS", 0)
        deadline.start()
        self.addCleanup(deadline.stop)

    def run_open(self):
        said = editor.run_open_file(self.arguments, self.ctx)
        return said, editor.verify_open_file(self.arguments, self.ctx, said)[0]

    def test_the_same_filename_in_another_workspace_cannot_prove_an_open(self):
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertNotIn(" is open in VS Code", said)
        self.assertNotIn(OPENED_FILE, self.ctx.notes)
        self.assertEqual(self.desk.active, self.other)
        self.assertEqual(self.spawned, [("code", "-g", str(self.base / "Alpha/README.md"))])

    def test_a_new_window_with_the_same_filename_in_another_workspace_is_rejected(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Beta - Visual Studio Code")
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertNotIn(OPENED_FILE, self.ctx.notes)
        self.assertEqual(self.desk.active, self.other)

    def test_a_profile_named_like_the_requested_workspace_is_not_that_workspace(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Beta - Alpha - Visual Studio Code")
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertNotIn(OPENED_FILE, self.ctx.notes)
        self.assertEqual(self.desk.active, self.other)

    def test_approved_projects_with_the_same_workspace_name_are_not_disambiguated_by_title(self):
        duplicate = self.base / "Beta/Alpha"
        duplicate.mkdir()
        (duplicate / "README.md").write_text("# Another Alpha\n", encoding="utf-8")
        self.ctx.files = FileLibrary((
            ApprovedRoot("alpha", self.base / "Alpha"), ApprovedRoot("other-alpha", duplicate),
        ))

        def spawn(argv):
            self.spawned.append(argv)
            self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")

        self.ctx.spawn = spawn
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertIn("workspace name", said)
        self.assertEqual(self.spawned, [])

    def test_a_preexisting_matching_title_is_not_evidence_the_launch_succeeded(self):
        self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertNotIn(OPENED_FILE, self.ctx.notes)
        self.assertEqual(self.desk.active, self.other)

    def test_a_new_matching_window_is_selected_over_another_projects_readme(self):
        opened = []
        self.ctx.spawn = lambda _argv: opened.append(
            self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        )
        said, verified = self.run_open()
        self.assertTrue(verified, said)
        self.assertEqual(self.desk.active, opened[0])
        self.assertEqual(self.ctx.notes[OPENED_FILE], str(self.base / "Alpha/README.md"))
        self.assertEqual(self.desk.keys, [])

    def test_an_existing_workspace_changing_to_the_file_proves_the_open(self):
        target = self.desk.add(CODE, "app.py - Alpha - Visual Studio Code")
        self.ctx.spawn = lambda _argv: self.desk.windows[target].update(
            title="README.md - Alpha - Visual Studio Code"
        )
        said, verified = self.run_open()
        self.assertTrue(verified, said)
        self.assertEqual(self.desk.active, target)

    def test_two_new_matching_windows_are_ambiguous_and_neither_is_activated(self):
        def spawn(_argv):
            for _ in range(2):
                self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")

        self.ctx.spawn = spawn
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertIn("several", said.casefold())
        self.assertEqual(self.desk.active, self.other)

    def test_a_switch_to_another_projects_readme_before_verification_fails(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        said, verified = self.run_open()
        self.assertTrue(verified, said)
        self.desk.raise_(self.other)
        self.assertFalse(editor.verify_open_file(self.arguments, self.ctx, said)[0])

    def test_replacing_the_window_with_another_matching_window_does_not_verify(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        said, verified = self.run_open()
        self.assertTrue(verified, said)
        self.desk.raise_(self.desk.add(CODE, "README.md - Alpha - Visual Studio Code"))
        self.assertFalse(editor.verify_open_file(self.arguments, self.ctx, said)[0])

    def test_evidence_cannot_verify_a_different_requested_project(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        said, verified = self.run_open()
        self.assertTrue(verified, said)
        wrong = {**self.arguments, "project": "beta"}
        self.assertFalse(editor.verify_open_file(wrong, self.ctx, said)[0])

    def test_losing_focus_during_activation_cannot_verify_an_open(self):
        self.ctx.spawn = lambda _argv: self.desk.add(CODE, "README.md - Alpha - Visual Studio Code")
        self.desk.activate = lambda _wid: None
        said, verified = self.run_open()
        self.assertFalse(verified, said)
        self.assertNotIn(OPENED_FILE, self.ctx.notes)
        self.assertEqual(self.desk.active, self.other)


class WindowClassTests(unittest.TestCase):
    def test_active_window_identifies_the_class_with_xprop_on_this_xdotool(self):
        def run(argv, **_kwargs):
            replies = {
                ("xdotool", "getactivewindow"): b"42\n",
                ("xdotool", "getwindowname", "42"): b"README.md - Alpha - Visual Studio Code\n",
                ("xprop", "-id", "42", "WM_CLASS"): b'WM_CLASS(STRING) = "code", "Code"\n',
            }
            payload = replies.get(tuple(argv))
            return subprocess.CompletedProcess(argv, int(payload is None), payload or b"", b"")

        with patch("voice_os.desktop.subprocess.run", side_effect=run):
            self.assertEqual(
                Desktop().active_window(), Window(42, "README.md - Alpha - Visual Studio Code", "code code")
            )
