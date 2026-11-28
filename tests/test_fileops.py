"""Safe, reversible file changes (voice_os.fileops, fileplan, filejournal): plan, preview, approve, carry out, verify,
undo. Scratch home and state folders only; no desktop, no browser, no network.

After every test, every file that existed in the scratch folders before it still has a name and the same bytes
(tearDown): nothing here ever deletes or overwrites a file.
"""

from __future__ import annotations

import dataclasses
import errno
import json
import os
import shutil
import stat
import tempfile
import time
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os import filejournal, fileops, fileplan
from voice_os.approvals import CHANGED
from voice_os.cancel import CancelToken
from voice_os.controls import control_command
from voice_os.parse import command_phrases
from voice_os.registry import CAPABILITIES, tier_for
from tests.grants import with_grant


def _touch(path: Path, text: str = "x", age: float = 0.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if age:
        moment = time.time() - age
        os.utime(path, (moment, moment))
    return path


def _files(root: Path, skip: Path | None = None) -> dict[tuple[int, int], bytes]:
    """Every regular file under ``root`` (hidden ones too, links not followed): identity → bytes."""
    found: dict[tuple[int, int], bytes] = {}
    for folder, folders, names in os.walk(root, followlinks=False):
        if skip is not None and Path(folder) == skip:
            folders[:] = []
            continue
        for name in names:
            path = Path(folder) / name
            info = path.lstat()
            if stat.S_ISREG(info.st_mode):
                found[(info.st_dev, info.st_ino)] = path.read_bytes()
    return found


class FileOpsCase(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.home = self.base / "home"
        self.state = self.base / "state"
        self.outside = self.base / "outside"
        for folder in ("Desktop", "Documents", "Downloads"):
            (self.home / folder).mkdir(parents=True)
        self.outside.mkdir()
        self.actor = self.restart()
        self.before: dict[tuple[int, int], bytes] | None = None

    def restart(self):
        """A new Actor and Runtime over the same home and state, as after Voice OS restarts."""
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = _actor(desk)
        actor.runtime.home = self.home
        actor.runtime.fileops_dir = self.state
        return actor

    def remember(self) -> None:
        """The files whose names and bytes must survive the test."""
        self.before = _files(self.base, skip=self.state)

    def tearDown(self) -> None:
        for folder, _folders, _names in os.walk(self.base):
            os.chmod(folder, 0o755)
        try:
            if self.before is not None:
                after = _files(self.base, skip=self.state)
                lost = [key for key in self.before if key not in after]
                self.assertEqual(lost, [], "a file lost its last name")
                changed = [key for key, data in self.before.items() if after.get(key) != data]
                self.assertEqual(changed, [], "a file's bytes changed")
        finally:
            shutil.rmtree(self.base, ignore_errors=True)

    def say(self, words: str) -> str:
        return self.actor.accept(words)

    def waiting_plan(self) -> fileplan.Plan:
        step = self.actor.runtime.pending.steps[0]
        plan, _made = self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]]
        return plan

    def journal(self) -> list[dict]:
        [path] = filejournal.batches(self.state)
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def robotics(self) -> dict[str, Path]:
        return {
            "ideas": _touch(self.home / "Desktop" / "robotics ideas.txt", "ideas", age=3600),
            "plan": _touch(self.home / "Downloads" / "Robotics_Plan.md", "plan", age=7200),
            "log": _touch(self.home / "Documents" / "old" / "robotics log.txt", "log"),
        }


class ParseTests(unittest.TestCase):
    def test_phrases_name_their_capability_and_arguments(self):
        cases = {
            "organize my robotics notes": ("organize_files", {"words": "robotics", "kind": "notes", "plan": "new",
                                                              "digest": "new"}),
            "move these documents into a folder called reports": (
                "move_files", {"kind": "documents", "where": "here", "folder": "reports", "plan": "new",
                               "digest": "new"}),
            "move the pdf files in downloads into a folder called invoices": (
                "move_files", {"kind": "pdf", "where": "downloads", "folder": "invoices", "plan": "new",
                               "digest": "new"}),
            "put these pictures in a folder called trip": (
                "move_files", {"kind": "image", "where": "here", "folder": "trip", "plan": "new", "digest": "new"}),
            "rename these files consistently": ("rename_files", {"kind": "files", "where": "here", "plan": "new",
                                                                 "digest": "new"}),
            "rename the files in my downloads folder consistently": (
                "rename_files", {"kind": "files", "where": "downloads", "plan": "new", "digest": "new"}),
            "put everything back": ("undo_files", {"plan": "new", "digest": "new"}),
            "undo the file changes": ("undo_files", {"plan": "new", "digest": "new"}),
            "what did you do with my files": ("file_changes", {}),
        }
        for phrase, (name, arguments) in cases.items():
            with self.subTest(phrase=phrase):
                control = control_command(phrase)
                assert control is not None
                self.assertEqual((control.capability, control.arguments), (name, arguments))

    def test_unclear_requests_are_asked_about_not_guessed(self):
        self.assertEqual(control_command("organize my notes").refusal,  # type: ignore[union-attr]
                         "Say what the files are about, for example: organize my robotics notes.")
        self.assertIn("I do not know which files are blue files",
                      control_command("move these blue files into a folder called x").refusal)  # type: ignore[union-attr]
        # Older phrases keep their meaning.
        self.assertEqual(control_command("move it back").capability, "move_back")  # type: ignore[union-attr]
        self.assertEqual(control_command("move my newest download to my documents folder").capability,  # type: ignore[union-attr]
                         "move_download")

    def test_changes_are_tier_two_and_the_phrases_are_in_the_grammar(self):
        for name in ("organize_files", "move_files", "rename_files", "undo_files"):
            self.assertEqual(CAPABILITIES[name].tier, 2)
            self.assertFalse(CAPABILITIES[name].idempotent)
        self.assertEqual(tier_for("file_changes", {}, CAPABILITIES), 0)
        grammar = set(command_phrases())
        for phrase in ("organize my robotics notes", "put everything back", "rename these files consistently",
                       "move these documents into a folder called reports", "what did you do with my files"):
            self.assertIn(phrase, grammar)


