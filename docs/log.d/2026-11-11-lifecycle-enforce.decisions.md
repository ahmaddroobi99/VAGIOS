# Decisions: GIOS Phase C unit 2, lifecycle enforcement in the task store (branch feat/lifecycle-enforce, 2026-11-11)

Per-batch entry file (instead of editing docs/DECISIONS.md). Approved by Ahmad 2026-11-11. Times are the git commit
times of the change each entry records (`git log --format=%cI`, UTC-7). Specification: EXECUTION_STATE_MACHINE §7.

## 2026-11-11 15:49 — Every write of a stored task is checked, not only `move`

- **Decision:** `move`, `mark_step`, `checkpoint`, the re-save `orchestrator.prepared` makes, and `create` all go
  through one checked write. The status and every step state the caller's copy holds are checked against the
  **stored row** (not the copy) with `lifecycle_states.can_move` at the level `level_of` gives
  (`STORED_TASK` → task, `STORED_STEP` → step). `interrupt_open` matches `INTERRUPTIBLE`, derived from the table
  (equal to `OPEN`).
- **Alternatives:** check only `move`/`mark_step` from the copy's own status (a whole-row write from a stale copy would
  still overwrite a status another writer set, e.g. un-cancel a task); a status column trigger in SQLite (a schema
  change, ADR-0009, for no gain).
- **Evidence:** `StaleObjectTests`; mutation "no check" fails 99 tests of the new file.

## 2026-11-11 15:49 — Check and write in one `BEGIN IMMEDIATE` transaction

- **Decision:** `_transaction()` takes the write lock first, reads `status`/`step_states`, checks, then
  `UPDATE … WHERE id = ? AND status = ? AND step_states = ?` and verifies the row count (reason `CHANGED` otherwise).
  An `RLock` serialises the in-memory store's single shared connection. The other writes (`set_budget`, `confirm`,
  `forget`, trimming, `interrupt_open`) use the same transaction helper.
- **Alternatives:** optimistic `WHERE status = ?` without the immediate lock (correct too, but a lost race would read
  as `CHANGED` rather than as the real from-state); a process-wide lock only (no help across processes).
- **Evidence:** `ConcurrencyTests` (a second connection holding the lock; two connections and two threads racing,
  15 rounds each); mutation "no immediate transaction" fails 5 tests.

## 2026-11-11 15:49 — Resume edges need `TaskStore.resuming`

- **Decision:** a move out of `interrupted`/`failed` other than to `cancelled`, task or step level, is allowed only
  inside `resuming(task_id)`; `LongTasks.go_on` (where both "resume the task" and "retry the failed step" go after
  their approve) holds it. EXECUTION_STATE_MACHINE §3.2 asked the enforcing unit for this.
- **Alternatives:** table only (a stale or wrong caller could restart a failed task outside an approved resume).
- **Evidence:** scratch recorder before the change: no resume edge made from `src/` outside `go_on`; `ResumeTests`;
  mutation "no resume rule" fails 9 tests.

## 2026-11-11 15:49 — Same state again is a no-op for the lifecycle

- **Decision:** writing the state the row already has is no move, from every state including settled ones; the row's
  other fields are written as given (`prepared` re-saves specs that way). A retried move/mark/checkpoint of the same
  values leaves the same row; a stale copy repeating a move already made is a no-op.

## 2026-11-11 15:49 — Rejection: structured, logged, raised, not caught

- **Decision:** frozen `Refusal(task_id, level, from_state, to_state, reason, index)`; `TransitionRefused(ValueError)`
  carries it. Logged as one stderr line (`taskstore: refused …`, ids and stored words only), as the other stores log
  their errors, and kept in `TaskStore.refusals` (last 20). No caller catches it, so a run stops at the refused write
  and nothing more of that task runs. No caller's reply text was changed; a person would hear the window's existing
  "That did not finish." (`panel._worker`). No path the full suite reaches makes a refused write.
- **Alternatives:** log and drop the write while the caller goes on (the reply never changes, but a cancelled task
  would go on running steps with effects); catch in each caller and say a new line (a reply change: needs Ahmad).
- **Open for Ahmad:** whether a refused write should get a spoken line of its own instead of "That did not finish."
  (a new reply; not done).
- The audit log (`state/audit.jsonl`) is not written: the task store holds no audit log, and giving it one means
  changing `ptt.py`, which this unit does not touch.

## 2026-11-11 15:49 — `create` over a stored id is refused

