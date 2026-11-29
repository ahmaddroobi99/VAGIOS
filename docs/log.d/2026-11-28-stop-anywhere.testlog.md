# Test log, batch stop-anywhere (feat/stop-anywhere), 2026-11-28

Raw outputs are in `state/verification/mission-2026-11-25/stop-anywhere/` of the main checkout (not in git).

## S1. Stop on a full disk

- Red, at the base code with the new test:
  `flock ... pytest -q -x tests/test_agentjobs.py -k test_stop_on_a_full_disk_ends_every_running_job`
  → 1 failed, 67 deselected (fulldisk-fail.txt): `OSError: [Errno 28] No space left on device` raised from
  `Board._cancel`'s `self.save(live)` up through Stop. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_agentjobs.py tests/test_agentpipes.py`
  → 107 passed, 709 subtests passed in 46.50 s (fulldisk-pass.txt). PASS.

## S2. `voice-os stop` (detailed-b SEC-007)

- Red, at 2af2ad0a with the new test file only: `flock ... pytest -q tests/test_stop_anywhere.py` → 4 failed
  (sec007-fail.txt): `voice_os.panel` has no attribute `STOP_REQUEST`. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_cli_flags.py tests/test_orb.py
  tests/test_controls.py tests/test_voice_os.py` → 107 passed, 90 subtests passed in 6.78 s (sec007-pass.txt; one
  PyGIDeprecationWarning from test_orb that is there at the base). PASS.
- Gate (gate2.txt): targeted run 1 failed, 758 passed:
  `tests/test_acceptance_procedures.py::ControlNameTests::test_the_checklist_names_controls_as_the_screen_does`, the
  new HW-4.11 said "Quit Voice OS" (the menu entry's old name). Reworded to "Quit with Settings → **Quit Layla**";
  gate run again (gate2b.txt).
- Live: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.11, a stop from a terminal or a shortcut while a plan runs.
  MANUAL-PENDING.

## S3. The orb's Stop and Reject controls (detailed-b UI-004)

- Red, at 52f2e9b3 with the new and changed tests: `flock ... pytest -q tests/test_orb.py tests/test_stop_anywhere.py`
  → 9 failed, 41 passed (ui004-fail.txt): `OrbWindow.__init__() got an unexpected keyword argument 'on_stop'`,
  `'OrbView' object has no attribute 'control'`, `Panel` has no `reject_now`. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_orb.py tests/test_stop_anywhere.py tests/test_approvals.py
  tests/test_mic_lost.py tests/test_layla.py` → 112 passed, 141 subtests passed in 7.38 s (ui004-pass.txt). PASS.
- Live: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.12, a real mouse click on Stop and on Reject. MANUAL-PENDING.

## S4. A spoken stop heard while a hands-free command runs (S3 of the coordinator)

- Red, at 2acd0e9c with the new tests: `flock ... pytest -q tests/test_stop_anywhere.py -k SpokenStopTests`
  → 5 failed (s3-fail.txt): `HandsFree.__init__() got an unexpected keyword argument 'stop_ready'`. FAIL as expected.
- Two tests corrected before the change (the earlier engineer's draft, never green): the dropped-words test now ends
  her name's follow-up window before its last turn (inside it any words act, by design), and the speaking test makes
  Layla start speaking when the command starts (speaking before it, the loop never hears the command at all).
- Green, with the change: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_orb.py` → 168 passed, 274 subtests passed in 10.65 s (s3-pass.txt; the PyGIDeprecationWarning of the
  base). PASS.
- Live: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.13. MANUAL-PENDING, for the owner:
  1. Hands-free on; say "AIOS, open firefox go to my repositories open you tube".
  2. While the orb is orange, its line ends "The microphone is on." and Layla is silent, say "stop".
  3. Expected: the work ends within about two seconds ("Stopped. Still listening."); later steps do not run.
  4. Repeat 1; while it works say "open the calculator", then "approve": neither acts, shows or is written down.
  5. Say "stop" while Layla speaks a reply: her own voice does not stop her; the Stop button does.

## S5. Stop and Pause with a lost microphone (F4 of the review of mic-lost)

- Red, at 5b0f034b with the new tests: `flock ... pytest -q tests/test_stop_anywhere.py -k LostMicrophoneLampTests`
  → 2 failed (f4-fail.txt): Stop showed ('Hands-free', '... The microphone is on.'), Pause showed `PAUSED_LINE`
  ("... The microphone is on."). FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_mic_lost.py
  tests/test_reliability.py tests/test_orb.py tests/test_c0_ratchets.py tests/test_layla.py` → 115 passed, 226
  subtests passed in 12.83 s (f4-pass.txt). PASS.
- Live: part of the mic-lost batch's MANUAL-PENDING unplug steps (unplug the microphone while hands-free listens,
  then press Stop and Pause in the details window: the lamp is grey and the line says the microphone is off).

