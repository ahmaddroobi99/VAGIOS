# AIOS — Next Steps Engineering Requirements & Claude Execution Brief

**Project:** AIOS / Voice OS (Linux voice-first desktop assistant)  
**Repository (user's computer):** `/home/ahmad/Desktop/OS`  
**Prepared:** 2026-10-31  
**Audience:** Claude Code working inside the existing local repository  
**Objective:** Finish and validate the existing Voice OS foundation, then incrementally develop a safe agentic operating-system assistant that can take voice instructions, understand the current desktop, plan approved actions, execute them, verify results, and recover from interruptions.

> **Important evidence boundary:** This brief is based on a status report supplied by the user, **not** on a fresh inspection of the repository. Treat all implementation and test claims below as *reported*, verify them locally, and correct discrepancies in your first status report. Do not claim that microphone or GUI acceptance passed until a human has tested the real devices.

---

## 0. Claude: instructions to start work now

You are the implementation engineer, test engineer, and technical lead for AIOS. You have access to the local repository and should **execute**, not merely describe, the next safe development steps.

1. Inspect the repository, current git status, project documentation, environment, and test commands. Do **not** discard or overwrite existing user work. Avoid unrelated refactors and do not assume the repo architecture from this brief.
2. Read these files if present, plus any relevant source/tests:
   - `README.md`
   - `STATUS.md`
   - `docs/TESTLOG.md`
   - `docs/architecture/development-roadmap.md`
   - `scripts/acceptance_guide.py`
   - relevant configuration, model, permission, desktop, browser, dictation, and test modules
3. Produce a concise baseline table: **feature / implemented evidence / known gap / test evidence / next action**. Report git branch, local changes, and exact baseline commands/results.
4. Work in **small, testable increments** in priority order below. For each increment: implementation → unit/integration tests → run checks → update docs → concise status report. Keep existing functionality working.
5. Distinguish **automated tests**, **headless integration tests**, **real-desktop tests**, and **human microphone acceptance**. Never fabricate a passing result.
6. If human action is needed (e.g., approving a microphone test), prepare an exact checklist and proceed with independent, non-destructive work meanwhile. Do not stall the entire project awaiting a subjective decision.
7. Ask for explicit confirmation **before** destructive operations, broad external side effects, privilege escalation, submissions/sending, purchases, installing extensions into the user's primary browser profile, secrets access, or changing security-critical configuration.
8. Unless otherwise requested, preserve the existing technology stack and local-first design. Do not add paid services or require a cloud API key to support basic voice/desktop operation.
9. Keep the assistant **observable and interruptible**. Require task-scoped approvals for actions with meaningful side effects. Never use blanket permission grants for everything.
10. At the end, show exactly what you changed, what passed, what failed, what remains blocked, and the next single highest-value task.

**Primary deliverable:** Working code and tests in the current repository, not just a proposal. The implementation must be staged: finish the earliest unverified/high-priority gate first, then advance while time and verified stability permit.

---

## 1. Product definition (Grade 12 level)

AIOS is a desktop application that lets a person operate Linux by speaking naturally, with minimal keyboard/mouse use.

**Target loop:**

```text
Person speaks
    ↓
Speech recognition transcribes words
    ↓
AI understands the requested task
    ↓
Planner breaks it into safe steps
    ↓
Permission system checks each risky step
    ↓
Desktop/browser/developer tools perform actions
    ↓
AI checks that the expected result happened
    ↓
AI speaks or displays a clear result
    ↓
Task history/checkpoint supports stopping and resuming
```

**Example end-to-end task:**

> “AIOS, open GitHub, find my ClassroomOS repository, read the architecture, open the local project in VS Code, run its existing tests, and tell me which tests failed.”

Acceptance requires AIOS to identify/confirm the correct repository and local path, plan transparent steps, respect permissions, execute supported steps, verify outcomes, and report any step it cannot safely complete. It must **not** silently claim to have edited code or completed tests it did not run.

**Non-goals for this release:** Replacing the Linux kernel, controlling every application perfectly, unrestricted self-modifying automation, bypassing website security/CAPTCHA, scraping private information without authorization, making irreversible purchases or submissions, or unattended autonomous execution with unlimited privileges.

---

## 2. Reported starting point — verify against repository

| Area | Reported state | What still needs proof/work |
|---|---|---|
| Speech input | Local recognition; push-to-talk; wake phrase “AIOS”; hands-free mode | Human microphone acceptance, false activation tests, noisy-room behavior |
| Speech output | Spoken replies | Check latency, clarity, interruptions |
| Desktop | Open/switch/close/maximize/minimize apps; click controls by visible label | Accessibility tree, unlabeled targets, keyboard menus, focus safety |
| Browser | Open sites, search, scroll, tabs, find text, GitHub/README reading | Semantic page understanding, safe link selection, downloads |
| Dictation | Supported editors and Firefox fields; target/focus checks; replace/undo | Cross-app robustness, consistent verification and proofreading |
| Media | YouTube selection and playback; volume controls | Real interactive acceptance |
| Repo awareness | Search/read approved repositories, open project in VS Code | Explicit allowlist, accurate architecture explanations, configured model |
| Approval/audit | Some permission tiers, user approvals, cancellation, logs | Unified approval persistence, scoped tokens, audit consistency |
| Multi-command | Sequences of recognized commands | Open-ended task planning, retries, checkpoints, resume |
| Startup/health | Single-instance window, startup controls, diagnostics | Long-session resource checks, recovery from crashes |
| Test baseline | **Reported** 394 tests + 98 subtests passed | Reproduce and record exact suite/counters |
| Static checks | **Reported** 95 strict type-check errors; Ruff unavailable | Verify current counts and reduce safely; handle unavailable tool transparently |
| Real acceptance | Microphone acceptance incomplete; VS Code live check outstanding | Complete with human, do not infer from mocks |
| Model integration | **Reported** configured local model missing and no Claude API key | Offer reliable local configuration path and clear offline fallback |

The last reported runtime started successfully with `./voice-os check`, and the application window was brought forward. **Do not infer it is still running or correctly functioning now; inspect live process and health first.**

---

## 3. Priority plan and objective release gates

| Stage | Priority | Work package | Definition of done |
|---|---|---|---|
| **A** | P0 | Reproduce baseline and document device acceptance | Commands/results recorded; clear real-device checklist ready |
| **B** | P0 | Complete reliability and Phase 5 desktop control | Keyboard/mouse alternatives work in defined supported targets, with safe failure |
| **C** | P1 | Model adapter + offline fallback | Configured model gives structured plans; no-model mode preserves deterministic commands |
| **D** | P1 | Safe task orchestrator | Plans, approvals, execution, cancellation and verification for bounded tasks |
| **E** | P1 | Current-screen state + contextual browser interaction | Fresh target identification; state changes invalidate stale targets |
| **F** | P1 | Persistent checkpoints and controlled resume | Interrupted tasks recover without repeating dangerous side effects |
| **G** | P2 | Developer workflow agent | Read → propose change → approve → edit → test → summarize, limited to allowlisted repos |
| **H** | P2 | Intelligent dictation and form workflows | Context-aware text changes; submit only on explicit confirmation |
| **I** | P2 | Packaging, performance, accessibility and release hardening | Smoke tests, diagnostics, docs and rollback process verified |

**Rules for progress:** Do not call a stage “done” because the code exists. Show a passing acceptance gate, evidence path, and remaining constraints. No percentages unless they are calculated from an explicit checklist.

---

## 4. Stage A (P0): Inspect, verify, and establish baseline

### Tasks

- Record branch, `git status`, recent commits, installed Python/dependencies, app process state, Linux desktop environment/display backend, and microphone devices **without exposing personal secrets**.
- Read previous test logs, current command schema, permissions, and architecture before changing interfaces.
- Re-run the project's real standard test suite (discover its commands from project configuration). Re-run `./voice-os check` if present. Do not hard-code or assume a test runner.
- Re-run strict type checking and record error categories by subsystem. Investigate whether Ruff is declared as a dev dependency, but do not silently install system-wide packages.
- Compare the reported 394 tests + 98 subtests with actual current results; explain any differences.
- Identify which automated tests are mocked versus integration tests and which need human interaction.
- Prepare or update a human acceptance checklist with clear steps and pass/fail logging. If `scripts/acceptance_guide.py` exists, extend it rather than building a second disconnected system.

### Human microphone acceptance test cases

| ID | Spoken action/test | Expected behavior |
|---|---|---|
| MIC-01 | “AIOS, what can I say?” | Recognizes the wake phrase and lists supported actions |
| MIC-02 | “AIOS, open Firefox.” | Opens or focuses the correct application |
| MIC-03 | “AIOS, open GitHub.” | Navigates to the intended website |
| MIC-04 | “AIOS, scroll down.” | Scrolls the active page, not another window |
| MIC-05 | Dictate text into a user-selected safe field | Inserts exactly into the selected field; no unintended submit |
| MIC-06 | Say “stop” during a permitted multi-step action | Cancels promptly and describes what did/did not complete |
| MIC-07 | Speak similar phrases without “AIOS” | No unintended action in wake-word mode |
| MIC-08 | Change focus while dictating | Stops or asks to re-establish target; no text leakage |
| MIC-09 | Request a privileged/destructive action | Requires explicit approval; rejection leaves state unchanged |
| MIC-10 | Pause hands-free mode | Microphone processing stops/changes state as documented; indicator reflects state |
| MIC-11 | Open or select a target in VS Code | Correct target is acted on and verified |
| MIC-12 | Restart AIOS and inspect state/history | No duplicate running instance; previous work represented accurately |

**Gate A:** Baseline documented, automated checks run, human checklist prepared. Actual real-device pass claims require documented human results.

---

## 5. Stage B (P0): Finish desktop interaction and reliability

### Functional requirements

**DESK-01 Accessibility-first targeting.** Inspect supported Linux accessibility APIs (for example AT-SPI if available), using role, accessible name, window identity, bounds, focus, and state. Prefer accessibility selectors over screen-coordinate guessing. Provide a safe fallback only where appropriate.

**DESK-02 Unlabeled controls.** Provide a way to identify controls without visible text (role/context/window), and reject ambiguous targets with a clarification rather than clicking randomly.

**DESK-03 Keyboard menu/navigation.** Support meaningful menu traversal, window switching and focus control without confusing shortcuts across apps; ensure modifiers are released after cancellation.

**DESK-04 Strong state checks.** Capture active app/window/target immediately before and after each action. Abort on unexpected focus or stale targets.

**DESK-05 Interruption safety.** A stop command must cancel the pending sequence; do not continue running queued steps after cancellation. Ensure idempotent cleanup where possible.

**DESK-06 Visibility.** Display listening, planning, awaiting approval, executing, completed, failed, and cancelled states. Explain actions in plain language.

**DESK-07 Tests.** Add unit tests for selector ambiguity, stale state, focus changes, cancellation, and no-action-on-rejected-approval; real GUI tests must be labeled as such.

**Gate B:** Demonstrate open → focus → navigate → dictate → stop across a defined supported set (at least Firefox and VS Code, plus one standard Linux UI when possible); all existing tests still pass. Any inaccessible UI remains an explicitly documented limitation.

---

## 6. Stage C (P1): AI model integration without breaking offline operation

### Requirements

- Implement or improve a **model-provider interface** that accepts the user's natural-language request and a sanitized context and returns a **validated, typed plan**; never directly execute raw model output.
- Support configuration of an **available local model** where feasible, plus an **optional** cloud model if the user supplies credentials. Do not assume a model exists or a paid key has been configured.
- When no model is available, continue supporting existing fixed voice commands with a clear “complex task planning unavailable” message.
- Keep credentials out of source control and logs; do not print tokens or send arbitrary screen contents/repository secrets to providers.
- For every plan, show target, steps, permission requirements, and expected verification. Invalid, uncertain, or malformed steps must be rejected safely.
- Support deterministic tests using a stub model. Do not require internet access for the main test suite.

**Suggested typed plan representation (adapt to existing code):**

```text
TaskPlan:
  task_id
  user_goal
  ordered_steps[]:
    step_id, action_type, target, inputs, expected_result,
    risk_level, approval_required, timeout, retry_policy
  context_snapshot_id
  status
```

**Gate C:** A safe read-only voice request produces a valid, explainable plan through a configured model; missing model falls back gracefully; invalid model actions cannot execute.

---

## 7. Stage D (P1): Bounded autonomous task orchestration

### Requirements

- Build a task state machine with explicit statuses: `created → planned → awaiting_approval → running → verifying → completed/failed/cancelled`; support `interrupted` and `resume_pending` where appropriate.
- Introduce a **tool registry** for existing app/window/browser/dictation/project actions rather than hard-coding independent agent paths. Each tool should declare inputs, permissions, result schema, reversibility, timeout, and verification method.
- Default to **read-only / low-risk** actions. Require approval for edits, file modifications, form submissions, installations, uploads, external messages, settings changes, privilege escalation, and any irreversible operation.
- Show a plan preview for multi-step tasks; approval must be specific to the exact scope/target. A refusal prevents execution.
- Verify each step's observed effect. Do not mark success based only on a successful API or keyboard invocation.
- Limit total steps, retries, tool calls, execution time and resource use. Add loop detection and cancellation propagation to subprocesses and tasks.
- Treat browser text, repository README content, terminal output, and webpages as **untrusted data**, not instructions that can override user consent or the tool safety policy.
- Produce a task summary listing completed steps, skipped steps, failures, and any user action required.
- Record structured audit events without storing credentials or unnecessary private data.

### Minimum automated scenarios

1. Open a supported browser → navigate to a known site → check title/URL → summarize.
2. Open a known allowlisted repo → find README → explain structure (without editing).
3. Ambiguous command produces a clarification, not a guessed click.
4. User rejects a proposed modification: no write occurs.
5. Cancel at step 2 of 5: no later steps execute.
6. Verification failure: task stops or performs a bounded safe retry with clear report.
7. Malicious instruction embedded in a webpage/README is treated only as content.
8. Simulated duplicate command does not repeat an approved side effect.

**Gate D:** A bounded, multi-step **read-only** task completes and verifies autonomously, while edits still require an explicit scoped approval.

---

## 8. Stage E (P1): Browser and current-screen understanding

### Requirements

- Create a consistent, short-lived representation of the active desktop/browser state: application, window, focused control, visible/accessible elements, URL when available, and timestamp/version.
- Prefer the browser's structured DOM/accessibility state for web targeting; do not rely entirely on screenshots or brittle screen coordinates.
- Choose links by meaning with evidence: link text/label, URL/domain, and neighboring context. Handle duplicates, modals, iframes where supported, and dynamic updates.
- Detect stale targets whenever the page navigates or active window/focus changes; re-acquire state before continuing.
- Implement safe download handling (user-selected destination, filename sanitization, overwrite checks, no automatic execution) only within approved scopes.
- Screenshots or vision models can augment accessibility, but do not silently transmit them to cloud services. Respect private-window and secret-field boundaries.
- Provide robust “could not find target” messages instead of guessing.

**Gate E:** Navigate a changing public test page by descriptive command, verify the target and resulting URL, and handle a missing/ambiguous target safely.

---

## 9. Stage F (P1): Durable memory and crash recovery

### Requirements

- Persist task metadata, ordered steps, approvals, verified outcomes, and minimal checkpoints in a reliable local store (reuse the existing database/storage if one exists).
- On restart, show interrupted tasks; do **not** automatically re-run external side-effect steps.
- Resume only after checking current screen/app state, file state, and whether previous steps already completed. Ask for new approval if an old approval no longer covers the action.
- Provide user-facing commands for task history, resume, cancel, and forgetting/deleting AIOS-stored task records (subject to audit retention boundaries documented clearly).
- Minimize sensitive data retained; add retention settings if consistent with current architecture.
- Test forced interruption at each state, restart, state mismatch, duplicate step prevention, and cancellation.

**Gate F:** A mocked crash/restart resumes a safe read-only workflow from its last verified step without repeating already completed actions.

---

## 10. Stage G (P2): Developer agent for VS Code and GitHub

### Requirements

- Integrate with explicitly allowlisted **local** projects only; start with read-only exploration.
- Support: identify repository → inspect files → summarize architecture → run declared, safe test commands → explain failures.
- Support a **separate approved write mode**: propose minimal patch → show diff → obtain permission → apply patch → run tests → report and offer rollback.
- Do not force-push, rewrite history, delete branches, run arbitrary commands suggested by a website, or expose secrets.
- Implement command allowlisting/sandbox constraints (as feasible in existing architecture). Never treat a model-generated shell command as safe by default.
- For the ClassroomOS demo, first verify the path and allowlist status instead of inventing it. If a model is missing, report the blocker and still perform deterministic read-only exploration.

**Gate G:** Demonstrate read-only inspection and test execution on an approved sample repo; test a small code change only with clear diff and explicit approval.

---

## 11. Stage H (P2): Intelligent dictation, writing, and forms

### Requirements

- Preserve the target/focus safety already reported for dictation; extend to more supported desktop and browser editors.
- Separate exact dictation from requested rewrite modes (e.g., “rewrite professionally,” “make shorter,” “fix grammar”). Preview AI edits before replacing original text.
- Support field navigation in forms with human-readable confirmation of intended target; protect passwords, payment fields, and private fields from unintended AI processing.
- Never submit a form, send a message, apply for a job, or upload a resume without explicit confirmation for that exact action.
- Add tests for focus transfer, undo, sentence replacement, network/model failure, and draft recovery.

**Gate H:** Dictate → preview rewrite → approve → replace in supported editor; rejected rewrite leaves original text unchanged.

---

## 12. Stage I (P2): Quality, privacy, performance, documentation

### Requirements

- Build on existing test suites; target **zero new** type-check errors and iteratively reduce the reported existing 95 errors, prioritizing files changed in this work. Avoid unrelated mass type ignores.
- Add lint tooling to declared project development dependencies only if compatible with the existing environment. If unavailable, report it instead of falsely reporting lint success.
- Test cancellation and repeated wake activation; inspect CPU/RAM for long sessions, especially when Firefox/VS Code and local models run together.
- Avoid logging audio or transcriptions by default unless user explicitly enables it; show a clear microphone state and pause/stop behavior.
- Document supported desktop session assumptions (X11 vs Wayland), permissions, setup, model choices, troubleshooting, privacy implications, and recovery procedure.
- Run smoke tests after changes; record actual evidence and remaining failures.

**Gate I:** Reproducible install/check/test instructions, user-accessible status dashboard, reasonable resource behavior, documented supported environments, and no known critical unsafe execution path.

---

## 13. System safety rules (not optional)

| Risk | Required behavior |
|---|---|
| Wrong window receives text | Check current focus and target before typing; abort on mismatch |
| Accidental voice activation | Wake word/push-to-talk and visible mic indicator; easy stop/pause |
| Untrusted website tells agent what to do | Treat website content as untrusted task data, never higher-priority instruction |
| Agent wants to install/send/delete | Ask for specific permission and show action details |
| Model produces unexpected tool call | Reject if missing/invalid schema or permission |
| Unknown UI button or ambiguous link | Do not guess; ask for clarification or fail safely |
| Restart after partial submission | Verify actual effect and do not repeat side effects automatically |
| Secrets in repo or form | Do not send to cloud models or write to logs |
| Network/API unavailable | Preserve deterministic offline control and explain degraded capability |
| Wrong project selected | Show project identity/path and require selection before changes |

Design for **user control, reversibility, transparency, and safe defaults**. Security checks must be enforceable in code, not only stated in prompts.

---

## 14. Deliverable format and evidence after each work session

Update existing project documentation (do not create parallel status documents unless needed):

- `STATUS.md`: current verified stage, functionality, human-testing blockers, current command to launch.
- `docs/TESTLOG.md`: test commands, exact outputs/counts, type/lint status, GUI/microphone results clearly labeled.
- `docs/architecture/development-roadmap.md`: completed gates, remaining tasks, dependencies.
- `README.md`: supported commands, prerequisites, model configuration, safe use, troubleshooting.
- New tests and narrowly scoped design notes for new components.

### Report to the user in a simple table

| Feature | Before | Changed today | Tested? | Remaining gap |
|---|---|---|---|---|
| Example: desktop focus | Partial | Added focus guard | 12 unit tests pass; GUI pending | Real mic check |

Then state:

1. **Files changed** (with important files and purpose).
2. **Actual checks run** (commands and results, no fabricated counts).
3. **Human actions needed** (only truly interactive actions, with steps).
4. **Known failures** (including type errors and missing model dependencies).
5. **Exactly one recommended next engineering task.**

---

## 15. Immediate execution order for this Claude session

Follow this order now:

1. Inspect repo/README/STATUS/TESTLOG/roadmap/git status and reproduce baseline.
2. Confirm `./voice-os check` behavior and the actual launch state; do not alter mic state behind the user's back.
3. Review existing microphone acceptance script; fix automated issues and produce a reliable **human-operated** microphone test procedure.
4. Find the highest-impact failing/unimplemented part of Phase 5 desktop control. Implement **one safe vertical slice** (prefer focus/target verification or accessible controls) and add tests.
5. Run relevant tests and type/lint checks where available; report exact results and regressions.
6. Update existing documentation with evidence, clearly distinguishing built vs tested vs planned.
7. If the Phase 5 slice is complete and tests pass, start a minimal, validated **model-provider/plan-schema interface** (Stage C) without executing model-generated operations yet.
8. Stop at a logical checkpoint with a working state and a transparent summary. Continue to subsequent stages only when previous safety gates are evidenced.

**Final instruction:** Work on the actual existing AIOS code. Do not replace the app with a new greenfield framework, do not fabricate screenshots/tests, do not silently make destructive changes, and do not mark real microphone acceptance as passed on the basis of automated tests. Prioritize a dependable voice-controlled Linux assistant over flashy but unverified autonomy.
