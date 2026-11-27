# Test log — release-candidate — 2026-11-27

Branch `docs/release-candidate` from `integrate/finish-2026-11-22` = `520d5234`, worktree
`.claude/worktrees/m-release-docs`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root;
pytest under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/release-docs/` (main checkout; local, ignored state). This batch changes
documents only; it ran no whole suite.

| When | Command | Result |
|---|---|---|
| 2026-11-26 08:13–08:14 | pytest over the document tests at `1dccb53b` (part A, first pass; the command is not kept in the output file) | FAIL: 19 failed, 32 passed, 64 subtests passed in 2.99 s: the two failures of that base (`tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`), fixed by fix/integration-green before `520d5234` (`A-doc-tests-1.txt`) |
| 2026-11-26 18:43–18:46 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py tests/test_ws_models.py` at `520d5234` | PASS: 33 passed, 90 subtests passed in 1.56 s (`A-doc-tests-2.txt`) |
| 2026-11-26 18:45 | `closure_matrix.py --sha 520d5234fb4cbdc499c1f60d6b68af4d57154c07 --stages release-docs/round-state-A2.txt` | 918 rows, 775 in scope, 450 verified, 33 closed, 0 problems (`gen-A2.txt`) |
| 2026-11-26 19:14 | `scripts/gate.py --targeted --base 520d5234 --message-file msg-A2.txt` (for `a4f9f74d`) | PASS: exit 0, every check passed, 1 advisory (base has no recorded green run in the log) (`gate-A2.txt`) |
| 2026-11-27 10:19 | `release-docs/B_key_scan.py` (the gate's key pattern over every file tracked at `520d5234`) | 47 key-shaped matches: 46 in 16 test files, 1 in `docs/SECURITY_REVIEW.md` (`B-key-scan.txt`) |
| 2026-11-27 10:31 | the document tests (part B; the command is not kept in the output file) | PASS: 21 passed, 54 subtests passed in 0.93 s (`B-doc-tests-1.txt`) |
| 2026-11-27 10:46 | `scripts/gate.py --targeted --base 520d5234 --message-file msg-B1.txt` (for `cefc3c35`) | PASS: exit 0, 1 advisory (`gate-B1.txt`) |
| 2026-11-27 10:48 | the same with `msg-B2.txt` (for `dd3f8939`) | PASS: exit 0, 1 advisory (`gate-B2.txt`) |
| 2026-11-27 15:46 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py` (part C) | PASS: 21 passed, 54 subtests passed in 0.80 s (`C-doc-tests-1.txt`) |
| 2026-11-27 15:46–15:49 | `scripts/gate.py --targeted --base 520d5234 --message-file msg-C1.txt` (for `fb43cfc6`) | PASS: exit 0, 1 advisory (`gate-C1.txt`) |
| 2026-11-27 15:50 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py`, then `scripts/gate.py --targeted --base 520d5234 --message-file msg-C2.txt` (for `680c561a`, these records) | PASS: 21 passed, 54 subtests passed in 0.74 s (`C-doc-tests-2.txt`); gate exit 0, 1 advisory (`gate-C2.txt`) |
| each document, before its commit | `release-docs/check_release_doc.py docs/release/<document>` (cited tests exist, commits exist, links resolve, head lines, mic and secrets patterns) | 0 problems on each of the seven |

The figures the documents give for the candidate come from the coordinator's checkpoint run, not from this batch:
`state/verification/mission-2026-11-25/verify-520d5234/` (gate `--committed` exit 0; whole suite 3782 passed,
10153 subtests, 0 failed, 0 skipped, 963.58 s).

MANUAL-PENDING: every live test of `docs/release/RELEASE_CHECKLIST.md` §3 (microphone, speakers, desktop, browser
and Bridge, approvals, coding agents, Stop, restart, two-hour stability). Nothing here was run on the desktop, the
microphone, the speakers or Firefox.
