# Batch dictation-and-listening-coverage (feat/dictation-and-listening-coverage)

- Milestone: the requirements synthesis of 2026-11-22, batch 5 (`state/verification/finish-2026-11-21/requirements/
  BATCHES.md` §5): pin with tests the dictation and listening behaviour nothing protected, and add the spoken
  "bullet point". Base `integrate/finish-2026-11-22` = 250b2449.
- Commits: 29c60995 (1) the pins, both new test files, which pass on the unchanged code; (2) "bullet point" in
  `src/voice_os/text.py` with its test (failed first, test log). `stt.py` unchanged (decisions D1).
- Tests: `tests/test_listen_dictation_controls.py`, `tests/test_listening_pins.py`, category speech in
  `scripts/test_report.py`. Fakes, text, generated audio arrays and temporary folders only; no microphone or recording.
- Checklist (requirement id → test):
  - [x] REQ-W-1b → `test_listen_dictation_controls.py::WriteAliasTests::test_type_and_dictate_write_like_write`
  - [x] REQ-W-3b → `PunctuationTests::test_comma`
  - [x] SPEC-2.3.3 (bullet part) → `PunctuationTests::test_bullet_point` (failed first, then the `text.py` change)
  - [x] REQ-RS-2b → `FieldMoveTests::test_previous_field`; REQ-RS-4 → `::test_field_three_from_field_one`,
    `SheetTests::test_sheet_budget_uses_accessibility_first`; REQ-RS-3b → `SheetTests::test_previous_sheet_keys_follow_the_app`
  - [x] REQ-RS-6b → `ResumeTests::test_plain_resume_and_resume_sheet_budget`,
    `::test_resume_sheet_budget_after_a_restart_reads_the_tab_on_the_screen`
  - [x] REQ-RS-8 → `FieldMoveTests::test_accessibility_focus_comes_first_and_then_no_key_is_pressed`,
    `SheetTests::test_sheet_budget_uses_accessibility_first`, `::test_an_unseen_tab_is_said`
  - [x] M4.5 → `BridgeLossTests::test_a_quiet_bridge_mid_dictation_types_nothing_and_says_so` (see F1)
  - [x] SPEC-4.4.2 → `test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber`
  - [x] T14.20 → `MemoryGuardTests::test_stt_refuses_to_load_under_low_memory`
  - [x] NFR-003 → `PollingTests::test_not_ready_sleeps_and_errors_back_off`, `::test_the_orb_timer_runs_only_while_something_moves`
  - [x] F-3a → `ResumeScreenTests::test_resume_says_the_screen_changed_and_waits_for_approve`, `::test_the_same_screen_is_not_called_changed`
  - [x] REQ-P8-001.2 → `TaskIdTests::test_a_single_command_has_a_task_id_everywhere`
- Findings for Ahmad:
  - F1 (M4.5): a Bridge that goes quiet mid web-field dictation leaves dictation on (typing never needed the
    Bridge); only "send it" is refused, with the honest reason. The batch text expected dictation to end; whether it
    should is a behaviour choice in `dictation.py`/`ptt.py`, not made here (decisions D2).
  - F2: `stt.SPOKEN_MARKS` does not list "bullet point", so the free pass does not prefer a reading with it among
    equally likely ones; adding it needs the synthetic voice set (decisions D1).
  - F3: the `dictation_punctuation` setting (spoken/literal) of SPEC-2.3.3 is not done: the settings file is
    `report.py`'s.
  - Live: "bullet point" and the sheet controls are not heard live yet (MANUAL-PENDING; the sheet item of REQ-DONE-2
    is docs-and-release-hygiene's).
- Next: integration into `integrate/finish-2026-11-22`; the categories line of `scripts/test_report.py` may conflict
  mechanically with other batches' new files.
