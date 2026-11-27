# Requirements closure matrix

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md)); human acceptance pending. No row here was accepted at the microphone, the speakers, the real browser or the desktop.

## 1. What this is

Every requirement of Voice OS has a row in one of six tables under [`docs/aios/requirements/`](../aios/requirements/). A row gives the requirement id, the code that implements it, the tests that assert it, and a status. The tables were judged against `main` 19b68814 on 2026-11-22 ([FINAL_REQUIREMENTS_TRACEABILITY.md](../aios/FINAL_REQUIREMENTS_TRACEABILITY.md)) and have not been rewritten since. This document adds what changed between `main` and the candidate, and says for every row that is not VERIFIED what happens to it.

- **VERIFIED** means: code exists and a test asserts the behaviour and would fail if it broke. It does not mean a person saw it work. Whether the tests pass at this commit is in FINAL_TEST_RESULTS.md.
- **Closed in the candidate** means: the gap the table named now has the code or the test its batch wrote, the batch is merged into the candidate, and each cited test was found in the tree at `520d5234` and is not one of the tests that fail there. A row with an open review finding of P2 or higher against the same behaviour is not counted as closed. The judgement comes from the batch's own record (`docs/status.d/`, `docs/log.d/`) and, for some rows, from reading the cited test. No independent reviewer re-read these rows, and the tables still show their old status.
- **Narrowed** means: part of the gap is closed with a test; the row stays open and says what is left.

## 2. Counts

### 2.1 The six Voice OS tables, as the tables judge them (code at `main` 19b68814)

| table | source | rows | VERIFIED | IMPLEMENTED_UNTESTED | PARTIAL | MISSING | MANUAL_PENDING | SUPERSEDED | OUT_OF_SCOPE |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [base](../aios/requirements/base.md) | `requirements/REQUIREMENTS.md` and `docs/SPEC.md` §1 to §10 | 192 | 111 | 15 | 42 | 3 | 13 | 8 | 0 |
| [spec-milestones](../aios/requirements/spec-milestones.md) | `docs/SPEC.md` milestones M0 to M7, §14 to §18, appendices | 132 | 95 | 0 | 22 | 0 | 13 | 2 | 0 |
| [detailed-a](../aios/requirements/detailed-a.md) | `docs/AIOS_DETAILED_REQUIREMENTS.md` §1 to §10 | 99 | 57 | 0 | 31 | 3 | 7 | 0 | 1 |
| [detailed-b](../aios/requirements/detailed-b.md) | `docs/AIOS_DETAILED_REQUIREMENTS.md` §11 to §22 | 98 | 33 | 4 | 40 | 0 | 19 | 0 | 2 |
| [next-steps](../aios/requirements/next-steps.md) | `docs/AIOS_NEXT_STEPS_REQUIREMENTS.md` | 106 | 67 | 5 | 17 | 0 | 14 | 1 | 2 |
| [p7-p8](../aios/requirements/p7-p8.md) | `docs/AIOS_REQUIREMENTS_PHASE7_8.md` and `docs/PHASE8_REQUIREMENTS.md` | 148 | 87 | 2 | 49 | 2 | 5 | 1 | 2 |
| **all six** | | **775** | **450** | **26** | **201** | **8** | **71** | **12** | **7** |

### 2.2 The same rows at the candidate, by what happens to them

| table | rows | verified in the table | closed in the candidate | in a batch of this run (wave 2) | planned: wave 3 | planned: wave 4 | needs the owner's decision | needs a live sitting | release documents and records | open, not scheduled | superseded or out of scope |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 192 | 111 | 16 | 11 | 3 | 13 | 4 | 13 | 0 | 13 | 8 |
| spec-milestones | 132 | 95 | 5 | 4 | 0 | 5 | 4 | 13 | 1 | 3 | 2 |
| detailed-a | 99 | 57 | 2 | 1 | 9 | 17 | 4 | 7 | 0 | 1 | 1 |
| detailed-b | 98 | 33 | 5 | 11 | 4 | 10 | 2 | 19 | 12 | 0 | 2 |
| next-steps | 106 | 67 | 4 | 4 | 1 | 5 | 2 | 14 | 5 | 1 | 3 |
| p7-p8 | 148 | 87 | 1 | 5 | 32 | 6 | 6 | 6 | 0 | 2 | 3 |
| **all six** | **775** | **450** | **33** | **36** | **49** | **56** | **22** | **72** | **18** | **20** | **19** |

Read as: 450 rows were VERIFIED in the tables and 33 more are closed in the candidate, 483 of 775 (62 %). 19 are superseded or out of scope by a recorded decision. 72 wait for a person at the machine (the 71 MANUAL_PENDING rows and 1 umbrella row). 201 are open with a named gap; 19 rows were narrowed in the candidate and stay open.

### 2.3 The two reference tables (not in scope)

`aios-spec` and `gios` describe separate programs. The owner has not started them from this tree (`CLAUDE.md`: "Do not start that run from this tree unless Ahmad says to"). Their rows do not block a Voice OS release and get no disposition here.

| table | source | rows | VERIFIED | IMPLEMENTED_UNTESTED | PARTIAL | MISSING | MANUAL_PENDING | SUPERSEDED | OUT_OF_SCOPE |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [aios-spec](../aios/requirements/aios-spec.md) | the AIOS build specification (another product) and `docs/aios-requirements/` | 87 | 13 | 0 | 38 | 11 | 2 | 9 | 14 |
| [gios](../aios/requirements/gios.md) | `docs-GIOS/` (the 2031 vision) | 56 | 4 | 7 | 38 | 4 | 1 | 1 | 1 |

Three reference rows were worked by Voice OS batches that are in this candidate; their table rows still show the judgement at 19b68814. aios-spec CAP-0001: `./voice-os check` prints the CPU, memory, graphics and one host tier (`tests/test_host_tier.py::TierTests::test_unreadable_vram_gives_c`). The cited-test check of the L-3 row of aios-spec (`tests/test_traceability_refs.py::CitedTestsTests::test_every_test_cited_by_a_verified_row_exists`). The runbooks of the L-4 row: six pages under `docs/runbooks/` (`tests/test_release_docs.py::RunbookTests::test_each_runbook_has_symptom_cause_fix_and_confirm_and_the_index_lists_it`), and a runbook for every one of the six failures of `./voice-os check` (`tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`; the page for the sixth, `host-not-read.md`, came with fix/integration-green, merged at `520d5234`). The other parts of L-4 are not judged here: the aios-spec table row is the record.

All eight tables together hold 918 rows.

## 3. VERIFIED rows

The verified rows are not copied here. Each table lists them with the implementing code (file and line) and the asserting tests (`tests/file.py::Class::test`).

| table | VERIFIED rows | tests they cite | cited tests missing in the tree | cited tests failing at this commit |
|---|---:|---:|---:|---:|
| [base](../aios/requirements/base.md) | 111 | 290 | 0 | 0 |
| [spec-milestones](../aios/requirements/spec-milestones.md) | 95 | 198 | 0 | 0 |
| [detailed-a](../aios/requirements/detailed-a.md) | 57 | 172 | 0 | 0 |
| [detailed-b](../aios/requirements/detailed-b.md) | 33 | 126 | 0 | 0 |
| [next-steps](../aios/requirements/next-steps.md) | 67 | 301 | 0 | 0 |
| [p7-p8](../aios/requirements/p7-p8.md) | 87 | 230 | 0 | 0 |
| [aios-spec](../aios/requirements/aios-spec.md) | 13 | 36 | 0 | 0 |
| [gios](../aios/requirements/gios.md) | 4 | 10 | 0 | 0 |

The look-up is the one `tests/test_traceability_refs.py` makes (class and method by syntax tree, 1363 citations over the eight tables), run for this document against the tree at `520d5234`. It shows the cited tests exist; it does not run them. The last column compares the citations with the failed tests of the whole-suite run of this commit (`verify-520d5234/test-all/junit.xml`).

## 4. Rows that are not VERIFIED in the tables

Every such row of the six tables is in exactly one list below. "Table status" is the table's own word. Batch and wave names are those of the run's plan (`state/verification/mission-2026-11-25/plan/WAVES.md` in the main checkout; it is not in the repository).

### 4.1 Closed in the candidate (33)

The gap is closed by a batch merged into the candidate. The tests are on fakes; where a live check remains, the note says so.

