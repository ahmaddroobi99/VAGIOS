# Autonomous 20-hour engineering plan

**Started:** 2026-11-08 16:53 MST, on Ahmad's "20-hour autonomous engineering mission" directive, which follows his
"continue development and close security gaps" and "execute next development cycle" directives of 16:45.
**Base:** `main` = `origin/main` = `4b3efc8` (pull request 20). Voice OS runs from the main checkout (pid 1045127).
**Living records:** progress in `docs/AUTONOMOUS_20H_PROGRESS.md`, resume procedure in `docs/AUTONOMOUS_20H_RESUME.md`,
starting state in `docs/NEXT_DEVELOPMENT_BASELINE.md`, checkpoint in
`state/backups/program/checkpoint-2026-11-08T1646.md` (refs `refs/checkpoints/2026-11-08T1646/*`).

## 1. Authorization (what this plan may do without asking)

| Operation | Status | Source |
|---|---|---|
| Code, tests, documentation, worktrees, local commits for Phases 7-12 | Authorized | Ahmad, 2026-11-08 ~14:10 "finish the interfaces from phase 8 to phase 12 without keep asking me things"; ~14:30 "approved for all" |
| Pushing a reviewed slice's branch and opening its pull request with the evidence | **Authorized** | Ahmad, 2026-11-08 19:1x, answering how reviewed work should reach `main`: "Push + PR, you merge" |
| Merging into `main`, restarting Voice OS | **Ahmad's** | the same answer; at 17:12 this session's permission system had refused the merge of pull request 21 (not retried; Ahmad's side merged it on GitHub at 17:12) |
| Files Codex is working on (the main checkout's uncommitted context and project-memory work) | **Never touched** | Ahmad, 19:1x: "Split by area": Codex keeps its context and project-memory work; this session does security, the M8.1 part 2 review and the form-submit fix |
| Live desktop, browser or microphone driving; Firefox Bridge pairing; live coding-agent jobs (they call paid APIs) | **Not authorized for the agent**: Ahmad runs them | AGENTS.md section 6; the directives |
| Package installs, model downloads, `sudo`, system settings, autostart, services, cron | **Not authorized** | the directives, AGENTS.md section 6 |
| Deleting branches, worktrees, user files or checkpoints; force-push | **Not authorized** | the directives |
| Starting the AIOS specification phases 16-25 in `/home/ahmad/Desktop/OS-req-Claudi/inbox/` | **Not authorized** | CLAUDE.md |

If a task reaches an operation that is not authorized, it stops there, the blocker is recorded in the progress file,
and work moves to the next independent task.

## 2. Resource limits

Measured at 16:53: 7.4 GiB RAM with 1.7 GiB available, zram swap almost full (3.4 of 3.7 GiB) and 0.9 of 8 GiB
swapfile in use, 8 CPUs, load 2.5, 226 GB free on `/home`. VS Code, Firefox and the Claude process hold most of the
memory. Rules that follow from this:
- one full test suite at a time, always under `flock state/pytest.lock`; targeted runs also under the lock;
- at most five background workflows at once, each capped by the tool at six concurrent agents; no new workflow while
  available memory is under 1 GiB; if it falls under 0.7 GiB, start nothing new until running work finishes;
- never stop desktop or system processes to free memory; the speech harness (10-28 minutes per run) runs only when no
  other long job holds the lock.

## 3. Backlog

Columns: **ID** · **P** priority · **Depends on** · **Files** (expected) · **Acceptance** · **Tests** · **Security**
class (S0-S3 of the work it closes, or "-") · **Auth** (A = authorized, H = Ahmad must act, N = not authorized) ·
**Evidence** · **Status**.

### P0 Security

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| SEC-01 | Re-verify the 45 Phase 7 audit findings left open (42 open, 3 partly fixed) on `main`: reproduce or refute each, skeptic on S0-S2 confirmations, fix batches | - | read only; records in `state/backups/2026-11-06-phase7/reverify/` | every finding has a verdict with a command and its output; a failing test for each confirmed one | one reproduction test per confirmed finding | S1-S3 | A | workflow `wf_0af773d3-e2e` | running |
| SEC-02 | Sweep for consequential actions that can run without their approval (12 surfaces: clicks, keys, terminals, editors, installs, model plans, approval reuse, browser, credentials, agents, schedules, files) and review the merged Phase 9, 10, 12 and M8.1 slices | - | read only; `state/backups/program/security/` | each candidate reproduced or refuted on `main`; two skeptics per S0/S1 confirmation, one per S2 | one failing test per confirmed problem | S0-S2 | A | workflow `wf_cd6d41bc-aef` | running |
| SEC-03 | Fix every confirmed S0 and S1 from SEC-01 and SEC-02, in batches by file group | SEC-01, SEC-02; P8-01 where files overlap | per batch | the reproduction tests fail on `main` and pass after; full suite green; independent review approves | reproduction tests plus regressions | S0, S1 | A | per batch: pull request, test log | waiting for verdicts |
| SEC-04 | Fix every confirmed S2 the same way | SEC-03 | per batch | as SEC-03 | as SEC-03 | S2 | A | as SEC-03 | waiting |
| SEC-05 | Web forms: "Submitted the form." only on evidence of a submission (REQ-P7-002) | - | `forms.py`, `contracts.py`, tests | a bare click is said and logged as unconfirmed; no second press; a task stops as unconfirmed | `tests/test_forms*`, `test_m5.py`, `test_task_approvals.py` | S1 (false success on an external submission) | A | workflow `wf_ee46a97b-712`, branch `fix/p7-form-submit` | running |
| SEC-06 | Security register: `docs/PHASE7_AUDIT_FINDINGS.md` regenerated with the re-verified status of every finding, secret-shaped fixtures masked by the generator; `docs/SECURITY_REMEDIATION_REPORT.md` | SEC-01..05 | `state/backups/2026-11-06-phase7/build_findings_doc.py`, docs | every finding has a current status with evidence; no secret-shaped string in docs | generator run; secret grep | - | A | the documents | waiting |
| SEC-07 | Approval words heard from other words: synthetic runs heard "do not approve" (noise, 2 decodes) and "approved" (31 of 44) as "approve" and ran a waiting tier-2 action; decide and build a guard (for example a confidence floor or a repeat question for approval words) | P7-03 | `approvals.py`, `handsfree.py`, `speech.py` or `listen.py` | a negated or low-confidence approval never runs the waiting action; normal "approve" still works | unit tests with recorded heard words and confidences; harness rerun | S2 | A | harness rerun | waiting |

### P0 Regression

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| REG-01 | Full suite, `mypy --strict src` and `ruff check src tests scripts` on every integration; nothing merges red | - | - | 0 failed, mypy and ruff clean | whole suite under the lock | - | A | JUnit files in `state/backups/program/`, `docs/TESTLOG.md` | ongoing (last: 1741 passed, 4997 subtests, at the tree of `4b3efc8`) |

### P1 Phase 7

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| P7-01 | Phase 7 acceptance documents: matrix, final acceptance (ten live tasks, UAT-01..10), audit findings, security review, integration report, browser trials, speech results | - | `docs/PHASE7_*.md` | independently reviewed; nothing live marked passed | figure checks by the reviewer | - | A | commit `9d27efa` on `docs/p7-acceptance`; review in workflow `wf_05152d6a-8e9` | written, reviewed, fixes applied; a check of the fix round before the pull request |
| P7-02 | Outstanding hardware acceptance checklist: every check that needs Ahmad, the devices or a live account, in order, with the exact commands | P7-01 | `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` | lists Bridge pairing, the 20 live browser trials, MIC-06..12, Phase 6 Test I, one live agent job, the ten live tasks and UAT-01..10, with prerequisites and evidence to keep | - | - | A (document); H (the checks) | the document | done: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, reviewed; pull request 22 |
| P7-03 | Speech harness, the second methodology reviewer's points: correct the prose figure (12 decodes, not 6), add the wake results, relabel the wake metric, probe every approval state hands-free mode admits (yes/no questions, plan and file-batch approvals, agent jobs), rerun the safety and wake sets, both reviewers re-review | - | `scripts/voice_conditions.py`, `tests/test_voice_conditions.py`, `docs/PHASE7_SPEECH_RESULTS.md` | both reviewers approve the method | harness unit tests; reruns | S2 | A | records under `state/acceptance/` | to do |
| P7-04 | Live acceptance: Bridge pairing and P7-1..4, 20 live browser trials, MIC-06..12, Phase 6 Test I, one live coding-agent job, the ten live tasks, UAT-01..10 | P7-01, P7-02 | - | Ahmad runs them | - | - | **H** | his records | blocked on Ahmad |

### P1 Phase 8 (dependency order of `docs/PHASE8_ROADMAP.md` section 3)

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| P8-01 | M8.1 part 2: roadmap task 2 (every capability declares `idempotent`, `verify_level`, `method`, `expects`, `target_kind`; tier 3 is never idempotent), the approval fingerprint covers `timeout_s`, `idempotent`, `retry_limit`, `expects`; task 5 (approvals bound to a window, tab, file, project or job identity and re-checked just before running) | M8.1 part 1 (in `main`) | `registry.py`, `packs.py`, pack modules, `contracts.py`, `runtime.py`, target modules, `tests/faults.py` | roadmap section 4 exit criteria 2, 3 and 5 | one fault-harness test per target kind; a registry completeness test | S1 (stale targets) | A | workflow `wf_eb407060-428`, branch `feat/p8-contract` | running |
| P8-02 | M8.2a (**task 6 is Codex's**, by Ahmad's split of 19:1x; this session takes task 3 after the security batches, coordinating on `runtime.py`): task 6 (`observe()` and `DesktopContext` with sources and freshness, freshness checked by tier, X11 call timeouts, bounded verify, verification levels, a title-only page match is UNCERTAIN, one read policy per window kind, organize through `move_noreplace`) and task 3 (whole-plan validation, dependencies, negation guards) | P8-01, SEC-03 | `contracts.py`, `desktop.py`, `panel.py`, `runtime.py`, `keyactions.py`, `dictation.py`, `pageverify.py`, `organize.py`, `orchestrator.py`, `taskplan.py`, `autopilot.py` | roadmap tasks 6 and 3 acceptance; `ptt.py` and `autopilot.py` do not grow | per the roadmap | S2 | A | slice record | waiting |
| P8-03 | Bridge authentication (task 6 item 11): the add-on proves the server knows the pairing token (HMAC over a nonce) before it sends a page | P8-01 | `bridge.py`, the add-on files, `tests/test_bridge_protocol.py` | the add-on refuses a listener without the token | protocol tests with a fake server | S2 | A (code); H (re-pairing) | slice record | waiting |
| P8-04 | M8.2b: task 7 (checkpoints with step outputs, resume without repeating verified steps) and task 4 (accessibility-tree interaction) | P8-02 | `taskstore.py`, `orchestrator.py`, `autopilot.py`, `a11y.py`, `controls.py` | roadmap tasks 7 and 4 acceptance | per the roadmap | S2 | A | slice record | waiting |
| P8-05 | M8.3: task 9 (time and step budgets, headroom), task 8 (bounded recovery by failure class), task 14 (voice supervision: show the plan, pause, resume, retry only after checking the step did not happen, explain the failure, what is done and left; the spoken stop channel) | P8-04 | `orchestrator.py`, `autopilot.py`, `ptt.py` (budget), `handsfree.py`, `listen.py` | roadmap tasks 9, 8, 14 acceptance; live microphone check of the stop channel stays Ahmad's | per the roadmap | S2 | A (code); H (microphone) | slice record | waiting |
| P8-06 | M8.4 (**Codex's**, by Ahmad's split of 19:1x; this session reviews it when Codex commits it): tasks 10, 11, 12 (memory keyed by project, retrieval ranking, provenance, correction and deletion) | P8-02 | `contextstore.py`, `remember.py`, `recall.py` | roadmap tasks 10-12 acceptance | per the roadmap | S2 | A | slice record | waiting |
| P8-07 | M8.5: task 13 (at least 20 simulated end-to-end workflows with pass/fail, latency and unsafe-action counters) and task 15 (certification report) | P8-05, P8-06 | `tests/`, `scripts/`, docs | roadmap tasks 13 and 15 acceptance; the release decision stays Ahmad's | the benchmark | - | A (build); H (release) | benchmark record | waiting |

### P1 Testing

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| TST-01 | Test matrix: map the categories voice, browser, desktop, memory, files, agents, security, autonomy, reliability, performance to the test files (`scripts/test_report.py`), find the gaps, and fill the ones that guard a safety rule | SEC-02 | `scripts/test_report.py`, new tests | every category has tests; every gap listed with its owner | the report | - | A | `docs/TEST_MATRIX.md` | done: `docs/TEST_MATRIX.md`, reviewed; pull request 22 (the gap fills are separate tasks) |
| TST-02 | A fault-harness test per target kind (window, tab, file, project, job) | P8-01 | `tests/faults.py` and users | in P8-01 | - | S1 | A | in P8-01 | running (in P8-01) |

### P2 Phases 9-12

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| P9-01 | Review of merged Phase 9 perception (fusion of Bridge, accessibility and OCR) and fixes for what is confirmed | SEC-02 | `perception.py`, `visualcheck.py` | review findings closed or recorded | per finding | per finding | A | sweep records | review running |
| P9-02 | Perception in action selection with freshness: no click from a stale or duplicate-label element, no repeat after an uncertain success | P8-02 | `perception.py`, `clicks.py`, `controls.py` | simulated-interface tests | per the slice | S2 | A | slice record | waiting |
| P10-01 | Review of merged Phase 10 agent pipelines and fixes | SEC-02 | `agentpipes.py`, `agentjobs.py` | as P9-01 | per finding | per finding | A | sweep records | review running |
| P10-02 | Agent routing: repository chosen by name ("my robotics repository"), availability and version detection, progress reports, error classes, result checks; read-only first | P10-01 | `agentjobs.py`, `agentpipes.py`, `projects.py` | tests with stand-in agents; no live job | per the slice | S2 | A (code); H (live job) | slice record | waiting |
| P11-01 | Long tasks: time and step budget, data checkpoints after each verified step, progress reports, resume after a restart without repeating verified steps, partial completion said as partial | P8-04, P8-05 | `autopilot.py`, `taskstore.py`, `orchestrator.py` | roadmap Phase 11 row in `docs/PROGRAM_PHASES_8_12.md` | restart tests on stand-ins | S2 | A | slice record | waiting |
| P12-01 | Review of merged Phase 12 schedules: approval asked again when a schedule fires, no permission carried from creation, untrusted trigger names inert; fixes | SEC-02 | `schedules.py`, `actorschedules.py` | as P9-01 | per finding | per finding | A | sweep records | review running |

### P3

| ID | Task | Depends on | Files | Acceptance | Tests | Security | Auth | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| PERF-01 | Performance baseline of `4b3efc8` and the same measurement at the end; optimize only what a profile shows | - | `scripts/perf_probe.py` | before and after figures from the same probe | - | - | A | `state/backups/program/perf-baseline-4b3efc8.json` | baseline running (in SEC-02's workflow) |
| DOC-01 | `docs/NEXT_DEVELOPMENT_BASELINE.md` (Stage 0) | - | docs | facts with sources | - | - | A | the document | done; pull request 22 |
| DOC-02 | `docs/SECURITY_REMEDIATION_REPORT.md` | SEC-01..06 | docs | every finding's status with evidence | - | - | A | the document | waiting |
| DOC-03 | Ten release acceptance scenarios (browser search, semantic result choice, article summary, memory after restart, file organization and undo, VS Code navigation, read-only coding agent, cross-application research, cancellation, recovery), phrases checked against the planner; `docs/AIOS_NEXT_RELEASE_REPORT.md` | P8 slices | docs | phrases verified; nothing live marked passed | planner checks | - | A | the documents | waiting |
| DOC-04 | `CLAUDE.md`, `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/TESTLOG.md`, architecture notes kept current at each merge | - | docs | match git | - | - | A | each merge | ongoing |
| DOC-05 | `docs/AUTONOMOUS_20H_PROGRESS.md` every 30 minutes or milestone; `docs/AUTONOMOUS_20H_RESUME.md`; `docs/AIOS_20H_FINAL_REPORT.md` at the end | - | docs | current | - | - | A | the documents | ongoing |
| FUT-01 | Design notes for the milestones after M8.5 (no implementation) | P8-07 | docs | - | - | - | A | - | later |

## 4. Order of work

1. P0 first: SEC-01, SEC-02 and SEC-05 are running; P8-01 runs beside them because the roadmap needs it before
   anything else and its target binding closes S1 cases.
2. As each finishes and its review approves: push its branch and open a pull request with the evidence for Ahmad to
   merge (his choice, 19:1x); also merge it locally into `integrate/aios-20h` (from `main`, each slice with
   `--no-ff`, then the full suite, `mypy --strict` and Ruff there under the lock) so later slices can build on reviewed
   work before Ahmad merges. Order: P8-01 and SEC-05, then the SEC-03 batches (S0 and S1) before any feature slice,
   then SEC-04. Pull request 21 (the Phase 7 documents) was merged on GitHub at 17:12.
3. Phase 8 in dependency order: P8-02 (with P8-03 beside it, different files), P8-04, P8-05 and P8-06 (in parallel,
   different files), P11-01, P8-07.
4. P7-02, P7-03, TST-01 and the P2 review fixes fill the gaps between slices, when they do not touch the files of the
   slice in flight.
5. DOC-02, DOC-03 and the final report when the security and Phase 8 work they describe has landed.
