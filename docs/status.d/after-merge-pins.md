# Batch after-merge-pins (test/after-merge-pins)

- Milestone: W5-K of the 2026-11-25 completion run (plan/WAVES.md), from `integrate/finish-2026-11-22` 1f8a62e1.
  Tests, test tooling and one fail-closed line in `src/voice_os/taskexport.py`. Not pushed, not merged.
- Checklist (requirement or defect -> test):
  - [x] N-security-1 (gates/security, a model-written forget or discard runs unasked) -> already met at BASE (W2-A + W5-S);
    pinned by `tests/test_after_merge_pins.py::ForgetTests::test_a_model_written_forget_waits_on_every_path`
    (36 subtests: 6 phrases x first plan / decide / replan x with and without page text)
  - [x] Settings lines (spend_cap vs effect_guard, W2-0a + W2-F) -> already met at BASE; pinned by
    `tests/test_after_merge_pins.py::SettingsTests::test_a_bad_spend_cap_line_does_not_weaken_the_effect_guard` and
    `::test_a_bad_effect_guard_line_does_not_lift_a_spend_cap` (70 subtests)
  - [x] The integrator's two changes of the coverage ratchet (35652896 UNSTABLE, 3211106d T6_SUITES) -> reviewed
    (D3: neither lets a capability lose its test or run without a grant); the older hole that the lists could grow is
    pinned by `tests/test_after_merge_pins.py::RatchetListTests` (2 tests); root cause of the six deferred
  - [x] A4 rest (C2 of first-run review r1: acceptance_auto's W1 help answer, a refused step) ->
    `tests/test_first_run.py::AcceptanceAutoTests::test_the_first_workflow_needs_the_help_answer_itself`,
    `::test_a_refused_step_fails_the_script`, `::test_the_real_dry_run_names_a_refused_step`
  - [ ] R1 of task-history review r2 (unregistered capability's words exported)
- Live checks: none; nothing here runs at the desktop.
- Resources: no new process, thread or dependency.
- Next: R1 of task-history (its own commit: `src/voice_os/taskexport.py` `_private` fails closed for an
  unregistered capability; test in `tests/test_task_history.py`).
