# Batch task-history (feat/task-history-controls)

- Milestone: the completion run's section W2-G (`state/verification/mission-2026-11-25/plan/WAVES.md`): task
  history controls. Base 820742e3 (integrate/finish-2026-11-22, 2026-11-27).
- Checklist (requirement -> test):
  - [x] detailed-b MEM-006 (a) export -> tests/test_task_history.py::ExportTests::test_export_writes_a_private_file_without_withheld_words, ::test_an_empty_history_writes_nothing
  - [x] review r1 (export): S1 redaction -> tests/test_task_history.py::SecretTests; S2 Stop -> ::StopTests; C1
    spec-less steps withheld -> ::SpecLessRowTests; C2 failed-write reply -> ::WriteFailureTests; C4 pins -> ::ModeTests;
    C3 (hands-free) deferred: Ahmad's decision, handsfree.py is W2-E's file
  - [deferred] detailed-b MEM-006 (b), next-steps F-5 retention setting
  - [deferred] detailed-b MEM-006 (c) audit rotation
  - [deferred] p7-p8 REQ-P8-004.2 locked store
  - [deferred] detailed-b MEM-001 (a) scripts' private writers
  - Items 2-5 deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10).
    Drafts of item 2 in the notes folder (taskstore.item2.py, test_task_history.item2.py), not run.
- Notes and checkpoints: `state/verification/mission-2026-11-25/task-history/`.
- Blockers: none. Not pushed, not merged.
