# Execution state machine (Phase B)

**Code described:** `5f3afbf`; line numbers at that commit. **Written:** 2026-11-11 by Claude Code. This document is
the specification of Phase C unit 1 (`src/voice_os/lifecycle_states.py`, ADR-0004). What it says about today's
transitions was **read and observed**: every allowed move cites a line of code that makes it (§3), and a scratch recorder wrapped `TaskStore.move`, `TaskStore.mark_step` and
the `status`/`state` attributes of `task.Task` and `autopilot.Session`, counted only calls made from
`src/voice_os/` (not from test fixtures), and ran 14 existing test modules (356 tests, 0 failed; the counts are in
§4). The recorder lived in the session scratchpad; the committed equivalent is the conformance test in
`tests/test_lifecycle_states.py`. Revised after the independent review of 2026-11-11 (round 1): one missing move
added (a resume with nothing left completes, §3.2), moves with no writer removed, finding 7 added.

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
7. **A resume can store `completed` over a step that "may have happened".** When the step a restart cut off cannot
   be checked, `plan_resume` leaves it to the person ("I cannot check it … check it yourself",
   `Resumption(index + 1, index, False, …)`, `longtask.py:166`); after the approve, `go_on` marks it `skipped` and, if
   it was the last step, stores the task `completed` ("Nothing else was left to run", `longtask.py:357`, `:362-364`).
   The same happens when its check found it done (`longtask.py:162`), where `completed` is proved. In the first case
   the stored state claims more than was verified (same family as finding 2); the spoken question said so, the stored
   status does not. Kept unchanged; the transition `interrupted`/`failed` → `completed` is allowed because the code
   makes it (review of 2026-11-11, round 1).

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

Every allowed move names a line that makes it (at `5f3afbf`); a move no code makes is not allowed, even if it looks
harmless. Observed counts are from the recorder runs (§4); "drop" is `autopilot.Autopilot.drop`
(`autopilot.py:272-277`), which cancels a plan in any state but completed or failed.

| From | Allowed to | The code that makes each move (observed count where seen) |
|---|---|---|
| created | ready, paused, cancelled, interrupted | ready: V2 `orchestrator.py:215` (128), V5 `autopilot.py:618` (91); paused: V5 restore `autopilot.py:357` (20); cancelled: drop `autopilot.py:276-277`; interrupted: `interrupt_open` (`taskstore.py:363-374`) over `OPEN` |
| ready | running, waiting_approval, completed, failed, blocked, cancelled, previewed, interrupted | running: `orchestrator.py:361` (128), `autopilot.py:650` (90); V1 waiting `runtime.py:637` (78), completed `runtime.py:699` (1030), failed `runtime.py:612`/`:708` (18), blocked `runtime.py:559` etc. (15), cancelled `runtime.py:476`/`:901` (4), previewed `runtime.py:589`; V5 failed `autopilot.py:620` (1); interrupted `orchestrator.py:280`/`:285`, `interrupt_open` |
| waiting_approval | running, recovering, paused, completed, failed, blocked, cancelled, interrupted | running: `orchestrator.py:400` (38), `autopilot.py:678` (11); recovering `autopilot.py:742`→`:765` (8); paused `autopilot.py:740`→`:751` (1); completed: V1 `runtime.py:699` (33) and a resume with nothing left `longtask.py:362-364`; V1 failed `runtime.py:708` (9), blocked `runtime.py:498` expired / `:536` rejected / others (20); cancelled `orchestrator.py:475`, `runtime.py:476` (7 + 1); interrupted `interrupt_open` (3), `orchestrator.py:280` |
| running | verifying, waiting_approval, recovering, paused, completed, failed, cancelled, interrupted | verifying `orchestrator.py:372` (247); waiting `orchestrator.py:409`, `autopilot.py:687` (34); recovering `autopilot.py:765` (14); paused `autopilot.py:657` (8); completed `orchestrator.py:339`/`:425`, `autopilot.py:934` (12 + 40); failed `autopilot.py:934` (12 + 11); cancelled `autopilot.py:653` (2); interrupted `interrupt_open` (1) |
| verifying | running, waiting_approval, completed, failed, cancelled, interrupted | running `orchestrator.py:361` (101); waiting `:324` (62); completed `:352` (51); failed `:316`/`:331`/`:344` (23); cancelled `:320`/`:350` (5); interrupted `interrupt_open` (5) |
| recovering | running, failed, cancelled | running `autopilot.py:650` (13); failed `autopilot.py:934` (9); cancelled: drop |
| paused | running, cancelled | running `autopilot.py:484`/`:650` (12); cancelled: drop, `autopilot.py:1011` (4) |
| interrupted | running, cancelled, completed *(resume)* | running `orchestrator.py:361` (10); cancelled by a spent budget `orchestrator.py:229`/`:272` (6); completed `longtask.py:362-364` |
| failed | running, cancelled, completed, interrupted *(resume)* | running `orchestrator.py:361` (4); cancelled `orchestrator.py:229`/`:272`; completed `longtask.py:362-364`; interrupted: held again at the resumed run's first check `orchestrator.py:278-285` |
| completed, blocked, cancelled, unconfirmed, previewed, skipped | none | |

