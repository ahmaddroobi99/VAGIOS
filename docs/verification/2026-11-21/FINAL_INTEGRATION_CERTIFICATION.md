# Final integration certification — Voice OS `main` `19b68814`

**Recommendation: NOT CERTIFIED.** The code on `main` passes its whole automated suite, and the running Voice OS was
stable for two hours. But the release's mandatory live acceptance (microphone, speakers, real desktop, real browser,
Stop latency) has not been run. And the development gate fails two checks over the consolidation range, on imported
history. Section 7 says what would change the label.

## 1. Release identity

| Item | Value |
|---|---|
| Commit | `19b68814d24edac8aec262791e62325cae504620`, `main` = `origin/main` (GitHub `ahmaddroobi99/voice-os`) |
| Code version | identical to the consolidation merge `11dd422c` (2026-11-20 21:54 MST); the two later commits are docs only |
| Date of this check | 2026-11-20 23:34 – 2026-11-21 01:38 MST |
| Repository state | root checkout on `main`, clean; GitHub shows #33–#42, #66, #68 merged; #69 open |
| Running build | Voice OS pid 243318 since 2026-11-20 21:55:29, loading the root checkout's `src/` (no file changed since its start); guard `MODE = "off"` |
| Records | `BASELINE_VERIFICATION.md`, `AUTOMATED_VERIFICATION.md`, `LIVE_ACCEPTANCE_MATRIX.md`, `GATE3_REVIEW.md`, `STABILITY_REPORT.md`, `WORKTREE_CLEANUP_PLAN.md` (this folder); `docs/log.d/2026-11-21-post-consolidation.*` |

## 2. Test evidence

