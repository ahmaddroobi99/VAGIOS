# Decisions: the remember tests keep their file journal to themselves (branch fix/test-fileops-isolation, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's answer of 2026-11-14 to D-10 of the C0 baseline:
"Fix test, move entry out". Test-only: no file under `src/` changes.

## 2026-11-14 — Cause and fix

- **Cause:** `MemoryTestCase.actor()` (`tests/test_remember.py`) gave the actor no `fileops_dir`, so
  `fileops.journal_dir` fell back to `STATE / "fileops"`, the checkout's own live journal. One test approves a file
  move: `ProjectScopeTests.test_a_folder_correction_while_an_approval_waits_cannot_change_what_the_approved_step_acts_on`
  (found by running each test of the file alone in a worktree with no `state/fileops`: only that one created it). So
  every whole run left a plan, a batch journal and a lock in the checkout's `state/fileops`.
- **Fix:** `actor.runtime.fileops_dir = self.state / "fileops"`, as `tests/test_fileops.py` already does for its
  actors. A new test (`IsolationTests`) fails before it and passes after.
- **Evidence that no other test writes there:** a whole run from a worktree with no `state/fileops` left none.

## 2026-11-14 — The entry in Ahmad's live journal (his approval)

- The main checkout's `state/fileops` held the test batch of 2026-11-13 17:20:22 ("move the pdf files into a folder
  called invoices", home `/tmp/tmpyq0qeptx`, an 8-byte `Downloads/Resume_2026.pdf` fixture) as its only batch.
  Moved, not deleted, to `state/backups/fileops-test-batch-2026-11-13/` with a README on how to put it back:
  `plan-b8c5745d4988.txt` and `batch-01794615622879138957-b8c5745d4988.jsonl`, sha256 identical before and after
  (`56d6aa06…`, `ed06530e…`). The empty `lock` stayed. `state/` is not tracked; nothing in git changed for this.
