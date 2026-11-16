# Decisions: Phase C1 action registry design (branch docs/c1-action-registry, 2026-11-15)

Per-batch entry file (instead of editing docs/DECISIONS.md). Documentation only; nothing in `src/` or `tests/`.

## 2026-11-15 — Stage 0 and Stage 1 of Ahmad's continuation directive; stopped at the design gate

- **Ahmad's directive (2026-11-15):** verify the baseline (Stage 0), design the C1 action registry with its
  inventory, permission matrix, missing-contract report, migration strategy, acceptance criteria and diagrams
  (Stage 1), then "Stop at the Phase C1 design approval gate". Not authorised: implementing C1, merging, changing
  Voice OS settings, privileged changes, deleting workspaces, destructive live tests.
- **What was done:** Stage 0 at `8fbc3bb` (the test log of this batch: 2744 passed, 0 failed); the inventory of the
  146 registered capabilities and of 60 acting paths outside the runtime, built by introspection plus three
  code-reading passes (`docs/gios/phase-c/C1_ACTION_INVENTORY.md`); the design
  (`docs/gios/phase-c/C1_ACTION_REGISTRY.md`).
- **Design choices made here, all for Ahmad to approve (§9 of the design):** the registry is the existing
  `contracts.Capability` plus owner entries for the paths outside the runtime (the 10 asking actions in `policy.py`,
  all 60 paths in a test-held table), not a new engine; a field enters `src/` only with a runtime reader (ADR-0001),
  so `category`, `rollback` and `reversible` wait for his answer on their reader (Q2) and no per-action version is
  added now (Q4); no `max_tier` field: the 17 rising capabilities get tests that pin the tiers they reach; decisions
  are not derived anew: a conformance test checks the contracts against the rules (`policy.gate`, `Runtime.spec_for`,
  `handsfree.direct`, the owner tiers), and each difference is a named, tested exception, so C1 changes no decision,
  approval sentence or wake-word rule. C1's effect kinds and owner table need an amendment to RFC-01 (Q5).
- **Found and reported, not fixed (§5.3 of the design):** cloud sends at tier 0–1 without a question (I-1, some by
  phrases that act without the name), the person's words to the configured chain (I-2), tier mismatches between
  clicks and keys and in the writer and schedules (I-3), `propose_fix` sending the last test run's project (I-4),
  task commands acting during dictation without the name (I-5), reads that act (I-6), a privacy flag (I-7),
  irreversible forgets of kept memory at tier 0 without a question (I-8), planned steps that an actor branch can take
  outside the gate (I-9), and 11 smaller items. Each fix is a behaviour change and needs Ahmad's word (Q6).
- **Independent fact-check (2026-11-16):** about 100 claims checked against the code at `8fbc3bb`, every number
  recomputed. It found 11 errors and 15 weaknesses, among them that the first draft's "derived rule equals today's"
  did not hold (a `discard_change`, `press_keys` and `recall_context` counterexample each), the RFC-01 Q1
  misattribution, the missing `Runtime.spec_for` reader, 32 (not 30) paths without an audit row, and the missing
  findings I-8 and I-9. All were corrected in the design; the derivation became a conformance check.
- **Not done (needs approval or Ahmad):** C1 implementation; any fix of §5.3; the README correction (Stage 5); live
  acceptance (D-8); earlyoom (D-7, sudo); removing worktrees; merging this PR.

## 2026-11-16 — Ahmad's decisions on the design (§9); the RFC-01 amendment; a third review before merge

- **Ahmad's message (2026-11-16), "Voice OS — Stage 1 Approval and C1 Execution Directive":** the design approved on
  a condition, a third independent review of the changes since the second review before merge; answers to Q1–Q7;
  all nine inconsistencies to be fixed in separately reviewed PRs, I-1, I-4, I-5, I-9 and I-3 first and before C1.1;
  "Do not introduce a replacement policy engine during C1"; the immediate next move: the third review, his
  decisions recorded in §9, then back to the merge gate, with no C1 implementation and no change to the running
  Voice OS.
- **Recorded in the design:** §9 rewritten as his decisions, in his words, with what each changes; the status line.
  Q2: `Runtime._log` writes the contract keys, plus `step_tier`, since the record's `tier` is the task's, which can
  be above the tier the step was gated with (`runtime.py:563`, `587`, `864`). Q4: `CONTRACT_SCHEMA`; the earlier
  C1.5 (a per-action `revision`) is dropped, and C1.5 is now the gate's contract check, as in his summary of the
  steps (C1.1–C1.4 keep this design's boundaries, as he asked). Q5: `effects` and `reversible` required, with no
  default, and his seven effect classes mapped (the table after §3.2). Q6: the order and his requirement for each
  fix; C1.1 after the five. Q7: the owner-table lookup fails closed in every mode (C1.3), a behaviour change for
  unknown names only (`tests/test_c0_ratchets.py:512`).
- **Choices made here, for Ahmad to see at the merge gate:** irreversibility is the required `reversible` field, not
  a thirteenth effect kind (an action can mix effects that can and cannot be undone, and a kind would repeat the
  field); "local computation" is the empty effect set, which every contract must state, not a kind; the hand-written
  records of the paths outside the runtime gain the contract keys with D1's one audit interface, not in C1, and the 32
  paths that write no record get none in C1; an unknown owner question in ordinary mode is refused with the runtime's
  existing "I cannot do that." (no new wording); counts in the design are at `8fbc3bb`, and a fix merged first changes
  the counts a C1 step starts from.
- **RFC-01 amendment (Q5), written as RFC-01 §11 with a header line:** `EffectKind` gains `memory` (taking over
  `stores`), `settings`, `schedule` and `network`, declared and not guarded, so RFC-01 Q4 is unaffected; the seven
  classes mapped; `OWNER_TIERS` becomes C1's owner table with `("actor", "rewrite_draft"): 2` added (its name came
  with F1, 2850cd6, after the RFC) and `("field", "dictate_text"): 1` kept for A7; C1.3 brings A2's refusal of an
  unlisted pair forward; `authz.py` is C1's leaf module. It merges with the design on his word.
- **Not done (needs Ahmad):** merging this PR; the fix PRs, each starting with the old behaviour, the proposed
  behaviour and the regression tests written down; C1.1; the README correction; live acceptance (D-8); earlyoom (D-7,
  sudo); removing worktrees.
