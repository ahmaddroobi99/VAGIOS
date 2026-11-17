# Test log: Phase C, I-1 cloud disclosure, the fix (branch fix/i1-cloud-disclosure-fix, 2026-11-16)

Per-batch entry file. It continues `docs/log.d/2026-11-16-i1-cloud-disclosure.testlog.md`, which PR #61 merged at
`7c6fbba`. The fix's runs below are moved here word for word, with the same setup: the lock, the worktree
`.claude/worktrees/i1-cloud-disclosure`, its `src` first, `TMPDIR` in the session scratchpad.

## 2026-11-16 (evening) — the fix (`684bb37`)

- `ruff check src tests scripts`: all checks passed. `mypy --strict src`: no issues found in 131 source files (the
  new `voice_os.cloudsend`). PASS.
- `pytest --runxfail tests/test_cloud_disclosure.py` on the code before the markers came off: 19 passed. With the 16
  markers removed, the file (24 tests, with the 5 new pins): 24 passed, 18 subtests passed. PASS.
- The suites around the six, after the fix:
  - first: 4 tests failed, the ones the write-up §6 named (`test_choose` ×2, `test_folderpick` ×1, the C0.x pin);
  - each was updated to approve first or to the four new names (D7);
  - then: 263 passed, 810 subtests (with `test_approvals`, `test_capability_contract`, `test_remember`,
    `test_codehelp`, `test_routes`, `test_handsfree`, `test_cloud_route`). PASS.
- The first gate run with `--targeted` failed on `test_capability_contract`: a pack capability in the registry must be
  the pack's own object, and the registry had replaced five. The binder moved to `voice_os.cloudsend`, which the packs
  declare themselves. Then `scripts/gate.py --targeted`: every check passed (base `f9d8455` certified). PASS.
- Whole suite at `684bb37`, under the lock, `models` linked, with `--junitxml`: **2768 passed, 0 failed**, 0 skipped,
  7018 subtests passed in 379.00 s; 129 test files; exit 0; the `TMPDIR` held 0 entries after it. PASS. Output:
  `state/backups/program/phase-c/i1-684bb37.txt`, `i1-684bb37.xml`.
  - 2747 + the 16 former expected failures + 5 new pins = 2768.
  - The run started on a clean checkout of `684bb37`. Its closing line says "dirty=1": this batch's decisions entry
    was edited while it ran (documents only).

## 2026-11-16 (night) — the review of the fix, and the corrections

- The review ran, from scratch copies:
  - the whole suite at `684bb37`: 2768 passed, 7018 subtests;
  - mypy and ruff, both passed;
  - a mutation harness over 32 related test files: baseline 808 passed;
  - M0, the source before the fix with the fix's tests: 43 failed.

  Of the other mutations, M1–M4, M7, M9, M12, M14 and M15 were caught; M5, M6, M8, M10, M13, M21 and M23 were not.
  Its probes: schedules ask at each fire; a research goal asks before each summary; a dry run says "I would send …"
  and sends nothing; the direct phrases go from 415 to 406. PASS, with findings (decisions entry).
- After the corrections:
  - `tests/test_cloud_disclosure.py`: 38 passed, 24 subtests (counted after this commit; the log first said 25);
  - ruff passed; `mypy --strict src`: no issues in 131 files;
  - the suites around the six (`test_cloud_disclosure test_capability_contract test_choose test_folderpick
    test_c0_ratchets test_approvals test_remember test_codehelp test_routes test_handsfree test_cloud_route
    test_schedules test_phase7_flow test_autonomy`): 387 passed, 975 subtests;
  - `scripts/gate.py --targeted`: every check passed.

  PASS.
- Mutations of the fix, each in a scratch copy of this worktree, against `tests/test_cloud_disclosure.py` (scratch
  script, outside the repository). Each mutation and the tests that fail:
  - M1, `_bound_list` always True: 3.
  - M4, `spec_for` skips the six: 3.
  - M5, `summarize_it` drops its arguments: 1.
  - M6, the page check before the route: 1.
  - M8, choices keep the chain without a route: 3.
  - M10, the folder pick drops `_bound_list`: 1.
  - M13, the schedule refusal says "its files": 1.
  - M21, `open_best` passes `route` but not `sends`: 1.
  - W1, `_bound_list` failing open: 1.
  - E1, no theme kind: 1 subtest.

  Every mutation caught. PASS.
- Whole suite at `4a2ea09` (code of `a41520d`), a clean checkout, under the lock, `models` linked, with `--junitxml`:
  **2782 passed, 0 failed**, 0 skipped, 7024 subtests passed in 397.49 s; exit 0; the `TMPDIR` held 0 entries after
  it. PASS. Output: `state/backups/program/phase-c/i1-4a2ea09.txt`, `i1-4a2ea09.xml`. That is 2768 plus the 14 tests
  added after the review.

## 2026-11-16 (night) — the re-check, and its two test fixes

- The re-check ran, from scratch copies:
  - the whole suite at `4a2ea09`: 2782 passed, 7024 subtests;
  - mypy and ruff, both passed;
  - its probes;
  - mutations against `tests/test_cloud_disclosure.py`: every one was caught (M1–M10, M12–M15, M21, M23, W1r, W3r,
    E1r/b/c/d, N4r) except W4r, the refusal of an unknown `sends` removed.

  PASS, with findings (decisions entry).
- **Correction to this log:** "38 passed" above counted the 3 tests of `test_phase7_flow.ResearchFlowTests`, collected
  a second time through an import, and the whole suite at `4a2ea09` ran them twice.
- After the fixes (`tests.test_phase7_flow` imported as a module; a test of the refusal of an unknown `sends`):
  - `tests/test_cloud_disclosure.py`: 36 passed, 27 subtests;
  - W4r in a scratch copy: 3 subtests of the new test fail. PASS.
- `scripts/gate.py --targeted` on these fixes: every check passed. PASS.

## 2026-11-16 (night) — whole suite at the final code (`844fd50`)

- Whole suite at `844fd50`, a clean checkout, under the lock, `models` linked: **2780 passed, 0 failed**, 0 skipped,
  7027 subtests passed in 403.74 s; exit 0; the `TMPDIR` held 0 entries after it. PASS. Output:
  `state/backups/program/phase-c/i1-844fd50.txt`, `i1-844fd50.xml`. That is 2782, less the 3 tests run twice, plus the
  new test of an unknown `sends`. The commit after it changes documents only.
- `scripts/gate.py` on the moved entries, against `main` (base `7c6fbba`, certified by the run at `090ec5c`): every check passed, no advisory. PASS.