class NamingTests(unittest.TestCase):
    def test_one_consistent_scheme(self):
        cases = {
            "Robotics Notes (Final).TXT": "robotics-notes-final.txt",
            "20240305_MeetingNotes.md": "2024-03-05-meeting-notes.md",
            "2024-03-05 Lab Report.pdf": "2024-03-05-lab-report.pdf",
            "IMG_1234.JPG": "img-1234.jpg",
            "PDFReport v2.pdf": "pdf-report-v2.pdf",
            "backup.TAR.GZ": "backup.tar.gz",
            "already-fine.md": "already-fine.md",
            "README": "readme",
            "20241305 notes.txt": "20241305-notes.txt",
            "___.txt": "___.txt",
        }
        for name, wanted in cases.items():
            with self.subTest(name=name):
                self.assertEqual(fileplan.consistent_name(name), wanted)

    def test_plain_names(self):
        for name in ("notes.txt", "Ünïcode name.md"):
            self.assertTrue(fileplan.plain_name(name))
        for name in ("", ".hidden", "a/b", "line\nbreak", "..", "x" * 256):
            self.assertFalse(fileplan.plain_name(name))


class OrganizeTests(FileOpsCase):
    def test_preview_then_approve_moves_the_same_files_with_their_metadata(self):
        files = self.robotics()
        _touch(self.home / "Desktop" / "shopping.txt")
        before = {name: path.stat() for name, path in files.items()}
        os.chmod(files["ideas"], 0o640)
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("Say approve to move 3 files into Documents/Robotics, a new folder."), said)
        self.assertIn("The full list is in", said)
        # Nothing changes before approve.
        self.assertTrue(all(path.exists() for path in files.values()))
        self.assertFalse((self.home / "Documents" / "Robotics").exists())
        [listing] = list(self.state.glob("plan-*.txt"))
        self.assertEqual(stat.S_IMODE(listing.stat().st_mode), 0o600)
        text = listing.read_text(encoding="utf-8")
        self.assertIn("Desktop/robotics ideas.txt  ->  Documents/Robotics/robotics ideas.txt", text)
        self.assertIn("Make folder (1):", text)
        said = self.say("approve")
        self.assertEqual(said, "Moved 3 files into Documents/Robotics. Say put everything back to undo it.")
        for name, path in files.items():
            moved = self.home / "Documents" / "Robotics" / path.name
            info = moved.stat()
            self.assertEqual((info.st_ino, info.st_mtime_ns, info.st_size), (before[name].st_ino, before[name].st_mtime_ns,
                                                                             before[name].st_size))
            self.assertFalse(path.exists())
        self.assertEqual(stat.S_IMODE((self.home / "Documents" / "Robotics" / "robotics ideas.txt").stat().st_mode), 0o640)
        self.assertTrue((self.home / "Desktop" / "shopping.txt").exists())
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("organize_files", 2, True))
        self.assertIn("4 of 4 changes verified", record["evidence"])
        [journal] = filejournal.batches(self.state)
        self.assertEqual(stat.S_IMODE(journal.stat().st_mode), 0o600)
        events = [record["event"] for record in self.journal()]
        self.assertEqual(events, ["plan"] + ["intent", "done"] * 4 + ["finished"])

    def test_reject_changes_nothing(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.assertEqual(self.say("reject"), "Rejected.")
        self.assertTrue(all(path.exists() for path in files.values()))
        self.assertEqual(filejournal.batches(self.state), [])

    def test_protected_files_are_listed_and_never_touched(self):
        kept = [_touch(self.home / "Documents" / f"robotics-notes-{number}.txt", f"note {number}")
                for number in range(1, 6)]
        hidden = _touch(self.home / ".private" / "robotics hidden.txt")
        secret = _touch(self.home / "Desktop" / "robotics passwords.txt")
        (self.home / "Desktop" / "robot-project" / ".git").mkdir(parents=True)
        project = _touch(self.home / "Desktop" / "robot-project" / "robotics design.md")
        ideas = _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into Documents/Robotics, a new folder. 7 skipped: "
                                        "5 protected: kept until you decide, 1 protected: part of a project, "
                                        "1 protected: looks like a secret file."), said)
        plan = self.waiting_plan()
        self.assertEqual([operation.source for operation in plan.moves()], ["Desktop/robotics ideas.txt"])
        self.say("approve")
        for path in [*kept, hidden, secret, project]:
            self.assertTrue(path.exists(), path)
        self.assertFalse(ideas.exists())
        text = next(self.state.glob("plan-*.txt")).read_text(encoding="utf-8")
        self.assertIn("Documents/robotics-notes-3.txt: protected: kept until you decide", text)
        self.assertNotIn("hidden", text)

    def test_only_protected_files_means_nothing_to_approve(self):
        for number in range(1, 6):
            _touch(self.home / "Documents" / f"robotics-notes-{number}.txt")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("There is nothing to change. 5 skipped: protected: kept until you decide."), said)
        self.assertIsNone(self.actor.runtime.pending)

    def test_voice_os_state_inside_home_is_protected(self):
        self.actor.runtime.fileops_dir = self.home / "VoiceOS" / "state"
        own = _touch(self.home / "VoiceOS" / "state" / "robotics notes.txt")
        mine = _touch(self.home / "Desktop" / "robotics notes.txt")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertIn("1 skipped: protected: Voice OS's own files.", said)
        self.say("approve")
        self.assertTrue(own.exists())
        self.assertFalse(mine.exists())

    def test_duplicates_are_reported_and_every_copy_kept(self):
        first = _touch(self.home / "Desktop" / "robotics a.txt", "same words")
        second = _touch(self.home / "Downloads" / "robotics copy.txt", "same words")
        _touch(self.home / "Downloads" / "robotics other.txt", "other words!")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertIn("2 files hold the same content as another; every copy is kept.", said)
        self.assertEqual(self.waiting_plan().duplicates, (("Desktop/robotics a.txt", "Downloads/robotics copy.txt"),))
        self.say("approve")
        robotics = self.home / "Documents" / "Robotics"
        self.assertEqual({path.name for path in robotics.iterdir()},
                         {"robotics a.txt", "robotics copy.txt", "robotics other.txt"})
        self.assertFalse(first.exists() or second.exists())
        self.assertEqual((robotics / "robotics a.txt").read_text(encoding="utf-8"),
                         (robotics / "robotics copy.txt").read_text(encoding="utf-8"))

    def test_an_existing_folder_of_any_letter_case_is_used(self):
        (self.home / "Documents" / "robotics").mkdir()
        _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into Documents/robotics."), said)
        self.assertEqual([operation.kind for operation in self.waiting_plan().operations], ["move"])
        self.say("approve")
        self.assertTrue((self.home / "Documents" / "robotics" / "robotics ideas.txt").exists())

    def test_dry_run_previews_only(self):
        self.robotics()
        self.remember()
        desk = Desk()
        actor = _actor(desk, dry_run=True)
        actor.runtime.home = self.home
        actor.runtime.fileops_dir = self.state
        said = actor.accept("organize my robotics notes")
        self.assertTrue(said.startswith("I would move 3 files into Documents/Robotics"), said)
        self.assertFalse((self.home / "Documents" / "Robotics").exists())

    def test_topic_words_are_found_beside_digits_and_inside_joined_capitalized_names(self):
        wanted = [_touch(self.home / "Desktop" / name) for name in
                  ("robotics_notes.txt", "robotics-2026.pdf", "my.robotics.txt", "robotics2026.pdf", "RoboticsNotes.txt")]
        for name in ("emailRobot.txt", "AcrossTheBoard.txt", "roboticsnotes.txt"):
            _touch(self.home / "Desktop" / name)
        self.remember()
        said = self.say("organize my robotics files")
        self.assertTrue(said.startswith("Say approve to move 5 files into"), said)
        self.assertEqual(sorted(operation.source for operation in self.waiting_plan().moves()),
                         sorted(str(path.relative_to(self.home)) for path in wanted))
        self.say("reject")
        self.assertIn("I found no", self.say("organize my ai files"))
        self.assertIn("I found no", self.say("organize my ros files"))

    def test_an_acronym_topic_matches_a_joined_name_without_matching_inside_other_words(self):
        wanted = [_touch(self.home / "Desktop" / "ai ideas.txt"),
                  _touch(self.home / "Downloads" / "AI_reading-list.md"),
                  _touch(self.home / "Documents" / "old" / "MyAINotes.txt")]
        for name in ("email draft.txt", "maintenance plan.md", "said and done.txt", "across the board.txt",
                     "prose.txt"):
            _touch(self.home / "Desktop" / name)
        self.remember()
        said = self.say("organize my ai notes")
        self.assertTrue(said.startswith("Say approve to move 3 files into"), said)
        self.assertEqual(sorted(operation.source for operation in self.waiting_plan().moves()),
                         sorted(str(path.relative_to(self.home)) for path in wanted))
        self.say("reject")
        self.assertIn("I found no", self.say("organize my ros notes"))

    def test_dry_run_and_read_only_write_no_state(self):
        self.robotics()
        self.remember()
        for flags in ({"dry_run": True}, {"read_only": True}):
            actor = _actor(Desk(), **flags)
            actor.runtime.home = self.home
            actor.runtime.fileops_dir = self.state
            said = actor.accept("organize my robotics notes")
            self.assertNotIn(str(self.state), said, flags)
            self.assertNotIn("The full list is in", said, flags)
            actor.accept("what did you do with my files")
            found = sorted(path.name for path in self.state.rglob("*")) if self.state.exists() else []
            self.assertEqual(found, [], f"{flags} wrote Voice OS state")

    def test_dry_run_does_not_resolve_a_cut_off_batch(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        plan = self.waiting_plan()
        journal = filejournal.Journal.create(self.state, plan)
        journal.write({"event": "intent", "index": 0})
        journal.close()
        before = journal.path.read_bytes()
        names = sorted(path.name for path in self.state.rglob("*"))
        actor = _actor(Desk(), dry_run=True)
        actor.runtime.home = self.home
        actor.runtime.fileops_dir = self.state
        said = actor.accept("organize my robotics notes")
        self.assertNotIn("cut off", said)
        self.assertEqual(journal.path.read_bytes(), before, "a dry run wrote the recovery into the journal")
        self.assertEqual(sorted(path.name for path in self.state.rglob("*")), names, "a dry run wrote Voice OS state")
    def test_topic_words_match_whole_words_only(self):
        ai = _touch(self.home / "Desktop" / "ai notes.txt")
        _touch(self.home / "Desktop" / "email draft.txt")
        _touch(self.home / "Desktop" / "maintenance plan.md")
        _touch(self.home / "Desktop" / "across the board.txt")
        _touch(self.home / "Documents" / "robots.txt")
        self.remember()
        said = self.say("organize my ai notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into"), said)
        self.assertEqual([operation.source for operation in self.waiting_plan().moves()],
                         [str(ai.relative_to(self.home))])
        self.say("reject")
        self.assertIn("I found no", self.say("organize my ros notes"))
        # A plural s still matches: "robot" finds robots.txt.
        said = self.say("organize my robot notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into"), said)


