# Test log: strict read-only and dry-run (branch feat/readonly-strict, 2026-11-14)

All runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock`, with the shared venv, from the worktree.

## Before the fix (commit bf0404d, markers removed in a temporary copy of the file)

- `pytest -q -p no:cacheprovider tests/test_tmp_nomark.py` (tests/test_readonly_strict.py without the
  expectedFailure markers): `16 failed, 12 passed, 2 subtests passed`. Each failure named the changed file:
  tasks.sqlite3 (multi-step run, read-only and dry run; start marking a task interrupted; no file made),
  context.sqlite3 ("read the results" in read-only; expired rows deleted in both modes), autopilot.json (paused plan,
  read-only), schedules.json (due schedule moved on; unreadable file set aside as `schedules.json.corrupt-*`), and the
  whole-session tests (read-only: schedules.json, tasks.sqlite3; dry run: schedules.json, context.sqlite3,
  tasks.sqlite3). Ordinary-mode controls passed. FAIL (as expected) before the fix.
- Committed with `@unittest.expectedFailure`: `pytest tests/test_readonly_strict.py -rxXf`: 11 xfailed (the
  ordinary control for interrupted tasks failed on a seeding bug, fixed before the commit). The gate (`--targeted`)
  passed: OK, 1 advisory (base has no recorded whole-suite run).

## After the fix

- `pytest -q -p no:cacheprovider tests/test_readonly_strict.py`: `30 passed, 24 subtests passed in 0.64s`. PASS.
- Focused: `pytest -q -p no:cacheprovider tests/test_readonly_strict.py tests/test_readonly_confirm_gap.py
  tests/test_agentjobs.py tests/test_agentpipes.py tests/test_autonomy.py tests/test_clispeak.py tests/test_commands.py
  tests/test_contextstore.py tests/test_fileops.py tests/test_layla.py tests/test_remember.py tests/test_schedules.py
  tests/test_size_budget.py tests/test_taskstore_transitions.py`:
  `524 passed, 1 warning, 1514 subtests passed in 65.54s (0:01:05)`. PASS.
- `mypy --strict src`: Success: no issues found in 130 source files. `ruff check src tests scripts`: All checks
  passed. `scripts/capability_catalog.py --check`: up to date. `scripts/test_report.py`: exit 0. PASS.
- `scripts/gate.py --targeted` on the working tree: every check PASS, 1 advisory (base). PASS.
- Not covered by an automated test: `panel._spoken_hands_free` and `panel._watch_memory` (GTK window). MANUAL-PENDING:
  1. `./voice-os panel --read-only` (or the window started read-only); 2. say "Layla, hands free on"; 3. check that
  state/settings.json and state/logs/memory.log did not change (after a minute).

## Whole suite at 6e958a1

- `pytest -q -p no:cacheprovider` (whole suite): `2707 passed, 1 warning, 6845 subtests passed in 356.56s (0:05:56)`,
  exit 0. PASS. (An earlier whole-suite run before the commit used `-q -q`, which hides the summary line; it is not
  counted.)
