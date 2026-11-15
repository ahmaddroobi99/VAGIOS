# Batch test-fileops-isolation (fix/test-fileops-isolation)

- Milestone: Phase C preparation; fixes D-10 of the C0 baseline (Ahmad's answer of 2026-11-14).
- Scope: test-only, `tests/test_remember.py` (the test actor's `fileops_dir`, one new test). The live test batch in
  the main checkout's `state/fileops` was moved to `state/backups/` (not tracked).
- Checklist: failing test first [x]; fix [x]; whole suite [x] (2716 passed, 0 failed; `state/fileops` untouched);
  brought up to date with main [x] (70c5423: 2733 passed, 0 failed); independent review [x] (approve; two test-log nits fixed); merge (needs Ahmad) [ ].
- Blockers: none.
