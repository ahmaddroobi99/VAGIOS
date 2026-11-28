# Test log — honest-outcomes — 2026-11-28

Branch `fix/honest-outcomes` from `1f8a62e1`. Raw outputs are in
`state/verification/mission-2026-11-25/honest-outcomes/` of the main checkout. Every pytest run held
`state/pytest.lock`.

## A5 (decision H1)

- Before the change: `pytest -q tests/test_honest_outcomes.py` → 5 failed, 2 passed (`a5-fail.txt`): the three
  late or after-limit evidence strings classify FAILED; the runtime step whose notes write came after its limit
  reads FAILED; the orchestrator tried the timed-out step again and went on (`ran` was `['open git hub', 'open git
  hub', 'open its read me', 'open its read me']`). FAIL, as expected.
- After: `pytest -q tests/test_honest_outcomes.py tests/test_contracts.py tests/test_step_tokens.py
  tests/test_orchestrator.py tests/test_supervise.py tests/test_console_dashboard.py tests/test_console_live.py` →
  115 passed, 42 subtests passed (`a5-focused.txt`). PASS.