class CollisionTests(FileOpsCase):
    def test_collisions_are_skipped_for_the_whole_batch_and_nothing_is_written_over(self):
        robotics = self.home / "Documents" / "Robotics"
        theirs = _touch(robotics / "robotics a.txt", "already there")
        _touch(robotics / "Robotics C.txt", "case")
        _touch(self.home / "Desktop" / "robotics a.txt", "mine")
        _touch(self.home / "Desktop" / "robotics b.txt", "one")
        _touch(self.home / "Downloads" / "robotics b.txt", "two")
        _touch(self.home / "Desktop" / "robotics c.txt", "lower")
        fine = _touch(self.home / "Desktop" / "robotics d.txt", "fine")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into Documents/Robotics. 4 skipped: "
                                        "2 two files would get the same name, 1 name taken, "
                                        "1 name taken in other letter case."), said)
        self.assertEqual(self.say("approve"), "Moved 1 file into Documents/Robotics. 4 skipped: 2 two files would get "
                                              "the same name, 1 name taken, 1 name taken in other letter case. Say put "
                                              "everything back to undo it.")
        self.assertEqual(theirs.read_text(encoding="utf-8"), "already there")
        self.assertFalse(fine.exists())
        for name in ("robotics a.txt", "robotics b.txt", "robotics c.txt"):
            self.assertTrue((self.home / "Desktop" / name).exists())

    def test_rename_collisions(self):
        folder = self.home / "Downloads"
        _touch(folder / "My Notes.txt", "1")
        _touch(folder / "my-notes.txt", "2")
        _touch(folder / "A b.txt", "3")
        _touch(folder / "a_b.txt", "4")
        _touch(folder / "Lab Report.PDF", "5")
        _touch(folder / "already-fine.md", "6")
        self.remember()
        said = self.say("rename the files in downloads consistently")
        self.assertTrue(said.startswith("Say approve to rename 1 file in Downloads. 3 skipped: 2 two files would get "
                                        "the same name, 1 name taken. 2 files already have a consistent name."), said)
        self.say("approve")
        self.assertEqual(sorted(path.name for path in folder.iterdir()),
                         ["A b.txt", "My Notes.txt", "a_b.txt", "already-fine.md", "lab-report.pdf", "my-notes.txt"])


