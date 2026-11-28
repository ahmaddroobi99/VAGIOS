# Batch mic-lost (fix/mic-lost)

- Milestone: W5-B of the 2026-11-25 completion run (panel findings C1 of lens C, A1 and A6 of lens A), from
  `integrate/finish-2026-11-22` 820742e3. Not pushed, not merged.
- Checklist (requirement → test, all in `tests/test_mic_lost.py`):
  - [x] C1/A1 recording: a recorder that ends at once is `listen.NO_SOUND`, not silence; could not start is `None`
    → `RecorderTests::test_a_recorder_that_ends_at_once_is_not_silence`
  - [x] C1/A1 hands-free: pause 1 s doubling to 8 s, the device chosen again, said once, resumes by itself →
    `HandsFreeTests::test_a_lost_microphone_is_retried_with_a_pause_and_never_in_a_tight_loop`,
    `::test_the_lamp_does_not_say_the_microphone_is_on_while_it_is_lost`, `::test_sound_coming_back_resumes_listening`
  - [x] C1/A1 push-to-talk: "No microphone is available.", the device forgotten and chosen again →
    `PushToTalkTests::test_a_hold_with_a_lost_microphone_says_so_and_chooses_again`
  - [x] A6: an error in a hands-free turn is said and shown (Failed lamp); the held button says it too →
    `ErrorTests::test_an_error_in_a_hands_free_turn_is_said_and_shown`
  - [x] Runbook `docs/runbooks/no-microphone.md`: what is seen, and that plugging in again is enough →
    `RunbookTests::test_the_runbook_says_what_is_seen_and_that_plugging_in_again_is_enough`
  - [x] MANUAL-PENDING steps (unplug and re-plug while hands-free listens) in the testlog (not run)
- Review r1 of a0557577 (2026-11-28; `docs/log.d/2026-11-27-mic-lost.decisions.md` D6):
  - [x] F1 the lamp is on before a device found again is measured and recorded →
    `HandsFreeTests::test_the_lamp_says_the_microphone_is_on_before_a_device_found_again_is_recorded`
  - [x] F2 hands-free turned on with no device known starts and finds one →
    `HandsFreeTests::test_hands_free_turned_on_with_no_device_known_starts_and_finds_it`
  - [x] F3 a recorder that gives a few bytes and ends is not silence →
    `RecorderTests::test_a_recorder_that_gives_a_few_bytes_then_ends_is_not_silence`,
    `HandsFreeTests::test_a_recorder_that_gives_a_few_bytes_then_ends_is_retried_with_a_pause`
  - [x] F5 the sentence is said once even after a Stop or a busy moment →
    `HandsFreeTests::test_the_lost_sentence_is_said_once_even_after_a_stop_or_a_busy_moment`
  - [ ] F4 deferred to W2-D (it owns the Stop controls of `src/voice_os/panel.py`): `Panel.stop_now` shows "Stopped.
    Still listening. The microphone is on." and `Panel.toggle_pause` shows `PAUSED_LINE` (ends "The microphone is
    on.") whenever hands-free runs, without asking `HandsFree.delivering()`; the next miss redraws the grey line within
    `LOST_MAX_PAUSE` (8 s). The fix: both use `_resting()` (or its grey line) when `not hands_free.delivering()`.
  - [x] F6 the test log's times are the raw outputs' modification times
- Resources: no new thread or process; a lost microphone costs about 3 short `arecord` starts every 8 s instead of
  about 1800 a second (decisions D2).
- Every item of W5-B is done; the live check (unplug and re-plug while hands-free listens) is MANUAL-PENDING for
  Ahmad. Notes in `state/verification/mission-2026-11-25/mic-lost/checkpoints.md`.
