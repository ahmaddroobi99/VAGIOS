# Execution state machine (Phase B)

**Code described:** `5f3afbf`; line numbers at that commit. **Written:** 2026-11-11 by Claude Code. This document is
the specification of Phase C unit 1 (`src/voice_os/lifecycle_states.py`, ADR-0004). What it says about today's
transitions was **read and observed**: every allowed move cites a line of code that makes it (§3), and a scratch recorder wrapped `TaskStore.move`, `TaskStore.mark_step` and
the `status`/`state` attributes of `task.Task` and `autopilot.Session`, counted only calls made from
`src/voice_os/` (not from test fixtures), and ran 14 existing test modules (356 tests, 0 failed; the counts are in
§4). The recorder lived in the session scratchpad; the committed equivalent is the conformance test in
`tests/test_lifecycle_states.py`. Revised after the independent review of 2026-11-11 (round 1): one missing move
added (a resume with nothing left completes, §3.2), moves with no writer removed, finding 7 added. Revised again
after round 2: two removals restored (step failed → skipped, task recovering → paused), every refused move driven, and
`Task.status` given a level of its own (finding 8).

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
- `SETTLED` = the seven settled states: **at the task and step levels** no transition leaves them except a
  **resume** out of `failed` (§3.2). At the command level a `verified` `Task.status` is its last step's, and the
  command's next step goes on from it (§3.0, finding 8), so the rule does not hold there.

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
7. **A resume or a retry can store `completed` over a step that "may have happened".** When the step a restart cut
   off cannot be checked, `plan_resume` leaves it to the person ("I cannot check it … check it yourself",
   `Resumption(index + 1, index, False, …)`, `longtask.py:166`); after the approve, `go_on` marks it `skipped` and, if
   it was the last step, stores the task `completed` ("Nothing else was left to run", `longtask.py:357`, `:362-364`).
   "Retry the failed step" does the same for a failed step whose checkpoint is not failed or blocked (for example one
   that wrote no record): `Supervisor.check` cannot tell, returns the same skip (`supervise.py:383-384`), and `go_on`
   moves the step `failed → skipped` and, when it was the last step, the task `failed → completed`
   (`RetryOfAStepThatMayHaveHappenedTests`). When the check found the step done (`longtask.py:162`,
   `supervise.py:372-373`), `completed` is proved. In the other cases the stored state claims more than was verified
   (same family as finding 2); the spoken question said so, the stored status does not. Kept unchanged; the moves are
   allowed because the code makes them (reviews of 2026-11-11, rounds 1 and 2).
8. **`Task.status` "verified" is the last step's, not the command's.** A planned command of several steps
   (`installcap.py:98-131`: install an add-on, then open GitHub) runs its steps in one loop (`runtime.py:548-552`), and
   each step sets `Task.status` again: `verified` after step 1 becomes `failed`, `cancelled`, `blocked` or
   `awaiting_confirmation` at step 2 (seen in `tests/test_cancel_safety.py:238-251`, `:254-280`). So V1 is checked at a
   level of its own, `command`, where `completed` is not settled; mapped onto the task level it would look like a
   finished task starting again. Found in review round 2 by driving the runtime's two-step tests under the recorder.

### 2.3 Directive states that are not states yet

| Directive §6 | Why not a state in unit 1 | When it becomes one |
|---|---|---|
| VALIDATING | validation happens before a stored task exists (`orchestrator.start` validates, then `create`s, `orchestrator.py:205-215`); nothing is ever observed in it | when validation becomes asynchronous (a model call) and must survive a restart |
| PLANNING | V5's `created → planned` is the planning interval; no other vocabulary has it | with `GoalSpec`, if a plan is stored before it is checked |
| TIMED_OUT | a time-out is a **failure class** (`recovery.TIMED_OUT`, `recovery.py:30`), and its outcome is `unconfirmed`: "it ran past its time limit, so it may have started" (`recovery.py:40`). Making it a state would invite a retry the code deliberately refuses (`runtime.py:689-690`) | not planned; it stays a failure class carried as evidence |
| FINALIZING | cleanup after completion (agent-job leftovers, `agentjobs`) does not change a task's outcome; S2 made answers survive cleanup | when a durable job runs cleanup that can fail after a verified result (RECOVERY_MODEL §3) |