class MoveAndRenameTests(FileOpsCase):
    def test_these_files_are_the_list_just_shown(self):
        downloads = self.home / "Downloads"
        bill = _touch(downloads / "bill.pdf", "bill")
        tax = _touch(downloads / "2024 tax.pdf", "tax")
        other = _touch(downloads / "song.mp3", "song")
        self.remember()
        said = self.say("show me the pdf files in downloads")
        self.assertTrue(said.startswith("2 pdf files in Downloads"), said)
        said = self.say("move these pdf files into a folder called invoices")
        self.assertTrue(said.startswith("Say approve to move 2 files into Downloads/invoices, a new folder."), said)
        self.assertEqual(self.say("approve"), "Moved 2 files into Downloads/invoices. Say put everything back to undo it.")
        self.assertFalse(bill.exists() or tax.exists())
        self.assertTrue(other.exists())
        self.assertTrue((downloads / "invoices" / "2024 tax.pdf").exists())

    def test_these_with_nothing_shown_is_asked_about(self):
        _touch(self.home / "Downloads" / "a.pdf")
        self.remember()
        said = self.say("move these documents into a folder called reports")
        self.assertEqual(said, "Which documents do you mean? Say show me the documents in, and a folder, first.")
        self.assertIsNone(self.actor.runtime.pending)

    def test_a_named_folder(self):
        _touch(self.home / "Downloads" / "a.pdf")
        _touch(self.home / "Downloads" / "b.txt")
        self.remember()
        said = self.say("move the pdf files in downloads into a folder called invoices")
        self.assertTrue(said.startswith("Say approve to move 1 file into Downloads/invoices, a new folder."), said)
        self.say("approve")
        self.assertTrue((self.home / "Downloads" / "invoices" / "a.pdf").exists())
        self.assertTrue((self.home / "Downloads" / "b.txt").exists())

    def test_rename_keeps_the_files_and_undo_restores_the_names(self):
        folder = self.home / "Documents"
        first = _touch(folder / "Lab Report (Final).TXT", "a")
        second = _touch(folder / "20240305_MeetingNotes.md", "b")
        inodes = {first.stat().st_ino, second.stat().st_ino}
        self.remember()
        self.say("rename the files in documents consistently")
        self.assertEqual(self.say("approve"), "Renamed 2 files. Say put everything back to undo it.")
        self.assertEqual(sorted(path.name for path in folder.iterdir()),
                         ["2024-03-05-meeting-notes.md", "lab-report-final.txt"])
        self.assertEqual({path.stat().st_ino for path in folder.iterdir()}, inodes)
        self.assertTrue(self.say("put everything back").startswith("Say approve to put 2 files back where they were."))
        self.assertEqual(self.say("approve"), "Put 2 files back where they were.")
        self.assertTrue(first.exists() and second.exists())


class ApprovalBindingTests(FileOpsCase):
    def test_a_changed_plan_is_not_covered_by_the_approval(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        step = self.actor.runtime.pending.steps[0]
        plan, made = self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]]
        changed = dataclasses.replace(plan, operations=plan.operations[:2])
        self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]] = (changed, made)
        said = self.say("approve")
        self.assertEqual(said, "The plan changed after you were asked, so I changed nothing. Say it again for a new plan.")
        self.assertTrue(all(path.exists() for path in files.values()))
        self.assertEqual(filejournal.batches(self.state), [])

    def test_a_new_plan_needs_its_own_approval(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        first = dict(self.actor.runtime.pending.steps[0].arguments)
        self.say("reject")
        _touch(self.home / "Desktop" / "robotics extra.txt")
        self.remember()
        self.say("organize my robotics notes")
        second = dict(self.actor.runtime.pending.steps[0].arguments)
        self.assertNotEqual(first["digest"], second["digest"])
        self.assertNotEqual(first["plan"], second["plan"])
        # The approval waiting now is for the new plan's digest only.
        refused = self.actor.approvals.grant(self.actor.runtime.ticket, "approve", "organize_files", first, 2)
        self.assertEqual(refused, CHANGED)
        self.assertEqual(self.say("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertFalse((self.home / "Documents" / "Robotics").exists())

    def test_an_old_plan_expires_and_a_plan_runs_once(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        step = self.actor.runtime.pending.steps[0]
        plan, _made = self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]]
        self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]] = (plan, time.monotonic() - fileops.PLAN_SECONDS - 1)
        self.assertEqual(self.say("approve"), "That plan is too old, so I changed nothing. Say it again for a new plan.")
        self.assertTrue(all(path.exists() for path in files.values()))
        self.say("organize my robotics notes")
        arguments = dict(self.actor.runtime.pending.steps[0].arguments)
        self.say("approve")
        again = fileops.run_plan(arguments, self.actor.runtime)
        self.assertEqual(again, "There is no such plan any more, so I changed nothing. Say it again for a new plan.")
        self.assertEqual(len(filejournal.batches(self.state)), 1)

    def test_a_model_cannot_hand_in_a_plan(self):
        self.robotics()
        self.remember()
        said = fileops.run_plan({"words": "robotics", "kind": "notes", "plan": "0123456789ab",
                                 "digest": "0" * 24}, self.actor.runtime)
        self.assertEqual(said, "There is no such plan any more, so I changed nothing. Say it again for a new plan.")


