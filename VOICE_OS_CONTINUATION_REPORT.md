# Voice OS continuation report

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](docs/VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](docs/VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST by `state/verification/mission-2026-11-25/reports.py` from the files on disk. It describes the local
branch `integrate/finish-2026-11-22` at `4c8b5aa6`. Deadline of this run: 2026-11-27 20:17 MST.

Words used here: **implemented** = committed on a branch; **tested** = its own tests and the gate passed;
**verified** = an independent reviewer approved it and it is merged into the candidate, whose whole suite passed;
**awaiting manual acceptance** = needs Ahmad at the microphone or the desktop; **blocked** = cannot move without a decision;
**release-ready** = nothing in this report is release-ready: see "Release".

## Repository

- Candidate: `integrate/finish-2026-11-22` = `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9` (local only), version 1.0.0.
- `main` = `19b68814`, `origin/main` = `19b68814`. Nothing was merged into `main` and nothing was pushed.

## Completed tasks (verified: reviewed, merged, whole suite of the candidate passed)

- **W2-0b review-fixes-reliability** (in the candidate: 66cb05fa 2026-11-27 10:09 MST)
  - done: R3 browser's own fields never a fill target (forms.py) — 3f37b6e1; tests/test_form_review.py::AddressBarTests; decisions D1
  - done: R4 page read before the browser's bars (forms.py) — 589fc176 + pin repair 7c522d30; tests/test_form_review.py::CrowdedWindowTests; decisions D2, D3
  - done: R5 untested_files bounded, cancel token, no whole-file read — 129f276a; tests/test_dev_answers.py::UntestedFilesTests (3 new); decisions D4
  - deferred: R5 remainder: patches._risks passes ctx.cancel to untested_files — src/voice_os/patches.py:605 is outside this batch's files; change and test described in decisions D4
  - done: R6 files/devtools import cycle — af2da7c8; tests/test_review_reliability.py::FilesAndDevtoolsTests; decisions D5
  - done: R11 arecord -l with timeout=5, SubprocessError contained — f2dbaf29; listen.py:20; tests/test_review_reliability.py::CaptureListingTests; decisions D6
  - done: R10 tests that depend on the machine — d5db9d4a; tests/test_dev_answers.py::MachineIndependenceTests, BridgeLossTests spy; decisions D7. test_effect_guard.py bounds are W2-0a's
  - deferred: R8 CHANGELOG Upgrading — CHANGELOG.md absent at base; three sentences for the integrator in docs/status.d/review-fixes-reliability.md (be944535)
  - review `review-r1-full.json` at `be944535`: approve_with_nits; blocking: none; other notes: 5
- **W2-C bridge-challenge** (in the candidate: b1741c3b 2026-11-27 11:08 MST)
  - done: p7-p8 NFR-002.3 server proves the pairing token (HMAC-SHA256 over nonce|context|port) before the add-on sends anything — 5fc8b9b5; bridge.py proof, POST /v1/challenge; background.js proved/same/proofOf; tests/test_bridge.py::ChallengeTests (6), tests/test_addon_js.py::ChallengeTests (12); decisions D1-D4
  - done: FINAL_SECURITY_REVIEW S11 cap the Bridge server's concurrent connections (coordinator's extra item, own commit after the challenge) — 1cbd8cbf; bridge.py _Server, MAX_CONNECTIONS=32 (console's code); tests/test_bridge.py::ConnectionCapTests; decision D5
  - done: Pairing and target identity audit (directive P0-6) — ac1be889 tests only; every property held; tests/test_bridge.py::PairingAuditTests (4), tests/test_addon_js.py::TargetTests (2); table in decision D6
  - done: base SPEC-8.6 (snapshot part): field label and maxLength in the snapshot and typed result — 3e04996b; content.js limitOf + focused; bridge.py Element.limit/focused; tests/test_addon_js.py::FieldFactsTests, tests/test_bridge_protocol.py::FieldFactsTests; label already = name; ptt.py untouched; decision D7
  - review `review-r1-correctness.json` at `3e04996b`: approve_with_nits; blocking: none; other notes: 6
  - review `review-r1-security.json` at `3e04996b`: approve_with_nits; blocking: none; other notes: 6
- **W2-F budget-and-guards** (in the candidate: 080bf045 2026-11-27 11:25 MST)
  - already_met: Host-memory isolation (fix/test-host-memory) — tests/conftest.py::_host_memory_is_roomy and tests/test_host_isolation.py at BASE; kept as is
  - done: R2: http.client.HTTPException in _ask_model, _ask_prompt and LocalModel.ask — 7a98e2ec; tests/test_routes.py::CutAnswerTests (3 tests, failed first); assistant.py clause per coordinator-answer-2.md; the chain-level catch dropped (decisions D1)
  - done: C-6 / NFR-012 guard: no test opens a non-loopback, non-AF_UNIX socket — e9f26972; tests/conftest.py NetworkGuard (audit hook from pytest_configure); tests/test_suite_guards.py::NetworkGuardTests::test_a_non_loopback_connect_fails_the_test (+2, + test_this_session_is_guarded)
  - done: NFR-006.2: a test module that changes state/ fails — 9e2d7c0f; tests/conftest.py _state_is_left_alone; tests/test_suite_guards.py::StateGuardTests::test_a_write_under_state_fails_the_module (+1, + test_this_session_watches_the_repository_state)
  - done: LLM-004 / NFR-012 cap / AIOS-G3: per-day spend cap per provider — c643bd11 (cap in llm.py/report.py, config comment; tests/test_spend_cap.py::CapTests, SettingsTests; decisions D5) + 2f440a1c (Actor.accept says it once; SpokenTests; D6); coordinator-answer-3/4
  - done: NFR-006: capability coverage ratchet (tests/test_capability_coverage.py) — 06e6d703; tests/gateway_sentinel.py records each capability it sees run; tests/test_capability_coverage.py NEVER_RUN (116 of 159) + RecordTests/RatchetTests; conftest judges the T6 suites' record (cov-green.txt, mutation cov-mutation.txt); decisions D7
  - deferred: LLM-001 (stretch): route_by cost|latency|fixed — coordinator-answer-5.md; decisions D8: one rule over every route would undo the hand-made route orders of config/agent.txt (change asks openrouter-pro first on purpose), it changes the order the consent question names (security lens), nobody would meet its default; planned as W4-H route-by
  - review `review-r1-full.json` at `88107254`: approve_with_nits; blocking: none; other notes: 3
- **W5-E docs-first-run** (in the candidate: e153b9ea 2026-11-27 16:42 MST)
  - done: D4 first-run procedure in README + USER_GUIDE pointer — f94f1150; README 'From a clean checkout to a running Layla'; each step checked against code at 820742e3 (decisions D4); never tried on a clean machine (MANUAL-PENDING)
  - done: D5 USER_GUIDE Status and Layla describe the base — b0c51018; history pointed at TESTLOG/log.d
  - done: D6 menu entry and control names as the screen shows them — a8b313a2; panel.py labels, lifecycle.entry_text; pin moved tests/test_release_docs.py ReadmeTests.test_run_configure_disable_and_uninstall_are_there
  - done: D7 developer tools for the engineering checks — f0d32547; pyproject.toml dev extra pins; requirements.txt has only vosk, anthropic
  - done: A2 (documentation half) KNOWN_LIMITS names requests with no capability — b655ebb2; KNOWN_LIMITS s1 (terminal in folder, copy file, single-file rename) and s2.7 (directive wording); registry.py run_launch, apps.py APPS['terminal'], commands.py RULES, fileops.py _RENAME/_MOVE, ptt.py Actor; panel A dry runs
  - already_met: C1 do not edit docs/runbooks/no-microphone.md (W5-B's file) — git diff --stat 820742e3..HEAD does not list it
  - review `review-r1-full.json` at `b655ebb2`: approve_with_nits; blocking: none; other notes: 5

## Remaining tasks, in priority order

- **W5-S untrusted-steps** (not in the candidate: branch `authz/untrusted-steps`)
  - nothing built yet
- **W2-0a review-fixes-security** (not in the candidate: branch `fix/phase9-security` at `a7cadd41`)
  - done: SEC-1 (P1) never call a listing official because its name matches — a8373039; tests/test_addon_store.py::OfficialTests (4 new + 1 pin changed); decisions D1
  - done: SEC-2 (P2) a bare publisher name picks nothing after a tie; declines drop the offer — badf3e7e; TieTests::test_a_decline_drops_the_choice_and_asks_for_no_install, ::test_every_decline_word_drops_the_choice_even_where_a_listing_carries_it, ::test_a_publisher_s_name_alone_picks_nothing_and_by_or_from_does; D2
  - done: R12 (P3) a tie's offer does not outlive Stop — bc4e634e; authgate.stops() counted in Gateway.stop_now, installcap._Offer.stops; TieTests::test_a_choice_offered_does_not_outlive_stop; D3
  - done: SEC-5 (P3) listing name and publisher cleaned like the summary — 21c69b50; amo._printable/_line, NAME_MOST 60, PUBLISHER_MOST 120; ListingTextTests (2 tests); D4
  - partial: SEC-3 (P2) the guard switch does not fail open silently — a1e45b50; report._unreadable/read_guard, __main__ check line; test_effect_guard.py::GuardSettingTests::test_a_guard_value_it_cannot_read_is_a_settings_problem_that_names_the_line, test_cli_check.py::CheckTests::test_the_guard_s_mode_is_printed; D5. The window's start-log line (panel.py) was moved by the coordinator to W2-D (WAVES.md, W2-D 'SEC-3 remainder'), not this batch's file
  - done: SEC-4 (P3) authgate rollback comment names the real switch — 5f58269c; authgate.py:699-701: every MODES entry 'off' (MODE covers only unnamed kinds; limit() resets LIMIT at start); D6; comment only, no test
  - done: R7 (P3) a later pipeline step's effect-log writes are not made under Pipelines._lock — 8dab7314; agentpipes.Pipelines._start/_marked/_launch(stopped=); StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts, ::test_a_stop_that_lands_as_a_later_step_s_job_starts_ends_that_job_and_says_the_step_was_cancelled; D7
  - done: Guard readiness (a) live() treats a grant past its expiry or its step's time limit as not live — e2a1785d; authgate.Gateway.executing live()/stopped_since(); test_effect_guard.py::LiveTests (2); D8 written before the code, own commit
  - done: Guard readiness (b) INSTALL_EXTENSION.effects names every kind the real installer produces — 6b49eea0; installcap.py:381 + clipboard, keys, type; test_effect_enforce.py::InstallerEffectsTests (real install_addon, fake primitives, enforce, tier-3 grant); D9
  - already_met: Guard readiness (c) FINAL_SECURITY_REVIEW S7 agents._spawn, lifecycle.raise_window — at base: agents._spawn in PRIMITIVES (authgate.py:747, require at agents.py:70); lifecycle.raise_window in INTERNAL (authgate.py:788); pinned by test_effect_guard.py InternalEntryTests/PrimitiveTests
  - done: R13 (P3) media.read_tool and run_tool share one private subprocess helper — 696a6d3b; media._output shared by run_tool (after require) and read_tool (reads only); test_effect_enforce.py::MediaReadTests::test_a_read_and_a_change_make_their_program_call_through_one_helper; D10
  - review `review-r1-correctness.json` at `696a6d3b`: request_changes; blocking: C1 (medium) Guard readiness (a) refuses a cloud model fallback in the same consented send once 30 s have passed (enforce), and records a false not_live (observe); C2 (low) R7's first test does not test the 'that step then never starts' half of its name: it passes with the marked refusal removed; other notes: 6
  - review `review-r1-security.json` at `696a6d3b`: request_changes; blocking: S1 (medium) SEC-1's store mark ('which the store recommends') can be said for a look-alike by its own publisher text; S2 (medium) R7: 'cancel the pipeline' landing as a later step's job starts says the step never started and records it verified, while the agent ran; S3 (medium) R7's first test passes with the 'stopped=marked' fix removed: it does not check 'that step then never starts'; other notes: 2
- **W2-A confirm-forgets** (not in the candidate: branch `authz/confirm-forgets` at `34df80a8`)
  - done: I-8 memory forgets tier 2 with preview and bound fingerprint — 4af0c912; tests/test_confirm_forgets.py::ForgetAsksTests; decisions D1; forget_context verify_level effect, NOT_EFFECT_VERIFIED count stays 24
  - done: I-8 discard_change tier 2, bound to the proposal id — 87e8b66b; tests/test_confirm_forgets.py::DiscardAsksTests; decisions D2
  - done: I-7 read_report private (audit keeps a length) — f97c6a88; tests/test_confirm_forgets.py::PrivacyTests::test_read_report_leaves_a_length_in_the_audit_log
  - done: REQ-P8-005.2 planner_notes gives each remembered item's age — 85343e6e; tests/test_contextstore.py::PlannerNoteTests; decisions D4
  - done: REQ-P8-005.8 retention from last use; expiry spares what the running task read — ffee45b7; tests/test_contextstore.py::LastUseTests (8, fake clock); decisions D5; no new column, schema stays 2 (expires renewed on use), so no migration risk
  - done: Stretch: PR #34 LockTests — 34df80a8; tests/test_contextstore.py::LockTests (3, ported to the _locked seam); decisions D6; lock-after1.txt 125 passed; gate6.txt exit 0
  - review `review-r1-correctness.json` at `34df80a8`: request_changes; blocking: C1 (medium) A read after an item's time was up renews it for another 7 days instead of letting it expire (retention regression, REQ-P8-005.8); other notes: 5
  - review `review-r1-security.json` at `34df80a8`: approve_with_nits; blocking: none; other notes: 2
- **W2-G task-history** (not in the candidate: branch `feat/task-history-controls` at `a1f1b3bd`)
  - done: detailed-b MEM-006 (a) export my task history — src/voice_os/taskexport.py; tests/test_task_history.py::ExportTests::test_export_writes_a_private_file_without_withheld_words, ::test_an_empty_history_writes_nothing; c3e0d732; review r1 fixes f2657948 (SecretTests, StopTests, SpecLessRowTests, WriteFailureTests, ModeTests)
  - deferred: detailed-b MEM-006 (b), next-steps F-5 retention setting — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10). Unrun drafts: notes/taskstore.item2.py, notes/test_task_history.item2.py
  - deferred: detailed-b MEM-006 (c) audit.jsonl rotation — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10). Also needs recall.py (tail_records reads only audit.jsonl) and policy.AUDIT_SINKS, both outside the section
  - deferred: p7-p8 REQ-P8-004.2 locked store falls back with a said notice — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10)
  - deferred: detailed-b MEM-001 (a) scripts' record writers private — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10)
  - review `review-r1-full.json` at `f5b8b888`: request_changes; blocking: S1 (medium) The export writes spoken passwords and URL tokens verbatim, which every other history sink redacts; S2 (medium) Stop during the export still writes the file, and the person is told 'Stopped.'; other notes: 4
