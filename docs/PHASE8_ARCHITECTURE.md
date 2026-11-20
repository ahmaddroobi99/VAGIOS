# Phase 8 architecture: decision record

**Status: design only. Phase 8 implementation is not authorized.** Nothing in this file has been built. Work
starts only after Ahmad approves the milestone. `docs/AIOS_REQUIREMENTS_PHASE7_8.md` §5 says: "requirements and
design only; implementation not authorized".

**Written:** 2026-11-08, on branch `docs/phase8-design`.

**Companions:**
- `docs/PHASE8_REQUIREMENTS.md`: testable requirements and the typed action specification.
- `docs/PHASE8_ROADMAP.md`: 15 tasks and the first milestone.
- `docs/AIOS_FUTURE_ROADMAP.md`: the stages after Phase 8.

**Code basis:** main at `a4bf428`. The code was read from a worktree at `c859e5d`, whose tree is identical:
`git diff c859e5d a4bf428` prints nothing.

The three proposals cite `7791bac`. Since then 39 commits have landed (Phase 7 fixes, 39 files, +4,644/−146 lines).
Every line number in this file is from main, so they differ from the proposals' numbers in these files:
`ptt.py`, `autopilot.py`, `orchestrator.py`, `runtime.py`, `approvals.py` and `contextstore.py`.

## 1. Decision

Ahmad decided:

1. **Adopt Architecture A:** extend the existing orchestrator. Each missing piece goes into the module that already
   owns the concept.
2. **Take B's strongest idea.** Every planned step carries an explicit, typed action specification (`ActionSpec`,
   §10). The spec holds:
   - the capability;
   - the validated arguments;
   - the target identity.

   Execution, approval, verification, checkpointing and audit all use the spec, not the natural-language phrase.
   The phrase stays only as display text.

This record also takes four further ideas from B and C (§7):
- child cancel tokens, so Stop never kills an app a step launched;
- an explicit `idempotent` flag on every capability;
- one read model for supervision;
- target binding done by plain functions grouped by target kind, instead of specialist classes.

**Target flow:**

1. The user speaks or types.
2. The command is interpreted and its intent resolved.
3. The existing orchestrator receives it.
4. A structured task plan is made.
5. Each step is checked against the action registry.
6. The safety and approval gate decides.
7. The desktop, browser or file executor acts.
8. The result is verified.
9. The task state is saved.
10. The user hears and sees what happened.

The design aims for:
- deterministic execution, explicit parameters and typed tool interfaces;
- reliable verification, bounded retries and crash recovery;
- observable state and safe cancellation;
- permission boundaries and an audit trail.

## 2. Evidence used

| Input | Path |
|---|---|
| Proposals A, B, C | `state/backups/2026-11-06-phase7/phase8/proposal-{A,B,C}.md` |
| Judges' scores | `state/backups/2026-11-06-phase7/phase8/scores.jsonl` (three judges) |
| Requirements | `docs/AIOS_REQUIREMENTS_PHASE7_8.md` (REQ-P8-001..006, NFR-001..006) |
| Audits | `state/backups/2026-11-06-phase7/audit/{desktop,orchestration,memory,agents,safety,bridge,speech,tests,critic}.json` |
| Measurements | `perf-phase7-final.json`, `docs/PHASE7_FINAL_REPORT.md` §5, `docs/PERFORMANCE_REPORT.md`, `docs/TESTLOG.md` |

The audits mark 72 findings with `where=phase8`:

| Audit | Findings |
|---|---|
| desktop | 22 |
| orchestration | 8 |
| memory | 8 |
| safety | 9 |
| agents | 6 |
| critic | 6 |
| speech | 5 |
| bridge | 4 |
| tests | 4 |

`critic.json` names three root causes behind many of them:
- **C2:** approval binding.
- **C3:** the step contract.
- **C4:** stop semantics.

It also asks for:
- **C10:** a fault-injection harness, before any feature work;
- **C6:** a measured combined memory budget.

`PHASE8_REQUIREMENTS.md` §9 traces each finding to a requirement.

## 3. Confirmed repository facts (main, checked by reading the code)

Everything in this section was read in the code at the cited lines, or measured on main. Nothing here is a
proposal.

### 3.1 What already holds and is reused as it is

| # | Fact | Where |
|---|---|---|
| F1 | Every step of a task is checked before the first one runs. More than 10 steps, or any step repeated more than 3 times, is refused. | `orchestrator.py:33-35, 59-66, 83-103` |
| F2 | A step is marked `running` in the task store before it runs. An UNKNOWN step stops the task and is never repeated. | `orchestrator.py:136-150` |
| F3 | Pause holds the task before its next step, without failing it. `Hooks.paused` and `Hooks.marked` exist (Phase 7 fixes `1271c18`, `5f88ab4`). | `orchestrator.py:39-56, 127-134` |
| F4 | An approval is bound to the capability, a digest of the arguments and the tier. It is used once, and refused if any of them changed. The tier is computed again when "approve" is heard. | `approvals.py:49-51, 153-170`; `runtime.py:239-285` |
| F5 | The 15 s approval window starts again once the reply that asked has been spoken (Phase 7 fix `0c7dd69`). | `approvals.py:129-142`; `runtime.py:41` |
| F6 | Stop (`Actor.halt`) does all of these: drops the pending step, the plan and every waiting approval; cancels the token; ends agent jobs. | `ptt.py:1046-1079` |
| F7 | A step's outcome is read from the audit records it wrote, and the worst record wins. A step that wrote no records is UNKNOWN. | `contracts.py:91-123` |
| F8 | Page checks weigh address, title and content into SUCCESS, FAILURE or UNCERTAIN, with the evidence. | `pageverify.py:25-29, 179-233` |
| F9 | A plan is data. `PlanStep` has needs, expectation, tier, approval phrase, verification and recovery. `describe()` lists them, and dependency order is computed. | `taskplan.py:92-157, 206-243` |
| F10 | The tier comes from code (`tier_for`) and the gate is a pure function. | `registry.py:306-323`; `policy.py:6-18` |
| F11 | The plan file is written before a round's first step runs, and the round in flight is recorded. After a restart, that round's steps are looked up, never assumed. | `autopilot.py:361-389, 468-552` |
| F12 | The context memory survives restarts. It keeps items for 7 days, and a damaged file is set aside. | `contextstore.py:48-50, 418-419, 495-514` |
| F13 | The Bridge snapshot has a 2 s timeout. Without the add-on, the screen readers are used. | `bridge.py:315, 418-472` |
| F14 | Measured figures: see the table below this one. | see below |