class FailureTests(FileOpsCase):
    def test_a_missing_file_stops_the_batch_part_way_and_undo_puts_back_what_moved(self):
        files = self.robotics()
        self.say("organize my robotics notes")
        # The person moves one file away before approving: Documents/old/robotics log.txt runs second.
        os.rename(files["log"], self.outside / "robotics log.txt")
        self.remember()
        said = self.say("approve")
        self.assertEqual(said, "I stopped after 1 of 3 files: robotics log.txt is gone since the plan was made. "
                               "The 1 done stay done; say put everything back to undo them.")
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])
        self.assertTrue((self.home / "Documents" / "Robotics" / "robotics ideas.txt").exists())
        self.assertTrue(files["plan"].exists())
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 1 file back where it was, and remove the folder "
                                        "Documents/Robotics if it is empty."), said)
        self.assertEqual(self.say("approve"), "Put 1 file back where it was, and removed the empty folder Documents/Robotics.")
        self.assertTrue(files["ideas"].exists())
        self.assertFalse((self.home / "Documents" / "Robotics").exists())

    def test_a_read_only_folder_moves_nothing(self):
        robotics = self.home / "Documents" / "Robotics"
        robotics.mkdir()
        files = self.robotics()
        os.chmod(robotics, 0o555)
        self.remember()
        self.say("organize my robotics notes")
        said = self.say("approve")
        self.assertEqual(said, "I changed nothing: robotics ideas.txt could not be moved: permission denied. "
                               "Say it again for a new plan.")
        self.assertTrue(all(path.exists() for path in files.values()))
        events = [(record["event"], record.get("why", "")) for record in self.journal()]
        self.assertEqual(events[1:], [("intent", ""), ("failed", "permission denied"),
                                      ("stopped", "robotics ideas.txt could not be moved: permission denied")])

    def test_a_read_only_source_folder(self):
        desktop = self.home / "Desktop"
        ideas = _touch(desktop / "robotics ideas.txt")
        os.chmod(desktop, 0o555)
        self.remember()
        self.say("organize my robotics notes")
        said = self.say("approve")
        self.assertEqual(said, "I moved no file: robotics ideas.txt could not be moved: permission denied. "
                               "Say put everything back to remove the folder Documents/Robotics.")
        self.assertTrue(ideas.exists())

    def test_a_file_changed_after_the_plan_stops_the_batch_before_it(self):
        files = self.robotics()
        self.say("organize my robotics notes")
        with files["plan"].open("a", encoding="utf-8") as stream:
            stream.write(" and more")
        self.remember()
        said = self.say("approve")
        self.assertEqual(said, "I stopped after 2 of 3 files: Robotics_Plan.md changed since the plan was made. "
                               "The 2 done stay done; say put everything back to undo them.")
        self.assertEqual(files["plan"].read_text(encoding="utf-8"), "plan and more")

    def test_another_disk_is_refused_never_copied(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")

        def other_disk(*_arguments):
            raise OSError(errno.EXDEV, "Invalid cross-device link")

        with mock.patch.object(filejournal, "move_noreplace", other_disk):
            said = self.say("approve")
        self.assertEqual(said, "I moved no file: robotics ideas.txt could not be moved: it is on another disk. "
                               "Say put everything back to remove the folder Documents/Robotics.")
        self.assertTrue(all(path.exists() for path in files.values()))

    def test_stop_between_files_is_kept_in_the_journal(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        real = filejournal.move_noreplace

        def then_stop(*arguments):
            real(*arguments)
            self.actor.cancel.cancel()

        with mock.patch.object(filejournal, "move_noreplace", then_stop):
            said = self.say("approve")
        # The files already moved are said, and how to put them back (sec-s2-file-effects).
        self.assertEqual(said, "Stopped after 1 of 3 files. The 1 done stays done; say put everything back to undo it.")
        events = [record["event"] for record in self.journal()]
        self.assertEqual(events[-1], "stopped")
        self.assertEqual(self.journal()[-1]["why"], "you said stop")
        self.assertEqual(sum(path.exists() for path in files.values()), 2)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["approval"], record["outcome"], record["verified"]), ("cancelled", said, False))
        self.actor.use_cancel(CancelToken())  # the next utterance has its own token, as in the window
        asked = self.say("put everything back")
        self.assertIn("Say approve", asked)
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))


    def _stop_on(self, call: int):
        """move_noreplace that says stop right after its call number ``call`` (the move itself is done)."""
        real = filejournal.move_noreplace
        calls: list[int] = []

        def then_stop(*arguments):
            real(*arguments)
            calls.append(1)
            if len(calls) == call:
                self.actor.cancel.cancel()

        return mock.patch.object(filejournal, "move_noreplace", then_stop)

    def test_stop_during_the_last_move_still_says_the_count(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        with self._stop_on(3):
            said = self.say("approve")
        self.assertEqual(said, "Stopped after 3 of 3 files. The 3 done stay done; say put everything back to undo them.")
        self.assertFalse(any(path.exists() for path in files.values()))
        self.actor.use_cancel(CancelToken())
        self.say("put everything back")
        with self._stop_on(3):
            said = self.say("approve")
        self.assertEqual(said, "Stopped after putting all 3 files back.")
        self.assertTrue(all(path.exists() for path in files.values()))

    def test_stop_while_putting_back_says_how_many_went_back(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("put everything back")
        real = filejournal.move_noreplace

        def then_stop(*arguments):
            real(*arguments)
            self.actor.cancel.cancel()

        with mock.patch.object(filejournal, "move_noreplace", then_stop):
            said = self.say("approve")
        self.assertEqual(said, "Stopped after putting 1 file of 3 back. Say put everything back to put back the rest.")
        self.assertEqual(sum(path.exists() for path in files.values()), 1)
        self.actor.use_cancel(CancelToken())
        self.say("put everything back")
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))