- **W5-A first-run** (not in the candidate: branch `fix/first-run` at `12253597`)
  - done: D1 (a) install / autostart on refuse without .venv/bin/python — 989da6dd; tests/test_first_run.py::InstallTests; test_aios.py install test given a tree with .venv (coordinator-answer-1.md)
  - done: D1 (b) launcher logs a dated line to state/logs/panel.log on a non-terminal start — 793ea92b; tests/test_first_run.py::LauncherTests
  - done: D2 check fails without vosk, reports anthropic, runbook page — 07c3538b; tests/test_cli_check.py::RecognizerTests; docs/runbooks/speech-recognizer-missing.md; test_release_docs.py pins 7
  - done: D8 panel help and scripts/install.sh comment — 44350324; tests/test_first_run.py::HelpTests
  - done: A4 acceptance_auto.py exits 1 on a wrong plan, non-dry-run step, or program started — 12253597; tests/test_first_run.py::AcceptanceAutoTests
- **W5-B mic-lost** (not in the candidate: branch `fix/mic-lost` at `a0557577`)
  - done: C1/A1 recording — 6119ad22; listen.NO_SOUND; RecorderTests::test_a_recorder_that_ends_at_once_is_not_silence
  - done: C1/A1 hands-free — 8f5fb2d5; handsfree LOST_FIRST_PAUSE 1 s doubling to LOST_MAX_PAUSE 8 s, said after LOST_SAY_AFTER 3; HandsFreeTests (3 tests, recorder starts pinned on a fake clock)
  - done: C1/A1 push-to-talk — d3cf80cf; panel._listen_and_act; PushToTalkTests::test_a_hold_with_a_lost_microphone_says_so_and_chooses_again
  - done: A6 error in a hands-free turn — 567ccec6; panel._hands_free_act/_worker/_say_failure; ErrorTests::test_an_error_in_a_hands_free_turn_is_said_and_shown
  - done: Runbook docs/runbooks/no-microphone.md — f6f64733; says plugging in again is enough (pinned by HandsFreeTests resume test); RunbookTests pins its words to panel constants
  - done: MANUAL-PENDING unplug/replug steps — docs/log.d/2026-11-27-mic-lost.testlog.md, 7 numbered steps (not run)
  - review `review-r1-full.json` at `a0557577`: request_changes; blocking: F1 (medium) After the microphone comes back, hands-free records (and acts on) speech while the lamp says "The microphone is off."; F2 (medium) A hold that forgot the device makes hands-free silently refuse to start, even after the microphone is plugged in again; other notes: 5
