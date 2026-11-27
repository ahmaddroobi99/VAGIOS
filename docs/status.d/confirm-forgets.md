# Batch confirm-forgets (authz/confirm-forgets)

- Milestone: completion run 2026-11-25, batch W2-A (authorisation-visible): I-8 and I-7 of
  `docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3 (Ahmad's Q6: "fix all nine"), p7-p8 REQ-P8-005.2 and REQ-P8-005.8.
  Base `integrate/finish-2026-11-22` 6a0f4532.
- Checklist (requirement → test):
  - [x] I-8, the five memory forgets ask first (SPEC-2.6.8, SPEC-9.T3, T14.18, M7.4) →
    `tests/test_confirm_forgets.py::ForgetAsksTests` (`test_each_forget_previews_what_goes_and_waits_for_approve`,
    `test_reject_keeps_everything`, `test_the_grant_does_not_survive_a_changed_memory`,
    `test_nothing_to_forget_asks_nothing`, `test_a_private_item_is_named_by_its_label_only`,
    `test_a_forget_without_its_bound_digest_forgets_nothing`,
    `test_read_only_blocks_and_a_dry_run_previews_as_before`, `test_hands_free_still_needs_the_name`).
  - [x] I-8, `discard_change` asks first (same rows) → `tests/test_confirm_forgets.py::DiscardAsksTests`
    (`test_discard_change_names_the_change_and_waits_for_approve`, `test_reject_keeps_the_proposal`,
    `test_another_proposal_is_not_what_approve_discards`, `test_nothing_to_discard_asks_nothing`,
    `test_read_only_blocks_the_discard_and_a_dry_run_previews_it`); `tests/test_patches.py` (decisions D2).
  - [x] I-7, `read_report` private → `tests/test_confirm_forgets.py::PrivacyTests::test_read_report_leaves_a_length_in_the_audit_log` (decisions D3).
  - [x] REQ-P8-005.2, the planner is given each item's age →
    `tests/test_contextstore.py::PlannerNoteTests::test_each_remembered_item_reaches_the_planner_with_its_age` (decisions D4).
  - [x] REQ-P8-005.8, retention from last use; the running task keeps what it read →
    `tests/test_contextstore.py::LastUseTests` (eight tests, fake clock; decisions D5; no schema change). Readers whose
    item depends on their arguments outside this batch's files (`move_files`, `rename_files`, `create_file`,
    `create_folder`) do not renew yet: one `ContextStore.use` line each (D5).
  - [x] Stretch: PR #34's `LockTests` → `tests/test_contextstore.py::LockTests` (three, ported to `_locked`; decisions D6).
- What the person meets: "forget that", "that is wrong", "clear this task context", "forget this project" and
  "forget the context" say what they will forget and wait for "approve" (tier 2; they were tier 0); "discard the
  change" names the proposed change and waits too, and read-only mode now blocks it. Read-only,
  dry-run and hands-free rules are as strict as before.
- MANUAL-PENDING (Ahmad): the five questions heard and answered by voice (numbered steps in the test log).
- Blockers: none. Not pushed, not merged.
- Next: none in this batch; the coordinator merges. MANUAL-PENDING steps wait for Ahmad.
