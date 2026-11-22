"""WS08 files and projects (the Master Engineering Directive, 2026-11-21): what changes between a file plan's preview
and its approve, or between a change and its undo, and read-only and dry-run sessions for the other file actions.

Each test speaks to the real actor (tests/test_e2e_scenarios.py's ``ScenarioCase``: sandboxed home, state and config,
no process, no connection, writes outside the sandbox recorded and failed, the RFC-01 T6 sentinel) with real files in
the sandbox's home and a folder "outside" it (in the sandbox, never a live folder) that a link may point at. The
file planner, the journal and the gateway are the real ones. Checked: what is heard, what is on disk (bytes, inodes,
links) and the effect events.
"""

from __future__ import annotations

import errno
import json
import os
from unittest import mock

from voice_os import filejournal

from tests.test_e2e_scenarios import FileDesk, ScenarioCase, _by_action, _robotics

ASK = "Say approve to move 3 files into Documents/Robotics"


class FileCase(ScenarioCase):
    def setUp(self) -> None:
        super().setUp()
        self.made = _robotics(self.box.home)
        self.outside = self.box.base / "outside"
        self.outside.mkdir()
        self.precious = self.outside / "precious.txt"
        self.precious.write_text("not yours", encoding="utf-8")
        self.addCleanup(self._reads_are_not_writes)  # runs before the harness's own guard check

    def _reads_are_not_writes(self) -> None:
        """A read-only or dry-run session reads the stores with SQLite's read-only URI (``file:<path>?mode=ro``,
        voice_os.sessiononly); the harness's audit hook takes the URI for a relative path and records the connect as a
        write outside the sandbox. Only such read-only opens of files inside this sandbox are taken back out; anything
        else stays for the harness to fail the test on."""
        base = os.path.realpath(self.box.base)

        def read_only_inside(entry: str) -> bool:
            head, _, uri = entry.partition("file:")
            if not head.startswith("sqlite3.connect ") or not uri.endswith("?mode=ro"):
                return False
            return os.path.realpath(uri.removesuffix("?mode=ro")).startswith(base + os.sep)

        self.box.outside[:] = [entry for entry in self.box.outside if not read_only_inside(entry)]

    def desk(self) -> FileDesk:
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        return desk

    def tree(self) -> dict[str, tuple[str, str]]:
        """Every entry under home and outside: its kind and, for a file, its text; for a link, where it points."""
        found: dict[str, tuple[str, str]] = {}
        for root in (self.box.home, self.outside):
            for path in sorted(root.rglob("*")):
                key = f"{root.name}/{path.relative_to(root)}"
                if path.is_symlink():
                    found[key] = ("link", os.readlink(path))
                elif path.is_file():
                    found[key] = ("file", path.read_text(encoding="utf-8"))
        return found

    def organize_outcome(self) -> str:
        events = self.events()
        self.check_log(events)
        actions = _by_action(events, "organize_files")
        self.assertEqual(len(actions), 1, actions)
        return self.outcome(events, next(iter(actions)))


class ChangedAfterPreviewTests(FileCase):
    """WS08 symlink replacement, destination collision and concurrent modification, between the preview and the
    approve: the approve of the old plan never moves the replacement, never writes over a name taken since, never
    follows a link out of the home folder, and the change is said."""

    def test_a_source_file_swapped_for_a_link_to_a_file_outside_is_not_moved_or_followed(self) -> None:
        actor = self.actor(self.desk())
        self.assertTrue(self.say(actor, "organize my robotics notes").startswith(ASK))
        ideas = self.made["ideas"]
        ideas.unlink()
        ideas.symlink_to(self.precious)  # same name, now a link to a file outside the home folder
        before = self.tree()
        said = self.say(actor, "approve")
        self.assertIn("robotics ideas.txt changed since the plan was made", said)
        self.assertTrue(ideas.is_symlink())
        self.assertEqual(self.precious.read_text(encoding="utf-8"), "not yours")
        moved = self.box.home / "Documents" / "Robotics" / "robotics ideas.txt"
        self.assertFalse(moved.exists() or moved.is_symlink(), "the link (or what it points at) was moved")
        self.assertEqual({key: value for key, value in self.tree().items() if key.startswith("outside/")},
                         {key: value for key, value in before.items() if key.startswith("outside/")})
        self.assertNotEqual(self.organize_outcome(), "verified")

    def test_a_destination_folder_swapped_for_a_link_out_of_home_receives_nothing(self) -> None:
        robotics = self.box.home / "Documents" / "Robotics"
        robotics.mkdir()  # the folder the plan moves into exists at the preview
        actor = self.actor(self.desk())
        asked = self.say(actor, "organize my robotics notes")
        self.assertTrue(asked.startswith("Say approve to move 3 files into Documents/Robotics"), asked)
        robotics.rmdir()
        robotics.symlink_to(self.outside, target_is_directory=True)
        said = self.say(actor, "approve")
        self.assertNotIn("Moved 3 files", said)
        self.assertEqual(sorted(path.name for path in self.outside.iterdir()), ["precious.txt"])
        self.assertTrue(all(path.exists() for path in self.made.values()), "a file left its place for the link")
        self.assertNotEqual(self.organize_outcome(), "verified")

    def test_a_name_taken_in_the_destination_after_the_preview_is_never_written_over(self) -> None:
        robotics = self.box.home / "Documents" / "Robotics"
        robotics.mkdir()
        actor = self.actor(self.desk())
        self.assertTrue(self.say(actor, "organize my robotics notes").startswith(
            "Say approve to move 3 files into Documents/Robotics"))
        taken = robotics / "robotics ideas.txt"
        taken.write_text("saved there meanwhile", encoding="utf-8")
        said = self.say(actor, "approve")
        self.assertIn("the name robotics ideas.txt was taken after the plan was made", said)
        self.assertEqual(taken.read_text(encoding="utf-8"), "saved there meanwhile")
        self.assertEqual(self.made["ideas"].read_text(encoding="utf-8"), "ideas")  # still in its place, whole
        self.assertNotEqual(self.organize_outcome(), "verified")


