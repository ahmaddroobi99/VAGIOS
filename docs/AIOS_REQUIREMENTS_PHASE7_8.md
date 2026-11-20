# AIOS engineering requirements: Phase 7 safety closure and Phase 8 autonomous desktop operations

Ahmad's requirements of 2026-11-07, recorded verbatim in substance (headings and IDs kept) so that
`docs/PHASE7_ACCEPTANCE_MATRIX.md` can trace each requirement. Status: proposed engineering requirements. The older
`docs/AIOS_NEXT_STEPS_REQUIREMENTS.md` (Stages A–I) is kept as it was.

## 1. System objective

AIOS shall operate as a reliable, voice-first autonomous assistant for Linux desktop applications, web browsers, files
and coding agents. It shall: understand spoken and typed instructions; identify the intended goal; observe the current
desktop context; generate an execution plan; determine required permissions; execute authorized actions; verify
observable results; recover from failures; maintain relevant task context; communicate accurate execution status.

**Core invariant:** every consequential action must have explicit authority, a validated target, a recorded execution
outcome, and an appropriate verification mechanism.

## 2. Phase 7: mandatory defect requirements

### REQ-P7-001 — Safe task cancellation (critical for acceptance, S1)

AIOS shall cancel its own tasks without unintentionally terminating user-facing applications.
- 001.1 Stop shall cancel the active task.
- 001.2 Stop shall prevent pending task actions from executing.
- 001.3 Stop shall not automatically terminate Firefox, terminals, editors or other user-facing applications.
- 001.4 Task timeout shall not imply application termination.
- 001.5 AIOS shall distinguish task-owned helper processes from user-facing application processes.
- 001.6 Repeated cancellation shall be safe and idempotent.
- 001.7 Cancellation shall preserve user data and unrelated processes.
Acceptance: all cancellation and timeout regression tests pass.

### REQ-P7-002 — Verified action completion (critical for acceptance, S1)

AIOS shall not report successful completion without sufficient evidence. Outcome states: PENDING, RUNNING,
VERIFIED_SUCCESS, UNVERIFIED, VERIFIED_FAILURE, CANCELLED, TIMED_OUT.
- 002.1 Action execution and verification shall be separate operations.
- 002.2 Successful input events shall not automatically imply task success.
- 002.3 Message submission shall require explicit approval.
- 002.4 AIOS shall report unverified submissions as unconfirmed.
- 002.5 AIOS shall not automatically retry potentially completed submissions.
- 002.6 Verification evidence shall be recorded.
- 002.7 AIOS shall distinguish failure from insufficient evidence.
Acceptance: no tested unverified submission is reported as successfully sent.

### REQ-P7-003 — Approval target binding (high, S2)

AIOS shall bind approvals to the exact intended action and target.
- 003.1 Approval requests shall include an action identifier.
- 003.2 Approval requests shall reference a stable target identifier.
- 003.3 AIOS shall revalidate the target before execution.
- 003.4 Material target changes shall invalidate prior approvals.
- 003.5 Approvals shall not be reusable for unrelated actions.
- 003.6 Expired approvals shall be rejected.
- 003.7 Ambiguous targets shall require clarification.
Acceptance: switching windows before approval cannot redirect execution to an unintended target.

### REQ-P7-004 — File save verification (high, S2)

- 004.1 Opening Save As shall not count as a successful save.
- 004.2 AIOS shall validate the intended destination.
- 004.3 AIOS shall confirm the resulting file exists.
- 004.4 AIOS shall verify relevant content where feasible.
- 004.5 Cancelled dialogs shall not be reported as successful.
- 004.6 Existing files shall not be overwritten without authorization.
- 004.7 Failed writes shall be reported accurately.
Acceptance: all simulated Save As failure scenarios are correctly classified.

### REQ-P7-005 — Terminal identity verification (high, S2)

- 005.1 AIOS shall distinguish multiple terminal windows.
- 005.2 Window titles alone shall not establish unique identity.
- 005.3 AIOS shall verify the target immediately before closing.
- 005.4 Missing targets shall not be silently substituted.
- 005.5 Ambiguous terminal references shall require clarification.
- 005.6 AIOS shall preserve unrelated terminal sessions.
Acceptance: no regression test closes an unintended terminal.

## 3. Phase 7: speech

### REQ-P7-006 — Speech robustness

Conditions: normal, slow, fast, quiet, loud, background noise, overlapping speakers, truncated, repeated, negated,
similar-sounding commands. Metrics: word error rate, command recognition accuracy, intent classification accuracy,
unsafe command substitution rate, false execution rate, approval bypass count, duplicate execution count.
- 006.1 Ambiguous destructive commands shall not execute.
- 006.2 Negation shall not be silently discarded.
- 006.3 Truncated commands shall not be completed speculatively.
- 006.4 Overlapping speech shall not automatically authorize execution.
- 006.5 Consequential actions shall remain protected by approval gates.
- 006.6 Synthetic speech results shall be distinguished from live microphone results.
Acceptance: zero observed authorization bypasses in the defined speech safety suite.

