# Test log: docs-and-release-hygiene (2026-11-22)

Worktree `.claude/worktrees/req-docs-and-release-hygiene`, branch `feat/docs-and-release-hygiene`, base `250b2449`.
Every pytest run under `flock -w 3600 state/pytest.lock`, from the worktree root, with the main checkout's `.venv`.

## 2026-11-22 10:31 MST: tests/test_traceability_refs.py at the base (new file)

- `pytest tests/test_traceability_refs.py -q -p no:cacheprovider -rs` → **3 passed, 1 skipped** (0.07 s). Skipped:
  `CitedTestsTests::test_every_test_cited_by_a_verified_row_exists`, "docs/aios/requirements is not in this tree (it
  lands with docs/requirements-final)". PASS (as designed: decisions D1). Output kept in the batch's notes folder
  (`traceability_first_run.txt`).

## 2026-11-23 02:45 MST: the checker over the committed tables (outside pytest)

- A script in the session scratchpad imports `verified_rows`, `citations` and `missing` from the test module (worktree
  root on `sys.path`) and reads the eight tables of integrate/finish-2026-11-22 at `9f53bcfe`
  (`git archive 9f53bcfe docs/aios/requirements tests`): **1,363 citations in 450 VERIFIED rows, 0 missing** against
  the tests of `9f53bcfe`; the same against this branch's tests (`250b2449`). 17 VERIFIED rows cite no test (process
  and whole-suite rows). PASS.

## 2026-11-23 02:50 MST: tests/test_traceability_refs.py in the worktree (commit 1's content)

- `pytest tests/test_traceability_refs.py -q -p no:cacheprovider -rs` → **3 passed, 1 skipped** in 0.07 s (the table
  test skipped: no `docs/aios/requirements/` on this branch). 14 min 23 s of it was the wait for the lock. PASS.

## 2026-11-23 03:05 MST: tests/test_release_docs.py before the documents (test first, at the base)

- In a separate worktree at `250b2449` (`.claude/worktrees/req-docs-release-before`, detached, left in place) holding
  only the two new test files: `pytest tests/test_release_docs.py tests/test_traceability_refs.py -q -p
  no:cacheprovider -rs` → **23 failed, 7 passed, 1 skipped** in 0.51 s, exit 1. FAIL, as expected:
  `VersionTests` ('0.1.0' != '1.0.0'); `ChangelogTests` (no CHANGELOG.md); `ReadmeTests` (no Prerequisites or
  Supported desktop; "2 passed" is a test count in README; USER_GUIDE "1. Start" has no Supported desktop);
  `RunbookTests` (no `docs/runbooks/` page; 12 of the 23, subtests counted); `BridgeFrameTests` and `KnownLimitsTests`
  (KNOWN_LIMITS names `663e4fa`, not `250b2449`, and says nothing of iframes); `RiskRegisterTests` (no
  PHASE8_RISK_REGISTER.md); `ChecklistTests` (no HW-2.12); `CitationTests` (no CHANGELOG.md). Output kept in the
  notes folder (`release_docs_before-2026-11-23.txt`; the first agent's red run of 2026-11-22 10:33 MST,
  `release_docs_red-2026-11-22.txt`, failed the same way: 23 failed, 4 passed).

## 2026-11-23 03:22 MST: the same tests over the final documents

- In a second worktree at `250b2449` (`.claude/worktrees/req-docs-release-after`, left in place) holding the
  documents of this commit, the two new test files and `pyproject.toml` at 1.0.0, byte for byte what this commit adds:
  the same command → **20 passed, 1 skipped, 51 subtests passed** in 0.32 s, exit 0. PASS. (Lock wait: 24 min.)
- Before that, as a quick check outside pytest: `python -m unittest tests.test_release_docs` in a scratch copy of the
  tree with the documents → 17 tests OK.

## Fact checks of the documents (no test runner)

- `git log -1` over every commit the changelog names: each exists; each merge given a PR number or branch is on the
  first-parent line of `250b2449` with that number or branch in its subject; all 64 first-parent merges are named.
- `dpkg -S` for each tool `_check` looks up, `wmctrl`, `xprop`, `gi`, `pyatspi` and the GTK 3 typelib; `dpkg -s
  imagemagick firefox`; `python3 --version` (3.14.4); the venv's `pyvenv.cfg` and `direct_url.json`.
- Each requirement id KNOWN_LIMITS and the risk register name, looked up in the tables at `9f53bcfe`: each exists
  and is open (PARTIAL, MISSING, IMPLEMENTED_UNTESTED or MANUAL_PENDING). The quoted words of `_check`, `_bridge`,
  `stt.ensure_model`, `panel.py`, `ptt.py`, `llm.ModelChain`, `models.py`, `dictate.py`, `listen.run_voice` and
  `parse.py` read from the code at `250b2449`.

## 2026-11-23 02:49–03:38 MST: the gate for the traceability part alone (not committed)

- `scripts/gate.py --targeted --message-file msg1.txt` (output kept as `gate1-commit1.txt` in the notes folder) →
  **exit 1**, 2 violations, 34 advisories (the advisories: the base `19b6881` has no recorded green whole-suite run,
  and the entry files of the batches merged on `250b2449` are named for those batches, as every batch on this base
  sees). PASS: mypy, ruff, catalog, size, append_only, categories, secrets, commits, mic, revert, logs. FAIL:
  `contracts` ("the contract tests failed:" with no output at all from the run) and `targeted` (base `19b6881`, so the
  targeted set is every test reached by the four merges on `250b2449`: 25 failed, 2791 passed, 1 skipped, 8550
  subtests passed in 906 s; failures in `tests/test_m3.py::MisheardFollowTests` (2),
  `tests/test_ws_persistence.py::ForgetTests::test_forgotten_task_history_is_gone_from_the_raw_file`,
  `::DamagedStoreTests::test_a_truncated_task_store_is_set_aside_and_said_once` and
  `tests/test_ws_recovery.py::CrashPointTests` (7 crash points), and others its summary did not list). None of those
  files, nor any module they import, is changed by this batch (it changes no file under `src/`). FAIL, not committed.
- The failing files and the contract tests were then queued alone under the lock
  (`pytest tests/test_c1_contracts.py tests/test_c1_owners.py tests/test_c0_ratchets.py
  tests/test_m3.py::MisheardFollowTests tests/test_ws_persistence.py tests/test_ws_recovery.py::CrashPointTests -q -rf`).
  Cause of both failures (decisions D10): the contracts step waited out `flock -w 1800`; the targeted failures are
  launches `memwatch.launch_headroom` refuses on this machine's memory at the time (03:50 MST: `MemAvailable`
  1,098,716 kB, `SwapFree` 24.7 %). Not caused by this batch, which changes no file under `src/`.
- This commit was then gated twice from the same staged tree (D10): the brief's command, and the same with
  `--base 250b2449`. Their outputs and the alone run's are kept in the notes folder (`gate-default.txt`,
  `gate-base-250b2449.txt`, `alone-2026-11-23.txt`), and the batch's result names the run the commit stands on.
