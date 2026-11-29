"""Task history controls (detailed-b MEM-006, next-steps F-5, p7-p8 REQ-P8-004.2, detailed-b MEM-001 a): "export my task
history", the retention setting, the audit log's rotation, a locked task store, and the scripts' private writers. On
temporary folders and the existing fakes only."""

from __future__ import annotations

import json
import stat
import tempfile
import unittest
from pathlib import Path

from tests.test_controls import _actor
from voice_os.contracts import ActionSpec, target_of
from voice_os.taskstore import StepCheckpoint, TaskStore

PLAIN_GOAL = "make a folder called alpha in my documents folder"
SECRET = "zebraquartz"
PRIVATE_GOAL = f"show me the python files in {SECRET}"


def _spec(capability: str, phrase: str, tier: int = 1, index: int = 0, task: str = "t") -> ActionSpec:
    return ActionSpec(
        action_id=f"{task}:{index}", capability=capability, arguments={"words": phrase}, target=target_of({}),
        tier=tier, approval={0: "none", 1: "none"}[tier], idempotent=True, retry_limit=0, timeout_s=8.0,
        verification="voice_os.test.verify", verify_level="self_reported", method="read", goal=phrase,
        expects="", phrase=phrase)


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "tasks.sqlite3"
        self.home = self.folder / "home"
        (self.home / "Documents").mkdir(parents=True)
        store = TaskStore(self.path)
        plain = store.create("plain", PLAIN_GOAL, [PLAIN_GOAL], [1], "said",
                             specs=[_spec("create_folder", PLAIN_GOAL, task="plain")])
        store.move(plain, "planned")
        store.move(plain, "running")
        store.mark_step(plain, 0, "running")
        store.mark_step(plain, 0, "verified")
        store.checkpoint(plain, 0, StepCheckpoint("success", True, "made alpha", {}, 5.0))
        store.move(plain, "completed")
        # list_files is a private capability (voice_os.fileagent): its words are withheld from the audit log.
        store.create("private", PRIVATE_GOAL, [PRIVATE_GOAL], [0], "said",
                     specs=[_spec("list_files", PRIVATE_GOAL, tier=0, task="private")])

    def test_export_writes_a_private_file_without_withheld_words(self) -> None:
        actor = _actor(tasks=self.path)
        actor.runtime.home = self.home
        said = actor.accept("export my task history")
        made = sorted((self.home / "Documents").glob("task-history-*.json"))
        self.assertEqual(len(made), 1, said)
        exported = made[0]
        self.assertIn(f"Documents/{exported.name}", said)
        self.assertIn("2 tasks", said)
        # The reply reveals only the count and the file's name (consent.REPLY_KINDS: CHOICES), never a goal's words.
        self.assertNotIn("alpha", said)
        self.assertNotIn(SECRET, said)
        self.assertEqual(stat.S_IMODE(exported.stat().st_mode), 0o600)
        text = exported.read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        data = json.loads(text)
        tasks = {task["id"]: task for task in data["tasks"]}
        self.assertEqual(set(tasks), {"plain", "private"})
        plain = tasks["plain"]
        self.assertEqual(plain["goal"], PLAIN_GOAL)
        self.assertEqual(plain["status"], "completed")
        self.assertIsInstance(plain["created"], str)
        self.assertEqual(plain["steps"][0]["words"], PLAIN_GOAL)
        self.assertEqual(plain["steps"][0]["state"], "verified")
        self.assertEqual(plain["steps"][0]["capability"], "create_folder")
        self.assertTrue(plain["steps"][0]["verified"])
        # The planned arguments are never written; a private step's words and its task's goal are withheld.
        self.assertNotIn("arguments", plain["steps"][0])
        self.assertEqual(tasks["private"]["steps"][0]["words"], "")
        self.assertEqual(tasks["private"]["goal"], "")
        self.assertTrue(tasks["private"]["withheld"])
        record = actor.runtime.audit.records[-1]
        self.assertEqual(record["capability"], "export_task_history")
        self.assertTrue(record["verified"])

    def test_an_empty_history_writes_nothing(self) -> None:
        actor = _actor(tasks=self.folder / "empty.sqlite3")
        actor.runtime.home = self.home
        said = actor.accept("export my task history")
        self.assertEqual(said, "There is no stored task to export. Nothing was written.")
        self.assertEqual(list((self.home / "Documents").iterdir()), [])


class _Export(unittest.TestCase):
    """One plain stored task (or the rows a test makes) and a home with a Documents folder."""

    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "tasks.sqlite3"
        self.home = self.folder / "home"
        (self.home / "Documents").mkdir(parents=True)

    def store(self, goal: str = PLAIN_GOAL) -> None:
        TaskStore(self.path).create("p", goal, [goal], [1], "said", specs=[_spec("create_folder", goal, task="p")])

    def actor(self, **kwargs):  # type: ignore[no-untyped-def]
        actor = _actor(tasks=self.path, **kwargs)
        actor.runtime.home = self.home
        return actor

    def made(self) -> list[Path]:
        return sorted((self.home / "Documents").glob("task-history-*.json"))


