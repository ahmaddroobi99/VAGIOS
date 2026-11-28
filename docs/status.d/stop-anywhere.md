# Batch stop-anywhere (feat/stop-anywhere)

- Milestone: W2-D of the 2026-11-25 completion run (detailed-b SEC-007, UI-004; the coordinator's items of 2026-11-28),
  from `integrate/finish-2026-11-22` 1f8a62e1. Not pushed, not merged.
- Checklist (requirement → test):
  - [x] Stop on a full disk (re-check of W2-0a, 2026-11-28): Stop signals every running job's group before its record
    is saved and goes on past a failed save → `tests/test_agentjobs.py::CancelTests::
    test_stop_on_a_full_disk_ends_every_running_job`
  - [ ] detailed-b SEC-007 `voice-os stop`
  - [ ] detailed-b UI-004 Stop and Reject on the orb
  - [ ] S3 a spoken stop is heard while a command runs in hands-free mode
  - [ ] F4 of the review of mic-lost: the lamp after Stop and Pause with a lost microphone
  - [ ] SEC-3 remainder: the start log says the effect guard's mode
  - DESK-06 (Planning state) deferred by the coordinator on 2026-11-28; `voice-os status` moved to W5-F.
- Next step: SEC-007.
- Resources: no new thread or process.
