# Test log — aios-e2e-scenarios (2026-11-20)

Phase 6 of Ahmad's "Integration Completion and Certification": his ten end-to-end acceptance scenarios on fakes,
`tests/test_e2e_scenarios.py`, added by commit 39780ea5 (parent 5d13dd0e, origin/main then). Python:
/home/ahmad/Desktop/OS/.venv/bin/python (3.14.4). Every pytest and mypy ran under
`flock /home/ahmad/Desktop/OS/state/pytest.lock`, with HOME set to a temporary folder. The full record, per scenario,
is `state/backups/program/aios-2026-11-18-phase3/integration-cert/SCENARIOS.md` (outside the repository).

| When | Command | Result |
|---|---|---|
| draft, base 9096ede6 | `pytest -q -p no:cacheprovider tests/test_e2e_scenarios.py -x` | FAIL: 1 failed, 12 passed. Scenario 9's expected reply was mine and wrong (the product says step 2 "was running when it stopped and may have happened; check it first"); the expectation was corrected, no product change |
| draft, base 9096ede6 | same, whole file | PASS: 16 passed, 42 subtests |
| staged, base cba46f3a | `scripts/gate.py --targeted --base origin/main --message-file …` | FAIL `categories` only (the file was in no category of scripts/test_report.py; listed under integration); every other check PASS, targeted included |
| staged, origin/main 5d13dd0e (same tree as cba46f3a) | same gate | PASS but `revert` (origin/main had moved past HEAD); mypy, ruff, catalog, contracts, targeted and the rest PASS |
| after the fast-forward to 5d13dd0e | `scripts/gate.py --checks base,ruff,size,append_only,categories,secrets,commits,mic,revert,logs --base origin/main …` | PASS, exit 0 |
| at 39780ea5 | `pytest -q -p no:cacheprovider -rA tests/test_e2e_scenarios.py <47 mapped node ids>` | first attempt exit 4, no test ran: one node id of mine was wrong (`test_schedules.py::CreateTests`, really `ListAndCancelTests`) |
| **at 39780ea5** | same, the id fixed | **PASS: 90 passed (16 of the new file, 74 mapped existing tests), 65 subtests, 30.10 s**; guards in every scenario: 0 processes, 0 connections, 0 writes outside the sandbox, 0 capability runs outside their grant |
| microphone, speakers, real desktop, the person's Firefox, a real Stop button press, a real crash of the running Voice OS, a real cloud model | not run | MANUAL-PENDING (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md) |