**F14, measured figures:**

| Figure | Value | Source |
|---|---|---|
| Planning time per phrase | median 287.1 µs, p95 442.5 µs (706 phrases) | `PHASE7_FINAL_REPORT.md:70-79` |
| Process memory after setup and planning | 38.7 MiB | `PHASE7_FINAL_REPORT.md:70-79` |
| Context write-through | 5.85 ms median | `PHASE7_FINAL_REPORT.md:70-79` |
| Stop: cancel token to dead process | 3.4 ms | `TESTLOG.md:43` |
| Stop: agent job gone | 31.8 ms median | `PHASE7_FINAL_REPORT.md:79` |
| Voice OS window | 257–287 MiB RSS, plus 184–220 MiB of helpers (2026-10-31) | `PERFORMANCE_REPORT.md:37` |

Proposal A's "150 MiB" figure for the window matches the Vosk model load (+150 MiB, `PERFORMANCE_REPORT.md:29`),
not the window. This record uses the window figure above.

**Capability counts**, from importing `registry` on main with `python -B`:

| Count | Value |
|---|---|
| Capabilities | 136: 75 in the registry, 61 from packs |
| By tier | 57 at tier 0, 59 at tier 1, 16 at tier 2, 4 at tier 3 |
| Tier 1 or higher, and marked idempotent | 38 |
| With a preview | 1 (`save_summary_file`) |
| With `retry_limit > 0` | 2 (`launch_application`, `focus_application`) |
| Pack capabilities with `bind` | 11 |
| Pack capabilities with `tier_of` | 6 |
| Pack capabilities marked `private` | 20 |

### 3.2 What is missing or wrong: the Phase 8 inputs

| # | Fact | Where | Audit finding |
|---|---|---|---|
| G1 | Steps are phrases. `Hooks.run` takes a `str`, and `Actor._run_one` re-enters `accept(step)`, so each step is parsed twice. The plan-time check gives tier 0 to any phrase the fixed planner does not know ("checked when they run"). `StoredTask.steps` is `list[str]`. | `orchestrator.py:42`; `ptt.py:1385-1417`; `taskstore.py:35-47` | critic C3 |
| G2 | Binding covers only "my newest download" and the 11 pack binds. The digest covers the arguments, not the target. `press_keys` reads its window when it runs, after the approval. | `runtime.py:205-228`; `approvals.py:49-51`; `keyactions.py:920-952` | `approval-target-not-bound`, critic C2 |
| G3 | Stop and timeouts kill launched apps. See the list below this table. | `panel.py:876-883, 1140-1147`; `cancel.py:19-22`; `runtime.py:433` | `token-kills-launched-apps`, critic C4 |
| G4 | Nothing can be said while a step runs. See the list below this table. | `panel.py:865-867, 1116-1127, 1140-1172` | `speech-01`, `no-spoken-supervision-while-running` |
| G5 | The step contract is not data. See the list below this table. | `task.py:8-18`; `registry.py:712-732`; `packs.py:43` | `capability-model-split`, `idempotent-default-true` |
| G6 | `Observation.fresh()` is called only by tests, and `observe()` reads the window only. | `contracts.py:37-49, 73-80`; `tests/test_contracts.py:80-81` | `observation-freshness-unused` |
| G7 | Verification has no levels. See the list below this table. | `contracts.py:18-25, 101-102`; `keyactions.py:856-871`; `runtime.py:441` | `save-verified-as-key-delivery`, `self-confirming-verifies`, `verify-exception-unlogged` |
| G8 | "The terminal" means the topmost window whose WM_CLASS matches. The window class is always empty, because `xdotool getwindowclassname` does not exist in this xdotool. | `windows.py:25-50`; `desktop.py:80-82` | `close-terminal-wrong-window`, `window-cls-always-empty` |
| G9 | Checkpoints hold no outputs. See the list below this table. | `taskstore.py:66-70, 95-97, 209-223`; `autopilot.py:96, 361-389` | `restart-loses-navigation-context`, `taskstore-partial-corruption-handling` |
| G10 | Memory has no project scope and no provenance. See the list below this table. | `contextstore.py:50, 418-419`; `ptt.py:377-384`; `remember.py:73-86` | `no-task-or-project-separation`, `no-explicit-correction`, `no-provenance-or-age` |
| G11 | There is no time or model-call budget for a whole plan. See the list below this table. | `orchestrator.py:124-126`; `autopilot.py:75-91` | `no-plan-time-budget`, `browser-crash-network-generic` |

**G3, how Stop and timeouts kill launched apps:**
- There is one `CancelToken` per utterance.
- `cancel()` sends SIGTERM to every process group it tracks.
- The launch paths track the app they start and never untrack it: `apps.py:127`, `sites.py:1959`, `editor.py:53`,
  `projects.py:259` and `appcatalog.py:528`. Only `listen.py` and `speech.py` untrack.
- A step timeout cancels the whole token (`runtime.py:433`).

**G4, why nothing can be said while a step runs:**
- Push-to-talk returns early while a worker is alive.
- Hands-free is not ready while a worker is alive or Voice OS speaks.
- Hands-free runs `actor.accept()` inside its own listening thread.

**G5, how the step contract is missing:**
- `task.Step` has `expects`, `recovery` and `on_cancel`, and no code reads them. A grep finds only `PlanStep.recovery`
  in `taskplan.py:156`.
- `idempotent` defaults to `True` in `_spec` and in `PackCapability`.

**G7, how verification falls short:**
- `Outcome` has six states (SUCCEEDED, FAILED, BLOCKED, CANCELLED, WAITING, UNKNOWN), not the seven of REQ-P7-002.
- `verified=True` becomes SUCCEEDED whatever the evidence was.
- `verify_keys` counts "still in front" and "another window came to the front" as verified, so a Save As dialog
  counts as a save.
- `verify()` runs unguarded and with no time limit.

**G9, how checkpoints fall short:**
- The `tasks` table has no outputs and no `user_version`.
- A locked file raises `OperationalError`.
- Rows are parsed without a guard.
- `autopilot.json` (FORMAT 2) keeps only step ids, phrases, needs and expectations.

