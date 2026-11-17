# Test log: the choice reply says what went out (branch fix/choice-reply-truth, 2026-11-16)

Runs under the lock, from the worktree `.claude/worktrees/c1-registry` (its `src` first, `models` linked), `TMPDIR`
in the session scratchpad. Base: `main` `4cb28e9`.

## 2026-11-16 — the change

- `ruff check src`: all checks passed. `mypy --strict src`: no issues in 131 source files. PASS.
- `pytest tests/test_cloud_disclosure.py tests/test_choose.py tests/test_folderpick.py`: 85 passed, 32 subtests. The new
  `TruthfulReplyTests` cover each record (sent and answered, sent and failed, words only, local, no model, the model's
  own pick) and a folder pick through the actor after an approved list send. PASS.