class SecretTests(_Export):
    def test_a_spoken_password_and_a_url_token_are_redacted_in_the_file(self) -> None:
        # The audit log, the effect log and the panel redact these (voice_os.audit.redact_text); the export, the one
        # history sink that leaves state/, must too (review r1, S1).
        self.store("open https://example.com/reset?token=abcdef123456 and my password is hunter2")
        said = self.actor().accept("export my task history")
        made = self.made()
        self.assertEqual(len(made), 1, said)
        text = made[0].read_text(encoding="utf-8")
        self.assertNotIn("hunter2", text)
        self.assertNotIn("abcdef123456", text)
        task = json.loads(text)["tasks"][0]
        self.assertIn("example.com", task["goal"])
        self.assertIn("example.com", task["steps"][0]["words"])


class StopTests(_Export):
    def test_stop_before_the_write_leaves_documents_empty(self) -> None:
        # Stop lands while the store is read; the file must not be written after it (review r1, S2), as
        # makefiles.run_create_file checks the token right before its write.
        from unittest import mock

        from voice_os import taskexport

        self.store()
        actor = self.actor()
        real = taskexport.history

        def stopped_while_reading(store, ctx):  # type: ignore[no-untyped-def]
            actor.runtime.cancel.cancel()
            return real(store, ctx)

        with mock.patch.object(taskexport, "history", stopped_while_reading):
            said = actor.accept("export my task history")
        self.assertEqual(list((self.home / "Documents").iterdir()), [], said)


class SpecLessRowTests(_Export):
    def test_a_step_stored_without_a_spec_has_its_words_withheld(self) -> None:
        # A schema-1 row, or a spec that could not be read back: its capability is unknown, so whether it is private
        # cannot be told, and its words and goal are withheld (fail closed; review r1, C1).
        TaskStore(self.path).create("legacy", PRIVATE_GOAL, [PRIVATE_GOAL], [0], "said")
        said = self.actor().accept("export my task history")
        made = self.made()
        self.assertEqual(len(made), 1, said)
        text = made[0].read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        task = json.loads(text)["tasks"][0]
        self.assertTrue(task["withheld"])
        self.assertEqual(task["steps"][0]["words"], "")

    def test_a_step_whose_capability_is_no_longer_registered_has_its_words_withheld(self) -> None:
        # R1 of the re-check (review r2): a stored spec whose capability an upgrade renamed or removed cannot be told
        # private or not either, so its words and its task's goal are withheld too (fail closed).
        gone = "old_private_reader_gone"
        TaskStore(self.path).create("renamed", PRIVATE_GOAL, [PRIVATE_GOAL], [0], "said",
                                    specs=[_spec(gone, PRIVATE_GOAL, tier=0, task="renamed")])
        said = self.actor().accept("export my task history")
        made = self.made()
        self.assertEqual(len(made), 1, said)
        text = made[0].read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        task = json.loads(text)["tasks"][0]
        self.assertTrue(task["withheld"])
        self.assertEqual((task["goal"], task["steps"][0]["words"], task["steps"][0]["capability"]), ("", "", gone))


class WriteFailureTests(_Export):
    def _fail(self, removed: bool) -> str:
        import errno
        import os
        from unittest import mock

        self.store()
        failed = OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        with mock.patch("voice_os.makefiles._write_new", return_value=(failed, removed)):
            return self.actor().accept("export my task history")

    def test_a_failed_write_that_left_its_file_says_it_may_be_cut_short(self) -> None:
        # review r1, C2: "Nothing was kept" was said even when the unfinished file could not be removed.
        said = self._fail(removed=False)
        self.assertNotIn("nothing was", said.lower())
        self.assertIn("could not remove the unfinished file", said)
        self.assertIn("No space left on device", said)

    def test_a_failed_write_that_removed_its_file_says_nothing_was_saved(self) -> None:
        said = self._fail(removed=True)
        self.assertIn("I removed the unfinished file, so nothing was saved.", said)


class ModeTests(_Export):
    """Pins of what is right already (review r1, C4)."""

    def test_read_only_mode_writes_nothing(self) -> None:
        self.store()
        said = self.actor(read_only=True).accept("export my task history")
        self.assertEqual(list((self.home / "Documents").iterdir()), [], said)
        self.assertNotIn("Exported", said)

    def test_a_dry_run_writes_nothing(self) -> None:
        self.store()
        said = self.actor(dry_run=True).accept("export my task history")
        self.assertEqual(list((self.home / "Documents").iterdir()), [], said)
        self.assertNotIn("Exported", said)

    def test_a_symlinked_documents_folder_is_not_written_through(self) -> None:
        self.store()
        outside = self.folder / "outside"
        outside.mkdir()
        (self.home / "Documents").rmdir()
        (self.home / "Documents").symlink_to(outside)
        said = self.actor().accept("export my task history")
        self.assertEqual(list(outside.iterdir()), [], said)

    def test_the_audit_record_of_the_export_holds_no_stored_goal(self) -> None:
        self.store(f"make a folder called {SECRET} in my documents folder")
        actor = self.actor()
        said = actor.accept("export my task history")
        self.assertEqual(len(self.made()), 1, said)
        self.assertNotIn(SECRET, json.dumps(actor.runtime.audit.records))


if __name__ == "__main__":
    unittest.main()