**G10, how memory falls short:**
- Items are keyed by item kind only.
- `SCHEMA = 1`, and a file with any other version is set aside.
- A single command's task is `""`.
- Memory can be recalled, forgotten and reopened, but not corrected.

**G11, how plan budgets fall short:**
- The 300 s limit applies per round and is checked between steps.
- The autopilot caps steps (30), replans (2) and decisions (4).
- The only retry is one 2 s wait for failures that may pass by themselves.

### 3.3 Phase 7 work that is not on main

Three branches are pushed but not merged. Each tip commit says: "partial work left when the usage limit stopped the
fix agent (2026-11-07 ~09:00); not reviewed, do not merge as is".

| Branch | Tip | Touches | Requirement |
|---|---|---|---|
| `fix/p7-cancel` | `92bfb07` | `cancel.py`, 11 launch sites, `tests/test_cancel_safety.py` (328 lines) | REQ-P7-001 |
| `fix/p7-keys` | `bbbd562` | `keyactions.py`, `windows.py`, `runtime.py`, `registry.py`, `controls.py`, `tests/test_target_binding.py` (190 lines) | REQ-P7-003 and REQ-P7-005, judged by its files. Whether it changes the save check (REQ-P7-004) is unverified. |
| `fix/p7-send` | `c14b099` | `contracts.py`, `dictation.py`, `tests/test_send_verification.py` (170 lines) | REQ-P7-002, the send check |

Phase 7's live checks are MANUAL-PENDING (`docs/STATUS.md`, "MANUAL-PENDING (Ahmad)"):
- MIC-06–12;
- P7-1–4;
- pairing the Bridge.

Phase 8 therefore must not assume that the Bridge, resuming or agent jobs work in the live window (critic C1).

## 4. The three designs side by side

| | A: extend the orchestrator | B: planner, executor, verifier | C: supervisor over specialists |
|---|---|---|---|
| Shape | Each missing piece goes into the module that owns the concept. No new Protocol. | Six stages, each with one owner and a typed record. `autopilot.py` is dissolved into them. | One Supervisor per plan. Browser, Desktop and Coding specialist objects sit behind a `Specialist` Protocol. |
| What a step is | A phrase, parsed again by `accept()`. Binding catches drift. | A `StepSpec`, resolved once and run by `run_spec` without parsing again. | A step plus a `Target` that a specialist binds. |
| New modules | `supervise.py` and `recovery.py`, mostly moved code | `recovery.py` | A Supervisor, three specialists, a context service and a verification service |
| Plan stores | `tasks.sqlite3` and `autopilot.json` (FORMAT 3) | `tasks.sqlite3` only | Checkpoint rows in `tasks.sqlite3` |
| Speech while a step runs | The existing listener, with a supervision grammar | The plan runs on its own thread; a control grammar listens | A task thread, a live grammar and an actuation lock |
| Its own size estimate | About 1,700 lines added and 333 moved, about 1,800 test lines, about 20 files | About 3,300 lines across 20 files, about 170 tests touched, about 120 new tests | About 2,300 new and 2,500 changed lines, about 3,600 test lines (about 1.6 times Phase 7) |
| Its main weakness, in its own words | "Steps stay phrases"; "each step is parsed twice" | "A core refactor. About 170 tests touch moved code." | "This is the riskiest option"; "two plan engines merge" |

## 5. Scores

Each judge scored six criteria from 0 to 10 and gave a weighted total. `scores.jsonl` does not state the weights.
The weights below were inferred: a brute-force search in 0.05 steps found that they reproduce all nine weighted totals
within 0.005.

The inferred weights:

| Criterion | Weight |
|---|---|
| Reliability | 0.25 |
| Reuse | 0.20 |
| Security | 0.20 |
| Resources | 0.15 |
| Maintainability | 0.10 |
| Extensibility | 0.10 |

| Judge | Design | Reliability | Reuse | Security | Resources | Maintainability | Extensibility | Weighted |
|---|---|---|---|---|---|---|---|---|
| phase8-judge | A | 7 | 9 | 7.5 | 8.5 | 7 | 7 | **7.73** |
| phase8-judge | B | 7.5 | 6.5 | 8 | 8 | 7 | 7.5 | 7.43 |
| phase8-judge | C | 6 | 4.5 | 7.5 | 7 | 5.5 | 8 | 6.30 |
| reuse-effort-resources | A | 7 | 9 | 7 | 8 | 7 | 6 | **7.45** |
| reuse-effort-resources | B | 7 | 6 | 8 | 7 | 8 | 7 | 7.10 |
| reuse-effort-resources | C | 6 | 4 | 8 | 6 | 5 | 8 | 6.10 |
| sonnet-5.5 | A | 7 | 9 | 8 | 8 | 7 | 6 | **7.65** |
| sonnet-5.5 | B | 7 | 6 | 8 | 7 | 7 | 7 | 7.00 |
| sonnet-5.5 | C | 6 | 5 | 8 | 6 | 5 | 8 | 6.30 |
| **Mean** | **A** | 7.00 | 9.00 | 7.50 | 8.17 | 7.00 | 6.33 | **7.61** |
| **Mean** | **B** | 7.17 | 6.17 | 8.00 | 7.33 | 7.33 | 7.17 | **7.18** |
| **Mean** | **C** | 6.00 | 4.50 | 7.83 | 6.33 | 5.17 | 8.00 | **6.23** |

**Recommendations:**
- phase8-judge: "A, with B's single bound-step idea (carry capability+arguments, not phrases) taken as a later slice".
- The other two judges: "A".

**What the means show:**
- A wins on reuse (by 2.83) and on resources.
- B beats A on reliability (by 0.17), security (by 0.50), maintainability and extensibility.
- C wins only on extensibility.

B's lead comes from one idea: a step is a bound, typed record, not a phrase. Ahmad's decision takes that idea now,
not as a later slice.

## 6. Why A

1. **Highest score.** A has the highest mean (7.61, against 7.18 and 6.23), and every judge ranked it first.
2. **The hardest guarantees already exist and are tested** (F1–F11). These are:
   - checking every step before any runs;
   - marking a step running before it runs;
   - never repeating an UNKNOWN step;
   - single-use approvals bound to a digest;
   - holding on pause;
   - reconciling after a restart;
   - page verdicts with evidence.

   A keeps all of them in place. B moves them, and its own text says the repeat protection "must move with its tests,
   not be rewritten".
