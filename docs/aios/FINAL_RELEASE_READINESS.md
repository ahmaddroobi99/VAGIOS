# Final release readiness

**Canonical for the release.** Whether Voice OS can be released, on what evidence, and what is missing. It sums up
the other final documents; each figure links to the record it comes from. Earlier verdicts are history:
[RC1_REPORT.md](RC1_REPORT.md) ("not ready to release", RC1 on `feat/aios-general-os`),
[GATE2_FINAL_VERIFICATION.md](GATE2_FINAL_VERIFICATION.md) ("certified (engineering); human acceptance pending") and
`docs/verification/2026-11-21/FINAL_INTEGRATION_CERTIFICATION.md` ("NOT CERTIFIED", `19b68814`; on the local branch
`verify/post-consolidation`). Rolling back follows the method of [RC1_ROLLBACK.md](RC1_ROLLBACK.md): the release
lands as one merge commit, reverted with `git revert -m 1`. That document's statement that no store schema changed was
for RC1 against `4cb28e9`; at `19b68814` the schemas are task store 4, context store 2 and effect events
`aios.effect-event/2`, and opening a store with a newer schema migrates it one way (`docs/SYSTEM_DESIGN_CURRENT.md`
§13), so back up `state/tasks.sqlite3` and `state/context.sqlite3` before the first start of a new build. Schema
changes between `19b68814` and the release: @@FINAL:schema-change-since-19b68814 (none, or which store)@@.

## 1. Recommendation

**@@FINAL:recommendation — exactly one of: READY FOR RELEASE / READY FOR MANUAL ACCEPTANCE / NOT READY — BLOCKERS REMAIN@@**

Release commit: @@FINAL:release-commit@@. Decided on: @@FINAL:decision-date@@.

The label is chosen by this rule; each condition names its evidence.

| Label | Every one of these must hold | Evidence to cite |
|---|---|---|
| **READY FOR RELEASE** | (1) the whole suite at the release commit has 0 failed, 0 errors; (2) the gate passes on the release commit, or its only failures are exceptions Ahmad accepted in writing; (3) every mandatory row of FINAL_ACCEPTANCE_MATRIX.md has Ahmad's own pass, or is accepted by him in writing as a known limitation; (4) Stop-to-last-effect measured live under 500 ms; (5) no open Critical or High finding in FINAL_SECURITY_REVIEW.md; (6) the effect-guard mode at the release is the one Ahmad chose | FINAL_TEST_REPORT.md §2–3; FINAL_ACCEPTANCE_MATRIX.md results; FINAL_SECURITY_REVIEW.md §1, §5; Ahmad's written acceptances |
| **READY FOR MANUAL ACCEPTANCE** | (1) and (2) above; (5) above for findings in code; the effect-guard change either merged with its own review satisfied or kept out of the release; the acceptance procedure refreshed for the release build; but the live sitting not yet run or not complete | FINAL_TEST_REPORT.md; FINAL_SECURITY_REVIEW.md; the GATE-3 decision |
| **NOT READY — BLOCKERS REMAIN** | any of: a failing test or an unaccepted gate failure at the release commit; an open Critical or High code finding; a mandatory live row that failed; the guard merged in a state its review said NO-GO to | the failing record |

What today's evidence supports (`19b68814`, before the effect-guard merge and the final run): (1) holds (3,571
passed, 0 failed); (5) holds for findings in code (none Critical or High), while the process finding S1 (no live
safety evidence) is High until the sitting; (2) holds only with Ahmad's exception for the two history-only gate
failures (R5); (3) and (4) do not hold (0 live checks run). So at
`19b68814` the strongest label the evidence could support is READY FOR MANUAL ACCEPTANCE, conditional on Ahmad
accepting the gate exception; the final label depends on the release commit's own run and on the guard decision.

## 2. Evidence at a glance

