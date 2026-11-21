# Test log: the late-step refusal test's margins (2026-11-20)

| What | Command | Result |
|---|---|---|
| The widened test, repeated with `tests/test_authgate.py` (the heavy module) collected | `pytest tests/test_authgate.py tests/test_step_tokens.py::…expires`, 5 times, under the lock | PASS 5 of 5 (125 passed each) |
| An injected pause before the second ask (a plugin wrapping `Runtime.execute` for task "t2") | pauses of 0, 1.0 and 1.8 s | PASS all three |
| Mutant A: the refusal ends at the step's limit (`started + timeout_s`) | the test, on an export with the mutant | FAIL, as it should |
| Mutant B: the refusal never ends (`math.inf` for every tier) | the test, on an export with the mutant | FAIL, as it should |
| The whole suite at main `5d13dd0e`, the base of this branch, on a clean export | `pytest -q -p no:cacheprovider` | 3531 passed, 0 failed (run before this change; recorded in the AIOS evidence folder) |
