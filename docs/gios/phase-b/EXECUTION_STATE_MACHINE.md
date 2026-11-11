# Execution state machine (Phase B)

**Code described:** `5f3afbf`; line numbers at that commit. **Written:** 2026-11-11 by Claude Code. This document is
the specification of Phase C unit 1 (`src/voice_os/lifecycle_states.py`, ADR-0004). What it says about today's
transitions was **observed**, not only read: a scratch recorder wrapped `TaskStore.move`, `TaskStore.mark_step` and
the `status`/`state` attributes of `task.Task` and `autopilot.Session`, counted only calls made from
`src/voice_os/` (not from test fixtures), and ran 14 existing test modules (356 tests, 0 failed; the counts are in
§4). The recorder lived in the session scratchpad; the committed equivalent is the conformance test in
`tests/test_lifecycle_states.py`.

## 1. Five vocabularies for one lifecycle

Phase A counted four (debt D5); there are five, because a step has its own:

| # | Vocabulary | Defined at | Written by | Values |
|---|---|---|---|---|
| V1 | `Task.status` (one planned command) | `task.py:38` default `"planned"`; set in `runtime.py` (e.g. `:589` preview, `:637` awaiting_confirmation, `:699` verified, `:708` blocked/failed) | `runtime.Runtime` | planned, awaiting_confirmation, verified, failed, blocked, cancelled, rejected, expired, preview |
| V2 | `taskstore.STATUSES` (a stored task of several steps) | `taskstore.py:52-56` | `orchestrator` (`:215`–`:425`), `longtask.py:363`, `TaskStore.interrupt_open` (`taskstore.py:363`) | created, planned, awaiting_approval, running, verifying, completed, failed, cancelled, interrupted |
| V3 | `taskstore.STEP_STATES` (one stored step) | `taskstore.py:60` | `orchestrator._mark` (`:387`), `longtask.go_on` (`:357`) | pending, running, verified, failed, skipped |
| V4 | `contracts.Outcome` (what audit records say happened) | `contracts.py:51-58`; `classify` `contracts.py:515` | read from audit records; kept in `StepCheckpoint.outcome` | succeeded, failed, blocked, cancelled, waiting_approval, unknown |
| V5 | `autopilot.Session.state` (a goal plan) | `autopilot.py:141-143`; `KEPT` `autopilot.py:95` | `autopilot.Autopilot` | created, planned, running, waiting, paused, recovering, completed, failed, cancelled |

