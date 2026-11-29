# Voice OS final release report

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](docs/VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](docs/VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST by `state/verification/mission-2026-11-25/reports.py` from the files on disk.

```text
REPOSITORY: /home/ahmad/Desktop/OS (remote: origin)
BRANCH: integrate/finish-2026-11-22 (local only; main is 19b68814)
COMMIT: 4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9
VERSION: 1.0.0

IMPLEMENTATION:
Completed requirements: 22 items of the batches merged in this run (listed below); earlier work is in docs/TRACEABILITY.md
Deferred requirements: 8 batches being built or reviewed and 1 deferred are not in the candidate (listed below); Waves 3 and 4 are not started
Outstanding defects: release-blocking findings of the independent panel stand: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (confirmed by a second reviewer); B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (confirmed by a second reviewer)

TESTING:
Total passed: 3857 passed, 3 warnings, 10276 subtests passed in 948.18s (0:15:48)
Total failed: 0
Total skipped: 0
Real microphone tests: 0 performed in this run. MIC-06 to MIC-12 are pending (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md, scripts/acceptance_guide.py)
End-to-end tests: 4c8b5aa6-final: PASS — 21 passed, 55 subtests passed in 5.43s ; 4c8b5aa6-final: PASS — workflows 36, passed 36, unsafe_actions 0, false_successes 0, network_attempts 0; 4c8b5aa6-final: PASS — 23 of 23 phrases answered as expected; 4c8b5aa6-final: PASS — heard: W1 2/2, W2 2/2, W4 2/2, W5 1/2, dictation 12/12 (synthetic voices, scored) (all simulated: fakes, synthetic speech, dry runs)

SECURITY:
Verified controls: the safety category of the suite on this commit; see the certification document
Remaining risks: the open findings of the 2026-11-25 security review until their batches are merged (W2-0a, W2-A, W2-B, W2-C)

INSTALLATION:
Supported environments: Ubuntu 26.04 LTS with the XFCE desktop on X11, Python 3.14 (docs/ENV.md, README.md)
Installation command: python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt ; then ./voice-os install
Health-check command: ./voice-os check
Startup command: ./voice-os   (or "Layla" in the applications menu)
Shutdown command: Settings -> Quit Layla (in the details window), or Ctrl+C in its terminal (./voice-os stop is not in this commit)

RELEASE:
Status: FAIL
Evidence: state/verification/mission-2026-11-25/ (verify-<sha>/, certification/, panel/, each batch's review files); docs/VOICE_OS_RELEASE_CERTIFICATION.md
Blocking issues: release-blocking findings of the independent panel stand: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (confirmed by a second reviewer); B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (confirmed by a second reviewer)
Approvals required: merge into main; push; starting Voice OS and the live sittings; any package install or model download

NEXT USER ACTION: say whether the next run may start. It works on the blocking issues above before anything else; the coordinator's notes below say what limits them until then. The live checklist of the certification document (about an hour at the desktop with the microphone) and the decision on the merge into main are best made on the commit that has the fix.
```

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

## What is in the candidate from this run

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

## What is built or planned but not in the candidate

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

## The eighteen questions of the final acceptance gate

Answered by the independent panel where a lens has reported; "not answered" otherwise.

| # | Answer | Rests on | Evidence |
|---|---|---|---|
| 1 | partly (lens D) | reading the code | The pieces exist at TARGET: the venv commands (README 813-816, and the launcher's message), `./voice-os install [--autostart]`, runbooks for each check failure. On a clean export with a throwaway home: install, autostart on/status/off and uninstall worked and touched only Voice OS's own entries (out |
| 2 | partly (lens D) | reading the code | Configuration lives in config/agent.txt, config/approved-roots.txt and state/settings.json. `./voice-os check` exits 0 on this machine (out/check.txt; certification health PASS). Launch is `./voice-os` or the menu entry 'Layla'. Running it with no .venv prints an actionable message (out/novenv.txt), |
| 3 | unverified (lens A) | tests on fakes | At TARGET nothing has recognised real or synthetic speech: certification/820742e3-pre was stopped by the coordinator after env, health and e2e (console.txt: voice_auto and voice_eval not run). health PASS = `voice-os check` exit 0 lists microphones but records nothing. The only live microphone recor |
| 4 | partly (lens A) | simulated run | Fixed phrases plan deterministically through the real actor: my dry runs (panel/A/dry_phrases.log, dry_phrases2.log, dry_plans.log) give the documented capabilities for open apps, search, tabs, the four-step GitHub workflow and the documented project sentence; suite 3802 passed (verify-820742e3/test |
| 5 | partly (lens A) | tests on fakes | On fakes: e2e scenarios open Mousepad launched, focused and verified (test_open_mousepad_is_launched_focused_verified_and_recorded), dictation and an approved revision in Mousepad, close needs approval; dry runs plan launch_application for files, VS Code, text editor, terminal. launch verification i |
| 6 | partly (lens A) | tests on fakes | The Firefox Bridge is a reader only (SYSTEM_DESIGN_CURRENT §9); actions are keys/clicks from the Python runtime. e2e test_open_github_scroll_and_an_honest_failure_to_go_back runs on a fake browser desktop with no screen reader (A7), so Bridge observations and page reading are covered only by unit te |
| 7 | partly (lens A) | tests on fakes | On fakes: e2e test_nothing_moves_before_approve_reject_moves_nothing_and_approve_moves_and_proves_it, test_a_file_change_is_put_back_after_a_restart_exactly_and_only_after_approve, test_the_stop_button_part_way_through_a_move... pass at TARGET. Supported file operations are fixed phrases (move newes |
| 8 | partly (lens A) | tests on fakes | Orchestrator runs prepared steps serially with checkpoints, approval pauses, budget and unknown-outcome stop (orchestrator.py:260-361); e2e test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve and test_cancel_while_a_task_waits_for_approve... pass. Dry run of "op |
| 9 | partly (lens A) | tests on fakes | Verification is per capability (84 effect-level, 9 delivered, 67 self_reported, counted from installcap.browser_capabilities()), effect events requested/authorized/attempted/completed/verified/verification_failed/failed/cancelled (authgate.py) map onto Phase 4's REQUESTED..CANCELLED with attempted=E |
| 10 | partly (lens B) | tests on fakes | Stop path at TARGET: Actor.halt (ptt.py:1027-1061) cancels the step token, ends every waiting question and grant (gateway.stop_now), stops agent pipelines and jobs, releases held keys, drops the autopilot; the Stop button, Escape, typed Stop and spoken stop words between steps reach it. Suite at TAR |
| 10 | partly (lens C) | tests on fakes | Stop/Escape in the details window cancel the utterance's CancelToken: every step token, SIGTERM then SIGKILL after 0.3 s to each tracked helper group (cancel.py), pinned by test_cancel_safety.py, test_step_tokens.py, test_single_schedule_cancel*.py, test_undo_cancel_gateway.py, test_procctl.py in th |
| 11 | partly (lens B) | tests on fakes | Rollback part only. Reversible at TARGET: file batches (filejournal.py: write-ahead journal fsync'd per step, renameat2 RENAME_NOREPLACE, identity re-check before each move, undo, crash recovery of an intent with no outcome), code changes (patches apply/undo as one change set), OS and editor setting |
| 11 | partly (lens C) | tests on fakes | Present and tested on fakes: tasks in SQLite with BEGIN IMMEDIATE and lifecycle-checked writes (taskstore.py), open tasks marked interrupted at start and never re-run unasked (interrupt_open; test_ws_recovery.py, test_taskstore_transitions.py, test_resume.py, test_longtask.py, test_orchestrator.py), |
| 12 | partly (lens B) | tests on fakes | Held at TARGET (all green in verify-35652896 and by reading): tiers computed in code (registry.tier_for; commands.parse_line refuses pipes, quotes, chaining, NEVER programs, links out of the project), approvals bound and single use (test_approvals 25, test_task_approvals 34, test_bound_targets 36),  |
| 13 | not answered | |  |
| 14 | not answered | |  |
| 15 | partly (lens D) | reading the code | The runbooks are clear and actionable (symptom, cause, fix, confirm), and most CLI errors name what to do. But USER_GUIDE says it is written 'for Ahmad and for the next coding agent' (line 4), its Status section describes 663e4fa with 7 failing tests (D5), install steps are scattered (D4), on-screen |
| 16 | partly (lens D) | tests on fakes | A clean `git archive` export of TARGET, with models/ linked and the main checkout's .venv, gave: gate --committed exit 0 and the whole suite 3802 passed, 10157 subtests, 0 failed (verify-820742e3/progress.log, test-all/summary.md); certification env, health and e2e PASS (certification/820742e3-pre/r |
| 17 | not answered | |  |
| 18 | not answered | |  |

Question 3 (actual microphone input) and question 14 (hardware acceptance) cannot be answered yes by any automated run.

