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


if __name__ == "__main__":
    unittest.main()
