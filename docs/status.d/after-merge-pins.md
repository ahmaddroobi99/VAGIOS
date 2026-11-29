# Batch after-merge-pins (test/after-merge-pins)

- Milestone: W5-K of the 2026-11-25 completion run (plan/WAVES.md), from `integrate/finish-2026-11-22` 1f8a62e1.
  Tests, test tooling and one fail-closed line in `src/voice_os/taskexport.py`. Not pushed, not merged.
- Checklist (requirement or defect -> test):
  - [x] N-security-1 (gates/security, a model-written forget or discard runs unasked) -> already met at BASE (W2-A + W5-S);
    pinned by `tests/test_after_merge_pins.py::ForgetTests::test_a_model_written_forget_waits_on_every_path`
    (36 subtests: 6 phrases x first plan / decide / replan x with and without page text)
  - [ ] R1 of task-history review r2 (unregistered capability's words exported)
  - [ ] Settings lines (spend_cap vs effect_guard)
  - [ ] The integrator's two changes of the coverage ratchet (review)
  - [ ] A4 rest (acceptance_auto: help answer, refused step)
- Live checks: none; nothing here runs at the desktop.
- Resources: no new process, thread or dependency.
- Next: R1 of task-history.
