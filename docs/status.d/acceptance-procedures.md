# Batch acceptance-procedures (docs/acceptance-procedures)

- Milestone: W5-J of the 2026-11-25 completion run (plan/WAVES.md), from `integrate/finish-2026-11-22` 168128af.
  Documents, the guide script and tests only; no product code. Not pushed, not merged.
- Checklist (requirement or defect -> test):
  - [x] N-voice-1 (MIC-07, HW-2.1, guide) -> `tests/test_acceptance_procedures.py::Mic07Tests` (both tests)
  - [ ] N-voice-2 (MIC-10, HW-2.3, guide)
  - [ ] D6 rest (checklist and changelog control names)
  - [ ] N-controllers-1 (KNOWN_LIMITS and checklist on the Bridge)
  - [ ] N-controllers-3 (the ROS 2 documentation phrase)
  - [ ] docs-first-run-r1-C2 (README step 8)
- Live checks: every MIC step stays MANUAL-PENDING; nothing here was run at the desktop.
- Resources: no new process, thread or dependency.
- Next: N-voice-2.