## 3. Allowed transitions

A transition is (from, to) at one **level**: `command` (V1, a planned command's `Task.status`), `task` (V2 and V5
mapped) or `step` (V3 mapped). Writing the same state again is always allowed (a re-save: `orchestrator.prepared`
does `move(task, task.status)`, `orchestrator.py:253`). Every allowed move names a line that makes it (at `5f3afbf`); a
move no code makes is not allowed, even if it looks harmless. Observed counts are from the recorder runs (§4); "drop"
is `autopilot.Autopilot.drop` (`autopilot.py:272-277`), which cancels a plan in any state but completed or failed.

### 3.0 Command level (V1)

| From | Allowed to | The code that makes each move |
|---|---|---|
| ready (planned) | waiting_approval, completed, failed, blocked, cancelled, previewed | asks `runtime.py:637` (78); verified `:699` (1030); failed `:612`/`:708` (18); blocked `:383`/`:389`/`:559`/`:566`/`:581`/`:594`/`:601`/`:619` (15); stopped `:476` (`_stopped`) (4); dry run `:589` |
| waiting_approval | completed, failed, blocked, cancelled | approved and run `:699` via `runtime.approve` `:515-520` (33); failed `:708` (9); expired `:498`, no longer valid `:506` (blocked), rejected `:536` (20); stopped `:476`, dropped by the broker `:901` (`_dropped` acts only on the waiting step, set at `:637-638`) (1) |
| completed (verified) | waiting_approval, failed, blocked, cancelled | the command's next step (`runtime.py:548-552`; finding 8): failed and cancelled seen once each (`test_cancel_safety`), asks and blocked by the same `_begin_step` lines as above |
| failed, blocked, cancelled, previewed | none | the loop stops at the first step that is not verified (`runtime.py:551-552`) |

### 3.1 Task level (V2, V5)