- **Decision:** reason `STORED`; replacing the row would reset a stored task to `created` and erase its history.
- **Evidence:** scratch recorder: no `create` over an existing id in 651 tests. **Risk named:** an autopilot round
  id (`<plan>-<n>`) would repeat only if `state/autopilot.json` failed to save before a crash; that round would then
  stop with the refusal instead of overwriting the older round's row.

## 2026-11-11 15:46 — Fixtures and the one excluded test

- Test fixtures that wrote moves no code makes now move by allowed paths (`planned` before `running`/`failed`, the
  window's Pause for an interrupted task with a pending step, `_walk` in test_lifecycle_states). No assertion changed
  except as follows.
- `test_supervise.test_the_retry_cap_is_kept_with_the_task_across_its_continuations`: enforcement breaks it (it moved a
  completed task back to running by appending steps). Its setup now runs all four steps with the task held before step
  3 and continues it inside `resuming`, as a resume does. Its first check changed from `said.startswith("Done")` to the
  held run's reply and stored state, because the first run no longer completes; the assertions on the continuation
  (the reply, `2 * MAX_RECOVERIES + 1` runs) are unchanged. `ConformanceTests.LEFT_OUT` is now empty.

## No schema change

`SCHEMA` stays 4; no migration (ADR-0009 not triggered). `ptt.py` 1945 and `autopilot.py` 1092 lines, untouched.

## Review round 1 (lifecycle-enforce.review.json: approve, five should-fixes)

### 2026-11-11 16:11 — What a person gets on a refusal, stated per path (corrects the 15:49 entry)

- The 15:49 entry said a person "would hear" "That did not finish.". That is wrong for two of the three paths:
  - push-to-talk button (`panel.py:965-967`): nothing is spoken; the idle line shows "That did not finish. The
    microphone is off.";
  - hands-free (`panel.py:1230-1231`): nothing is spoken or shown beyond the resting line;
  - a schedule (`actorschedules.py:183-184`): recorded `FAILED` (`TransitionRefused`), and the window says
    "Scheduled: <what>. That did not finish.".
- No reply text changed, and no path the suite reaches makes a refused write. EXECUTION_STATE_MACHINE §7 has the table.

### 2026-11-11 16:10 — Known limit: a round id already stored, with its recovery verified

- `Autopilot.save` swallows an `OSError` (`autopilot.py:311-314`). After a failed save and a restart, the restored
  plan's next round id can already be stored, and `create` refuses it (`STORED`).
- **The review's premise was corrected by driving it.** The review expected the refusal at the same point every
  time. In fact the refused round was counted and saved before it started (`autopilot.py:674-680`), so asking
  "continue the plan" again (in the same session or after another restart) goes on with a new id. The step that never
  ran then runs once, after its own approve.
- Only when the plan file still cannot be written does each restart repeat the one refusal. "cancel the task" then
  drops the plan and its file.
- Side effect, unchanged behaviour: after that cancel, the stored round the plan lost count of stays `failed`, and
  "resume the task" offers it on its own behind its approve.
- Tests: `CancelTaskTests.test_a_round_id_already_stored_is_refused_once_and_the_plan_goes_on_when_asked_again` and
  `test_a_round_id_already_stored_ends_with_cancel_the_task`. These test no code change, so they passed when written.
- Skipping ids already stored is left to a later unit, because `autopilot.py` is at its budget.

### 2026-11-11 16:08 — A settled task keeps its number of steps

- **Decision:** a write to a row stored as `completed`, `failed` or `cancelled` that adds or drops steps is refused
  (`STEPS_CHANGED`). A settled row's step states are compared one for one (`zip(strict=True)`).
- An open row may still be written whole. This rule was not widened to open rows: no production path changes a
  task's steps, and the review asked for settled rows.
- What a same-state write still does not check (goal, step words, tiers, specs, checkpoints) is named in §7.
- **Evidence:** test-first (`a2243ca` failed 6 subtests before `f68ee71`). A `_refuse` recorder over 30 modules
  (695 tests) found no refusal from any test outside the deliberate ones in `test_taskstore_transitions` and the two
  round-id tests. Those two are counted again where `test_action_specs` and the conformance run of
  `test_lifecycle_states` re-run `test_task_approvals`.

### 2026-11-11 16:08 — `CHANGED` labelled defensive

- The rowcount branch is belt and braces under `BEGIN IMMEDIATE`. It is not tested behaviour; the review's mutation
  removing it survived the tests. Both the code comment and §7 now say so.