- **W2-D stop-anywhere** (not in the candidate: branch `feat/stop-anywhere` at `35652896`)
  - deferred: detailed-b SEC-007 (voice-os stop) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
  - deferred: detailed-b UI-004 (Stop and Reject only) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
  - deferred: next-steps DESK-06 (Planning state) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
  - deferred: voice-os status — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
  - deferred: SEC-3 remainder (effect guard start-log line) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
- **W2-B private-fields** (not in the candidate: branch `authz/private-fields`)
  - nothing built yet
- **W2-E heard-right** (not in the candidate: branch `feat/heard-right`)
  - nothing built yet

Later waves (requirement ids in `state/verification/mission-2026-11-25/plan/WAVES.md`, not started): Wave 3 runtime depth
(W3-A1 step-outcomes, W3-A2 action-contracts, W3-B plan-recovery, W3-C targets-and-windows) and Wave 4 everyday
capabilities (W4-A to W4-H).

## Tests

Whole suite and static checks on a clean export of `4c8b5aa6` (`state/verification/mission-2026-11-25/verify-4c8b5aa6/test-all/summary.md`):

```text
# Voice OS test-all, 2026-11-27 19:29 MST

Code: `4c8b5aa6` (clean export of 4c8b5aa6). Mode: full. Time: 16 min 33 s.

| Step | Result | Seconds | Detail |
|---|---|---|---|
| ruff | PASS | 0 | ruff exit 0 |
| mypy | PASS | 24 | Success: no issues found in 185 source files |
| catalog | PASS | 1 | catalog --check exit 0 |
| suite | PASS | 968 | 3857 passed, 3 warnings, 10276 subtests passed in 948.18s (0:15:48) |
| categories | PASS | 0 | per-subsystem table in categories.txt |

## By subsystem

```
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
```

## Not covered here: needs a person

Automated runs use fakes, synthetic speech and dry runs. These stay MANUAL-PENDING until you do them
(`scripts/test_all.sh --live`, or `/home/ahmad/Desktop/OS/.venv/bin/python scripts/acceptance_guide.py`, checklist
`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`):

- the microphone hearing you (push-to-talk, "Layla" wake word, dictation into a real text box)
- the speakers (Layla's voice) and talking over her
- real desktop actions (windows, clicks, typing) and their undo
- Stop while an action runs, and its latency (target under 500 ms)
- approvals and refusals said aloud in the window
- the Firefox Bridge (pair it first: ./voice-os bridge pair)
```