| From | Allowed to | The code that makes each move (observed count where seen) |
|---|---|---|
| created | ready, paused, cancelled, interrupted | ready: V2 `orchestrator.py:215` (128), V5 `autopilot.py:618` (91); paused: V5 restore `autopilot.py:357` (20); cancelled: drop `autopilot.py:276-277`; interrupted: `interrupt_open` (`taskstore.py:363-374`) over `OPEN` |
| ready | running, failed, cancelled, interrupted | running: `orchestrator.py:361` (128), `autopilot.py:650` (90); V5 failed `autopilot.py:620` (1); cancelled: drop; interrupted `orchestrator.py:280`/`:285`, `interrupt_open` |
| waiting_approval | running, recovering, paused, completed, failed, cancelled, interrupted | running: `orchestrator.py:400` (38), `autopilot.py:678` (11); recovering `autopilot.py:742`→`:765` (8); paused `autopilot.py:740`→`:751` (1); completed: a resume with nothing left `longtask.py:362-364`; **failed, direct call only:** `orchestrator.after_approval` `:434` when `approving()` did not come first (the actor always calls it first, `ptt.py:556`/`:1177`; the same call's step move is pending → failed, `:433`); cancelled `orchestrator.py:475`, drop (7); interrupted `interrupt_open` (3), `orchestrator.py:280` |
| running | verifying, waiting_approval, recovering, paused, completed, failed, cancelled, interrupted | verifying `orchestrator.py:372` (247); waiting `orchestrator.py:409`, `autopilot.py:687` (34); recovering `autopilot.py:765` (14); paused `autopilot.py:657` (8); completed `orchestrator.py:339`/`:425`, `autopilot.py:934` (12 + 40); failed `autopilot.py:934` (12 + 11); cancelled `autopilot.py:653` (2); interrupted `interrupt_open` (1) |
| verifying | running, waiting_approval, completed, failed, cancelled, interrupted | running `orchestrator.py:361` (101); waiting `:324` (62); completed `:352` (51); failed `:316`/`:331`/`:344` (23); cancelled `:320`/`:350` (5); interrupted `interrupt_open` (5) |
| recovering | running, paused, failed, cancelled | running `autopilot.py:650` (13); paused: the person paused during the failed round, `_absorb` returns at `:742` after `_recover` set recovering (`:765`), then `:656-657` → `_hold` `:751` (`PauseDuringARecoveryTests`); failed `autopilot.py:934` (9); cancelled: drop |
| paused | running, cancelled | running `autopilot.py:484`/`:650` (12); cancelled: drop, `autopilot.py:1011` (4) |
| interrupted | running, cancelled, completed *(resume)* | running `orchestrator.py:361` (10); cancelled by a spent budget `orchestrator.py:229`/`:272` (6); completed `longtask.py:362-364` |
| failed | running, cancelled, completed, interrupted *(resume)* | running `orchestrator.py:361` (4); cancelled `orchestrator.py:229`/`:272`; completed `longtask.py:362-364` (a resume, or a retry: `supervise.py:383-384`); interrupted: held again at the resumed run's first check `orchestrator.py:278-285` |
| completed, blocked, cancelled, unconfirmed, previewed, skipped | none | |

Not allowed (tested as refused), each with how it was looked for:

| Move | Why it is refused |
|---|---|
| created → failed, blocked | V2 makes `created` only to move it to planned at once (`orchestrator.py:213-215`); V5 leaves it only by planning, restore or drop; neither V2 nor V5 has a `blocked` status. Driven: autopilot start, restore and drop (scratch drives i–iii, §4) |
| ready → waiting_approval, completed, blocked, previewed; waiting_approval → blocked | no V2 or V5 writer; `Task.status` makes them, at the command level (§3.0). (waiting_approval → failed is allowed at the task level too, as a direct-call-only move, see above) |
| ready → paused | V5's confirm path runs `_run`, which sets running (`autopilot.py:650`) before it can hold. Driven: autonomy "plan", Pause before approve (scratch drive i): ready → running → paused |
| recovering → waiting_approval, interrupted | a recovery that goes on sets running first (`autopilot.py:678`); V5 never uses interrupted (finding 6). Driven: a failed round, then a round that asks approval (drive ii): recovering → running → waiting |
| paused → recovering, waiting_approval, interrupted | "continue the plan" goes through `_go_on`, which sets running (`autopilot.py:484`). Driven: held round restored and continued, crash in flight restored (drives iii-a, iii-b) |
| interrupted → ready, failed; failed → ready | `planned` is written only at start (`orchestrator.py:215`); the time limit at the resumed run's first check cannot have passed (`orchestrator.py:275-277`, `began` is set just before). Driven: every resume and retry test in test_longtask, test_resume, test_supervise (broad run, §4) |

Every *stored* open task (`taskstore.OPEN`: created, ready, waiting_approval, running, verifying) may become
`interrupted`; that is what `interrupt_open` does at start (tested). The autopilot's `recovering` and `paused` are not
stored task statuses and never become `interrupted` (finding 6).

### 3.2 Resume edges

Transitions out of `interrupted` and `failed` are **resume edges**: only "resume the task" or "retry the failed step"
makes them, after `orchestrator.resumable` re-checks every stored spec against the registry
(`orchestrator.py:218-235`), a long task's budget, and a fresh approve of the question (`CONFIRM_SECONDS` 30 s,
`ptt.py:119`). A step left `running` is "may have happened" and is checked before anything goes on
(`longtask.py:198-200`). A resume or retry whose remaining steps are all skipped ends at once: the task becomes
`completed` from `interrupted`, `failed` or `waiting_approval` without running anything (`longtask.go_on`,
`longtask.py:362-364`; finding 7). `lifecycle_states.RESUME_FROM` names the two states; a writer that enforces
transitions (a later unit) must require the resume context for these edges, including the move to `completed`.

Which table a writer checks against is given by `lifecycle_states.level_of(vocabulary)`: `RUNTIME_TASK` → command,
`STORED_TASK` and `AUTOPILOT` → task, `STORED_STEP` → step; `OUTCOME` has no level (an outcome is read from a step's
records and has no moves of its own). The conformance recorder uses it, so a writer cannot pick the wrong table.

