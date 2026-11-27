# Final test results

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-26.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234`; human acceptance pending. Lint, types, the catalogue
check, the development gate and the whole suite pass (3,782 test cases, 0 failed, 0 skipped). No check in this
document was made at the microphone, the speakers, the real browser or the desktop.

Every result below was produced on fakes, synthetic input or files. Nothing here is a live, hardware or desktop
result. Section 7 lists what only a person at the machine can show.

## 1. Results at `520d5234`

One checkpoint run by the coordinator, 2026-11-26 17:05 to 17:22 MST, on this laptop. The evidence folder is
`state/verification/mission-2026-11-25/verify-520d5234/` in the main checkout (`state/` is not in the repository).
Its `progress.log` reads `17:05:30 gate --committed exit=0` and `17:22:23 test_all exit=0`.

| check | result | figures | evidence file |
|---|---|---|---|
| development gate, committed | PASS | 12 checks passed, 0 violations, 2 advisories; its `targeted` step was not run | `gate-committed.txt` |
| ruff | PASS | exit 0, "All checks passed!" | `test-all/ruff.log` |
| mypy `--strict` | PASS | "Success: no issues found in 185 source files", 28 s | `test-all/mypy.log` |
| catalogue check | PASS | "docs/CAPABILITIES.md is up to date", 1 s | `test-all/catalog.log` |
| whole suite | PASS | 3782 passed, 3 warnings, 10153 subtests passed in 963.58 s | `test-all/suite.log`, `test-all/junit.xml` |
| per category | PASS | 3,782 test cases, 0 failed, 0 errors, 0 skipped (table in section 2) | `test-all/categories.txt` |

The JUnit report says the same in its own units: 13,935 tests including subtests (3,782 test cases and 10,153
subtests), 0 failures, 0 errors, 0 skipped, 963.546 s. The whole run took 16 min 53 s (`test-all/summary.md`). The
three warnings come from the GTK bindings (one `PyGIDeprecationWarning`, two `PyGIWarning` about Pango versions),
printed in `test-all/suite.log`.

### 1.1 The exact commands

All from `verify_head.sh` in `state/verification/mission-2026-11-25/`, run as `verify_head.sh 520d5234`:

```
# in the detached worktree .claude/worktrees/m-verify, checked out at 520d5234
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --committed --base 19b68814
scripts/test_all.sh --ref 520d5234 --only ruff,mypy,catalog,suite,categories --out <evidence folder>/test-all
```

`scripts/test_all.sh` exports the commit with `git archive` into a temporary folder and runs there, so the running
assistant's `state/` is never written. Its steps run these commands (read from the script):

| step | command in the exported tree |
|---|---|
| ruff | `python -m ruff check src tests scripts` |
| mypy | `python -m mypy --strict src` (under the shared lock `state/pytest.lock`) |
| catalog | `python scripts/capability_catalog.py --check` |
| suite | `python -m pytest -q -p no:cacheprovider --junitxml=<out>/junit.xml -o junit_family=xunit1` (under the lock) |
| categories | `python scripts/test_report.py <out>/junit.xml` |

`python` is `/home/ahmad/Desktop/OS/.venv/bin/python` (Python 3.14.4, pytest 9.0.3, mypy 1.19.1, ruff 0.16.10, read
from the venv on 2026-11-26).

To repeat the run at any commit: `verify_head.sh <sha>` with `VERIFY_TMP` set to a folder under `/tmp` (the script
refuses to start without it), or, from a worktree of the repository, the two commands above.

### 1.2 The development gate

`scripts/gate.py --committed --base 19b68814` judges the committed tree at `520d5234` against `main` 19b68814 (68
commits lie between them, 49 of them not merges); what is not committed is not judged.

| gate check | result |
|---|---|
| mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs | PASS (each) |
| targeted (the tests the change reaches) | not run, "not a pass" in the gate's own words; the whole suite of section 1 stands in for it |
| base | advisory: `main` 19b68814 "has no recorded green whole-suite run" in the log (the run exists, section 4, but is not in `docs/TESTLOG.md`) |
| logs | advisory: `docs/status.d/aios-guard.md` is changed on a detached HEAD |

The `secrets` check is the gate's scan of added lines for key-shaped text. It is the only security check in this
run; the security reviews are in `SECURITY_REVIEW.md` of this edition.

## 2. The whole suite by category

From `test-all/categories.txt` (test cases; a test case with a failed subtest would count as failed).

| category | files | passed | failed | errors | skipped |
|---|---:|---:|---:|---:|---:|
| unit | 54 | 840 | 0 | 0 | 0 |
| integration | 23 | 496 | 0 | 0 | 0 |
| speech | 15 | 281 | 0 | 0 | 0 |
| browser | 18 | 330 | 0 | 0 | 0 |
| memory | 4 | 126 | 0 | 0 | 0 |
| safety | 73 | 1442 | 0 | 0 | 0 |
| agents | 10 | 267 | 0 | 0 | 0 |
| **all** | 197 | 3782 | 0 | 0 | 0 |

"speech" here means tests of the speech code on synthetic or recorded input. No test hears a microphone.

## 3. The red run before this candidate, and its fix

The integration head before this one, `1dccb53b`, failed its checkpoint run (2026-11-26 07:48 to 08:09 MST, evidence
`verify-1dccb53b/`): `19 failed, 3781 passed, 3 warnings, 10127 subtests passed in 1166.71s`, that is 2 failing test
cases (one test and 18 subtests of one other). Both came from two batches that each passed alone and met at the
merge. That folder's `progress.log` lines "exit=0" are not results (a logging bug in `verify_head.sh`, fixed at
17:04 before the run of section 1); its `test-all.txt` says "2 step(s) failed".

| test | why it failed at `1dccb53b` | fixed by |
|---|---|---|
| `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook` | `./voice-os check` gained a sixth failure (a host whose CPU or memory cannot be read gets no tier); the test pinned five, each with a runbook page | `08e6ddf9`: the page `docs/runbooks/host-not-read.md`, and the test pins six |
| `tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent` | the test asked `CloudModel` directly, and the effect guard, enforced in every test, refused a cloud send with no grant (`Unauthorised: llm.CloudModel._ask_model: cloud_send without a live grant`) | `69e13bd1`: the test runs under `tests/grants.py` `with_grant("cloud_send")`; the guard is not relaxed |

Both commits are on `fix/integration-green`, merged into the candidate at `520d5234`; neither changes product code.
Both tests pass in the run of section 1 (read from `verify-520d5234/test-all/junit.xml`).

## 4. `main` 19b68814 for comparison

A clean export of `main`, 2026-11-25 23:15 MST, same script without the catalogue step. Evidence:
`state/verification/mission-2026-11-25/baseline-main-19b68814/` (`summary.md`, `results.tsv`, `categories.txt`,
`suite.log`, `junit.xml`, `ruff.log`, `mypy.log`).

| check | `main` 19b68814 | candidate `520d5234` |
|---|---|---|
| ruff | PASS | PASS |
| mypy `--strict` | PASS, 185 source files | PASS, 185 source files |
| catalogue check | not run | PASS |
| whole suite | PASS: 3571 passed, 3 warnings, 9761 subtests passed in 1103.96 s | PASS: 3782 passed, 3 warnings, 10153 subtests passed in 963.58 s |
| test cases (JUnit) | 3,571: 0 failed, 0 errors, 0 skipped | 3,782: 0 failed, 0 errors, 0 skipped |
| subtests (JUnit) | 9,761 | 10,153 |
| test files | 176 | 197 |

The candidate has 211 more test cases and 21 more test files than `main`, and more passing test cases than `main` in
each of the seven categories.

## 5. Runs made for this document

In the worktree `.claude/worktrees/m-release-docs` at `520d5234`, under the shared lock, 2026-11-26. Output:
`state/verification/mission-2026-11-25/release-docs/A-doc-tests-2.txt`.

```
flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q \
  -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py tests/test_ws_models.py
