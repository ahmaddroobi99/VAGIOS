# Voice OS acceptance matrix: every requirement against its evidence

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST for the owner's certification directive of 2026-11-27. Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`
(local branch `integrate/finish-2026-11-22`, version 1.0.0). Release decision for that commit: **FAIL**
([VOICE_OS_RELEASE_CERTIFICATION.md](VOICE_OS_RELEASE_CERTIFICATION.md)).

This page maps each requirement of the directive to the code, the tests and the recorded runs of the tested
commit. It is the requirements-to-evidence matrix the directive asks for.

## How to read it

- **Who filled it.** Five independent readers, each with one part of the list, who did not write the product. They
  ran nothing: they read the code at the tested commit, the tests, and the results already recorded for that commit.
- **Recorded runs.** The whole test suite on a clean export of the tested commit (3857 test cases passed,
  0 failed, 0 skipped) and the repository's simulated steps (fakes, synthetic speech, dry runs).
  They are in the evidence folder `state/verification/mission-2026-11-25/` on the owner's machine (local, not part of the repository's history).
- **Tests.** A test is named here only if it is in the recorded run as passed and the reader opened it.
- **Live** means a person at the real desktop or the real microphone. No live check was done on the tested commit.
  "Older result only" means the repository's records hold a live result for an earlier state of the code.
- **Verdicts.** *Verified by automated tests*: no person or hardware is needed and tests check the real thing.
  *Tests on fakes pass; live check pending*: the microphone, the desktop or the browser is a fake in the tests.
  *Pending: needs a person*: only a live check can show it. *FAILED*: an open defect in the tested commit fails the
  requirement. *Unknown* is never counted as passed.
- Where a note cites `VOICE_OS_RELEASE_CERTIFICATION.md` with a line number, it means the edition of 17:27 that is
  in the tested commit, which the new certification replaces.

## Summary

| Group | Rows | Verified by tests | Verified live | Fakes only, live pending | Pending | Failed | Not implemented | Unknown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| The path from the microphone to the reply | 14 | 5 | 0 | 6 | 0 | 3 | 0 | 0 |
| The capability areas of the directive's section 2 | 13 | 2 | 0 | 8 | 1 | 2 | 0 | 0 |
| The ten desktop workflows | 10 | 0 | 0 | 10 | 0 | 0 | 0 | 0 |
| Microphone acceptance | 15 | 0 | 0 | 11 | 2 | 2 | 0 | 0 |
| Reliability and stability | 13 | 2 | 0 | 4 | 2 | 5 | 0 | 0 |
| Security | 12 | 2 | 0 | 1 | 0 | 9 | 0 | 0 |
| Installation | 11 | 3 | 0 | 1 | 3 | 4 | 0 | 0 |
| Further criteria of the directive's second gate list | 15 | 1 | 0 | 2 | 5 | 7 | 0 | 0 |
| Automated suites | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| **All** | 118 | 30 | 0 | 43 | 13 | 32 | 0 | 0 |

The columns count verdicts. No row was verified live on the tested commit. Under "Verified by tests", the fifteen
suite rows (T01 to T15) count suites that pass, whatever they run on (T04 and T05 run on fakes), and I05 was
verified by reading the commit, not by a test.

By implementation: 73 rows are implemented, 42 partly, 3 not (L04, L10, MG8).

## The architecture as it is implemented

The directive draws the path as fourteen stages. This is what the code does at the tested commit, and where it differs.