Removed after review round 1 (no writer at `5f3afbf`): created → failed, blocked; ready → paused; recovering → paused,
waiting_approval, interrupted; paused → recovering, waiting_approval, interrupted; interrupted → ready, failed; failed →
ready. Tested as refused.

Every *stored* open task (`taskstore.OPEN`: created, ready, waiting_approval, running, verifying) may become
`interrupted`; that is what `interrupt_open` does at start (tested). The autopilot's `recovering` and `paused` are not
stored task statuses and never become `interrupted` (finding 6).

### 3.2 Resume edges

Transitions out of `interrupted` and `failed` are **resume edges**: only "resume the task" makes them, after
`orchestrator.resumable` re-checks every stored spec against the registry (`orchestrator.py:218-235`), a long task's
budget, and a fresh approve of the resume question (tier 3 for forgetting, `CONFIRM_SECONDS` 30 s, `ptt.py:119`).
A step left `running` is "may have happened" and is checked before anything goes on (`longtask.py:198-200`).
A resume whose remaining steps are all skipped ends at once: the task becomes `completed` from `interrupted`,
`failed` or `waiting_approval` without running anything (`longtask.go_on`, `longtask.py:362-364`; finding 7).
`lifecycle_states.RESUME_FROM` names the two states; a writer that enforces transitions (a later unit) must require
the resume context for these edges, including the move to `completed`.

### 3.3 Step level

| From | Allowed to | The code that makes each move |
|---|---|---|
| ready (pending) | running, completed, skipped | running `orchestrator.py:362` (272); completed `orchestrator.after_approval` `:423` (the actor marks the step running first, `ptt.py:556`/`:1177`, so only a direct call makes this move; seen once, from `tests/test_orchestrator.py:96`); skipped after a rejection `orchestrator.py:482` (3) |
| running | ready, completed, failed, skipped | ready: asked for approval and not granted, so it did not run `orchestrator.py:323`/`:408` (62); completed `:347`/`:423` (168); failed `:319`/`:330`/`:343` (29); skipped by a dry run `:310` or a resume `longtask.py:357` (5) |
| failed | running, completed | running: tried again `orchestrator.py:362` (2); completed: a retry's check found the effect (`supervise.py:372-373` with mark "verified", applied at `longtask.py:357`) (1) |
| completed, skipped | none | |

Removed after review round 1: ready → failed, failed → skipped (no writer). The conformance test (`ConformanceTests` in
`tests/test_lifecycle_states.py`) records every transition the code makes while 179 tests of six modules run
(orchestrator, long task, task approvals, step tokens, autonomy, supervise without one test; about 23 s) and fails on
any not in these tables; `ResumeToTheEndTests` drives `go_on` to the "finish the task" end, which no existing test
reached.

## 4. Observed transitions (the evidence for §3)

Recorder over `test_orchestrator test_longtask test_supervise test_task_approvals test_autonomy test_step_tokens
test_m2 test_engine test_action_specs test_prepared_specs test_reliability test_observed test_schedules
test_form_submit`, calls from `src/voice_os/` only: **356 tests ran, 0 failures, 0 errors**. One observed V2
transition, `completed → running` (1), comes from `test_supervise.test_the_retry_cap_is_kept_with_the_task_across_its_continuations`,
which appends steps to a finished task and calls `orchestrator.run` on it directly (`tests/test_supervise.py:335-348`);
no production path does that (`resumable` offers only interrupted, failed or waiting tasks), so it is **not** an
allowed transition and that one test (only) is left out of the conformance test; the other 25 tests of test_supervise
run in it. Every other observed transition is in §3. The recorder never reached `longtask.py:362-364`; review round 1
found that move by reading the code, and `ResumeToTheEndTests` now drives it.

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