### 3.3 Step level (V3)

| From | Allowed to | The code that makes each move |
|---|---|---|
| ready (pending) | running, completed, failed, skipped | running `orchestrator.py:362` (272); skipped after a rejection `orchestrator.py:482` (3); **direct call only:** `orchestrator.after_approval` marks verified (`:423`) or failed (`:433`), and the actor always marks the step running first (`ptt.py:556`/`:1177`); seen once, from `tests/test_orchestrator.py:96` |
| running | ready, completed, failed, skipped | ready: asked for approval and not granted, so it did not run `orchestrator.py:323`/`:408` (62); completed `:347`/`:423` (168); failed `:319`/`:330`/`:343` (29); skipped by a dry run `:310` or a resume `longtask.py:357` (5) |
| failed | running, completed, skipped | running: tried again `orchestrator.py:362` (2); "retry the failed step" (`Supervisor.retry`, `supervise.py:325-356`): completed when its check found the effect (`supervise.py:372-373`, mark "verified"), skipped when it could not tell (`supervise.py:383-384`, mark "skipped" by default, `longtask.py:82`), both applied at `longtask.py:357` |
| completed, skipped | none | |

The conformance test (`ConformanceTests` in `tests/test_lifecycle_states.py`) records every transition the code makes
while 181 tests run (six modules: orchestrator, long task, task approvals, step tokens, autonomy, supervise without one
test; and two two-step runtime tests of test_cancel_safety; about 24 s) and fails on any not in these tables.
`ResumeToTheEndTests`, `RetryOfAStepThatMayHaveHappenedTests` and `PauseDuringARecoveryTests` drive the three paths no
existing test reached.

## 4. Observed transitions (the evidence for §3)

First recorder (before the tables were written) over `test_orchestrator test_longtask test_supervise
test_task_approvals test_autonomy test_step_tokens test_m2 test_engine test_action_specs test_prepared_specs
test_reliability test_observed test_schedules test_form_submit`, calls from `src/voice_os/` only: **356 tests ran, 0
failures, 0 errors**. One observed V2 transition, `completed → running` (1), comes from
`test_supervise.test_the_retry_cap_is_kept_with_the_task_across_its_continuations`, which appends steps to a finished
task and calls `orchestrator.run` on it directly (`tests/test_supervise.py:335-348`); no production path does that
(`resumable` offers only interrupted, failed or waiting tasks), so it is **not** an allowed transition and that one
test (only) is left out of the conformance test.

Review round 2 re-examined every refused move by driving it (scratch scripts in the session scratchpad):