| Area | At `19b68814` | At the release | Record |
|---|---|---|---|
| Whole suite | 3,571 passed, 0 failed, 0 errors, 0 skipped; 9,761 subtests | @@FINAL:whole-suite-result@@ | FINAL_TEST_REPORT.md §2 |
| Development gate | `--committed` over the consolidation: 11 pass, `secrets` and `commits` fail on imported history | @@FINAL:gate-result@@ | FINAL_TEST_REPORT.md §3 |
| Capability contracts | 160 VERIFIED (catalog and contracts checks) | @@FINAL:capability-catalog-diff@@ | FINAL_CAPABILITY_INVENTORY.md |
| Capability behaviour | 131 PARTIAL (fakes only), 29 BLOCKED (Bridge), 0 live | @@FINAL:capability-behaviour (after the sitting)@@ | FINAL_CAPABILITY_INVENTORY.md |
| Live acceptance | 0 run by a person; 36 MANUAL-PENDING (28 + 8 RC1 rows); 6 BLOCKED; 1 host query | @@FINAL:acceptance-results@@ | FINAL_ACCEPTANCE_MATRIX.md |
| Stop latency, live | never measured (target < 500 ms) | @@FINAL:stop-latency@@ | FINAL_ACCEPTANCE_MATRIX.md E1 |
| Security | GATE-2: three independent PASS; GATE-3 (#69): CONDITIONAL GO isolated, NO-GO to merge as it stands; no Critical/High code finding open | @@FINAL:security-verdict@@ | FINAL_SECURITY_REVIEW.md |
| Effect guard | `MODE = "off"` | @@FINAL:effect-guard-mode@@ | FINAL_SECURITY_REVIEW.md §1 |
| Idle stability | 2 h observed: no restart, no growth, 0.45 % CPU, no error | @@FINAL:stability (rerun or carried)@@ | `STABILITY_REPORT.md` |
| Architecture | 185 modules; 0 eager import cycles; 4 lazy-closed cycles; WS10 package move deferred | @@FINAL:arch-inventory-check (scripts/arch_inventory.py --check on the release)@@ | FINAL_ARCHITECTURE.md |

## 3. Blockers and conditions, by owner

| # | What | Blocks which label | Owner | Where |
|---|---|---|---|---|
| B1 | The live sitting: safety (E1–E6) with Stop latency measured, and the microphone sitting (A7–A13) | READY FOR RELEASE | Ahmad | FINAL_ACCEPTANCE_MATRIX.md; REMAINING_OWNER_ACTIONS.md 1 |
| B2 | Accept or refuse the gate exception for the consolidation's imported history (`secrets`, `commits`) | both READY labels | Ahmad | REMAINING_OWNER_ACTIONS.md 4 |
| B3 | The effect-guard decision: keep #69 open, merge with `MODE = "off"`, or merge as it stands (not recommended) | READY FOR RELEASE (and MANUAL ACCEPTANCE if merged as it stands) | Ahmad, then the GATE-3 agent | `GATE3_REVIEW.md` §6; REMAINING_OWNER_ACTIONS.md 3 |
| B4 | The final whole suite and gate on the release commit | both READY labels | coordinating session | @@FINAL:whole-suite-record@@ |
| B5 | The Bridge pairing, or written acceptance of D1–D5 as a known limitation | READY FOR RELEASE | Ahmad | REMAINING_OWNER_ACTIONS.md 2 |

## 4. Known limitations to ship with (if accepted)

From FINAL_SECURITY_REVIEW.md §5 and FINAL_ARCHITECTURE.md:

- X11 only; Wayland is not supported.
- A spoken Stop is not heard while a step runs; the button, Escape and typed Stop work.
- The local model does not fit in free memory beside the browser on this 7.4 GiB machine; the cloud chain answers.
- The effect guard is @@FINAL:effect-guard-mode@@; with it off, the declared effects are not enforced at each
  primitive.
- Some capabilities verify delivery or their own reply rather than the effect (FINAL_CAPABILITY_INVENTORY.md:
  9 delivery, 67 self-reported).
- Theater output is fiction and Studio diagrams are inferred from source; neither is evidence of runtime behaviour.
- No uniform retention for `audit.jsonl`, Studio and Theater stores.
- The package layout stays flat; the WS10 move is deferred (FINAL_ARCHITECTURE.md §14).