| Kind | Result | Record |
|---|---|---|
| Whole suite at `19b68814` | 3,571 passed, 0 failed, 0 errors, 0 skipped; 9,761 subtests | AUTOMATED_VERIFICATION.md |
| Development gate, `--committed`, `4336587c..19b68814` | **FAIL**: `commits` and `secrets` on imported historical commits; 11 checks pass (targeted 1,873 passed) | AUTOMATED_VERIFICATION.md |
| End-to-end scenarios on fakes | 16 passed (ten acceptance scenarios) | AUTOMATED_VERIFICATION.md, by area |
| Live acceptance | 0 run by a person; 1 host-query fact (three capture devices); 31 MANUAL-PENDING; 6 BLOCKED | LIVE_ACCEPTANCE_MATRIX.md |
| Stability | Idle PASS: the running Voice OS, observed read-only for 2 h 0 min 6 s (240 samples), did not restart, did not grow after the test load, used 0.45 % CPU and logged no error; no action was taken, so no latency or Stop figure. Observe mode, compared in isolation: no measurable suite cost | STABILITY_REPORT.md |
| GATE-3 (#69) review | CONDITIONAL GO for isolated use; NO-GO to merge as it stands or to run live | GATE3_REVIEW.md |
| Main + #69 (uncommitted merge), whole suite and gate | 3,578 passed, 0 failed, 0 skipped; gate fails `append_only` only (#69 edits two on-main log files) | GATE3_REVIEW.md |

## 3. Capability status

VERIFIED: everything the claim covers is checkable without a device and was checked here. PARTIAL: automated on
fakes, live acceptance pending. PENDING: the live property has no evidence yet. BLOCKED: a precondition is missing.
FAILED: a check ran and failed.

| Capability | Status | Basis |
|---|---|---|
| Capability registry, contracts, code-computed risk tiers | VERIFIED | gate `catalog`, `contracts`; capability-registry area 124 passed |
| Approval binding (single-use, bound to action, target and values) | PARTIAL | consent-and-approval area 517 passed; HW-4.4, HW-4.5, HW-5.1–5.3 pending |
| Tier-3 confirmation for submit, send, publish, delete | PARTIAL | `test_form_submit`, `test_send_verification`, Scenario05; HW-4.5 pending |
| Cloud disclosure and consent | PARTIAL | consent suites; no live provider call checked |
| Stop and cancellation | PARTIAL | stop-and-cancellation area 139 passed, Scenario07–08; Stop-to-last-effect never measured live (target < 500 ms) |
| Rollback and undo (files, settings, patches) | PARTIAL | recovery-and-rollback area 211 passed, Scenario06; HW-2.6, HW-2.8 pending |
| Persistent memory | PARTIAL | memory-and-persistence area 172 passed, Scenario04; HW-2.7 pending |
| Task orchestration, recovery after interruption | PARTIAL | `test_orchestrator`, `test_reliability`, Scenario09; HW-4.10 pending |
| Audit and effect records | PARTIAL | `test_effect_events`, `test_audit_log`; known open: F1 (a no-change proofread leaves `requested` with no decision) |
| Deterministic commands, wake word, push-to-talk | PARTIAL | speech category 248 passed; A2–A5 pending |
| Dictation | PARTIAL | `test_dictation`, `test_typing_gateway`; MIC-05, MIC-08, MIC-11 pending |
| Desktop and window control (X11) | PARTIAL | desktop/target suites; C1–C5 pending |
| Microphone recognition | PENDING | devices present (host query); no recognition checked |
| Spoken responses (speaker) | PENDING | voice selection tested; no audio heard |
| Firefox Bridge | BLOCKED | not enabled in the live settings, not paired (HW-1.1) |
| Browser navigation and page reading | BLOCKED | browser area 298 passed on fakes; live checks wait for the Bridge |
| Microphone disconnect/reconnect | BLOCKED | needs a removable microphone; no procedure existed |
| Local model inference | BLOCKED | `./voice-os check`: not enough free memory for `qwen3:4b`; cloud chain answers |
| GATE-3 effect guard (observe or enforce) | PENDING | off on `main`; #69 under review (GATE3_REVIEW.md) |
| Development gate over the consolidation range | FAILED | `commits`, `secrets` on imported history (an exception for Ahmad to accept) |

## 4. Safety certification (demonstrated behaviour)

"Demonstrated" means by an automated test against fakes unless the row says otherwise; nothing below was shown on the
live desktop.

| Safety property | Demonstrated | Not demonstrated |
|---|---|---|
| Consent | cloud sends need configured or explicit consent; untrusted page and file text cannot raise permissions (`test_cloud_consent`, `test_injection`, Scenario10) | a real provider's request; the person's consent dialogs |
| Approval | approvals are single-use and bound to action, target and values; a changed target invalidates them (`test_target_binding`, `test_task_approvals`, Scenario05) | a human approving and rejecting in the window |
| Stop | Stop ends the step, kills tracked helpers, revokes grants, releases held keys (`test_cancel_safety`, `test_step_tokens`, Scenario07) | measured Stop-to-last-effect latency; the spoken Stop while the panel is busy |
| Cancellation | a cancelled approval or task does not continue (Scenario08) | live HW-4.3, HW-3.3 |
| Rollback | journaled moves and settings changes undo (Scenario06, `test_fileops`, `test_ossettings`) | real files and settings (HW-2.6, HW-2.8) |
| Memory | scoped storage, expiry, durable forget; honest recall when an older row is the only readable one (`test_remember`, `test_contextstore`) | across a real restart (HW-2.7) |
| Browser | navigation proof, page verification, Bridge protocol and hostile snapshots (browser area) | anything in the real Firefox |
| Microphone | push-to-talk and hands-free grammar on fakes; three capture devices present | that Voice OS hears the person correctly |
| Observe mode | not on `main`; on main + #69 the suite result is 3,578 passed, 0 failed and observe mode was shown non-executing by review | live behaviour, by decision |

## 5. Outstanding risks

| # | Severity | Risk | Evidence | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | High | No live acceptance of microphone, speakers, desktop actions, browser or Stop | LIVE_ACCEPTANCE_MATRIX.md: 31 pending, 6 blocked | one sitting with `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` and `scripts/acceptance_guide.py` | Ahmad |
| R2 | Medium | Stop-to-last-effect latency never measured live (AGENTS.md target < 500 ms) | no record | measure during HW-4.1/4.2 | Ahmad, then an agent to analyse |
| R3 | Medium | The running instance carries VS Code's AppArmor label (it was started from an agent session), so the browser's player controls are refused | `/proc/243318/attr/apparmor/current` | quit it and start Layla from the menu before the sitting | Ahmad |
| R4 | Medium | Merging #69 as it stands would break the append-only rule and, with observe on, push approval history off disk and add waits on Stop's path | GATE3_REVIEW.md findings 1–3 | option A or B in GATE3_REVIEW.md §6 | GATE-3 step 2, Ahmad's decision |
| R5 | Medium | The gate fails `commits` and `secrets` over the consolidation range | AUTOMATED_VERIFICATION.md | accept as a one-time exception; no history rewrite | Ahmad |
| R6 | Low | Memory is tight: 7.4 GiB RAM; during the test runs available memory fell to 325 MiB and swap in use went from 3.4 to 8.3 GiB; 160 MiB of Voice OS's memory stayed in swap all window | STABILITY_REPORT.md | run long test jobs when Voice OS is not in use; close idle language servers | Ahmad |
| R7 | Low | Open e2e findings: F1 (a no-change proofread leaves `requested` without a decision), F2 (read-back clipboard operations outside the gateway) | `docs/log.d/2026-11-20-aios-e2e-scenarios.*` | small fix batch | next batch |
| R8 | Low | `docs/STATUS.md` last updated 2026-11-09; 30 batch status files not folded in | BASELINE_VERIFICATION.md | integrator collect and rewrite | integrator (needs Ahmad's word to merge) |
| R9 | Low | The seven new archive tags exist only in this local clone | WORKTREE_CLEANUP_PLAN.md | push them | Ahmad's word, then an agent |
| R10 | Low | 133 worktrees hold about 17 GiB; mistakes are easy among them | WORKTREE_CLEANUP_PLAN.md | the plan's steps 2–3 | Ahmad's word |
| R11 | Info | The acceptance procedures are dated (written against `b6d6c64`; HW-5 "blocked" note stale; "AIOS" wake word) | BASELINE_VERIFICATION.md | refresh after the sitting | docs batch |

## 6. What was not done, on purpose

No merge, push, restart, interruption of the running Voice OS, activation of GATE-3, worktree or branch removal,
settings change, package install or history rewrite. The only writes outside this branch are seven local archive
tags and the evidence files under `state/verification/post-consolidation/`.

## 7. What would change the label

- **CONDITIONALLY CERTIFIED** if Ahmad accepts in writing, as known limitations: R5 (the gate exception), and the
  live checks still pending after a sitting (for example the Bridge, if it stays unpaired). He must also run at
  least the safety sitting (HW-4.1–4.4) and the microphone steps MIC-06 to MIC-12 with his own answers in
  `scripts/acceptance_guide.py`.
- **CERTIFIED** only when every mandatory live check in `LIVE_ACCEPTANCE_MATRIX.md` has Ahmad's own pass, Stop
  latency is measured under the target, and R4–R5 are settled.
