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