class _Crash(BaseException):
    """The process dies here."""


class CrashRecoveryTests(FileOpsCase):
    def _crash_at(self, number: int, *, after_move: bool) -> fileplan.Plan:
        self.say("organize my robotics notes")
        plan = self.waiting_plan()
        real = filejournal.move_noreplace
        calls = []

        def crashing(*arguments):
            calls.append(arguments)
            if len(calls) == number and not after_move:
                raise _Crash()
            real(*arguments)
            if len(calls) == number:
                raise _Crash()

        with mock.patch.object(filejournal, "move_noreplace", crashing), self.assertRaises(_Crash):
            filejournal.execute(plan, self.state, CancelToken())
        return plan

    @with_grant("file_write")
    def test_a_crash_after_a_move_is_resolved_by_where_the_file_is(self):
        files = self.robotics()
        self.remember()
        self._crash_at(2, after_move=True)
        self.assertEqual(self.journal()[-1]["event"], "intent")
        self.actor = self.restart()
        said = self.say("what did you do with my files")
        self.assertTrue(said.startswith("The last file change was cut off when Voice OS stopped: 2 of 3 files were "
                                        "done."), said)
        recovered = [record for record in self.journal() if record["event"] == "recovered"]
        self.assertEqual([(record["index"], record["state"]) for record in recovered], [(2, "done")])
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 2 files back where they were"), said)
        self.assertEqual(self.say("approve"), "Put 2 files back where they were, and removed the empty folder "
                                              "Documents/Robotics.")
        self.assertTrue(all(path.exists() for path in files.values()))

    @with_grant("file_write")
    def test_a_crash_before_a_move_counts_it_as_not_done(self):
        files = self.robotics()
        self.remember()
        self._crash_at(2, after_move=False)
        self.actor = self.restart()
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 1 file back where it was"), said)
        self.assertIn("The last file change was cut off when Voice OS stopped: 1 of 3 files were done.", said)
        recovered = [record for record in self.journal() if record["event"] == "recovered"]
        self.assertEqual([(record["index"], record["state"]) for record in recovered], [(2, "not done")])
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))

    @with_grant("file_write")
    def test_a_new_request_after_a_crash_first_says_what_happened(self):
        self.robotics()
        self.remember()
        self._crash_at(1, after_move=True)
        self.actor = self.restart()
        said = self.say("organize my robotics notes")
        self.assertEqual(said, "The last file change was cut off when Voice OS stopped: 1 of 3 files were done. "
                               "Say put everything back to undo it, or say your request again to go on.")
        self.assertIsNone(self.actor.runtime.pending)
        # Said once: the next request plans as usual, for the files not yet in Documents/Robotics.
        self.assertTrue(self.say("organize my robotics notes").startswith("Say approve to move 2 files into "
                                                                          "Documents/Robotics. "))

    @with_grant("file_write")
    def test_an_interrupted_undo_goes_on_after_a_restart(self):
        files = self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("put everything back")
        step = self.actor.runtime.pending.steps[0]
        plan, _made = self.actor.runtime.notes[fileops.PLANS][step.arguments["plan"]]
        batch = filejournal.latest_undoable(self.state)
        real = filejournal.move_noreplace
        calls = []

        def crashing(*arguments):
            calls.append(arguments)
            real(*arguments)
            if len(calls) == 2:
                raise _Crash()

        with mock.patch.object(filejournal, "move_noreplace", crashing), self.assertRaises(_Crash):
            filejournal.execute_undo(plan, batch, CancelToken())
        self.actor = self.restart()
        said = self.say("put everything back")
        self.assertIn("Putting the last file change back was cut off when Voice OS stopped", said)
        self.assertTrue(said.startswith("Say approve to put 1 file back where it was"), said)
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))
        self.assertFalse((self.home / "Documents" / "Robotics").exists())


class UndoTests(FileOpsCase):
    def test_undo_after_a_restart_reads_the_journal(self):
        files = self.robotics()
        inodes = {path.stat().st_ino for path in files.values()}
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.actor = self.restart()
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 3 files back where they were, and remove the folder "
                                        "Documents/Robotics if it is empty."), said)
        self.assertEqual(self.say("approve"), "Put 3 files back where they were, and removed the empty folder "
                                              "Documents/Robotics.")
        self.assertEqual({path.stat().st_ino for path in files.values()}, inodes)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("undo_files", 2, True))
        self.assertEqual(self.say("put everything back"), "There is no file change to put back.")
        self.assertIn("It was put back: 3 of 3 files went back.", self.say("what did you do with my files"))

    def test_undo_keeps_a_changed_file_and_a_taken_name_where_they_are(self):
        files = self.robotics()
        self.say("organize my robotics notes")
        self.say("approve")
        robotics = self.home / "Documents" / "Robotics"
        with (robotics / "robotics ideas.txt").open("a", encoding="utf-8") as stream:
            stream.write(" edited")
        _touch(files["plan"], "a new file with the old name")
        self.remember()
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 1 file back where it was, and remove the folder "
                                        "Documents/Robotics if it is empty. 2 staying where they are: "), said)
        said = self.say("approve")
        self.assertTrue(said.startswith("Put 1 file back where it was. 3 stayed where they are: "), said)
        self.assertIn("changed since it was moved", said)
        self.assertIn("its old name is taken", said)
        self.assertIn("it is not empty", said)
        self.assertTrue(files["log"].exists())
        self.assertEqual(files["plan"].read_text(encoding="utf-8"), "a new file with the old name")
        self.assertTrue((robotics / "Robotics_Plan.md").exists())
        # What was approved (one file back; the folder only if empty) was done: the files that stay were in the preview.
        record = self.actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        self.assertIn("1 of 1 files back at their old names", record["evidence"])

    def test_each_put_everything_back_goes_one_batch_further_back(self):
        ideas = _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("show me the text files in documents")
        said = self.say("rename these files consistently")
        self.assertTrue(said.startswith("Say approve to rename 1 file in Documents/Robotics."), said)
        self.say("approve")
        self.assertTrue((self.home / "Documents" / "Robotics" / "robotics-ideas.txt").exists())
        self.say("put everything back")
        self.assertEqual(self.say("approve"), "Put 1 file back where it was.")
        self.assertTrue((self.home / "Documents" / "Robotics" / "robotics ideas.txt").exists())
        self.say("put everything back")
        self.say("approve")
        self.assertTrue(ideas.exists())


