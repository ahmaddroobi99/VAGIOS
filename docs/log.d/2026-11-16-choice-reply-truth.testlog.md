# Test log: the choice reply says what went out (branch fix/choice-reply-truth, 2026-11-16)

Runs under the lock, from the worktree `.claude/worktrees/c1-registry` (its `src` first, `models` linked), `TMPDIR`
in the session scratchpad. Base: `main` `4cb28e9`.

## 2026-11-16 — the change

- `ruff check src`: all checks passed. `mypy --strict src`: no issues in 131 source files. PASS.
- `pytest tests/test_cloud_disclosure.py tests/test_choose.py tests/test_folderpick.py`: 85 passed, 32 subtests. The new
  `TruthfulReplyTests` cover each record (sent and answered, sent and failed, words only, local, no model, the model's
  own pick) and a folder pick through the actor after an approved list send. PASS.
- The review of `ee02d40` ran, read only:
  - the whole suite at `ee02d40`: 2783 passed, 7032 subtests;
  - mypy and ruff passed;
  - probes with a real `CloudModel` (fake opener) and fake local models;
  - nine mutations, all caught except T6 (`choose.py`'s old sentence).

  Findings F1–F5 (decisions entry).
- After the redesign:
  - `ruff check src tests`: passed; `mypy --strict src`: no issues in 131 files.
  - `pytest tests/test_cloud_disclosure.py tests/test_choose.py tests/test_folderpick.py tests/test_routes.py
    tests/test_deepseek_routes.py`: 114 passed, 57 subtests.
  - Mutations in scratch copies, against the three test files:
    - R1, the record ignores the chain's attempts: 3 fail;
    - R2, the chain records nothing: 3;
    - R3, `choose.py` says the old sentence: 2;
    - R4, a failed request said as answered: 4;
    - R5, the local answer not recorded: 4;
    - R6, words-only said as local-only: 3.

  PASS.
- `scripts/gate.py --targeted`: OK, 1 advisory (base `4cb28e9` not yet certified; PR #63 records its run). PASS.
- Whole suite at `358b504`, a clean checkout, under the lock, `models` linked: **2784 passed, 0 failed**, 0 skipped,
  7036 subtests passed in 389.43 s; exit 0; the `TMPDIR` held 0 entries after it. PASS. Output:
  `state/backups/program/phase-c/reply-358b504.txt`, `reply-358b504.xml`.
- The re-check of `358b504`, read only:
  - the whole suite at `358b504`: 2784 passed, 7036 subtests;
  - mypy and ruff passed;
  - its probes;
  - mutations T1–T9 and U1–U10: all caught except U2 (no effect today) and U10 (cloud read from the attribute).

  PASS, with E1.
- After E1's test: the new test passes; U10 in a scratch copy fails it. PASS.
- Whole suite at `db74659` (the final code), a clean checkout, under the lock: **2785 passed, 0 failed**, 0 skipped,
  7036 subtests passed in 373.54 s; exit 0; the `TMPDIR` held 0 entries after it. PASS. Output:
  `state/backups/program/phase-c/reply-db74659.txt`, `reply-db74659.xml`.
