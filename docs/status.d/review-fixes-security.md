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
  - [ ] SEC-2 (P2) a bare publisher name picks nothing after a tie; decline words drop the offer
  - [ ] R12 (P3) a tie's offer does not outlive Stop
  - [ ] SEC-5 (P3) listing name and publisher cleaned like the summary
  - [ ] SEC-3 (P2) the guard switch does not fail open silently; `voice-os check` and the start log say the mode
  - [ ] SEC-4 (P3) the rollback comment in `authgate.py` names the real switch
  - [ ] R7 (P3) a later pipeline step's effect-log writes are not made under `Pipelines._lock`
  - [ ] Guard readiness for enforce: (a) `live()` and expiry, (b) the real installer's effect kinds, (c) S7
  - [ ] R13 (P3) `media.read_tool` and `run_tool` share one helper
- MANUAL-PENDING: 1 (the store's `promoted` value read from the live store; steps in the test log).
- Blockers: none. Not pushed, not merged.
- Next: the unchecked items, in that order (notes: `state/verification/mission-2026-11-25/review-fixes-security/`).
