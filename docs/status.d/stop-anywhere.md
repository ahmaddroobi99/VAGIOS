# Batch stop-anywhere (feat/stop-anywhere)

- Milestone: W2-D of the 2026-11-25 completion run (detailed-b SEC-007, UI-004; the coordinator's items of 2026-11-28),
  from `integrate/finish-2026-11-22` 1f8a62e1. Not pushed, not merged.
- Checklist (requirement → test):
  - [x] Stop on a full disk (re-check of W2-0a, 2026-11-28): Stop signals every running job's group before its record
    is saved and goes on past a failed save → `tests/test_agentjobs.py::CancelTests::
    test_stop_on_a_full_disk_ends_every_running_job`
  - [x] detailed-b SEC-007 `voice-os stop` → `tests/test_stop_anywhere.py::StopCommandTests` (four tests); live check
    HW-4.11 MANUAL-PENDING
  - [x] detailed-b UI-004 Stop and Reject on the orb (no Approve) → `tests/test_orb.py::WindowTests::
    test_a_real_click_on_stop_reaches_it_while_voice_os_works`, `::test_reject_shows_only_while_a_question_waits`,
    `PaintTests::test_the_control_is_drawn_where_it_takes_clicks`, `tests/test_stop_anywhere.py::OrbControlTests`;
    live check HW-4.12 MANUAL-PENDING
  - [x] S3 a spoken stop is heard while a command runs in hands-free mode (decision S4) →
    `tests/test_stop_anywhere.py::SpokenStopTests` (five tests); live check HW-4.13 MANUAL-PENDING
  - [x] F4 of the review of mic-lost: the lamp after Stop and Pause with a lost microphone (decision S5) →
    `tests/test_stop_anywhere.py::LostMicrophoneLampTests` (one test per control)
  - [x] SEC-3 remainder: the start log says the effect guard's mode (decision S6) →
    `tests/test_stop_anywhere.py::EffectGuardStartLineTests::test_a_panel_started_with_each_mode_logs_it_once`
  - [x] Review r1 S1: from the moment the person approved, the orb's box is Stop, never a dead Reject (decision S7) →
    `tests/test_stop_anywhere.py::OrbControlTests::test_while_an_approved_form_fill_runs_the_orb_offers_stop_not_reject`,
    `::test_while_an_approved_file_save_is_written_the_orb_offers_stop_not_reject`
  - [x] The owner's eight Stop cases, and a start log that tells "stop requested" from "stopped" (review r1 C1,
    decision S8) → `tests/test_stop_anywhere.py::OwnerStopCaseTests` (eight tests), the real hands-free path
    `SpokenStopTests::test_a_spoken_stop_ends_a_command_of_the_window_s_own_turn_and_other_words_reach_nothing`
  - [x] Review r1 C4: HW-4.11 to HW-4.13 in the checklist's summary table; mic-lost F4 ticked in `mic-lost.md`
  - [x] Review r1 C3: `voice-os stop` says "Stopped." only once the window answered that its Stop was done; a
    failure or a command not ended is said, exit 1; the request never follows a link or overwrites a file (decision
    S9) → `tests/test_stop_anywhere.py::StopCommandTests` (three new tests)
  - [x] Review r1 C2: every stop word is heard while a hands-free command runs (decision S10) →
    `tests/test_stop_anywhere.py::SpokenStopTests::test_every_stop_word_is_heard_while_a_command_runs`
  - [x] Review r1 S2: the orb steps aside for Voice OS's own clicks, so none lands on its Stop box; one it cannot
    step aside for is refused (decision S11) → `tests/test_orb.py::WindowTests::
    test_the_orb_steps_aside_for_voice_os_s_own_pointer_actions`, `tests/test_stop_anywhere.py::OwnClickTests`
  - [x] Review r2 R1: Stop first, records last; a start-log line that cannot be written never raises (decision S12)
    → `tests/test_stop_anywhere.py::FullDiskStopTests` (two tests)
  - [x] Review r2 R2: one job's failure never keeps Stop from the next; the job log cannot raise (decision S13) →
    `tests/test_agentjobs.py::CancelTests::test_stop_on_a_full_disk_with_the_error_log_on_it_ends_every_running_job`,
    `::test_one_job_stop_could_not_end_does_not_keep_stop_from_the_next`
  - [x] Review r2 R3: "stop writing" and "stop dictation" during a typed chunk end only the dictation (decision S14)
    → `tests/test_stop_anywhere.py::StopWritingWhileDictatingTests` (two tests)
  - [x] Review r2 R4: one answer file per `voice-os stop` request (decision S15) →
    `tests/test_stop_anywhere.py::StopAnswerTests::test_two_waiting_stop_commands_each_read_their_own_answer`
  - DESK-06 (Planning state) deferred by the coordinator on 2026-11-28; `voice-os status` moved to W5-F.
- Next step: none in this section; review and merge by the coordinator. Live checks HW-4.11, HW-4.12, HW-4.13 are
  MANUAL-PENDING for the owner.
- Resources: no new process; one short-lived thread per hands-free command (S3: the command runs on it while the
  loop's thread listens for a stop).