3. **NFR-005 asks for no redundant orchestration layers.** A adds none. C adds a Supervisor above the Autopilot and the
   Orchestrator unless it replaces both; its weakness 5 says so.
4. **The smallest test migration:**
   - A: the `Hooks.run` signature, in three test files.
   - B: about 170 tests.
   - C: about 40 % of the 3,610 lines in ten test files.
5. **The AGENTS.md §4 Protocol rule.** A Protocol is allowed only when two implementations exist now. A adds none. C's
   `Specialist` has no implementation in the repository.
6. **Runtime cost.** A adds no process and no long-lived thread (§11). B and C each add a task thread.

## 7. What is taken from B and C

| Taken | From | Why | Where it lands |
|---|---|---|---|
| A typed `ActionSpec` per step: capability, validated arguments and target identity. It is resolved once, approved by its digest, and run without parsing again. The phrase is kept only for display. | B (`StepSpec`); the phase8-judge's recommendation | It removes A's main weakness (G1). The approval then covers exactly what runs (critic C2), and checkpoints hold what a restart needs (G9). | `contracts.py`, `runtime.py`, `orchestrator.py`, `taskstore.py`, `ptt.py` |
| Child cancel tokens: each step has its own token, a child of the task's token. A launched GUI app is untracked once its window is verified, so neither Stop nor a timeout kills it. | B (`cancel.py`, child tokens); C (decision 6) | Fixes critic C4 and G3, and REQ-P7-001.3/001.4 | `cancel.py`, `runtime.py`, the five launch sites |
| An explicit `idempotent` on every capability, with no default. Steps that open a tab or close a window are marked not idempotent. | B, C and the desktop audit | 38 capabilities at tier 1 or higher default to `True` today (G5), and the autopilot retries them | `registry.py`, `packs.py` |
| One read model for supervision. `TaskView` is built from today's five holders of state (Session, StoredTask, `Runtime.pending`, the Broker request, `Actor.confirm_wait`) and is the only thing supervision reads. | C ("a published board snapshot, never Actor state"); B (the "five holders") | Every supervision defect in `orchestration.json` reads or writes the wrong holder | `autopilot.py` (`view()`), `supervise.py` |
| Binders grouped by target kind (window, tab, file, project, job), as plain functions in their existing modules | C (its weakness 6: "a flat engine with per-domain binder functions gets that more cheaply") | Keeps C's separation of identity by domain, without classes or a Protocol | `windows.py`, `pagecontrol.py`, `editor.py`, `projects.py`, `agentjobs.py` |
| Verification levels: effect, delivered or self-reported. A tier 2 or higher step succeeds only at the effect level. | B, C and the desktop audit | REQ-P8-006 and REQ-P7-002 (G7) | `contracts.py`, `registry.py` |
| Typed failures, each with a bounded recovery: app missing, app crashed, network, page changed, auth wall, timeout, unverified | A, B and C (all three) | REQ-P8-004 (`browser-crash-network-generic`) | `recovery.py` (moved out of `autopilot.py`) |

## 8. The target flow mapped onto real modules

In the table, "unchanged" means the stage keeps its current code.

| Stage | Today (main) | Phase 8 change (proposed) |
|---|---|---|
| User | microphone, keyboard, the CLI `voice-os run` | unchanged |
| Voice or text input | `listen.py` (recorder), `handsfree.py` (wake loop), `panel.py` (`_begin`, `_worker`, `_hands_free_act`) | `_hands_free_act` hands its text to the same per-utterance worker that push-to-talk uses, so the listener stays free. While a worker runs, text goes to `supervise.route` (§11). |
| Command interpretation | `parse.py` (`normalize`, `parse`), the phrase sets and grammar in `ptt.Actor._accept`, `controls.py` | The supervision phrases join the deterministic grammar. A request that starts with a negation is refused before planning (`speech-04`). |
| Intent resolution | `runtime.plan` (`runtime.py:508-629`); pack claims through `Runtime._claimed` (178-203); `planning.py` and `recipes.py` for open goals; `Autopilot.plan` | Gives back one of three kinds: a single command, a goal of several steps, or a supervision control |
| Existing orchestrator | `orchestrator.Orchestrator.start/validate/_run` (83-188); `autopilot.Autopilot` runs open goals in rounds through it | Its steps are `ActionSpec`s. `validate` checks specs, and `Hooks.run` takes a spec and returns a `StepResult`. |
| Structured task plan | `taskplan.TaskPlan`, `PlanStep`, `describe`, `order_steps`, `depends_on` (92-243) | `PlanStep` gains a `spec`. `verification` and `recovery` come from the capability contract instead of fixed text. |
| Action registry | `registry.Capability` (151-162), `CAPABILITIES`, `validate` (165-203), `tier_for` (306-323); `packs.PackCapability` (30-53) | `Capability` gains the contract fields (§10.3). `PackCapability` is folded in. `idempotent` and `verify_level` are required. |
| Safety and approval gate | `policy.gate`; `Runtime._begin_step` (313-369) and `approve` (239-285); `approvals.Broker` and `Lease` | The digest covers the spec: capability, arguments, target fingerprint, tier and preview. The target and preconditions are checked again just before the step runs, and a mismatch voids the grant. |
| Desktop, browser and file executor | `Runtime._run/_attempts/_once` (383-442) call `Capability.run` in `keyactions`, `clicks`, `windows`, `pagecontrol`, `browse`, `sites`, `editor`, `fileops`, `agentjobs`, using `desktop.py` (xdotool) and `bridge.py` (add-on) | A new `Runtime.run_spec(spec, token)` runs a spec without parsing it again. Each step gets a child token. X11 calls get time limits (`x11-calls-unbounded`). |
| Result verification | `Capability.verify`; `contracts.classify` and `result_from_records` (91-123); `pageverify.judge` | `verify` runs with a time limit, and an exception becomes UNVERIFIED. A level is recorded, and the result becomes a `StepResult` with what the step produced. |
| Persistent task state | `taskstore.TaskStore` (`tasks.sqlite3`), `Autopilot.save/restore` (`autopilot.json`), `contextstore.ContextStore`, `audit.AuditLog` | `tasks.sqlite3` moves to schema 2 and holds specs, results and outputs. `autopilot.json` moves to FORMAT 3 and refers to rounds. `contextstore` moves to schema 2 with scope and source. |
| User feedback | `speech.py` (Piper); `panel.py` (lamp, checklist, Screen line); `Autopilot.board/progress/spoken_status` (580-641) | Everything is said and shown from `TaskView`. Step numbers count across the whole plan. |
| Context for every stage | `contracts.observe` (window only), `dictation.window_in_use`, `context.read_context`, `bridge.snapshot`, `a11y.focused_field_in`, `projects.current_project`, and the Screen line every 3 s (`panel.py:1178-1188`) | A single `contracts.observe()` gives a `DesktopContext` with a source and a capture time for each field. The 3 s poll caches it. |

