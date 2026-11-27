# Batch budget-and-guards (feat/budget-and-test-guards)

- Milestone: the completion run of 2026-11-25, section "W2-F budget-and-guards" of the run's plan
  (`state/verification/mission-2026-11-25/plan/WAVES.md`). Base `integrate/finish-2026-11-22` = 1dccb53b.
- Why: credits are logged but never capped, and nothing stops a test from reaching the network, writing the live
  `state/` folder or depending on the machine's free memory.
- Checklist (requirement or finding → test):
  - [x] Host-memory isolation: already met at the base (`tests/conftest.py::_host_memory_is_roomy`,
    `tests/test_host_isolation.py`, batch test-host-memory); kept as it is.
  - [x] Review finding R2 (architecture and reliability, 2026-11-25): a reply cut short, or a status line that is no
    HTTP, is a model that could not be reached, and the next one is asked
    (`tests/test_routes.py::CutAnswerTests::test_a_cut_reply_is_unreachable_in_the_usage_log_and_the_next_provider_answers`,
    `::test_alone_it_is_a_problem_whose_request_may_have_reached_the_provider`,
    `::test_the_local_model_alone_answers_with_the_problem_and_the_chain_moves_on`; each failed first).
  - [x] next-steps C-6, detailed-b NFR-012 (guard part): no test reaches the network (`tests/conftest.py` audit hook;
    `tests/test_suite_guards.py::NetworkGuardTests::test_a_non_loopback_connect_fails_the_test`,
    `::test_what_is_this_computer_and_what_is_not`, `::test_a_guard_that_is_not_on_refuses_and_records_nothing`,
    `tests/test_suite_guards.py::test_this_session_is_guarded`; each failed first).
  - [x] p7-p8 NFR-006.2: no test module changes the repository's `state/` (`tests/conftest.py`
    `_state_is_left_alone`; `tests/test_suite_guards.py::StateGuardTests::test_a_write_under_state_fails_the_module`,
    `::test_what_counts_as_a_change`, `tests/test_suite_guards.py::test_this_session_watches_the_repository_state`;
    each failed first).
  - [x] detailed-b LLM-004, NFR-012 (cap part), aios-spec AIOS-G3: a per-day spend cap per provider, checked in
    `CloudModel.ready()` (`tests/test_spend_cap.py::CapTests::test_a_reached_cap_is_said_once_and_the_chain_moves_on`,
    `::test_no_cap_line_changes_nothing`, and the rest of that file; failed first). The spoken notice in the actor:
    see the next line.
  - [x] The cap said once by the actor (`ptt.Actor.accept`, coordinator's answer 3):
    `tests/test_spend_cap.py::SpokenTests::test_an_actor_says_the_cap_at_the_start_of_one_reply_and_not_the_next`,
    `::test_an_actor_with_telemetry_off_has_no_cap_to_say` (the first failed first).
  - [x] detailed-b NFR-006: the registered capabilities no test of the T6 suites runs on a fake are listed, and the
    list may only shrink (`tests/gateway_sentinel.py` records names; `tests/conftest.py` `_capability_coverage`
    judges a run of every T6 suite; `tests/test_capability_coverage.py::RecordTests::test_the_sentinel_records_each_capability_it_sees_run`,
    `::RatchetTests::test_a_lost_test_and_a_list_that_did_not_shrink_are_both_said`,
    `::RatchetTests::test_every_name_on_the_list_is_a_registered_capability`; failed first). 116 of 159 on the list.
  - [-] detailed-b LLM-001 (stretch): `route_by cost|latency|fixed`: deferred to a batch of its own (W4-H
    `route-by`), decisions D8 (coordinator's answer 5).
- Also on this branch, not one of the batch's items: `tests/test_ws_models.py::UnreadableAnswerSentTests` holds a
  `cloud_send` grant (the integrator's fix of a failure at the base, made here with the coordinator's written yes; D2
  of the decisions file).
- Blockers: none.
- Next: none in this batch. For the integrator: `docs/AUTONOMY.md` (not in this section's files) needs the
  sentence for config/agent.txt's `spend_cap` setting; the whole-suite run is the first to judge the two guards
  and the capability coverage ratchet.
- Resource use: R2 adds one exception class to three `except` clauses; nothing measurable. The network guard is one
  audit hook that returns at its first test for every event that is no socket event; the inner pytest run of its
  test takes under a second. The state guard lists state/ twice per test module (a worktree's is usually absent).
  The spend cap reads the usage log (at most 512 kB, plus its older file) once a day per capped provider, then a
  stat per `ready()` and only the bytes added since; with no `spend_cap` line it reads nothing.
