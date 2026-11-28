# untrusted-steps (W5-S, branch authz/untrusted-steps, base 35652896)

Completion run 2026-11-25, wave 5, security review lens B (2026-11-27): B1, B2 release-blocking, B3 medium.
Decisions: docs/log.d/2026-11-27-untrusted-steps.decisions.md. Test log: docs/log.d/2026-11-27-untrusted-steps.testlog.md.

| Item | Requirement | Test | State |
|---|---|---|---|
| B1 a step written after reading text asks before it runs a command or reaches out | DIRECTIVE_4 Phase 5; AGENTS.md section 4; SEC-002 | tests/test_untrusted_steps.py InjectedStepsAskTests, OwnWordsRunTests; tests/test_ws_recovery.py ReplanBoundTests (pin moved) | done |
| B2 a command that prints project content is project files | USER_GUIDE "With cloud_files no nothing of a project leaves"; AUTONOMY.md cloud_files row | tests/test_untrusted_steps.py ProjectFileOutputTests; tests/test_commands.py PrintsContentTests; tests/test_autopilot_private_text.py test_file_text_printed_by_a_command_needs_cloud_files (pin moved) | done |
| B3 delete-named targets are tier 3 | AGENTS.md section 6 | tests/test_commands.py NamedEffectTests test_a_target_named_for_deleting_is_tier_three, test_approve_does_not_run_a_clean_target_and_approve_submit_does | done |
| Review r1 S4 / C2, C4, C5 pins (a decided own-words search after page text; no way to ask; a replaced plan's approve; the local last-command label) | SEC-002 | tests/test_untrusted_steps.py OwnWordsRunTests test_a_decided_search_whose_words_are_all_the_persons_runs_after_page_text, AskFirstGuardTests, ProjectFileOutputTests test_on_a_local_route_the_last_command_line_of_a_file_is_project_files | done |
| Review r1 S1 / C1: a plain question that prints a project file (cli_answer) is project files | B2; AUTONOMY.md cloud_files row | tests/test_untrusted_steps.py ProjectFileOutputTests test_a_plain_question_that_prints_a_file_sends_none_of_it_with_cloud_files_no, test_a_plain_question_that_prints_a_file_asks_first_with_cloud_files_yes | done |
| Review r1 S2 / C3: a tier-2 project script whose output would go to a cloud model names where first | B2; AUTONOMY.md | tests/test_untrusted_steps.py ProjectFileOutputTests test_a_project_script_names_where_its_output_goes_before_its_own_approve, test_a_rejected_project_script_runs_nothing, test_on_the_local_model_a_project_script_asks_only_its_own_approve | done |
| Review r2 R1: the destination question names every cloud route the text reaches (route lines for check and plan) | B2; AUTONOMY.md | tests/test_untrusted_steps.py ProjectFileOutputTests test_with_a_route_line_for_check_the_question_names_every_cloud_the_file_text_reaches, test_with_a_route_line_for_check_a_project_script_names_every_cloud_before_its_own_approve | done |
| MANUAL-PENDING for Ahmad | live page with an instruction | testlog, numbered steps | written with B1 |

Code: src/voice_os/stepcheck.py (must_ask, ask_first), src/voice_os/autopilot.py (two call sites, no growth),
src/voice_os/taskplan.py (PlanStep.approved); B2: src/voice_os/commands.py (prints_content),
src/voice_os/stepcheck.py (prints_files, round_said), src/voice_os/consent.py (observe's last-command line), docs/AUTONOMY.md.
