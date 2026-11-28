# Batch review-fixes-security (fix/phase9-security)

- Milestone: the completion run of 2026-11-25, batch W2-0a: the findings of the independent security review of the
  finish run (SEC-1 to SEC-5), R7, R12 and R13 of the architecture and reliability review, and what the effect guard
  needs before `effect_guard enforce` can be offered. The guard ships off; its default is not changed here.
- Base: `integrate/finish-2026-11-22` 6a0f4532. Each item: a failing test first, the change, the focused tests, the
  gate (`scripts/gate.py --targeted`), one commit.
- Checklist (finding → tests, all in `tests/test_addon_store.py` unless named):
  - [x] SEC-1 (P1) a listing is never called official because of its name →
    `OfficialTests::test_a_name_match_alone_is_never_called_official_and_the_most_used_listing_is_not_ruled_out`,
    `::test_the_store_s_own_mark_is_said_in_the_store_s_terms`,
    `::test_the_other_listings_are_said_most_used_first_and_the_rest_counted`,
    `::test_a_listing_matched_by_its_store_address_is_not_said_to_be_named_so`,
    `::test_which_is_the_official_one_names_the_exact_listing_and_its_publisher_and_opens_nothing` (pin changed)
  - [x] SEC-2 (P2) a bare publisher name picks nothing after a tie; decline words drop the offer →
    `TieTests::test_a_decline_drops_the_choice_and_asks_for_no_install`,
    `::test_every_decline_word_drops_the_choice_even_where_a_listing_carries_it`,
    `::test_a_publisher_s_name_alone_picks_nothing_and_by_or_from_does`,
    `::test_words_that_do_not_choose_ask_again_or_drop_the_choice` (pin of the offer's last sentence changed)
  - [x] R12 (P3) a tie's offer does not outlive Stop → `TieTests::test_a_choice_offered_does_not_outlive_stop`
  - [x] SEC-5 (P3) listing name and publisher cleaned like the summary →
    `ListingTextTests::test_a_listing_s_name_and_publisher_are_one_printable_bounded_line`,
    `::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words`
  - [~] SEC-3 (P2) the guard switch does not fail open silently; `voice-os check` says the mode →
    `tests/test_effect_guard.py::GuardSettingTests::test_a_guard_value_it_cannot_read_is_a_settings_problem_that_names_the_line`,
    `::test_the_setting_reads_off_unless_it_says_observe_or_enforce` (pin changed),
    `tests/test_cli_check.py::CheckTests::test_the_guard_s_mode_is_printed`; the window's start-log line is
    deferred (`panel.py`, batch W2-D's file; decisions D5)
  - [x] SEC-4 (P3) the rollback comment in `authgate.py` names the real switch → a comment, no test (decisions D6)
  - [x] R7 (P3) a later pipeline step's effect-log writes are not made under `Pipelines._lock` →
    `tests/test_agentpipes.py::StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts`,
    `::test_a_stop_that_lands_as_a_later_step_s_job_starts_ends_that_job_and_says_the_step_was_cancelled` (decisions D7)
  - [x] Guard readiness (a) `live()` reads a grant past its expiry or its step's time limit as not live →
    `tests/test_effect_guard.py::LiveTests` (2 tests; decisions D8)
  - [x] Guard readiness (b) the real installer's effect kinds → `tests/test_effect_enforce.py::InstallerEffectsTests::test_the_real_installer_uses_only_kinds_install_extension_declares`
    (`INSTALL_EXTENSION.effects` gains clipboard, keys, type; decisions D9)
  - [x] Guard readiness (c) S7: already met at the base: `agents._spawn` is in `PRIMITIVES` (`authgate.py:747`, its
    `require` at `agents.py:70`) and `lifecycle.raise_window` in `INTERNAL` (`authgate.py:788`), both pinned by
    `tests/test_effect_guard.py::InternalEntryTests` and `PrimitiveTests`
  - [x] R13 (P3) `media.read_tool` and `run_tool` share one helper (`media._output`) →
    `tests/test_effect_enforce.py::MediaReadTests::test_a_read_and_a_change_make_their_program_call_through_one_helper`
    (decisions D10)
- Round 1 of the independent review of 696a6d3b (2026-11-27; decisions D11-D17):
  - [x] S2 "cancel the pipeline" as a later step's job starts ends that job and says so →
    `tests/test_agentpipes.py::StopTests::test_cancel_the_pipeline_as_a_later_step_s_job_starts_ends_that_job_and_says_so` (D12)
  - [x] S3, C2 the R7 test reads the board and the last save once the pipeline's thread ended →
    `tests/test_agentpipes.py::StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts`
    (fails with `_marked` answering False; D13)
  - [x] C1 an expiry bounds a block only when its request named a lifetime →
    `tests/test_effect_enforce.py::ExpiryTests::test_a_consented_send_still_asks_the_next_model_after_a_long_timeout`,
    `tests/test_effect_guard.py::LiveTests` (3 tests; D11)
  - [x] S1 a listing's name or publisher holding the answers' own words is not read out →
    `ListingTextTests::test_a_publisher_or_name_holding_the_answer_s_own_words_is_not_read_out`,
    `::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words` (pin changed; D14)
  - [x] C3 a tie for the exact name still says the other listings →
    `OfficialTests::test_a_tie_for_the_exact_name_still_says_the_other_listings` (D15)
  - [x] S4 `media._output`'s callers pinned → `tests/test_effect_guard.py::UnguardedHelperTests`
  - [x] C4 the real-installer test never signals its fake pid → `tests/test_effect_enforce.py::InstallerEffectsTests`
  - [x] S5 D8 corrected for the guard off (D16); C7 the missing gate rows added to the test log
  - [ ] C5 (quitting while a step's job starts; unconfirmed), C6 first half (the installer types the cleaned name;
    needs the live store's names) deferred (D17); C8 not a defect (S4 pins the same helper)
- Round 2, the re-check of a7cadd41 (2026-11-28; decisions D18-D20):
  - [x] R1 the tier-3 install question withholds a name or publisher the answers withhold →
    `ListingTextTests::test_the_install_question_withholds_a_publisher_the_answers_withhold`,
    `::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words` (pin moved; D18)
  - [x] R2 look-alike letters, the other mark's words and a clause of its own are not read out; R4 the ";" / ":" rule
    pinned → `ListingTextTests::test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out` (D19)
  - [x] R3 a cancel whose wait for a starting step runs out says that step may have started, unverified →
    `tests/test_agentpipes.py::StopTests::test_a_cancel_whose_wait_for_a_starting_step_runs_out_says_it_may_have_started_and_is_not_verified` (D20)
  - [x] R5 a cancel whose own save fails leaves no starting step's job running →
    `tests/test_agentpipes.py::StopTests::test_a_cancel_whose_own_save_fails_leaves_no_starting_step_s_job_running` (D20)
  - [x] R6 (info) no change asked
- Round 3, the re-check of 65ae251f (2026-11-28; decisions D21-D23; the coordinator's answer decides N1 and N2):
  - [x] N1 the store's own "By Firefox" listings are named, and a withheld name is said as the person's words matched
    it → `ListingTextTests::test_the_store_s_own_by_firefox_listings_are_named_and_a_withheld_name_is_said_as_it_matched` (D21)
  - [x] N2 every listing read from the store is followed by the store's own count ("no users the store counts" at 0),
    and template words, count words, four-digit figures and an author's bracket, bar, slash, spaced dash or ".Word"
    withhold → `ListingTextTests::test_a_count_or_rating_forged_in_a_publisher_is_withheld_and_the_store_s_count_follows_every_listing`;
    pins moved (D22)
  - [x] N3 the mark's words pinned without a comma or a period →
    `ListingTextTests::test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out` ("bw-team listed as by Firefox")
  - [x] N4 a job handed over while the cancel's save fails is ended by the cancel →
    `tests/test_agentpipes.py::StopTests::test_a_job_handed_over_while_the_cancel_s_save_fails_is_ended_by_the_cancel` (D23)
  - [x] N5 ... and when the guarded cancel refuses →
    `tests/test_agentpipes.py::StopTests::test_a_job_handed_over_while_the_cancel_s_save_fails_is_ended_when_the_guarded_cancel_refuses`;
    the `_cancel` caller pin in `tests/test_effect_guard.py` moved (D23)
  - [ ] For `docs/KNOWN_LIMITS.md` (not this batch's file): a look-alike whose publisher is named like the real one is
    read out as such; the store's count and mark tell them apart, the install's binding to the raw listing protects (D22)
- MANUAL-PENDING: 1 (the store's `promoted` value read from the live store; steps in the test log).
- Blockers: none. Not pushed, not merged.
- Next: none in this batch. The SEC-3 start-log line was handed to W2-D (`panel.py`) by the coordinator (WAVES.md,
  W2-D "SEC-3 remainder"). Notes: `state/verification/mission-2026-11-25/review-fixes-security/`.