```

Result: `33 passed, 90 subtests passed in 1.56s`, exit 0 (18:43 to 18:46 MST, the wait included). The two tests
that failed at `1dccb53b` (section 3) are among them. `tests/test_traceability_refs.py` passes: every test cited by
a VERIFIED requirement row exists.

Every test id in section 6 and in [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) was looked up in
the tree at `520d5234` by the same syntax-tree look-up `tests/test_traceability_refs.py` uses
(`release-docs/check_release_doc.py`, and `closure_matrix.py` for the matrix): none is missing.

## 6. The eleven failure scenarios

The mission (§6) names eleven failure scenarios. For each: the automated tests that cover it. All of them drive
fakes (a fake desktop, a fake browser or add-on, stub providers, stand-in processes, temporary folders). Each test
id below exists in the tree at `520d5234` and passed in the whole-suite run of section 1. "Live" names the matching
step of [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md); every such step is pending, not
run.

| # | scenario | automated tests on fakes | what no automated test covers | live |
|---|---|---|---|---|
| 1 | Microphone unavailable | `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`<br>`tests/test_m1.py::ActorTests::test_missing_microphone_does_not_launch`<br>`tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1` | A microphone that is unplugged or stops delivering sound while Voice OS listens: no automated test. The independent panel of 2026-11-27 found by reading the code what happens then (C1/A1, high; [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §2): hands-free restarts the recorder over and over with the lamp still on, and push-to-talk answers "I did not catch that.". | none listed |
| 2 | Browser disconnected | `tests/test_bridge_protocol.py::ConnectionTests::test_not_connected_after_the_add_on_failed_to_answer`<br>`tests/test_bridge_protocol.py::ConnectionTests::test_a_request_is_not_lost_to_a_poll_whose_add_on_left`<br>`tests/test_bridge_protocol.py::ScreenTests::test_without_the_add_on_the_tree_answers_and_the_reason_is_kept`<br>`tests/test_listen_dictation_controls.py::BridgeLossTests::test_a_quiet_bridge_mid_dictation_types_nothing_and_says_so` | The real add-on in a real Firefox losing its connection. | HW-1.4 |
| 3 | Application unexpectedly closed | `tests/test_clicks.py::WindowGoneTests::test_in_a_task_a_click_whose_window_went_away_stops_the_task_and_is_not_repeated`<br>`tests/test_visualcheck.py::WaitTests::test_a_window_that_goes_away_ends_the_wait_as_gone`<br>`tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`<br>`tests/test_app_start.py::SpawnTests::test_a_firefox_that_starts_but_shows_no_window_did_not_open` | A real program crashing under a running step. | HW-4.4 (the window an approval was given for is closed) |
| 4 | Coding agent failure | `tests/test_agentjobs.py::JobTests::test_failures_are_failed_with_a_short_scrubbed_reason`<br>`tests/test_agentjobs.py::JobTests::test_a_job_past_its_time_limit_is_stopped_and_failed`<br>`tests/test_agentjobs.py::AvailabilityTests::test_a_missing_agent_is_refused_with_the_reason_and_nothing_waits`<br>`tests/test_agentpipes.py::StopTests::test_a_failed_or_timed_out_step_stops_the_pipeline_and_says_which_step_and_why` | A real Codex or Claude Code process failing: the agents are stand-in processes in every test. | HW-3.3 (cancel only; no live step makes an agent fail) |
| 5 | Network unavailable | `tests/test_ws_models.py::FallbackTests::test_a_provider_that_times_out_hands_the_question_to_the_next_once`<br>`tests/test_ws_models.py::FallbackTests::test_every_provider_failing_is_said_and_each_is_asked_once`<br>`tests/test_supervise.py::RecoveryTests::test_a_network_that_comes_back_is_waited_for_within_the_budget`<br>`tests/test_supervise.py::BrowserRecoveryTests::test_end_to_end_the_network_drops_and_the_step_recovers_on_the_fake_browser`<br>`tests/test_autonomy.py::LoopTests::test_no_model_means_fixed_commands_only` | A connection cut in the middle of a provider's answer raises out of the model chain and the next provider is not asked: review finding R2, open at `520d5234`. Its fix (batch W2-F) was merged into the integration branch after this SHA, at `080bf045` (2026-11-27 11:25 MST). | none listed |
| 6 | Permission denied | `tests/test_fileops.py::FailureTests::test_a_read_only_folder_moves_nothing`<br>`tests/test_ws_files.py::FailedWriteTests::test_a_journal_folder_that_cannot_be_written_moves_nothing`<br>`tests/test_ws_files.py::SessionModeTests::test_read_only_refuses_a_rename_and_an_undo_before_asking`<br>`tests/test_engine.py::OutcomeTests::test_through_the_actor_reject_ends_the_plan_with_what_was_done_and_not`<br>`tests/test_effect_enforce.py::EveryKindTests::test_1_default_deny_before_the_effect_itself` | An approval refused by voice at the real microphone. | HW-2.5 |
| 7 | Task cancelled | `tests/test_e2e_scenarios.py::Scenario08CancellationWithoutUnwantedContinuation::test_cancel_while_a_task_waits_for_approve_runs_none_of_it_then_or_later`<br>`tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`<br>`tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`<br>`tests/test_agentjobs.py::CancelTests::test_stop_also_stops_running_jobs`<br>`tests/test_consent_fixes.py::StopTests::test_stop_while_a_provider_is_asked_ends_the_chain_for_each_sender` | A spoken "stop" is not heard while a step runs or while she speaks (`docs/KNOWN_LIMITS.md`); the Stop button and Escape work. Stop latency on the real desktop was never measured. | HW-4.1, HW-4.2, HW-4.3, HW-3.3 |
| 8 | Computer restarted | `tests/test_ws_recovery.py::CrashPointTests::test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself`<br>`tests/test_orchestrator.py::CrashTests::test_a_crash_leaves_an_interrupted_task_that_resumes_after_its_last_verified_step`<br>`tests/test_engine.py::RestartTests::test_a_crash_between_running_and_the_outcome_stops_and_asks_before_repeating`<br>`tests/test_agentpipes.py::RestartTests::test_a_pipeline_interrupted_by_a_restart_is_reported_and_never_resumed`<br>`tests/test_fileops.py::UndoTests::test_undo_after_a_restart_reads_the_journal` | The restart is simulated: the process state is thrown away and rebuilt from the files. No test reboots the computer or kills the real Voice OS. | HW-2.11, HW-4.10 |
| 9 | Partial execution | `tests/test_effect_events.py::RecoveryTests::test_a_process_killed_after_its_effect_leaves_an_unknown_outcome_recorded_once`<br>`tests/test_ws_files.py::FailedWriteTests::test_a_full_disk_on_the_second_move_stops_there_and_what_moved_can_be_put_back`<br>`tests/test_ws_recovery.py::TaskTimeLimitTests::test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done`<br>`tests/test_orchestrator.py::NoEvidenceTests::test_a_last_step_that_recorded_nothing_is_never_reported_done` | Part of the capability registry reports its own success with no independent check of the effect (spec-milestones M2.4, open). | HW-4.9, HW-4.10 |
| 10 | Repeated commands | `tests/test_ws_voice.py::RecognitionRetryTests::test_an_approve_heard_twice_moves_the_files_once`<br>`tests/test_ws_voice.py::RecognitionRetryTests::test_a_request_heard_twice_while_it_waits_is_not_asked_again_and_one_approve_runs_it_once`<br>`tests/test_form_submit.py::SubmitOutcomeTests::test_a_press_after_which_the_form_shows_no_change_is_unconfirmed_and_never_pressed_again`<br>`tests/test_clicks.py::ClickTests::test_a_click_that_changes_nothing_is_unconfirmed_and_never_repeated`<br>`tests/test_cancel_safety.py::RepeatedStop::test_stopping_twice_is_safe_and_ends_only_the_helper` | A repeated tier 0 or tier 1 command runs twice by design (`tests/test_voice_conditions.py::ActorProbeTests::test_a_tier_two_step_waits_and_a_repeated_low_tier_step_runs_twice`). | HW-4.2, HW-4.6 |
| 11 | Conflicting agent actions | `tests/test_agentpipes.py::PlanTests::test_a_fourth_step_or_a_second_pipeline_is_refused_and_nothing_waits`<br>`tests/test_agentjobs.py::CommandLineTests::test_the_last_check_refuses_any_argument_list_that_could_write`<br>`tests/test_gateway_concurrency.py::ThreadTests::test_three_kinds_of_action_at_once_never_cross_and_lose_no_line`<br>`tests/test_taskstore_transitions.py::ConcurrencyTests::test_two_connections_racing_one_wins_and_the_other_is_refused`<br>`tests/test_fileops.py::FailureTests::test_a_file_changed_after_the_plan_stops_the_batch_before_it` | Coding agents run as read-only jobs, so two agents cannot write the same file. No automated test runs two real agents at once, and none covers an agent and the person editing the same project at the same time beyond the changed-file check. | none listed |

Where a row says "no automated test", that is a gap, not a pass.

## 7. Not tested by a person yet

Nothing in this document was seen or heard by a person. These need the owner at the machine; the procedures are in
[docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) (38 checks, all "pending (not run)") and
[docs/aios/FINAL_ACCEPTANCE_MATRIX.md](../aios/FINAL_ACCEPTANCE_MATRIX.md) (43 rows, 0 run by a person). The list of
what to do, in order, is `RELEASE_CHECKLIST.md` of this edition.

- The microphone hearing you: push-to-talk, the wake name, dictation into a real text box, a noisy room.
- The speakers: the reply voice, and talking over it.
- Real desktop actions: windows, clicks, typing, and their undo.
- Stop while an action runs, and the time from Stop to the last effect (target under 500 ms; never measured live).
- Approvals and refusals said aloud.
- The real Firefox: pairing the Bridge, reading and clicking through it, losing it.
- A real coding-agent job (Codex, Claude Code): start, answer, cancel, a two-step pipeline.
- A restart of the computer with a task interrupted.
- Two hours of use without a crash or growing memory.
- The candidate itself running as the assistant: the main checkout, where the owner runs Voice OS, is at `main`
  19b68814, not at the candidate.

## 8. Not run for this candidate

The checkpoint run used `--only ruff,mypy,catalog,suite,categories`. These steps of `scripts/test_all.sh` were not
run at `520d5234`, so they have no result here: `env`, `health` (`./voice-os check`), `gate` (the script's own; the
committed gate of section 1.2 was run instead), `e2e`, `benchmark`, `phrases`, `voice_auto`, `voice_eval`, `soak`,
`perf`, `instance`. The ten end-to-end scenarios of the `e2e` step are `tests/test_e2e_scenarios.py`, which is part
of the whole suite and passed there. The 36 simulated workflows, the 23 typed phrases, the synthetic-speech runs, the
soak run and the timing run: not recorded for this commit.

## 9. Not in this candidate yet

None of the work below is in any figure above; the figures hold for `520d5234` only, and the whole suite must be run
again at the final commit.

- Merged into the integration branch after `520d5234`, each with the coordinator's whole-suite run of its head
  (`state/verification/mission-2026-11-25/verify-<sha8>/`): W2-0b at `66cb05fa` and the integrator's `820742e3`
  (PASS: 3802 passed, 10157 subtests); W2-C at `b1741c3b`; W2-F at `080bf045` and the integrator's `688296d0`
  (FAIL: 1 failed, 1 error, 3855 passed); then `35652896` (PASS: gate `--committed` exit 0, 3857 passed, 10273
  subtests, 951.26 s, finished 2026-11-27 15:45 MST).
- On their own branches, not merged (2026-11-27 16:16 MST): W2-0a, W2-A, W2-B, W2-D, W2-G, and the wave-5 batches
  W5-S, W5-A, W5-B, W5-E. W2-E is deferred. The rest of wave 5 and waves 3 and 4 are planned.

[REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §5 lists the batches with their state and
[FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md) §9 says what each holds.
