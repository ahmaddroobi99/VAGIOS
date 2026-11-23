"""'write a summary of my current project': facts from the approved project, a new file, opened in Mousepad.

git runs for real on a scratch repository; Mousepad is a stand-in that only records what it was asked to open.
"""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.files import load_library
from voice_os.projectreport import compose, git_facts, headings, lead, save_new
from tests.grants import with_grant

README = """# Lesson Builder

[![build](https://example.invalid/badge.svg)](https://example.invalid)

Lesson Builder turns a teacher's notes into slides. It runs offline.

## Install

```bash
pip install lesson-builder
API_KEY=sk-live-1234567890abcdef
```

## Usage

- run `lb notes.md`
- open the slides
password: hunter2
"""


def _project(base: Path) -> Path:
    root = base / "lessons"
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "build").mkdir()
    (root / "README.md").write_text(README, encoding="utf-8")
    (root / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (root / "src" / "util.py").write_text("y = 2\n", encoding="utf-8")
    (root / "tests" / "test_app.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")
    (root / "build" / "junk.py").write_text("z = 3\n", encoding="utf-8")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    subprocess.run([*git, "add", "README.md", "src", "tests"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first lesson"], check=True)
    return root


class ComposeTests(unittest.TestCase):
    def test_readme_opening_sections_files_and_git_without_secrets_or_build_output(self):
        root = _project(Path(tempfile.mkdtemp()))
        text = compose("lessons", root, datetime(2026, 11, 1, 9, 30))
        self.assertIn("Lesson Builder turns a teacher's notes into slides. It runs offline.", text)
        self.assertIn("- Install\n- Usage", text)
        self.assertIn("- 4 files: 3 Python, 1 Markdown.", text)
        self.assertIn("- Top folders: src, tests.", text)
        self.assertIn("- 1 test file.", text)
        self.assertIn("- Branch main, 1 commits.", text)
        self.assertIn(": first lesson", text)
        self.assertIn("1 file changed or new since the last commit.", text)
        for secret in ("hunter2", "sk-live", "badge.svg"):
            self.assertNotIn(secret, text)

    def test_git_facts_run_no_command_the_repository_config_names(self):
        from tests.test_codehelp import hostile_repository

        root, marks = hostile_repository(Path(tempfile.mkdtemp()))
        facts = git_facts(root)
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])
        self.assertEqual(facts[0], "Branch main, 1 commits.")
        self.assertTrue(facts[1].startswith("Last commit ") and facts[1].endswith(": first"), facts)
        self.assertEqual(facts[2], "1 file changed or new since the last commit.")

    def test_readme_helpers(self):
        self.assertEqual(headings("# T\n## A\n```\n## not\n```\n### B ##\n"), ["A", "B"])
        self.assertEqual(lead("# T\n\n- one item only\n\nThis project counts sheep at night. Then it sleeps. Then more."),
                         ["This project counts sheep at night.", "Then it sleeps."])


class SaveTests(unittest.TestCase):
    @with_grant("file_write")
    def test_new_files_only_private_and_never_through_a_link(self):
        folder = Path(tempfile.mkdtemp()) / "reports"
        first = save_new(folder, "a", "one")
        second = save_new(folder, "a", "two")
        self.assertEqual((first.name, second.name), ("a.md", "a-2.md"))
        self.assertEqual(first.read_text(encoding="utf-8"), "one")
        self.assertEqual(stat.S_IMODE(os.stat(first).st_mode), 0o600)
        linked = Path(tempfile.mkdtemp()) / "linked"
        linked.symlink_to(folder)
        with self.assertRaises(OSError):
            save_new(linked, "b", "three")


class ActorTests(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.root = _project(base)
        roots = base / "roots.txt"
        roots.write_text(f"lessons\t{self.root}\n", encoding="utf-8")
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        self.spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            self.spawned.append(tuple(argv))
            if argv[0] == "mousepad":
                title = f"{Path(argv[-1]).name} - Mousepad" if len(argv) > 4 else "Untitled 1 - Mousepad"
                self.desk.order.insert(0, self.desk.add("mousepad Mousepad", title))

        self.actor = _actor(self.desk, files=load_library(roots), spawn=spawn)
        self.reports = base / "reports"
        self.actor.runtime.reports_dir = self.reports

    def test_written_saved_opened_and_verified_and_the_project_is_untouched(self):
        before = sorted(str(path) for path in self.root.rglob("*"))
        said = self.actor.accept("write a summary of my current project")
        saved = sorted(self.reports.iterdir())
        self.assertEqual(len(saved), 1)
        self.assertEqual(said, f"I wrote a summary of lessons to state/reports/{saved[0].name} and opened it in Mousepad.")
        self.assertEqual(self.spawned, [("mousepad", "--disable-server", "-o", "window", str(saved[0]))])
        self.assertIn("Lesson Builder turns a teacher's notes into slides.", saved[0].read_text(encoding="utf-8"))
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("project_summary", 1, True))
        self.assertEqual(sorted(str(path) for path in self.root.rglob("*")), before)

    def test_the_sentence_with_the_text_editor_first(self):
        said = self.actor.accept("open a text editor and write a summary of my current project")
        self.assertTrue(said.startswith("Done, 2 steps."), said)
        self.assertEqual(len(list(self.reports.iterdir())), 1)

    def test_a_file_changed_after_saving_is_not_verified(self):
        def spawn(argv):
            Path(argv[-1]).write_text("changed", encoding="utf-8")
            self.desk.order.insert(0, self.desk.add("mousepad Mousepad", f"{Path(argv[-1]).name} - Mousepad"))

        self.actor.runtime.spawn = spawn
        self.actor.accept("write a summary of my current project")
        record = self.actor.runtime.audit.records[-1]
        self.assertFalse(record["verified"])
        self.assertIn("saved bytes differ", record["evidence"])

    def test_mousepad_not_opening_is_said_and_not_verified(self):
        self.actor.runtime.spawn = lambda argv: None
        from voice_os import projectreport

        old = projectreport.OPEN_SECONDS
        projectreport.OPEN_SECONDS = 0.3
        self.addCleanup(setattr, projectreport, "OPEN_SECONDS", old)
        said = self.actor.accept("write a summary of my current project")
        self.assertIn("but Mousepad did not open it.", said)
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])


if __name__ == "__main__":
    unittest.main()
