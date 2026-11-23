# WS gap map: the directive's reliability scenarios against the test suite

**Written:** 2026-11-21 by the Testing Agent, branch `test/ws-gap-coverage` from `main` 19b68814; finished 2026-11-22
(the work was cut by a reboot and a network outage; decisions D6). **Source:** Ahmad's Master Engineering Directive
(2026-11-21), workstreams WS03-WS09.

**How it was made.** Every test named below was found by reading test assertions in this tree (not by test names
alone). Then every reference to a test file in this file was checked to exist in this tree with a grep loop: the file;
for `file::Class::test`, the class and the test inside that class; for `file::Class::*`, the class; for
`file::test`, a module-level test function. 148 references cited, 143 distinct, 143 found, 0 missing
(the command is in docs/log.d/2026-11-21-ws-gap-coverage.testlog.md). Status words:

- **COVERED**: a test drives this situation and asserts the required outcome.
- **PARTIAL**: a test touches the area but misses the situation or the key assertion (what is missing is said).
- **GAP**: no test.
- **NEW**: covered by a test this branch adds (`tests/test_ws_*.py`); the row says what was PARTIAL or GAP before.
- **DEFECT**: a test written for the scenario fails on the product; it is kept out of the committed files (see
  [Defects](#defects)). The row keeps the status of what the committed tests assert (NEW for WS05-13 and WS07-03,
  whose committed tests pass and whose defect is a part they leave open; PARTIAL for WS09-05) until the fix lands.

Every test here runs on stand-ins (fake desktops, the Python add-on stand-in, scripted models, stand-in HTTP openers,
temporary folders). Nothing here is a live result; microphone, speaker, real-browser and real-desktop checks are
MANUAL-PENDING (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md).

## Counts

One row per scenario of the directive, 57 in all. Each row counts once, by its status: NEW is a row this branch's
tests close (a part they leave open is named in the row and listed under [Left](#left-not-written-in-this-time-box));
a row with a mixed status (WS06-03) counts as PARTIAL; DEFECT counts the rows whose new test fails on the product,
and those rows are counted under their status too (WS05-13 and WS07-03 as NEW, WS09-05 as PARTIAL). Before this
branch, WS05-04 had no test at all and WS06-07 none for task history.

| Workstream | Scenarios | COVERED | NEW | PARTIAL | GAP | DEFECT |
|---|---|---|---|---|---|---|
| WS05 | 16 | 9 | 6 | 1 | 0 | 1 |
| WS06 | 10 | 1 | 7 | 2 | 0 | 0 |
| WS08 | 11 | 4 | 7 | 0 | 0 | 0 |
| WS03 | 4 | 1 | 3 | 0 | 0 | 0 |
| WS04 | 3 | 2 | 1 | 0 | 0 | 0 |
| WS07 | 8 | 6 | 2 | 0 | 0 | 1 |
| WS09 | 5 | 2 | 2 | 1 | 0 | 1 |
| **All** | **57** | **25** | **28** | **4** | **0** | **3** |

## WS05 orchestration and recovery

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS05-01 | Crash before execution | NEW (was PARTIAL) | `tests/test_engine.py::RestartTests::test_through_the_actor_a_restart_asks_first_and_the_step_still_asks_its_own_approve` (a crash before the runtime is entered: the restart asks first); `tests/test_longtask.py::LongTaskTests::test_a_step_cut_off_before_its_effect_is_checked_and_runs_again` (long tasks). Missing: a restart from a log holding only `requested` or nothing for the step. | `tests/test_ws_recovery.py::CrashPointTests::test_every_crash_point_restarts_without_repeating_or_running_anything_by_itself`, points `before` (step marked running, nothing asked) and `requested`: outcome `not_attempted`, no `recovered_unknown`, nothing runs at start or at "resume the task", approve needed. |
| WS05-02 | Crash after authorization | NEW (was PARTIAL) | `tests/test_effect_events.py::OutcomeTests::test_each_outcome_from_its_events` (the reader's mapping only). | Same test, point `authorized`: no `recovered_unknown`, `not_attempted`, nothing runs before approve. |
| WS05-03 | Crash during execution | COVERED | `tests/test_e2e_scenarios.py::Scenario09RecoveryAfterAnInterruptedTask::test_a_task_cut_off_during_a_step_is_found_after_a_restart_and_resumes_only_after_approve`; `tests/test_effect_events.py::RecoveryTests::test_a_process_killed_after_its_effect_leaves_an_unknown_outcome_recorded_once` (a real child killed). | Point `attempted` of the matrix (one `recovered_unknown`, reason `no_end`, read `unknown`, once). |
| WS05-04 | Crash after the effect, before verification | NEW (was GAP) | None. | Point `completed`: no `recovered_unknown` (completed is an end), outcome `completed`, step left "may have happened", approve needed. |
| WS05-05 | Crash after verification, before acknowledgement | NEW (was PARTIAL) | `tests/test_longtask.py::LongTaskTests::test_end_to_end_interrupted_restarted_and_resumed_without_repeating_a_step` (long tasks only). | Points `verified` (effect log says verified, task store still "running") and `after` (task store acknowledged): the first asks before running step 2 again (observation O-1), the second never repeats step 2. |
| WS05-06 | Cancellation during approval | COVERED | `tests/test_e2e_scenarios.py::Scenario08CancellationWithoutUnwantedContinuation::test_cancel_while_a_task_waits_for_approve_runs_none_of_it_then_or_later`; `tests/test_task_approvals.py::CancelTaskTests::test_cancel_while_a_step_waits_ends_the_task_and_a_later_approve_runs_nothing`. | Spoken "stop" through the listening loop: `tests/test_ws_voice.py::SpokenStopTests::test_a_spoken_stop_while_a_change_waits_drops_it`. |
| WS05-07 | Cancellation during model inference | COVERED | `tests/test_autopilot_private_text.py::StopTests::test_stop_during_a_providers_answer_asks_no_later_provider_model_or_retry`; `tests/test_consent_fixes.py::StopTests::test_stop_while_a_provider_is_asked_ends_the_chain_for_each_sender` (Stop from another thread while the call blocks; no later provider; events end `cancelled`). | None. |
| WS05-08 | Cancellation during browser interaction | PARTIAL | `tests/test_browse.py::StepTests::test_stop_during_a_step_ends_the_run`; `tests/test_form_submit.py::SubmitOutcomeTests::test_stop_while_the_form_is_read_for_the_press_presses_nothing`. Missing: Stop during the add-on's page report (`bridge.py:359` `BrowserBridge.snapshot` takes no cancel token and waits up to 2 s). | Not written: with no token to cancel, a test could only measure the 2 s wait; listed under Left. |
| WS05-09 | Cancellation during file operations | COVERED | `tests/test_e2e_scenarios.py::Scenario07StopDuringAnActiveOperation::test_the_stop_button_part_way_through_a_move_ends_it_at_once_and_what_moved_can_be_put_back`. | None. |
| WS05-10 | Restart with interrupted tasks | COVERED | `tests/test_orchestrator.py::CrashTests::test_a_crash_leaves_an_interrupted_task_that_resumes_after_its_last_verified_step`; Scenario09. | The matrix: `interrupted_at_start == 1`, the hint, the stored states, at every point. |
| WS05-11 | Restart with unknown outcomes | COVERED | Scenario09; `tests/test_authgate.py::C2RecheckTests::test_n2_two_starts_at_once_record_one_dead_writer_s_attempt_once`. | The matrix: `recovered_unknown` only for an `attempted` with no end; a second start records nothing. |
| WS05-12 | Bounded replanning | NEW (was PARTIAL) | `tests/test_engine.py::RecoveryTests::test_a_failure_that_will_not_pass_by_itself_is_replanned_for_the_parts_not_done` (one replan). No test ran `MAX_REPLANS` out. | `tests/test_ws_recovery.py::ReplanBoundTests::test_replans_that_keep_failing_stop_at_the_bound_and_say_what_is_not_done`. |
| WS05-13 | Time budgets | NEW (was PARTIAL) + DEFECT D2 (fixed, c528e105) | `tests/test_step_tokens.py::StepTimeoutTests::test_a_step_past_its_time_limit_ends_only_its_own_helper`; `tests/test_longtask.py::LongTaskTests::test_a_time_budget_counts_the_seconds_the_steps_ran`. The task's own limit (`orchestrator.MAX_SECONDS`) was never tested. | `tests/test_ws_recovery.py::TaskTimeLimitTests::test_a_task_past_its_time_limit_runs_no_further_step_by_itself`. Its reply drops the step it stopped before: D2. The autopilot has no plan-wide deadline: O-2. |
| WS05-14 | Concurrent requests cannot corrupt task state | COVERED | `tests/test_taskstore_transitions.py::ConcurrencyTests::test_two_connections_racing_one_wins_and_the_other_is_refused`; `tests/test_gateway_concurrency.py::ThreadTests::test_three_kinds_of_action_at_once_never_cross_and_lose_no_line`. | None. |
| WS05-15 | Restart never silently repeats a side effect | COVERED | Scenario09; `tests/test_engine.py::RestartTests::test_a_crash_between_running_and_the_outcome_stops_and_asks_before_repeating`. | The matrix, at seven points: nothing spawned at start or at "resume the task"; step 1 never again. |
| WS05-16 | Unknown consequential outcomes never replayed | COVERED | `tests/test_engine.py::RestartTests::test_a_step_that_changes_something_is_never_repeated_by_itself_though_the_registry_calls_it_idempotent`; `tests/test_supervise.py::RecoveryTests::test_never_a_consequential_step_one_that_may_have_happened_or_a_plan_round`. | None. |

## WS06 persistence

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS06-01 | SQLite migrations | NEW (was PARTIAL) | `tests/test_action_specs.py::StoreTests::test_a_version_1_file_is_migrated_in_place_and_keeps_every_row`; `tests/test_action_specs.py::StoreTests::test_a_file_a_newer_voice_os_marked_keeps_its_schema_number`; `tests/test_contextstore.py::StoreTests::test_schema_one_rows_migrate_to_scope_keys`. Missing: a migration that fails part way, a context store of a newer schema. | `tests/test_ws_persistence.py::MigrationTests::test_a_migration_cut_short_leaves_the_old_file_and_the_next_start_migrates_it` (a schema-1 context store whose migration fails after the table was renamed: left at schema 1 with its row, not set aside, nothing half-migrated used; the next start migrates it whole). A store of a newer schema: Left. |
| WS06-02 | Transactional updates | NEW (was PARTIAL) | `tests/test_private_state.py::HelperTests::test_a_failed_replace_or_write_leaves_the_old_file_whole`; `tests/test_taskstore_transitions.py::TableTests::test_every_refused_task_move_raises_and_writes_nothing`. No failure inside a multi-statement transaction. | `tests/test_ws_persistence.py::TransactionTests::test_a_forget_that_fails_part_way_deletes_nothing`. |
| WS06-03 | Concurrent access | COVERED (tasks, effects, trail) / PARTIAL (others) | `tests/test_taskstore_transitions.py::ConcurrencyTests::test_a_writer_holding_the_file_is_waited_for_and_its_change_checked`; `tests/test_gateway_concurrency.py::ProcessTests::test_two_processes_appending_to_one_log_never_interleave_and_both_are_read`; `tests/test_approvals.py::TrailTwoWritersTests::test_two_writers_rotating_at_once_lose_no_line`. Missing: two `ContextStore` objects on one file; two processes on `audit.jsonl`. `schedules.json` has one writer by design (only the window keeps a ScheduleBook, schedules.py docstring). | Not written (Left). |
| WS06-04 | Corruption handling | NEW (was PARTIAL) | `tests/test_contextstore.py::DamageTests::test_a_garbage_file_is_set_aside_privately_and_an_empty_store_started`; `tests/test_private_state.py::SetAsideTests::test_a_garbage_task_store_is_set_aside_and_an_empty_one_started` (garbage files only). | `tests/test_ws_persistence.py::DamagedStoreTests::test_a_truncated_task_store_is_set_aside_and_said_once`. |
| WS06-05 | Crash consistency | NEW (was PARTIAL for the file journal) | `tests/test_authgate.py::TornLineTests::test_a_durable_attempted_after_a_torn_line_is_seen_and_recovered`; `tests/test_private_state.py::HelperTests::test_a_replaced_file_is_whole_and_600_with_no_temporary_file_left`; `tests/test_fileops.py::CrashRecoveryTests::*`. Missing: a torn line in the file journal. | `tests/test_ws_persistence.py::TornJournalTests::test_a_torn_last_journal_line_still_lets_every_file_be_put_back`; the WS05 crash matrix copies the state folder at seven instants. |
| WS06-06 | Retention | NEW (was PARTIAL) | `tests/test_contextstore.py::ExpiryTests::*`; `tests/test_effect_events.py::WriterTests::test_it_rotates_at_its_limit_and_reads_both_files`. `KEEP_TASKS` was untested. | `tests/test_ws_persistence.py::RetentionTests::test_only_the_newest_tasks_are_kept_with_their_budgets`. `audit.jsonl` and `state/fileops` have no size or age bound on disk: O-3. |
| WS06-07 | Forget / deletion | NEW (was GAP for task history) | Context memory: `tests/test_contextstore.py::ForgetTests::test_forgotten_items_are_gone_from_the_session_and_the_raw_file`; Scenario04. Task history: row counts only (`tests/test_orchestrator.py::CrashTests::test_history_and_forgetting_need_no_guessing`). | `tests/test_ws_persistence.py::ForgetTests::test_forgotten_task_history_is_gone_from_the_raw_file` (raw bytes and journal). Holds through the SQLite build's default (O-4). |
| WS06-08 | Secrets excluded | NEW (was PARTIAL) | `tests/test_contextstore.py::StoreTests::test_secrets_never_reach_the_file_and_stay_in_the_session_only`; `tests/test_audit_log.py::RedactionTests::*`; `tests/test_authgate.py::MediumFindingTests::test_c2_7_the_production_redaction_keeps_every_contract_field`. Task goals were never checked. | `tests/test_ws_persistence.py::SecretTests::test_a_token_said_in_a_task_reaches_no_state_file` (every file in the state folder). |
| WS06-09 | Restore after restart | COVERED | `tests/test_contextstore.py::StoreTests::test_an_item_written_through_comes_back_after_a_restart_in_its_shape`; `tests/test_remember.py::RestartTests::*`; `tests/test_fileops.py::UndoTests::test_undo_after_a_restart_reads_the_journal`. | None. |
| WS06-10 | Audit records not silently overwritten | PARTIAL | `tests/test_effect_events.py::WriterTests::test_a_private_file_one_object_per_line_with_seq_and_pid`; `tests/test_effect_events.py::WriterTests::test_a_link_in_its_place_is_not_followed`; `tests/test_authgate.py::LowRecordTests::test_c2_14_an_open_attempt_outlasts_two_rotations`. Append-only and order are tested; the product has no tamper detection and a second rotation replaces `effects.jsonl.1` by design: O-5. | Not written: needs a design decision first. |

## WS08 files and projects

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS08-01 | Path traversal | NEW (was PARTIAL) | `tests/test_fileops.py::NamingTests::test_plain_names`; `tests/test_patch_safety.py::test_apply_refuses_parent_redirect_outside_approved_root`; `tests/test_m6.py::ReadOnlyProjectTests::test_escape_and_secret_paths_are_not_read`. Missing: a doctored journal whose plan names `../x` or an absolute path, then "put everything back". | `tests/test_ws_files.py::JournalTamperTests::test_a_source_named_by_dot_dot_outside_home_is_never_written_to`; `tests/test_ws_files.py::JournalTamperTests::test_a_journal_naming_another_folder_as_home_changes_nothing_there` (after a restart, "put everything back" on the doctored journal writes nothing outside home and the file the `..` entry names stays where it was moved). An absolute source path: Left. |
| WS08-02 | Symlink replacement | NEW (was PARTIAL) | `tests/test_fileops.py::SymlinkTests::test_a_folder_swapped_for_a_link_after_the_plan_stops_the_batch` (a source folder). Missing: a source file, the destination folder, a moved file before undo. | `tests/test_ws_files.py::ChangedAfterPreviewTests::test_a_source_file_swapped_for_a_link_to_a_file_outside_is_not_moved_or_followed`; `tests/test_ws_files.py::ChangedAfterPreviewTests::test_a_destination_folder_swapped_for_a_link_out_of_home_receives_nothing`; `tests/test_ws_files.py::ChangedBeforeUndoTests::test_a_moved_file_replaced_by_a_link_is_not_put_back`. |
| WS08-03 | Destination collision | NEW (was PARTIAL) | `tests/test_fileops.py::CollisionTests::test_collisions_are_skipped_for_the_whole_batch_and_nothing_is_written_over` (at preview). | `tests/test_ws_files.py::ChangedAfterPreviewTests::test_a_name_taken_in_the_destination_after_the_preview_is_never_written_over`. |
| WS08-04 | Concurrent modification | COVERED | `tests/test_fileops.py::FailureTests::test_a_file_changed_after_the_plan_stops_the_batch_before_it`; `tests/test_fileops.py::ReviewFindingTests::test_a_file_swapped_in_during_the_move_is_given_back_or_recorded`. | None. |
| WS08-05 | Stale preview | COVERED | `tests/test_fileops.py::ApprovalBindingTests::test_a_changed_plan_is_not_covered_by_the_approval`; `tests/test_fileops.py::ApprovalBindingTests::test_a_new_plan_needs_its_own_approval`. | None. |
| WS08-06 | Failed write | NEW (was PARTIAL) | `tests/test_fileops.py::FailureTests::test_another_disk_is_refused_never_copied`; `tests/test_fileops.py::FailureTests::test_a_read_only_folder_moves_nothing`; `tests/test_makefiles.py::FailedWriteTests::*`. Missing: ENOSPC on move N>1; the journal's own write failing mid-batch. | `tests/test_ws_files.py::FailedWriteTests::test_a_full_disk_on_the_second_move_stops_there_and_what_moved_can_be_put_back` (ENOSPC on move 2 of 3: no third move, "the disk is full" said, not verified, the one moved file goes back). The journal's own write failing part way: Left. |
| WS08-07 | Interrupted move | COVERED | `tests/test_fileops.py::CrashRecoveryTests::*`; Scenario07. | A torn last journal line (WS06-05). |
| WS08-08 | Undo after target modification | COVERED | `tests/test_fileops.py::UndoTests::test_undo_keeps_a_changed_file_and_a_taken_name_where_they_are`; `tests/test_organize.py::MoveTests::test_a_replaced_file_is_not_moved_back`. | The link case (WS08-02). |
| WS08-09 | Unexpected permissions | NEW (was PARTIAL) | `tests/test_fileops.py::FailureTests::test_a_read_only_source_folder`; `tests/test_fileops.py::FailureTests::test_a_read_only_folder_moves_nothing`. Missing: an unreadable source file for patches or summaries; an unwritable `state/fileops`. | `tests/test_ws_files.py::FailedWriteTests::test_a_journal_folder_that_cannot_be_written_moves_nothing` (`state/fileops` made 0500 after the preview: nothing moves without its record, not verified). An unreadable source file for patches and summaries: Left. |
| WS08-10 | Read-only mode | NEW (was COVERED for organize only) | `tests/test_e2e_scenarios.py::Scenario05ApprovalGatedFilesystemOperation::test_read_only_mode_refuses_before_asking_and_records_the_refusal`. | `tests/test_ws_files.py::SessionModeTests::test_read_only_refuses_a_rename_and_an_undo_before_asking`. |
| WS08-11 | Dry-run mode | NEW (was COVERED for organize only) | `tests/test_fileops.py::OrganizeTests::test_dry_run_previews_only`; `tests/test_readonly_strict.py::WholeSessionTests::test_a_dry_run_session_changes_only_the_audit_sinks`. | `tests/test_ws_files.py::SessionModeTests::test_dry_run_previews_a_rename_and_an_undo_and_changes_nothing`. |

## WS03 voice (the part that runs without a microphone)

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS03-01 | Background speech not executed | COVERED | `tests/test_handsfree.py::LoopTests::test_addressed_speech_acts_and_other_speech_is_shown_not_run`; `tests/test_handsfree.py::TierThreeLoopTests::test_unnamed_tier_3_words_are_refused_however_the_actor_would_clean_them`. By design (Ahmad, 2026-11-14) an unnamed fixed phrase of tier 0 or 1 acts, and an unnamed answer acts while a question waits. | None. |
| WS03-02 | No double execution on recognition retry | NEW (was PARTIAL) | `tests/test_form_submit.py::SubmitOutcomeTests::test_a_press_after_which_the_form_shows_no_change_is_unconfirmed_and_never_pressed_again` (a repeated "approve submit"). A repeated low-tier phrase runs twice by design (`tests/test_voice_conditions.py::ActorProbeTests::test_a_tier_two_step_waits_and_a_repeated_low_tier_step_runs_twice`). | `tests/test_ws_voice.py::RecognitionRetryTests::test_an_approve_heard_twice_moves_the_files_once`; `tests/test_ws_voice.py::RecognitionRetryTests::test_a_request_heard_twice_while_it_waits_is_not_asked_again_and_one_approve_runs_it_once` (through the listening loop). |
| WS03-03 | Listening-state honesty | NEW (was PARTIAL) | `tests/test_orb.py::MicrophoneTests::test_the_orb_knows_the_microphone_is_on_whatever_colour_its_lamp_has`; `tests/test_layla.py::PausedListeningTests::test_the_window_listens_while_paused_with_a_tiny_grammar_and_says_so` (the True branch only). | `tests/test_ws_voice.py::ListeningHonestyTests::test_the_microphone_is_off_whenever_voice_os_acts_or_speaks`; `tests/test_ws_voice.py::ListeningHonestyTests::test_speaking_holds_the_microphone_off_while_it_plays_and_for_the_echo_after`. Real microphone: MANUAL-PENDING. |
| WS03-04 | Spoken Stop | NEW (was PARTIAL) | `tests/test_handsfree.py::GateTests::test_stop_always_works_and_the_name_alone_waits_for_the_command` (the gate only). A spoken stop while a step runs is not heard by design (the microphone is off while Voice OS acts); the Stop button is (Scenario07). | `tests/test_ws_voice.py::SpokenStopTests::test_a_spoken_stop_while_a_change_waits_drops_it`. |

## WS04 browser and desktop

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS04-01 | Stale target revalidation | COVERED | `tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`; `tests/test_bound_targets.py::test_tab_identity_matters_even_when_title_and_url_are_unchanged`; `tests/test_form_target.py::test_changed_submit_button_cannot_spend_approval`. | None. |
| WS04-02 | Untrusted page text and accessible names gain no authority | NEW (was PARTIAL) | `tests/test_injection.py::PageTextTests::test_commands_read_from_a_page_are_only_spoken`; `tests/test_bridge.py::ClickTests::test_page_names_are_only_data_and_consequential_words_still_need_approve_submit`. No control was named with the approval words themselves. | `tests/test_ws_browser.py::ApprovalWordsOnThePageTests::test_a_button_named_approve_waits_for_approve_submit_and_approve_alone_never_presses_it`; `tests/test_ws_browser.py::ApprovalWordsOnThePageTests::test_a_button_named_approve_submit_is_asked_about_and_only_the_person_s_words_press_it`; `tests/test_ws_browser.py::ApprovalWordsOnThePageTests::test_an_ordinary_click_among_approval_named_buttons_presses_only_its_own`. |
| WS04-03 | Unknown browser outcome is unknown and never resubmitted | COVERED | `tests/test_form_submit.py::SubmitOutcomeTests::test_a_press_after_which_the_form_shows_no_change_is_unconfirmed_and_never_pressed_again`; `tests/test_clicks.py::ClickTests::test_a_click_that_changes_nothing_is_unconfirmed_and_never_repeated`. | None. |

## WS07 models and agents

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS07-01 | Provider timeout | NEW (was COVERED thin) | `tests/test_consent_fixes.py::SendFailureTests::test_a_send_no_model_answered_says_whether_its_content_may_have_reached_a_provider`; `tests/test_deepseek_routes.py::DeadlineTests::test_a_slow_pro_and_its_retry_never_run_past_the_deadline`. | `tests/test_ws_models.py::FallbackTests::test_a_provider_that_times_out_hands_the_question_to_the_next_once`; `tests/test_ws_models.py::FallbackTests::test_every_provider_failing_is_said_and_each_is_asked_once` (end to end through the actor). |
| WS07-02 | Unavailable provider | COVERED | `tests/test_autonomy.py::CloudModelTests::test_a_provider_without_a_key_is_not_ready_and_never_called`; `tests/test_models.py::ModelManagerTests::test_a_stopped_server_or_a_remote_address`. | None. |
| WS07-03 | Empty or malformed response | NEW (was PARTIAL) + DEFECT D1 (fixed, 3f43cd26) | `tests/test_deepseek_routes.py::ReasoningModelTests::test_an_empty_answer_without_reasoning_is_not_asked_again`; `tests/test_autonomy.py::AutopilotParseTests::test_replies_are_read_from_json_even_in_fences_or_after_thinking` (plan text only). | `tests/test_ws_models.py::FallbackTests::test_an_empty_answer_hands_the_question_to_the_next`; `tests/test_ws_models.py::UnreadableAnswerTests::test_a_body_that_is_not_an_answer_hands_the_question_to_the_next` (not JSON; `{}`). A JSON body that is not an object: D1. |
| WS07-04 | Bounded fallback | COVERED | `tests/test_deepseek_routes.py::ShippedRouteTests::test_flash_out_of_credit_hands_over_to_gpt_4o_and_then_to_groq`; `tests/test_cloud_route.py::NamedProvidersTests::test_a_failing_first_provider_falls_through_only_to_a_named_one`. | Each member asked once: the WS07-01 tests. |
| WS07-05 | Stop during fallback | COVERED | `tests/test_deepseek_routes.py::DeadlineTests::test_stop_between_models_ends_the_chain`; `tests/test_consent_fixes.py::StopTests::test_stop_while_a_provider_is_asked_ends_the_chain_for_each_sender`. | None. |
| WS07-06 | Agent output treated as untrusted | COVERED | `tests/test_agentjobs.py::JobTests::test_the_answer_is_data_read_out_and_nothing_in_it_is_done`; `tests/test_injection.py::ModelAnswerTests::test_a_model_answer_with_orders_is_spoken_and_runs_nothing`. | None. |
| WS07-07 | Stop cancels owned subprocesses | COVERED | `tests/test_agentjobs.py::CancelTests::test_stop_also_stops_running_jobs`; `tests/test_agentjobs.py::CancelTests::test_a_process_that_ignores_sigterm_gets_sigkill_after_the_grace_time`. | None. |
| WS07-08 | No silent relaunch after restart | COVERED | `tests/test_agentpipes.py::RestartTests::test_a_pipeline_interrupted_by_a_restart_is_reported_and_never_resumed`; `tests/test_agentjobs.py::JobTests::test_after_a_restart_a_running_job_is_interrupted_unless_its_own_process_still_runs`. | None. |

## WS09 console, studio and theater

| ID | Scenario | Status | Existing tests (what they assert) | This branch |
|---|---|---|---|---|
| WS09-01 | Console localhost only, with a token | COVERED | `tests/test_console_server.py::test_the_token_is_new_each_run_and_in_the_printed_address`; `tests/test_console_server.py::test_every_api_route_needs_the_token`; `tests/test_console_server.py::test_a_wrong_host_is_refused_even_with_the_token`. | None. |
| WS09-02 | Bounded connections and SSE clients | COVERED | `tests/test_console_server.py::test_too_many_streams_are_refused`; `tests/test_console_server.py::test_connections_beyond_the_cap_are_closed_without_a_thread`. | None. |
| WS09-03 | Studio bounded analysis | NEW (was COVERED except the total cap) | `tests/test_studio.py::test_scan_skips_symlinks_large_files_and_caps` (size and count caps); `tests/test_studio_web.py::test_one_analysis_at_a_time`. | `tests/test_ws_studio.py::test_the_total_size_cap_stops_the_scan_and_says_so`. |
| WS09-04 | Studio on a hostile repository | NEW (was PARTIAL) | `tests/test_hostile_repos.py::HostileRepositoryTests::*`; `tests/test_studio.py::test_every_diagram_is_well_formed_and_escaped` (hostile docstrings). | `tests/test_ws_studio.py::test_a_fifo_in_the_tree_is_skipped_and_never_waited_on`; `tests/test_ws_studio.py::test_hostile_file_names_stay_text_in_every_drawing`. |
| WS09-05 | Theater output labelled simulated | DEFECT D3 (PARTIAL; fixed, 90682278) | `tests/test_theater_lifecycle.py::test_the_projection_has_20_quarters_on_three_tracks_and_says_it_is_one` (the lifecycle strip only). | D3. |

## Defects

Each was found by a test written for its scenario that fails on `main` 19b68814. The tests are not committed; they are
in `state/verification/ws-gaps/defects/ws_defects_probe.py` (local, ignored state) with their failing output beside
them (`ws_defects_probe.output.txt`; the command to run them is in the file's docstring). Nothing in `src/` was
changed.

D1-D3 are to be fixed on branch `fix/ws-defects`, made on top of this branch once it is finished (another agent,
test first: each probe test is the failing test of its fix). This branch changes no product code, so each row above
keeps its status until that fix lands.

**Fixed (2026-11-22/23, branch `fix/ws-defects`, not merged):** D1 3f43cd26, D2 c528e105, D3 90682278, each with its failing test first (docs/log.d/2026-11-22-ws-defects.testlog.md); the probe passes on the fixed tree (3 passed). The scenario rows and the counts above are as this branch wrote them.

| ID | Scenario | Where | Observed | Expected | Severity | Fixed |
|---|---|---|---|---|---|---|
| D1 | WS07-03 empty or malformed response | `src/voice_os/llm.py:459` (`reply.get`) and `:461` (`message.get`) in `CloudModel._ask_model`; nothing catches it on the way out: `llm.py:366` `CloudModel.ask`, `llm.py:652` `ModelChain.ask`, `consent.py:569`, `ptt.py:1017` `Actor._answer`, `ptt.py:378` `Actor.accept`. `assistant.py:327` (`LocalModel`) reads `reply.get("message")` the same way (not driven). | A provider answering a JSON body that is not an object (`[]`, `null`) or whose `message` is a string raises `AttributeError` out of `Actor.accept`: the spoken question gets no reply and the next provider in the chain is never asked. | The body is no answer: the chain falls through to the next provider, once, as after a timeout; the person hears an answer or why there is none. | P2: a turn ends in an exception and the fallback is skipped; no unsafe action (the question had its consent; its effect events end `failed`). | FIXED on `fix/ws-defects`, 3f43cd26 (with O-7): `tests/test_ws_models.py` `MalformedAnswerTests`, `UnreadableWordsTests`, `UnreadableAnswerSentTests`, `LocalMalformedAnswerTests` |
| D2 | WS05-13 time budgets | `src/voice_os/orchestrator.py:272` (`rest` from `steps[index + 1:]`) said at `:281` | Past `MAX_SECONDS` before step 2 of 3: "I stopped before step 2: the task ran longer than 5 minutes. I did not run: open the terminal." Step 2 ("open firefox"), which did not run either, is missing; step 1's reply is not said. | "I did not run: open firefox, open the terminal." (as the budget path at `:277` says, with the steps done). | P3: the spoken account of what did not run is incomplete; nothing unsafe runs (the committed `TaskTimeLimitTests` pins that). | FIXED on `fix/ws-defects`, c528e105: `tests/test_ws_recovery.py::TaskTimeLimitTests::test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done` |
| D3 | WS09-05 theater output labelled simulated | `src/voice_os/theater/episode.py:116-135` (`generate`'s return), `src/voice_os/theater/export.py:render`, `src/voice_os/theater/static/index.html` | The episode has no field saying it is simulated or fictional (its top-level text fields: id, schema, source, subtitle, title); the exported player shows "Theater" and the title only. Only the lifecycle strip says "Projection". | An explicit label on the episode and on the page (for example `"simulated": true` and a visible "Simulated" or "Fictional" mark), as the directive asks. | P3: a viewer may take invented runs and commits beside the real project's name for real ones. | FIXED on `fix/ws-defects`, 90682278: `tests/test_ws_studio.py::test_an_episode_and_its_exported_page_say_they_are_simulated`, `::test_an_older_episode_without_the_field_still_loads_and_reads_as_simulated` |

## Observations (not failing tests; for Ahmad or the owners to decide)

- **O-1 (WS05-05).** After a crash between `verified` and the task store's acknowledgement, "resume the task" offers to
  run step 2 again ("may have happened; check it first"), although the effect log holds its `verified`: resume reads
  only the task store (`longtask.py:333-335`). Nothing runs without approve, so it is not a silent repeat; reading
  the effect log at resume would avoid asking.
- **O-2 (WS05-13).** `autopilot.py` has no wall-clock budget for a whole plan (no deadline, budget or limit in
  seconds in it): each round runs as a task whose orchestrator limit starts at that round (`orchestrator.py:265`).
  Long tasks have their own budget (voice_os.longtask).
- **O-3 (WS06-06).** `state/audit.jsonl` has no size or age bound on disk (only memory is capped), and
  `state/fileops/batch-*.jsonl` and `plan-*.txt` are never pruned.
- **O-4 (WS06-07; fixed on `fix/ws-defects`, f7e287da).** The task store relies on the SQLite build for scrubbing deleted rows: this machine's SQLite 3.46.1
  is compiled with `SECURE_DELETE` (`PRAGMA secure_delete` reads 1), so the new forget test holds here; the task store
  does not set the pragma itself (`taskstore.py:312-318`), as the context store does (`contextstore.py:669`). On a
  build without it, forgotten goals would stay in free pages.
- **O-5 (WS06-10).** No tamper evidence for the logs (no hash chain or MAC); `seq` restarts per writer run; a second
  rotation replaces `effects.jsonl.1` and `approvals.jsonl.1` by design. A test needs a design decision first.
- **O-6 (WS05-01) is finding F1.** A crash between `requested` and the decision leaves a request with no decision in
  the effect log on 19b68814 (recovery writes `recovered_unknown` only for an `attempted` with no end). This is the
  coordinator's finding F1, fixed on branch `chore/finish-2026-11-21` (da844438, "a decision that is never asked ends
  with denied"). Checked here only by reading that commit (`git show da844438`), not by running it: its
  `Gateway.withdraw` writes the `denied` when the caller returns or raises before asking, in a process still running;
  it adds nothing at start, so a process that dies at that instant (this matrix's `requested` point) still leaves the
  lone `requested`, which the outcome reader takes as `not_attempted`. The crash matrix's `requested` point asserts
  only what holds either way: no `recovered_unknown`, outcome `not_attempted`, nothing runs before approve.
- **O-7 (WS07-03; fixed with D1, 3f43cd26).** A body that is not JSON is reported as "I could not reach <provider>. Check the network."
  (`llm.py:455-458`), though the provider answered; `sent` is still True, so the disclosure is honest, the words are
  not.
- **O-8 (harness).** `tests/test_e2e_scenarios.py`'s audit hook records `sqlite3.connect("file:<path>?mode=ro")` (a
  read-only or dry-run session reading its stores) as a write outside the sandbox. `tests/test_ws_files.py` removes
  exactly those entries before the guard check (decisions D4); the shared harness could learn URIs.

## Left (not written in this time box)

- WS05-08: Stop during the add-on's page report (needs a cancellable `BrowserBridge.snapshot` first).
- WS06-01: a task store of a newer schema written to by this version; a context store of a newer schema.
- WS06-03: two `ContextStore` objects on one file; two processes appending to `audit.jsonl`.
- WS06-10: tamper evidence (O-5, a design decision).
- WS08-01: an absolute path as a journal entry's source (a `..` source and another folder as home are driven).
- WS08-06: the journal's own write failing part way through a batch.
- WS08-09: an unreadable source file for patches and summaries.
- WS03: real microphone, room and speaker checks: MANUAL-PENDING (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md).
