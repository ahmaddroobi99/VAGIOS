# Test log — task-history — 2026-11-27

Branch `feat/task-history-controls`, base 820742e3. Raw outputs in
`state/verification/mission-2026-11-25/task-history/`. Every run under `flock` on `state/pytest.lock`.

| # | Command | Result | Verdict |
|---|---|---|---|
| 1 | `pytest -q tests/test_task_history.py` with the pack not registered (red2.txt) | 2 failed: "I did not catch that." | FAIL (expected, test first) |
| 2 | `pytest -q tests/test_task_history.py tests/test_packs.py tests/test_c1_contracts.py tests/test_c1_owners.py tests/test_longtask.py tests/test_lifecycle_states.py tests/test_voice_regression.py tests/test_capability_contract.py tests/test_effect_guard.py` (green1.txt) | 145 passed, 2 failed: the direct-phrase pin (five new phrases) and the capability count (161) | FAIL -> pins updated in the same commit |
| 3 | `scripts/gate.py --targeted` (gate1.txt) | 182 passed, 1 failed: test_consent_fixes ReplyKindsTests (export_task_history not named in consent.REPLY_KINDS) | FAIL -> one line in consent.py, coordinator's yes |
| 4 | `scripts/gate.py --targeted` with the consent.py line (gate2.txt) | every check PASS, targeted pytest PASS (its count is not printed; gate1 ran 183 tests of the same files); 7 advisories on the records' names (named for the batch "task-history" as the brief says) | PASS -> commit c3e0d732 |
| 5 | `pytest -q tests/test_task_history.py` with the review r1 tests, before the fix (fix-r1-red.txt) | 5 failed (SecretTests, StopTests, SpecLessRowTests, both WriteFailureTests), 6 passed (ModeTests' 4 pins, the 2 earlier tests) | FAIL (expected, test first) |
| 6 | `pytest -q tests/test_task_history.py tests/test_packs.py tests/test_makefiles.py tests/test_consent_fixes.py` after the fix (fix-r1-green.txt) | 82 passed, 350 subtests passed | PASS |
| 7 | `scripts/gate.py --targeted` before f2657948 (gate4.txt) | every check PASS, targeted pytest PASS; 7 advisories (the base has no recorded whole-suite run; the records named "task-history" as the brief says) | PASS -> commit f2657948 |
