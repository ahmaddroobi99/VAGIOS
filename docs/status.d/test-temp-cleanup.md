# Batch test-temp-cleanup (fix/test-temp-cleanup)

- Milestone: Phase C preparation, test infrastructure (Ahmad's answer of 2026-11-14: separate test-only PR).
- Scope: `tests/conftest.py` (new), `tests/test_session_temp.py` (new, category unit), `scripts/test_report.py`
  (category). No product code; no existing test changed.
- Checklist: failing tests first [x]; fix [x]; focused runs [x]; full suite [x] (2720 passed, 0 failed at 28beb4a; nothing left behind); independent review [x] (request changes, minor; taken); merge (needs Ahmad) [ ].
- Blockers: none.
- Next: whole suite after the review changes, push, PR; merge only on Ahmad's word.