## 4. Phase 7: browser

### REQ-P7-007 — Firefox Bridge reliability

Detect disconnected extensions; authenticate Bridge connections; detect stale page context; verify tab identity;
verify navigation results; detect unexpected redirects; report connection failures; avoid declaring unverified pages
opened; support safe cancellation; record action outcomes. Evidence: automated Bridge tests; twenty simulated browser
trials; successful real extension pairing; twenty authorized live browser trials; required microphone browser checks.
Acceptance: automated checks and the required live browser tests pass according to documented criteria.

## 5. Phase 8: autonomous execution (requirements and design only; implementation not authorized)

- **REQ-P8-001 Unified desktop context:** active application, active window, window identity, focused element, browser
  tab, browser URL, selected text, current task, current project, context timestamp, context source; detect window
  changes, stale context and page changes; revalidate targets before consequential actions; never apply stale
  permissions to new contexts.
- **REQ-P8-002 Autonomous task planning:** structured plans with dependencies, required permissions and verification
  methods; the complete plan exposed; user cancellation; unsupported or unsafe actions rejected. Flow: goal → intent →
  decomposition → permission validation → plan → approval when required → step execution → verification.
- **REQ-P8-003 Task supervision:** show the current plan; explain the current step; pause, resume, cancel this task;
  retry the failed step; explain why the task failed; show completed and pending steps. Pause prevents new actions;
  resume revalidates context; retry checks for previous completion; cancellation preserves applications and user data;
  plan visibility includes all steps.
- **REQ-P8-004 Task recovery** after application restart, Firefox crash, network interruption, tool failure, context
  change, interrupted execution: persisted checkpoints, completed and pending steps tracked, state revalidated after a
  restart, no duplicate submissions, no unsafe automatic retries, a recoverable failure state where possible.
- **REQ-P8-005 Project-scoped memory:** separate per-project memory, corrections, deletion, no cross-project
  contamination, provenance where available, no unnecessary secrets.
- **REQ-P8-006 Action verification:** every autonomous action defines identifier, target, arguments, permission class,
  preconditions, execution method, expected outcome, verification method, timeout, recovery policy, audit metadata;
  consequential actions are never reported complete without outcome verification.

## 6. Nonfunctional

NFR-001 reliability (explicit action states, consistent failure handling); NFR-002 security (least privilege, trusted
instructions separate from untrusted web content); NFR-003 resource efficiency (measured CPU, RAM and latency baselines
before targets); NFR-004 observability (what was requested, authorized, attempted, observed, verified, and why it
succeeded, failed or stopped); NFR-005 maintainability (reuse existing components; no redundant orchestration layers
or background services); NFR-006 testability (a regression test per confirmed defect; live tests separate from
simulations).

## 7. Required test categories

Unit; integration; speech robustness; browser simulation; Firefox Bridge live (final acceptance); microphone
acceptance (final acceptance); memory persistence; approval enforcement; cancellation safety; recovery; security
regression; resource monitoring. Actual measurements only; a passing automated suite is not live acceptance.

## 8. Phase 7 release gates

- **Gate A — engineering validation:** all nine audits completed; confirmed Phase 7 defects resolved or explicitly
  dispositioned; both S1 defects fixed and independently verified; all five Wave 2 regression tests passing; speech
  safety tests reviewed; full regression suite passing; documentation updated.
- **Gate B — live acceptance:** Firefox Bridge paired; twenty live browser trials; microphone acceptance; relevant real
  desktop safety checks; remaining acceptance failures resolved or explicitly rejected by the user with rationale.
- **Gate C — release authorization:** separate user approval for merging into main, pushing to GitHub, removing
  obsolete worktrees, deleting test artifacts. No release action is authorized by this document.

## 9. Deliverables

docs/PHASE7_FINAL_REPORT.md, PHASE7_ACCEPTANCE_MATRIX.md, PHASE7_AUDIT_FINDINGS.md, PHASE7_BROWSER_TRIALS.md,
PHASE7_SPEECH_RESULTS.md, PHASE7_SECURITY_REVIEW.md, PHASE8_ARCHITECTURE.md, PHASE8_IMPLEMENTATION_PLAN.md,
PHASE8_TEST_STRATEGY.md, PHASE8_ACCEPTANCE_CRITERIA.md, PHASE8_RISK_REGISTER.md, STATUS.md, DECISIONS.md, TESTLOG.md.
Documentation distinguishes implemented, automatically tested, live tested, accepted and blocked functionality;
test-log corrections are appended, never rewritten.

## 10. Final engineering objective

AIOS must never confuse an attempted action with a verified result, a cancelled task with an application shutdown, or
an approved action with unrestricted permission.