| requirement | what it asks | table status | tests | closed by | note |
|---|---|---|---|---|---|
| base REQ-W-1b | "type …" and "dictate …" do the same as "write …" | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::WriteAliasTests::test_type_and_dictate_write_like_write` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| base REQ-W-3b | Spoken punctuation: "comma" | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::PunctuationTests::test_comma` | batch dictation-and-listening-coverage, merged at `9f53bcfe` | Hearing the spoken word "comma" is a live check. |
| base REQ-RS-3b | "previous sheet" moves to the previous sheet | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::SheetTests::test_previous_sheet_keys_follow_the_app` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| base REQ-RS-4 | "field 2" or "sheet budget" jumps to that target | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::FieldMoveTests::test_field_three_from_field_one`<br>`tests/test_listen_dictation_controls.py::SheetTests::test_sheet_budget_uses_accessibility_first` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| base REQ-RS-6b | Plain "resume" returns to the last target; "resume sheet budget" returns to that sheet | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::ResumeTests::test_plain_resume_and_resume_sheet_budget`<br>`tests/test_listen_dictation_controls.py::ResumeTests::test_resume_sheet_budget_after_a_restart_reads_the_tab_on_the_screen` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| base REQ-RS-8 | Accessibility focus first; otherwise keys; a named sheet's tab is clicked where it is read on screen | IMPLEMENTED_UNTESTED | `tests/test_listen_dictation_controls.py::FieldMoveTests::test_accessibility_focus_comes_first_and_then_no_key_is_pressed`<br>`tests/test_listen_dictation_controls.py::SheetTests::test_an_unseen_tab_is_said`<br>`tests/test_listen_dictation_controls.py::ResumeTests::test_resume_sheet_budget_after_a_restart_reads_the_tab_on_the_screen` | batch dictation-and-listening-coverage, merged at `9f53bcfe` | The live sheet check is HW-2.12 (base REQ-DONE-2). |
| base REQ-EXT-2 | Step 1 Open: open the browser on the extensions page | IMPLEMENTED_UNTESTED | `tests/test_addon_store.py::InstallerStageTests::test_open_waits_for_the_title_and_fails_with_action_error` | batch addon-store-choices, merged at `9984cfe6` |  |
| base REQ-EXT-3 | Step 2 Search: search the spoken name | IMPLEMENTED_UNTESTED | `tests/test_addon_store.py::InstallerStageTests::test_search_uses_the_box_when_seen_and_the_address_when_not` | batch addon-store-choices, merged at `9984cfe6` |  |
| base SPEC-1.4 | Example steps 4–6: open the browser if not open, go to the official store, search the exact name | IMPLEMENTED_UNTESTED | `tests/test_addon_store.py::InstallerStageTests::test_open_waits_for_the_title_and_fails_with_action_error`<br>`tests/test_addon_store.py::InstallerStageTests::test_search_uses_the_box_when_seen_and_the_address_when_not` | batch addon-store-choices, merged at `9984cfe6` |  |
| base SPEC-2.5.6 | Keep a record of destination, time, version and result of each application for user review | PARTIAL | `tests/test_form_review.py::SubmitRecordTests::test_the_submit_record_has_destination_and_version_and_no_values`<br>`tests/test_form_review.py::SubmitRecordTests::test_show_my_applications_reads_the_records_back_and_changes_nothing` | batch form-review-and-checks, merged at `43ca981b` |  |
| base SPEC-4.4.2 | No automatic upload of audio without a configured policy and consent | IMPLEMENTED_UNTESTED | `tests/test_listening_pins.py::IsolationTests::test_audio_reaches_only_the_transcriber` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| base SPEC-7.7 | If the browser blocks automation or the page cannot be inspected, explain the blocker and ask the user to do that step | PARTIAL | `tests/test_addon_store.py::InstallerStageTests::test_a_stage_failure_hands_over_with_the_add_to_firefox_sentence` | batch addon-store-choices, merged at `9984cfe6` |  |
| base SPEC-8.1 | Preserve fields that are already correct unless asked to change them | IMPLEMENTED_UNTESTED | `tests/test_form_review.py::PreserveTests::test_a_prefilled_field_not_mentioned_stays_and_is_not_written_after_approve`<br>`tests/test_form_review.py::PreserveTests::test_a_field_already_equal_is_not_written` | batch form-review-and-checks, merged at `43ca981b` |  |
| base SPEC-8.2 | Provide a "review all fields" voice command | IMPLEMENTED_UNTESTED | `tests/test_form_review.py::ReviewTests::test_review_all_fields_lists_values_required_blanks_and_the_password_line`<br>`tests/test_form_review.py::ReviewTests::test_review_all_fields_is_in_the_command_grammar` | batch form-review-and-checks, merged at `43ca981b` | Long forms: see review finding R4 under base SPEC-2.4.2. |
| base SPEC-10.4 | Identify languages, frameworks, build/test commands and key entry points | PARTIAL | `tests/test_dev_answers.py::ExplainProjectTests::test_the_test_command_and_framework_are_named` | batch developer-answers, merged at `59ef0bed` |  |
| base SPEC-10.9 | Summarize changed files, evidence and remaining risks | PARTIAL | `tests/test_dev_answers.py::ApplyRiskTests::test_the_apply_reply_names_failed_tests_and_untested_files` | batch developer-answers, merged at `59ef0bed` | Review finding R5 (P3: the untested-files walk has no bound or Stop check) is in batch W2-0b. |
| detailed-a S2-HARNESS | Test harness: fakes or sandbox; no unapproved live effects | PARTIAL | `tests/test_effect_enforce.py::EveryKindTests::test_1_default_deny_every_primitive_s_check_refuses_outside_a_grant`<br>`tests/test_effect_guard.py::GuardSettingTests::test_the_shipped_limit_is_off_by_literal` | batch aios-guard, merged at `2e72f367` | `tests/conftest.py` runs every test with the effect guard enforcing; the shipped limit stays off. The network and `state/` guards for tests are separate rows (next-steps C-6, p7-p8 NFR-006.2, batch W2-F). |
| detailed-a DEV-012 | Say whether code is changed locally, committed, pushed or merged | PARTIAL | `tests/test_dev_answers.py::GitStatusTests::test_ahead_and_behind_are_said`<br>`tests/test_dev_answers.py::GitStatusTests::test_no_upstream_is_said`<br>`tests/test_dev_answers.py::GitStatusTests::test_a_merged_branch_is_said_merged` | batch developer-answers, merged at `59ef0bed` |  |
| detailed-b NFR-003 | No uncontrolled busy polling; bounded background activity | PARTIAL | `tests/test_listening_pins.py::PollingTests::test_not_ready_sleeps_and_errors_back_off`<br>`tests/test_listening_pins.py::PollingTests::test_the_orb_timer_runs_only_while_something_moves` | batch dictation-and-listening-coverage, merged at `9f53bcfe` | CPU under load is a live check. |
| detailed-b NFR-010 | Typed interfaces, lint, documentation, changelog, migration guidance | PARTIAL | `tests/test_release_docs.py::ChangelogTests::test_changelog_names_the_current_version_and_has_an_upgrading_section`<br>`tests/test_release_docs.py::VersionTests::test_pyproject_version_matches_voice_os_version` | batch docs-and-release-hygiene, merged at `4354f779` | Review finding R8 (P3: the changelog's "Upgrading" misdescribes two log files) is the integrator's to fix. |
| detailed-b DOD-6 | §20.6 evidence maps each requirement ID to its code and test | PARTIAL | `tests/test_traceability_refs.py::CitedTestsTests::test_every_test_cited_by_a_verified_row_exists` | batch docs-and-release-hygiene, merged at `4354f779` | The tables are in `docs/aios/requirements/` (requirements-final, fef6b137). |
| detailed-b DEL-4 | §22 a requirement traceability matrix with every ID | PARTIAL | `tests/test_traceability_refs.py::CitedTestsTests::test_every_test_cited_by_a_verified_row_exists` | batch docs-and-release-hygiene, merged at `4354f779` | The matrix is `docs/aios/FINAL_REQUIREMENTS_TRACEABILITY.md` with its tables, and this document. |
| detailed-b DEL-10 | §22 an explicit list of missing functionality, known limits and next milestones | PARTIAL | `tests/test_release_docs.py::KnownLimitsTests::test_known_limits_names_its_base_and_links_the_final_traceability` | batch docs-and-release-hygiene, merged at `4354f779` | `docs/KNOWN_LIMITS.md` describes 250b2449, not this commit. |
| next-steps A-1 | Stage A: record branch, git status, commits, Python/deps, process state, display backend and microphones, without secrets | IMPLEMENTED_UNTESTED | `tests/test_cli_check.py::CheckTests::test_every_line_is_printed_and_exit_is_0_when_all_is_present`<br>`tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`<br>`tests/test_cli_check.py::CheckTests::test_no_key_value_is_ever_printed` | batch startup-check-and-speech-health, merged at `87d349e3` |  |
| next-steps F-3a | Resume checks the current screen/app state against the one stored at interruption | IMPLEMENTED_UNTESTED | `tests/test_listening_pins.py::ResumeScreenTests::test_resume_says_the_screen_changed_and_waits_for_approve`<br>`tests/test_listening_pins.py::ResumeScreenTests::test_the_same_screen_is_not_called_changed` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| next-steps I-5 | Document session assumptions (X11 vs Wayland), permissions, setup, model choices, troubleshooting, privacy and recovery | PARTIAL | `tests/test_cli_check.py::CheckTests::test_wayland_is_warned_and_x11_is_not`<br>`tests/test_release_docs.py::ReadmeTests::test_readme_has_prerequisites_and_supported_desktop`<br>`tests/test_release_docs.py::ReadmeTests::test_the_user_guide_start_says_the_supported_desktop` | batch docs-and-release-hygiene, merged at `4354f779` | The check line came with startup-check-and-speech-health (87d349e3), the documents with docs-and-release-hygiene. |
| next-steps DL-4 | §14: README.md covers supported commands, prerequisites, model configuration, safe use, troubleshooting | PARTIAL | `tests/test_release_docs.py::ReadmeTests::test_readme_has_prerequisites_and_supported_desktop`<br>`tests/test_release_docs.py::ReadmeTests::test_the_readme_keeps_no_test_counts_and_points_at_the_test_logs` | batch docs-and-release-hygiene, merged at `4354f779` |  |
| p7-p8 REQ-P8-001.2 | The current task id is never ""; a single command gets an id per utterance | IMPLEMENTED_UNTESTED | `tests/test_listening_pins.py::TaskIdTests::test_a_single_command_has_a_task_id_everywhere` | batch dictation-and-listening-coverage, merged at `9f53bcfe` |  |
| spec-milestones M4.5 | Tests for wrong focus, lost connection, uncertain transcript | PARTIAL | `tests/test_listen_dictation_controls.py::BridgeLossTests::test_a_quiet_bridge_mid_dictation_types_nothing_and_says_so` | batch dictation-and-listening-coverage, merged at `9f53bcfe` | The lost-connection test exists. It pins today's behaviour: dictation stays on and "send it" is refused with the reason. Whether dictation should end instead is a behaviour choice the batch left to the owner (its finding F1). |
| spec-milestones T14.1 | Microphone unavailable | PARTIAL | `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts` | batch startup-check-and-speech-health, merged at `87d349e3` |  |
| spec-milestones T14.5 | Browser cannot be launched | PARTIAL | `tests/test_app_start.py::SpawnTests::test_a_missing_firefox_binary_is_said_and_raises_nothing_else`<br>`tests/test_app_start.py::SpawnTests::test_a_firefox_that_starts_but_shows_no_window_did_not_open` | batch startup-check-and-speech-health, merged at `87d349e3` |  |
| spec-milestones T14.10 | A field label cannot be identified reliably | PARTIAL | `tests/test_form_review.py::UnnamedTests::test_an_unnamed_entry_is_not_previewed_or_written` | batch form-review-and-checks, merged at `43ca981b` |  |
| spec-milestones T14.20 | The machine is low on memory | PARTIAL | `tests/test_listening_pins.py::MemoryGuardTests::test_stt_refuses_to_load_under_low_memory` | batch dictation-and-listening-coverage, merged at `9f53bcfe` | Memory pressure on the real machine is a live check. |

### 4.2 In a batch of this run (wave 2) (36)

These rows are being worked in a wave-2 batch of this run. None of this is in the candidate; W2-0b, W2-C, W2-F were merged into the integration branch after it, the others are not merged (section 5).

| requirement | what it asks | table status | batch | what the candidate already has |
|---|---|---|---|---|
| base SPEC-1.6 | Example step 8: if several results are plausible, ask which one the user means | PARTIAL (narrowed) | W2-0a review-fixes-security | A tie is asked as a choice. Review findings SEC-2 (P2) and R12 (P3) on how the answer is taken are open.<br>`tests/test_addon_store.py::TieTests::test_a_tie_is_asked_as_a_choice_and_the_pick_gets_the_same_tier_3_question` |
| base SPEC-2.2.2 | "Compare the first three results and tell me which is the official one" | PARTIAL (narrowed) | W2-0a review-fixes-security | The question is answered (tier 1). Review finding SEC-1 (P1) is open: a listing is called official because its name matches.<br>`tests/test_addon_store.py::OfficialTests::test_which_is_the_official_one_names_the_exact_listing_and_its_publisher_and_opens_nothing` |
| base SPEC-2.3.5 | Never overwrite selected text or replace a whole document without identifying the target and getting confirmation | PARTIAL | W2-B private-fields |  |
| base SPEC-2.4.2 | Inspect accessible labels, field types, required fields and current values (step 2; §8 "extract labels, field types, required status and current values") | IMPLEMENTED_UNTESTED (narrowed) | W2-0b review-fixes-reliability | The accessible read is tested. Review finding R4 (P2, plausible) is open: on a long form the walk may stop before the last fields and the submit button.<br>`tests/test_form_review.py::AccessibleReadTests::test_password_required_prefilled_and_described_fields_are_read` |
| base SPEC-2.4.3 | Map each spoken value to a specific field (step 3; §8 "match user-provided facts to fields") | PARTIAL (narrowed) | W2-0b review-fixes-reliability | Spoken values are matched to the form's own labels. Review finding R3 (P2, confirmed) is open: the browser's address bar can be proposed as a fill target.<br>`tests/test_form_review.py::FreeLabelTests::test_my_words_are_matched_to_the_forms_own_labels`<br>`tests/test_form_review.py::FreeLabelTests::test_two_labels_that_fit_are_asked_about_and_neither_is_filled` |
| base SPEC-2.4.8 | Read back a concise summary of populated fields, masking sensitive values; §8 treat passwords, payment details, identity numbers as high risk | PARTIAL | W2-B private-fields |  |
| base SPEC-2.6.8 | Confirmation gate for deletion, bulk moves, publishing, sending, purchases, security changes and system-wide configuration | PARTIAL | W2-A confirm-forgets |  |
| base SPEC-6.11 | `capture_transcript`: transcript and confidence returned | PARTIAL | W2-E heard-right |  |
| base SPEC-8.6 | Form response drafting: fit the field's prompt and character limit, if known | PARTIAL | W2-C bridge-challenge |  |
| base SPEC-9.T2 | Tier 2 (install, edit a file, fill a sensitive form): explain and ask unless an approved policy applies | PARTIAL | W2-B private-fields |  |
| base SPEC-9.T3 | Tier 3 (submit, send, publish, purchase, delete important data) always needs explicit confirmation; also §9 "no destructive action without explicit confirmation | PARTIAL | W2-A confirm-forgets |  |
| detailed-a VOI-006 | Confirm uncertain high-impact recognition; no risky execution from a low-confidence transcript | PARTIAL | W2-E heard-right |  |
| detailed-b LLM-001 | Route by capability, cost, latency and privacy; the route decision is logged without prompt secrets | PARTIAL | W2-F budget-and-guards |  |
| detailed-b LLM-002 | Provider failures fall back only to configured eligible providers; the failure matrix is covered by tests | PARTIAL (narrowed) | W2-F budget-and-guards | Defect D1 is fixed (3f43cd26). Review finding R2 (P2, confirmed) is open: a connection cut mid-answer raises out of the model chain and the next provider is not asked.<br>`tests/test_ws_models.py::MalformedAnswerTests::test_a_json_body_that_is_not_an_answer_hands_the_question_to_the_next` |
| detailed-b LLM-004 | Respect provider rate limits and credit budgets; paid test calls are off by default | PARTIAL | W2-F budget-and-guards |  |
| detailed-b LLM-008 | Clearly report model unavailability; never claim falsely that a model answered | PARTIAL (narrowed) | W2-F budget-and-guards | Defect D1 is fixed (3f43cd26): an unreadable answer is said and each provider is asked once. Review finding R2 (P2, confirmed) is open: a connection cut mid-answer raises instead of being reported.<br>`tests/test_ws_models.py::MalformedAnswerTests::test_every_provider_failing_so_is_said_and_each_is_asked_once`<br>`tests/test_ws_models.py::UnreadableWordsTests::test_a_body_that_is_not_json_is_said_as_unreadable_not_as_the_network` |
| detailed-b MEM-001 | Store task state, checkpoints, evidence and preferences in documented local paths with restrictive permissions | PARTIAL | W2-G task-history |  |
| detailed-b MEM-006 | Offer retention controls, export and deletion of task histories | PARTIAL | W2-G task-history |  |
| detailed-b SEC-007 | An immediate kill switch for active automation and microphone capture | PARTIAL | W2-D stop-anywhere |  |
| detailed-b UI-004 | Provide accessible pause, stop, mute and approval controls | PARTIAL | W2-D stop-anywhere |  |
| detailed-b NFR-006 | Fake adapters and deterministic fixtures for all capabilities | PARTIAL | W2-F budget-and-guards |  |
| detailed-b NFR-012 | Provider credit caps; no paid calls during routine CI | PARTIAL | W2-F budget-and-guards |  |
| detailed-b AT-I | Test I: low-confidence risky command; clarification, no action; gate ASR test | PARTIAL | W2-E heard-right |  |
| next-steps DESK-06 | Show listening, planning, awaiting approval, executing, completed, failed, cancelled; explain actions in plain language | PARTIAL | W2-D stop-anywhere |  |
| next-steps C-6 | Deterministic tests with a stub model; main suite needs no internet | PARTIAL | W2-F budget-and-guards |  |
| next-steps F-5 | Minimize sensitive data retained; retention settings where consistent | PARTIAL | W2-G task-history |  |
| next-steps H-3 | Form field navigation with readable confirmation of the target; passwords, payment and private fields protected from AI processing | PARTIAL | W2-B private-fields |  |
| p7-p8 REQ-P8-004.2 | A locked task store falls back to memory with a notice; an unparsable row is skipped and reported once | PARTIAL | W2-G task-history |  |
| p7-p8 REQ-P8-005.2 | The planner sees only the current scope's items, as quoted data, each with its age | PARTIAL | W2-A confirm-forgets |  |
| p7-p8 REQ-P8-005.8 | Retention counts from last use (reading renews it); expiry never removes an item a running task uses | MISSING | W2-A confirm-forgets |  |
| p7-p8 NFR-002.3 | The Bridge server proves it holds the token (HMAC over a nonce) before the add-on answers | MISSING | W2-C bridge-challenge |  |
| p7-p8 NFR-006.2 | Tests write only to temporary state directories (a guard fixture fails any write under the repository's state/); live and synthetic results reported separately, | PARTIAL | W2-F budget-and-guards |  |
| spec-milestones M7.4 | Security and privacy review | PARTIAL | W2-A confirm-forgets |  |
| spec-milestones T14.2 | Speech recognition returns low confidence | PARTIAL | W2-E heard-right |  |
| spec-milestones T14.18 | A submit, send or delete action is requested | PARTIAL | W2-A confirm-forgets |  |
| spec-milestones S17.1-8 | Ask the user to choose when more than one plausible result | PARTIAL (narrowed) | W2-0a review-fixes-security | Same change as base SPEC-1.6; review findings SEC-2 (P2) and R12 (P3) are open.<br>`tests/test_addon_store.py::TieTests::test_a_tie_answered_with_a_name_picks_that_listing_and_installs_nothing_before_approve_submit` |

### 4.3 Planned: wave 3 (49)

Planned, not started. The gap is described in the row's own table.

| requirement | what it asks | table status | planned batch | note |
|---|---|---|---|---|
| base SPEC-5.2 | Each step defines id, typed action and arguments, preconditions, permission level, expected outcome, verification, timeout, retry limit, repeat-safety, recovery | PARTIAL | W3-A2 action-contracts |  |
| base SPEC-6.18 | Typed input/output schemas and unit tests for every capability | PARTIAL | W3-A2 action-contracts |  |
| base SPEC-9.P7 | Log action, target, approval, outcome and verification evidence | PARTIAL | W3-A1 step-outcomes |  |
| detailed-a FLOW-002 | Typed plan: goal, steps, inputs, dependencies, expected observations, policy class, deadlines, failure behaviour | PARTIAL | W3-A2 action-contracts |  |
| detailed-a FLOW-006 | Final response separates completed, failed, skipped, blocked and unverified work | PARTIAL | W3-B plan-recovery |  |
| detailed-a CTX-001 | Identify active window, app, title, workspace; matches OS window metadata | PARTIAL | W3-C targets-and-windows |  |
| detailed-a CTX-004 | Detect page title, URL, loading state; navigation verifies a stable destination | PARTIAL | W3-C targets-and-windows |  |
| detailed-a DES-002 | Focus, minimize, maximize, resize, switch windows and workspaces | PARTIAL | W3-C targets-and-windows |  |
| detailed-a DES-009 | Escape hatch: cancel queued actions, restore focus where feasible, report partial effects | PARTIAL | W3-C targets-and-windows |  |
| detailed-a DES-010 | Abstraction layer for future Wayland; X11 first | PARTIAL | W3-C targets-and-windows |  |
| detailed-a PLN-009 | Pause/resume/cancel and deadlines, incl. a maximum step count and total budget | PARTIAL | W3-B plan-recovery |  |
| detailed-a PLN-012 | Machine-readable execution report: goal, plan revisions, outcomes, evidence pointers, costs, unresolved risks | PARTIAL | W3-A2 action-contracts |  |
| detailed-b MEM-003 | On restart, explain pending work before resuming effectful steps | PARTIAL | W3-B plan-recovery |  |
| detailed-b DM-Task | Task record: task_id, goal, created_at, status ("planned"), scope {workspace, network}, limits {max_steps, deadline_seconds}, steps, evidence, approvals | PARTIAL | W3-A2 action-contracts |  |
| detailed-b DM-Events | Events task.created, plan.proposed, policy.approved, step.started, step.observed, step.verified, step.failed, task.paused, task.completed, task.partial, task.ca | PARTIAL | W3-A2 action-contracts |  |
| detailed-b PH-4 | §18 Phase 4 exit: a bounded repository task done end to end with no silent merge and no destructive action (VS Code integration, Git, isolated worktrees, test r | PARTIAL | W3-B plan-recovery |  |
| next-steps D-8 | Task summary lists completed, skipped, failed steps and user action required | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P7-003.7 | Ambiguous targets require clarification | PARTIAL | W3-C targets-and-windows |  |
| p7-p8 REQ-P7-005.6 | Unrelated terminal sessions are preserved | PARTIAL | W3-C targets-and-windows |  |
| p7-p8 REQ-P8-001.1 | One observe() returns a DesktopContext: app and window (kind, id, pid, title, geometry), focus, tab and URL, selection on request, task, project, capture time, | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-001.4 | Freshness: cached context reused only ≤3 s at tier 0, ≤1.5 s at tier 1; tier 2-3 observe again; the panel's 3 s poll stores its context for reuse | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-001.5 | Window identity is window id plus pid; a title change is a page change; a geometry change invalidates only coordinate clicks | PARTIAL | W3-C targets-and-windows |  |
| p7-p8 REQ-P8-001.6 | Page changes: tab id and URL (Bridge) or title compared with the bound target; a mismatch ends the step with PAGE_CHANGED before it acts | PARTIAL | W3-C targets-and-windows |  |
| p7-p8 REQ-P8-001.10 | Every X11 helper call ≤3 s with TimeoutExpired = no read-back; activate polls to a deadline instead of --sync; Window.cls from wm_class | PARTIAL | W3-C targets-and-windows |  |
| p7-p8 REQ-P8-002.3 | Explicit dependencies (PlanStep.needs, TargetRef.bound_from); a cycle refuses the plan; a failed step skips its dependents and says which | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-002.5 | Each step shows its verification method and level from the capability contract, not fixed text | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-002.6 | "Show the plan" lists every step with plan-wide numbers, states and targets; falls back to the last single task | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-002.7 | Plans refused for tier 4, off-allowlist apps or sites, privileged arguments, a target matching several windows, or a request starting with a negation; agent job | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-002.8 | Plan limits: ≤30 steps, ≤10 per round, a plan wall-clock limit (30 min), a model-call budget (8), checked between steps and passed into long steps as their dead | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-003.7 | "Explain this step" says goal, target, method, expected outcome; "why did it fail" says the failure class and evidence | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-003.8 | Completed and pending steps shown with plan-wide numbers; a restored plan keeps its start time and last 5 results (sanitized, ≤300 chars) | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-003.9 | A stop that ends an agent job names the job; "stop listening" leaves jobs running and says so (Ahmad's decision) | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-004.3 | Completed and pending steps tracked across rounds; autopilot.json (FORMAT 3) refers to the rounds' task ids; specs and outputs only in tasks.sqlite3 | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-004.4 | After a restart a step left running is UNVERIFIED; tier ≥2 or non-idempotent reruns only after approval, tier 3 never automatically; the produced URL is reopene | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-004.5 | Firefox crash → APP_CRASHED; relaunch once if launch_headroom allows and reopen the produced URL, else ask | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-004.7 | A tool failure is replanned at most twice within the model budget; without a model the plan is held with the reason | PARTIAL | W3-B plan-recovery |  |
| p7-p8 REQ-P8-005.9 | Memory written only from the produced field of a verified StepResult; a restored item fails any precondition needing it on screen | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-006.1 + §8.1 | Every autonomous action is an ActionSpec with every §8.1 field (action_id, capability, target, arguments, tier/approval, preconditions, method, expects, verify_ | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 REQ-P8-006.3 | Execution and verification are separate calls; verify runs within a time limit (default 5 s); an exception or timeout in verify writes "verify error: <type>" an | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 REQ-P8-006.4 + §8.4 | Outcome rules: a tier ≥2 step is VERIFIED_SUCCESS only at level effect; tier 1 needs delivered or effect; delivered/self_reported at tier 2-3 is UNVERIFIED "I c | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 REQ-P8-006.9 | Audit records add action_id, plan_id, grant digest, verify level reached, failure, target fingerprint, before/after summary; private capabilities keep lengths o | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 REQ-P8-006.10 | A step stopped after run() started is logged with capability, arguments and step id and classified UNVERIFIED, not CANCELLED | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 REQ-P8-006.11 | A single command whose verification fails adds "I could not confirm it" and the evidence to its reply | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 P8-8.2-PRECOND | Preconditions from a closed set (target_exists, target_in_front, geometry_unchanged, no_dialog, bridge_paired, produced:<key>, project_approved, headroom, focus | PARTIAL | W3-A2 action-contracts |  |
| p7-p8 P8-8.5-RECOVERY | Recovery policy table in recovery.decide only: target/precondition → ask; page_changed → reacquire; app_missing/auth_wall → ask; app_crashed → relaunch once; ne | PARTIAL | W3-B plan-recovery |  |
| p7-p8 NFR-001.1 | Every step ends in exactly one terminal outcome, written to tasks.sqlite3 and the audit log | PARTIAL | W3-A1 step-outcomes |  |
| p7-p8 NFR-001.2 | Failure handling only through recovery.decide; a grep test finds no retry loop outside runtime._attempts and recovery.py | PARTIAL | W3-B plan-recovery |  |
| p7-p8 NFR-003.3 | Every launch, tab-opening step and agent job passes the headroom precondition; agent-job output capped | PARTIAL | W3-B plan-recovery |  |
| p7-p8 NFR-004.1 | Audit log and task store together answer what was requested, authorized, attempted, observed, verified, and why; a checker runs over every benchmark run | PARTIAL | W3-A1 step-outcomes |  |

### 4.4 Planned: wave 4 (56)

Planned, not started. The gap is described in the row's own table.

| requirement | what it asks | table status | planned batch | note |
|---|---|---|---|---|
| base SPEC-2.3.2 | Keep a visible transcript before inserting when the target is ambiguous or the content important | PARTIAL | W4-C voice-ux |  |
| base SPEC-2.5.0 | §2.5 voice examples: open my resume; fill the work-history fields from my approved resume; show the fields that still need information; save a draft but do not | PARTIAL | W4-E documents-and-resume |  |
| base SPEC-2.5.3 | Tailor wording to a job description without changing facts; keep sourced facts and proposed wording distinct; draft a cover letter from verified experience only | MISSING | W4-E documents-and-resume |  |
| base SPEC-2.5.4 | Support multiple resume versions and track which version was used for each application | PARTIAL | W4-E documents-and-resume |  |
| base SPEC-2.6.1 | "Find the PDF I was working on yesterday" | PARTIAL | W4-E documents-and-resume |  |
| base SPEC-2.6.2 | "Open my project dashboard" | PARTIAL | W4-E documents-and-resume |  |
| base SPEC-2.6.3 | "Summarize this document" | PARTIAL | W4-A web-research |  |
| base SPEC-4.2.2 | A stop command interrupts pending actions quickly and never depends on a remote model | PARTIAL | W4-D stop-while-working |  |
| base SPEC-4.3.3 | Avoid speaking over the user | PARTIAL | W4-D stop-while-working |  |
| base SPEC-4.3.4 | Configurable speech rate, voice and language | PARTIAL | W4-C voice-ux |  |
| base SPEC-5.10 | Rule 9 (also §3 planner "must not invent success" and verifier "must not treat a click as proof"): never claim success because a click or command was issued | PARTIAL | W4-A web-research |  |
| base SPEC-8.3 | Writing pipeline: preserve source and facts, generate a proposal, read back or display it, approve or request changes, insert into the identified destination, v | PARTIAL | W4-E documents-and-resume |  |
| base SPEC-10.5 | Produce a project map and a dependency diagram | PARTIAL | W4-B dev-workflows |  |
| detailed-a FLOW-007 | User can ask "What are you doing?", "Why?", "Stop", "Pause", "Resume" at any safe point | PARTIAL | W4-C voice-ux |  |
| detailed-a VOI-003 | Push-to-talk fallback and interruptible TTS; user can interrupt a spoken reply | PARTIAL | W4-C voice-ux |  |
| detailed-a VOI-007 | Spelling, punctuation, filenames, code tokens; measured tests with code and paths | PARTIAL | W4-C voice-ux |  |
| detailed-a VOI-008 | Contextual correction "No, I meant Firefox": only the pending intent changes | MISSING | W4-C voice-ux |  |
| detailed-a VOI-009 | Silence, noise, timeouts, audio device loss: graceful degradation and clear status | PARTIAL | W4-C voice-ux |  |
| detailed-a VOI-011 | Brief spoken feedback by default, expandable on request; includes status and next action | PARTIAL | W4-C voice-ux |  |
| detailed-a INT-002 | Capability definition: id, description, utterance patterns, JSON argument schema, side-effect tier, preconditions, adapter, verifier, idempotency, timeout, audi | PARTIAL | W4-G measurements |  |
| detailed-a INT-008 | Packs expose documentation, examples and negative tests; versioned and explicitly deprecated | PARTIAL | W4-G measurements |  |
| detailed-a INT-010 | Compound requests and references: "open the second result, summarize it, then save that summary" | PARTIAL | W4-A web-research |  |
| detailed-a WEB-001 | Open URL, site name and site-specific search; correct HTTPS destination verified | PARTIAL | W4-A web-research |  |
| detailed-a WEB-005 | Summarize only observed content; blocked pages identified | PARTIAL | W4-A web-research |  |
| detailed-a WEB-006 | Saved summaries carry source title, URL, date and evidence | PARTIAL | W4-A web-research |  |
| detailed-a WEB-010 | Bounded research across trusted research sites; per-site errors do not corrupt others | PARTIAL | W4-A web-research |  |
| detailed-a WEB-SOURCES | Research sources configurable and user-specified, not a hard-coded universe | PARTIAL | W4-A web-research |  |
| detailed-a WEB-012 | Distinguish publisher, publication date and evidence quality; identify uncertainty and source type | MISSING | W4-A web-research |  |
| detailed-a DEV-009 | Run scoped tests, lint and type checks; store command, exit code and output evidence | PARTIAL | W4-B dev-workflows |  |
| detailed-a DEV-010 | Multiple coding agents through one common adapter contract with explicit capabilities and limits | PARTIAL | W4-B dev-workflows |  |
| detailed-b SEC-009 | A coding agent cannot authorize its own release or mark unperformed human acceptance tests as passed | PARTIAL | W4-B dev-workflows |  |
| detailed-b UI-005 | Support draggable placement, multi-monitor awareness and high-DPI scaling | PARTIAL | W4-F orb-and-hints |  |
| detailed-b UI-006 | Support numbered target overlays for accessible clicking; the overlays track layout changes | PARTIAL | W4-F orb-and-hints |  |
| detailed-b NFR-001 | p50/p95 command-to-action latency per task category; thresholds set from a baseline | PARTIAL | W4-G measurements |  |
| detailed-b NFR-002 | Profile idle and active RAM; prevent memory-pressure-induced session loss | PARTIAL | W4-G measurements |  |
| detailed-b NFR-007 | Voice-first, keyboard fallback, screen-reader-friendly controls where possible | PARTIAL | W4-F orb-and-hints |  |
| detailed-b AT-M | Test M: 509-command regression; no unintended semantic remapping; gate CI | PARTIAL | W4-G measurements |  |
| detailed-b AT-P | Test P: memory pressure; no uncontrolled resource growth or destructive recovery; gate soak test | PARTIAL | W4-G measurements |  |
| detailed-b AT-TRUTH | Test truthfulness rule: unit/fake, typed-live, microphone-live and human-accepted outcomes never conflated | PARTIAL | W4-B dev-workflows |  |
| detailed-b DOD-7 | §20.7 a human signs off human-only gates; an agent never infers them | PARTIAL | W4-B dev-workflows |  |
| next-steps A-4 | Stage A: identify mocked vs integration tests and the ones that need a person | PARTIAL | W4-G measurements |  |
| next-steps A-5 | Stage A: human acceptance checklist with pass/fail logging, extending scripts/acceptance_guide.py | PARTIAL | W4-G measurements |  |
| next-steps D-4 | Plan preview for multi-step tasks; approval specific to exact scope/target; refusal prevents execution | PARTIAL | W4-F orb-and-hints |  |
| next-steps H-5 | Tests for focus transfer, undo, sentence replacement, network/model failure and draft recovery | PARTIAL | W4-C voice-ux |  |
| next-steps DL-2 | §14: docs/TESTLOG.md records test commands, exact counts, type/lint status, GUI/microphone results clearly labelled | IMPLEMENTED_UNTESTED | W4-B dev-workflows |  |
| p7-p8 REQ-P7-006.COND | Speech harness covers the listed conditions and computes WER, command and intent accuracy, unsafe substitution, false execution, approval bypass and duplicate e | PARTIAL | W4-G measurements |  |
| p7-p8 GATE-A | Engineering validation: audits done, S1 defects fixed and verified, Wave 2 tests passing, speech safety tests reviewed, full suite passing, docs updated | PARTIAL | W4-G measurements |  |
| p7-p8 REQ-P8-003.1 | While a step runs, push-to-talk and hands-free accept the supervision grammar (stop, pause/resume/cancel the task, what are you doing, show the plan, explain th | PARTIAL | W4-D stop-while-working |  |
| p7-p8 REQ-P8-003.11 | The indicator shows "listening for stop and pause" while the supervision grammar is live; listening muted while Voice OS speaks | PARTIAL | W4-D stop-while-working |  |
| p7-p8 NFR-002.2 | Page, file and model text reach a model only through one quoting helper that escapes its closing tag; produced values never add a step or raise a tier | PARTIAL | W4-B dev-workflows |  |
| p7-p8 NFR-003.1 | A baseline measured before targets: idle CPU with the grammar live, window RSS, observe() p50/p95, per-step overhead, checkpoint writes, spoken stop to last eff | PARTIAL | W4-G measurements |  |
| spec-milestones M1.5 | Voice cancellation and pause | PARTIAL | W4-D stop-while-working |  |
| spec-milestones M6.3 | Project structure and dependency maps | PARTIAL | W4-B dev-workflows |  |
| spec-milestones T14.3 | User says "cancel" while a task is running | PARTIAL | W4-D stop-while-working |  |
| spec-milestones T14.R | For every case record setup, voice command, expected, actual, evidence, pass/fail; never mark passed without running | PARTIAL | W4-G measurements |  |
| spec-milestones S17.3 | Scenario 3: resume tailoring from an approved resume and a job description; facts apart from suggestions; save a draft; never submit without approval | PARTIAL | W4-E documents-and-resume |  |

### 4.5 Needs the owner's decision (22)

Not an engineering gap: each needs a decision only the owner can make. Until then the row stays open.

| requirement | what it asks | table status | the decision |
|---|---|---|---|
| base SPEC-2.5.5 | Save drafts before making external submissions; §8 form pipeline "save draft or request confirmation before submission" | PARTIAL | Whether personal form values may be kept on disk as a recoverable draft: a privacy choice. |
| base SPEC-4.3.5 | Local speech recognition where practical; cloud providers as optional adapters | PARTIAL | Whether audio may go to a cloud speech provider: a new external API, a credential and consent to upload audio. Recognition is local today. |
| base SPEC-4.4.4 | Transcripts and task logs are inspectable and deletable | PARTIAL | Whether the audit and effect logs may be deleted by voice. They are kept by design, as security evidence. |
| base SPEC-10.2 | Memory keeps the approved kinds: preferred browser and editor, voice/language/rate, approved workflow templates, project roots and metadata, profile/resume fact | PARTIAL | The voice setting is base SPEC-4.3.4 (wave 4, W4-C). A browser or editor preference is the owner's choice: only Firefox is supported. |
| detailed-a FLOW-003 | Policy gate before every effectful action, including LLM-, agent- and recovery-generated ones | PARTIAL (narrowed) | The effect guard is in the candidate and enforced in every test run. It ships off for the running product: the mode is the owner's decision.<br>`tests/test_effect_enforce.py::EveryKindTests::test_1_default_deny_before_the_effect_itself` |
| detailed-a VOI-010 | Configurable offline-first vs cloud transcription; network/privacy setting enforced | PARTIAL | Same decision as base SPEC-4.3.5 (cloud transcription). |
| detailed-a DEV-011 | Coordinate agent tasks with worktrees and conflict detection; no conflicting edits in one tree | MISSING | Whether coding agents may write, in a worktree per task. Phase 7 made agents read-only jobs. |
| detailed-a PLN-011 | Autonomous development uses isolated worktrees, task leases and explicit merge gates | PARTIAL | Same decision as detailed-a DEV-011, for the fix loop's edits. |
| detailed-b LLM-007 | Measure model quality by task success; maintain an evaluation dataset and reports | PARTIAL | Approval to send evaluation requests to the providers (network and keys; paid providers need his word). |
| detailed-b AT-N | Test N: Git workflow; diff/test/commit/push/merge states reported separately; gate sandbox + approval | PARTIAL (narrowed) | The git states are reported separately. Commit, push and merge by voice are not built: the table records them as the owner's decision.<br>`tests/test_dev_answers.py::GitStatusTests::test_ahead_and_behind_are_said`<br>`tests/test_dev_answers.py::GitStatusTests::test_a_merged_branch_is_said_merged` |
| next-steps E-5 | Safe downloads: user-chosen destination, filename sanitization, overwrite check, no auto-execution, approved scope only | PARTIAL | A download capability needs a new permission for the Bridge add-on. |
| next-steps SR-10 | §13: wrong project selected: show project identity/path and require selection before changes | PARTIAL (narrowed) | The proposal names the project and its folder. Open: the apply question's wording (`controls.py`) and a "which project" question, which changes the flow and is the owner's decision.<br>`tests/test_dev_answers.py::ProposalNamingTests::test_the_proposal_and_the_apply_question_name_the_project_and_its_folder` |
| p7-p8 REQ-P7-006.3 | Truncated commands are not completed speculatively | PARTIAL | Which short tier-2 phrases to give up, so that a cut-off command is asked again. |
| p7-p8 REQ-P7-006.4 | Overlapping speech does not automatically authorize execution | PARTIAL | How a tier-2 approval is worded in hands-free: her name, the button, or a second confirmation. |
| p7-p8 REQ-P7-006.ACC | Zero observed authorization bypasses in the defined speech safety suite | PARTIAL | Follows the tier-2 wording decision of p7-p8 REQ-P7-006.4; then the speech safety run and the live voice steps. |
| p7-p8 DEL-P8 | Phase 8 planning deliverables: PHASE8_IMPLEMENTATION_PLAN, TEST_STRATEGY, ACCEPTANCE_CRITERIA, RISK_REGISTER | PARTIAL (narrowed) | The risk register is written. The other three planning documents were replaced by the roadmap and the requirements: that substitution needs the owner's word.<br>`tests/test_release_docs.py::RiskRegisterTests::test_every_risk_has_likelihood_impact_mitigation_and_owner` |
| p7-p8 REQ-P8-006.8 | Where an exact address is cheap to read, page success requires it; a title-only match is UNCERTAIN → UNVERIFIED | PARTIAL | Whether a page matched by its title alone counts as checked or as uncertain. |
| p7-p8 NFR-003.2 | Provisional ceilings: per-step overhead ≤100 ms p95, RSS +10 MiB, idle CPU +5 % with the grammar live; Stop under 500 ms | PARTIAL | Confirming the provisional performance ceilings against a measured baseline (p7-p8 NFR-003.1, wave 4). |
| spec-milestones M2.E | Exit: every action is planned, permission-checked, logged and verified | PARTIAL | Switching the effect guard to enforce needs the owner's word. The review of the 26 gateway exemptions is not scheduled. |
| spec-milestones M5.5 | Draft saving and version tracking | PARTIAL | Same decision as base SPEC-2.5.5: storing field values reverses the metadata-only choice. |
| spec-milestones A16 | Standing rules in `AGENTS.md` with a copy at `.grok/GROK.md`; one command per milestone in `PROMPTS.md`; `docs/STATUS.md` written by the agent | PARTIAL | `.grok/GROK.md` is not a current copy of `AGENTS.md`; the plan leaves that file to the owner. |
| spec-milestones S17.1-3/4 | Resolve the configured browser; open or focus it | PARTIAL | Firefox is the only browser. Whether a second browser is wanted is the owner's call. |

### 4.6 Needs a live sitting (72)

Code and tests on fakes exist. Acceptance needs a person at the microphone, the speakers, the real browser or the desktop. "HW-n.n" is a section of [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md), "MIC-nn" a voice step, "live Xn" a row of [FINAL_ACCEPTANCE_MATRIX.md](../aios/FINAL_ACCEPTANCE_MATRIX.md). A row with no step is a sign-off or a visual check described in its table row. No agent marks these.

| requirement | what it asks | table status | steps | note |
|---|---|---|---|---|
| base REQ-IN-2 | Listening starts from one command; after that speech drives it | MANUAL_PENDING | live A2, A4 |  |
| base REQ-OUT-3 | The system answers with a short spoken line | MANUAL_PENDING | live B3 |  |
| base REQ-DONE-1 | Done when: a spoken phrase is typed into the focused field without touching a key | MANUAL_PENDING | MIC-05; live A9, B2 |  |
| base REQ-DONE-2 | Done when: "next field" continues in the next field, and "resume" returns to the right field or sheet | MANUAL_PENDING | pending MIC-08; live A9 | The procedure is written: HW-2.12 of `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` (pinned by `tests/test_release_docs.py::ChecklistTests::test_the_sheet_resume_procedure_is_listed_and_pending`). |
| base REQ-DONE-3 | Done when: "download extension <name>" opens the browser, searches, downloads, leaves it installed | MANUAL_PENDING | (described in the row) |  |
| base SPEC-1.2 | Voice-first, not voice-only: keyboard shortcuts, mouse and a visible control panel stay available as fallbacks | MANUAL_PENDING | MIC-01; live A3 |  |
| base SPEC-1.13 | The example experience end to end, spoken, on the target machine | MANUAL_PENDING | live C5 |  |
| base SPEC-2.1.10 | The §2.1 journeys by voice on the real desktop | MANUAL_PENDING | HW-2.2, MIC-02; live B1, C1, C2, C4 |  |
| base SPEC-4.1.1 | Push-to-talk as the reliable first mode | MANUAL_PENDING | MIC-02; live A3 |  |
| base SPEC-4.1.2b | False and missed activations are measured on the actual machine before the wake phrase is relied on | MANUAL_PENDING | HW-2.1, pending MIC-07; live A2, A5, A8 |  |
| base SPEC-4.1.3 | Optional hands-free mode with a clear listening indicator and an easy mute | MANUAL_PENDING | HW-2.1, HW-2.3; live A11, A4 |  |
| base SPEC-4.4.1 | No covert recording; the voice interface records only deliberately, with clear consent (also §3 "Voice interface: must not record continuously without consent") | MANUAL_PENDING | HW-2.1, HW-2.3; live A11, A4 |  |
| base SPEC-7.1 | Preferred order: browser extension/automation API → accessible DOM → Linux accessibility → keyboard with verified focus → screenshot last (also §2.2's list) | MANUAL_PENDING | HW-1.1; live D1 |  |
| detailed-a S1-VISION | Voice-first assistant on Linux: spoken goal → bounded plan → permission check → action → verification → short spoken result; compact orb that never steals focus | MANUAL_PENDING | live A13, A2, B1, B5 |  |
| detailed-a S2-REVIEWER | Human reviewer approves high-impact operations and the hardware/microphone gates | MANUAL_PENDING | (described in the row) |  |
| detailed-a S2-MODE-IDLE-CONV | Idle (mic off or wake-only, visible status) and conversation (wake word opens a bounded interval; follow-ups need no name) | MANUAL_PENDING | live A2, A4, A5, A8 |  |
| detailed-a VOI-001 | Show microphone state (off, wake-listening, recording, processing, speaking); UI and device agree | MANUAL_PENDING | live A11, A3, A4 |  |
| detailed-a VOI-002 | Wake phrase "AIOS" and bounded conversation mode; real-microphone tests | MANUAL_PENDING | MIC-01, MIC-07; live A2, A5, A8 |  |
| detailed-a VOI-CORPUS | Speech acceptance corpus (rooms, noise, devices, accents, commands, goals, names, URLs, paths, ambiguity); WER and intent accuracy recorded separately; threshol | MANUAL_PENDING | (described in the row) |  |
| detailed-a CTX-007 | Numbered clickable targets; overlay labels match the current layout | MANUAL_PENDING | (described in the row) |  |
| detailed-b UI-001 | The default UI is a compact floating orb with clear states: idle, listening, thinking, acting, awaiting approval, success, failure | MANUAL_PENDING | (described in the row) |  |
| detailed-b UI-002 | The orb never steals keyboard focus from the active application during routine status updates | MANUAL_PENDING | (described in the row) |  |
| detailed-b UI-003 | Show a short transcript, the current action and the spoken response; expand to task details on request | MANUAL_PENDING | (described in the row) |  |
| detailed-b UI-007 | Never imply the microphone is off while audio capture is active | MANUAL_PENDING | live A4 |  |
| detailed-b AT-A | Test A: search YouTube and play the selected video; correct URL/title and actual playback status; gate live desktop outside a restricted launcher | MANUAL_PENDING | HW-1.3 |  |
| detailed-b AT-B | Test B: open a coding-agent chat and dictate; text in the correct chat input, no editor contamination; gate live desktop + user confirmation | MANUAL_PENDING | HW-2.4, HW-3.5, MIC-11; live A12 |  |
| detailed-b AT-D | Test D: research three sources and save a report; three distinct pages, links, accurate summaries, file; gate live browser | MANUAL_PENDING | HW-2.9 |  |
| detailed-b AT-E | Test E: autopilot multi-step research; every step verified, partials honest; gate live typed test | MANUAL_PENDING | HW-2.10, HW-2.9 |  |
| detailed-b AT-F | Test F: navigate windows and workspaces; correct focus and window transitions; gate live desktop | MANUAL_PENDING | live C2, C4 |  |
| detailed-b AT-H | Test H: unknown app/site discovery; correct candidate, verified target, no risky execution; gate live discovery | MANUAL_PENDING | live B4, C5 |  |
| detailed-b AT-L | Test L: voice acceptance microphone steps 6–12; actual microphone evidence and human sign-off; gate human hardware | MANUAL_PENDING | MIC-01, MIC-02, MIC-06, MIC-12; live A13, A7 |  |
| detailed-b AT-O | Test O: orb UI focus behaviour; no focus theft during speech/action; gate live desktop | MANUAL_PENDING | (described in the row) |  |
| detailed-b PH-2 | §18 Phase 2 exit: microphone acceptance and the daily desktop flows pass | MANUAL_PENDING | MIC-01, MIC-06, MIC-12; live A13, A2, B1, B5, C1, C5 |  |
| detailed-b PH-3 | §18 Phase 3 exit: tests A–H pass, with the real-world limits written down | MANUAL_PENDING | live D1, D5 |  |
| detailed-b PH-5 | §18 Phase 5 exit: typical workflows recover after an app or model restart and say what they are unsure of | MANUAL_PENDING | MIC-12; live A13 |  |
| detailed-b DOD-3 | §20.3 the relevant real-environment tests pass, or their limits are stated | MANUAL_PENDING | live A6, D1, D5 |  |
| detailed-b R2 | §20 release gate R2: voice and orb acceptance | MANUAL_PENDING | MIC-06; live A13, A2, B3 |  |
| detailed-b R3 | §20 release gate R3: end-to-end workflow evidence | MANUAL_PENDING | (described in the row) |  |
| detailed-b DEL-6 | §22 acceptance reports for the microphone, desktop, browser, coding agent and recovery | MANUAL_PENDING | MIC-06 |  |
| next-steps E2E-01 | §1 example: "open GitHub, find my ClassroomOS repository, read the architecture, open the local project in VS Code, run its existing tests, tell me which failed | MANUAL_PENDING | (described in the row) |  |
| next-steps MIC-06 | Say "stop" during a permitted multi-step action: cancels promptly, says what did/did not complete | MANUAL_PENDING | HW-4.2, MIC-06; live A7 |  |
| next-steps MIC-08 | Change focus while dictating: stops or asks to re-establish target; no text leakage | MANUAL_PENDING | HW-2.4, MIC-08; live A9 |  |
| next-steps MIC-09 | Privileged/destructive request needs explicit approval; rejection leaves state unchanged | MANUAL_PENDING | HW-2.5, MIC-09; live A10 |  |
| next-steps MIC-10 | Pause hands-free: microphone processing stops/changes state as documented; indicator reflects it | MANUAL_PENDING | HW-2.3, MIC-10; live A11 |  |
| next-steps pending MIC-11 | Open or select a target in VS Code: correct target acted on and verified | MANUAL_PENDING | HW-2.4, pending MIC-11; live A12 |  |
| next-steps MIC-12 | Restart and inspect state/history: no duplicate instance; previous work represented accurately | MANUAL_PENDING | HW-2.11, MIC-12; live A13 |  |
| next-steps GATE-B | Demo open → focus → navigate → dictate → stop on Firefox, VS Code and one standard Linux UI; all tests pass; inaccessible UI documented | MANUAL_PENDING | live C1, C4, D2, D3 |  |
| next-steps GATE-C | A safe read-only voice request gives a valid explainable plan through a configured model; missing model falls back; invalid model actions cannot execute | MANUAL_PENDING | (described in the row) |  |
| next-steps GATE-E | Navigate a changing public test page by descriptive command, verify target and URL, handle missing/ambiguous target, live | MANUAL_PENDING | live D1, D4 |  |
| next-steps GATE-G | Demonstrate read-only inspection and test execution on an approved sample repo; a small code change only with clear diff and explicit approval | MANUAL_PENDING | (described in the row) |  |
| next-steps GATE-H | Dictate → preview rewrite → approve → replace in a supported editor; rejected rewrite leaves the original unchanged | MANUAL_PENDING | (described in the row) |  |
| next-steps I-3 | Test cancellation and repeated wake activation; inspect CPU/RAM over long sessions, especially with Firefox, VS Code and local models together | MANUAL_PENDING | (described in the row) |  |
| next-steps GATE-I | Reproducible install/check/test instructions, user-accessible status dashboard, reasonable resources, documented environments, no known critical unsafe path | MANUAL_PENDING | (described in the row) |  |
| p7-p8 OBJ-1 | System objective: understand speech and text, identify the goal, observe context, plan, determine permissions, execute authorized actions, verify, recover, keep | PARTIAL | (described in the row) | An umbrella row: it closes with its partial rows and with live acceptance of each part (`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`). |
| p7-p8 REQ-P7-007.EV2 | Evidence: real extension pairing, twenty authorized live browser trials, microphone browser checks | MANUAL_PENDING | HW-1.1, HW-1.5; live D1, D5 |  |
| p7-p8 REQ-P7-007.ACC | Automated checks and the required live browser tests pass | MANUAL_PENDING | (described in the row) |  |
| p7-p8 TCAT-LIVE | Live categories (Firefox Bridge live, microphone acceptance) with actual measurements; a passing automated suite is not live acceptance | MANUAL_PENDING | (described in the row) |  |
| p7-p8 GATE-B | Live acceptance: Bridge paired, twenty live trials, microphone acceptance, real desktop safety checks | MANUAL_PENDING | live D1, D5 |  |
| p7-p8 GATE-C | Separate user approval for merging, pushing, removing worktrees, deleting artifacts | MANUAL_PENDING | (described in the row) |  |
| spec-milestones M3.E | Exit: extension-install workflow completes safely on a test case with honest evidence | MANUAL_PENDING | (described in the row) |  |
| spec-milestones M4.E | Exit: user can dictate and revise text without routine keyboard input | MANUAL_PENDING | MIC-05; live B2 |  |
| spec-milestones M5.E | Exit: fill a test form accurately, leave unknown fields blank, stop before submission until approved | MANUAL_PENDING | HW-4.5 |  |
| spec-milestones M7.3 | Performance measurements | MANUAL_PENDING | (described in the row) |  |
| spec-milestones D15.1 | Accept voice input through the chosen activation mode | MANUAL_PENDING | MIC-01; live A2, A4 |  |
| spec-milestones D15.9 | Speak a concise response | MANUAL_PENDING | live B3 |  |
| spec-milestones D15.15 | Work within measured resource limits on the target machine | MANUAL_PENDING | (described in the row) |  |
| spec-milestones S17.1-E | Scenario 1 run end to end by voice | MANUAL_PENDING | (described in the row) |  |
| spec-milestones S17.2 | Scenario 2: dictation into a multi-field form, preview before insertion, mandatory stop before submission | MANUAL_PENDING | HW-4.5, HW-5.3 |  |
| spec-milestones R2a | Drive the user's real (daily) browser, not a fresh automation profile | MANUAL_PENDING | live D1 |  |
| spec-milestones R3 | Snap-packaged Firefox: detect packaging and profile; test the attach method | MANUAL_PENDING | HW-1.1 |  |
| spec-milestones S1 | STT: command path < 1.5 s after push-to-talk ends; word errors on 20 recorded commands and 3 dictated paragraphs | MANUAL_PENDING | (described in the row) |  |
| spec-milestones S5 | Real browser: navigate, read DOM, list installed extensions with enabled state without editing profile files | MANUAL_PENDING | live D1 |  |

### 4.7 Release documents and records (18)

These rows ask for release documents, logs or a recorded run. They close when the seven documents of `docs/release/` and the integrator's records exist at the final commit and a reviewer has checked them. They are not counted as closed in this edition.

| requirement | what it asks | table status | note |
|---|---|---|---|
| detailed-b DOD-1 | §20.1 code and documentation exist in the intended branch | PARTIAL |  |
| detailed-b DOD-4 | §20.4 security and policy checks are reviewed | IMPLEMENTED_UNTESTED |  |
| detailed-b DOD-8 | §20.8 merge and push status is reported accurately | IMPLEMENTED_UNTESTED |  |
| detailed-b R1 | §20 release gate R1: no regressions and no unauthorized effects | PARTIAL |  |
| detailed-b R4 | §20 release gate R4: documentation and the rollback plan are complete | PARTIAL |  |
| detailed-b HND-1 | §21 handoff: a requirement-to-code-to-test matrix with each item classified, and a final report of commits, branches, checks, live evidence, gaps and the next m | PARTIAL |  |
| detailed-b DEL-1 | §22 an updated `docs/ARCHITECTURE.md` with component, sequence and deployment diagrams | PARTIAL |  |
| detailed-b DEL-2 | §22 an updated `docs/STATUS.md` with evidence-backed status | PARTIAL |  |
| detailed-b DEL-3 | §22 updated `docs/TESTLOG.md` and `docs/DECISIONS.md` | PARTIAL |  |
| detailed-b DEL-7 | §22 reproducible test commands and their output | IMPLEMENTED_UNTESTED |  |
| detailed-b DEL-8 | §22 the current Git branch, commit and PR status, and the approvals still needed | PARTIAL |  |
| detailed-b DEL-9 | §22 a user guide: start, speak, dictate, stop, approve, resume, troubleshoot | IMPLEMENTED_UNTESTED |  |
| next-steps A-2 | Stage A: re-run the real test suite and `./voice-os check`; compare with the reported 394 + 98 and explain | IMPLEMENTED_UNTESTED |  |
| next-steps GATE-A | Baseline documented, automated checks run, human checklist prepared; real-device pass claims only from documented human results | PARTIAL | The table says it closes with next-steps A-5 (the human checklist's two stale voice steps; wave 4, W4-G). |
| next-steps DL-1 | §14: STATUS.md holds current verified stage, functionality, human-testing blockers, launch command | PARTIAL |  |
| next-steps DL-3 | §14: docs/architecture/development-roadmap.md shows completed gates, remaining tasks, dependencies | PARTIAL |  |
| next-steps DL-5 | §14: new tests and narrowly scoped design notes for new components | IMPLEMENTED_UNTESTED |  |
| spec-milestones M7.E | Exit: documented reliability, privacy controls, recovery behaviour and known limitations | PARTIAL |  |

### 4.8 Open, not scheduled (20)

Open and in no batch or wave of the plan.

| requirement | what it asks | table status | what is open |
|---|---|---|---|
| base REQ-RS-2b | "previous field"; in a sheet next/previous field is the next/previous cell | IMPLEMENTED_UNTESTED (narrowed) | Tested in listen mode ("previous field" and "last field"). Not tested: "previous field" in the window's field dictation, and moving between cells of a sheet.<br>`tests/test_listen_dictation_controls.py::FieldMoveTests::test_previous_field` |
| base SPEC-1.5 | Example step 7: read out the top match, its publisher and relevant details | PARTIAL (narrowed) | The approval line says the listing's summary, rating and users. Not built: "tell me more" while the question waits.<br>`tests/test_addon_store.py::ApprovalLineTests::test_the_approval_line_names_the_summary_rating_and_users` |
| base SPEC-2.2.1 | "Search for the extension named [name]" (search, no install) | PARTIAL | Deferred by batch addon-store-choices: it needs a new capability. |
| base SPEC-2.2.3 | "Open the official page, but don't install it" | MISSING | Deferred by batch addon-store-choices: it needs a new capability named in `consent.REPLY_KINDS`. |
| base SPEC-2.2.4 | "Install this extension" (the listing in view) | PARTIAL | Deferred by batch addon-store-choices: the planner is not given the page in view. |
| base SPEC-2.2.5 | "Check whether it is enabled" | PARTIAL | No standalone "is it enabled" question. |
| base SPEC-2.2.6 | "Open the extension settings" | MISSING | Deferred by batch addon-store-choices: it needs a new capability named in `consent.REPLY_KINDS`. |
| base SPEC-2.3.3 | Punctuation commands ("new paragraph", "comma", "period", "bullet point") with configurable interpretation; §8 verbatim dictation with configurable punctuation | PARTIAL (narrowed) | "bullet point" is built. Not built: the `dictation_punctuation` setting (spoken or literal).<br>`tests/test_listen_dictation_controls.py::PunctuationTests::test_bullet_point` |
| base SPEC-2.4.7 | Validate required fields and field formats (step 7; §8 "read back / validate") | PARTIAL (narrowed) | Phone, date and number values are checked before submit is asked. Not built: a blank required field still arms submit.<br>`tests/test_form_review.py::ValidationTests::test_a_malformed_phone_or_date_is_said_before_submit` |
| base SPEC-4.3.1 | Detect microphone and speaker devices; report missing devices or permissions plainly | PARTIAL (narrowed) | `./voice-os check` lists the speakers and says when there is none. Not built: saying it when the window starts (`panel.py`).<br>`tests/test_cli_check.py::CheckTests::test_no_speaker_is_said`<br>`tests/test_cli_check.py::SpeakerTests::test_nothing_listed_is_no_speaker` |
| base SPEC-6.1 | All desktop actions are small, testable capabilities | PARTIAL | Sixty acting paths outside the runtime are held by a test table, not by registered capabilities. |
| base SPEC-6.12 | `speak_text`: playback completes or reports failure | PARTIAL (narrowed) | `speak()` reports whether the reply played and logs a failure. Not built: showing the failure in the window (`panel.py`).<br>`tests/test_speech_health.py::SpeakTests::test_both_engines_failing_returns_false_and_logs_could_not_speak` |
| base SPEC-7.5 | No credentials stored in automation scripts | IMPLEMENTED_UNTESTED | No test scans the shipped tree for credentials; the gate's secrets check scans every added line of a commit. |
| detailed-a DEV-013 | Requirement-to-code-to-test traceability map for substantial features | PARTIAL (narrowed) | The tables are the map, and a test in the suite checks that every test they cite exists. Not built: a check that the cited code places (file and line) still exist; they were read at 19b68814.<br>`tests/test_traceability_refs.py::CitedTestsTests::test_every_test_cited_by_a_verified_row_exists` |
| next-steps E-3 | Links chosen by meaning with evidence (label, URL/domain, context); duplicates, modals, iframes, dynamic updates | PARTIAL (narrowed) | The limit is recorded and pinned: the Bridge reads the top frame only. Controls inside an iframe are not supported through the Bridge.<br>`tests/test_release_docs.py::BridgeFrameTests::test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so` |
| p7-p8 NFR-005.1 | No new orchestration layer, background service, process or long-lived thread; no Protocol without two implementations | IMPLEMENTED_UNTESTED | No ratchet counts new threads, services or Protocols. |
| p7-p8 NFR-006.1 | Each confirmed defect closed by Phase 8 has a regression test whose name or docstring carries the finding id | PARTIAL | Most Phase 8 finding ids appear in no test. |
| spec-milestones M2.4 | Action verification | PARTIAL | Part of the registry reports its own success; independent effect checks are not built for every acting capability. |
| spec-milestones D15.7 | Verify results | PARTIAL | Same work as spec-milestones M2.4. |
| spec-milestones S2 | TTS: first audio < 400 ms; CPU while speaking | PARTIAL | Piper's time to first audio and CPU were never measured. |

### 4.9 Superseded or out of scope (19)

A recorded decision or the requirement document itself changed or removed these.

| requirement | what it asked | table status | reason |
|---|---|---|---|
| base REQ-IN-1 | The microphone is the only input once the system runs | SUPERSEDED | SPEC governs since 2026-10-28 ("Adopt the kit as the governing spec"): keyboard, mouse and the window stay as fallbacks. |
| base REQ-IN-3 | A wake phrase marks a command: "computer", "hey os", "okay os" | SUPERSEDED | The name is "Layla" (decision 2026-11-10); the old wake words still wake; in hands-free a whole fixed tier 0-1 command needs no name (2026-11-14). |
| base REQ-W-4 | "new line" by itself presses Enter | SUPERSEDED | Dictation never presses Enter (decision 2026-10-30); "new line" pastes a line break. |
| base REQ-EXT-0 | After "download extension <name>" the system finishes the job by itself (three clicks, then finish) | SUPERSEDED | An add-on is installed only after the tier-3 "approve submit", in a throwaway profile (decisions 2026-10-28 and 2026-11-11). |
| base REQ-EXT-8 | "make it all set" spoken later finishes an install still waiting | SUPERSEDED | Same decisions as base REQ-EXT-0: "make it all set" only reminds. |
| base REQ-OOS-2 | The only actions are writing, moving across fields/sheets, installing the named extension | SUPERSEDED | SPEC and the later briefs widened the scope (decisions 2026-10-28, 2026-10-30, 2026-11-08). |
| base SPEC-1.14 | Example step 4 "open the configured browser": install into the person's own browser | SUPERSEDED | Installs go to a throwaway profile, never the daily Firefox profile (decision 2026-10-28). |
| base SPEC-4.1.2 | The wake phrase is configurable | SUPERSEDED | The owner fixed the name "Layla" (decision 2026-11-10); there is no wake setting. |
| detailed-a S1-OOS | Replacing the kernel, claims of consciousness, physical robots (robotics only as a separately approved program) | OUT_OF_SCOPE | The requirements document itself puts it out of scope (§1). |
| detailed-b PH-6 | §18 Phase 6 (P3, separate approval): adapters for requirements management, CAD/CAE/CAM, robotics simulation, embedded and control tools, and digital twins; an a | OUT_OF_SCOPE | The document gates it ("P3; separate approval"); no approval is recorded. |
| detailed-b ROB-1 | §19 robotics engineering extension (optional, separately gated), including treating people equally and never targeting or harming them | OUT_OF_SCOPE | Optional and separately gated (§19); no approval is recorded. |
| next-steps S0-PROC | §0 items 1-6 and 10, §14 "report to the user" table and five statements, §15 execution order: inspect repo, baseline table, small tested increments with docs, l | OUT_OF_SCOPE | Instructions to the engineering session, not requirements on the product. |
| next-steps NG-01 | §1 non-goals: replacing the kernel, controlling every app perfectly, unrestricted self-modifying automation, bypassing CAPTCHA/website security, unauthorized sc | OUT_OF_SCOPE | Non-goals of the release (§1 of the document). |
| next-steps MIC-07 | Similar phrases without "AIOS" cause no action in wake-word mode | SUPERSEDED | Replaced by the owner's "safe direct" choice of 2026-11-14: a whole fixed tier 0-1 command acts without the name. |
| p7-p8 P8-OOS | Out of scope for Phase 8: screenshot/visual understanding, visual grounding, cross-session preferences, coding-agent orchestration beyond read-only jobs, cross- | OUT_OF_SCOPE | `docs/PHASE8_REQUIREMENTS.md` §11 lists it outside Phase 8. |
| p7-p8 P8-TRACE-OOS | Audit findings §10 placed outside the six requirements: `preferences-session-only`, `claude-hardening-options`, `no-login-check-or-done-notice` (Future 11 and 1 | OUT_OF_SCOPE | `docs/PHASE8_REQUIREMENTS.md` §10 places these findings outside the six requirements. |
| p7-p8 P8-AUTH | Phase 8 is requirements and design only; implementation not authorized until Ahmad approves the milestone (AIOS_REQUIREMENTS §5 heading; PHASE8_REQUIREMENTS sta | SUPERSEDED | The owner approved Phase 8 implementation on 2026-11-08 (`docs/DECISIONS.md`, "Phase 8 approved; Phases 8 to 12 to run without questions"). |
| spec-milestones R2b | Install the extension into the user's daily profile | SUPERSEDED | Same decision as base SPEC-1.14: the daily profile is refused. |
| spec-milestones S4 | Accessibility: the install prompt's buttons findable by role/name | SUPERSEDED | The spike was a no-go; the absolute-click fallback was approved with the M0.5 stack (`docs/DECISIONS.md`). |

## 5. Not in this candidate yet

The candidate is `520d5234`. Nothing of the batches below is in it. 3 of them were merged into the integration branch `integrate/finish-2026-11-22` after it; the others are planned, in progress on their own branches, or set aside. Their rows are in sections 4.2 to 4.4.

| batch | branch | rows of the six tables | state (2026-11-27 16:16 MST) |
|---|---|---:|---|
| W2-0a review-fixes-security | `fix/phase9-security` | 3 | fix, 12 commits on its branch |
| W2-0b review-fixes-reliability | `fix/phase9-reliability` | 2 | merged into the integration branch after this SHA, at `66cb05fa` (2026-11-27 10:09 MST) |
| W2-A confirm-forgets | `authz/confirm-forgets` | 6 | fix, 7 commits on its branch |
| W2-C bridge-challenge | `feat/bridge-challenge` | 2 | merged into the integration branch after this SHA, at `b1741c3b` (2026-11-27 11:08 MST) |
| W2-F budget-and-guards | `feat/budget-and-test-guards` | 8 | merged into the integration branch after this SHA, at `080bf045` (2026-11-27 11:25 MST) |
| W2-B private-fields | `authz/private-fields` | 4 | implement, 0 commits on its branch |
| W2-D stop-anywhere | (no branch yet; planned `feat/stop-anywhere`) | 3 | implement, no branch yet |
| W2-G task-history | `feat/task-history-controls` | 4 | fix, 2 commits on its branch |
| W2-E heard-right | (no branch yet; planned `feat/heard-right`) | 4 | deferred on 2026-11-27: its confidence floor would ship at 0 (off) until the owner calibrates it at the microphone (CHECKPOINT.md) |
| W5-S untrusted-steps | `authz/untrusted-steps` | – | implement, 0 commits on its branch |
| W5-A first-run | `fix/first-run` | – | implement, 4 commits on its branch |
| W5-B mic-lost | `fix/mic-lost` | – | review, 6 commits on its branch |
| W5-E docs-first-run | `docs/first-run` | – | review, 5 commits on its branch |
| W3-A1 step-outcomes | (none yet) | 8 | planned, not started |
| W3-A2 action-contracts | (none yet) | 14 | planned, not started |
| W3-B plan-recovery | (none yet) | 17 | planned, not started |
| W3-C targets-and-windows | (none yet) | 10 | planned, not started |
| W4-A web-research | (none yet) | 9 | planned, not started |
| W4-B dev-workflows | (none yet) | 9 | planned, not started |
| W4-C voice-ux | (none yet) | 9 | planned, not started |
| W4-D stop-while-working | (none yet) | 6 | planned, not started |
| W4-E documents-and-resume | (none yet) | 7 | planned, not started |
| W4-F orb-and-hints | (none yet) | 4 | planned, not started |
| W4-G measurements | (none yet) | 12 | planned, not started |
| W4-H route-by | (none yet) | 0 | planned, not started |

W2-0a and W2-0b also fix findings of the two independent reviews of 2026-11-25 that are not requirement rows; [SECURITY_REVIEW.md](SECURITY_REVIEW.md) lists those.
The wave-5 batches fix findings of the independent panel of 2026-11-27 (`panel/<lens>/result.json` of the mission folder), not requirement rows, so no row is counted for them; [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §3.4 and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) give the findings.

## 6. How this document is made

It is generated, not written by hand. From the main checkout:

```
/home/ahmad/Desktop/OS/.venv/bin/python \
  state/verification/mission-2026-11-25/release-docs/closure_matrix.py --sha <full SHA> \
  --date "$(date +%F)" --stages <saved round_state.py output> --stages-time "<when it was taken>"