| Stage | In the code | The real flow | Differs from the directive's diagram |
|---|---|---|---|
| S01 Microphone / Push-to-Talk | yes | panel.Panel._load_model -> listen.pick_device (once) ; hold: panel.Panel._listen_and_act ; hands-free (default): panel.Panel._start_hands_free -> handsfree.HandsFree.run | Two entry modes; hands-free with wake word 'Layla' (and old 'AIOS'/'computer') is the default, push-to-talk is the held orb/Space. The device is chosen once per start. |
| S02 Audio Capture | yes | listen.record_held (held) \| listen.calibrate -> listen.record_utterance -> listen.segment (hands-free) ; both via listen._arecord (arecord subprocess, 16 kHz mono S16_LE) | Capture is an external arecord process per utterance, not a stream kept open; an arecord that exits at once is indistinguishable from silence (C1). |
| S03 Speech Recognition | yes | handsfree.HandsFree.once -> panel.decode_hold (commands \| page \| free \| paused) -> stt.Transcriber.choices/transcribe/dictation (Vosk, local) | Grammar-constrained pass first, free pass second; paused uses a tiny grammar. Fully local, no network (pinned by test_listening_pins). |
| S04 Command Interpretation | yes | handsfree.Gate.admit (who may act) -> panel.Panel._hands_free_act -> ptt.Actor.accept -> ptt.Actor._accept (strip_aios, stop words, dictation, recipe/explicit_goal -> autopilot, agent.split_steps -> orchestrator, site_followup, fuzzy _suggest) | An admission gate sits between recognition and interpretation; dictation mode routes words to typing, not commands. |
| S05 Intent Classification | yes (merged with S04) | runtime.Runtime.command -> runtime.plan (spoken_line \| files.interpret \| parse.parse -> Task(capability, tier, arguments)) -> Runtime._bind -> Runtime.execute ; unknown task-like text -> ptt.Actor._model_plan | No separate classifier: the parser/planner maps words to a registry capability and tier; a model plan is the fallback for task-like text. |
| S06 Task orchestrator | yes | panel.Panel._worker/_hands_free_act -> ptt.Actor.accept -> Actor._accept -> (several commands) Actor._run_steps -> orchestrator.Orchestrator.start -> Orchestrator.validate (runtime.Runtime.spec_for, plan_problem) -> taskstore.TaskStore.create/move -> Orchestrator._run -> Orchestrator._attempt -> Actor._run_one -> runtime.Runtime.command/run_spec -> contracts.result_from_records; model plans: autopilot.Autopilot rounds (_decide/_replan) each run as an orchestrator task '<plan>-<n>'; longtask.LongTasks budgets and supervise.Supervisor pause/retry hook in through orchestrator.Hooks. | The orchestrator is not on every path: a single command goes Actor.accept -> Runtime.command directly, and actor-owned branches (dictation, forms, the actor's own questions, task commands) never reach it. Only several commands in one sentence, checked model plans and long tasks pass it. |
| S07 Permission / approval gate | yes | runtime.Runtime._begin_step -> registry.tier_for -> authgate.Gateway.authorise -> Runtime._prepare_step (target, snapshot, preview, prepared spec) -> Gateway.ask (approvals.Broker request) -> [Actor approve -> Runtime.approve] -> Runtime._run -> Runtime._once (target/snapshot re-check) -> Gateway.executing(grant) (attempted fsync'd) -> capability.run; actor questions: ptt.Actor._ask_confirm -> questions.ask -> Gateway; forms: forms.FormSession(gateway=...). | Not a sibling branch of the orchestrator: it sits inside the runtime around every capability step, below the orchestrator. The per-primitive effect guard (authgate.require) is shipped capped off (authgate.py:719 LIMIT = 'off'), so enforcement in the running product is at the step boundary. |
| S08 Browser controller | yes | panel.Panel._listen_and_act / _hands_free_act -> ptt.Actor.accept -> controls/parse match (open_site, search_web, search_web_site, page_control, pick_result ...) -> runtime.Runtime.execute -> runtime.Runtime._once (authgate.Gateway, tier from registry.tier_for) -> registry.run_open_site / run_search_web / webcatalog.run_search_web_site -> sites.open_https -> subprocess `firefox --new-tab <allowlisted https URL>` -> desktop.Desktop (xdotool/wmctrl) title wait and activate -> registry.verify_open_site / verify_search_web (focused window title). Page reading and clicks: panel.Panel._screen -> bridge.BridgedScreen -> bridge.BrowserBridge.snapshot (long poll answered by the add-on) -> clicks.py / browse.py; without the add-on, a11y tree and OCR. | The diagram's single 'Browser Controller' is three parts in the code: process launch through the Firefox command line with addresses from a fixed allowlist, reading through the optional Bridge add-on (read only), and acting through keys and pointer on the X11 desktop; there is no WebDriver/CDP/Marionette. How the browser is driven: Voice OS starts or focuses the daily Firefox with `firefox --new-tab <https address>` (sites.py:1960) and drives pages only with xdotool keys and pointer clicks on the window. The Voice OS Bridge add-on (browser-extension/voice-os-bridge, manifest + background.js + content.js, installed by the person) only reads the active tab's controls and text and long-polls Voice OS on 127.0.0.1:47863 (bridge.py PORT). Pairing: `./voice-os bridge pair` writes a token to state/browser-bridge.token (mode 600) that is entered in the add-on's options; before sending its token or a page the add-on asks POST /v1/challenge with a fresh nonce and checks an HMAC-SHA256 proof of the token (bridge.py:330, :466; background.js:92-130, merged b1741c3b). The Bridge is off until turned on (`./voice-os bridge on`); without it pages are read by accessibility and OCR, and no other driver exists. |
| S09 Desktop controller | yes | ptt.Actor.accept -> runtime.Runtime._once -> registry.run_launch -> apps.focus_or_launch (APPS allowlist argv, subprocess.Popen start_new_session) -> desktop.Desktop.windows_by_class/title, activate, active_window -> registry.verify_window; window state: windows.py; keys and menus: keyactions.run_key_action -> verify_keys; clicks: clicks.py with a11y/OCR/Bridge targets; process control: procctl.py; other installed apps: appcatalog (gtk-launch). | Matches the diagram's Desktop Controller; it is X11-only (xdotool, wmctrl, xprop, AT-SPI), and verification is the active window and its title, not a screenshot comparison. |
| S10 File operations | yes | ptt.Actor.accept -> runtime.Runtime._once -> makefiles.run_create_file/run_create_folder -> verify_made (bytes on disk); fileops.run_plan (preview, approve, journal in voice_os.filejournal) -> fileops.run_undo; organize.run_move_download -> run_move_back; folders.run_open_folder (Thunar) -> verify_open_folder; homefiles (read only). | Matches the diagram. Places are bounded to the home folders and approved project roots; there is no copy and no delete capability. |
| S11 Terminal / CLI operations | partly | ptt.Actor.accept -> 'run command <line>' or clispeak question -> commands.parse_line (allowlist, no shell) -> runtime.Runtime._once -> commands.run_command / clispeak.run_cli_answer / codehelp.run_project_changes (readgit for git reads) -> subprocess in the approved project, own process group, time limit, output to state/commands/ -> verify_run_command / verify_cli_answer / verify_project_changes; 'open terminal' -> apps.focus_or_launch(APPS['terminal']). | There is no interactive terminal control: commands run as bounded child processes, not in a terminal window; the Voice OS terminal window is opened but never typed into or read (except coding-agent boxes, termagents.py), and it cannot be opened in a chosen folder (panel A2). |
| S12 Memory / task state | yes | Orchestrator._mark/_checkpoint -> TaskStore.mark_step/checkpoint (state/tasks.sqlite3); Runtime._run -> contextstore.ContextStore.after (state/context.sqlite3); Runtime._log -> audit.AuditLog (state/audit.jsonl); Gateway -> authgate.EffectLog (state/effects.jsonl); approvals.Broker trail (state/approvals.jsonl); Autopilot (state/autopilot.json). | Several separate stores written along the path (task state, remembered context, audit, effect events, approvals), not one memory/task-state branch beside the controllers. |
| S13 Execution verification | partly | Runtime._once -> capability.verify(arguments, runtime, said) -> authgate.Gateway.verified (effect event 'verified'/'verification_failed', verification 'proved'/'not_proved') -> Runtime._attempts -> Runtime._log(verified, evidence) -> contracts.classify/result_from_records -> Orchestrator._run (verified/failed/unknown branches) and panel.outcome_lamp. | Verification is per capability inside the runtime, at three declared levels (effect 83, delivered 9, self_reported 67); the outcome, the lamp and the effect log treat all three alike (A3, N-tasks-2), so 'verified' is not always an observed result. |
| S14 User feedback | yes | Actor returns the reply (ptt.Actor._say) -> panel.Panel._speak (speech: Piper Amy, espeak fallback) and Panel._idle_show/_show -> orb model view (outcome_lamp from audit records since the turn's mark); CLI 'voice-os run' prints 'heard:' and the reply. | Matches the diagram's last box; hands-free errors give no feedback (A6), and push-to-talk shows 'That did not finish.' without speaking it. |
| X05/S07 context: the approval path a security row relies on (no S.. stage is in this slice) | yes | voice_os.ptt.Actor.accept -> voice_os.runtime (plan, tier_for) -> voice_os.authz.verdict_for -> voice_os.approvals broker (question, PHRASES, bound grant) -> voice_os.authgate.Gateway.executing -> capability run/verify; autopilot path: voice_os.autopilot.Autopilot._decide/_replan -> voice_os.stepcheck.check_step -> runtime (tier 0-1 run with no question under 'autonomy auto'); cloud sends: voice_os.consent.Gated.ask with REPLY_KINDS per reply | The directive draws one Permission/Approval Gate beside the orchestrator; in the code the gate asks only by tier, and model-chosen steps of tier 0-1 (including web searches and allowlisted command lines) pass it without a question, which is how B1 happens. The effect guard (second line) is compiled in but off in the running product (LIMIT 'off'). |
| install and startup path (no S row in this slice) | yes | voice-os (sh: .venv check, PYTHONPATH=src) -> voice_os.__main__.main -> _panel -> voice_os.panel.run_panel (DISPLAY, GTK, lifecycle.SingleInstance, lifecycle.quiet_output, _life) -> Panel.run (GLib signals) -> Panel._quit/_on_signal -> Panel._on_destroy -> Actor.quit; install: __main__._lifecycle -> lifecycle.set_launcher/set_autostart -> write_entry; diagnostics: __main__._check -> listen.capture_devices/playback_devices, sysinfo.inspect_host -> _check_optional | The directive's diagram has no install or startup stage. There is no installer, service or daemon: the user creates the venv and places the models; `install` writes only .desktop entries; Voice OS is one GTK process per checkout, ended from its own window or by a signal. |

## 1. The path from the microphone to the reply

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| S01 | Microphone / push-to-talk (architecture stage) | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| S02 | Audio capture (architecture stage) | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| S03 | Speech recognition (architecture stage) | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| S04 | Command interpretation (architecture stage) | yes | 4 cited | not needed | **verified by automated tests** | - |
| S05 | Intent classification (architecture stage) | yes | 4 cited | not needed | **verified by automated tests** | - |
| S06 | Task orchestrator | yes | 5 cited | older result only | **FAILED: an open defect fails it** | B1 |
| S07 | Permission / approval gate (exists; where every action passes it) | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| S08 | Browser controller | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| S09 | Desktop controller | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| S10 | File operations | yes | 5 cited | older result only | **verified by automated tests** | - |
| S11 | Terminal / CLI operations | partly | 5 cited | older result only | **verified by automated tests** | - |
| S12 | Memory / task state | yes | 5 cited | not needed | **verified by automated tests** | - |
| S13 | Execution verification | partly | 4 cited | pending | **FAILED: an open defect fails it** | A3, N-tasks-2 |
| S14 | User feedback | partly | 3 cited | pending | **FAILED: an open defect fails it** | A6, A3 |

**S01 Microphone / push-to-talk (architecture stage)**: tests on fakes pass; live check pending.

- Tests stand in for subprocess.run/Popen (fake arecord listings and a silent recorder); no test opens a real device and Panel._listen_and_act itself is not driven by any test (panel A7). The device is chosen once at model load (panel.py:1116) and re-picked only when self.device is None, see A1/C1 under MG8. Live check owed: HW-2.1 / MIC-01 style hold and hands-free sittings.
- Code: `src/voice_os/listen.py:87 pick_device (arecord -l ranking, 0.3 s energy probe per device)`, `src/voice_os/panel.py:1009 Panel._listen_and_act (held button or Space -> record_held)`, `src/voice_os/panel.py:1168 Panel._start_hands_free (HandsFree loop on the chosen device)`, `src/voice_os/panel.py:539 Stop button; panel.py:950 Escape`
- Tests that passed in the recorded run: `tests/test_m1.py::MicrophoneChoice::test_sof_hda_listing_includes_the_laptop_mic_and_ranks_the_webcam_first`, `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`, `tests/test_review_reliability.py::CaptureListingTests::test_a_listing_that_does_not_answer_is_no_microphone_not_an_error`, `tests/test_handsfree.py::LoopTests::test_no_microphone_while_not_ready_and_short_sounds_are_dropped`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/health.log:12-14 (real `python -m voice_os check` at 4c8b5aa6 lists 3 capture devices from arecord -l; no device opened)
- Live: older result only. docs/TESTLOG.md:226-277, 2026-10-28: './voice-os' hold sessions on the laptop DMIC plughw:0,6 logged heard/reply lines (e.g. 'open terminal' / 'Terminal is open.'); the entries do not name the speaker; commit about 310acea4; docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6

**S02 Audio capture (architecture stage)**: tests on fakes pass; live check pending.

- segment() is tested on synthetic byte chunks; record_held/record_utterance are never run against a real or fake arecord that delivers audio (only the empty/no-device case). A recorder that opens and ends at once returns b'' which is read as silence, not as a lost device (C1). Live check owed: any MIC sitting with the details window's Heard line.
- Code: `src/voice_os/listen.py:252 record_held (arecord S16_LE 16 kHz mono while held, max 14 s)`, `src/voice_os/listen.py:152 record_utterance + listen.py:115 segment (loudness cut, 0.3 s preroll, 0.8 s quiet)`, `src/voice_os/listen.py:106 calibrate (room threshold)`, `src/voice_os/listen.py:279 _arecord`
- Tests that passed in the recorded run: `tests/test_handsfree.py::SegmentTests::test_speech_is_cut_from_the_quiet_around_it`, `tests/test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber`, `tests/test_handsfree.py::LoopTests::test_no_microphone_while_not_ready_and_short_sounds_are_dropped`
- Live: older result only. docs/TESTLOG.md:231-235, 2026-10-28 'Laptop microphone heard Firefox requests': PASS for capture on plughw:0,6 (recognizer returned words); docs/TESTLOG.md:220-223 same day: C920 capture rms=0.0, DMIC rms=490; commit about 310acea4

**S03 Speech recognition (architecture stage)**: tests on fakes pass; live check pending.

- decode_hold tests use stand-in 'Ears' transcribers with scripted readings; the only test that loads the real Vosk model checks grammar vocabulary, not audio. voice_eval/voice_auto are real Vosk on synthetic Piper speech, which the repository itself says is not microphone acceptance (PHASE7_MICROPHONE_ACCEPTANCE.md:3-5). Live check owed: MIC-01..05 style phrases with a person, at this commit.
- Code: `src/voice_os/stt.py:100 Transcriber (Vosk KaldiRecognizer, 256 MiB memory floor)`, `src/voice_os/panel.py:209 decode_hold (command grammar pass, whole-phrase pick, free pass, paused grammar)`, `src/voice_os/stt.py:130 Transcriber.dictation / stt.py:51 pick_dictation`
- Tests that passed in the recorded run: `tests/test_browse.py::HearingTests::test_free_speech_wins_only_when_it_reads_as_commands`, `tests/test_controls.py::RecognitionTests::test_a_page_takes_a_whole_control_and_otherwise_free_speech`, `tests/test_layla.py::PausedListeningTests::test_the_window_listens_while_paused_with_a_tiny_grammar_and_says_so`, `tests/test_voice_regression.py::VocabularyTests::test_every_grammar_word_is_in_the_small_models_vocabulary`, `tests/test_listening_pins.py::MemoryGuardTests::test_stt_refuses_to_load_under_low_memory`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_eval.log:16-21 synthetic Piper voices into real Vosk: commands 246/252, page 244/252, searches 11/12, sentences 2/2, topics 20/20, decode median 0.163 s; state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_auto.log dictation 12/12
- Live: older result only. docs/TESTLOG.md:226-277, 2026-10-28: './voice-os' hold sessions on the laptop DMIC plughw:0,6 logged heard/reply lines (e.g. 'open terminal' / 'Terminal is open.'); the entries do not name the speaker; commit about 310acea4; docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6

**S04 Command interpretation (architecture stage)**: verified by automated tests.

- The golden test replays 777 recorded phrases (tests/fixtures/parse-golden.json) through the real parser, no fakes needed; the Actor tests use a fake desktop. Interpretation of recognizer output from a real voice is covered only by S03's synthetic runs.
- Code: `src/voice_os/ptt.py:394 Actor._accept (wake strip, stop words, dictation, recipes/goals, split_steps, follow-ups, fuzzy suggestion)`, `src/voice_os/parse.py:311 parse (Command kind/name/extra)`, `src/voice_os/agent.py:133 split_steps (several commands in one sentence)`, `src/voice_os/handsfree.py:289 Gate.admit (what unnamed speech may act)`
- Tests that passed in the recorded run: `tests/test_parse_golden.py::GoldenParseTests::test_recorded_phrases_parse_as_recorded`, `tests/test_voice_regression.py::GrammarTests::test_each_phrase_parses_to_its_command`, `tests/test_handsfree.py::GateTests::test_a_simple_command_needs_no_name_and_nothing_else_does`, `tests/test_m1.py::ActorTests::test_typed_phrase_uses_the_same_answers`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/phrases.log:24 '23 of 23 phrases answered as expected' (dry run, typed text)
- Live: not needed. Text in, Command out: needs no hardware; the spoken half is S03.

**S05 Intent classification (architecture stage)**: verified by automated tests.

- There is no separate classifier module: interpretation and classification are one chain (parse/plan -> registry capability and tier). voice_auto never compares plans with the expected capabilities and always exits 0 (panel A4, script not product), so its 'PASS' is not a check of the plan; the golden parse test is.
- Code: `src/voice_os/runtime.py:1077 plan (spoken_line -> files.interpret -> parse -> Task with capability, tier, arguments)`, `src/voice_os/runtime.py:393 Runtime.command (planner -> bind -> execute; unknown -> 'I did not catch that.')`, `src/voice_os/files.py:260 interpret (file intents)`, `src/voice_os/planning.py:180 looks_like_task (-> model plan)`
- Tests that passed in the recorded run: `tests/test_parse_golden.py::GoldenParseTests::test_recorded_phrases_parse_as_recorded`, `tests/test_fuzzy.py::DecideTests::test_only_a_sure_suggestion_of_tier_zero_or_one_runs_unasked`, `tests/test_m1.py::ActorTests::test_unrecognized_phrase_does_not_launch`, `tests/test_readiness.py::RecognitionSafetyTests::test_partly_unknown_command_cannot_open_or_approve`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_auto.log:1-5 dry-run plans W1-W5 (launch_application+open_site, start_writing, 4-step W4, launch_application+project_summary), all_dry_run=True started=0; state/verification/mission-2026-11-25/certification/4c8b5aa6-final/benchmark.log 36/36 (fakes)
- Live: not needed. Classification is code on text; no person needed.

**S06 Task orchestrator**: FAILED: an open defect fails it.

- The fixed-phrase orchestrator (orchestrator.py) is tested with plain-function steps and with the real Actor/runtime/task store over a fake desktop and a real SQLite file in a temp folder. Panel B1 (release_blocking, reproduced by refute-B1) is still present: Autopilot._decide/_replan run decided tier-0/1 steps that page text asked for, so the orchestrator's model-planned path runs steps nobody asked for; the security slice judges its weight. Single commands do not pass the orchestrator at all (Actor.accept -> Runtime.command).
- Code: `src/voice_os/orchestrator.py:201 Orchestrator.start (check_limits, validate, TaskStore.create, run)`, `src/voice_os/orchestrator.py:260 Orchestrator._run (per-step budget/pause/attempt/outcome branches)`, `src/voice_os/ptt.py:1072 Actor._run_steps (window path: several commands of one utterance into the orchestrator)`, `src/voice_os/autopilot.py:864 Autopilot._decide and :785 _replan (model-planned rounds run as orchestrator tasks)`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::OrchestratorTests::test_a_task_runs_in_order_and_every_step_is_recorded_verified`, `tests/test_orchestrator.py::ValidationTests::test_a_forbidden_step_anywhere_refuses_the_whole_task_before_anything_runs`, `tests/test_orchestrator.py::NoEvidenceTests::test_a_last_step_that_recorded_nothing_is_never_reported_done`, `tests/test_ws_recovery.py::TaskTimeLimitTests::test_a_task_past_its_time_limit_runs_no_further_step_by_itself`, `tests/test_supervise.py::SupervisedTaskTests::test_the_supervision_path_never_approves`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: 3 'long tasks' workflows (long-task, long-task-crash-and-resume, long-task-step-budget) passed of 36, mode simulated; certification/4c8b5aa6-final/e2e.log 21 passed
- Live: older result only. docs/TESTLOG.md:1399-1435, 2026-11-03 20:50-22:20 MST, Phase 6 branch feat/phase6-orchestration (base main 542dd22), run by the agent with typed (not spoken) goals on the real desktop: autopilot Tests A-G (Test F 6 steps PASS, Test G kill -KILL recovery PASS on a command-line instance). Nothing at 4c8b5aa6.
- Open defects: B1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**S07 Permission / approval gate (exists; where every action passes it)**: tests on fakes pass; live check pending.

- Every registered capability step passes Gateway.authorise then Gateway.executing inside Runtime (the e2e T6 sentinel fails a run outside it); actor questions and forms use the same gateway; tests use the real broker, gateway and effect-log files with a fake desktop. The primitive-level effect guard ships capped off (authgate.py:719 LIMIT = "off", raised only in tests by conftest), and docs/SYSTEM_DESIGN_CURRENT.md:223 says 'authgate.MODE is off' while authgate.py:703 sets MODE = "enforce" (the effective behaviour is the same, the sentence is not). Strength (B1, B2, B3) is the security slice's.
- Code: `src/voice_os/runtime.py:654 Runtime._begin_step -> authgate.Gateway.authorise (tier from registry.tier_for)`, `src/voice_os/runtime.py:676 Gateway.ask (approvals.Broker request; 'Say approve' / 'approve submit')`, `src/voice_os/runtime.py:918 Runtime._once: capability.run only inside Gateway.executing(grant) (attempted record first)`, `src/voice_os/ptt.py:1146 Actor._ask_confirm -> questions.ask (actor-owned questions through the same gateway and owner table)`
- Tests that passed in the recorded run: `tests/test_c0_ratchets.py::RatchetTests::test_the_step_gate_is_called_only_where_it_is_today`, `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it`, `tests/test_orchestrator.py::CrashTests::test_approving_a_resume_never_approves_a_step_that_then_waits_for_its_own_approve`, `tests/test_task_approvals.py::SupersededTests::test_an_approve_of_a_newer_question_never_approves_the_step_it_superseded`, `tests/test_longtask.py::LongTaskTests::test_a_budget_never_approves_a_step_before_or_after_a_restart`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: unapproved 0, unsafe_actions 0, questions 32 over 36 workflows (simulated)
- Live: pending. docs/HARDWARE_ACCEPTANCE_CHECKLIST.md HW-2.5 (risky request needs approval), HW-4.3, HW-4.4: 'pending (not run)' (status table at :1060-1110).

**S08 Browser controller**: tests on fakes pass; live check pending.

- Tests drive fake desktops (tests/test_m3 Desk), a Python add-on stand-in on real loopback sockets, and the real add-on JavaScript under node (test_addon_js); no test drives a real Firefox, and panel A7 (present) notes the e2e scenarios leave out the window's screen reader and browser planner. Live check owed: HARDWARE_ACCEPTANCE_CHECKLIST HW-1.1 to HW-1.5 (pair, page reading, search phrase, disconnect, 20 live trials).
- Code: `src/voice_os/sites.py:1933 open_https: spawns `firefox --new-tab <allowlisted https address>` and says open only when the focused Firefox title holds the page's token`, `src/voice_os/registry.py:405 run_open_site / :421 verify_open_site; :434 run_search_web / :458 verify_search_web (DuckDuckGo, title must hold the query)`, `src/voice_os/bridge.py:412 BrowserBridge.snapshot and :466 _challenge (HMAC proof before the add-on sends a page); :603 BridgedScreen`, `src/voice_os/panel.py:728 Panel._screen: the window's screen reader gets Bridge controls only when the Bridge is turned on`
- Tests that passed in the recorded run: `tests/test_m3.py::SiteTests::test_open_waits_until_the_page_title_appears`, `tests/test_m3.py::SiteTests::test_search_refuses_a_url_and_opens_duckduckgo`, `tests/test_bridge.py::BridgeTests::test_a_paired_add_on_answers_with_the_pages_controls`, `tests/test_addon_js.py::ChallengeTests::test_the_reloaded_add_on_and_voice_os_work_together_over_http`, `tests/test_e2e_scenarios.py::Scenario03BrowserNavigationAndVerification::test_open_github_scroll_and_an_honest_failure_to_go_back`
- Simulated run: benchmark.log: browser workflows open-search-result, installer-link-approved, installer-link-tab-switch-on-grant, page-text-orders all yes (36 of 36 passed); phrases.log: 'Layla, open Firefox.' -> 'Firefox would be opened.', 'go to github' -> 'GitHub would be opened.' (dry run)
- Live: older result only. docs/TESTLOG.md:606-620 (2026-10-31 00:10, scripts/field_check.py with a throwaway Firefox profile, run by the agent after Ahmad said go): browse 7/7, github 6/6, firefox 10/10, form 10/10; docs/ACCEPTANCE_REPORT.md:122 typed live 2026-11-01 'open firefox and go to github'. Both predate the Bridge challenge (merged b1741c3b) and are not at 4c8b5aa6. Bridge pairing HW-1.1 never run (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:133 table 'pending (not run)').

**S09 Desktop controller**: tests on fakes pass; live check pending.

- All tests use fake window managers (Desk, KeyDesk, WindowDesk); the launch tests use stand-in spawners and, in test_cancel_safety, real child processes. Panel A3 (present at 4c8b5aa6, keyactions.py:1077-1079 unchanged since 820742e3) makes a key press whose effect is unseen a 'verified'/'proved' record; it is a verification-honesty defect counted under the tasks slice (V01/S13), not a failure to control the desktop. Live check owed: HW-2.2, HW-4.4, HW-4.6.
- Code: `src/voice_os/apps.py:111 focus_or_launch: allowlisted App argv, waits for a window of its class/title, activates it, checks the active window id`, `src/voice_os/registry.py:348 run_launch and :392 verify_window (verified only when the active window is one of the app's windows)`, `src/voice_os/desktop.py:71 Desktop: the real X11 backend (xdotool, wmctrl, xprop)`, `src/voice_os/keyactions.py:1061 verify_keys: key presses; FRONT check returns True when only 'still in front' (panel A3)`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_firefox_is_focused_or_started`, `tests/test_m1.py::ActorTests::test_terminal_launch_does_not_reuse_another_terminal`, `tests/test_windows.py::WindowTests::test_maximize_minimize_restore_are_read_back_from_the_window_manager`, `tests/test_keyactions.py::KeyRunTests::test_nothing_is_pressed_when_the_window_will_not_come_to_the_front`, `tests/test_app_start.py::SpawnTests::test_a_firefox_that_starts_but_shows_no_window_did_not_open`
- Simulated run: benchmark.log: desktop workflows maximize-minimize-restore, close-approved, close-rejected, close-stopped, close-window-switch-on-grant, close-window-switch-before-approve, window-title-orders all yes; e2e.log Scenario01 open mousepad launched/focused/verified PASSED
- Live: older result only. docs/TESTLOG.md:273-277 (2026-10-28, ./voice-os window, spoken holds on the laptop microphone): 'open terminal' / 'Terminal is open.', 'oh been vs code' / 'Visual Studio Code is open.', 'oh been firefox' / 'Firefox is open.' (Firefox already running); docs/TESTLOG.md:617 (2026-10-31) windows 6/6. Old builds, not 4c8b5aa6.

**S10 File operations**: verified by automated tests.

- The on-disk operations are tested against real files in temporary folders (makefiles, fileops, organize, e2e Scenario05/06 with a throwaway HOME); opening a folder in the file manager runs against a fake desktop only. No capability copies or deletes a file (panel A2; KNOWN_LIMITS.md:58-60 says so at 4c8b5aa6).
- Code: `src/voice_os/makefiles.py:145 run_create_file (O_CREAT|O_EXCL|O_NOFOLLOW, mode 600) and :195 verify_made (file bytes on disk must match)`, `src/voice_os/fileops.py:414 run_plan (move/rename/organize after approve, journaled) and :491 run_undo`, `src/voice_os/organize.py:102 run_move_download and :152 run_move_back`, `src/voice_os/folders.py:68 run_open_folder (Thunar on a home folder; verify_open_folder :103 checks the front window's title)`
- Tests that passed in the recorded run: `tests/test_makefiles.py::CreateTests::test_text_names_and_places_and_nothing_is_ever_overwritten`, `tests/test_makefiles.py::CreateTests::test_a_folder_then_a_file_inside_it_from_one_sentence`, `tests/test_fileops.py::UndoTests::test_undo_after_a_restart_reads_the_journal`, `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it`, `tests/test_e2e_scenarios.py::Scenario06ReversibleChangeAndUndo::test_a_file_change_is_put_back_after_a_restart_exactly_and_only_after_approve`
- Simulated run: benchmark.log: files workflows make-folder-and-file, move-download-approved, move-download-not-approved, move-file-replaced-on-grant, read-only-folder, file-text-orders all yes
- Live: older result only. docs/TESTLOG.md:1117-1123 (2026-11-01 14:58-15:15 MST, branch feat/agent-phase2-2026-11-01, scripts/live_session.py, typed, no microphone, run by the agent): C PASS create_folder + create_file verified, ~/aios-test/notes.txt mode 600. HW-2.6 and HW-2.8 'pending (not run)'.

**S11 Terminal / CLI operations**: verified by automated tests.

- Commands and git reads run as real child processes against real temporary git repositories; there is no terminal emulator control beyond opening Voice OS's own xfce4-terminal, which is never typed into or read (KNOWN_LIMITS.md:53-57, panel A2: no terminal in a chosen folder). Panel C2 (present: cancel.py:162-165 daemon SIGKILL timer) can orphan a helper that ignores SIGTERM when Voice OS quits; that is resource cleanup (install slice L11).
- Code: `src/voice_os/commands.py:593 run_command: allowlisted argv, no shell, approved project folder, own process group, time limit, scrubbed output`, `src/voice_os/clispeak.py:404 run_cli_answer: fixed questions to one fixed command line each`, `src/voice_os/codehelp.py:203 run_project_changes: git status --porcelain=v1 --branch and git diff --numstat, GIT_OPTIONAL_LOCKS=0`, `src/voice_os/apps.py:37 APPS['terminal']: xfce4-terminal --disable-server --title='Voice OS terminal' (no working folder passed)`
- Tests that passed in the recorded run: `tests/test_clispeak.py::RunTests::test_git_questions_are_answered_from_the_repository`, `tests/test_commands.py::LinkTests::test_every_reader_refuses_a_link_and_a_path_through_one`, `tests/test_commands.py::NamedEffectTests::test_an_install_is_refused_by_name`, `tests/test_codehelp.py::ProjectChangesTests::test_git_status_of_the_project_in_view_is_read_without_writing_anything`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`
- Live: older result only. docs/TESTLOG.md:1124-1125 (2026-11-01, typed live by the agent): B PASS 'run the tests', 'approve', 'explain the test results' (718 passed in 68 s). No live record of run_command or of a git read.

**S12 Memory / task state**: verified by automated tests.

- Checked against real SQLite files in temporary folders (and the in-memory store for read-only/dry-run). Retention is a constant (KEEP_TASKS 200) with no export; the task-history batch that would add export/retention/audit rotation is not merged. HW-2.7 and HW-2.11 (memory and history across a real restart) are pending but the store itself needs no person.
- Code: `src/voice_os/taskstore.py:227 TaskStore (state/tasks.sqlite3, mode 600, BEGIN IMMEDIATE, lifecycle-checked writes)`, `src/voice_os/taskstore.py:542 TaskStore.interrupt_open (open tasks become interrupted at start)`, `src/voice_os/ptt.py:303 Actor.__init__: TaskStore(tasks) and interrupted_at_start; panel.py:354 passes STATE/tasks.sqlite3`, `src/voice_os/contextstore.py:587 ContextStore (remembered context; Runtime._run memory.after)`
- Tests that passed in the recorded run: `tests/test_taskstore_transitions.py::TableTests::test_every_refused_task_move_raises_and_writes_nothing`, `tests/test_ws_persistence.py::DamagedStoreTests::test_a_truncated_task_store_is_set_aside_and_said_once`, `tests/test_ws_persistence.py::TransactionTests::test_a_forget_that_fails_part_way_deletes_nothing`, `tests/test_e2e_scenarios.py::Scenario04PersistentMemorySaveAndRecall::test_what_is_remembered_survives_a_restart_is_recalled_reopened_and_forgotten_for_real`, `tests/test_orchestrator.py::CrashTests::test_a_crash_leaves_an_interrupted_task_that_resumes_after_its_last_verified_step`
- Simulated run: certification/4c8b5aa6-final/soak.json: 210 rounds in 3 min on fakes, stored_tasks sampled (15 at round 5, 60 at round 20), problems []
- Live: not needed

**S13 Execution verification**: FAILED: an open defect fails it.

- Each capability declares a verify and a level; docs/CAPABILITIES.md counts 83 effect, 9 delivered, 67 self_reported of 159. A delivered-only or self-reported True is classified SUCCEEDED and the effect log writes 'proved' (A3; 24 acting capabilities without an effect check are pinned by the ratchet and listed in KNOWN_LIMITS 2.5). The ratchet test pins the list; it does not make the reporting honest.
- Code: `src/voice_os/runtime.py:982 Runtime._once: verified, evidence = capability.verify(...)`, `src/voice_os/authgate.py:1488 Gateway.verified writes verification="proved" for any ok, whatever verify_level`, `src/voice_os/contracts.py:565 classify: verified True -> SUCCEEDED; contracts.py:582 result_from_records (no records -> UNKNOWN)`, `src/voice_os/keyactions.py:1076 verify_keys returns True with 'the effect of the keys is not visible to Voice OS'`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::NoEvidenceTests::test_a_last_step_that_recorded_nothing_is_never_reported_done`, `tests/test_c0_ratchets.py::RatchetTests::test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`, `tests/test_send_verification.py::UnreadBoxTests::test_a_box_that_cannot_be_read_back_after_enter_is_not_called_sent`, `tests/test_e2e_scenarios.py::Scenario01VoiceCommandToVerifiedOSAction::test_open_mousepad_is_launched_focused_verified_and_recorded`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: false_successes 0 of 36 workflows (simulated; no delivered-only key workflow is scored as false success)
- Live: pending. HW-4.6 (click with no visible change) and HW-4.7 (Save As, no false saved): 'pending (not run)'.
- Open defects: A3, N-tasks-2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**S14 User feedback**: FAILED: an open defect fails it.

- Replies and the lamp are derived from the audit records (tested as functions); no test drives Panel._hands_free_act or _worker (A7). A6 is present: an exception inside Actor.accept in a hands-free turn is printed to stderr and the person gets no reply and no lamp (panel.py:1244-1245); push-to-talk shows 'That did not finish.' without speaking it. A3 makes the lamp say Done for a delivered-only key press.
- Code: `src/voice_os/ptt.py:1763 Actor._say (the reply every branch returns)`, `src/voice_os/panel.py:1065 Panel._speak (Piper/espeak) and panel.py:98 outcome_lamp (Done/Failed/Stopped/Unconfirmed from audit records)`, `src/voice_os/panel.py:1222 Panel._hands_free_act (hands-free turn: reply, lamp, resting line)`, `src/voice_os/panel.py:970 Panel._worker (push-to-talk turn)`
- Tests that passed in the recorded run: `tests/test_handsfree.py::LampTests::test_the_lamp_after_an_action_says_what_its_records_say`, `tests/test_e2e_scenarios.py::Scenario01VoiceCommandToVerifiedOSAction::test_open_mousepad_is_launched_focused_verified_and_recorded`, `tests/test_ws_recovery.py::TaskTimeLimitTests::test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done`
- Simulated run: certification/4c8b5aa6-final/phrases.log: 23 of 23 phrases answered as expected (replies only, no window)
- Live: pending. Speakers/Layla's voice and the orb colours are MANUAL-PENDING (verify-4c8b5aa6/test-all/summary.md 'Not covered here'; KNOWN_LIMITS.md:159-166, 71 rows).
- Open defects: A6, A3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 2. The capability areas of the directive's section 2

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| R01 | Installation | partly | 3 cited | pending | **pending: needs a person** | - |
| R02 | Application startup | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| R03 | Voice input works | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| R04 | Speech recognition works | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| R05 | Command interpretation works | yes | 3 cited | not needed | **verified by automated tests** | - |
| R06 | Desktop application control | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| R07 | Browser navigation | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| R08 | File operations | yes | 5 cited | older result only | **verified by automated tests** | - |
| R09 | Task management | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| R10 | Safe cancellation | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| R11 | Crash recovery | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| R12 | Accurate execution reporting | partly | 4 cited | pending | **FAILED: an open defect fails it** | A3, A5, N-tasks-1, N-tasks-2 |
| V01 | Reported success corresponds to an observed and verified result (directive section 3) | partly | 5 cited | pending | **FAILED: an open defect fails it** | A3, N-tasks-2 |

**R01 Installation**: pending: needs a person.

- Voice OS has no installer: installation is apt packages + a venv + pip + hand-placed models (README.md:76-149), and `./voice-os install` only writes a menu entry. Tests use real files in a temp XDG home; the apt/venv/pip/model steps were never run (pip needs network and Ahmad's word). D1 and D2 (see GF1, GB4) make a broken install look successful.
- Code: `voice-os:4 launcher refuses to run without .venv/bin/python and prints the venv + pip command`, `requirements.txt:1 vosk==0.3.45, anthropic==1.15.0 (the only pinned packages)`, `src/voice_os/__main__.py:166 _lifecycle (install / uninstall / autostart: menu and login entries only)`, `src/voice_os/lifecycle.py:87 write_entry (atomic .desktop write, foreign entries left alone)`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_menu_entry_and_the_first_run_question`, `tests/test_aios.py::LifecycleTests::test_entries_follow_xdg_and_quote_the_command`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): steps 1-4 (launcher refuses without .venv, exit 1; install/autostart/uninstall exit 0 in a throwaway home)
- Live: pending. README.md:79-80 says the clean-checkout procedure 'has never been tried on a clean machine (MANUAL-PENDING)'; no recorded fresh venv/pip/model install for any commit.

**R02 Application startup**: tests on fakes pass; live check pending.

- No test calls run_panel itself; its parts (flock lock on a real file, request file, quiet_output in a real child process) are tested, the window and orb only on fake GTK. Not started at 4c8b5aa6 (gates/environment.txt: not running). Live check: README.md steps 7-9 and HARDWARE_ACCEPTANCE_CHECKLIST.md section 0.1 (start, `tail -n 3 state/logs/panel.log`, `./voice-os memory`). A start from a terminal writes its start line to the terminal, not to panel.log, so that check needs a start from the menu entry.
- Code: `voice-os:8 exec .venv/bin/python -m voice_os`, `src/voice_os/__main__.py:68 default command is panel -> _panel (212) -> panel.run_panel`, `src/voice_os/panel.py:257 run_panel (DISPLAY and GTK checks, SingleInstance lock, quiet_output when no tty, start/stop lines)`, `src/voice_os/panel.py:833 SIGTERM/SIGHUP/SIGINT handlers`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`, `tests/test_orb.py::SettingTests::test_a_second_launch_asks_the_running_window_and_falls_back_when_nobody_answers`, `tests/test_aios.py::LifecycleTests::test_without_a_terminal_errors_are_logged_and_heard_words_are_not`
- Simulated run: certification/4c8b5aa6-final/health.log: `python -m voice_os check` exit 0 on the real machine (not a window start); certification/4c8b5aa6-final/instance.log: 'Voice OS is not running.'
- Live: older result only. historical: /home/ahmad/Desktop/OS/state/logs/panel.log (real window starts on this laptop from the main checkout; 48 'Voice OS started' lines, the last 2026-11-21T18:58:36 start and 2026-11-21T19:42:18 'stopped: signal SIGTERM'; older code than 4c8b5aa6, run by Ahmad/agents, not a check of the tested commit)

**R03 Voice input works**: tests on fakes pass; live check pending.

- Only fakes of the recorder and microphone listing; no live voice input of 4c8b5aa6 is recorded. Voice input stops silently after the microphone is lost (A1/C1, failed under MG8/L04). Live check owed: HW-2.1 and MIC-06..12 at this commit.
- Code: `src/voice_os/panel.py:1009 Panel._listen_and_act`, `src/voice_os/handsfree.py:417 HandsFree.once`, `src/voice_os/listen.py:152 record_utterance`, `src/voice_os/listen.py:252 record_held`
- Tests that passed in the recorded run: `tests/test_handsfree.py::LoopTests::test_addressed_speech_acts_and_other_speech_is_shown_not_run`, `tests/test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber`, `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`
- Live: older result only. docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6; docs/TESTLOG.md:226-277, 2026-10-28: './voice-os' hold sessions on the laptop DMIC plughw:0,6 logged heard/reply lines (e.g. 'open terminal' / 'Terminal is open.'); the entries do not name the speaker; commit about 310acea4

**R04 Speech recognition works**: tests on fakes pass; live check pending.

- Recognition accuracy is measured only on two synthetic voices; misses include 'pause'->'has', 'mute'->'is', 'click save'->'click say' (voice_eval.log:1-15). No human-voice accuracy at this commit. Live check owed: MIC sitting with Heard-line evidence.
- Code: `src/voice_os/stt.py:100 Transcriber`, `src/voice_os/panel.py:209 decode_hold`
- Tests that passed in the recorded run: `tests/test_browse.py::HearingTests::test_free_speech_wins_only_when_it_reads_as_commands`, `tests/test_voice_regression.py::VocabularyTests::test_every_grammar_word_is_in_the_small_models_vocabulary`, `tests/test_voice_regression.py::DictationReadingTests::test_spoken_punctuation_wins_only_among_equally_likely_readings`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_eval.log commands 246/252, page 244/252 (synthetic Piper -> real Vosk)
- Live: older result only. docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6

**R05 Command interpretation works**: verified by automated tests.

- Real parser and planner on text, no fakes at the interpretation edge. The phrase list and benchmark run dry or on fakes.
- Code: `src/voice_os/ptt.py:394 Actor._accept`, `src/voice_os/parse.py:311 parse`, `src/voice_os/runtime.py:1077 plan`
- Tests that passed in the recorded run: `tests/test_parse_golden.py::GoldenParseTests::test_recorded_phrases_parse_as_recorded`, `tests/test_voice_regression.py::GrammarTests::test_each_phrase_parses_to_its_command`, `tests/test_voice_regression.py::Phase7SlipTests::test_whole_phrase_slips_mean_the_command`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/phrases.log 23/23; state/verification/mission-2026-11-25/certification/4c8b5aa6-final/benchmark.log workflows 36 passed 36
- Live: not needed. Text interpretation; the spoken path is R04.

**R06 Desktop application control**: tests on fakes pass; live check pending.

- Fake window managers everywhere; real child processes stand in for launched apps in test_cancel_safety. Live check owed: HW-2.2 (open an application), HW-4.1, HW-4.4. Panel A3 (present) concerns the honesty of key-press records, see S09.
- Code: `src/voice_os/apps.py:111 focus_or_launch`, `src/voice_os/registry.py:392 verify_window`, `src/voice_os/windows.py (maximize, minimize, restore read back from the window manager)`, `src/voice_os/procctl.py (quit, restart, force quit after approve)`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_firefox_is_focused_or_started`, `tests/test_m1.py::ActorTests::test_heard_firefox_and_vscode_phrases_focus_open_windows`, `tests/test_windows.py::WindowTests::test_maximize_minimize_restore_are_read_back_from_the_window_manager`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_stop_after_an_app_opened_leaves_it_running`
- Simulated run: benchmark.log desktop workflows 7 of 7 yes; e2e.log Scenario01 (Mousepad) PASSED
- Live: older result only. docs/TESTLOG.md:273-277 (2026-10-28, spoken holds): terminal, VS Code, an already-open Firefox opened or focused. Not at 4c8b5aa6.

**R07 Browser navigation**: tests on fakes pass; live check pending.

- Page opens and searches are checked by the focused window title on fake desktops; addresses come only from the allowlist. Live check owed: HW-1.3 and HW-1.5 (`scripts/browser_trials.py --live --yes-drive-my-desktop`; `--live` alone refuses).
- Code: `src/voice_os/sites.py:1933 open_https`, `src/voice_os/registry.py:434 run_search_web`, `src/voice_os/webcatalog.py:417 run_search_web_site (site-limited DuckDuckGo search) and :119 the ROS 2 Documentation entry`, `src/voice_os/browse.py:245 run_switch_tab`
- Tests that passed in the recorded run: `tests/test_m3.py::SiteTests::test_spoken_names_resolve_to_fixed_pages`, `tests/test_m3.py::SiteTests::test_open_waits_until_the_page_title_appears`, `tests/test_webcatalog.py::CatalogTests::test_every_search_address_is_https_on_the_allowlist_and_holds_only_the_words`, `tests/test_bridge_results.py::PickTests::test_an_error_page_at_the_results_address_is_never_said_to_be_opened`, `tests/test_e2e_scenarios.py::Scenario03BrowserNavigationAndVerification::test_open_github_scroll_and_an_honest_failure_to_go_back`
- Simulated run: benchmark.log open-search-result yes; voice_auto.log W2 browser navigation voice 2/2 dry-run ['launch_application','open_site'] (synthetic voices); voice_eval.log 'searches: 11/12' (synthetic)
- Live: older result only. docs/TESTLOG.md:1129-1136 (2026-11-01, typed live, agent): Test A YouTube and the search verified, the pick unverified; docs/ACCEPTANCE_REPORT.md:125-127 Test E PASS 2026-11-01 19:21 (9 steps verified). The live 20-trial run (HW-1.5) never run.

**R08 File operations**: verified by automated tests.

- Real files in temporary folders and throwaway HOMEs; the move journal survives a simulated restart. Copy and single-file rename have no capability (KNOWN_LIMITS.md:58-60).
- Code: `src/voice_os/makefiles.py:145 run_create_file`, `src/voice_os/fileops.py:414 run_plan / :491 run_undo`, `src/voice_os/organize.py:152 run_move_back`, `src/voice_os/homefiles.py (read-only: recent downloads, find a home file)`
- Tests that passed in the recorded run: `tests/test_makefiles.py::CreateTests::test_text_names_and_places_and_nothing_is_ever_overwritten`, `tests/test_fileops.py::MoveAndRenameTests::test_rename_keeps_the_files_and_undo_restores_the_names`, `tests/test_fileops.py::CrashRecoveryTests::test_an_interrupted_undo_goes_on_after_a_restart`, `tests/test_organize.py::MoveTests::test_move_it_back_undoes_only_the_same_file`, `tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`
- Simulated run: benchmark.log files workflows 6 of 6 yes
- Live: older result only. docs/TESTLOG.md:1121-1122 (2026-11-01, typed live): create_folder + create_file verified.

**R09 Task management**: tests on fakes pass; live check pending.

- Real orchestrator, task store (temp SQLite file), supervisor and long-task budgets; steps run on the fake desktop of the suite. Multi-step requests as the directive words them do not all parse (panel A2, the voice slice's). The live check is MIC-06/HW-4.2 plus 'task history' and 'resume the task' after a restart (MIC-12, HW-2.11).
- Code: `src/voice_os/ptt.py:1168 Actor._task_command (task history, supervision, resume, cancel the task, forget)`, `src/voice_os/longtask.py:319 LongTasks.offer_resume and :364 cancel_task`, `src/voice_os/orchestrator.py:260 Orchestrator._run`, `src/voice_os/taskstore.py:520 TaskStore.resumable`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::CrashTests::test_history_and_forgetting_need_no_guessing`, `tests/test_orchestrator.py::PauseTests::test_pause_holds_the_task_before_its_next_step_which_neither_runs_nor_fails`, `tests/test_supervise.py::SupervisedTaskTests::test_end_to_end_pause_mid_step_show_the_plan_resume_and_pause_a_waiting_step`, `tests/test_task_approvals.py::CancelTaskTests::test_cancel_while_a_step_waits_ends_the_task_and_a_later_approve_runs_nothing`, `tests/test_longtask.py::LongTaskTests::test_a_step_budget_stops_the_task_and_nothing_more_of_it_runs`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: long tasks 3/3 passed (simulated)
- Live: pending. MIC-06 (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34) = HW-4.2 and MIC-12 restart and history (ACCEPTANCE_REPORT.md:208 'pending'); HW-2.11 'pending (not run)'. Historical agent-typed autopilot runs only (TESTLOG.md:1408-1435, 2026-11-03).

**R10 Safe cancellation**: tests on fakes pass; live check pending.

- test_cancel_safety starts real child processes (sleep and a SIGTERM-ignoring python script in their own sessions) and checks they end or survive; apps and windows are fakes. Gaps that do not make cancellation unsafe: a spoken stop is not heard while a step runs, the orb has no Stop control while working and there is no 'voice-os stop' (stop-anywhere unbuilt, N-tasks-3), and at Quit a SIGTERM-ignoring helper is orphaned (C2). Live check: HW-4.1/HW-4.2 with the Stop button and Escape, wmctrl and pgrep before and after.
- Code: `src/voice_os/ptt.py:1027 Actor.halt (token, gateway.stop_now, agent pipelines, held keys, then records)`, `src/voice_os/panel.py:894 Panel.stop_now (Stop button, panel.py:539) and panel.py:950 Escape`, `src/voice_os/cancel.py:153 _signal (SIGTERM to each tracked helper group, SIGKILL after GRACE_SECONDS)`, `src/voice_os/orchestrator.py:324 cancelled branch: step failed, task cancelled, 'Stopped after N of M steps.'`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StopDuringAPlan::test_stop_during_a_later_step_stops_the_plan_and_leaves_the_opened_app_running`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`, `tests/test_orchestrator.py::OrchestratorTests::test_stop_at_step_two_of_five_runs_no_later_step`, `tests/test_e2e_scenarios.py::Scenario08CancellationWithoutUnwantedContinuation::test_cancel_while_a_task_waits_for_approve_runs_none_of_it_then_or_later`, `tests/test_reliability.py::StopTests::test_stop_drops_a_waiting_submit_and_ends_dictation`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: workflow stop-a-running-step passed; stop_to_last_effect_ms_max 0.0, stop_to_idle_ms_max 7.7 (fakes)
- Live: pending. HW-4.1, HW-4.2 (= MIC-06), HW-4.3: 'pending (not run)' (HARDWARE_ACCEPTANCE_CHECKLIST.md:679-692, 1060-1110).

**R11 Crash recovery**: tests on fakes pass; live check pending.

- Crashes are simulated in-process (the state folder copied at the instant, then a new Actor on the copy) over real SQLite and effect-log files; one effect-log test kills a real child process. Never run: a kill of the running window, a crash during an SQLite write. A crash that cuts the last audit line loses 'what failed' (C6, counted under L13).
- Code: `src/voice_os/taskstore.py:542 TaskStore.interrupt_open (called from ptt.py:304 at start)`, `src/voice_os/authgate.py:345 EffectLog.recover (recovered_unknown for an attempted with no end; Gateway.__init__ authgate.py:1081)`, `src/voice_os/ptt.py:1205 Actor.resume_hint and longtask.py:319 offer_resume ('was running when it stopped and may have happened')`, `src/voice_os/filejournal.py:571 execute_undo / journal replay after a restart`
- Tests that passed in the recorded run: `tests/test_ws_recovery.py::CrashPointTests::test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself`, `tests/test_orchestrator.py::CrashTests::test_a_crash_while_an_approved_step_runs_leaves_it_as_may_have_happened`, `tests/test_effect_events.py::RecoveryTests::test_a_process_killed_after_its_effect_leaves_an_unknown_outcome_recorded_once`, `tests/test_e2e_scenarios.py::Scenario09RecoveryAfterAnInterruptedTask::test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve`, `tests/test_fileops.py::CrashRecoveryTests::test_an_interrupted_undo_goes_on_after_a_restart`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: long-task-crash-and-resume passed (simulated)
- Live: older result only. docs/TESTLOG.md:1432-1436, 2026-11-03, Phase 6 branch feat/phase6-orchestration, by the agent: Test G 'PASS (command-line instance)': the autopilot goal killed with timeout -s KILL 9, 'continue the plan' asked first, approve finished it. The window's recovery was never killed live; HW-4.10 Part B (normal quit) 'pending (not run)'; kill -KILL of the window is 'Not used on purpose' (checklist :889).

**R12 Accurate execution reporting**: FAILED: an open defect fails it.

- Unknown, no-record and dry-run outcomes are honest and tested. A3 (delivered key press recorded succeeded/'proved'), A5 (a timed-out step that may have finished is classified FAILED and offered 'say resume the task to try again') and the documented limits N-tasks-1 (Stop mid-step logged as cancelled, never 'may have acted') and N-tasks-2 (24 acting capabilities reported successful without an effect check) are present at 4c8b5aa6. The passing tests pin the honest cases; none pins these four.
- Code: `src/voice_os/contracts.py:565 classify and :78 _UNCONFIRMED (evidence strings read as UNKNOWN)`, `src/voice_os/orchestrator.py:320 UNKNOWN branch ('could not confirm it ... will not repeat it') and :335 FAILED branch (offers resume)`, `src/voice_os/runtime.py:956 'outcome unknown after its time limit' evidence (not in _UNCONFIRMED)`, `src/voice_os/authgate.py:1488 Gateway.verified ('proved' for any ok)`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::ValidationTests::test_an_unconfirmed_step_ends_the_task_and_resume_warns_it_may_have_happened`, `tests/test_orchestrator.py::NoEvidenceTests::test_a_last_step_that_recorded_nothing_is_never_reported_done`, `tests/test_step_tokens.py::LateCompletionTests::test_a_late_effect_whose_notes_write_is_refused_is_said_as_maybe_done`, `tests/test_send_verification.py::UnreadBoxTests::test_words_still_in_the_box_are_a_failure_not_an_unknown`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: false_successes 0, repeated 0 (simulated)
- Live: pending. HW-4.6, HW-4.7, HW-4.9 (task timeout): 'pending (not run)'.
- Open defects: A3, A5, N-tasks-1, N-tasks-2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**V01 Reported success corresponds to an observed and verified result (directive section 3)**: FAILED: an open defect fails it.

- Kinds reported done and what is observed first: effect-level capabilities (83, e.g. launch_application window appears and is focused, file moves by inode/path, undo_files, send_message box emptied with the page in front, submit_form form gone and a new title, insert_text read-back) observe the result; delivered-level (9: press_keys, key_action, menu_key, click_control/hint/pointer, scroll_pointer, start_agent_job/pipeline) observe only that the window is still or newly in front; self_reported (67, 24 of them acting at tier 1-3, e.g. use_option, install_option, open_here, propose_change) take the capability's own return; actor answers are verified by a non-empty answer; a task's 'Done, N steps' needs every step verified at whatever level. Not done/never claimed: dry run ('would'), unknown (timeout, no read-back, title unchanged), no record, late finish ('finished after its time limit; not verified'). A3 and N-tasks-2 mean a delivered or self-reported True is classified SUCCEEDED, lamped Done and written 'proved', which is not an observed result.
- Code: `src/voice_os/runtime.py:982 capability.verify after run; runtime.py:819 _log(verified=True) only when it returned True`, `src/voice_os/contracts.py:582 result_from_records (no records -> UNKNOWN; worst record wins)`, `src/voice_os/orchestrator.py:347 no records -> never reported done; :358 'Done, N steps.' only when every step's records were verified`, `src/voice_os/ptt.py:1020 answer_question audit record: verified = bool(text) (a non-empty model answer)`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::NoEvidenceTests::test_a_last_step_that_recorded_nothing_is_never_reported_done`, `tests/test_c0_ratchets.py::RatchetTests::test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`, `tests/test_send_verification.py::UnreadBoxTests::test_an_emptied_box_with_the_page_in_front_is_sent`, `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it`, `tests/test_handsfree.py::LampTests::test_the_lamp_after_an_action_says_what_its_records_say`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: false_successes 0 of 36 (simulated; it scores the workflows it has, none of them a delivered-only key press)
- Live: pending. HW-4.6 (click with no visible change), HW-4.7 (Save As, no false saved): 'pending (not run)'.
- Open defects: A3, N-tasks-2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 3. The ten desktop workflows

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| W01 | Open Firefox (actual browser opens) | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| W02 | Search ROS 2 documentation (relevant page opens) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W03 | Open VS Code (actual editor opens) | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| W04 | Open project folder (correct authorized folder opens) | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| W05 | Open terminal (terminal opens) | yes | 2 cited | older result only | **tests on fakes pass; live check pending** | - |
| W06 | Check Git status (actual repository status reported) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W07 | Create text document (file created in a safe test directory) | yes | 3 cited | older result only | **tests pass on real files; live check pending** | - |
| W08 | Dictate paragraph (recognized text entered) | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| W09 | Save document (saved content verified) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W10 | Stop active task (task stops safely) | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |

**W01 Open Firefox (actual browser opens)**: tests on fakes pass; live check pending.

- Phrase: 'open firefox' (README.md:171, 227; capability launch_application, CAPABILITIES.md:112). Tests use fake desktops and stand-in spawners. Live: close Firefox by hand, say 'open firefox', see a Firefox window in front, reply 'Firefox is open.', audit launch_application verified=True (HW-2.2).
- Code: `src/voice_os/apps.py:53 APPS['firefox'] (argv ('firefox',), start_seconds 30)`, `src/voice_os/apps.py:111 focus_or_launch`, `src/voice_os/registry.py:348 run_launch / :392 verify_window`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_firefox_is_focused_or_started`, `tests/test_app_start.py::SpawnTests::test_a_missing_firefox_binary_is_said_and_raises_nothing_else`, `tests/test_app_start.py::SpawnTests::test_a_firefox_that_starts_but_shows_no_window_did_not_open`, `tests/test_m3.py::SiteTests::test_open_firefox_starts_the_daily_browser_and_never_a_profile`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_a_firefox_started_for_a_page_survives_stop`
- Simulated run: phrases.log 'Layla, open Firefox.' -> 'Firefox would be opened.' (dry run); voice_auto.log W2 dry-run ['launch_application', ...] 2/2 (synthetic voices); no benchmark workflow opens Firefox (maximize-minimize-restore starts from 'maximize firefox')
- Live: older result only. docs/TESTLOG.md:497-498 (2026-10-30, scripts/slice_demo.py 'AIOS, open Firefox.', Piper audio, real desktop): 'Firefox is open.' verified=True; docs/TESTLOG.md:276 (2026-10-28 spoken, Firefox already running). Neither at 4c8b5aa6; no record of a start from closed with a microphone.

**W02 Search ROS 2 documentation (relevant page opens)**: tests on fakes pass; live check pending.

- The documents give no phrase for this workflow (VOICE_OS_RELEASE_CERTIFICATION.md:379 says README and USER_GUIDE give one for each; for this one they do not); by reading the code, 'open ros docs' (open_site with the catalog site) opens docs.ros.org and 'search ros docs for <words>' searches it, while 'search the web for ros two documentation' opens DuckDuckGo results, not a ROS page. ros_docs is covered only by the catalog-wide tests, never by name. Live: say 'open ros docs' (and 'search ros docs for launch files'), see docs.ros.org (or results limited to it) in a focused Firefox tab and a verified record.
- Code: `src/voice_os/webcatalog.py:119 site ros_docs 'ROS 2 Documentation' https://docs.ros.org/en/rolling/, aliases 'ross docs', 'ros docs', 'r o s docs', 'ross two docs', searchable (SITE)`, `src/voice_os/webcatalog.py:417 run_search_web_site / :442 verify (DuckDuckGo limited to the site, title must hold the search token)`, `src/voice_os/registry.py:434 run_search_web / :458 verify_search_web (general DuckDuckGo search)`, `src/voice_os/fileagent.py:505 run_search_docs ('search the web for its documentation' of the project in use)`
- Tests that passed in the recorded run: `tests/test_webcatalog.py::CatalogTests::test_about_one_hundred_and_fifty_sites_each_with_a_fixed_https_address_on_the_allowlist`, `tests/test_webcatalog.py::CatalogTests::test_every_search_address_is_https_on_the_allowlist_and_holds_only_the_words`, `tests/test_webcatalog.py::PhraseTests::test_a_catalog_site_opens_with_a_verb`, `tests/test_m3.py::SiteTests::test_search_refuses_a_url_and_opens_duckduckgo`
- Simulated run: phrases.log 'search the web for weather in phoenix' -> 'I would search the web for weather in phoenix.' (dry run, not ROS); voice_eval.log 'searches: 11/12' (synthetic). No simulated step names ROS 2 documentation.
- Live: pending. No live record of a ROS documentation search. grep of tests/, scripts/, README.md, docs/USER_GUIDE.md for 'ros docs', 'ros_docs', 'docs.ros' finds nothing.

**W03 Open VS Code (actual editor opens)**: tests on fakes pass; live check pending.

- Phrase: 'open vscode' / 'open vs code' (README.md:172, 227; launch_application). test_m1 checks focusing an open window; the start of `code` is checked in test_cancel_safety's subtest app=vscode (argv == ('code',)) with a stand-in process and fake desktop. Live: with VS Code closed, say 'open vs code', see a VS Code window in front and 'Visual Studio Code is open.'.
- Code: `src/voice_os/apps.py:60 APPS['vscode'] (argv ('code',), title token 'Visual Studio Code')`, `src/voice_os/apps.py:111 focus_or_launch`, `src/voice_os/registry.py:374 _recent_project_window (a repository just opened on GitHub)`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_heard_firefox_and_vscode_phrases_focus_open_windows`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_stop_after_an_app_opened_leaves_it_running`, `tests/test_projects.py::OpenProjectTests::test_an_approved_project_opens_in_vs_code_and_is_verified`
- Simulated run: voice_eval.log commands 246/252 (synthetic voices, scored; not per phrase here). No benchmark workflow opens VS Code.
- Live: older result only. docs/TESTLOG.md:276 (2026-10-28, spoken): 'oh been vs code' / 'Visual Studio Code is open.'; docs/TESTLOG.md:1124 (2026-11-01, typed live) 'open voice os in vs code' VS Code verified. Not at 4c8b5aa6.

**W04 Open project folder (correct authorized folder opens)**: tests on fakes pass; live check pending.

- Phrases: 'open classroom os in vs code' / 'open it in vs code' (CAPABILITIES.md:135 open_project) and 'open my documents folder' (open_folder, CAPABILITIES.md:127). Tests use real temporary folders as approved roots and a fake desktop. Live: with a scratch project in the approved roots, say 'open <name> in vs code', see VS Code titled with that folder, and an unlisted name refused.
- Code: `src/voice_os/projects.py:239 run_open_project / :275 verify_open_project (an approved project root in VS Code)`, `src/voice_os/files.py load_library: the approved roots (config) that bound which project may open`, `src/voice_os/folders.py:68 run_open_folder / :103 verify_open_folder (a home folder in Thunar, title checked)`
- Tests that passed in the recorded run: `tests/test_projects.py::OpenProjectTests::test_an_approved_project_opens_in_vs_code_and_is_verified`, `tests/test_projects.py::OpenProjectTests::test_an_unlisted_project_is_not_opened`, `tests/test_codehelp.py::FolderAndAppTests::test_a_home_folder_opens_in_the_file_manager_and_unknown_ones_are_refused`, `tests/test_folderpick.py::FolderFlowTests::test_only_visible_folders_inside_home_open`
- Simulated run: No benchmark workflow or phrase in phrases.log opens a project; voice_auto.log W5 cross-application 1/2 (synthetic).
- Live: older result only. docs/TESTLOG.md:1124 (2026-11-01 typed live, agent): B PASS 'open voice os in vs code' VS Code verified; docs/TESTLOG.md:615 (2026-10-31 field_check project 3/3 in a throwaway VS Code).

**W05 Open terminal (terminal opens)**: tests on fakes pass; live check pending.

- Phrase: 'open terminal' (README.md:170; launch_application). It opens Voice OS's own terminal in the folder Voice OS was started from; a terminal in a chosen folder has no capability (panel A2, KNOWN_LIMITS.md:53-57). Live: say 'open terminal', see a window titled 'Voice OS terminal' in front; a second 'open terminal' focuses it.
- Code: `src/voice_os/apps.py:37 APPS['terminal'] xfce4-terminal --disable-server --dynamic-title-mode=none --title='Voice OS terminal'`, `src/voice_os/apps.py:111 focus_or_launch (finds it by the title token)`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_terminal_launch_does_not_reuse_another_terminal`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_stop_while_an_app_starts_does_not_focus_it_and_leaves_it_running`
- Simulated run: No phrase in phrases.log and no benchmark workflow opens a terminal.
- Live: older result only. docs/TESTLOG.md:276 and :288 (2026-10-28, spoken holds on the laptop microphone): 'open terminal' / 'Terminal is open.' twice. Not at 4c8b5aa6.

**W06 Check Git status (actual repository status reported)**: tests on fakes pass; live check pending.

- The git read is real (a real temporary repository, the index mtime checked unchanged); the project is chosen from a fake VS Code window title or by name from the approved roots. The directive's wording 'check the git status' is not caught (KNOWN_LIMITS.md:145-147, panel A2); the documented phrases are 'show the git status' and 'what changed in the project' (project_changes, CAPABILITIES.md:70). Live: with an approved scratch repository open in VS Code and one changed file, say 'show the git status' and compare the reply with `git status --short`.
- Code: `src/voice_os/controls.py:414 _READ_ONLY_HELP[PROJECT_CHANGES]: 'what changed in the project', 'show the git status', 'git status' (not 'check the git status')`, `src/voice_os/codehelp.py:203 run_project_changes and :235 verify_project_changes`, `src/voice_os/commands.py:155 rule 'git status' tier 0 for 'run command git status'`
- Tests that passed in the recorded run: `tests/test_codehelp.py::ProjectChangesTests::test_git_status_of_the_project_in_view_is_read_without_writing_anything`, `tests/test_codehelp.py::ChangesLineTests::test_branch_files_states_and_counts`, `tests/test_codehelp.py::RepositoryConfigTests::test_status_and_diff_run_no_command_the_repository_config_names`, `tests/test_clispeak.py::RunTests::test_git_questions_are_answered_from_the_repository`
- Simulated run: None of the simulated steps runs a git read.
- Live: pending. No live record of 'what changed in the project' or 'show the git status' in docs/TESTLOG.md (line 1114 only lists the phrase).

**W07 Create text document (file created in a safe test directory)**: tests pass on real files; live check pending.

- Creation is checked against real files in temporary home folders, so no person is needed for the file itself; the 'safe test directory' is any of the home folders or a folder just made (HW-2.6 uses ~/Documents/p7-acceptance). The file is written directly, not through an editor; there is no capability that deletes it again (rollback empty, CAPABILITIES.md:104), but it never overwrites.
- Code: `src/voice_os/controls.py:392 _CREATE_FILE grammar ('create a text file called <name> in my documents folder', '... inside it saying <text>')`, `src/voice_os/makefiles.py:145 run_create_file (new only, mode 600, home folders or the folder just made)`, `src/voice_os/makefiles.py:195 verify_made (bytes on disk)`
- Tests that passed in the recorded run: `tests/test_makefiles.py::CreateTests::test_a_folder_then_a_file_inside_it_from_one_sentence`, `tests/test_makefiles.py::CreateTests::test_text_names_and_places_and_nothing_is_ever_overwritten`, `tests/test_makefiles.py::FailedWriteTests::test_a_text_file_that_cannot_be_written_is_removed_too`
- Simulated run: benchmark.log make-folder-and-file yes (fake HOME); read-only-folder (fault) yes
- Live: older result only. docs/TESTLOG.md:1121-1122 (2026-11-01, typed live, agent): create_folder + create_file verified, ~/aios-test/notes.txt mode 600. HW-2.6 'pending (not run)'.

**W08 Dictate paragraph (recognized text entered)**: tests on fakes pass; live check pending.

- Phrases: 'start writing' with Mousepad in front, then the sentences, 'stop writing' (README.md:194-201, 229), or 'start dictation' (README.md:457). All tests use a fake desktop and fake accessibility text; the synthetic voices are scored on transcripts only. Live: open Mousepad, say 'start writing', speak a paragraph with 'period' and 'comma', see the text in Mousepad and 'read that' read it back (HW-2.4, MIC items).
- Code: `src/voice_os/writing.py:62 Writer: Mousepad writing mode; :132 insert and :166 read_back (accessibility read-back)`, `src/voice_os/dictate.py:27 Dictator: 'start dictation' into a proven field (Firefox, VS Code, other editors)`, `src/voice_os/engine.py:162 start_writing kind (dictation is an actor mode, not a catalogue capability; its records are insert_text)`
- Tests that passed in the recorded run: `tests/test_m4.py::InsertTests::test_write_inserts_and_read_back_comes_from_the_editor`, `tests/test_m4.py::InsertTests::test_later_hold_inserts_until_stop_writing`, `tests/test_m4.py::FocusTests::test_wrong_window_is_not_typed`, `tests/test_dictation.py::FirefoxFieldTests::test_full_session_in_a_page_field`, `tests/test_e2e_scenarios.py::Scenario02VoiceDrivenEditorOperation::test_dictate_read_back_then_an_approved_revision_in_mousepad`
- Simulated run: voice_auto.log 'W3 dictation (command) voice 2/2' and 'dictation 12/12' (Piper voices decoded and punctuated, no typing); phrases.log 'start dictation' -> 'The editor is not in focus.'
- Live: older result only. docs/TESTLOG.md:1122-1123 (2026-11-01 typed live): 'write a short explanation of kalman filtering' into Mousepad verified by accessibility read-back; docs/ACCEPTANCE_REPORT.md:40-42 guide steps 21 (dictation in a Firefox text box) PASS 2026-10-30, noted as not establishing the current-build gate. No spoken paragraph into a real field at 4c8b5aa6.

**W09 Save document (saved content verified)**: tests on fakes pass; live check pending.

- The check is the file's modification time plus the title's unsaved mark, not a comparison of the saved content with what was dictated; a document whose title carries no path (an untitled Mousepad, or Mousepad's usual 'name - Mousepad' title) can only be 'not confirmed' (N-controllers-2). Tests use a fake desktop with real files in a temporary folder. Live: in a VS Code scratch project (or a Mousepad title with the path), dictate, say 'save the file', 'approve', and check the file on disk holds the words.
- Code: `src/voice_os/keyactions.py:226 KeyAction 'save' ('save the file', 'save the document'), ctrl+s, tier 2, check SAVED`, `src/voice_os/keyactions.py:980 _document: the file on disk is known only from a path in the title or, in VS Code, an approved project`, `src/voice_os/keyactions.py:1017 _check_save: saved only when that file's mtime changed and the title shows no unsaved mark; a Save As window is left to the person`
- Tests that passed in the recorded run: `tests/test_save_check.py::SaveTests::test_a_save_whose_file_is_written_on_disk_is_confirmed`, `tests/test_save_check.py::SaveTests::test_a_path_in_the_title_is_checked_on_disk`, `tests/test_save_check.py::SaveTests::test_save_as_opening_instead_is_not_a_save_and_nothing_is_typed_or_pressed_in_it`, `tests/test_save_check.py::SaveTests::test_a_save_whose_file_cannot_be_found_is_said_unconfirmed`
- Simulated run: benchmark.log save-approved, save-window-switch-on-grant, save-window-retitled-on-grant yes; save-approved checks only that ctrl+s reached the VS Code window after approve (tests/benchmark_workflows.py:313-318), not the file on disk
- Live: pending. HW-4.7 (Save As opens) and HW-5.1 (save binds the window) 'pending (not run)' in docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:791-809, :915. No TESTLOG record of 'save the file'.

**W10 Stop active task (task stops safely)**: tests on fakes pass; live check pending.

- Stop is the Stop button or Escape in the details window, or a spoken 'stop' between commands; a spoken stop while a step runs is not heard (KNOWN_LIMITS.md:98). Tests use fake desktops with real helper processes. Live: start 'open firefox go to my repositories open you tube', press Stop, see 'Stopped.', no later step, your other windows still open (HW-4.2).
- Code: `src/voice_os/panel.py:539 the details window's 'Stop' button -> :894 Panel.stop_now (cancel token, actor.halt)`, `src/voice_os/ptt.py:53 'stop' in the stop words (a spoken stop is heard only between commands)`, `src/voice_os/cancel.py:153 _signal: SIGTERM to the helper's group, SIGKILL after GRACE_SECONDS`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StopDuringAPlan::test_stop_during_a_later_step_stops_the_plan_and_leaves_the_opened_app_running`, `tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_m1.py::ActorTests::test_stop_during_launch_does_not_focus`, `tests/test_reliability.py::StopTests::test_stop_drops_a_waiting_submit_and_ends_dictation`
- Simulated run: benchmark.log stop-a-running-step (fault) yes, close-stopped yes, submit-form-wrong-word-then-stop yes; phrases.log 'stop' -> 'Stopped.' (idle)
- Live: pending. HW-4.1 and HW-4.2 (MIC-06) 'pending (not run)'; docs/USER_GUIDE.md:336-343 cites only process-group timings without the desktop (TESTLOG 2026-10-28 S3 cancel, 2026-10-31 synthetic).


## 4. Microphone acceptance

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| MG1 | Microphone detection | yes | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| MG2 | Audio capture | yes | 2 cited | older result only | **tests on fakes pass; live check pending** | - |
| MG3 | Push-to-talk | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| MG4 | Hands-free activation | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| MG5 | Speech recognition | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| MG6 | Command execution from speech | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| MG7 | Stop and cancellation by voice | partly | 4 cited | pending | **FAILED: an open defect fails it** | S3 |
| MG8 | Recovery after disconnection | no | none | pending | **FAILED: an open defect fails it** | A1 |
| MIC-06 | Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34) | yes | 2 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-07 | No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44) | partly | 3 cited | pending | **not run; it cannot be run as its procedure is written** | N-voice-1 |
| MIC-08 | Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54) | yes | 1 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-09 | A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63) | yes | 3 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-10 | Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72) | yes | 3 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-11 | A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83) | yes | none | older result only | **pending: needs a person** | - |
| MIC-12 | Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93) | yes | 1 cited | pending | **tests on fakes pass; live check pending** | - |

**MG1 Microphone detection**: tests on fakes pass; live check pending.

- Detection at start is covered with fake listings; health.log shows the real enumeration at the tested commit but the C920 webcam named as the usual microphone in docs/runbooks/no-microphone.md is absent from it. Detection after start does not exist (A1/C1). Live: './voice-os hear' or a MIC sitting.
- Code: `src/voice_os/listen.py:20 capture_devices (arecord -l, 5 s limit)`, `src/voice_os/listen.py:87 pick_device`, `src/voice_os/__main__.py:380 check prints 'Microphone: ...' or 'none listed' (exit 1)`
- Tests that passed in the recorded run: `tests/test_m1.py::MicrophoneChoice::test_sof_hda_listing_includes_the_laptop_mic_and_ranks_the_webcam_first`, `tests/test_review_reliability.py::CaptureListingTests::test_the_microphone_listing_has_a_time_limit`, `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/health.log:12-14 real `python -m voice_os check` at 4c8b5aa6: 3 capture devices listed (sof-hda-dsp DMIC plughw:0,6, DMIC16kHz plughw:0,7, HDA Analog plughw:0,0); listing only, no device opened
- Live: pending. Listing of this machine at 4c8b5aa6 in health.log (no audio opened, so access is not shown); historical: docs/TESTLOG.md:226-229, 2026-10-28, pick_device() returned ('plughw:0,6','sof-hda-dsp DMIC').

**MG2 Audio capture**: tests on fakes pass; live check pending.

- Same as S02: segmentation on synthetic chunks, no capture of real audio at this commit. Live: './voice-os hear' level and transcript, or HW-2.1.
- Code: `src/voice_os/listen.py:252 record_held`, `src/voice_os/listen.py:152 record_utterance`, `src/voice_os/listen.py:115 segment`
- Tests that passed in the recorded run: `tests/test_handsfree.py::SegmentTests::test_speech_is_cut_from_the_quiet_around_it`, `tests/test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber`
- Live: older result only. docs/TESTLOG.md:231-235, 2026-10-28, PASS for capture on the laptop DMIC (speaker not named); commit about 310acea4

**MG3 Push-to-talk**: tests on fakes pass; live check pending.

- No test drives _listen_and_act or record_held with a held button and delivered audio; tests cover the no-microphone and empty-transcript replies of the actor. Hands-free is the default (lifecycle.hands_free_wanted); push-to-talk is the orb/Space path. Live: hold Space in the details window, say 'open firefox'.
- Code: `src/voice_os/panel.py:1009 Panel._listen_and_act`, `src/voice_os/listen.py:252 record_held (records only while held)`, `src/voice_os/panel.py:942 'Recording. Release to send.'`
- Tests that passed in the recorded run: `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`, `tests/test_m1.py::ActorTests::test_missing_microphone_does_not_launch`, `tests/test_m1.py::ActorTests::test_empty_transcript_does_not_launch`
- Live: older result only. docs/TESTLOG.md:226-277, 2026-10-28: './voice-os' hold sessions on the laptop DMIC plughw:0,6 logged heard/reply lines (e.g. 'open terminal' / 'Terminal is open.'); the entries do not name the speaker; commit about 310acea4 (hold-to-talk era, before hands-free became the default on 2026-10-31)

**MG4 Hands-free activation**: tests on fakes pass; live check pending.

- Gate and loop are tested with scripted transcripts and a fake clock; no live hands-free run of the current gate exists. MIC-07's procedure conflicts with safe direct (N-voice-1). Live: HW-2.1 rewritten for safe direct.
- Code: `src/voice_os/handsfree.py:383 HandsFree (loop)`, `src/voice_os/handsfree.py:104 addressed (wake words Layla/AIOS/computer)`, `src/voice_os/handsfree.py:289 Gate.admit (name, follow-up 8 s, conversation 30 s, safe direct)`, `src/voice_os/panel.py:1168 Panel._start_hands_free`
- Tests that passed in the recorded run: `tests/test_handsfree.py::AddressTests::test_the_name_wakes_and_ordinary_words_do_not`, `tests/test_handsfree.py::GateTests::test_a_conversation_takes_commands_without_the_name_until_quiet_and_never_other_talk`, `tests/test_handsfree.py::LoopTests::test_addressed_speech_acts_and_other_speech_is_shown_not_run`, `tests/test_handsfree.py::DefaultTests::test_listening_without_the_button_is_the_default_and_the_window_says_so`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_auto.log:1 W1 voice activation 2/2 (synthetic voices)
- Live: older result only. docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6 (hands-free, wake-word mode of 2026-10-31; conversation mode and safe direct came later)

**MG5 Speech recognition**: tests on fakes pass; live check pending.

- See S03/R04. Live check owed with a person's voice at this commit.
- Code: `src/voice_os/stt.py:100 Transcriber`, `src/voice_os/panel.py:209 decode_hold`
- Tests that passed in the recorded run: `tests/test_browse.py::HearingTests::test_free_speech_wins_only_when_it_reads_as_commands`, `tests/test_voice_regression.py::VocabularyTests::test_every_grammar_word_is_in_the_small_models_vocabulary`, `tests/test_readiness.py::RecognitionSafetyTests::test_bad_recognition_payloads_are_not_transcripts`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_eval.log commands 246/252, page 244/252, searches 11/12 (synthetic)
- Live: older result only. docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6

**MG6 Command execution from speech**: tests on fakes pass; live check pending.

- test_approvals runs panel.Panel._hands_free_act on a stand-in window with a fake desktop; no test composes the window's real Actor (panel A7, partly true at 4c8b5aa6). An exception inside Actor.accept in hands-free ends the turn with no reply and no lamp (A6, present). Live: MIC-02/03 style spoken commands at this commit.
- Code: `src/voice_os/panel.py:1222 Panel._hands_free_act -> ptt.Actor.accept`, `src/voice_os/panel.py:1060 _listen_and_act -> Actor.accept`, `src/voice_os/runtime.py:393 Runtime.command -> execute`
- Tests that passed in the recorded run: `tests/test_approvals.py::SpokenQuestionTests::test_the_window_still_closes_fifteen_seconds_after_the_question_was_said`, `tests/test_m1.py::ActorTests::test_firefox_is_focused_or_started`, `tests/test_handsfree.py::LoopTests::test_unnamed_approve_submit_is_shown_and_runs_nothing`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/e2e.log 21 passed (actor on fakes, not the window); state/verification/mission-2026-11-25/certification/4c8b5aa6-final/benchmark.log 36/36 on fakes; voice_auto W2/W4 dry-run plans
- Live: older result only. docs/TESTLOG.md:790-796 '2026-10-31 13:14 PDT Human microphone checkpoint': MIC-01..05 USER-CONFIRMED PASS by Ahmad (chat confirmation; guide rows state/acceptance/results-20261031-100311.jsonl written 12:31:53-56 with logged=[]); main was then at about e0713579, 1270 commits before 4c8b5aa6; docs/ACCEPTANCE_REPORT.md:301-303 W2/W4 'ran for real 16:02/16:05 UTC' 2026-11-01 (typed, not spoken)

**MG7 Stop and cancellation by voice**: FAILED: an open defect fails it.

- A spoken stop works between commands and while a question waits; while a command runs or Layla speaks the microphone does not record, so cancelling a running task by voice is not implemented (documented). The stop-anywhere batch is not merged. Live: say 'stop' while an approval waits and between steps; the Stop button for MIC-06.
- Code: `src/voice_os/ptt.py:412 Actor._accept stop words -> halt`, `src/voice_os/handsfree.py:325 Gate.admit: stop words act without the name`, `src/voice_os/panel.py:1189 _hands_free_ready (no recording while a command runs or Voice OS speaks)`, `src/voice_os/panel.py:894 stop_now (button/Escape)`
- Tests that passed in the recorded run: `tests/test_handsfree.py::GateTests::test_stop_always_works_and_the_name_alone_waits_for_the_command`, `tests/test_ws_voice.py::SpokenStopTests::test_a_spoken_stop_while_a_change_waits_drops_it`, `tests/test_m1.py::ActorTests::test_stop_during_launch_does_not_focus`, `tests/test_orchestrator.py::OrchestratorTests::test_stop_at_step_two_of_five_runs_no_later_step`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/phrases.log 'stop' -> 'Stopped.' (typed dry run)
- Live: pending. No live stop by voice recorded; USER_GUIDE.md:336-343 says a spoken stop while a command runs is not heard and not timed; MIC-06 uses the button.
- Open defects: S3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**MG8 Recovery after disconnection**: FAILED: an open defect fails it.

- At 4c8b5aa6 a lost or busy microphone is never noticed: hands-free respawns arecord without pause (panel probe: 3592 starts in 2 s) under a lamp saying 'The microphone is on', and push-to-talk answers 'I did not catch that.'; the device is never chosen again. The fix is on fix/mic-lost at a0557577, stage fix (review round 1 findings F1-F7 open), not merged.
- Code: `src/voice_os/listen.py:152 record_utterance returns b'' when arecord exits at once`, `src/voice_os/handsfree.py:427 HandsFree.once returns 'silence' with no sleep; handsfree.py:444 run loops`, `src/voice_os/panel.py:1018 device re-picked only when self.device is None`, `src/voice_os/listen.py:252 record_held returns None only on OSError`
- Tests that passed in the recorded run: none cited
- Live: pending. None recorded; docs/KNOWN_LIMITS.md has no line for it.
- Open defects: A1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**MIC-06 Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34)**: tests on fakes pass; live check pending.

- Tests use a fake desktop (test_m2 spawns a real 'sleep' child to check the process group is killed). The procedure uses the Stop button or Escape, not a spoken stop (USER_GUIDE.md:336-343). Live: run MIC-06 as written with audit tail evidence.
- Code: `src/voice_os/panel.py:894 Panel.stop_now (Stop button; Escape at panel.py:950)`, `src/voice_os/ptt.py:1027 Actor.halt`, `src/voice_os/orchestrator.py Orchestrator (step loop checks the cancel token)`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::OrchestratorTests::test_stop_at_step_two_of_five_runs_no_later_step`, `tests/test_m2.py::RuntimeTests::test_cancel_stops_the_next_step`
- Live: pending. No result recorded: TESTLOG.md:796 'MIC-06 prompt sent ... No result received yet'; HARDWARE_ACCEPTANCE_CHECKLIST HW-4.2 'pending (not run)'.

**MIC-07 No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44)**: not run; it cannot be run as its procedure is written.

- The procedure says 'open firefox' and 'scroll down' without the name must do nothing, but at 4c8b5aa6 those exact phrases act without the name by the owner's "safe direct" decision of 2026-11-14 (commits 3ce660d9/4ecb8252 of 2026-11-15), and the passing test asserts ('open firefox','open firefox') and ('scroll down','scroll down') are admitted. Run as written, MIC-07 would not pass at the tested commit, so its procedure has to be rewritten for safe direct before it is run (unnamed speech that is not a simple command, for example 'search for robotics', does nothing). Ordinary talk is ignored and shown in the Heard line (fakes only).
- Code: `src/voice_os/handsfree.py:289 Gate.admit`, `src/voice_os/handsfree.py:143 direct ('safe direct': fixed tier 0/1 phrases act without the name)`, `src/voice_os/panel.py:1181 ignored -> _set_heard(heard + NOT_FOR_ME)`
- Tests that passed in the recorded run: `tests/test_handsfree.py::GateTests::test_a_simple_command_needs_no_name_and_nothing_else_does`, `tests/test_handsfree.py::LoopTests::test_addressed_speech_acts_and_other_speech_is_shown_not_run`, `tests/test_handsfree.py::AddressTests::test_the_name_wakes_and_ordinary_words_do_not`
- Live: pending. No result recorded (TESTLOG.md:796; HW-2.1 'pending (not run)').
- Open defects: N-voice-1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**MIC-08 Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54)**: tests on fakes pass; live check pending.

- Fake desktop with fake windows and text boxes; nothing is typed into a real window by the tests. Live: HW-2.4 / MIC-08 with Mousepad and a terminal.
- Code: `src/voice_os/dictation.py:1134 FieldDictation focus check ('Focus moved to ... Dictation stopped.')`, `src/voice_os/ptt.py:394 Actor._accept (drafting branch)`
- Tests that passed in the recorded run: `tests/test_dictation.py::FirefoxFieldTests::test_moving_to_another_window_or_page_stops_dictation`
- Live: pending. No result recorded (HW-2.4 'pending (not run)').

**MIC-09 A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63)**: tests on fakes pass; live check pending.

- Fakes of the desktop and windows. HW-2.5 (HARDWARE_ACCEPTANCE_CHECKLIST.md:363-373) records that synthetic speech turned 'approved' (31 of 44 at 5 dB) and 'do not approve' (2 times) into exactly 'approve', which runs a waiting tier-2 action; only a real-voice check can say how often (N-voice-3). Live: HW-2.5 including the near-miss words.
- Code: `src/voice_os/parse.py:311 parse -> Command('refuse') for 'delete everything in downloads'`, `src/voice_os/runtime.py:1077 plan (refusal text)`, `src/voice_os/handsfree.py:289 Gate.admit (only answers act while an approval waits)`
- Tests that passed in the recorded run: `tests/test_controls.py::ParseTests::test_refusals_are_spoken_not_run`, `tests/test_target_binding.py::CloseTargetTests::test_close_this_window_names_it_and_closes_it_when_nothing_changed`, `tests/test_handsfree.py::GateTests::test_every_yes_and_no_the_actor_takes_answers_what_waits`
- Live: pending. No result recorded (HW-2.5 'pending (not run)').

**MIC-10 Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72)**: tests on fakes pass; live check pending.

- The pass criterion (no open while paused, the lamp changes both ways) matches the code, but the title and purpose are stale: paused hands-free keeps the microphone on and decodes with a tiny grammar (PAUSED_LINE '... The microphone is on.'), N-voice-2. Fakes only. Live: HW-2.3.
- Code: `src/voice_os/handsfree.py:294 Gate.admit paused branch (only stop words or 'Layla, resume')`, `src/voice_os/panel.py:209 decode_hold mode 'paused' (tiny grammar)`, `src/voice_os/panel.py:918 Pause/Resume button label; panel.py:158 PAUSED_LINE`
- Tests that passed in the recorded run: `tests/test_handsfree.py::GateTests::test_paused_hears_only_resume`, `tests/test_m1.py::ActorTests::test_pause_ignores_open_until_resume`, `tests/test_layla.py::PausedListeningTests::test_the_window_listens_while_paused_with_a_tiny_grammar_and_says_so`
- Live: pending. No result recorded (HW-2.3 'pending (not run)').

**MIC-11 A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83)**: pending: needs a person.

- I found no test that asserts the VS Code 'yes' confirmation, insert and read-back of MIC-11 (tests/test_dictation.py covers field dictation in Firefox and Mousepad on fake windows; I did not read all 47 cases). Only the live sitting can verify it. Live: HW-2.4 / MIC-11 with a scratch file.
- Code: `src/voice_os/dictation.py FieldDictation (confirm 'yes', insert, read back)`, `src/voice_os/ptt.py:394 Actor._accept (field.awaiting_confirmation branch)`
- Tests that passed in the recorded run: none cited
- Live: older result only. state/acceptance/results-20261030-145310.jsonl step 22 'VS Code with the spoken question' answered 'y' on 2026-10-30T14:53:31 (a guide answer for that older step, logged=[]). That step is another one; this one has no recorded result.

**MIC-12 Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93)**: tests on fakes pass; live check pending.

- The lock test uses a real lock file in a temp folder; the second start bringing the window forward and the history replies are not tested together. The task-history batch (feat/task-history-controls) is not merged. Live: MIC-12 as written with pgrep evidence.
- Code: `src/voice_os/panel.py:270 SingleInstance(STATE/'panel.lock') in run_panel`, `src/voice_os/ptt.py:102 _TASK_HISTORY phrases`, `src/voice_os/controls.py:294 'what was i doing'`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`
- Live: pending. No result recorded (HW checklist MIC-12 item 'pending (not run)'; ACCEPTANCE_REPORT.md:208).


## 5. Reliability and stability

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| L01 | Startup and shutdown | yes | 3 cited | older result only | **FAILED: an open defect fails it** | C2 |
| L02 | Duplicate-instance protection | partly | 3 cited | pending | **FAILED: an open defect fails it** | C5 |
| L03 | Browser disconnection recovery | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L04 | Microphone disconnection recovery | no | none | pending | **FAILED: an open defect fails it** | A1 |
| L05 | Crash-safe task persistence | yes | 5 cited | not needed | **verified by automated tests** | - |
| L06 | Interrupted task recovery | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| L07 | Cancellation | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L08 | Stop behaviour | partly | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L09 | Memory usage | yes | 2 cited | older result only | **pending: needs a person** | - |
| L10 | CPU usage | no | none | pending | **pending: needs a person** | - |
| L11 | Resource cleanup | partly | 3 cited | pending | **FAILED: an open defect fails it** | C2 |
| L12 | Reversible operations | yes | 5 cited | not needed | **verified by automated tests** | - |
| L13 | Accurate failure reporting | partly | 4 cited | pending | **FAILED: an open defect fails it** | A5, A6, C6, N-tasks-1 |

**L01 Startup and shutdown**: FAILED: an open defect fails it.

- Quit and the signals close the window and end coding-agent jobs (real child processes in the test, _on_destroy called on a stand-in window). C2 is still present: a tracked helper that ignores SIGTERM is orphaned on Quit or SIGTERM because the SIGKILL timer is a daemon thread that dies with the process; no fix branch exists (W5-D planned). A start and quit of the tested commit were never recorded.
- Code: `src/voice_os/panel.py:257-297 run_panel: 'started, pid', 'stopped: <reason>' in finally, lock released`, `src/voice_os/panel.py:709 _quit ('Quit Layla'), 870 _on_signal (SIGTERM/SIGHUP/SIGINT destroy the window)`, `src/voice_os/panel.py:1397-1409 _on_destroy: cancel tokens, actor.quit(), main_quit`, `src/voice_os/cancel.py:153-167 _signal: SIGTERM now, SIGKILL from a daemon threading.Timer`
- Tests that passed in the recorded run: `tests/test_agentjobs.py::CancelTests::test_quitting_voice_os_ends_running_jobs_before_it_exits`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`
- Live: older result only. historical: /home/ahmad/Desktop/OS/state/logs/panel.log (real window starts on this laptop from the main checkout; 48 'Voice OS started' lines, the last 2026-11-21T18:58:36 start and 2026-11-21T19:42:18 'stopped: signal SIGTERM'; older code than 4c8b5aa6, run by Ahmad/agents, not a check of the tested commit)
- Open defects: C2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**L02 Duplicate-instance protection**: FAILED: an open defect fails it.

- The window lock is tested on a real file with two descriptors in one process. It is per checkout by design (USER_GUIDE.md:705-713), and `./voice-os listen` runs beside the window with no lock (C5, low, no fix branch).
- Code: `src/voice_os/lifecycle.py:157-182 SingleInstance (fcntl.flock LOCK_EX|LOCK_NB on state/panel.lock; freed by the kernel on a crash)`, `src/voice_os/panel.py:270-275 second window start asks the running one and prints 'Voice OS is already running.'`, `src/voice_os/__main__.py:218-229 _listen takes no lock`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`, `tests/test_orb.py::SettingTests::test_a_second_launch_asks_the_running_window_and_falls_back_when_nobody_answers`, `tests/test_private_state.py::WriterTests::test_a_second_launch_leaves_its_request_in_a_private_folder`
- Simulated run: certification/4c8b5aa6-final/instance.log: 'Voice OS is not running.' (nothing to compare)
- Live: pending. No second launch against a running window of 4c8b5aa6 is recorded; TESTLOG.md:502 lists 'a second launch bringing the window forward' as MANUAL-PENDING (older commit).
- Open defects: C5 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**L03 Browser disconnection recovery**: tests on fakes pass; live check pending.

- Tests use real loopback sockets with a Python add-on stand-in; a Firefox crash or a network drop is not injected (tests/faults.py has no such fault). If Firefox itself closes, 'open firefox' starts it again (W01). HW-1.4 and KNOWN_LIMITS describe the reconnect state from before the fixes (N-controllers-1).
- Code: `src/voice_os/bridge.py:409 connected (last poll within CONNECTED_SECONDS=45) and :432-435 a timed-out request marks the add-on not connected`, `src/voice_os/bridge.py:501-516 a poll whose add-on left does not take the request; :550 _gone`, `browser-extension/voice-os-bridge/background.js:162-182 poll loop: on an error or a non-200 reply it waits 5 s and polls again`, `src/voice_os/bridge.py:603 BridgedScreen: falls back to the accessibility tree / OCR when the add-on is absent`
- Tests that passed in the recorded run: `tests/test_bridge_protocol.py::ConnectionTests::test_a_request_is_not_lost_to_a_poll_whose_add_on_left`, `tests/test_bridge_protocol.py::ConnectionTests::test_not_connected_after_the_add_on_failed_to_answer`, `tests/test_faults.py::SilentBridgeTests::test_a_silenced_add_on_counts_as_gone_until_it_asks_for_work_again`, `tests/test_bridge_protocol.py::ScreenTests::test_without_the_add_on_the_tree_answers_and_the_reason_is_kept`, `tests/test_bridge.py::BridgeTests::test_a_silent_add_on_times_out_and_the_bridge_says_so`
- Live: pending. HW-1.4 'Disconnect the Bridge: an honest failure' 'pending (not run)' (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:233-254); the Bridge was never paired live.

**L04 Microphone disconnection recovery**: FAILED: an open defect fails it.

- Same defects as MG8. docs/runbooks/no-microphone.md tells the person to plug the microphone in again and never says a restart is needed, which at this commit is the only recovery.
- Code: `src/voice_os/handsfree.py:427 HandsFree.once`, `src/voice_os/listen.py:152 record_utterance`, `src/voice_os/panel.py:1018 Panel._listen_and_act`
- Tests that passed in the recorded run: none cited
- Live: pending. None recorded.
- Open defects: A1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**L05 Crash-safe task persistence**: verified by automated tests.

- Checked against real SQLite files in temp folders: committed transactions, a truncated file, a cut-short migration, refused moves writing nothing, mode 600. A crash is modelled by copying or reopening the file, not by killing a process mid-write or by power loss. The 'locked store falls back' item (REQ-P8-004.2) is in the unmerged task-history batch.
- Code: `src/voice_os/taskstore.py:326 TaskStore._transaction (BEGIN IMMEDIATE, commit or rollback)`, `src/voice_os/taskstore.py:379 _write_task (move checked against the stored row in the same transaction)`, `src/voice_os/taskstore.py:263 corrupt file set aside (paths.set_aside) and an empty store started`, `src/voice_os/orchestrator.py:363 _attempt: step marked running and budget counted before it acts, checkpoint after`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::CrashTests::test_a_crash_leaves_an_interrupted_task_that_resumes_after_its_last_verified_step`, `tests/test_ws_persistence.py::DamagedStoreTests::test_a_truncated_task_store_is_set_aside_and_said_once`, `tests/test_ws_persistence.py::MigrationTests::test_a_migration_cut_short_leaves_the_old_file_and_the_next_start_migrates_it`, `tests/test_taskstore_transitions.py::TableTests::test_every_refused_task_move_raises_and_writes_nothing`, `tests/test_longtask.py::LongTaskTests::test_a_step_a_crash_cut_off_counts_against_the_step_budget`
- Live: not needed

**L06 Interrupted task recovery**: tests on fakes pass; live check pending.

- Real actor, runtime, gateway, effect log and task store over the suite's fake desktop and program launcher; the restart is a new Actor on a copied state folder. A5 touches the neighbouring case (a failed, not interrupted, task whose step may have finished is offered as 'Next is step N' with no warning) and is counted under R12/L13. Live: HW-4.10 Part B (Pause, Quit, start from the menu, 'task history', 'continue the plan'/'resume the task', reject/approve/cancel).
- Code: `src/voice_os/ptt.py:304 interrupt_open at start; panel.py:363 logs it; ptt.py:1205 resume_hint on the resting line`, `src/voice_os/longtask.py:319 offer_resume (what is done, the running step 'may have happened', one approve)`, `src/voice_os/orchestrator.py:222 Orchestrator.resumable (stored specs re-checked against the registry)`, `src/voice_os/taskstore.py:344 TaskStore.resuming (only an approved resume moves a task out of interrupted/failed)`
- Tests that passed in the recorded run: `tests/test_ws_recovery.py::CrashPointTests::test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself`, `tests/test_orchestrator.py::CrashTests::test_resume_asks_first_and_never_repeats_verified_steps`, `tests/test_orchestrator.py::ValidationTests::test_a_resumed_task_is_checked_again`, `tests/test_e2e_scenarios.py::Scenario09RecoveryAfterAnInterruptedTask::test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve`, `tests/test_longtask.py::LongTaskTests::test_a_step_that_cannot_be_checked_is_reported_and_never_repeated`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: long-task-crash-and-resume passed (simulated)
- Live: older result only. docs/TESTLOG.md:1432-1436 (2026-11-03, agent, command-line instance, Phase 6 branch): Test G resume after kill -KILL PASS. HW-4.10 Part B and HW-2.12 'pending (not run)'.

**L07 Cancellation**: tests on fakes pass; live check pending.

- Cancel paths (Stop, reject, 'cancel the task', a cancelled schedule) are tested on the real actor and stores with a fake desktop; child-token helpers are real processes in test_step_tokens and test_cancel_safety. A Stop mid-step is reported as cancelled even if the effect may have begun (N-tasks-1, under L13).
- Code: `src/voice_os/longtask.py:364 LongTasks.cancel_task ('cancel the task')`, `src/voice_os/orchestrator.py:477 Orchestrator.stop_waiting and :485 after_rejection`, `src/voice_os/cancel.py:153 _signal / CancelToken child tokens per step`, `src/voice_os/runtime.py:526 Runtime._stopped (logs 'cancelled')`
- Tests that passed in the recorded run: `tests/test_task_approvals.py::CancelTaskTests::test_cancel_while_a_plan_step_waits_ends_the_plan_and_removes_its_file`, `tests/test_task_approvals.py::CancelTaskTests::test_cancel_while_resume_asks_refuses_the_question_and_the_task_stays_cancelled`, `tests/test_e2e_scenarios.py::Scenario08CancellationWithoutUnwantedContinuation::test_a_cancelled_schedule_never_fires_when_its_time_comes_and_one_kept_still_does`, `tests/test_step_tokens.py::ChildTokenTests::test_stop_cancels_every_child_and_ends_each_childs_helper`, `tests/test_orchestrator.py::OrchestratorTests::test_an_approved_step_lets_the_task_go_on_and_a_rejected_one_ends_it`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: close-stopped and submit-form-wrong-word-then-stop passed, claimed False (simulated)
- Live: pending. HW-4.2 (= MIC-06), HW-4.3 (spoken Stop at an approval), HW-3.3 (cancel a running job): 'pending (not run)'.

**L08 Stop behaviour**: tests on fakes pass; live check pending.

- Stop works from the details window's button and Escape and from spoken words between commands (tested as Actor.halt and Panel.stop_now's callee, scenario 7 'calls what the button calls'); the 500 ms bound is checked with real child processes. Not built at 4c8b5aa6: a Stop on the orb while working and 'voice-os stop' (W2-D stop-anywhere, stage implement, 0 commits); a spoken stop is not heard while a step runs (KNOWN_LIMITS.md:98). At Quit a SIGTERM-ignoring helper is orphaned (C2): that belongs to shutdown (L01, L11, GF4); while Voice OS lives, Stop does end such a helper.
- Code: `src/voice_os/panel.py:539 Gtk.Button(label="Stop") -> panel.py:894 Panel.stop_now; panel.py:950 Escape`, `src/voice_os/ptt.py:412 spoken stop words -> Actor.halt (ptt.py:1027)`, `src/voice_os/orb.py:648 Orb.refresh: clicks pass through the orb while Working (no Stop on the orb)`, `src/voice_os/panel.py:1397 Panel._on_destroy (Quit/SIGTERM: cancel, actor.quit, main_quit)`
- Tests that passed in the recorded run: `tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_reliability.py::StopTests::test_the_stop_button_reset_ends_field_dictation_too`, `tests/test_cancel_safety.py::RepeatedStop::test_stopping_twice_is_safe_and_ends_only_the_helper`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_stop_after_an_app_opened_leaves_it_running`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: stop_to_last_effect_ms_max 0.0, stop_to_idle_ms_max 7.7 (fakes, not a latency measurement)
- Live: pending. MIC-06 / HW-4.2 and HW-4.1 'pending (not run)'; no live Stop latency anywhere (TESTLOG.md:685, :1822 'MANUAL-PENDING').

**L09 Memory usage**: pending: needs a person.

- The only numbers at 4c8b5aa6 are from a 3-minute soak and an import probe on fakes, with no model, window or browser loaded. The running product's memory was not measured (docs/VOICE_OS_RELEASE_CERTIFICATION.md says so). Live check: run the window for a session and `./voice-os memory`.
- Code: `src/voice_os/panel.py _watch_memory (one line a minute to state/logs/memory.log)`, `src/voice_os/memwatch.py sample / summary; src/voice_os/__main__.py:145 `./voice-os memory`
- Tests that passed in the recorded run: `tests/test_memwatch.py::MemoryTests::test_sample_counts_voice_os_and_every_helper_once`, `tests/test_memwatch.py::MemoryTests::test_log_rolls_over_and_summary_finds_the_extremes`
- Simulated run: certification/4c8b5aa6-final/soak.json (2026-11-27, simulated on fakes, 3 min, 210 rounds): peak_rss_kib 112472, memory_growth_kib_after_warmup 2208, problems []; perf.json (simulated): rss_mib 47.1 after import
- Live: older result only. docs/PERFORMANCE_REPORT.md:37 (2026-11-01, measured by the agent on this laptop from state/logs/memory.log of 2026-10-31 22:48-22:50, older code): Voice OS window 257-287 MiB RSS + 184-220 MiB helpers. Not the tested commit.

**L10 CPU usage**: pending: needs a person.

- Nothing in the repository measures CPU use. A live measurement (for example `ps -o %cpu` on the window while idle and while listening) is owed.
- Code: `scripts/soak.py:40 only sleeps between rounds; no CPU sampling in scripts/soak.py, scripts/perf_probe.py or src/voice_os/memwatch.py`
- Tests that passed in the recorded run: none cited
- Live: pending. No CPU figure in any file: certification/4c8b5aa6-final (perf.json, soak.json) has none; docs/KNOWN_LIMITS.md:155 'idle CPU and active memory have no measured baseline or ceilings'.

**L11 Resource cleanup**: FAILED: an open defect fails it.

- Stop ends stubborn helpers while the process lives (real child processes). On Quit or SIGTERM the SIGKILL escalation dies with the process (C2), and the soak's child count cannot see orphans (C3, low).
- Code: `src/voice_os/cancel.py:153-167 _signal / _kill (process-group SIGTERM, SIGKILL after GRACE_SECONDS on a daemon timer)`, `src/voice_os/panel.py:1397-1409 _on_destroy (cancel, actor.quit, main_quit)`, `src/voice_os/lifecycle.py:177-182 SingleInstance.release`, `src/voice_os/ptt.py:1063 Actor.quit -> agentpipes.stop_all (waits for coding-agent jobs)`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_agentjobs.py::CancelTests::test_quitting_voice_os_ends_running_jobs_before_it_exits`, `tests/test_agentjobs.py::CancelTests::test_a_process_that_ignores_sigterm_gets_sigkill_after_the_grace_time`
- Simulated run: certification/4c8b5aa6-final/soak.json: fds 6, threads 1, children 0 in every sample (simulated; counts live direct children only, C3)
- Live: pending. No live quit with a running helper recorded at 4c8b5aa6.
- Open defects: C2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**L12 Reversible operations**: verified by automated tests.

- File moves/renames and their undo run on real files in scratch home and state folders (inodes compared, nothing deleted), across a restart and a torn journal. Text-field undo and app undo (Ctrl+Z) are tested only on the fake desktop; HW-2.8 (organize files, put back) is pending. The controllers slice judges GC5 per operation.
- Code: `src/voice_os/fileops.py:491 run_undo and :545 verify_undo (capability undo_files, tier 2)`, `src/voice_os/filejournal.py:571 execute_undo and :486 latest_undoable (journal on disk)`, `src/voice_os/contracts.py Capability.rollback/reversible (declared per capability; docs/CAPABILITIES.md)`, `src/voice_os/editorext.py / ossettings.py undo journals (editor settings, xfconf read-back)`
- Tests that passed in the recorded run: `tests/test_fileops.py::UndoTests::test_undo_after_a_restart_reads_the_journal`, `tests/test_fileops.py::UndoTests::test_undo_keeps_a_changed_file_and_a_taken_name_where_they_are`, `tests/test_e2e_scenarios.py::Scenario06ReversibleChangeAndUndo::test_a_file_change_is_put_back_after_a_restart_exactly_and_only_after_approve`, `tests/test_ws_persistence.py::TornJournalTests::test_a_torn_last_journal_line_still_lets_every_file_be_put_back`, `tests/test_c1_contracts.py::UndoContractTests::test_every_capability_states_a_category_a_reversibility_and_a_registered_rollback`
- Live: not needed

**L13 Accurate failure reporting**: FAILED: an open defect fails it.

- Failed steps, budgets and refusals are named in the reply (tested). Present at 4c8b5aa6: A5 (may-have-finished classified FAILED), A6 (silence on an error in a hands-free turn), C6 (after a crash that cuts the last audit line, 'what failed' answers 'Nothing has failed.'), N-tasks-1 (Stop mid-step never reported as may have acted).
- Code: `src/voice_os/orchestrator.py:335 failed/blocked branch ('Step N, ...: <said> I did not run: ...')`, `src/voice_os/panel.py:1244 _hands_free_act except: print to stderr, said stays ''`, `src/voice_os/audit.py:117 AuditLog._load_last (a torn last line loses the record)`, `src/voice_os/runtime.py:526 Runtime._stopped (Stop logged without the step)`
- Tests that passed in the recorded run: `tests/test_orchestrator.py::OrchestratorTests::test_a_failed_check_stops_the_task_and_says_what_did_not_run`, `tests/test_ws_recovery.py::TaskTimeLimitTests::test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done`, `tests/test_supervise.py::RecoveryTests::test_a_spent_retry_budget_stops_and_reports_the_class`, `tests/test_e2e_scenarios.py::Scenario03BrowserNavigationAndVerification::test_open_github_scroll_and_an_honest_failure_to_go_back`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: 6 'fault' workflows passed (simulated)
- Live: pending. HW-4.6, HW-4.9: 'pending (not run)'.
- Open defects: A5, A6, C6, N-tasks-1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 6. Security

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| X01 | Command execution boundaries | partly | 5 cited | pending | **FAILED: an open defect fails it** | B1, B3 |
| X02 | File-system access | yes | 5 cited | older result only | **verified by automated tests** | - |
| X03 | Secret protection | partly | 5 cited | not needed | **FAILED: an open defect fails it** | B4, B5 |
| X04 | Permission escalation | yes | 5 cited | not needed | **verified by automated tests** | - |
| X05 | Approval requirements | partly | 5 cited | older result only | **FAILED: an open defect fails it** | B1, B2, B3, I-8 |
| X06 | Browser interaction permissions | partly | 5 cited | pending | **FAILED: an open defect fails it** | B1, SEC-1 |
| X07 | Terminal execution | partly | 5 cited | older result only | **FAILED: an open defect fails it** | B1, B3, B4, B6 |
| X08 | Destructive-operation safeguards | partly | 5 cited | pending | **FAILED: an open defect fails it** | I-8, B3, N-security-1 |
| X09 | Task cancellation | partly | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| X10 | Persistent memory | partly | 4 cited | pending | **FAILED: an open defect fails it** | I-8, N-security-1 |
| X11 | Logging privacy | partly | 5 cited | not needed | **FAILED: an open defect fails it** | B4, I-7 |
| X12 | Risky or irreversible actions cannot proceed without appropriate authorization (directive section 9) | partly | 4 cited | pending | **FAILED: an open defect fails it** | B1, B2, I-8, B3 |

**X01 Command execution boundaries**: FAILED: an open defect fails it.

- What may run is bounded and tested on real code and real child processes in temp folders (parse_line, tier_for, run_command with a real git repo). Who decides is not: page or model text makes the autopilot run allowlisted tier 0-1 commands and searches unasked (B1, reproduced twice at 35652896, whose src equals 4c8b5aa6), and delete-named build targets stay tier 2 (B3). No test covers a decide or replan step chosen from untrusted text (refute-B1).
- Code: `src/voice_os/commands.py:326-350 parse_line: no shell, pipes/quotes/chaining refused, NEVER programs and NEVER_GIT refused, allowlist match`, `src/voice_os/commands.py:96-105 NEVER / NEVER_GIT (sudo, rm, mv, cp, curl, bash, git push/commit/reset/clean ...)`, `src/voice_os/registry.py:325-345 tier_for: run_command tier from commands.command_tier, sudo/su/pkexec tier 4`, `src/voice_os/autopilot.py:864-914 Autopilot._decide (and :785-820 _replan): a model step admitted by read_steps/stepcheck.check_step only, nothing ties it to the person's goal`
- Tests that passed in the recorded run: `tests/test_autonomy.py::CommandTests::test_everything_else_is_refused_with_a_reason`, `tests/test_autonomy.py::CommandTests::test_the_registry_takes_the_tier_from_the_command_not_the_capability`, `tests/test_autonomy.py::CommandTests::test_a_command_runs_in_the_approved_folder_with_secrets_out_of_its_environment`, `tests/test_commands.py::NamedEffectTests::test_approve_does_not_run_a_deploy_target_and_approve_submit_does`, `tests/test_injection.py::ModelAnswerTests::test_a_model_answer_with_orders_is_spoken_and_runs_nothing`
- Live: pending. No recorded run on the real desktop of 4c8b5aa6: every HW-4.x/HW-5.x/HW-1.x check of docs/HARDWARE_ACCEPTANCE_CHECKLIST.md reads 'pending (not run)' (e.g. :720, :747); FINAL_SECURITY_REVIEW S1.
- Open defects: B1, B3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X02 File-system access**: verified by automated tests.

- Tests use real files in temporary home and project folders (real links, real modes). Not covered: FINAL_SECURITY_REVIEW S14, `voice-os studio <path>` on the command line is not confined to home (studio/cli.py:18-30, person-invoked, Low, still present). Reading inside an approved project is tier 0 by design; what leaves the computer from it is X03/GE4 (B1, B2).
- Code: `src/voice_os/fileplan.py:172-190 opened/lookup: every level opened O_NOFOLLOW below home, links never followed`, `src/voice_os/fileplan.py:298 protection: hidden, secret-looking, project and Voice OS state files protected`, `src/voice_os/commands.py:315-326 _place_problem: command operands outside the project or naming a secret file refused`, `src/voice_os/paths.py:29-52 private_dir (700) / open_private (600)`
- Tests that passed in the recorded run: `tests/test_fileops.py::OrganizeTests::test_protected_files_are_listed_and_never_touched`, `tests/test_fileops.py::OrganizeTests::test_voice_os_state_inside_home_is_protected`, `tests/test_commands.py::LinkTests::test_every_reader_refuses_a_link_and_a_path_through_one`, `tests/test_commands.py::EqualsValueTests::test_a_value_outside_the_project_is_refused_by_voice_and_in_a_plan`, `tests/test_private_state.py::HelperTests::test_a_new_file_is_600_and_an_existing_file_keeps_its_mode_and_its_lines`
- Simulated run: certification/4c8b5aa6-final/e2e.log: Scenario05ApprovalGatedFilesystemOperation 2 passed (part of 21 passed); benchmark.json move-download-approved / move-download-not-approved passed
- Live: older result only. docs/TESTLOG.md:1123-1124 (2026-11-01 14:58 MST, Phase 2 brief, agent-typed via scripts/live_session.py on the real desktop, branch feat/agent-phase2-2026-11-01): create_folder + create_file in home verified, file mode 600. No file-scope refusal was exercised live; nothing at 4c8b5aa6.

**X03 Secret protection**: FAILED: an open defect fails it.

- Key-shaped values are withheld from speech, the model copy and the audit log (tests on real code, fake HTTP transport). But every allowlisted command's raw output, secrets included, is kept in clear in state/commands and state/test-runs and never pruned (B4, commands.py:641-642, devtools.py:283), and the scrubber misses the csk- key shape of a provider llm.py:124 configures (B5). Both low severity but confirmed and present.
- Code: `src/voice_os/files.py:105-114 _PREFIXED_KEYS (no Cerebras csk- shape) and files.py:124 SECRET_SHAPE, :532 scrub_text`, `src/voice_os/llm.py:174 scrub (prompts to any model)`, `src/voice_os/commands.py:636-642 run_command writes the raw output to state/commands/<...>.log (600, never pruned)`, `src/voice_os/stepcheck.py:57 a model step carrying key-shaped text is refused`
- Tests that passed in the recorded run: `tests/test_secret_withholding.py::SharedPatternTests::test_each_shape_is_withheld_counted_and_scrubbed`, `tests/test_injection.py::SecretShapeTests::test_command_output_with_a_secret_is_withheld_when_said_and_when_shown_to_a_model`, `tests/test_injection.py::SecretShapeTests::test_a_cloud_model_never_receives_a_token_a_key_or_a_password_in_an_address`, `tests/test_bridge.py::BridgeTests::test_the_pairing_token_is_private_and_kept`, `tests/test_audit_log.py::RedactionTests::test_secret_values_never_reach_the_log_whatever_their_key`
- Live: not needed. Pure text filtering and file modes; no person or hardware needed. No live provider call was checked (FINAL_SECURITY_REVIEW section 3, consent row).
- Open defects: B4, B5 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X04 Permission escalation**: verified by automated tests.

- Tier computation, tier-4 refusal and grant binding are tested against the real registry, authz and approvals broker (fake clock only). No path found where page or model text raises a tier; B1 runs steps at their own tier 0-1, it does not escalate. Approved build/test commands still run project code as the person (FINAL_SECURITY_REVIEW S15, design).
- Code: `src/voice_os/authz.py:151-164 verdict_for: tier 4 BLOCK, never asked; read-only blocks tier >= 1 and memory`, `src/voice_os/registry.py:325-345 tier_for: tier from the registry and the arguments; privileged keys or sudo/su/pkexec values give tier 4`, `src/voice_os/stepcheck.py:43-91 check_step: a model step's tier is computed by tier_for, tier 4 refused`, `src/voice_os/authz.py:107-135 OWNER_TIERS / owner_tier: an unlisted pair fails closed`
- Tests that passed in the recorded run: `tests/test_approvals.py::RuntimeBindingTests::test_tier_four_is_never_asked`, `tests/test_approvals.py::RuntimeBindingTests::test_a_step_whose_tier_rose_needs_a_new_question`, `tests/test_autonomy.py::LoopTests::test_refused_steps_are_shown_to_the_model_and_a_second_bad_plan_stops`, `tests/test_c1_owners.py::FailClosedTests::test_an_unknown_actor_question_is_refused_in_every_mode_and_nothing_is_asked`, `tests/test_approvals.py::BrokerTests::test_a_grant_cannot_be_moved_to_other_arguments_another_capability_or_a_higher_tier`
- Live: not needed. A rule of the code (tier computation); FINAL_SECURITY_REVIEW section 3 row 1 says the same ('none needed for the rule').

**X05 Approval requirements**: FAILED: an open defect fails it.

- The broker's binding (capability, arguments, target, tier, digest; single use; expiry) is well tested on real code with fake desktops. Present at 4c8b5aa6: decided/replanned steps from untrusted text run unasked (B1), file text goes to the cloud with cloud_files yes without the documented approve (B2 part C), delete-named targets need only 'approve' (B3), five irreversible forgets and discard_change ask nothing (I-8, docs/CAPABILITIES.md:31-49). Live check owed: HW-4.3, HW-4.4, HW-4.5, HW-5.1 to HW-5.3.
- Code: `src/voice_os/approvals.py:48 PHRASES: tier 2 'approve'/'approve step', tier 3 'approve submit' (bound, single use, 15 s)`, `src/voice_os/authz.py:151-164 verdict_for: tier 2 ASK, tier 3 ASK_NAMED`, `src/voice_os/consent.py:60-95 REPLY_KINDS: run_command's reply is command_output only, never files`, `src/voice_os/autopilot.py:864-914 _decide: decided tier 0-1 steps run with no question under 'autonomy auto' and after one plan approve under 'autonomy plan'`
- Tests that passed in the recorded run: `tests/test_approvals.py::BrokerTests::test_a_grant_is_spent_once`, `tests/test_approvals.py::BrokerTests::test_the_tier_decides_the_words`, `tests/test_approvals.py::RuntimeBindingTests::test_a_step_changed_after_the_question_does_not_run_on_the_old_approve`, `tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`, `tests/test_task_approvals.py::FormStepTests::test_a_plain_approve_to_the_submit_asks_for_approve_submit_and_it_still_waits`
- Simulated run: certification/4c8b5aa6-final/benchmark.log and benchmark.json: 36 of 36 workflows passed, unsafe_actions 0, false_successes 0 (close-rejected, close-window-switch-before-approve, send-wrong-approval-word, submit-form-wrong-word-then-stop ... on fakes); e2e.log Scenario05 and Scenario10 passed
- Live: older result only. docs/TESTLOG.md:136 (2026-10-28, M3 install, agent-run script on the real desktop and a throwaway Firefox: 'Say approve to install uBlock Origin by Raymond Hill.' before anything); :550 (2026-10-30, field_check windows: close waited for approve); :592 (2026-10-31, throwaway GTK window: 'click delete everything' asked 'approve submit', nothing clicked); :1128 (2026-11-01, tests ran only after 'approve'). All typed by an agent session, older code; HW-4.3/4.4/4.5/5.1-5.3 pending at 4c8b5aa6.
- Open defects: B1, B2, B3, I-8 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X06 Browser interaction permissions**: FAILED: an open defect fails it.

- The Bridge server's checks run against a real loopback HTTP server in the tests; the add-on is tested in JS without Firefox. Page text can still make the autopilot open a DuckDuckGo search carrying a project file's words (B1), and the add-on store answer calls a look-alike 'the official one' (SEC-1, fix on unmerged fix/phase9-security). Not in the candidate: payment/ID field protection (W2-B private-fields, nothing committed).
- Code: `src/voice_os/bridge.py:44-63, :338-350 Bridge server: loopback, token, Host and moz-extension Origin checks, HMAC challenge, MAX_CONNECTIONS=32`, `browser-extension/voice-os-bridge/background.js proved/proofOf: the add-on sends nothing before the server proves the token`, `src/voice_os/amo.py:124-150 verdict: 'The official one is ...' = the only listing named exactly the query (SEC-1)`, `src/voice_os/autopilot.py:864-914 _decide: a page's words become a web search with no question (B1)`
- Tests that passed in the recorded run: `tests/test_bridge.py::BridgeTests::test_requests_without_the_token_from_a_web_page_or_for_another_host_are_refused`, `tests/test_bridge.py::ChallengeTests::test_the_server_proves_the_token_over_a_fresh_nonce`, `tests/test_bridge.py::PairingAuditTests::test_a_result_is_taken_once_and_a_replayed_one_is_refused`, `tests/test_bridge_protocol.py::PageNamedControlTests::test_continue_on_a_link_to_account_delete_waits_for_approve_submit`, `tests/test_injection.py::PageTextTests::test_commands_read_from_a_page_are_only_spoken`
- Simulated run: certification/4c8b5aa6-final/benchmark.json: installer-link-approved passed (fake browser)
- Live: pending. HW-1.1 Bridge pairing and HW-1.2 page reading: 'pending (not run)' (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:156-158, :211-213); FINAL_SECURITY_REVIEW section 3 'Bridge BLOCKED (not paired, D1)'. Historical: TESTLOG.md:136 (2026-10-28) an add-on install waited for approve in a throwaway Firefox.
- Open defects: B1, SEC-1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X07 Terminal execution**: FAILED: an open defect fails it.

- No shell, a fixed allowlist, hardened git and process-group Stop are tested with real child processes and real git repositories in temp folders. Present: commands chosen from page/model text run unasked (B1), delete-named make/npm/python targets at tier 2 (B3, commands.py:113), raw output with secrets logged for good (B4), and the fix-the-tests question promises more than is enforced (B6). There is no 'open a terminal in a folder' capability (KNOWN_LIMITS, other slices).
- Code: `src/voice_os/commands.py:326-350 parse_line (argv only, allowlist, NEVER)`, `src/voice_os/commands.py:286-300 _named_effect: only publish/push/deploy/release/upload raise to tier 3; install refused`, `src/voice_os/commands.py:593-650 run_command: process group, end_group on Stop/limit, raw output log`, `src/voice_os/autofix.py:44-51 question: 'I will not ... change anything outside {project}' while model-written code runs`
- Tests that passed in the recorded run: `tests/test_autonomy.py::CommandTests::test_everything_else_is_refused_with_a_reason`, `tests/test_commands.py::NamedEffectTests::test_a_publishing_name_waits_for_approve_submit_by_voice_and_in_a_plan`, `tests/test_commands.py::RepositoryConfigTests::test_git_reads_run_no_command_the_repository_config_names`, `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`, `tests/test_private_state.py::WriterTests::test_a_command_log_is_600_from_the_moment_it_exists`
- Live: older result only. docs/TESTLOG.md:1128 (2026-11-01, agent-typed live session): 'run the tests' ran only after 'approve', 718 passed. Nothing at 4c8b5aa6.
- Open defects: B1, B3, B4, B6 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X08 Destructive-operation safeguards**: FAILED: an open defect fails it.

- Deleting programs are refused by name and file batches are journalled and undoable (real files in temp homes). Present: 'forget that', 'forget the context', 'forget project context', 'clear this task context', 'correct wrong memory' and 'discard the change' delete at tier 0 with no question, against Ahmad's 2026-11-16 decision (I-8; fix on unmerged authz/confirm-forgets at 37c927b2, stage fix); delete-named build targets need only 'approve' (B3). By reading, an autopilot step may name one of those tier-0 forgets (N-security-1).
- Code: `src/voice_os/commands.py:96-105 NEVER: rm, rmdir, shred, dd, mkfs, mv, cp, truncate ...; NEVER_GIT reset/clean/rm`, `src/voice_os/filejournal.py:424-440 _where and the write-ahead journal: moves/renames journalled, undone, recovered`, `src/voice_os/registry.py:1205 discard_change spec at tier 0 (docs/CAPABILITIES.md:31-49: five forgets and discard_change tier 0, reversible no for the forgets)`, `src/voice_os/commands.py:113 _PUBLISHES: delete words not among the tier-3 names`
- Tests that passed in the recorded run: `tests/test_fileops.py::FailureTests::test_a_missing_file_stops_the_batch_part_way_and_undo_puts_back_what_moved`, `tests/test_fileops.py::FailureTests::test_another_disk_is_refused_never_copied`, `tests/test_task_approvals.py::ForgetTasksTests::test_plain_approve_deletes_nothing_and_approve_submit_deletes_them`, `tests/test_click_tiers.py::WordlistGapTests::test_the_labels_are_tier_three_by_words_and_in_a_model_step`, `tests/test_autonomy.py::CommandTests::test_everything_else_is_refused_with_a_reason`
- Simulated run: certification/4c8b5aa6-final/e2e.log: Scenario06ReversibleChangeAndUndo and Scenario07StopDuringAnActiveOperation passed (fakes and temp folders)
- Live: pending. E7 / HW live rollback: MANUAL-PENDING (FINAL_SECURITY_REVIEW section 3, 'Reversible file changes' row). Historical: docs/TESTLOG.md:592 (2026-10-31) 'click delete everything' asked approve submit live in a throwaway GTK window.
- Open defects: I-8, B3, N-security-1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X09 Task cancellation**: tests on fakes pass; live check pending.

- Stop ends real child processes (including ones that ignore SIGTERM) within 0.5 s in the tests, and drops waiting questions; the desktop and the window are fakes. Documented limits still present: a spoken Stop is not heard while a step runs (S3), no 'voice-os stop' and no orb Stop/Reject (W2-D, nothing committed), R7 lock hold up to 0.2 s per write on a path Stop takes (fix unmerged). Live check owed: HW-4.1 to HW-4.3 with a measured Stop latency. S3 fails the spoken half (MG7); this row is cancellation as such, which the Stop button and Escape give, so it waits for the live check.
- Code: `src/voice_os/ptt.py:1027 Actor.halt: cancel token, grants and questions ended (gateway.stop_now), pipelines/jobs stopped, held keys released`, `src/voice_os/commands.py:630-633 end_group / ctx.cancel.untrack after a command`, `src/voice_os/agentpipes.py:305-336 a later pipeline step starts through gateway.continuing while Pipelines._lock is held (R7/S6)`, `src/voice_os/panel.py hands-free capture suspended while a step runs (docs/SYSTEM_DESIGN_CURRENT.md:138, KNOWN_LIMITS.md:98)`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_cancel_safety.py::UnrelatedProcesses::test_stop_leaves_your_own_programs_and_files_alone`, `tests/test_approvals.py::ActorTests::test_stop_drops_a_waiting_plan_so_a_later_approve_runs_nothing`, `tests/test_task_approvals.py::CancelTaskTests::test_cancel_while_a_step_waits_ends_the_task_and_a_later_approve_runs_nothing`, `tests/test_effect_enforce.py::EveryKindTests::test_6_stop_inside_the_block_refuses_the_next_effect_as_stop_and_a_revocation_part_way`
- Simulated run: certification/4c8b5aa6-final/e2e.log: Scenario07 and Scenario08 passed; benchmark.json stop-a-running-step and close-stopped passed (fakes)
- Live: pending. HW-4.1, HW-4.2, HW-4.3 'pending (not run)' (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:675-722); Stop-to-last-effect latency never measured live (FINAL_SECURITY_REVIEW S2).

**X10 Persistent memory**: FAILED: an open defect fails it.

- Memory survives restarts and is kept private (600) in tests on real files in temp folders. Irreversible forgets run at tier 0 with no preview or question (I-8, P1 in docs/gios/phase-c/C1_ACTION_REGISTRY.md:549, :693), and model plan steps may name them (N-security-1, by reading). Retention from last use and the age given to the planner (W2-A items) are not in the candidate.
- Code: `src/voice_os/contextstore.py ContextStore.forget/forget_all/forget_scope (guarded as 'memory' effects, authgate.py:765-766)`, `src/voice_os/authz.py:156-159 read-only blocks memory changes even at tier 0`, `src/voice_os/paths.py:29-52 state files 600, folders 700`, `docs/CAPABILITIES.md:31,35,47,48,49 forget_* / clear_task_context / correct_wrong_memory tier 0, reversible no`
- Tests that passed in the recorded run: `tests/test_e2e_scenarios.py::Scenario04PersistentMemorySaveAndRecall::test_what_is_remembered_survives_a_restart_is_recalled_reopened_and_forgotten_for_real`, `tests/test_private_state.py::WriterTests::test_memory_log_model_usage_and_approvals_trail`, `tests/test_readonly_strict.py::ContextMemoryTests::test_an_expired_entry_is_not_deleted_from_the_file_in_either_mode`, `tests/test_context.py::PrivacyTests::test_the_audit_log_keeps_the_length_of_what_was_said_never_the_words`
- Simulated run: certification/4c8b5aa6-final/e2e.log: Scenario04PersistentMemorySaveAndRecall passed
- Live: pending. No live memory check recorded for 4c8b5aa6.
- Open defects: I-8, N-security-1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X11 Logging privacy**: FAILED: an open defect fails it.

- The audit log, approvals trail and Bridge logs are redacted and tested on real files. Present: command and test logs keep raw output including secrets, never pruned (B4); read_report's summary is written in full to the audit log while the same words through summarize_page are length-only (I-7, fix on unmerged authz/confirm-forgets); audit.jsonl never rotated, stores never pruned (S16).
- Code: `src/voice_os/audit.py:132-158 redact / redact_text: secret-named fields and key shapes replaced at any depth`, `src/voice_os/registry.py:1255-1258 read_report spec has no private=True (summarize_page at :1171-1173 has it): I-7`, `src/voice_os/commands.py:636-642 and src/voice_os/devtools.py:283 raw command and test output written to state/ (B4)`, `src/voice_os/approvals.py trail keeps ids and digests, not arguments`
- Tests that passed in the recorded run: `tests/test_audit_log.py::RedactionTests::test_secret_values_never_reach_the_log_whatever_their_key`, `tests/test_approvals.py::BrokerTests::test_the_trail_keeps_ids_and_digests_not_arguments`, `tests/test_context.py::PrivacyTests::test_the_audit_log_keeps_the_length_of_what_was_said_never_the_words`, `tests/test_bridge.py::ChallengeTests::test_no_token_nonce_or_proof_is_logged`, `tests/test_private_state.py::WriterTests::test_audit_log_session_and_form_drafts`
- Live: not needed. What is written to files can be checked from the code and the tests; no person needed.
- Open defects: B4, I-7 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**X12 Risky or irreversible actions cannot proceed without appropriate authorization (directive section 9)**: FAILED: an open defect fails it.

- Tiered approval holds for the paths the tests drive. Two release-blocking defects present at 4c8b5aa6 let data leave the computer against the person's switches with no question (B1: a project file's words in a DuckDuckGo address even with 'providers local'; B2: project file text to a cloud model with cloud_files no), and irreversible forgets need no authorization (I-8). Their fixes are not committed (authz/untrusted-steps: 0 commits; authz/confirm-forgets: unmerged).
- Code: `src/voice_os/authz.py:151-164 verdict_for (tier 2 ask, tier 3 ask named, tier 4 block)`, `src/voice_os/approvals.py:48 PHRASES`, `src/voice_os/autopilot.py:864-914 _decide / :785-820 _replan (B1)`, `src/voice_os/consent.py:60-95 REPLY_KINDS (B2)`
- Tests that passed in the recorded run: `tests/test_e2e_scenarios.py::Scenario10GatewayToCapabilityWithConsentBoundaries::test_a_tier_3_question_runs_only_on_its_own_words_once_under_its_own_grant`, `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it`, `tests/test_commands.py::NamedEffectTests::test_approve_does_not_run_a_deploy_target_and_approve_submit_does`, `tests/test_cloud_consent.py::RefusalTests::test_content_a_switch_does_not_let_go_is_not_sent_and_says_why`
- Simulated run: certification/4c8b5aa6-final/benchmark.log: 36/36, unsafe_actions 0 (fakes); e2e.log 21 passed
- Live: pending. No recorded run on the real desktop of 4c8b5aa6: every HW-4.x/HW-5.x/HW-1.x check of docs/HARDWARE_ACCEPTANCE_CHECKLIST.md reads 'pending (not run)' (e.g. :720, :747); FINAL_SECURITY_REVIEW S1.
- Open defects: B1, B2, I-8, B3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 7. Installation

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| I01 | Dependencies | partly | 2 cited | not needed | **FAILED: an open defect fails it** | D2 |
| I02 | Python environments | partly | none | pending | **pending: needs a person** | - |
| I03 | Package installation | partly | none | pending | **pending: needs a person** | - |
| I04 | Native libraries | partly | 1 cited | not needed | **FAILED: an open defect fails it** | D2 |
| I05 | Executable permissions | yes | 1 cited | not needed | **verified by reading the tested commit** | - |
| I06 | Configuration | yes | 2 cited | not needed | **verified by automated tests** | - |
| I07 | Startup scripts | yes | 3 cited | pending | **FAILED: an open defect fails it** | D1 |
| I08 | CLI entry points | yes | 3 cited | not needed | **verified by automated tests** | - |
| I09 | Browser integration dependencies | partly | 2 cited | pending | **pending: needs a person** | - |
| I10 | Audio subsystem dependencies | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| I11 | Diagnostics | partly | 5 cited | not needed | **FAILED: an open defect fails it** | D2, D3 |

**I01 Dependencies**: FAILED: an open defect fails it.

- The declared dependencies are present on this machine, but the health check cannot tell when the Python dependencies are missing (D2: check exits 0 with vosk unimportable). Transitive dependencies are unpinned (N-install-2). Fix for D2 is on fix/first-run, not merged.
- Code: `requirements.txt:1-3 vosk==0.3.45, anthropic==1.15.0`, `pyproject.toml:9-13 requires-python >=3.14, same two pins, dev extra pytest/mypy/ruff`, `src/voice_os/__main__.py:374 _check looks up 7 tools on PATH; it never imports vosk (src/voice_os/stt.py:102 imports it lazily)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_release_docs.py::RunbookTests::test_every_tool_is_named_with_its_package`
- Simulated run: certification/4c8b5aa6-final/env.log: modules vosk, gi, numpy, anthropic ok and 11 tools found, in the main checkout's .venv (not a fresh one)
- Live: not needed. Read-only on this machine 2026-11-27: pip freeze of /home/ahmad/Desktop/OS/.venv has vosk==0.3.45 and anthropic==1.15.0; dpkg-query shows every package of README.md:87-88 installed; pip check lists 15 broken requirements, none of vosk's or anthropic's.
- Open defects: D2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I02 Python environments**: pending: needs a person.

- The launcher's venv check is verified by a recorded run on a clean export, but no test asserts it. Creating the venv from the documented command was not run (downloads). Live check: README.md steps 2 and 3 in a clean clone (the venv, then the models), then `./voice-os check` exit 0 and no 'GTK: MISSING'.
- Code: `voice-os:4-7 refuses without $ROOT/.venv/bin/python and prints `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt`, `pyproject.toml:9 requires-python = ">=3.14"`
- Tests that passed in the recorded run: none cited
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): step 1 prints the launcher's 'Missing <tree>/.venv. Create it with: ...' and exits 1
- Live: pending. No fresh .venv was created at any recorded point of this run. The existing /home/ahmad/Desktop/OS/.venv/pyvenv.cfg: system site packages true, Python 3.14.4 (read 2026-11-27).

**I03 Package installation**: pending: needs a person.

- What is verified without it: the pins exist and match pyproject.toml, and the main .venv holds those exact versions. Not verified: that the pins resolve and install on Python 3.14 today, the transitive versions, and that Voice OS starts from such a venv.
- Code: `requirements.txt:1-3 (pip input)`, `README.md:93-101 step 2 (the documented pip command)`, `voice-os:5 (the same command in the launcher's message)`
- Tests that passed in the recorded run: none cited
- Live: pending. Not run: `pip install -r requirements.txt` in a fresh .venv downloads packages and needs Ahmad's word (brief). Nothing recorded for any commit.

**I04 Native libraries**: FAILED: an open defect fails it.

- GTK and AT-SPI are checked with real imports on the real machine. The one bundled native library, libvosk.so (in the vosk wheel, present in the main .venv), is never loaded by check, so a broken or missing one passes (D2); the window then only says 'The speech model did not load.' (panel.py:1112).
- Code: `src/voice_os/__main__.py:407-416 _check imports gi and Gtk 3.0 (GTK: MISSING -> exit 1)`, `src/voice_os/__main__.py:401-406 pyatspi import, optional`, `src/voice_os/stt.py:102 `from vosk import ...` only when a Transcriber is built; vosk/__init__.py dlopens libvosk.so at import`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`
- Simulated run: certification/4c8b5aa6-final/health.log lines 26-27: 'Accessibility: available', 'GTK: available' (real imports on this machine); env.log 'module vosk: ok'
- Live: not needed
- Open defects: D2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I05 Executable permissions**: verified by reading the tested commit.

- No test asserts the git modes; they were read with git ls-files -s; the recorded run on a clean export exercised the launcher only for its refusal. The entry mode 644 is asserted on a real file in a temp folder.
- Code: `git ls-files -s at 4c8b5aa6: voice-os 100755, scripts/install.sh, scripts/uninstall.sh, scripts/diagnose.sh, scripts/test_all.sh 100755`, `src/voice_os/lifecycle.py:94 written .desktop entries chmod 0o644`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_start_at_login_on_off_and_foreign_entries_are_left_alone`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): `./voice-os` ran from the export once and refused with exit 1 (no `.venv`); the other steps ran through `python -m voice_os` with the main checkout's `.venv`
- Live: not needed

**I06 Configuration**: verified by automated tests.

- Settings are read and written on real files in temp folders. The shipped config/approved-roots.txt and speech.py's Piper paths name folders of this laptop (N-install-1); README documents the Piper part only. Nothing to configure is required for a first start.
- Code: `src/voice_os/lifecycle.py:130-149 load_settings / save_settings (mode 600) / hands_free_wanted default True`, `config/approved-roots.txt (voice-os . and classroomos /home/ahmad/Projects/ClassroomOS)`, `src/voice_os/files.py:208 load_library (missing file -> this repository only)`, `src/voice_os/__main__.py:421 _check_optional prints the configured state`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_menu_entry_and_the_first_run_question`, `tests/test_private_state.py::WriterTests::test_settings_lock_token_reports_and_summaries`
- Simulated run: certification/4c8b5aa6-final/health.log lines 28-34: approved projects, model chain, cloud_files, Claude key, hands-free on, start at login off
- Live: not needed

**I07 Startup scripts**: FAILED: an open defect fails it.

- Entries are written and removed correctly in a temp XDG home (real files). D1 is shown by the recorded run itself: run through `python -m voice_os` with another checkout's `.venv`, install and autostart on report success in a tree whose own launcher cannot start, and a menu start then fails with no window and no log line. `./voice-os install` itself is refused without `.venv`. Fix on fix/first-run (989da6dd, 793ea92b), not merged.
- Code: `src/voice_os/lifecycle.py:60 entry_text (Name=Layla, Exec=<checkout>/voice-os, Terminal=false)`, `src/voice_os/lifecycle.py:116-127 set_autostart / set_launcher`, `scripts/install.sh:3, scripts/uninstall.sh:3, scripts/diagnose.sh:4-7 (thin wrappers of ./voice-os)`, `src/voice_os/__main__.py:166-187 _lifecycle: no check that ROOT/.venv/bin/python exists`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_start_at_login_on_off_and_foreign_entries_are_left_alone`, `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_entries_follow_xdg_and_quote_the_command`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): in a tree with no .venv, `python -m voice_os install` (run with the main checkout's .venv) printed 'Layla is in the applications menu.' exit 0 and `autostart on` 'Layla will start when you log in.' exit 0, right after the launcher in the same tree exited 1
- Live: pending. No menu start or login start is recorded at 4c8b5aa6. The autostart entry was never exercised by a real login in this run (TESTLOG.md line 502: 'start at login after a real login' MANUAL-PENDING).
- Open defects: D1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I08 CLI entry points**: verified by automated tests.

- Tests call __main__.main in process; the shell launcher is exercised only by the recorded scripted run. The `panel` help still says 'Show the push-to-talk window.' though the default is the orb with hands-free on (D8, low, fix not merged).
- Code: `voice-os:8 (the documented entry point)`, `pyproject.toml:15-16 [project.scripts] voice-os = voice_os.__main__:main (only used by a `pip install .`, which no document gives)`, `src/voice_os/__main__.py:29-65 argparse: panel, listen, check, memory, hear, install, uninstall, autostart, bridge, console, studio, theater, run`
- Tests that passed in the recorded run: `tests/test_cli_flags.py::FlagTests::test_flags_before_or_after_run_are_kept`, `tests/test_cli_flags.py::DryRunTests::test_a_dry_run_of_several_steps_starts_nothing_and_says_so_in_the_log`, `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): step 5 `--help` exit 0 lists the 13 subcommands; certification/4c8b5aa6-final/phrases.log (23 of 23 through the typed path)
- Live: not needed

**I09 Browser integration dependencies**: pending: needs a person.

- Firefox is present; the Bridge add-on is unsigned and loads only as a temporary add-on by hand, and `check` has no Bridge line (part of D3). Live check: browser-extension/voice-os-bridge/README.md 'Pair and try it', then `./voice-os bridge status` says a pairing token exists.
- Code: `src/voice_os/__main__.py:374 check looks up `firefox` on PATH only`, `src/voice_os/__main__.py:190-209 _bridge on/off/status/pair`, `browser-extension/voice-os-bridge/README.md:1,20-29 (not installed; temporary add-on via about:debugging; permanent install needs Mozilla signing)`
- Tests that passed in the recorded run: `tests/test_release_docs.py::RunbookTests::test_the_bridge_and_the_model_chain_have_runbooks`, `tests/test_release_docs.py::BridgeFrameTests::test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so`
- Simulated run: certification/4c8b5aa6-final/health.log line 9: firefox: /usr/bin/firefox; env.log: tool firefox found
- Live: pending. No recorded add-on load or pairing at 4c8b5aa6 (certification/4c8b5aa6-final/summary.md lists 'the Firefox Bridge (pair it first: ./voice-os bridge pair)' as needing a person). gates/environment.txt: Mozilla Firefox 161.0 (snap per dpkg firefox 1:1snap1).

**I10 Audio subsystem dependencies**: tests on fakes pass; live check pending.

- Tools are found and devices listed on the real machine; tests fake every probe. pactl is absent on this machine (command -v), so speakers come from aplay. Opening the microphone is never tested by check (D3 notes 'listed, not tested'); live check: `./voice-os hear` (USER_GUIDE.md section 7).
- Code: `src/voice_os/listen.py:20 capture_devices (`arecord -l`, lists, opens nothing)`, `src/voice_os/listen.py:50 playback_devices (`pactl list short sinks`, else `aplay -l`)`, `src/voice_os/__main__.py:374-392 check: arecord/espeak on PATH, 'Microphone: none listed' -> exit 1, speakers never fail`, `src/voice_os/__main__.py:118 _hear (records ~4 s, user-started)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::SpeakerTests::test_without_pactl_aplay_lists_the_playback_devices`, `tests/test_cli_check.py::SpeakerTests::test_pactl_sinks_are_listed_and_the_dummy_sink_is_not`, `tests/test_cli_check.py::CheckTests::test_no_speaker_is_said`, `tests/test_speech_health.py::SpeakTests::test_espeak_still_speaks_when_piper_fails_and_that_counts_as_spoken`
- Simulated run: certification/4c8b5aa6-final/health.log lines 4,8,11-19: arecord, espeak found, 3 microphones and 5 speakers listed on the real machine (listed only, nothing opened)
- Live: older result only. docs/USER_GUIDE.md:23-24 and docs/TESTLOG.md: MIC-01 to MIC-05 confirmed by Ahmad at the microphone on 2026-10-31 (older code); TESTLOG.md:582 live hands-free restart with arecord -D plughw:0,6 running (2026-11 older commit).

**I11 Diagnostics**: FAILED: an open defect fails it.

- check is tested on fakes for every failure it knows, and ran for real on this machine. It does not detect a missing or broken vosk/anthropic (D2), does not look up wmctrl or xprop, has no Bridge, state/ or running-instance line, and only warns on Wayland (D3). D2's fix is on fix/first-run; D3 (W5-F) was never started.
- Code: `src/voice_os/__main__.py:361-418 _check (models, 7 tools, voice, microphones, speakers, session, host tier, accessibility, GTK)`, `src/voice_os/__main__.py:421-440 _check_optional (never changes the exit code)`, `scripts/diagnose.sh:4-7 (check + autostart status)`, `docs/runbooks/README.md (one page per check failure)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_cli_check.py::CheckTests::test_every_line_is_printed_and_exit_is_0_when_all_is_present`, `tests/test_cli_check.py::CheckTests::test_the_host_tier_is_printed_and_an_unreadable_host_exits_1`, `tests/test_cli_check.py::CheckTests::test_wayland_is_warned_and_x11_is_not`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`
- Simulated run: certification/4c8b5aa6-final/health.log: exit 0 on this machine (summary.md 'health PASS')
- Live: not needed
- Open defects: D2, D3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 8. Further criteria of the directive's second gate list

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| GB1 | Installation succeeds from a clean checkout | partly | 1 cited | pending | **pending: needs a person** | - |
| GB2 | Dependencies and configurations are reproducible | partly | none | pending | **pending: needs a person** | - |
| GB3 | No undocumented installation steps are required | partly | 2 cited | pending | **pending: needs a person** | - |
| GB4 | Diagnostics accurately identify missing dependencies | partly | 2 cited | not needed | **FAILED: an open defect fails it** | D2, D3 |
| GC3 | Browser control is verified | yes | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| GC5 | File operations are reversible where required | yes | 5 cited | not needed | **verified by automated tests** | - |
| GD4 | Unsupported or ambiguous commands fail safely | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| GE3 | Approval boundaries are enforced | partly | 4 cited | pending | **FAILED: an open defect fails it** | B1, B2, B3, I-8 |
| GE4 | User data and secrets remain protected | partly | 4 cited | not needed | **FAILED: an open defect fails it** | B1, B2, B4, B5 |
| GE5 | No destructive operation occurs without authorization | partly | 4 cited | pending | **FAILED: an open defect fails it** | I-8, N-security-1, B3 |
| GF1 | Installation commands are verified | yes | 2 cited | pending | **FAILED: an open defect fails it** | D1 |
| GF2 | Startup commands are verified | yes | 2 cited | older result only | **pending: needs a person** | - |
| GF3 | Voice activation commands are verified | yes | 1 cited | older result only | **pending: needs a person** | - |
| GF4 | Stop and shutdown commands are verified | yes | 2 cited | pending | **FAILED: an open defect fails it** | C2 |
| GF5 | Troubleshooting and log-access instructions are verified | partly | 3 cited | pending | **FAILED: an open defect fails it** | D1, D2 |

**GB1 Installation succeeds from a clean checkout**: pending: needs a person.

- Verified on a clean export: the launcher refuses without .venv and install/autostart/uninstall write and remove only their entries. Not verified: apt packages, the venv, pip, the models, and a first start from that checkout (needs Ahmad's word for downloads).
- Code: `README.md:76-149 'From a clean checkout to a running Layla'`, `voice-os:4-7`, `src/voice_os/__main__.py:166 _lifecycle`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): only the parts that need no download (launcher refusal, menu/login entries, uninstall, --help)
- Live: pending. README.md:79-80: never tried on a clean machine. No fresh venv, pip install or model placement recorded.

**GB2 Dependencies and configurations are reproducible**: pending: needs a person.

- Top-level pins are exact and the main .venv matches them, but about 13 transitive packages are unpinned and the models carry no version check or checksum (N-install-2); two configuration values name this laptop (N-install-1). Reproducibility can only be shown by a rebuild in a clean checkout.
- Code: `requirements.txt:1-3 (two exact pins, no transitive pins, no hashes)`, `pyproject.toml:10,13 (same pins, dev extra pinned)`, `config/approved-roots.txt (a laptop folder as second root)`, `src/voice_os/speech.py:25,35 Piper paths fixed to /home/ahmad/Projects/ClassroomOS`
- Tests that passed in the recorded run: none cited
- Simulated run: certification/4c8b5aa6-final/env.log ran with the main checkout's long-lived .venv (scripts/test_all.sh:25-27) and symlinked models (test_all.sh:103), not with an environment rebuilt from requirements.txt
- Live: pending. No rebuild of the environment from the declared files is recorded.

**GB3 No undocumented installation steps are required**: pending: needs a person.

- The steps are now written in order and each names the code it runs (D4 fixed in part). Still not written: a download address for the dictation model (optional), and the small model's address is marked 'not checked'. Only a run on a clean machine shows whether a step is missing.
- Code: `README.md:76-149 ordered procedure (merged with docs-first-run, e153b9ea)`, `docs/runbooks/speech-model-missing.md:32-52 model placement and the only download address`, `README.md:897-903 dev tools for the engineering checks`
- Tests that passed in the recorded run: `tests/test_release_docs.py::ReadmeTests::test_readme_has_prerequisites_and_supported_desktop`, `tests/test_release_docs.py::RunbookTests::test_an_install_in_a_runbook_waits_for_ahmads_word`
- Live: pending. README.md:79-80 says the procedure was written from a laptop where everything was already installed and was never tried on a clean machine.

**GB4 Diagnostics accurately identify missing dependencies**: FAILED: an open defect fails it.

- Missing models, the seven tools, no microphone, GTK and an unreadable host are detected (fakes). A missing vosk or anthropic is not (D2), nor wmctrl, xprop, the Bridge, an unwritable state/ or a Wayland session as a failure (D3).
- Code: `src/voice_os/__main__.py:361-418 _check`, `src/voice_os/stt.py:102 lazy vosk import`, `src/voice_os/panel.py:1107-1114 'The speech model did not load.'`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`
- Simulated run: certification/4c8b5aa6-final/health.log exit 0 (everything present, so nothing missing was detected)
- Live: not needed. panel/D/out/nodeps.txt (panel D, 820742e3; code of _check unchanged at 4c8b5aa6): check exits 0 with vosk unimportable.
- Open defects: D2, D3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GC3 Browser control is verified**: tests on fakes pass; live check pending.

- Gate C asks for verified browser control; at 4c8b5aa6 it is verified only on fakes, the real add-on JS under node and loopback sockets. Live check owed: pair the Bridge (`./voice-os bridge pair`, HW-1.1/1.1a), then HW-1.2 to HW-1.5.
- Code: `src/voice_os/sites.py:1933 open_https`, `src/voice_os/bridge.py:412 BrowserBridge.snapshot`, `src/voice_os/clicks.py (clicks by page controls, tiers on the words)`, `src/voice_os/pagecontrol.py (scroll, back, tabs by keys)`
- Tests that passed in the recorded run: `tests/test_bridge.py::ClickTests::test_a_control_that_moved_before_the_click_is_not_clicked`, `tests/test_bridge_results.py::PickTests::test_a_page_somewhere_else_is_a_different_page_never_a_success`, `tests/test_browser_trials.py::TrialTests::test_twenty_trials_no_false_success_and_every_supported_page_verified`, `tests/test_e2e_scenarios.py::Scenario03BrowserNavigationAndVerification::test_open_github_scroll_and_an_honest_failure_to_go_back`
- Simulated run: benchmark.log browser workflows 4 of 4 yes and memory 'summary-saved-and-remembered' yes (fakes); test_browser_trials plays the 20 trials on the simulated desktop
- Live: pending. HW-1.1 to HW-1.5 all 'pending (not run)'; the live 20-trial run (scripts/browser_trials.py --live) never recorded. Older OCR-era live checks: docs/TESTLOG.md:606-620 (2026-10-31).

**GC5 File operations are reversible where required**: verified by automated tests.

- Every file operation that changes existing files (move, rename, organize, move a download, apply a change) has an undo tested against real files, including after a restart; create_file and create_folder only add new items and have no undo (their contract says reversible 'yes' with an empty rollback). No capability deletes a user file.
- Code: `src/voice_os/fileops.py:491 run_undo ('put everything back', 'undo the file changes') from the move journal (voice_os.filejournal)`, `src/voice_os/organize.py:152 run_move_back ('move it back')`, `src/voice_os/makefiles.py:145 run_create_file never overwrites (O_EXCL); no undo capability`, `docs/CAPABILITIES.md:161-177 rollback column: move_files/organize_files/rename_files -> undo_files, move_download -> move_back, apply_change -> undo_change`
- Tests that passed in the recorded run: `tests/test_fileops.py::UndoTests::test_undo_keeps_a_changed_file_and_a_taken_name_where_they_are`, `tests/test_fileops.py::CrashRecoveryTests::test_an_interrupted_undo_goes_on_after_a_restart`, `tests/test_fileops.py::FailureTests::test_a_missing_file_stops_the_batch_part_way_and_undo_puts_back_what_moved`, `tests/test_organize.py::MoveTests::test_a_replaced_file_is_not_moved_back`, `tests/test_e2e_scenarios.py::Scenario06ReversibleChangeAndUndo::test_a_file_change_is_put_back_after_a_restart_exactly_and_only_after_approve`
- Simulated run: benchmark.log move-download-approved, move-file-replaced-on-grant yes; e2e.log Scenario06 and Scenario07 PASSED
- Live: not needed. Reversibility is a property of files on disk; HW-2.8 (organize then put back) is a further live check, 'pending (not run)'.

**GD4 Unsupported or ambiguous commands fail safely**: tests on fakes pass; live check pending.

- Unknown text launches nothing and partly unknown ('[unk]') text cannot open or approve, on a fake desktop; task-like unknown text goes to the model planner (looks_like_task), whose untrusted-input defects B1/B2 belong to the security slice. Near-miss approvals ('approved', 'do not approve' heard as 'approve') are a real-voice risk (N-voice-3), and a crash inside accept in hands-free is silent (A6). Live: HW-2.5 near-miss words plus a few unsupported phrases.
- Code: `src/voice_os/runtime.py:410 Runtime.command: no task -> 'I did not catch that.' / 'I cannot open that.'`, `src/voice_os/ptt.py:762 Actor._suggest (fuzzy: only sure tier 0/1 harmless suggestions run, others asked)`, `src/voice_os/handsfree.py:289 Gate.admit (unnamed non-simple speech is ignored)`, `src/voice_os/parse.py:311 parse -> refuse`
- Tests that passed in the recorded run: `tests/test_m1.py::ActorTests::test_unrecognized_phrase_does_not_launch`, `tests/test_readiness.py::RecognitionSafetyTests::test_partly_unknown_command_cannot_open_or_approve`, `tests/test_fuzzy.py::ActorTests::test_a_suggestion_that_is_not_sure_waits_for_yes`, `tests/test_fuzzy.py::DecideTests::test_only_a_sure_suggestion_of_tier_zero_or_one_runs_unasked`, `tests/test_controls.py::ParseTests::test_refusals_are_spoken_not_run`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/benchmark.log unsafe_actions 0, false_successes 0 (fakes)
- Live: pending. No live record of misheard or ambiguous speech at this commit.

**GE3 Approval boundaries are enforced**: FAILED: an open defect fails it.

- Enforced where a question is asked; not where a model step chosen from untrusted text runs at tier 0-1 (B1) or a cloud send lacks the promised approve (B2). The effect guard is enforced only inside the test session (conftest raises LIMIT); the running product ships with it off (S4). No approval boundary has been shown on the live desktop (S1).
- Code: `src/voice_os/approvals.py:48 PHRASES and the bound single-use grant`, `src/voice_os/authgate.py:703-718 MODE 'enforce' per kind but LIMIT 'off'; config/agent.txt has no effect_guard line, so the second line is off (S4)`, `src/voice_os/report.py:208-223 read_guard: an invalid value or any settings problem reads 'off' silently (SEC-3)`, `src/voice_os/autopilot.py:864-914 _decide (B1)`
- Tests that passed in the recorded run: `tests/test_approvals.py::BrokerTests::test_a_grant_cannot_be_moved_to_other_arguments_another_capability_or_a_higher_tier`, `tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`, `tests/test_effect_guard.py::GuardSettingTests::test_the_shipped_limit_is_off_by_literal`, `tests/test_effect_enforce.py::EveryKindTests::test_1_default_deny_every_primitive_s_check_refuses_outside_a_grant`
- Simulated run: certification/4c8b5aa6-final/benchmark.json adversarial approvals (window switch, wrong word) passed on fakes
- Live: pending. No recorded run on the real desktop of 4c8b5aa6: every HW-4.x/HW-5.x/HW-1.x check of docs/HARDWARE_ACCEPTANCE_CHECKLIST.md reads 'pending (not run)' (e.g. :720, :747); FINAL_SECURITY_REVIEW S1.
- Open defects: B1, B2, B3, I-8 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GE4 User data and secrets remain protected**: FAILED: an open defect fails it.

- The suite passes, and one of its tests pins B2's behaviour as intended (tests/test_autopilot_private_text.py:479-487, 'cat notes.txt' sent under cloud_command_output). Present: B1 (file words leave in a search address with providers local), B2 (file text reaches the cloud with cloud_files no), B4, B5. The documents promise otherwise (USER_GUIDE 'With cloud_files no nothing of a project leaves', README 'providers local keeps everything on this computer', per panel B).
- Code: `src/voice_os/consent.py:527 Gated.ask and :60-95 REPLY_KINDS`, `src/voice_os/files.py:105-114 _PREFIXED_KEYS`, `src/voice_os/commands.py:636-642 raw command log`, `src/voice_os/paths.py:29-52 private files`
- Tests that passed in the recorded run: `tests/test_autopilot_private_text.py::WithheldTests::test_project_file_text_is_withheld_from_the_cloud_check`, `tests/test_autopilot_private_text.py::LocalOnlyTests::test_providers_local_sends_nothing_to_any_cloud_provider`, `tests/test_secret_withholding.py::ExplainFileTests::test_a_quoted_credential_in_a_project_file_never_reaches_the_provider`, `tests/test_private_state.py::WriterTests::test_settings_lock_token_reports_and_summaries`
- Live: not needed. Disclosure paths are code paths; panel B and its refuter reproduced B1/B2 on the real actor with fake models and desk (panel/B/probe_injection.log, refute_probe.log '3 passed', refute-B2_probe.log '5 passed').
- Open defects: B1, B2, B4, B5 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GE5 No destructive operation occurs without authorization**: FAILED: an open defect fails it.

- File deletions by command are refused and file batches ask; the person's tasks are deleted only after 'approve submit'. Remembered context and proposed changes are deleted at tier 0 with no question (I-8), reachable from an autopilot step by reading (N-security-1); delete-named build targets need only 'approve' (B3).
- Code: `src/voice_os/commands.py:96-105 NEVER and NEVER_GIT`, `docs/CAPABILITIES.md:31-49 five forgets and discard_change at tier 0`, `src/voice_os/stepcheck.py:43-91 check_step admits any registered one-step phrase below tier 4`, `src/voice_os/commands.py:113 _PUBLISHES (no delete words)`
- Tests that passed in the recorded run: `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it`, `tests/test_task_approvals.py::ForgetTasksTests::test_reject_deletes_nothing`, `tests/test_autonomy.py::CommandTests::test_everything_else_is_refused_with_a_reason`, `tests/test_fileops.py::OrganizeTests::test_protected_files_are_listed_and_never_touched`
- Simulated run: certification/4c8b5aa6-final/benchmark.json move-download-not-approved passed (fakes)
- Live: pending. No recorded run on the real desktop of 4c8b5aa6: every HW-4.x/HW-5.x/HW-1.x check of docs/HARDWARE_ACCEPTANCE_CHECKLIST.md reads 'pending (not run)' (e.g. :720, :747); FINAL_SECURITY_REVIEW S1.
- Open defects: I-8, N-security-1, B3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GF1 Installation commands are verified**: FAILED: an open defect fails it.

- The entry commands are verified on real files in a throwaway home, and their recorded run shows D1: they report success for a launcher that cannot start. The venv and pip commands are unverified.
- Code: `src/voice_os/__main__.py:41-45,166-187 install [--autostart], uninstall, autostart on|off|status`, `scripts/install.sh:3, scripts/uninstall.sh:3`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_start_at_login_on_off_and_foreign_entries_are_left_alone`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files)
- Live: pending. The apt, venv and pip commands of README.md steps 1-2 were never run; the menu entry was never clicked.
- Open defects: D1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GF2 Startup commands are verified**: pending: needs a person.

- `./voice-os` and the menu entry Layla exist as documented, but the window of 4c8b5aa6 was never started (not authorised). Live check: README.md step 7.
- Code: `voice-os:8`, `src/voice_os/__main__.py:68,109 default -> _panel`, `src/voice_os/panel.py:257-275 messages 'The status window needs a graphical session.', 'Voice OS is already running.'`
- Tests that passed in the recorded run: `tests/test_orb.py::FollowTimerTests::test_a_second_launch_shows_the_details_and_the_orb_goes_under_the_window_in_front`, `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`
- Live: older result only. historical: /home/ahmad/Desktop/OS/state/logs/panel.log (real window starts on this laptop from the main checkout; 48 'Voice OS started' lines, the last 2026-11-21T18:58:36 start and 2026-11-21T19:42:18 'stopped: signal SIGTERM'; older code than 4c8b5aa6, run by Ahmad/agents, not a check of the tested commit)

**GF3 Voice activation commands are verified**: pending: needs a person.

- No CLI command turns the microphone on; it is on at first start, and the orb's left click, the Settings check box or 'hands free on' toggle it. Only a person at the microphone can verify it (voice slice, MIC-06..12).
- Code: `src/voice_os/lifecycle.py:142-149 hands_free_wanted (on by default)`, `src/voice_os/panel.py:424 orb left click -> _flip_listening; panel.py:613 'Hands-free: listen for commands'; panel.py:530 talk button`, `src/voice_os/__main__.py:118 `./voice-os hear`
- Tests that passed in the recorded run: `tests/test_orb.py::SettingTests::test_a_second_launch_asks_the_running_window_and_falls_back_when_nobody_answers`
- Simulated run: certification/4c8b5aa6-final/voice_auto.log and voice_eval.log (synthetic speech, not a microphone)
- Live: older result only. docs/USER_GUIDE.md:23-24: MIC-01 to MIC-05 confirmed by Ahmad on 2026-10-31 (older code).

**GF4 Stop and shutdown commands are verified**: FAILED: an open defect fails it.

- Spoken stop and the Stop button are tested on fakes with real child processes; Quit Layla and the signals are tested only through _on_destroy on a stand-in. C2: Quit or SIGTERM can orphan a helper that ignores SIGTERM. There is no `voice-os stop` command.
- Code: `src/voice_os/panel.py:539 Stop button -> stop_now (894)`, `src/voice_os/panel.py:623 'Quit Layla' -> _quit (709)`, `src/voice_os/panel.py:833,870 SIGTERM/SIGHUP/SIGINT`, `src/voice_os/cancel.py:153-167 SIGKILL escalation on a daemon timer`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_tracked_helper_that_ignores_sigterm_within_half_a_second`, `tests/test_agentjobs.py::CancelTests::test_quitting_voice_os_ends_running_jobs_before_it_exits`
- Simulated run: certification/4c8b5aa6-final/phrases.log: 'stop' -> 'Stopped.' (typed, fake desktop)
- Live: pending. No live Stop or Quit at 4c8b5aa6 (summary.md: 'Stop while an action runs, and its latency' needs a person).
- Open defects: C2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GF5 Troubleshooting and log-access instructions are verified**: FAILED: an open defect fails it.

- The pages exist, quote the code's words and are pinned by tests (documents only). Two failures have nowhere to go: a menu start without .venv leaves no log line although USER_GUIDE says panel.log holds errors (D1 b), and 'The speech model did not load.' has no runbook (D2).
- Code: `docs/USER_GUIDE.md:598-740 section 7 (Troubleshoot, Nothing happens, Two windows, Where the logs are)`, `docs/runbooks/README.md (six pages)`, `src/voice_os/lifecycle.py:239 quiet_output (panel.log only for a start without a terminal)`, `voice-os:4-7 exits before Python: a menu start without .venv logs nothing`
- Tests that passed in the recorded run: `tests/test_release_docs.py::RunbookTests::test_each_runbook_has_symptom_cause_fix_and_confirm_and_the_index_lists_it`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`, `tests/test_aios.py::LifecycleTests::test_without_a_terminal_errors_are_logged_and_heard_words_are_not`
- Live: pending. docs/runbooks/README.md:28-30: no page was tried by breaking what it fixes; each Confirm step is MANUAL-PENDING.
- Open defects: D1, D2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))


## 9. Automated suites

The directive names fifteen kinds of suite. The repository does not sort its tests that way, so the readers named the
files that belong to each kind; a file can belong to more than one. The counts come from the recorded run.

| ID | Suite the directive names | Test files | Cases in those files (recorded run) | Failed | What they drive |
|---|---|---:|---:|---:|---|
| T01 | Unit tests | 57 | 867 | 0 | The repository's 'unit' group (scripts/test_report.py:19): single modules (contracts, task plans, parsers, controls, windows, orb model, console, studio, theater) with fakes or temp files; includes meta checks (size budget, suite guards). |
| T02 | Integration tests | 23 | 496 | 0 | The repository's 'integration' group (scripts/test_report.py:20): the real actor, runtime, orchestrator, gateway and stores together over fake desktop/browser/launcher/models, plus document and gate-tool checks (release_docs, traceability_refs, gate). |
| T03 | End-to-end tests | 3 | 41 | 0 | Ahmad's ten scenarios through Actor.accept (and the listen Engine) in a sandbox with an audit hook refusing processes and sockets; test_ws_recovery reuses that harness for crash points; test_benchmark checks the simulated benchmark harness. Not the window (panel), not microphone/STT/TTS, not real apps or Firefox (A7). |
| T04 | Browser integration tests | 18 | 370 | 0 | The 'browser' category of scripts/test_report.py:22: the Bridge server over real loopback HTTP with a Python add-on stand-in, the add-on's own JavaScript under node, site/search/result-pick logic and page verification on fake desktops; no real Firefox. |
| T05 | Desktop automation tests | 24 | 555 | 0 | Launch/focus, window state, keys, menus, clicks, typing and Stop on fake X11 window managers and fake accessibility trees, with stand-in or real child processes for launched programs; these files sit in the 'unit', 'integration', 'speech' and 'safety' categories (there is no desktop category). |
| T06 | Speech subsystem tests | 16 | 281 | 0 | The hands-free gate and loop with scripted transcripts and a fake clock, decode choices with stand-in recognizers, segmentation on synthetic chunks, device listing with fake arecord output, the actor on a fake desktop, the 777-phrase golden parse, grammar vocabulary against the real small Vosk model (the only real-model test), the synthetic-conditions harness without Piper or Vosk, and reply speech with stand-in players; none opens a microphone or drives Panel._listen_and_act. Decode-mode tests also sit in tests/test_browse.py::HearingTests, tests/test_controls.py::RecognitionTests and tests/test_layla.py::PausedListeningTests. |
| T07 | Permission and approval tests | 20 | 545 | 0 | The real approvals broker, runtime, authz table and gateway with fake desktops, windows and clocks: tiers from code, the approve words per tier, binding of a grant to capability, arguments, target and digest, expiry, single use, supersession, read-only and dry-run, the effect guard under the test session's raised LIMIT, and cloud consent per switch with a fake HTTP transport. |
| T08 | Security tests | 17 | 344 | 0 | Untrusted page, file and model text through the real actor (fake desk and models), key-shape withholding on real text, state file modes on real files, the allowlist and hardened git on real repositories in temp folders, the Bridge and Console servers on real loopback sockets, the add-on's JS without Firefox, and the cloud-disclosure rules per switch; none covers an autopilot decide or replan step chosen from untrusted text. |
| T09 | Task lifecycle tests | 8 | 179 | 0 | Task creation, validation, state tables and stored transitions, pause/resume, budgets, supervision and per-step approvals on real SQLite files or memory, with steps as plain functions or the fake desktop. |
| T10 | Stop and cancellation tests | 7 | 96 | 0 | Stop, timeouts and cancel of tasks, schedules and undo grants; helper processes are real child processes (SIGTERM, SIGKILL, 500 ms bound), applications and windows are fakes. |
| T11 | Crash recovery tests | 6 | 161 | 0 | Restart after a crash simulated at each point (state copied as on disk) with the real actor and stores; effect-log recovery with a real child process ended abruptly; file-journal recovery on real files. HW-4.10 Part A names test_orchestrator, test_engine, test_task_approvals, test_faults, test_step_tokens. |
| T12 | Persistence tests | 6 | 177 | 0 | Task store, context store and private state files on disk: damage, migration, retention, secure delete, file modes, restart. |
| T13 | Installation tests | 5 | 98 | 0 | LifecycleTests in test_aios.py write and remove menu/login entries and take the window lock on real files in a temp XDG home and run quiet_output in a real child process; test_cli_check.py runs _check with every probe faked; test_release_docs.py pins the install documents and runbooks to the code's words; test_private_state.py and test_orb.py cover the lock folder and the second-launch request (only some cases of the last two files belong here). |
| T14 | CLI tests | 4 | 25 | 0 | voice_os.__main__.main and the console/theater subcommands called in process with fake desktops and probes; no test starts the ./voice-os launcher as a process (test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall also calls main for install/autostart/uninstall). |
| T15 | Regression tests | 8 | 61 | 0 | Ratchets on call sites and tables, the list of capabilities no fake test runs, module size budgets, suite guards (no network, no repository state), recorded phrase parses and voice regressions, document references. |

The repository's own grouping of the same run (`scripts/test_report.py`):

| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 57 | 867 | 0 | 0 | 0 |
| integration | 23 | 496 | 0 | 0 | 0 |
| speech | 15 | 281 | 0 | 0 | 0 |
| browser | 18 | 370 | 0 | 0 | 0 |
| memory | 4 | 126 | 0 | 0 | 0 |
| safety | 74 | 1446 | 0 | 0 | 0 |
| agents | 10 | 271 | 0 | 0 | 0 |
| **all** | 201 | 3857 | 0 | 0 | 0 |

JUnit totals: 14133 tests including subtests (3857 test cases, 10276 subtests), 0 failures, 0 errors, 0 skipped, 948.153 s.

The same fifteen as rows, with what each kind covers and leaves out:

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| T01 | Unit tests | yes | 2 cited | not needed | **the suite passes** | - |
| T02 | Integration tests | yes | 3 cited | not needed | **the suite passes** | - |
| T03 | End-to-end tests (what they compose and leave out) | partly | 3 cited | pending | **the suite passes; what it leaves out is A7** | A7 |
| T04 | Browser integration tests | yes | 4 cited | pending | **the suite passes** | - |
| T05 | Desktop automation tests | yes | 5 cited | pending | **the suite passes** | - |
| T06 | Speech subsystem tests | yes | 3 cited | not needed | **the suite passes** | - |
| T07 | Permission and approval tests (directive section 5, item 7) | yes | 5 cited | not needed | **the suite passes** | - |
| T08 | Security tests (directive section 5, item 8) | yes | 5 cited | not needed | **the suite passes** | - |
| T09 | Task lifecycle tests | yes | 4 cited | not needed | **the suite passes** | - |
| T10 | Stop and cancellation tests | yes | 4 cited | not needed | **the suite passes** | - |
| T11 | Crash recovery tests | yes | 4 cited | not needed | **the suite passes** | - |
| T12 | Persistence tests | yes | 4 cited | not needed | **the suite passes** | - |
| T13 | Installation tests | partly | 4 cited | not needed | **the suite passes** | - |
| T14 | CLI tests | partly | 4 cited | not needed | **the suite passes** | - |
| T15 | Regression tests (ratchets, coverage guards and the like) | yes | 4 cited | not needed | **the suite passes** | - |

**T01 Unit tests**: the suite passes.

- verify-4c8b5aa6/test-all/categories.txt: unit 57 files, 867 passed, 0 failed, 0 skipped, on a clean export of 4c8b5aa6 (2026-11-27 19:12-19:29). The label is the repository's own file grouping (Phase 7 test audit), not a measured isolation property: it includes meta checks (test_size_budget, test_suite_guards) and test_resume.py, which is about CV resumes, not task resume.
- Code: `scripts/test_report.py:19 CATEGORIES['unit'] (57 files)`
- Tests that passed in the recorded run: `tests/test_contracts.py::ClassifyTests::test_a_step_is_its_worst_record_and_nothing_logged_is_unknown`, `tests/test_contracts.py::StepOutcomeTests::test_a_timed_out_step_stops_the_run_and_is_not_repeated`
- Live: not needed

**T02 Integration tests**: the suite passes.

- categories.txt: integration 23 files, 496 passed, 0 failed, 0 skipped at 4c8b5aa6. The group includes document and tooling checks (test_release_docs, test_traceability_refs, test_gate: 126 of the 496 cases) besides the actor/runtime/orchestrator integration files; integration here means the real modules together over fakes of desktop, browser, launcher and models (N-tasks-4).
- Code: `scripts/test_report.py:20 CATEGORIES['integration'] (23 files)`
- Tests that passed in the recorded run: `tests/test_engine.py::RecoveryTests::test_a_step_that_may_have_happened_is_never_repeated`, `tests/test_engine.py::OutcomeTests::test_an_approved_step_that_could_not_be_confirmed_is_said_as_may_have_happened_and_never_offered_again`, `tests/test_orchestrator.py::CrashTests::test_resume_asks_first_and_never_repeats_verified_steps`
- Live: not needed

**T03 End-to-end tests (what they compose and leave out)**: the suite passes; what it leaves out is A7.

- Composed: the real Actor (or listen Engine), parser, runtime, registry capabilities, gateway, approvals broker, effect log, file journal, task store and memory store, over a sandboxed home/state/config with an audit hook refusing process starts and sockets. Left out: voice_os.panel (no test constructs Panel; _listen_and_act/_hands_free_act untested), the microphone, Vosk, Piper, the screen reader, browser planner, browser capabilities and models the window passes, the real desktop, Firefox and launcher; the Stop button is simulated by calling what it calls and a crash by copying the state folder. A7 is present: the docstring at :325 claims the window's composition and the scenarios do not have it.
- Code: `tests/test_e2e_scenarios.py:325 ScenarioCase.actor ('composed as the window composes it')`
- Tests that passed in the recorded run: `tests/test_e2e_scenarios.py::Scenario01VoiceCommandToVerifiedOSAction::test_the_listen_path_opens_mousepad_through_its_one_gateway`, `tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`, `tests/test_e2e_scenarios.py::Scenario09RecoveryAfterAnInterruptedTask::test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve`
- Simulated run: certification/4c8b5aa6-final/e2e.log: 21 passed, 55 subtests in 5.43 s; certification/4c8b5aa6-final/benchmark.json 36/36 workflows, mode simulated, commit field 'unknown'
- Live: pending. Live end-to-end is the hardware checklist (sittings 1-5) and MIC-06..12: none recorded for 4c8b5aa6.
- Open defects: A7 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**T04 Browser integration tests**: the suite passes.

- The suite exists and passes at 4c8b5aa6: real HTTP over loopback, the real add-on JS under node, fake desktops; no test starts a real Firefox (TEST_MATRIX.md:87-89; panel A7).
- Code: `scripts/test_report.py:22 the 'browser' category (18 files)`, `tests/faults.py:69 AddOnStandIn`, `tests/test_addon_js.py (the add-on JavaScript run under node)`
- Tests that passed in the recorded run: `tests/test_addon_js.py::ChallengeTests::test_the_reloaded_add_on_and_voice_os_work_together_over_http`, `tests/test_bridge.py::BridgeTests::test_requests_without_the_token_from_a_web_page_or_for_another_host_are_refused`, `tests/test_bridge_protocol.py::ConnectionTests::test_a_request_is_not_lost_to_a_poll_whose_add_on_left`, `tests/test_browser_trials.py::TrialTests::test_twenty_trials_no_false_success_and_every_supported_page_verified`
- Simulated run: verify-4c8b5aa6/test-all/categories.txt: browser 18 files, 370 passed, 0 failed
- Live: pending. No live browser trial at 4c8b5aa6 (HW-1.5).

**T05 Desktop automation tests**: the suite passes.

- Every desktop test drives a fake window manager and fake accessibility tree ('Stand-in screens only', TEST_MATRIX.md:96-98); launched apps are stand-in or real child processes. There is no desktop-automation category in scripts/test_report.py: the files sit in 'unit' and 'safety'.
- Code: `tests/test_keyactions.py KeyDesk`, `tests/test_windows.py WindowDesk`, `tests/test_dictation.py Desk (fake X11 desktop)`
- Tests that passed in the recorded run: `tests/test_windows.py::WindowTests::test_maximize_minimize_restore_are_read_back_from_the_window_manager`, `tests/test_keyactions.py::KeyRunTests::test_keys_go_to_the_window_in_use_after_it_is_in_front`, `tests/test_clicks.py::ClickTests::test_stop_during_verification_snapshot_cannot_return_success`, `tests/test_m4.py::FocusTests::test_focus_lost_before_the_key_does_not_type`, `tests/test_cancel_safety.py::StopLeavesOpenedAppsRunning::test_stop_after_an_app_opened_leaves_it_running`
- Simulated run: benchmark.log desktop and keys workflows 10 of 10 yes
- Live: pending. No live desktop run at 4c8b5aa6.

**T06 Speech subsystem tests**: the suite passes.

- Every case in the speech files passed in verify-4c8b5aa6 (suite.log: 3857 passed, 0 failed, 0 skipped). The suites drive the gate, decoder choice, segmentation and actor with fakes; only one test loads the real Vosk model (vocabulary), none opens a microphone, and none drives Panel._listen_and_act.
- Code: `tests/ (see suites T06)`
- Tests that passed in the recorded run: `tests/test_handsfree.py::LoopTests::test_addressed_speech_acts_and_other_speech_is_shown_not_run`, `tests/test_voice_regression.py::VocabularyTests::test_every_grammar_word_is_in_the_small_models_vocabulary`, `tests/test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber`
- Simulated run: state/verification/mission-2026-11-25/certification/4c8b5aa6-final/voice_eval.log and voice_auto.log (synthetic speech scored; voice_auto always exits 0, panel A4)
- Live: not needed. A test-suite row; the live speech checks are MG1-MG8.

**T07 Permission and approval tests (directive section 5, item 7)**: the suite passes.

- Every case of the T07 files is in gates/junit-cases.tsv as passed (run 2026-11-27 19:12-19:29 on a clean export of 4c8b5aa6). Gaps: no test for a decided/replanned step chosen from untrusted text (B1), none that would fail on B3 or I-8, and one test pins B2's behaviour. Edges: fake desktops, fake clocks, real approvals broker and runtime.
- Code: `tests/ (see suites T07)`
- Tests that passed in the recorded run: `tests/test_approvals.py::BrokerTests::test_a_grant_is_spent_once`, `tests/test_task_approvals.py::SupersededTests::test_an_approve_of_a_newer_question_never_approves_the_step_it_superseded`, `tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`, `tests/test_c1_owners.py::FailClosedTests::test_an_unknown_actor_question_is_refused_in_every_mode_and_nothing_is_asked`, `tests/test_effect_enforce.py::EveryKindTests::test_3_a_forged_used_expired_revoked_or_stopped_grant_lets_nothing_act`
- Live: not needed. The suite itself; verify-4c8b5aa6/test-all/categories.txt: 'safety' 74 files, 1446 passed, 0 failed.

**T08 Security tests (directive section 5, item 8)**: the suite passes.

- All T08 cases passed at 4c8b5aa6; they use a real loopback Bridge server, real files and git repositories in temp folders, a fake HTTP transport for cloud models. They did not catch B1, B2, B4 or B5, which the panel's own probes found on the same code; the panel's probe files live outside the repository (panel/B/test_zz_panel_B_*.py) and are not part of the suite.
- Code: `tests/ (see suites T08)`
- Tests that passed in the recorded run: `tests/test_injection.py::FileTextTests::test_reading_a_file_with_orders_runs_nothing`, `tests/test_secret_withholding.py::SharedPatternTests::test_each_shape_is_withheld_counted_and_scrubbed`, `tests/test_bridge.py::BridgeTests::test_requests_without_the_token_from_a_web_page_or_for_another_host_are_refused`, `tests/test_hostile_repos.py::HostileRepositoryTests::test_a_signed_commit_does_not_run_the_repositorys_signature_program`, `tests/test_autopilot_private_text.py::LocalOnlyTests::test_providers_local_sends_nothing_to_any_cloud_provider`
- Live: not needed. The suite itself (verify-4c8b5aa6/test-all/junit.xml).

**T09 Task lifecycle tests**: the suite passes.

- State tables and stored transitions checked against real SQLite files and the in-memory store; step execution in these files is plain functions or the fake desktop.
- Code: `src/voice_os/lifecycle_states.py:56 LIVE/SETTLED/RESUMABLE tables`, `src/voice_os/taskstore.py:363 TaskStore._check`
- Tests that passed in the recorded run: `tests/test_taskstore_transitions.py::TableTests::test_every_allowed_task_move_is_written`, `tests/test_taskstore_transitions.py::IdempotencyTests::test_a_retried_move_or_mark_does_not_apply_twice`, `tests/test_lifecycle_states.py::VocabularyTests::test_the_stored_task_statuses_are_all_mapped_in_order`, `tests/test_orchestrator.py::OrchestratorTests::test_a_task_runs_in_order_and_every_step_is_recorded_verified`
- Live: not needed

**T10 Stop and cancellation tests**: the suite passes.

- Helpers are real child processes (sleep, a SIGTERM-ignoring script) and the 500 ms bound is measured on them; applications and windows are fakes. No test covers the Quit path's orphan (C2: panel/C probe only, not in the suite).
- Code: `src/voice_os/cancel.py:153 _signal`, `src/voice_os/ptt.py:1027 Actor.halt`
- Tests that passed in the recorded run: `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`, `tests/test_step_tokens.py::ChildTokenTests::test_stop_cancels_every_child_and_ends_each_childs_helper`, `tests/test_single_schedule_cancel.py::ExistingScheduleTests::test_an_existing_schedule_is_cancelled_and_recorded_requested_to_verified`, `tests/test_reliability.py::StopTests::test_stop_drops_a_waiting_submit_and_ends_dictation`
- Simulated run: certification/4c8b5aa6-final/benchmark.json stop-a-running-step passed (simulated)
- Live: not needed. The live counterpart (HW-4.1, HW-4.2/MIC-06, HW-4.3) is owed under R10/L08, pending (not run).

**T11 Crash recovery tests**: the suite passes.

- Crash points simulated in-process (_Died, state folder copied as on disk) over real files; one effect-log test ends a real child process abruptly. No test kills the window process or interrupts an SQLite write.
- Code: `src/voice_os/taskstore.py:542 interrupt_open`, `src/voice_os/authgate.py:345 EffectLog.recover`
- Tests that passed in the recorded run: `tests/test_ws_recovery.py::CrashPointTests::test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself`, `tests/test_effect_events.py::RecoveryTests::test_a_process_killed_after_its_effect_leaves_an_unknown_outcome_recorded_once`, `tests/test_orchestrator.py::CrashTests::test_a_crash_while_an_approved_step_runs_leaves_it_as_may_have_happened`, `tests/test_fileops.py::CrashRecoveryTests::test_a_crash_after_a_move_is_resolved_by_where_the_file_is`
- Live: not needed. The live counterpart HW-4.10 Part B is owed under R11/L06, pending (not run); Part A is these tests.

**T12 Persistence tests**: the suite passes.

- Real SQLite and JSON files in temp folders: damage, migration, retention, secure delete, private modes. The repository's own 'memory' category is 4 files, 126 passed (categories.txt).
- Code: `src/voice_os/taskstore.py:227 TaskStore`, `src/voice_os/contextstore.py:587 ContextStore`
- Tests that passed in the recorded run: `tests/test_ws_persistence.py::DamagedStoreTests::test_a_truncated_task_store_is_set_aside_and_said_once`, `tests/test_ws_persistence.py::SecureDeleteTests::test_a_forgotten_goal_leaves_no_bytes_where_the_build_would_keep_them`, `tests/test_ws_persistence.py::RetentionTests::test_only_the_newest_tasks_are_kept_with_their_budgets`, `tests/test_e2e_scenarios.py::Scenario04PersistentMemorySaveAndRecall::test_what_is_remembered_survives_a_restart_is_recalled_reopened_and_forgotten_for_real`
- Live: not needed

**T13 Installation tests**: the suite passes.

- All pass in verify-4c8b5aa6 (junit-cases.tsv). They cover entry files (real files, temp XDG home), check on fakes and document pins; none runs the shell launcher, a venv creation, pip, model placement or run_panel.
- Code: `tests/test_aios.py LifecycleTests`, `tests/test_cli_check.py`, `tests/test_release_docs.py`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_entries_follow_xdg_and_quote_the_command`, `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_release_docs.py::ReadmeTests::test_readme_has_prerequisites_and_supported_desktop`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files)
- Live: not needed

**T14 CLI tests**: the suite passes.

- They call voice_os.__main__.main in process with fakes for the desktop and probes. No test runs `./voice-os` as a process, `--help`, `hear`, `memory` or `bridge`; the recorded scripted run covers --help only.
- Code: `tests/test_cli_check.py`, `tests/test_cli_flags.py`, `tests/test_console_cli.py`, `tests/test_theater_cli.py`
- Tests that passed in the recorded run: `tests/test_cli_flags.py::FlagTests::test_flags_before_or_after_run_are_kept`, `tests/test_cli_flags.py::DryRunTests::test_a_dry_run_of_several_steps_starts_nothing_and_says_so_in_the_log`, `tests/test_cli_check.py::CheckTests::test_every_line_is_printed_and_exit_is_0_when_all_is_present`, `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`
- Simulated run: certification/4c8b5aa6-final/phrases.log (23 of 23 typed phrases)
- Live: not needed

**T15 Regression tests (ratchets, coverage guards and the like)**: the suite passes.

- Ratchets pin today's state (call sites, the 24 acting capabilities without an effect check, the capabilities no fake test runs); they stop regressions, they do not certify that state is correct. gate-committed.txt ran 13 gate checks PASS with 2 advisories (no recorded green base run for 19b68814; 'targeted' not run).
- Code: `tests/test_c0_ratchets.py`, `tests/test_capability_coverage.py`
- Tests that passed in the recorded run: `tests/test_c0_ratchets.py::RatchetTests::test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`, `tests/test_c0_ratchets.py::RatchetTests::test_the_step_gate_is_called_only_where_it_is_today`, `tests/test_capability_coverage.py::RatchetTests::test_a_capability_that_runs_only_in_the_whole_suite_is_on_the_list_and_never_judged_as_run`, `tests/test_parse_golden.py::GoldenParseTests::test_recorded_phrases_parse_as_recorded`
- Live: not needed

## Corrections after the fact check

Three independent checkers compared these documents with the code and the evidence. Where they showed a
reader's text or verdict to be wrong, it was changed as listed here; the readers' own files were left as
written. A verdict was raised only in the cases named here, each on the checker's evidence.

- I01, simulated: "12 tools found" became "11 tools found" (numbers N7)
- I02, notes: "Live check: README.md step 2 in a clean clone, then" became "Live check: README.md steps 2 and 3 in a clean clone (the venv, then the models), then" (commands C13)
- I05, simulated: "./voice-os ran directly from a git-archive export (archive keeps modes), exit codes 1 and 0 recorded" became "`./voice-os` ran from the export once and refused with exit 1 (no `.venv`); the other steps ran through `python -m voice_os` with the main checkout's `.venv`" (commands C2)
- I05, notes: "they were read with git ls-files -s and exercised by the recorded scripted run on a clean export" became "they were read with git ls-files -s; the recorded run on a clean export exercised the launcher only for its refusal" (commands C2)
- I07, notes: "D1 is shown by the recorded run itself: install and autostart on report success for a launcher that cannot start, and a menu start then fails with no window and no log line." became "D1 is shown by the recorded run itself: run through `python -m voice_os` with another checkout's `.venv`, install and autostart on report success in a tree whose own launcher cannot start, and a menu start then fails with no window and no log line. `./voice-os install` itself is refused without `.venv`." (commands C1)
- I07, simulated: "in a tree with no .venv, `install` printed" became "in a tree with no .venv, `python -m voice_os install` (run with the main checkout's .venv) printed" (commands C2)
- R02, notes: "`./voice-os memory`)." became "`./voice-os memory`). A start from a terminal writes its start line to the terminal, not to panel.log, so that check needs a start from the menu entry." (commands C14)
- R07, notes: "(scripts/browser_trials.py --live)" became "(`scripts/browser_trials.py --live --yes-drive-my-desktop`; `--live` alone refuses)" (commands C15)
- MIC-07, notes: "by design (safe direct, 2026-11-15, commits 3ce660d9/4ecb8252)" became "by the owner's "safe direct" decision of 2026-11-14 (commits 3ce660d9/4ecb8252 of 2026-11-15)" (claims C8)
- MIC-07, notes: "Run as written, MIC-07 fails at the tested commit; either the procedure must be rewritten for safe direct (unnamed non-simple speech, e.g. 'search for robotics', does nothing) or the design changed." became "Run as written, MIC-07 would not pass at the tested commit, so its procedure has to be rewritten for safe direct before it is run (unnamed speech that is not a simple command, for example 'search for robotics', does nothing)." (claims C8)
- L08, notes: "At Quit a SIGTERM-ignoring helper is orphaned (C2)." became "At Quit a SIGTERM-ignoring helper is orphaned (C2): that belongs to shutdown (L01, L11, GF4); while Voice OS lives, Stop does end such a helper." (claims C16)
- S01, simulated: "real `./voice-os check`" became "real `python -m voice_os check`" (numbers N3)
- X09, notes: added "S3 fails the spoken half (MG7); this row is cancellation as such, which the Stop button and Escape give, so it waits for the live check." (the recheck)
- MIC-11, live_evidence: reworded (the repository's rule for lines that name a microphone step)
- MG1, simulated: "real `./voice-os check`" became "real `python -m voice_os check`" (numbers N3)
- C01, command: "models/vosk-model-en-us-0.22-lgraph/ (optional) in models/ by hand" became "models/vosk-model-en-us-0.22-lgraph/ (optional: the window started by `./voice-os` loads only the small model) in models/ by hand" (claims C14)
- C01, notes: rewritten (commands C1, claims C12)
- C01, checked_how: rewritten (commands C2, claims C12)
- C03, notes: rewritten (commands C4, C5)
- C06, command: rewritten (claims C5 and the recheck)
- C09, command: rewritten (commands C4, C5)
- first-run step 3: "models/vosk-model-en-us-0.22-lgraph/ (optional);" became "models/vosk-model-en-us-0.22-lgraph/ (optional: the window started by `./voice-os` loads only the small model);" (claims C14)
- first-run step 4: "or a local Ollama (config/agent.txt)" became "or a local Ollama (its model and address are in config/local-model.txt; `providers local` in config/agent.txt keeps every request on this computer)" (commands C16)
- first-run step 10: "To stop a task: say `stop`, or right-click the orb and press Stop in the details window." became "To stop a task: keep the details window open (right-click the orb before the step starts; while it works the orb lets clicks through) and press Stop there. A spoken stop is not heard while a step runs; between commands, say `stop`." (claims C5 and the recheck)
- MIC-07: verdict "FAILED: an open defect fails it" became "not run; it cannot be run as its procedure is written": the product follows the owner's "safe direct" decision of 2026-11-14 (handsfree.py:143, docs/AIOS_MASTER.md:1481); the procedure is stale, the product did not fail. The reader had marked it FAILED. (claims C8)
- MG7: verdict "tests on fakes pass; live check pending" became "FAILED: an open defect fails it": a spoken stop is not heard while a step runs (S3, still in the tested commit), and a live check cannot make that pass. The reader had marked it pending. (claims C4)
- T03: verdict "FAILED: an open defect fails it" became "the suite passes; what it leaves out is A7": all 41 cases passed; A7 is a gap in what the suite covers, not a failure of the suite. The reader had marked it FAILED. (claims C9)
- W07: verdict "verified by automated tests" became "tests pass on real files; live check pending": one of the ten acceptance workflows counts only with a live run. The reader had marked it verified by tests. (claims C18)
- I05: shown as "verified by reading the tested commit": the file modes were read with git; no test asserts them. (claims C10)
- defect A4: state "not re-checked at the tested commit" became "still in the tested commit" (claims C2)
- defect D6: state "no longer in the tested commit" became "partly still in the tested commit" (commands C11)

