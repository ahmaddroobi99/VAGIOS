# Test log — completion-run-2 — 2026-11-27

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-27-completion-run.testlog.md` (an entry file is not changed once it is committed). Python:
/home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root, under
`flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/completion-run/`, `.../verify-<sha>/` and `.../certification/` (local,
ignored state).

| When | Command | Result |
|---|---|---|
| 2026-11-27 10:11 | `scripts/gate.py --integrator --targeted --base 66cb05fa --message-file …/completion-run/msg-r8.txt` (the changelog commit 820742e3) | PASS: exit 0, one advisory (the base had no recorded whole-suite run) (`completion-run/gate-r8.txt`) |
| 2026-11-27 10:12–10:30 | `verify_head.sh 820742e3`: `scripts/gate.py --committed --base 19b68814`, then `scripts/test_all.sh --ref 820742e3 --only ruff,mypy,catalog,suite,categories` (the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; 3802 passed, 3 warnings, 10157 subtests passed in 987.59 s; 0 failures, 0 errors, 0 skipped in the JUnit totals (`verify-820742e3/`) |
| 2026-11-27 10:27–10:31 | `scripts/test_all.sh --ref 820742e3 --only env,health,e2e,…` (stopped by the integrator after its third step: seven engineers needed the test lock) | env PASS; health PASS (`./voice-os check` of the candidate's code on this machine, exit 0; it only reads); e2e PASS: 21 passed, 55 subtests passed in 5.78 s (simulated: the scenarios run on fakes). The other steps did not run (`certification/820742e3-pre/`) |
| 2026-11-27 11:09 | `integrate.py feat/bridge-challenge` (merge `--no-ff`, then the script's three checks) | merged as b1741c3b; no conflict (`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` merged by git). The script's checks passed. |
| 2026-11-26 20:45 (the batch's own run, handed over; the time is that of its output file) | bridge-challenge's gate for its SPEC-8.6 commit 3e04996b: `scripts/gate.py --targeted --base 6a0f4532 …` | PASS: "OK: no violation of the checks that ran (1 advisory)" (`bridge-challenge/gate4.txt`; the row was missing from that batch's test log) |
| 2026-11-27 11:11 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py` (after the runbook and design-document edits) | PASS: 21 passed, 54 subtests passed in 0.79 s (`completion-run/w2c-docs-tests.txt`) |

The whole suite of the head after this commit is run next (`verify_head.sh`); its row goes into the next entry
file.

MANUAL-PENDING: none of the integrator's own.
