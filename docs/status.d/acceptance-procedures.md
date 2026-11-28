# Batch acceptance-procedures (docs/acceptance-procedures)

- Milestone: W5-J of the 2026-11-25 completion run (plan/WAVES.md), from `integrate/finish-2026-11-22` 168128af.
  Documents, the guide script and tests only; no product code. Not pushed, not merged.
- Checklist (requirement or defect -> test):
  - [x] N-voice-1 (MIC-07, HW-2.1, guide) -> `tests/test_acceptance_procedures.py::Mic07Tests` (both tests)
  - [x] N-voice-2 (MIC-10, HW-2.3, guide) -> `tests/test_acceptance_procedures.py::Mic10Tests` (both tests)
  - [x] D6 rest (checklist and changelog control names) -> `tests/test_acceptance_procedures.py::ControlNameTests`
  - [x] N-controllers-1 (KNOWN_LIMITS and checklist on the Bridge) -> `tests/test_acceptance_procedures.py::BridgeLimitTests`
  - [x] N-controllers-3 (the ROS 2 documentation phrase in README and USER_GUIDE) -> `tests/test_acceptance_procedures.py::WorkflowTests` (both tests)
  - [ ] docs-first-run-r1-C2 (README step 8)
- Live checks: every MIC step stays MANUAL-PENDING; nothing here was run at the desktop.
- Resources: no new process, thread or dependency.
- Finding (not this batch's sentences): `README.md:300`, `docs/USER_GUIDE.md:355` and the intro line in
  `src/voice_os/panel.py:170` still say Pause turns the microphone off; in hands-free it stays on (decisions D2).
- Next: docs-first-run-r1-C2.