class UndoThatTests(FileOpsCase):
    def test_undo_that_right_after_a_file_change_puts_it_back(self):
        files = self.robotics()
        self.remember()
        self.assertEqual(self.say("undo that"), "Nothing to scratch.")
        self.say("organize my robotics notes")
        self.say("approve")
        said = self.say("undo that")
        self.assertTrue(said.startswith("Say approve to put 3 files back where they were"), said)
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))
        # Once something else ran, "undo that" is not about the files any more.
        self.assertEqual(self.say("undo that"), "Nothing to scratch.")


class SymlinkTests(FileOpsCase):
    def test_a_link_to_a_file_outside_is_never_a_source(self):
        target = _touch(self.outside / "robotics secret plans.txt", "outside")
        link = self.home / "Desktop" / "robotics link.txt"
        link.symlink_to(target)
        _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        said = self.say("move the files in desktop into a folder called keep")
        self.assertIn("1 skipped: a link.", said)
        self.say("approve")
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_text(encoding="utf-8"), "outside")
        self.assertTrue((self.home / "Desktop" / "keep" / "robotics ideas.txt").exists())
        # "organize" never even finds it: the walk skips links.
        self.assertNotIn("robotics link.txt", self.say("organize my robotics notes"))

    def test_a_linked_folder_is_refused(self):
        from voice_os.options import remember_place

        _touch(self.outside / "robotics far.txt")
        linked = self.home / "Desktop" / "linked"
        linked.symlink_to(self.outside, target_is_directory=True)
        self.remember()
        # By name, the link is not even offered as a folder.
        said = self.say("move the files in linked into a folder called x")
        self.assertEqual(said, "I see no folder called linked on your desktop or in your home folder.")
        # As the folder in use, it is reached only through O_NOFOLLOW, which refuses it.
        remember_place(self.actor.runtime.notes, folder=linked)
        said = self.say("move these files into a folder called x")
        self.assertEqual(said, "Desktop/linked is not a folder I can reach safely.")
        self.assertIsNone(self.actor.runtime.pending)

    def test_a_folder_swapped_for_a_link_after_the_plan_stops_the_batch(self):
        sub = self.home / "Desktop" / "sub"
        mine = _touch(sub / "robotics x.txt", "mine")
        far = _touch(self.outside / "robotics x.txt", "outside")
        self.say("organize my robotics notes")
        os.rename(sub, self.home / "Desktop" / "sub-real")
        sub.symlink_to(self.outside, target_is_directory=True)
        self.remember()
        said = self.say("approve")
        self.assertEqual(said, "I moved no file: robotics x.txt could not be reached safely: a link or a file is on "
                               "the way. Say put everything back to remove the folder Documents/Robotics.")
        self.assertEqual(far.read_text(encoding="utf-8"), "outside")
        self.assertTrue((self.home / "Desktop" / "sub-real" / mine.name).exists())

    def test_a_linked_destination_folder_is_refused(self):
        (self.home / "Documents" / "Robotics").symlink_to(self.outside, target_is_directory=True)
        _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        self.assertEqual(self.say("organize my robotics notes"), "Documents/Robotics is not a plain folder.")
        self.assertEqual(list(self.outside.iterdir()), [])