```mermaid
flowchart TD
  U["User: voice or text"] --> IN["listen, handsfree, panel worker"]
  IN --> CI["parse and Actor._accept grammar"]
  CI -->|"control while running"| SV["supervise.route reads TaskView"]
  CI --> IR["runtime.plan, packs.claim, planning and recipes"]
  IR --> SP["Runtime.spec_for: bind target, validate, tier_for, gives ActionSpec"]
  SP --> OR["orchestrator.validate and autopilot rounds"]
  OR --> PL["taskplan: ordered specs, dependencies, describe"]
  PL --> GA["policy.gate and approvals.Broker on the spec digest"]
  GA --> EX["Runtime.run_spec: child token, Capability.run"]
  EX --> VE["verify with a time limit, gives StepResult with level and failure"]
  VE --> ST["taskstore v2, autopilot.json v3, audit"]
  ST --> RC{"recovery.decide"}
  RC -->|"retry, reacquire, relaunch"| GA
  RC -->|"ask or stop"| FB["speech and panel from TaskView"]
  ST --> FB
  CTX["contracts.observe gives DesktopContext"] -.-> SP
  CTX -.-> GA
  CTX -.-> VE
```

## 9. Components (proposed)

| # | Component | Lands in | Built from |
|---|---|---|---|
| 1 | `DesktopContext` with `ObservedTarget` and `observe_context()` (observation only); `TargetRef` with `targets.locate`/`changed` (approval) | `contracts.py`, `targets.py` | `observe()` and `Observation` kept unchanged for their callers, `dictation.window_in_use`, `bridge.snapshot`, `projects.current_project` (§10.1). |
| 2 | `ActionSpec` and `AuditMeta` | `contracts.py` | `ActionRequest` (`contracts.py:52-58`) grows into it, and `task.Step` loses the fields nobody reads |
| 3 | The capability contract | `registry.py` (`Capability`), `packs.py` | New fields (§10.3). `_spec` loses its defaults, and `PackCapability` folds in. |
| 4 | Spec building and execution | `runtime.py` | `spec_for` generalises `_bind`, `_claimed` and `_begin_step`. `run_spec` reuses `_attempts` and `_once`. |
| 5 | Outcomes, levels, failures and `StepResult` | `contracts.py` | Built on `classify` and `result_from_records` |
| 6 | Child tokens | `cancel.py` | `CancelToken` gains `child()` |
| 7 | Checkpoints with specs and outputs | `taskstore.py` (schema 2), `autopilot.py` (FORMAT 3) | The `tasks` table gains columns, plus a migration |
| 8 | Recovery policy | `recovery.py` (new; about 160 lines moved from `autopilot.py`) | `_PASSING`, `_recover`, `_settle_unknown`, `_reconcile`, `_replan` |
| 9 | Supervision | `supervise.py` (new; about 170 lines moved from `ptt.py`) and `Autopilot.view()` | `_task_command`, `_offer_resume`, `status_line`, `next_step`, `board` and `progress` |
| 10 | Project memory | `contextstore.py` (schema 2), `remember.py` | Items keyed by `(scope, item)`, with source and correction |
| 11 | Budgets | `orchestrator.py`, `autopilot.py`, `memwatch.py` | `MAX_SECONDS` and `MAX_REPLANS` grow into a plan budget. `launch_headroom` becomes a precondition. |

**File-size rule (from A).** Neither `ptt.py` (1,987 lines; `Actor` spans 191-1946) nor `autopilot.py` (1,159 lines)
grows: the code each gains is less than the code moved out. `_accept` (386-746, 361 lines) is not refactored in
Phase 8.

## 10. Interfaces (proposed, concrete types)

### 10.1 Context and target