The same idea has three spellings (`awaiting_confirmation`, `awaiting_approval`, `waiting_approval`, plus V5's
`waiting`), and "done" has four (`verified`, `completed`, `succeeded`, V3's `verified`).

## 2. The one vocabulary: `lifecycle_states.State`

Fifteen states. **Only states that some existing vocabulary maps onto are in the type** (ADR-0001: no type, and no
enum member, without a real user). The directive's §6 names VALIDATING, PLANNING, TIMED_OUT and FINALIZING; §2.3 says
why they are not states yet.

| State | Meaning | Group |
|---|---|---|
| `created` | recorded, nothing checked yet | live |
| `ready` | planned and checked; nothing of it has run | live |
| `waiting_approval` | a step waits for "approve" / "approve submit" | live |
| `running` | a step has started: its effect **may have happened** from here on | live |
| `verifying` | a step finished and its outcome is being read from its records | live |
| `recovering` | a failed step is being tried again or replanned within its budget | live |
| `paused` | held by the person (Pause); the microphone may be off | live |
| `interrupted` | an exit, crash or "pause the task" left it open; it never goes on by itself | held |
| `completed` | done, and **proved** by a verified record (`record_completed`) | settled |
| `failed` | its check found the effect absent, or it could not be checked | settled (resumable) |
| `blocked` | refused before it acted: tier 4, read-only, rejected, expired, changed target, stale context | settled |
| `cancelled` | stopped by the person or by its own budget | settled |
| `unconfirmed` | may have happened but was not seen (`Outcome.UNKNOWN`); **never retried** | settled |
| `previewed` | a dry run showed it; nothing ran | settled |
| `skipped` | a step not run: a dry run's step, or one a restart found already done or left as may-have-happened | settled |

Groups (constants in the module, each with a caller):

- `LIVE` = created, ready, waiting_approval, running, verifying, recovering, paused. `taskstore.OPEN` is exactly the
  V2 names that map into `LIVE` (adopted in unit 1).
- `RESUMABLE` = interrupted, failed, waiting_approval: what `TaskStore.resumable` offers (`taskstore.py:348`, adopted).
- `NOT_ACHIEVED` = failed, blocked, unconfirmed: what "what failed" reports (`audit.AuditLog.last_failure`,
  `audit.py:89`, adopted).
- `SETTLED` = the seven settled states: no transition leaves them except a **resume** out of `failed` (§3.2).

### 2.1 Mapping table (each vocabulary → State)

| State | V1 `Task.status` | V2 `taskstore` task | V3 step | V4 `Outcome` | V5 autopilot |
|---|---|---|---|---|---|
| created | | created | | | created |
| ready | planned | planned | pending | | planned |
| waiting_approval | awaiting_confirmation | awaiting_approval | | waiting_approval | waiting |
| running | | running | running | | running |
| verifying | | verifying | | | |
| recovering | | | | | recovering |
| paused | | | | | paused |
| interrupted | | interrupted | | | |
| completed | verified | completed | verified | succeeded | completed |
| failed | failed | failed | failed | failed | failed |
| blocked | blocked, rejected, expired | | | blocked | |
| cancelled | cancelled | cancelled | | cancelled | cancelled |
| unconfirmed | | | | unknown | |
| previewed | preview | | | | |
| skipped | | | skipped | | |

Every value of every vocabulary appears exactly once (tested). The mapping is **many-to-one** for V1 (`rejected`,
`expired` and `blocked` are one state; *why* it was refused is evidence, not state) and one-to-one elsewhere. There is
no reverse mapping in unit 1: nothing writes a `State` to disk, so the stored strings stay exactly as they are
(MIGRATION_STRATEGY §2).

### 2.2 What the mapping exposes (findings, not changed in unit 1)

Each is today's behaviour, kept unchanged; each is a candidate for a later, separately approved unit.

1. **A dry run of a stored task is stored as `cancelled`** (`orchestrator.py:349-351`), so V2 cannot tell a preview
   from a stop. V1 has `preview` (→ previewed); V2 should gain it in a schema change, not before.
2. **"Dictation is on" stores `completed` with steps not run** (`orchestrator.py:337-340`): the task is `completed`
   while later steps never ran. The spoken reply says so; the stored state over-claims.
3. **`Outcome.UNKNOWN` is stored as `failed`** (`orchestrator.py:314-317`), and the step stays `running` ("may have
   happened"). The lifecycle keeps them apart (`unconfirmed` vs `failed`); V2 has no word for it.
4. **`Outcome.BLOCKED` covers dry runs too**: `classify` puts evidence "dry run" in `_NOT_RUN` (`contracts.py:67`),
   so a preview record classifies as blocked. `last_failure` skips dry runs by evidence (`audit.py:95`). In
   lifecycle terms a preview is `previewed`; the record-level split needs the evidence, which is why `classify`
   stays where it is in unit 1.
5. **Two definitions of "done" for an audit record.** `recall` lists records with `verified is True` and not
   `dry_run` (`recall.py:64`); `classify` says SUCCEEDED only if, in addition, the approval was not pending,
   cancelled, rejected or expired and the evidence is not a not-run code (`contracts.py:515-528`). Every writer seen
   writes `verified=True` only after a passed check (`runtime.py:704`; `ptt.py:618-629`; `actorschedules.py:320-324`;
   `forms.py:699-709`), so the two agree on records the code writes, but nothing enforces it. Unit 1 names recall's
   rule (`record_completed`) and keeps it exactly; making the two one rule is a later unit with its own tests.
6. **V5 never uses `interrupted`**: the autopilot keeps `KEPT` states across a restart (`autopilot.py:95`) and
   reconciles in-flight rounds from the task store (`autopilot.py:395-420`, `inspect`), so its "held after restart" is
   `running`/`waiting`/`paused` + `inflight`. This is deliberate and stays.

### 2.3 Directive states that are not states yet

| Directive §6 | Why not a state in unit 1 | When it becomes one |
|---|---|---|
| VALIDATING | validation happens before a stored task exists (`orchestrator.start` validates, then `create`s, `orchestrator.py:205-215`); nothing is ever observed in it | when validation becomes asynchronous (a model call) and must survive a restart |
| PLANNING | V5's `created → planned` is the planning interval; no other vocabulary has it | with `GoalSpec`, if a plan is stored before it is checked |
| TIMED_OUT | a time-out is a **failure class** (`recovery.TIMED_OUT`, `recovery.py:30`), and its outcome is `unconfirmed`: "it ran past its time limit, so it may have started" (`recovery.py:40`). Making it a state would invite a retry the code deliberately refuses (`runtime.py:689-690`) | not planned; it stays a failure class carried as evidence |
| FINALIZING | cleanup after completion (agent-job leftovers, `agentjobs`) does not change a task's outcome; S2 made answers survive cleanup | when a durable job runs cleanup that can fail after a verified result (RECOVERY_MODEL §3) |

## 3. Allowed transitions

A transition is (from, to) at one **level**: `task` (V1, V2, V5 mapped) or `step` (V3 mapped). Writing the same state
again is always allowed (a re-save: `orchestrator.prepared` does `move(task, task.status)`, `orchestrator.py:253`).

### 3.1 Task level

| From | Allowed to | Evidence (observed count, or the code) |
|---|---|---|
| created | ready, paused, failed, blocked, cancelled, interrupted | V2 created→planned 128; V5 created→paused 20, →planned 91; restart: `interrupt_open` over `OPEN` |
| ready | running, waiting_approval, completed, failed, blocked, cancelled, previewed, interrupted, paused | V2 planned→running 128; V1 planned→verified 1030, →awaiting_confirmation 78, →blocked 15, →failed 18, →cancelled 4; →preview `runtime.py:589`; V5 planned→failed 1; →interrupted `orchestrator.py:280-285` |
| waiting_approval | running, recovering, paused, completed, failed, blocked, cancelled, interrupted | V2 →running 38, →cancelled 7, →interrupted 3; V1 →verified 33, →rejected 12, →failed 9, →blocked 7, →expired 1, →cancelled 1; V5 waiting→recovering 8, →paused 1 |
| running | verifying, waiting_approval, recovering, paused, completed, failed, cancelled, interrupted | V2 →verifying 247, →completed 12, →failed 11, →interrupted 1; →awaiting_approval `orchestrator.still_waiting` (`:409`); V5 →completed 40, →waiting 34, →recovering 14, →failed 12, →paused 8, →cancelled 2 |
| verifying | running, waiting_approval, completed, failed, cancelled, interrupted | V2 →running 101, →awaiting_approval 62, →completed 51, →failed 23, →interrupted 5, →cancelled 5 |
| recovering | running, waiting_approval, paused, failed, cancelled, interrupted | V5 →running 13, →failed 9 |
| paused | running, recovering, waiting_approval, cancelled, interrupted | V5 →running 12, →cancelled 4 |
| interrupted | ready, running, failed, cancelled *(resume)* | V2 →running 10, →cancelled 6 (budget spent on resume, `orchestrator.py:229`) |
| failed | ready, running, failed, cancelled, interrupted *(resume)* | V2 failed→running 4 (resume from the failed step) |
| completed, blocked, cancelled, unconfirmed, previewed, skipped | none | |

Every live state may become `interrupted` (what `interrupt_open` does at start for V2; tested as an invariant).

### 3.2 Resume edges

Transitions out of `interrupted` and `failed` are **resume edges**: only "resume the task" makes them, after
`orchestrator.resumable` re-checks every stored spec against the registry (`orchestrator.py:218-235`), a long task's
budget, and a fresh approve of the resume question (tier 3 for forgetting, `CONFIRM_SECONDS` 30 s, `ptt.py:119`).
A step left `running` is "may have happened" and is checked before anything goes on (`longtask.py:198-200`).
`lifecycle_states.RESUME_FROM` names the two states; a writer that enforces transitions (a later unit) must require
the resume context for these edges.

### 3.3 Step level

| From | Allowed to | Evidence |
|---|---|---|
| ready (pending) | running, completed, failed, skipped | →running 272; →skipped 3 (dry run, `orchestrator.py:308-313`); →completed: a restart's check found it done (`longtask.go_on`, `:357`) |
| running | ready, completed, failed, skipped | →verified 168; →pending 62 (asked for approval and not yet granted, `orchestrator.py:323`, `:408`); →failed 29; →skipped 5 |
| failed | running, completed, skipped | →running 2 (resume); →verified 1 (found after a restart) |
| completed, skipped | none | |

A step goes back from `running` to `ready` only when its approval was asked and not (yet) granted: the action did not
run (`orchestrator.still_waiting`, `:403-409`). A conformance test records every transition the code makes while the
orchestrator, long-task, task-approval, step-token and autonomy tests run, and fails on any not in these tables.

## 4. Observed transitions (the evidence for §3)

Recorder over `test_orchestrator test_longtask test_supervise test_task_approvals test_autonomy test_step_tokens
test_m2 test_engine test_action_specs test_prepared_specs test_reliability test_observed test_schedules
test_form_submit`, calls from `src/voice_os/` only: **356 tests ran, 0 failures, 0 errors**. One observed V2
transition, `completed → running` (1), comes from `test_supervise.test_the_retry_cap_is_kept_with_the_task_across_its_continuations`,
which appends steps to a finished task and calls `orchestrator.run` on it directly (`tests/test_supervise.py:335-348`);
no production path does that (`resumable` offers only interrupted, failed or waiting tasks), so it is **not** an
allowed transition and that test file is left out of the conformance test. Without test_supervise, every observed
transition is in §3.

## 5. Durability, retry, cancellation and recovery semantics

| Rule | Today (evidence) | Specified |
|---|---|---|
| Entering `running` is durable before any effect | the step is marked running with its spec stored before it runs (`orchestrator._attempt`, `:361-362`; `approving`, `:392-401`); every `move` writes at once (`TaskStore.move` → `_save`) | required for every writer; a crash then leaves "may have happened", never "not started" |
| Entering `waiting_approval`, `interrupted` and every settled state is durable | each `move` is one SQLite write (`taskstore.py:271-277`) | required |
| `verifying` and re-saves need not be durable | written today; harmless | allowed to batch later |
| Retry | only an idempotent step of tier ≤ 1 (`runtime.py:689-690`); class budgets (`recovery.WAITS`, `MAX_RECOVERIES = 3`); never `unconfirmed`, `blocked` or `cancelled` | unchanged; `recovering` is the state while a budgeted try again waits |
| Cancellation | Stop cancels the token, every waiting approval and the orchestrator's wait (`ptt.py:1070-1104`); the task becomes `cancelled`, the step `failed` (`orchestrator.py:318-321`) | unchanged; process termination is **not** rollback: the step's effect is whatever its records show |
| External side effects after a restart | never re-run blindly: a step left `running` is checked (`longtask`), a found effect is `skipped` with a "found" confirmation (`taskstore.CONFIRMED`) | unchanged; RECOVERY_MODEL.md |
| Completed results survive cleanup | agent answers saved before cleanup (S2) | `completed` is settled: no later cleanup failure may move it |

## 6. What unit 1 implements, and what it leaves

Implements (`lifecycle_states.py`, no `voice_os` import): `State`; `LIVE`, `RESUMABLE`, `NOT_ACHIEVED`, `SETTLED`,
`RESUME_FROM`; the five mapping tables (`RUNTIME_TASK`, `STORED_TASK`, `STORED_STEP`, `OUTCOME`, `AUTOPILOT`);
`TASK_TRANSITIONS`, `STEP_TRANSITIONS`, `can_move`; `names(vocabulary, states)`; `record_completed(record)`.
Adopted by `taskstore` (`STATUSES`, `OPEN`, `STEP_STATES`, the resumable statuses), `audit.last_failure`, `recall`.

Leaves for later units, each separately approved: enforcing transitions in `TaskStore.move` (a refused write is a
behaviour change); a V2 `previewed` status (schema 5); one rule for "done" shared by `classify` and `recall`
(§2.2.5); adopting the vocabulary in `runtime`, `orchestrator`, `autopilot`, `ptt` (budgets apply).