- **Broad run** of the final recorder over 28 modules (`test_action_specs test_aios test_autofix test_autonomy
  test_benchmark test_cancel_safety test_controls test_engine test_faults test_form_submit test_handsfree
  test_longtask test_m2 test_m3 test_m4 test_m5 test_m6 test_observed test_orchestrator test_phase7_flow
  test_prepared_specs test_reliability test_resume test_scenario test_schedules test_step_tokens test_supervise
  test_task_approvals`: retries, pause and resume, schedules firing, interrupt at start, approvals, dry runs). With
  the round-1 tables it found two more refused moves, V1 `verified → failed` and `verified → cancelled`
  (test_cancel_safety's two-step commands), which led to finding 8 and the command level.
- **Autopilot drives:** (i) autonomy "plan": Pause before approving, then continue; (ii) a round fails while the
  person pauses, then continue, a round that asks approval, then drop; (iii-a) a round held before a step, a new
  autopilot restores it and continues; (iii-b) a crash during a round, restored with the round in flight, asked,
  approved and continued. Seen: created → ready, paused; ready → running; running → paused, recovering, waiting,
  completed; recovering → running, failed, **paused**; paused → running; waiting → recovering. Nothing else.
- **Supervise drive:** a step that wrote no record, then "retry the failed step" and approve: step **failed →
  skipped**, task failed → completed when it was the last step.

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
`COMMAND_TRANSITIONS`, `TASK_TRANSITIONS`, `STEP_TRANSITIONS`, `can_move`, `level_of`; `names(vocabulary, states)`; `record_completed(record)`.
Adopted by `taskstore` (`STATUSES`, `OPEN`, `STEP_STATES`, the resumable statuses), `audit.last_failure`, `recall`.

Leaves for later units, each separately approved: enforcing transitions in `TaskStore.move` (done in unit 2, §7); a V2 `previewed` status (schema 5); one rule for "done" shared by `classify` and `recall`
(§2.2.5); adopting the vocabulary in `runtime`, `orchestrator`, `autopilot`, `ptt` (budgets apply).

## 7. What unit 2 enforces (branch `feat/lifecycle-enforce`, 2026-11-11)

`voice_os.taskstore` checks **every write of a stored task** against this document's tables, through
`lifecycle_states.level_of`: `STORED_TASK` → `TASK_TRANSITIONS` for the status, `STORED_STEP` → `STEP_TRANSITIONS` for
each step's state. The table is deterministic data in `lifecycle_states`; the store adds no move of its own.

| Write | Checked |
|---|---|
| `TaskStore.move` | the status, stored row → new |
| `TaskStore.mark_step` | the step's state, stored row → new; and the status the caller's copy holds |
| `TaskStore.checkpoint`, and the re-save `orchestrator.prepared` makes (`move(task, task.status)`) | the status and every step state the caller's copy holds, against the row |
| `TaskStore.create` | refused when the id is already stored (it would reset the task to `created`); reason `STORED` |
| `TaskStore.interrupt_open` (its SQL) | matches only `INTERRUPTIBLE`: the open statuses the task table lets become `interrupted`, derived from the table (equal to `OPEN` today, tested) |
| `set_budget`, `confirm`, `forget`, trimming | no lifecycle state; unchanged, but written in the same kind of transaction |

**Atomic.** Check and write are one SQLite transaction: `BEGIN IMMEDIATE` (the write lock is taken before the row is
read), the stored `status` and `step_states` read, the move checked **from the stored row, never from the caller's
copy**, then `UPDATE … WHERE id = ? AND status = ? AND step_states = ?` with the row count verified (1, or the reason
`CHANGED`). The row-count check is **defensive only** (belt and braces): `BEGIN IMMEDIATE` already holds the write lock
between the read and the `UPDATE`, so no test reaches `CHANGED` (the independent review's mutation removing the branch
survived the tests); it is not tested behaviour. An in-process lock serialises the in-memory store's one shared connection. Tested with a second connection
holding the file's lock while a move waits (the move then sees the other writer's `cancelled` and is refused), and
with two connections and two threads racing `completed` against `cancelled` (15 rounds each: exactly one wins).

**Resume edges.** A move out of `interrupted` or `failed` (`RESUME_FROM`), at the task or the step level, other than to
`cancelled`, is allowed only inside `TaskStore.resuming(task_id)`, which `LongTasks.go_on` holds while it marks the
skipped step, completes the task or runs it on (that is where "resume the task" and "retry the failed step" go after
their approve, §3.2). Cancelling an interrupted or failed task needs no resume (`ptt` "cancel the task", a spent budget
in `orchestrator.resumable`).

**Idempotency.** Writing the state the row already has is **no move**: allowed from every state, settled ones
included, and the row's other fields (screen, specs, checkpoints) are written as given (`prepared` relies on it). So
a retried `move`, `mark_step` or `checkpoint` of the same values leaves the same row, and a stale copy repeating a
move another copy already made is a no-op. `confirm` was already keyed by (task, step). What a same-state write does
**not** check: the goal, the steps' words, tiers, specs and checkpoints are written as given. One structural rule is
checked: a **settled** row (`completed`, `failed`, `cancelled`) keeps its number of steps (reason `STEPS_CHANGED`;
its step states are compared one for one, `zip(strict=True)`), so steps cannot be appended to or dropped from a finished
task. An open row may still be written whole (its new steps start pending and are checked when they move); no
production path changes a task's steps, and the recorder runs show no refusal from `src/` with this rule.