As built (M8.1 part 2, then the port of Codex's 887215c; DECISIONS 2026-11-10): what a step acts on and what the
desktop shows are two types. Approval authority is only `TargetRef`, bound by `targets.locate` and checked again by
`targets.changed`; `DesktopContext` is observation only and authorizes nothing.

```python
# contracts.py
@dataclass(frozen=True)
class TargetRef:                   # what a step acts on, by identity
    kind: str                      # one of TARGET_KINDS: "window" | "tab" | "file" | "project" | "job" (BOUND_KINDS)
                                   # | "folder" | "app" | "site" | "none"
    name: str = ""                 # what the approval line names
    window_id: int | None = None
    identity: str = ""             # digest of the facts that make it this target (targets.py): for a window its id,
                                   # class, plain title, pid and process start ticks, plus at tier 1+ the Bridge tab
                                   # id, window and address; for a file its resolved path, device, inode, size and
                                   # modification time (a folder: path, device, inode); for a job its id, pid and
                                   # start ticks; for an app the exact process set with start times

    def fingerprint(self) -> str: ...   # sha256 over kind, name, window id and identity; part of ActionSpec.digest()

# targets.py: one locator per kind, reading the desktop and files fresh, never a cached context
def locate(name: str, kind: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str: ...
    # before approval (Capability.locate); a target it cannot read is a refusal ("I could not check that target,
    # so I did nothing"), never permission
def changed(target: TargetRef, name: str, arguments: Mapping[str, str], ctx: Any) -> str: ...
    # inside the worker, immediately before Capability.run: "" or "... changed since you asked, so I did nothing"

@dataclass(frozen=True)
class ObservedTarget:              # data only: no fingerprint, never compared with an approved target
    kind: str                      # "window" | "tab"
    name: str = ""
    window_id: int | None = None
    pid: int | None = None
    title: str = ""                # dictation.plain_title(): the unsaved mark removed
    geometry: tuple[int, int, int, int] | None = None
    app_kind: str = ""             # dictation.classify(): "terminal", "code", "browser", ...
    url: str = ""                  # as pagecontrol.source_link keeps it
    tab_id: int | None = None      # Bridge tab id; a bad one is None, never an error

@dataclass(frozen=True)
class DesktopContext:              # observation only
    captured_at: float             # time.monotonic()
    window: ObservedTarget
    tab: ObservedTarget | None     # only for a browser window: from the Bridge when paired, else from the title
    focused: str | None            # None, source "none": not read here (REQ-P8-001.3)
    selection: str | None          # None, source "none": not read here
    project: str
    task_id: str
    sources: Mapping[str, str]     # field -> "window_manager" | "bridge" | "atspi" | "title" | "store" | "none"

    def fresh(self, now: float, max_age: float) -> bool: ...

def observe(desktop: Any, clock: Callable[[], float] = time.time) -> Observation: ...     # unchanged, for its callers
def observe_context(desktop: Any, *, bridge: Any = None, project: str = "", task_id: str = "",
                    clock: Callable[[], float] = time.monotonic) -> DesktopContext: ...
```

The freshness rule (REQ-P8-001.4) applies only to consumers of `DesktopContext` that authorize nothing (the panel's
poll, the Screen line, planner observations). A bound step at tier 1 or higher is re-observed by `targets.changed`
before it runs.

### 10.2 The action specification

`PHASE8_REQUIREMENTS.md` §8 gives the rules for every field.

```python
# contracts.py
@dataclass(frozen=True)
class AuditMeta:
    plan_id: str                   # autopilot plan id, or the task id
    task_id: str                   # orchestrator task (round) id
    step_id: str                   # PlanStep.id or the step's index
    source: str                    # "sentence" | "autopilot" | "recipe" | "resume" | "single"
    phrase: str                    # the words the step came from, for display only
    created_at: float              # wall clock, when the spec was made

@dataclass(frozen=True)
class ActionSpec:
    action_id: str                 # f"{task_id}:{index}"; stable across a restart
    capability: str                # a key of registry.CAPABILITIES; a model never invents one
    arguments: Mapping[str, str]   # after Capability.bind; registry.validate() returned None
    target: TargetRef
    tier: int                      # registry.tier_for(capability, arguments) after binding
    approval: str                  # "none" | "approve" | "approve submit", from tier and policy.gate
    preconditions: tuple[str, ...] # from a closed set (PHASE8_REQUIREMENTS.md §8.2)
    method: str                    # Capability.method
    expects: str                   # Capability.expects with the arguments filled in
    verify_level: str              # "effect" | "delivered" | "self_reported"
    timeout_s: float
    idempotent: bool
    retry_limit: int
    recovery: str                  # "none" | "retry" | "reacquire" | "relaunch" | "ask"
    preview: str                   # the approval line, which includes target.spoken()
    audit: AuditMeta

    def digest(self) -> str: ...   # sha256 over capability, sorted arguments, target.fingerprint(), tier, preview
    def to_json(self) -> dict[str, Any]: ...
    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> "ActionSpec | str": ...   # str: why the row is refused
```

### 10.3 The capability contract

```python
# registry.py: Capability after Phase 8 (fields without a default must be given by every entry)
@dataclass(frozen=True)
class Capability:
    name: str
    tier: int
    timeout_s: float
    retry_limit: int
    idempotent: bool               # required: the default True is removed (registry.py:721, packs.py:43)
    arguments: frozenset[str]
    run: Callable[[dict[str, str], Any], str]
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]]
    verify_level: str              # required
    method: str                    # required: "keys" | "click" | "atspi" | "bridge" | "subprocess" | "file" | "model" | "speech" | "read"
    expects: str                   # required: "the file's modification time changes"
    target_kind: str               # required: a TargetRef.kind
    recovery: str = "none"
    preconditions: tuple[str, ...] = ()
    bind: Callable[[dict[str, str], Any, DesktopContext], "TargetRef | str"] | None = None
    preview: Callable[[dict[str, str], Any], tuple[str, bool]] | None = None
    private: bool = False          # applied to every audit record of the capability, verified or not
    cost_mib: int = 0              # memory a start needs; checked by memwatch.launch_headroom
    valid: Callable[[dict[str, str]], bool] | None = None        # from PackCapability
    goal: Callable[[dict[str, str]], str] | None = None          # from PackCapability
    tier_of: Callable[[dict[str, str]], int] | None = None       # from PackCapability
```

### 10.4 Results, failures and recovery

```python
# contracts.py
class Outcome(str, Enum):          # REQ-P7-002 states, plus the two that exist today and are still needed
    PENDING = "pending"; RUNNING = "running"
    VERIFIED_SUCCESS = "verified_success"     # replaces SUCCEEDED
    UNVERIFIED = "unverified"                 # replaces UNKNOWN: may have happened; never repeated automatically
    VERIFIED_FAILURE = "verified_failure"     # replaces FAILED
    CANCELLED = "cancelled"; TIMED_OUT = "timed_out"
    BLOCKED = "blocked"                       # refused before running
    WAITING = "waiting_approval"

class Failure(str, Enum):
    NONE = "none"; PRECONDITION = "precondition"; TARGET_CHANGED = "target_changed"
    APP_MISSING = "app_missing"; APP_CRASHED = "app_crashed"; NETWORK = "network"
    PAGE_CHANGED = "page_changed"; AUTH_WALL = "auth_wall"; TIMEOUT = "timeout"
    UNVERIFIED = "unverified"; TOOL = "tool"

@dataclass(frozen=True)
class StepResult:
    action_id: str
    outcome: Outcome
    level: str                     # the level actually reached; "none" when verify could not tell
    failure: Failure
    said: str
    evidence: tuple[str, ...]
    produced: Mapping[str, str]    # allowlisted keys only: url, title, rank, window_id, path, size, job_id
    before: DesktopContext | None
    after: DesktopContext | None
    grant: str                     # the approval digest spent, or ""

# recovery.py
@dataclass(frozen=True)
class Budget:
    deadline: float                # monotonic; the plan's wall-clock limit
    model_calls: int               # replans and decisions left
    retries: int                   # automatic retries left in the whole plan

@dataclass(frozen=True)
class Decision:
    kind: str                      # "retry" | "relaunch" | "reacquire" | "replan" | "ask" | "stop"
    wait_s: float = 0.0
    reason: str = ""

def decide(spec: ActionSpec, result: StepResult, attempt: int, budget: Budget) -> Decision: ...
def restore(store: "TaskStore", ctx: DesktopContext) -> list[tuple[ActionSpec, Decision]]: ...
```

### 10.5 Cancellation, checkpoints and the read model

```python
# cancel.py
class CancelToken:
    def child(self) -> "CancelToken": ...          # cancelled with its parent; cancelling it leaves the parent alone
    # track(): a worker process this step owns. untrack(): a launched GUI app once its window is verified.

# taskstore.py, schema 2 (PRAGMA user_version = 2). Version 1 rows are migrated by adding the columns with defaults.
#   ALTER TABLE tasks ADD COLUMN plan_id  TEXT NOT NULL DEFAULT '';
#   ALTER TABLE tasks ADD COLUMN specs    TEXT NOT NULL DEFAULT '[]';  -- ActionSpec.to_json() per step
#   ALTER TABLE tasks ADD COLUMN results  TEXT NOT NULL DEFAULT '[]';  -- outcome, level, failure, evidence <= 300 chars
#   ALTER TABLE tasks ADD COLUMN produced TEXT NOT NULL DEFAULT '[]';  -- StepResult.produced per step

# autopilot.py
@dataclass(frozen=True)
class StepView:
    number: int                    # plan-wide, never round-relative
    action_id: str; phrase: str; capability: str; target: str; approval: str
    state: str                     # pending | running | verified | unverified | failed | skipped | cancelled
    evidence: str; failure: str

@dataclass(frozen=True)
class TaskView:
    task_id: str; goal: str
    state: str                     # created | planned | running | waiting | paused | recovering | completed | failed | cancelled
    steps: tuple[StepView, ...]
    current: int | None
    waiting_for: str               # "approve submit for step 4", "Firefox to come back", or ""
    started_at: float; updated_at: float

class Autopilot:
    def view(self) -> TaskView: ...                 # published under a lock at Session.note and Orchestrator._mark
    def pause_task(self) -> str: ...
    def resume_task(self, ctx: DesktopContext) -> str: ...
    def retry_step(self, number: int) -> str: ...   # verifies first; never repeats an effect that happened

# supervise.py
def route(text: str, view: TaskView, actor: "Actor") -> str | None: ...  # None: not a supervision phrase
```

### 10.6 Changed signatures

| Today | Phase 8 |
|---|---|
| `orchestrator.Hooks.run: Callable[[str], tuple[str, list[dict]]]` | `Callable[[ActionSpec], StepResult]` |
| `orchestrator.Hooks.check: Callable[[str], tuple[int, str]]` | `Actor.spec_for(phrase) -> list[ActionSpec] \| str`, called once at plan time |
| `approvals.digest(arguments)` | `approvals.digest_spec(spec) = spec.digest()`. `Broker.ask` and `grant` take the spec. |
| `Runtime.command(text) -> str` | still the entry point; it builds specs and calls `run_spec` |
| `autopilot.Hooks.inspect -> (status, states)` | `-> (status, states, results, produced)` |

## 11. How one step runs (proposed)

**At planning time:**

1. **Input.** The words reach `Actor.accept()` on the per-utterance worker. If a worker is already running,
   `supervise.route` takes the words instead and can only:
   - set the pause flag;
   - call `Actor.halt()`;
   - answer from `TaskView`.

   "Approve" is not in that grammar, so speech that overlaps a run can never authorise anything.
2. **Interpret and resolve.** The deterministic grammar is tried first. The model is used only for open goals, and
   its JSON is filtered by `autopilot.check_step`.
3. **Build the specs.** `Runtime.spec_for` turns each phrase into one or more `ActionSpec`s:
   - the capability comes from the registry;
   - `Capability.bind(arguments, runtime, ctx)` fills in the exact arguments and the `TargetRef`;
   - `registry.validate` must return `None`;
   - the tier comes from `tier_for`.

   A step whose target exists only after an earlier step ("open the second result") gets `bound_from` and the
   precondition `produced:url`.
4. **Validate the plan.** `orchestrator.validate(specs)` refuses the whole plan before anything runs if any step:
   - names an unknown capability;
   - is tier 4;
   - has arguments that do not validate;
   - has an ambiguous target (REQ-P7-003.7, REQ-P7-005.5).
5. **Show and approve the plan.** `describe()` lists every step with its target, approval and verification. A plan
   approval (`autopilot.Hooks.confirm`) covers only the digests of tier 0–1 steps.

**For each step:**

6. **Checkpoint.** The step is written as `running`, with its spec, before it starts (F2 is kept).
7. **Observe.** Inside the worker, immediately before `Capability.run`, `targets.changed(target, ...)` locates the
   target again from the desktop and files (never from a cached `DesktopContext`) and compares its fingerprint with
   the bound `TargetRef`; then the preconditions run. A mismatch, or a target that cannot be read, refuses the step
   ("... changed since you asked, so I did nothing").
8. **Gate.** `tier_for` runs again and `policy.gate` decides.
   - Tier 2 or 3: `Broker.ask(spec)`, and the line names `target.spoken()`.
   - On "approve", the grant checks `spec.digest()`. Steps 7 and 8 then run again before acting.
9. **Execute.** `Runtime.run_spec(spec, token.child())` runs `Capability.run` on the existing worker thread, with the
   capability's timeout. A timeout cancels the step's child token only.
10. **Verify.** `verify` runs within a time limit, and an exception becomes UNVERIFIED with evidence. Then `after =
    observe()`. A step at tier 2 or higher whose level is not `effect` ends UNVERIFIED.
11. **Record.**
    - The `StepResult` and what the step produced go to `tasks.sqlite3`.
    - The audit record gains `action_id`, `plan_id`, the grant digest, the level, the failure and the target
      fingerprint.
    - `TaskView` is published again.
    - Memory is written only from a verified result's `produced` (B).
12. **Recover.** `recovery.decide` returns retry, relaunch, reacquire, replan, ask or stop, within the plan's `Budget`
    (`PHASE8_REQUIREMENTS.md` REQ-P8-004).
13. **Feedback.** The spoken and shown lines come from `TaskView`, with plan-wide step numbers.

**Runtime cost (estimates, to be measured in task 13 of the roadmap, as NFR-003 requires):**
- Processes and threads: no new process and no new long-lived thread. Each push-to-talk press already starts a
  short-lived thread, and hands-free reuses the same worker pattern.
- `observe()`: 4–9 xdotool or xprop spawns (`desktop.py`), about 20–80 ms, and only for steps at tier 1 or higher
  when the cache is stale.
- The Bridge: up to 2 s.
- AT-SPI: up to 2 s, and only when a step needs focus.
- Checkpoints: two SQLite writes per step, about 6 ms each (the measured context write).

## 12. Permission boundaries

**Where authority comes from:**
- **Tiers** come from `tier_for` only, computed again at bind time, at approve time and just before the step runs.
  They never come from a model, a page or a file.
- **Grants** are bound to `ActionSpec.digest()`, used once, and expire after 15 s, counted from when the asking reply
  ends. A grant is void if the target fingerprint or any precondition changes before the step runs.
- **Plan approval** never covers a tier 2 or 3 step. Each of those asks with its bound target.
- **Untrusted text.** Page text, file contents and model output reach the planner only as quoted data, escaped by one
  shared helper (`unescaped-quoted-data-delimiters`). A produced URL or title may fill a `TargetRef` for a capability
  that was already validated. It can never add a step or raise a tier.

**Recovery and supervision:**
- **Recovery** runs at the recovering step's own tier, so a retry at tier 2 or higher asks again. A submission, and
  any UNVERIFIED step at tier 2 or higher, is never retried automatically.
- **Supervision** can pause, cancel, stop, explain and show. It cannot approve.

**Stop and privacy:**
- **Stop** cancels the task's token and drops every waiting grant. Child tokens end the step's own workers. Apps the
  person uses, and apps a step launched and verified, keep running.
- **Privacy.** A capability marked `private` keeps only lengths in every audit record. A terminal window is read by
  title only unless the person asks (`terminal-read-policy-inconsistent`).
- **Memory** is scoped by approved project root; one secret detector checks every store (`secret-scrub-misses-common-token-shapes`).

## 13. Rejected, and why

| # | Rejected | From | Why |
|---|---|---|---|
| R1 | Dissolve `autopilot.py`, delete rounds and retire `autopilot.json` in Phase 8 | B | About 170 tests touch the moved code, and the repeat protection would have to move with its tests. Specs in `tasks.sqlite3` give the same restart data. Merging the two stores is reconsidered after Phase 8 (`AIOS_FUTURE_ROADMAP.md` task 12). |
| R2 | A Supervisor with Browser, Desktop and Coding specialist classes behind a `Specialist` Protocol | C | The AGENTS.md §4 Protocol rule (no second implementation exists), NFR-005 (a third orchestration layer unless both engines are replaced), and the lowest reuse and maintainability scores. The binders by target kind are kept as functions (§7). |
| R3 | A process or a model agent per domain | C, as discussed | Each Python process costs about 38.7 MiB (measured), and a local model needs its file plus a 600 MiB margin (`models.py`), on a 7.4 GiB laptop. Focus, pointer, keyboard and clipboard are single resources anyway. |
| R4 | A dedicated plan thread | B, C | It is not needed once hands-free hands its words to the per-utterance worker: supervision only sets flags and reads `TaskView`. It also avoids making `Actor` and `Runtime.notes` shared between threads. |
| R5 | A second, always-on keyword listener process for "stop" | critic C4 option | That is a new background service (an AGENTS.md §3 gate) and a second microphone stream. Routing the existing listener gives the same result. |
| R6 | Approving tier 2–3 steps as part of a plan approval | — | REQ-P7-003. A target that exists only at run time cannot be approved in advance (B's "two-phase binding"). |
| R7 | Model-assigned tiers or capabilities, or page text as instructions | — | AGENTS.md §4: policy is code, and untrusted input is only quoted data |
| R8 | Selected text in every snapshot | A | Reading it is invasive (B). It is read only when a step declares a `selection` precondition. |
| R9 | Automatic retry of submissions, or of UNVERIFIED steps at tier 2 or higher | — | REQ-P7-002.5, REQ-P8-004 |
| R10 | Screenshot and visual perception in Phase 8 | — | Phase 9 (`AIOS_FUTURE_ROADMAP.md` tasks 6–10). Phase 8 uses the window manager, AT-SPI, the Bridge and titles. |
| R11 | Splitting `Actor._accept` (361 lines) | — | It is the riskiest code to move. A's rule is that `ptt.py` must not grow; it is not to be refactored. |

## 14. Risks carried into Phase 8

These are known, and each has an owner task in `PHASE8_ROADMAP.md`.

| Risk | Owner task |
|---|---|
| False "the window changed" stops. Strict target checks may stop plans that would have worked. They ask rather than fail, and the benchmark counts them. | 5, 13 |
| A wide touch surface: all 136 capabilities need the new fields, and binders are needed for every capability tied to a window or a project. | 2 |
| Focus and selection in snap Firefox stay unknown, because AT-SPI does not expose them. | 4 |
| The Bridge, the microphone and real agent jobs are unproven live (critic C1). Live acceptance gates the milestone. | 15 |
| The supervision grammar while a step runs needs live microphone acceptance, and the spoken stop latency is unmeasured (`speech-02`). | 14 |
| Phase 7's three WIP branches (§3.3) overlap tasks 2, 5 and 6. | first milestone |

## 15. Questions for Ahmad

Each question lists the recommendation first.

1. **Phase 7 WIP branches** (`fix/p7-cancel`, `fix/p7-keys`, `fix/p7-send`):
   - (a) Finish, review and land them under Phase 7 Gate A before Phase 8 starts. **Recommended.**
   - (b) Absorb them into the first Phase 8 milestone.
   - (c) Leave them open.
2. **First Phase 8 milestone** (`PHASE8_ROADMAP.md` §3):
   - (a) The step contract, target binding, the stop contract and the fault-injection harness. **Recommended.**
   - (b) The same, plus the supervision grammar.
   - (c) Something else.
3. **Approval of this design:**
   - (a) Approve the design only; implementation still waits for the milestone approval. **Recommended.**
   - (b) Approve the design and the first milestone together.