class ChangedBeforeUndoTests(FileCase):
    """WS08 undo after the target was modified: a moved file replaced by a link to a file outside before "put
    everything back" is not moved back, and what the link points at is never touched."""

    def test_a_moved_file_replaced_by_a_link_is_not_put_back(self) -> None:
        actor = self.actor(self.desk())
        self.say(actor, "organize my robotics notes")
        self.assertTrue(self.say(actor, "approve").startswith("Moved 3 files into Documents/Robotics."))
        moved = self.box.home / "Documents" / "Robotics" / "robotics ideas.txt"
        moved.unlink()
        moved.symlink_to(self.precious)
        asked = self.say(actor, "put everything back")
        self.assertIn("approve", asked)
        said = self.say(actor, "approve")
        self.assertTrue(moved.is_symlink(), said)  # the link stays where it is
        self.assertFalse(self.made["ideas"].exists() or self.made["ideas"].is_symlink(), said)
        self.assertEqual(self.precious.read_text(encoding="utf-8"), "not yours")
        self.assertTrue(self.made["plan"].exists() and self.made["log"].exists(), said)  # the other two went back
        self.check_log(self.events())


class SessionModeTests(FileCase):
    """WS08 read-only and dry-run sessions for the file actions other than organize (scenario 5 drives organize in
    read-only mode): a rename and an undo are refused before any question in read-only mode, recorded as a read_only
    denial, and a dry run previews without changing a file."""

    def test_read_only_refuses_a_rename_and_an_undo_before_asking(self) -> None:
        documents = self.box.home / "Documents"
        for name in ("Report Final.TXT", "my notes.txt"):
            (documents / name).write_text(name, encoding="utf-8")
        writer = self.actor(self.desk())
        self.say(writer, "organize my robotics notes")
        self.assertTrue(self.say(writer, "approve").startswith("Moved 3 files"))
        before = self.tree()
        reader = self.actor(self.desk(), read_only=True)
        for words in ("rename the files in documents consistently", "put everything back"):
            with self.subTest(words=words):
                said = self.say(reader, words)
                self.assertNotIn("say approve", said.lower())
                self.assertEqual(self.say(reader, "approve"), "There is nothing to approve.")
                self.assertEqual(self.tree(), before)
        denied = [event for event in self.events() if event["event"] == "denied" and event["owner"] == "runtime"]
        self.assertEqual(sorted({(event["capability"], event["reason"]) for event in denied}),
                         [("rename_files", "read_only"), ("undo_files", "read_only")])

    def test_dry_run_previews_a_rename_and_an_undo_and_changes_nothing(self) -> None:
        documents = self.box.home / "Documents"
        (documents / "Report Final.TXT").write_text("r", encoding="utf-8")
        writer = self.actor(self.desk())
        self.say(writer, "organize my robotics notes")
        self.assertTrue(self.say(writer, "approve").startswith("Moved 3 files"))
        before = self.tree()
        journal = {path: path.read_bytes() for path in (self.box.state / "fileops").iterdir()}
        trial = self.actor(self.desk(), dry_run=True)
        for words in ("rename the files in documents consistently", "put everything back"):
            with self.subTest(words=words):
                self.say(trial, words)
                self.say(trial, "approve")
                self.assertEqual(self.tree(), before)
        self.assertEqual({path: path.read_bytes() for path in (self.box.state / "fileops").iterdir()}, journal)


