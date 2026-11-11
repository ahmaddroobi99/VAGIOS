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
