# Test log, batch acceptance-procedures (2026-11-28)

## N-voice-1 (MIC-07)

- `env PYTHONPATH=src:. python state/verification/mission-2026-11-25/acceptance-procedures/spike/red_at_base.py <base copies> Mic07Tests`
  (the new tests against the three files as they are at 168128af): FAIL, 3 failures (no quoted phrase in the guide's
  MIC-07; neither document has the steps). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py`: 19 passed, 59 subtests passed. PASS.
- Live MIC-07 / HW-2.1 at the desktop: MANUAL-PENDING (the six numbered steps in docs/PHASE7_MICROPHONE_ACCEPTANCE.md).

## N-voice-2 (MIC-10)

- `python -m pytest -q tests/test_acceptance_procedures.py -k Mic10` with the documents as at 94759d6d: FAIL, 2 failed
  (no quoted phrase in the guide's MIC-10; its title says the microphone is turned off). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py`: 21 passed, 61 subtests passed. PASS.
- Live MIC-10 / HW-2.3 at the desktop: MANUAL-PENDING (the four numbered steps in docs/PHASE7_MICROPHONE_ACCEPTANCE.md).

## D6 rest (control names)

- `python -m pytest -q tests/test_acceptance_procedures.py -k ControlName` with the documents as at d1cdfdfe: FAIL
  ("Quit Voice OS" in both files; no menu entry name). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py`: 22 passed, 63 subtests passed. PASS.

## N-controllers-1 (the Bridge)

- `python -m pytest -q tests/test_acceptance_procedures.py -k BridgeLimit` with the documents as at 910e6d2c: FAIL
  (KNOWN_LIMITS still says "there is no challenge"). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py tests/test_faults.py`: 30 passed,
  63 subtests passed. PASS.
- Live HW-1.1a (the challenge with the real add-on) and HW-1.4: MANUAL-PENDING.

## N-controllers-3 (the ROS 2 documentation phrase)

- `python -m pytest -q tests/test_acceptance_procedures.py -k WorkflowTests` with the guides as at 926c6f5d: 2 failed
  (README.md and USER_GUIDE.md do not give the phrase), 2 passed (the phrases plan search_web_site and open_site on
  ros_docs, tier 1). Expected red for the documents only.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py tests/test_m6.py tests/test_e2e_scenarios.py`:
  63 passed, 122 subtests passed (notes ros-green.txt). PASS.
- Live: say `Layla, search the ros docs for launch files`, see a DuckDuckGo search limited to docs.ros.org in a
  focused Firefox tab; say `Layla, open ros docs`, see docs.ros.org. MANUAL-PENDING.

## docs-first-run-r1-C2 (README step 8)

- `python -m pytest -q tests/test_acceptance_procedures.py -k FirstRunTests` with README as at 358b142b: 1 failed
  ("the list of phrases" in step 8). Expected red.
- `python -m pytest -q tests/test_acceptance_procedures.py tests/test_release_docs.py tests/test_m6.py tests/test_layla.py`:
  68 passed, 111 subtests passed (notes firstrun-green.txt). PASS.
- Live: say `what can I say` after the first start and compare with step 8. MANUAL-PENDING.