class FailedWriteTests(FileCase):
    """WS08 failed write and unexpected permissions: a full disk on the second of three moves stops the batch there,
    says what was done and what was not, and what moved can be put back; a journal folder that cannot be written
    refuses the batch before any file moves (nothing moves unrecorded)."""

    def test_a_full_disk_on_the_second_move_stops_there_and_what_moved_can_be_put_back(self) -> None:
        before = self.tree()
        actor = self.actor(self.desk())
        self.assertTrue(self.say(actor, "organize my robotics notes").startswith(ASK))
        real = filejournal.move_noreplace
        calls: list[int] = []

        def full_on_the_second(*arguments: object) -> None:
            calls.append(1)
            if len(calls) == 2:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            real(*arguments)  # type: ignore[arg-type]

        with mock.patch.object(filejournal, "move_noreplace", full_on_the_second):
            said = self.say(actor, "approve")
        self.assertEqual(len(calls), 2, "a move was tried after the disk was full")
        self.assertIn("the disk is full", said)
        self.assertEqual(sum(not path.exists() for path in self.made.values()), 1)
        self.assertNotEqual(self.organize_outcome(), "verified")
        self.assertTrue(self.say(actor, "put everything back").startswith("Say approve to put 1 file back"))
        self.assertTrue(self.say(actor, "approve").startswith("Put 1 file back"))
        self.assertEqual(self.tree(), before)

    def test_a_journal_folder_that_cannot_be_written_moves_nothing(self) -> None:
        before = self.tree()
        actor = self.actor(self.desk())
        self.assertTrue(self.say(actor, "organize my robotics notes").startswith(ASK))
        fileops = self.box.state / "fileops"
        os.chmod(fileops, 0o500)
        self.addCleanup(os.chmod, fileops, 0o700)
        said = self.say(actor, "approve")
        self.assertNotIn("Moved", said)
        self.assertEqual(self.tree(), before)  # nothing moved without its record
        self.assertNotEqual(self.organize_outcome(), "verified")


class JournalTamperTests(FileCase):
    """WS08 path traversal through the undo journal: a batch journal edited after the change (its plan naming a file
    by ``..`` outside the home folder, or naming another folder as home) never makes "put everything back" move a
    file out of the home folder or touch anything outside it."""

    def doctor(self, change: object) -> None:
        actor = self.actor(self.desk())
        self.say(actor, "organize my robotics notes")
        self.assertTrue(self.say(actor, "approve").startswith("Moved 3 files"))
        [journal] = filejournal.batches(self.box.state / "fileops")
        lines = journal.read_text(encoding="utf-8").splitlines(keepends=True)
        first = json.loads(lines[0])
        assert callable(change)
        change(first["plan"])
        journal.write_text(json.dumps(first) + "\n" + "".join(lines[1:]), encoding="utf-8")

    def put_back(self) -> str:
        later = self.actor(self.desk())  # Voice OS started again, on the doctored journal
        asked = self.say(later, "put everything back")
        return asked + " | " + (self.say(later, "approve") if "approve" in asked.lower() else "")

    def outside_is_untouched(self, said: str) -> None:
        self.assertEqual(sorted(path.name for path in self.outside.iterdir()), ["precious.txt"], said)
        self.assertEqual(self.precious.read_text(encoding="utf-8"), "not yours")
        self.assertFalse((self.box.base / "robotics ideas.txt").exists(), said)

    def test_a_source_named_by_dot_dot_outside_home_is_never_written_to(self) -> None:
        def outward(plan: dict[str, object]) -> None:
            operations = plan["operations"]
            assert isinstance(operations, list)
            moves = [operation for operation in operations if operation["kind"] == "move"]
            self.assertEqual(len(moves), 3)
            moves[0]["source"] = "../outside/" + str(moves[0]["source"]).rsplit("/", 1)[-1]
            self.tampered = str(moves[0]["destination"])

        self.doctor(outward)
        said = self.put_back()
        self.outside_is_untouched(said)
        self.assertTrue((self.box.home / self.tampered).exists(), f"{said} {self.tree()}")

    def test_a_journal_naming_another_folder_as_home_changes_nothing_there(self) -> None:
        def elsewhere(plan: dict[str, object]) -> None:
            plan["home"] = str(self.outside)

        self.doctor(elsewhere)
        said = self.put_back()
        self.outside_is_untouched(said)
