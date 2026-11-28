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
  - [ ] S3 a spoken stop is heard while a command runs in hands-free mode
  - [ ] F4 of the review of mic-lost: the lamp after Stop and Pause with a lost microphone
  - [ ] SEC-3 remainder: the start log says the effect guard's mode
  - DESK-06 (Planning state) deferred by the coordinator on 2026-11-28; `voice-os status` moved to W5-F.
- Next step: S3 (a spoken stop heard while a command runs in hands-free mode).
- Resources: no new thread or process.