Simulated and read-only steps (`certification/4c8b5aa6-final/`; synthetic speech, fakes and dry runs: none of this is a live run):

| Step | Result | Seconds | Detail |
|---|---|---|---|
| env | PASS | 2 | all required modules, tools and the command model present; 3140 MiB free |
| health | PASS | 1 | voice-os check exit 0 |
| e2e | PASS | 6 | 21 passed, 55 subtests passed in 5.43s  |
| benchmark | PASS | 5 | workflows 36, passed 36, unsafe_actions 0, false_successes 0, network_attempts 0 |
| phrases | PASS | 1 | 23 of 23 phrases answered as expected |
| voice_auto | PASS | 42 | heard: W1 2/2, W2 2/2, W4 2/2, W5 1/2, dictation 12/12 (synthetic voices, scored) |
| voice_eval | PASS | 212 | commands: 246/252, page : 244/252, searches: 11/12, sentences: 2/2, topics : 20/20 (synthetic voices, scored) |
| soak | PASS | 182 | 3 min: {"rounds": 210, "minutes": 3.0, "memory_growth_kib_after_warmup": 2208, "peak_rss_kib": 112472, "problems": [] |
| perf | PASS | 5 | import_s 0.744, actor_ms 1.4, plan_median_us 269.8, rss_mib 47.1 |
| instance | WARN | 0 | not running |

## Security

- Verified controls in the candidate: the `safety` category of the suite (see the table above) pins the tiers, the confirmation rules, the consent switches, the effect guard and the secret withholding.
- Unresolved: every security item of a batch listed under "Remaining tasks" is **not in the candidate** until that batch is merged.
  The security review of 2026-11-25 is `docs/aios/FINAL_SECURITY_REVIEW.md`; its findings are the items of W2-0a, W2-A, W2-B and W2-C.
- Independent panel, lens A on `820742e3`: no_blocking_defect; A1 (high) A microphone lost mid-session is never detected: push-to-talk answers "I did not catch that.", the hint keeps naming the gone device, it is never picked again, and hands-free restarts arecord back to back with the lamp saying the microphone is on; A2 (high) The terminal and multi-step requests DIRECTIVE_4 Phases 5 and 6 name do not run as worded; opening a terminal in a folder and copying a file have no capability, and KNOWN_LIMITS does not say so; A3 (medium) Key presses whose effect Voice OS cannot see are recorded as verified, succeeded and "proved"; A4 (medium) scripts/acceptance_auto.py (test_all's voice_auto step) always exits 0: the dry-run plan is never compared with the expected capabilities, though test_all.sh says the step fails on a wrong plan; A5 (medium) A step that timed out and may have finished is classified FAILED, so its task is offered "say resume the task to try again"; A6 (medium) In hands-free mode an error inside Actor.accept ends the turn with no reply and no lamp; A7 (medium) No test drives the window's composition root; the end-to-end scenarios say they compose the actor "as the window composes it" but leave out its screen reader, browser planner, browser capabilities and models
- Independent panel, lens B on `35652896`: blocking_defects; B1 (release_blocking) Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'; B2 (release_blocking) With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output; B3 (medium) Build targets and scripts whose names say delete run at tier 2 (approve), while names that say publish are raised to tier 3; B4 (low) Command and test logs keep secrets in clear and are never pruned, though the reply and the model's copy withhold them; B5 (low) The key scrubber does not know the key shape of a provider Voice OS itself configures (Cerebras, csk-...); B6 (low) The fix-the-tests question promises 'I will not ... change anything outside {project}' while the job runs model-written code that is never shown
- Independent panel, lens C on `820742e3`: no_blocking_defect; C1 (high) A microphone that is unplugged or busy while hands-free listens leaves a tight arecord respawn loop, and the lamp still says it is listening; the device is never chosen again; C2 (medium) Quitting or a SIGTERM leaves a running helper that ignores SIGTERM orphaned: the SIGKILL escalation is a daemon timer that dies with the process; C3 (low) The soak's 'no stray children' check cannot see the failure it is cited for: it counts only live direct children, never orphans or zombies; C4 (low) Twenty of 48 recorded window sessions ended with no logged stop, though the start/stop log is meant to make every exit explainable; C5 (low) `./voice-os listen` (documented in README) takes no single-instance lock and runs beside the window; C6 (low) The audit log is read whole at every start to keep one line, and a half-written last line loses even that
- Independent panel, lens D on `820742e3`: no_blocking_defect; D1 (high) install and autostart on write menu and login entries that cannot start, and the failure is invisible; D2 (high) check exits 0 when the speech recognizer (vosk) cannot be imported; the window then blames the model and no runbook covers it; D3 (medium) check covers part of the DIRECTIVE_4 Phase 8 health list, gives no status per line, and passes things it never tested; D4 (medium) There is no ordered install procedure; creating the .venv and getting the models need knowledge the user documents only hint at; D5 (medium) USER_GUIDE's Status and Layla sections describe an old branch, with failing tests and a pending live build, as the current state; D6 (low) The documents name the menu entry and the Quit and login controls differently from what the screen shows; D7 (low) The documented update and engineering checks need pytest, mypy and ruff, which the documented install never installs; D8 (low) --help and scripts/install.sh describe the start and install wrongly

## Integration

- review-fixes-reliability fix/phase9-reliability be944535 merged as 66cb05fa 2026-11-27 10:09 MST
- bridge-challenge feat/bridge-challenge 3e04996b merged as b1741c3b 2026-11-27 11:08 MST
- budget-and-guards feat/budget-and-test-guards 88107254 merged as 080bf045 2026-11-27 11:25 MST
- docs-first-run docs/first-run b655ebb2 merged as e153b9ea 2026-11-27 16:42 MST
- Conflicts so far: the test category lists of `scripts/test_report.py` (resolved as the union of both sides by `integrate.py`).

## Release

**Status: FAIL.** release-blocking findings of the independent panel stand: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (confirmed by a second reviewer); B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (confirmed by a second reviewer).

## Coordinator's notes (written by hand on 2026-11-27; last changed at 22:35 MST)

- **Why FAIL.** Two security defects that the independent security reviewer found on `35652896` and that a second
  reviewer reproduced with its own tests (`state/verification/mission-2026-11-25/panel/B/`). Everything automated
  passes: the whole suite, lint, types, the catalogue check, the commit gate and the simulated steps, on `e153b9ea`
  (17:01 to 17:27) and again on `4c8b5aa6` (19:12 to 19:37, by a script, with no agent).
- **`4c8b5aa6` is `e153b9ea` plus one commit of documents:** the first edition of these reports, two log entries
  and the status file. No code and no test differs between the two commits.
- **Both defects are older than this run, and they are in `main` too.** The files they live in (`autopilot.py`,
  `consent.py`, `stepcheck.py`) are the same in `main` (`19b68814`) and in the candidate. A fix batch
  (untrusted-steps, branch `authz/untrusted-steps`) was started at 16:06 and stopped at 17:00 with the first
  defect's fix built and tested but not committed. It is not in the candidate and has not been reviewed.
- **Until the fix is merged, by settings that are Ahmad's to change:** `cloud_command_output no` in
  `config/agent.txt` stops project file text from reaching a cloud model as command output (the second defect; the
  second reviewer's control run confirmed it). The first defect has no setting: do not ask the autopilot to
  "decide" on a page that is not trusted.
- **Merged today, each after an independent review:** review-fixes-reliability, bridge-challenge, budget-and-guards,
  docs-first-run.
- **Built on branches and not merged.** The agents were stopped at 17:00 to keep usage for the verification. Five
  batches have commits and were in review or in a fix round: review-fixes-security, first-run, mic-lost,
  confirm-forgets, task-history. Three more have no commit: untrusted-steps (above), private-fields (uncommitted
  work of the morning in its worktree) and stop-anywhere (nothing built).
- **The independent panel** (lenses A the voice-to-action path, B security, C reliability, D the person's path)
  reported 27 findings: 2 release-blocking, 5 high, the rest medium or low. The high ones are being fixed by the
  batches first-run and mic-lost, which are not merged. Lens E (release quality) was not run as a separate
  reviewer.
- **After the deadline, a certification with gates.** Ahmad pasted a new directive at about 22:08 MST. Its section
  14 allows only an inspection of the existing evidence once the deadline has passed, so no test was run and
  nothing was fixed. Five independent readers checked 118 requirement rows of that directive against the code of
  `4c8b5aa6`, the tests and the recorded runs; three more checked the documents written from their rows. The
  result is `docs/VOICE_OS_RELEASE_CERTIFICATION.md` (seven gates), `docs/VOICE_OS_ACCEPTANCE_MATRIX.md` and
  `docs/VOICE_OS_KNOWN_LIMITATIONS.md` (the register of defects), with three shorter pages beside them.
- **The seven release documents** on the branch `docs/release-candidate` describe `520d5234`, an earlier commit,
  and do not know the panel's findings. They had one independent fact check; its corrections were being made when
  the run stopped. They are not merged into the candidate.
- **Editions.** This report was first committed in `4c8b5aa6` (written 17:27, describing `e153b9ea`). This edition
  describes `4c8b5aa6` and is committed one commit later, with documents only. It corrects three things of the
  first: five batches are built on branches, not six; with a FAIL the next action is the security fix, not the
  live checklist; the control that quits is labelled "Quit Layla", not "Quit Voice OS".
- **The run ended at its deadline, 20:17 MST.** No fix work was done after it. Nothing was merged into `main`,
  pushed or started; no package was installed and no worktree or branch was deleted.

## Agents

- `factcheck:numbers` (wf_94099d75-f3c): returned a result; last transcript write 18.2 min before this report
- `factcheck:commands` (wf_94099d75-f3c): returned a result; last transcript write 18.1 min before this report
- `factcheck:claims` (wf_94099d75-f3c): returned a result; last transcript write 19.3 min before this report
- `factcheck:recheck` (wf_8551c68c-f6b): returned a result; last transcript write 2.1 min before this report

## Next steps (exact)

1. The run ended at its deadline (2026-11-27 20:17 MST). No agent, workflow or scheduled job is left and nothing restarts by itself. A next run needs Ahmad's word; it then relaunches plan/round_workflow.js with `round_state.py --args` and does the tasks below in this order
2. untrusted-steps: continue building from its notes folder (workflow)
3. review-fixes-security: independent review round 2 at a7cadd41 (workflow)
4. confirm-forgets: fix the blocking findings of review round 1 (workflow)
5. task-history: independent review round 2 at a1f1b3bd (workflow)
6. first-run: independent review round 1 at 12253597 (workflow)
7. mic-lost: fix the blocking findings of review round 1 (workflow)
8. stop-anywhere: continue building from its notes folder (workflow)
9. private-fields: continue building from its notes folder (workflow)

Approvals only Ahmad can give:

- Merge the integration branch into `main` (CLAUDE.md: Ahmad's explicit word).
- Push anything to a remote.
- Start or restart Voice OS on the desktop, and every live sitting: microphone (MIC-06 to MIC-12), speakers, real Firefox, real windows (`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, `scripts/acceptance_guide.py`).
- Install a package or download a model, including a clean-checkout `pip install -r requirements.txt` into a throwaway venv (AGENTS.md section 3).
- The effect guard's mode in `config/agent.txt` (off, observe or enforce) and every other setting of his.
- Reloading the Bridge add-on in Firefox when its new version is merged (W2-C).
- Deleting any worktree or branch.
