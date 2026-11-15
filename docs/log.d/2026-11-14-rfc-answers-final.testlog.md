# Test log: the RFC answers Ahmad confirmed (branch docs/rfc-answers-final, 2026-11-14)

## 2026-11-14 19:43–19:50 MST — whole suite on the tree of main `c9aed30` (after #52 was merged)

- `c9aed30` (#52 merged on `70c5423`) has tree `1e47800`, the tree of #52's head `8e9bf3a`, which was run in full in
  `.claude/worktrees/test-temp` under the lock with a fresh `TMPDIR` on the `/tmp` tmpfs outside the repository:
  **2737 passed, 0 failed**, 6941 subtests passed in 397.99 s (2,732 plus the 5 of `tests/test_session_temp.py`); the
  `TMPDIR` held 0 entries after the run. `ruff`, `mypy --strict src` clean; `scripts/gate.py --committed` OK
  (1 advisory). PASS. Same tree, so this is the run at `c9aed30`. Output:
  `state/backups/program/phase-c/fullrun-8e9bf3a.txt`, `verify-8e9bf3a.txt`.

## 2026-11-14 19:34–19:41 MST — whole suite at main `70c5423` (Ahmad merged #54, #53 and #46)

- Worktree `.claude/worktrees/verify-52-54` at `70c5423` (tree `196f5c5`), `TMPDIR` a fresh folder on the `/tmp`
  tmpfs outside the repository, under the lock. `ruff check src tests scripts` clean; `mypy --strict src` no issues
  in 130 source files; `scripts/capability_catalog.py --check` up to date; `scripts/gate.py` OK (1 advisory: no
  recorded green whole-suite run at `70c5423`; #54 was merged before #53, so the run recorded at `d57e031` covers it
  no longer: this entry is that run).
- Whole suite at `70c5423`: **2732 passed, 0 failed**, 6941 subtests passed in 382.78 s (2,715 plus the 17 of
  `tests/test_c0_ratchets.py`); 1 warning (PyGIDeprecationWarning). No file under `src/` differs from `d57e031`. PASS.
  Output: `state/backups/program/phase-c/fullrun-main-70c5423.txt`, `main-70c5423.xml`, `verify-main-70c5423.txt`.

## 2026-11-14 — documentation only

- `grep -c "pending Ahmad's confirmation" docs/gios/rfcs/DECISIONS_NEEDED.md`: 0 (was 5). Summary rows "Confirmed
  (Ahmad, 2026-11-14)": 4; rows "Open": 12, as before. PASS.
- No file outside `docs/` changes, so the whole suite of `main` (`70c5423`) applies unchanged; `scripts/gate.py
  --committed` is the check for this branch (below, in the status file once run).
