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

## 2026-11-16 — Ahmad's decisions on the design (§9); the RFC-01 amendment; the third review

- **Ahmad's message (2026-11-16), "Voice OS — Stage 1 Approval and C1 Execution Directive":**
  - The design is approved on one condition: a third independent review of the changes since the second review,
    before merge.
  - He answered Q1–Q7.
  - All nine inconsistencies are to be fixed in separately reviewed PRs. I-1, I-4, I-5, I-9 and I-3 come first, before
    C1.1.
  - "Do not introduce a replacement policy engine during C1."
  - Immediate next move: the third review, then his decisions recorded in §9, then back to the merge gate. No C1
    implementation and no change to the running Voice OS.
- **Recorded in the design.** §9 now holds his decisions in his words, what each changes, and the readings I made in
  applying them, marked for him to confirm. The status line is updated. Per question:
  - Q2: `Runtime._log` writes the contract keys into each record of a registered capability's step, plus `step_tier`
    (the tier `tier_for` computed for the step, `runtime.py:557`). The record's `tier` is the task's, which can be
    above it (`runtime.py:563`, `864`).
  - Q4: `CONTRACT_SCHEMA` 1/2/3 with C1.1, C1.2 and C1.4. The earlier C1.5 (a per-action `revision`) is dropped, and
    C1.5 is now the gate's contract check, as in his summary. C1.1–C1.4 keep this design's boundaries, as he asked.
  - Q5: `effects` and `reversible` are required with no default, and his seven classes are mapped.
  - Q6: his order and his requirement for each fix, with his P0/P1.
  - Q7: the owner-table lookup fails closed in every mode (C1.3). It is a behaviour change only for an unknown name
    in ordinary mode; the restricted modes keep their sentences.
- **RFC-01 amendment (Q5), RFC-01 §11 plus a header line:**
  - `EffectKind` gains `memory` (taking over `stores`) and `network` in `src/`. `settings` and `schedule` are kinds of
    C1's test-held table until something in `src/` produces them (ADR-0001).
  - `cloud_send` and `network` are defined by what leaves the machine. The guard keeps its primitives, so RFC-01 Q4 is
    unaffected.
  - The seven classes are mapped.
  - `OWNER_TIERS` becomes C1's owner table. `("actor", "rewrite_draft"): 2` is added; its name came with F1,
    `2850cd6`, after the RFC. `("field", "dictate_text"): 1` is kept for A7.
  - C1.3 brings A2's refusal of an unlisted pair forward.
  - `authz.py` is created by C1. A1 adds `Verdict` and `verdict_for`, and the request types land with A2.
- **Third independent review (2026-11-16)**, by a fresh agent, of `d3fbc8e`. It covered:
  - the second review's 11 points;
  - the whole diff since `f7c8a31`;
  - fidelity to Ahmad's words;
  - I-1 to I-9 against the code;
  - a spot-check of the numbers.

  It ran import-only probes under guards that block processes, sockets, threads and writes outside its scratch
  folder: 0 guard hits.
  - Verdict: close, not yet ready. All 11 earlier points are resolved. Every headline number reproduces. I-1 to I-9
    are confirmed, and I-4's A/B outcome stays inference.
  - It found 4 errors:
    - "every record `Runtime._log` writes" cannot carry the keys: some records have no step or an unknown capability;
    - the I-1 options counted the name as authorisation;
    - `cloud_send` and `network` did not cover the Claude API, the coding agents, `pip list --outdated` or `git fetch`;
    - I-5 was said to change the direct phrases.
  - It found 11 weaknesses:
    - unproduced enum members (ADR-0001);
    - the build-time net: about 26 paths add no ratchet site, so RFC-01's T5 is brought forward;
    - the actor questions' tiers unpinned;
    - `copy_selection` belongs to no finding;
    - the restricted-mode cells of the unknown name;
    - `CONTRACT_SCHEMA` and C1.4;
    - stale headings;
    - the gate's "no pytest" default and "audit metadata";
    - RFC-01 §11's effect on A1;
    - the context store also writes notes back after each step;
    - the no-audit-row count's rule.
  - It flagged the readings to mark for Ahmad: Q5's empty set and `reversible`, Q7's meaning of "unknown action", and
    I-9's scope.
  - All are corrected in the next commit.
  - The no-audit-row count is now 36 under a stated rule: no `audit.jsonl` row for the effect of the path's class.
    The first count, 32, had applied it unevenly.
  - Its evidence for I-9 is added: `runtime.py:268-270`, and `ptt.py:1382-1384` for "run command" steps.
  - The same reviewer re-checked those corrections (`eab54c3`). Every item was resolved, and it found six small new
    errors:
    - the count of trail events: every question asked writes one, `approvals.py:126`;
    - the column's name;
    - A3, not A2, first calls the request types;
    - `Owner` should hold only the three owners that ask;
    - T5 catches only modules that press keys, click, type or start a process;
    - §6 and RFC-01 §11 lagged behind §3.3.

    All six are fixed in the next commit, which was not checked again.
- **Choices made here, for Ahmad to see at the merge gate:**
  - irreversibility is the required `reversible` field, not a kind, and "local computation" is the stated empty set;
  - the hand-written records of the paths outside the runtime gain the contract keys with D1, not in C1;
  - an unknown owner question in ordinary mode is refused with the runtime's existing "I cannot do that." (no new
    wording);
  - counts are at `8fbc3bb`, and a fix merged first changes the counts a C1 step starts from.
- **Not done (needs Ahmad):**
  - merging this PR;
  - the fix PRs, each starting with the old behaviour, the proposed behaviour and the regression tests written down;
  - C1.1;
  - the README correction;
  - live acceptance (D-8);
  - earlyoom (D-7, sudo);
  - removing worktrees.
