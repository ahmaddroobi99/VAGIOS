# Test log: Phase C, I-1 cloud disclosure (branch fix/i1-cloud-disclosure, 2026-11-16)

All pytest runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock` with `/home/ahmad/Desktop/OS/.venv/bin/python`,
from the worktree `.claude/worktrees/i1-cloud-disclosure`, `PYTHONPATH` its `src` (checked: `voice_os` resolved to
the worktree's `src/voice_os/__init__.py`), `TMPDIR` a folder in the session scratchpad on the `/tmp` tmpfs, outside
the repository; it held 0 entries after each run. Base `f9d8455`, whose `src/` and `tests/` are `main`'s (`8fbc3bb`).

## 2026-11-16 — probe and the new tests, before the fix (no production code changed)

- Probe, read only (`python -I`, a guard against processes, sockets, threads and writes outside its scratch folder:
  0 hits). Over `parse.command_phrases()`: 759 fixed phrases, 415 act without the name (`handsfree.direct`). The six
  capabilities: `choose_option` tier 0 (4 of its 5 fixed phrases direct), `open_best` tier 1 (2 of 2), `find_folder`
  tier 0 (2 of 2), `open_folder_for` tier 1 (1 of 1), `summarize_page` tier 0 (0 of 1), `summarize_it` tier 0 (0 of
  1). None has a route binder or `tier_of`; `summarize_it` has a binder (its page check). PASS (facts of the
  write-up §1).
- `pytest -q tests/test_cloud_disclosure.py`: 3 passed, 13 xfailed. PASS.
- `pytest -q --runxfail tests/test_cloud_disclosure.py` (the marked tests as ordinary ones): 13 failed, 3 passed. Each
  failure is an `AssertionError` that shows the send, for example "no question first; said 'Install notes. It
  explains how to install the program.'; the cloud model got 1 request(s): 'Page title: Install notes\n<page_text>…'",
  and, for the hands-free test, "admitted 'which one is about robots'; … the cloud model got 1 request(s): 'What the
  person likes, in their own words: robots\n<options>\n1. PID control explained simply …". The gap reproduced
  (expected FAIL before the fix).
- The suites around the six capabilities (`test_cloud_disclosure test_cloud_route test_choose test_folderpick
  test_codehelp test_routes test_handsfree test_remember test_autonomy test_c0_ratchets test_size_budget`): 270
  passed, 13 xfailed, 369 subtests passed in 39.25 s. PASS.
- `ruff check tests/test_cloud_disclosure.py scripts/test_report.py`: all checks passed. PASS.
- `scripts/gate.py --base f9d8455 --targeted` on the staged batch: every check passed (base, mypy, ruff, catalog,
  size, append_only, categories, secrets, commits, mic, revert, logs, targeted), no advisory. Against the default base
  `8fbc3bb` the same run is OK with advisories only: #59's own batch files count as this branch's until #59 merges.
  PASS.

## 2026-11-16 — whole suite at `99b8bcb` (the write-up and the failing tests; no production code)

- Whole suite at `99b8bcb`, a clean checkout of it, with `--junitxml`: **2746 passed, 0 failed**, 1 skipped, 13
  xfailed, 7000 subtests passed in 385.33 s; 129 test files; exit 0; the `TMPDIR` held 0 entries after it. PASS.
  Output: `state/backups/program/phase-c/i1-99b8bcb.txt`, `i1-99b8bcb.xml`.
  - The 13 xfailed are this batch's expected failures (the gap of I-1, before the fix).
  - The one skip is `VocabularyTests::test_every_grammar_word_is_in_the_small_models_vocabulary` in
    `tests/test_voice_regression.py`
    ("the small command model is not present"): this new worktree had no `models/`. The worktree of the Stage 0 run had
    `models` linked to the main checkout's (git-ignored). With the same link here, `tests/test_voice_regression.py`:
    10 passed, 0 skipped. So against Stage 0 (2744 passed at `8fbc3bb`): the 3 new tests that pin what must not
    change are added, nothing else differs.
  - The one warning is GLib's `PyGIDeprecationWarning` for `unix_signal_add_full`, from the system's `gi` package,
    as in the Stage 0 run.

## 2026-11-16 — the independent review's runs, and the tests after its corrections

- The review ran, read only, and reported:
  - the new file: 3 passed, 13 xfailed; with `--runxfail`, 13 failed and 3 passed, every failure an assertion showing
    the send;
  - a guarded probe: 759 / 415 / 9;
  - an in-memory simulation of the proposed shape: 406 direct phrases, four more C0.x ratchet names, the `validate`
    results;
  - scratch tests for E1, W1 (a cloud check stand-in got a page's key sentences while `cloud_page_text` was off), the
    tab binding and the marker;
  - the 11 suites: 270 passed, 13 xfailed;
  - ruff passed.

  It did not run the gate, mypy or the whole suite. PASS (its findings are in the decisions entry).
- Probe, read only, guarded (0 hits): `registry.validate` on the six with a bound route.
  - Today: "unexpected argument route" for all six.
  - With `route` as a bound argument: the four packs give "invalid argument values: route, want", `summarize_it`
    "invalid argument values: route"; `summarize_page` gives None.
  - With a second bound argument: `summarize_page` gives "bad argument".

  PASS (the facts of the write-up §5).
- Marker semantics, a scratch file outside the repository (`Gap` as `failureException`,
  `xfail(strict=True, raises=Gap)`):
  - a failed check of the test is xfailed;
  - a bare `assert` in the code under test, a `TypeError`, a marked test that passes and an unmarked failure each
    fail: 4 failed, 1 xfailed.

  PASS.
- `pytest -q tests/test_cloud_disclosure.py` after the corrections: 3 passed, 16 xfailed. With `--runxfail`: 16 failed,
  3 passed, every failure a `test_cloud_disclosure.Gap` that shows the send. For example, "summarize it": "said
  'Kalman filter - Wikipedia. It explains how to install the program.'; the cloud model got 1 request(s): 'Page title:
  Kalman filter - Wikipedia…'". For "choose for me": "said 'I would pick number 2, Kalman filter for beginners | Blog.
  …'; the cloud model got 1 request(s)". The gap reproduced (expected FAIL before the fix).
- The suites around the six capabilities, as before: 270 passed, 16 xfailed, 369 subtests passed in 37.17 s; `ruff
  check tests/test_cloud_disclosure.py`: all checks passed. PASS.
- `scripts/gate.py --base f9d8455 --targeted` on the staged corrections: every check passed, no advisory. PASS.

## 2026-11-16 — whole suite at `090ec5c` (the corrected write-up and tests; no production code)

- Whole suite at `090ec5c`, a clean checkout of it with `models` linked as in the Stage 0 worktree, with
  `--junitxml`: **2747 passed, 0 failed**, 0 skipped, 16 xfailed, 7000 subtests passed in 383.51 s; 129 test files;
  exit 0; the `TMPDIR` held 0 entries after it. PASS. Output: `state/backups/program/phase-c/i1-090ec5c.txt`,
  `i1-090ec5c.xml`.
  - Against Stage 0 (2744 passed at `8fbc3bb`), the difference is this batch's 3 tests that pin what must not change,
    plus its 16 expected failures. The one warning is the system `gi` package's, as in Stage 0.
- `python -m unittest tests.test_cloud_disclosure` under the lock (TMPDIR a scratch folder, removed after; without
  the suite's conftest the tests left 19 temp folders there): Ran 19 tests, FAILED (failures=16). The markers are
  pytest's, as the file's docstring says. PASS (the docstring's claim).
- Re-check of the corrections by the reviewer (read only), as it reported:
  - the new file: 3 passed, 16 xfailed; with `--runxfail`, 16 failed (all `Gap`), 3 passed;
  - the validate probe as above;
  - scratch tests for E1 (today's code sends the "Bank statement" page, so the test catches a fix that does not bind
    the tab) and for the marker: 7 failed, 4 xfailed, 1 error, as designed;
  - collect-only: 19 tests;
  - the 11 suites: 270 passed, 16 xfailed, 369 subtests;
  - ruff passed.

  PASS.
- `scripts/gate.py --base f9d8455` on the staged documents-only corrections: every check that ran passed, no advisory
  (targeted not run: no code or test changes). PASS.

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
