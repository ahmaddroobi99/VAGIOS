# Test log, batch acceptance-procedures (2026-11-28)

## N-voice-1 (MIC-07)

- `env PYTHONPATH=src:. python state/verification/mission-2026-11-25/acceptance-procedures/spike/red_at_base.py <base copies> Mic07Tests`
  (the new tests against the three files as they are at 168128af): FAIL, 3 failures (no quoted phrase in the guide's
  MIC-07; neither document has the steps). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py`: 19 passed, 59 subtests passed. PASS.
- Live MIC-07 / HW-2.1 at the desktop: MANUAL-PENDING (the six numbered steps in docs/PHASE7_MICROPHONE_ACCEPTANCE.md).