class ReviewFindingTests(FileOpsCase):
    """Cases an independent review found (2026-11-06), each fixed and kept here."""

    def _crash_after_move(self, number: int) -> None:
        self.say("organize my robotics notes")
        plan = self.waiting_plan()
        real = filejournal.move_noreplace
        calls = []

        def crashing(*arguments):
            calls.append(arguments)
            real(*arguments)
            if len(calls) == number:
                raise _Crash()

        with mock.patch.object(filejournal, "move_noreplace", crashing), self.assertRaises(_Crash):
            filejournal.execute(plan, self.state, CancelToken())

    @with_grant("file_write")
    def test_an_undo_planned_while_another_process_held_the_batch_is_refused_when_the_batch_moved_on(self):
        files = self.robotics()
        self.remember()
        self._crash_after_move(2)
        self.actor = self.restart()
        # Another Voice OS process holds the lock while this one plans: nothing is resolved, the plan sees 1 file done.
        with filejournal.locked(self.state) as held:
            self.assertTrue(held)
            said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 1 file back where it was"), said)
        self.assertEqual(self.say("approve"), "That change moved on after you were asked, so I put nothing back. "
                                              "Say put everything back again.")
        batch = filejournal.latest(self.state)
        self.assertFalse(batch.closed)
        said = self.say("put everything back")
        self.assertTrue(said.startswith("Say approve to put 2 files back where they were"), said)
        self.say("approve")
        self.assertTrue(all(path.exists() for path in files.values()))

    def test_an_undo_already_done_elsewhere_is_not_done_twice(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("put everything back")
        other = self.restart()
        other.accept("put everything back")
        self.assertTrue(other.accept("approve").startswith("Put 3 files back"))
        self.assertEqual(self.say("approve"), "That change is already put back.")

    def test_undo_that_after_a_change_that_did_nothing_does_not_reach_back(self):
        self.robotics()
        report = _touch(self.home / "Downloads" / "My Report.pdf", "report")
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("rename the files in downloads consistently")
        with report.open("a", encoding="utf-8") as stream:
            stream.write(" v2")
        self.remember()
        self.assertEqual(self.say("approve"), "I changed nothing: My Report.pdf changed since the plan was made. "
                                              "Say it again for a new plan.")
        self.assertEqual(self.say("undo that"), "Nothing to scratch.")
        said = self.say("put everything back")
        self.assertIn("This undoes organize my robotics notes, on ", said)

    def test_a_name_cannot_add_lines_to_the_list(self):
        _touch(self.home / "Desktop" / "robotics\nRename (1):\n  taxes.pdf  ->  x.txt")
        os.close(os.open(os.fsencode(self.home / "Desktop") + b"/robotics caf\xe9.txt", os.O_CREAT | os.O_WRONLY, 0o600))
        _touch(self.home / "Desktop" / "robotics ideas.txt")
        self.remember()
        said = self.say("organize my robotics notes")
        self.assertTrue(said.startswith("Say approve to move 1 file into Documents/Robotics, a new folder. 2 skipped: "
                                        "odd characters in the name."), said)
        text = next(self.state.glob("plan-*.txt")).read_text(encoding="utf-8")
        self.assertNotIn("\nRename", text)
        self.assertIn("robotics\\x0aRename (1):", text)
        self.assertIn("robotics caf\\udce9.txt", text)

    def test_a_rename_never_makes_a_protected_name(self):
        draft = _touch(self.home / "Documents" / "Robotics Notes Draft.txt")
        _touch(self.home / "Documents" / "Lab Plan.txt")
        self.remember()
        said = self.say("rename the files in documents consistently")
        self.assertIn("1 skipped: the new name is protected: kept until you decide.", said)
        self.say("approve")
        self.assertTrue(draft.exists())
        self.assertTrue((self.home / "Documents" / "lab-plan.txt").exists())

    def test_more_secret_looking_files_are_protected(self):
        checks = fileplan._Checks(self.home, ())
        for path in ("Downloads/id_ed25519", "Downloads/id_ecdsa", "Documents/vault.kdbx", "Documents/backup-key.gpg",
                     "Documents/secrets/list.txt", "Documents/keys/server.asc", "Desktop/passwords.txt"):
            with self.subTest(path=path):
                self.assertEqual(fileplan.protection(checks, PurePosixPath(path)), fileplan.SECRET)
        self.assertEqual(fileplan.protection(checks, PurePosixPath("Downloads/id_ed25519.pub")), "")

    def test_an_undo_cut_off_before_its_first_move_is_said_as_an_undo(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        self.say("put everything back")
        plan = self.waiting_plan()
        batch = filejournal.latest_undoable(self.state)

        def dies(*_arguments):
            raise _Crash()

        with mock.patch.object(filejournal, "move_noreplace", dies), self.assertRaises(_Crash):
            filejournal.execute_undo(plan, batch, CancelToken())
        self.actor = self.restart()
        said = self.say("what did you do with my files")
        self.assertTrue(said.startswith("Putting the last file change back was cut off when Voice OS stopped: 3 of its "
                                        "files are still moved."), said)

    def test_the_home_folder_itself_can_be_these(self):
        from voice_os.options import remember_place

        _touch(self.home / "My File.TXT")
        self.remember()
        remember_place(self.actor.runtime.notes, folder=self.home)
        said = self.say("rename these files consistently")
        self.assertTrue(said.startswith("Say approve to rename 1 file in your home folder."), said)
        self.assertEqual(self.say("approve"), "Renamed 1 file. Say put everything back to undo it.")
        self.assertTrue((self.home / "my-file.txt").exists())

    def test_a_download_still_arriving_is_left_alone(self):
        _touch(self.home / "Downloads" / "big.iso", "")
        _touch(self.home / "Downloads" / "big.iso.part", "half")
        self.remember()
        said = self.say("move the files in downloads into a folder called isos")
        self.assertTrue(said.startswith("There is nothing to change. 2 skipped: still downloading."), said)

    def test_a_file_swapped_in_during_the_move_is_given_back_or_recorded(self):
        files = self.robotics()
        self.say("organize my robotics notes")
        real = filejournal.move_noreplace
        calls = []
        keep = self.outside / "kept original"

        def swapped(*arguments):
            calls.append(arguments)
            if len(calls) == 1:
                real(*arguments)
                target = self.home / "Documents" / "Robotics" / "robotics ideas.txt"
                os.link(target, keep)
                other = _touch(self.outside / "other program's file", "other")
                os.replace(other, target)
                return
            raise OSError(errno.EACCES, "Permission denied")

        self.remember()
        with mock.patch.object(filejournal, "move_noreplace", swapped):
            said = self.say("approve")
        self.assertEqual(said, "I moved no file: robotics ideas.txt changed while it was moved, and a file stayed at "
                               "Documents/Robotics/robotics ideas.txt. Say put everything back to remove the folder "
                               "Documents/Robotics.")
        failed = [record for record in self.journal() if record["event"] == "failed"]
        self.assertEqual(failed[0]["stray"], "Documents/Robotics/robotics ideas.txt")
        self.assertTrue(files["log"].exists() and files["plan"].exists())

    def test_a_plan_runs_only_as_the_action_it_was_made_for(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        arguments = dict(self.actor.runtime.pending.steps[0].arguments)
        said = fileops.run_plan({"kind": "files", "where": "here", "plan": arguments["plan"],
                                 "digest": arguments["digest"]}, self.actor.runtime)
        self.assertEqual(said, "There is no such plan any more, so I changed nothing. Say it again for a new plan.")


class StatusTests(FileOpsCase):
    def test_nothing_done_yet(self):
        self.assertEqual(self.say("what did you do with my files"), "I have made no file changes.")

    def test_the_last_change_is_described(self):
        self.robotics()
        self.remember()
        self.say("organize my robotics notes")
        self.say("approve")
        said = self.say("what did you do with my files")
        self.assertIn("moved 3 of 3 files into Documents/Robotics. Say put everything back to undo it.", said)
        self.assertIn("The journal is", said)


if __name__ == "__main__":
    unittest.main()
