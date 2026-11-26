# Test log — integration-green — 2026-11-26

Branch `fix/integration-green` from `integrate/finish-2026-11-22` = 1dccb53b, worktree
`.claude/worktrees/m-integration-green`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root,
under `flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/verify-1dccb53b/` and `.../integration-green/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 07:48–08:09 | `scripts/test_all.sh --ref 1dccb53b --only ruff,mypy,catalog,suite,categories` (the whole suite on a clean export of the base) | FAIL: 19 failed, 3781 passed, 10127 subtests passed in 1166.71 s. Two tests: `tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent` (18 subtests, `Unauthorised: ... cloud_send without a live grant`) and `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook` (`6 != 5`). ruff, mypy (185 files) and the catalogue check passed. |
| 08:16 | `pytest -q -p no:cacheprovider tests/test_ws_models.py tests/test_release_docs.py tests/test_traceability_refs.py tests/test_host_tier.py` (after the two fixes) | PASS: 44 passed, 97 subtests passed in 2.47 s (`green.txt`) |

MANUAL-PENDING: the "Confirm" step of `docs/runbooks/host-not-read.md` (not run by hiding `/proc`).