```

This edition: `--sha 520d5234fb4cbdc499c1f60d6b68af4d57154c07`, `--stages release-docs/round-state-R1.txt` (the output of `round_state.py`, taken 2026-11-27 16:16 MST).

Inputs, all under `state/verification/mission-2026-11-25/`:

- `plan/rows.json`: the 918 rows of the eight tables (table, id, status, requirement), parsed on 2026-11-25. The script checks nothing in it against the tables except the cited tests of section 3.
- `plan/WAVES.md`: the batch or wave of each open row. In the wave-2 sections only the bold item headers count.
- `release-docs/closure_overrides.json`: 104 hand-written entries: what a merged batch closed or narrowed (with its tests), a disposition where the plan gives none, and the one-line notes and reasons.
- the worktree: every cited test is looked up by syntax tree, every merge commit with `git cat-file` and `git merge-base --is-ancestor`; the live-check steps come from section 4 of FINAL_REQUIREMENTS_TRACEABILITY.md.

To refresh: edit the overrides (and `WAVES.md` when the plan changes), run the script with the new SHA. It stops with exit code 1 when a cited test or commit does not exist or an override names no row.

Known weak points: the requirement tables themselves are not updated (the rows closed here still read PARTIAL or IMPLEMENTED_UNTESTED there, and `@@FINAL:requirements-closed@@` in FINAL_REQUIREMENTS_TRACEABILITY.md §5 is not filled); "closed" rests on the batch's record and on the test existing, not on a second reading of each assertion; requirement texts are shortened to one line.