**Rejection.** A refused write writes nothing and leaves the caller's object as it was. It is logged on stderr as one
line, as the stores log their errors (`taskstore: refused task <id>: <from> -> <to> (<level> level): <reason>`; ids
and stored words only, never the goal), kept in `TaskStore.refusals` (last 20), and raised as
`taskstore.TransitionRefused` (a `ValueError`, what `move` already raised for a word that is no status) carrying a
frozen `taskstore.Refusal(task_id, level, from_state, to_state, reason, index)`. Reasons: `NOT_ALLOWED` (the table),
`NOT_A_RESUME`, `UNKNOWN` (a stored word this Voice OS does not know), `CHANGED` (defensive only), `STORED`,
`STEPS_CHANGED`. **No caller catches it**: the run stops at the refused write, so nothing more of that task runs
(tested: a task cancelled by another writer while its step ran stops before its next step). No caller's reply text was
changed. What a person gets on a refusal, by path (read from the code; no path the suite reaches makes a refused write):

| Path | What the person gets |
|---|---|
| Push-to-talk button (`panel._worker`, `panel.py:965-967`) | nothing spoken; the window's idle line shows "That did not finish." (with "The microphone is off.") |
| Hands-free (`panel._hands_free_act`, `panel.py:1230-1231`) | nothing spoken and nothing shown beyond the resting line; the exception is printed on stderr |
| A schedule firing (`actorschedules.py:183-184`) | the schedule is recorded `FAILED` (`TransitionRefused`) and the window says "Scheduled: <what>. That did not finish." (schedules run single commands through `runtime`, which writes no stored task, so this is not expected to happen) |

**Known limit: a round id already stored.** `Autopilot.save` swallows an `OSError` (`autopilot.py:311-314`, disk full
or a permission error). If a round was stored after the last save that worked and Voice OS then restarts, the restored
plan counts fewer rounds than the task store holds, and its next round's id (`<plan>-<n>`) is one already stored:
`create` refuses it (`STORED`) instead of overwriting that round's row, its budget and its confirmations. Driven by
`CancelTaskTests.test_a_round_id_already_stored_*` (`tests/test_task_approvals.py`):

- the first "continue the plan" after that restart is refused, and nothing runs;
- the refused round was counted and saved before it started (`autopilot.py:674-680`), so **saying "continue the plan"
  again** (in the same session or after another restart) goes on with a new round id, and the step that never ran
  runs then, once, after its own approve;
- if the plan file still cannot be written, each restart repeats that one refusal; **"cancel the task"** drops the plan
  and its file, and nothing of it runs. The stored round the plan lost count of stays `failed`, and "resume the task"
  then offers it on its own behind its approve, as for any failed task (unchanged behaviour).

Plan ids are `uuid4` and the limit needs a failed save followed by a restart. Making the round id skip ids already
stored belongs to a later unit (`autopilot.py` is at its line budget).

**Stored data.** No schema change. Rows in states the tables cannot move out of (`completed`, `cancelled`) or with a
word this Voice OS does not know load, list, are offered or not by `resumable`, are forgotten and trimmed exactly as
before; only a move out of them is refused. A row that is missing (forgotten while its task ran) is written again by
the next write, as before: there is no stored state to move from. A damaged `step_states` list is not checked step by
step.

**Evidence.** Before the change a scratch recorder over 30 modules (651 tests) saw no refused move from `src/` and
only test fixtures writing moves no code makes (created → running/failed/completed/awaiting_approval, completed →
interrupted, completed → running in `test_the_retry_cap_is_kept_with_the_task_across_its_continuations`). Those fixtures
now move by allowed paths; that one test now holds its task before step 3 ("pause the task") and continues it inside
`resuming`, its assertions on the continuation unchanged; `ConformanceTests` leaves no test out. Commands and counts:
`docs/log.d/2026-11-11-lifecycle-enforce.testlog.md`.

Not enforced by unit 2: the command level (`Task.status`, in memory in `runtime`) and the autopilot's `Session.state`
(in memory and `state/autopilot.json`, not the task store); both stay under the conformance recorder.