## S6. The effect guard's mode in the start log (SEC-3 remainder)

- Red, at 446fa0b7 with the new test: `flock ... pytest -q tests/test_stop_anywhere.py -k EffectGuardStartLineTests`
  → 3 failed, 1 passed (sec3-fail.txt): no "Effect guard" line for off, observe or enforce (the subtests). FAIL as
  expected. The test runs `Panel.__init__` with stand-ins for GTK up to the call after the guard's lines.
- Green, with the change: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_effect_guard.py tests/test_orb.py`
  → 82 passed, 185 subtests passed in 10.24 s (sec3-pass.txt). PASS.

## S7. Review r1 S1: the orb offers Stop from the moment the person approved

- Red, at 2bb5d793 with the first round-1 tests: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py`
  → 14 failed, 54 passed (r1-red.txt). For this finding
  `OrbControlTests::test_while_an_approved_form_fill_runs_the_orb_offers_stop_not_reject` → `['Reject'] != ['Stop']`,
  and `PaintTests::test_the_control_is_drawn_where_it_takes_clicks` (Working with a question) → `'Reject' != 'Stop'`.
  The file-save path (`::test_while_an_approved_file_save_is_written_the_orb_offers_stop_not_reject`, added after the
  coordinator's answer 1) was red at 2bb5d793 in the reviewer's run (review-r1-full/probe1.txt: "orb control while
  the approved save ran: ['Reject']"). FAIL as expected.
- Green: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_reliability.py
  tests/test_voice_regression.py tests/test_cli_flags.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_controls.py tests/test_c0_ratchets.py tests/test_effect_guard.py tests/test_voice_os.py` → 310 passed, 586
  subtests passed in 31.36 s; `mypy --strict` of panel.py, orb.py, __main__.py, handsfree.py → no issues
  (r1-green3.txt, all round-1 changes together; each commit's own state is then checked by its gate). PASS.
- Live: HW-4.12 step 3 (MANUAL-PENDING): after "approve" the box is Stop until the action is over.

## S8. Review r1 C1: the owner's eight Stop cases and the stop record; C4

- Red (r1-red.txt): the eight `OwnerStopCaseTests` fail on the start log (`[] != ['stop requested; ...']`, or an
  IndexError on the first line); their other assertions are reached only after it. FAIL as expected. The adopted
  probe `SpokenStopTests::test_a_spoken_stop_ends_a_command_of_the_window_s_own_turn_and_other_words_reach_nothing`
  passed at 2bb5d793 in the reviewer's run (review-r1-full/probe2.txt) and in r1-red2.txt: it pins the real
  hands-free path, which round 0 had right.
- Green: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_reliability.py
  tests/test_voice_regression.py tests/test_cli_flags.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_controls.py tests/test_c0_ratchets.py tests/test_effect_guard.py tests/test_voice_os.py` → 310 passed, 586
  subtests passed in 31.36 s; `mypy --strict` of panel.py, orb.py, __main__.py, handsfree.py → no issues
  (r1-green3.txt, all round-1 changes together; each commit's own state is then checked by its gate). PASS.
- C4 (records only): HW-4.11 to HW-4.13 rows in the checklist's summary table; `docs/status.d/mic-lost.md` F4 ticked.

## S9. Review r1 C3: `voice-os stop` says "Stopped." only when the window answered that its Stop was done

- Red: first fix (r1-red.txt: `AttributeError: ... no attribute 'STOP_TAKEN'`), then, after the coordinator's
  answer 1, at the first fix's code (r1-red2.txt, 7 failed, 67 passed): `StopCommandTests::
  test_a_failed_stop_is_said_exits_1_and_the_timer_tick_goes_on` → `0 != 1` (exit 0 although the window's Stop
  raised), `::test_a_stop_request_ends_the_step_and_its_helpers` and
  `::test_stopped_is_said_only_once_a_command_still_ending_has_ended` → the command printed "Stop requested: ..."
  instead of the window's answer, `::test_the_request_is_never_written_through_a_link_or_over_a_file_it_did_not_make`
  → "Voice OS is not running" (the request was written through the link: `O_TRUNC` on the link's target). FAIL as
  expected.
- Green: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_reliability.py
  tests/test_voice_regression.py tests/test_cli_flags.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_controls.py tests/test_c0_ratchets.py tests/test_effect_guard.py tests/test_voice_os.py` → 310 passed, 586
  subtests passed in 31.36 s; `mypy --strict` of panel.py, orb.py, __main__.py, handsfree.py → no issues
  (r1-green3.txt, all round-1 changes together; each commit's own state is then checked by its gate). PASS.
- Live: HW-4.11 (MANUAL-PENDING), now with "Stopped." only after the step ended.

## S10. Review r1 C2: every stop word is heard while a hands-free command runs

- Red (r1-red.txt): `SpokenStopTests::test_every_stop_word_is_heard_while_a_command_runs` → 14 phrases not heard
  (no "stops" decoding yet; the paused grammar of round 0 missed cancel everything, cancel layla, stop listening, stop
  dictation and stop writing, the reviewer's probe StopWordsWhileRunningProbe), and the pin in
  `::test_the_lamp_and_the_orb_say_the_microphone_is_on_meanwhile` (`"stops"` not in `_start_hands_free`). FAIL as
  expected.
- Green: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_reliability.py
  tests/test_voice_regression.py tests/test_cli_flags.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_controls.py tests/test_c0_ratchets.py tests/test_effect_guard.py tests/test_voice_os.py` → 310 passed, 586
  subtests passed in 31.36 s; `mypy --strict` of panel.py, orb.py, __main__.py, handsfree.py → no issues
  (r1-green3.txt, all round-1 changes together; each commit's own state is then checked by its gate). PASS. With `tests/test_voice_regression.py` (every grammar word in the small model).
- Live: HW-4.13 step 1 may be repeated with "cancel everything" (MANUAL-PENDING).

## S11. Review r1 S2: the orb steps aside for Voice OS's own clicks

- Red (r1-red2.txt): `tests/test_orb.py::WindowTests::test_the_orb_steps_aside_for_voice_os_s_own_pointer_actions` →
  `'OrbWindow' object has no attribute 'aside'`; `tests/test_stop_anywhere.py::OwnClickTests::
  test_voice_os_s_pointer_actions_run_with_the_orb_aside` → no `panel.keep_clicks_off_the_orb`;
  `::test_a_click_the_orb_could_take_is_refused_not_reported` → no `orb.OrbInTheWay`. FAIL as expected.
- Green: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_orb.py tests/test_handsfree.py
  tests/test_mic_lost.py tests/test_layla.py tests/test_approvals.py tests/test_reliability.py
  tests/test_voice_regression.py tests/test_cli_flags.py tests/test_listening_pins.py tests/test_ws_voice.py
  tests/test_controls.py tests/test_c0_ratchets.py tests/test_effect_guard.py tests/test_voice_os.py` → 310 passed, 586
  subtests passed in 31.36 s; `mypy --strict` of panel.py, orb.py, __main__.py, handsfree.py → no issues
  (r1-green3.txt, all round-1 changes together; each commit's own state is then checked by its gate). PASS.
- Live: MANUAL-PENDING, for the owner (HW-4.12 step 2 covers the click on the orb's text):
  1. "AIOS, open firefox go to my repositories" and, once it is open, a step that clicks near the bottom centre of
     the page (for example "show numbers" and a number under the orb's top right).
  2. Expected: the click lands on the page (the link or button there reacts), Voice OS does not stop, and the step
     says what it clicked; the orb's Stop box takes your own click again right after.

## S12. Review r2 R1: Stop first, records last

- Red (r2-red.txt, r2-red2.txt; a clean export of cff6a20d with the new tests): `tests/test_stop_anywhere.py::
  FullDiskStopTests::test_stop_with_its_log_on_a_full_disk_still_cancels_the_step_and_ends_its_helper` →
  `OSError(28, 'No space left on device') is not None : a log line that could not be written raised out of Stop`;
  `::test_voice_os_stop_on_a_full_disk_is_taken_and_the_timer_goes_on` → `the timer tick raised OSError(28, ...)`.
  FAIL as expected.
- Green (r2-green.txt, all round-2 changes together): `flock ... pytest -q tests/test_stop_anywhere.py
  tests/test_agentjobs.py tests/test_handsfree.py tests/test_orb.py tests/test_reliability.py tests/test_approvals.py
  tests/test_consent_fixes.py tests/test_effect_guard.py tests/test_voice_regression.py tests/test_mic_lost.py
  tests/test_cancel_safety.py tests/test_agentpipes.py` → 370 passed, 1430 subtests passed in 112 s. PASS. The
  reviewer's probes `test_zz_probe_recheck_fulldisk.py` and `test_zz_probe_recheck_stopwriting.py`, run on an export
  of the fixed tree (r2-probes-after.txt) → 25 passed ("stop_now raised: None"; "accept('stop') -> 'Stopped.' raised
  None states cancelled cancelled"; "during a chunk: full Stops 0 agents stopped: 0 chunk cancelled: True"). PASS.
  Each commit's own state is checked by its gate.

## S13. Review r2 R2: one job's failure never keeps Stop from the next

- Red (r2-red.txt): `tests/test_agentjobs.py::CancelTests::
  test_stop_on_a_full_disk_with_the_error_log_on_it_ends_every_running_job` → `Stop on a full disk, with the error log
  on it, left a job's processes running`; `::test_one_job_stop_could_not_end_does_not_keep_stop_from_the_next` →
  `OSError: [Errno 5] Input/output error` raised out of `accept("stop")`. FAIL as expected.
- Green: r2-green.txt as in S12. PASS.

## S14. Review r2 R3: "stop writing" during a typed chunk ends only the dictation

- Red (r2-red2.txt): `tests/test_stop_anywhere.py::StopWritingWhileDictatingTests::
  test_stop_writing_said_while_a_chunk_is_typed_ends_only_the_dictation` → `1 != 0 : 'stop writing' while dictating
  ran the full Stop` (and for "stop dictation", "layla stop writing", "layla stop dictation"). FAIL as expected.
  `::test_a_plain_stop_said_while_a_chunk_is_typed_still_runs_the_full_stop` passed at cff6a20d and after (it pins
  what must not change).
- Green: r2-green.txt as in S12. PASS.
- Live: MANUAL-PENDING, for the owner (HW-4.13 covers the spoken stop):
  1. Hands-free on; "Layla, start dictation" in a text field, then a long sentence.
  2. While it is still being typed, say "stop writing".
  3. Expected: the typing stops, Layla says "Dictation stopped.", and a coding-agent job started before (if any)
     still runs ("is codex done" says it is running).

## S15. Review r2 R4: one answer file per `voice-os stop` request

- Red (r2-red.txt): `tests/test_stop_anywhere.py::StopAnswerTests::
  test_two_waiting_stop_commands_each_read_their_own_answer` → `1 != 2 : {'stop.done': 384}` (one file for two
  answers). FAIL as expected.
- Green: r2-green.txt as in S12. PASS.
