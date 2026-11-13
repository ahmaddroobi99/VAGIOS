# Recovery model (Phase B)

**Code described:** `5f3afbf`. **Written:** 2026-11-11 by Claude Code. What exists is largely implemented and tested on
fakes (Phase 8 M8.3, Phase 11); this document states it as one model, maps it to the directive's §6–§7 requirements,
and names the gaps. **Nothing here is new code**, except that unit 1's states give the model its vocabulary.

## 1. Failure classes (exist)

`recovery.FAILURES` (`recovery.py:27-45`), kept in each step's checkpoint (`StepCheckpoint.failure`):

| Class | Lifecycle state of the step's outcome | Tried again? |
|---|---|---|
| `browser_not_running` | failed | once after 2 s, only for steps that start Firefox (`BROWSER_STARTS`) |
| `page_failed` | failed | once after 2 s |
| `network_down` | failed | 2, 4, 8 s (`WAITS`) |
| `timed_out` | **unconfirmed** ("may have started", `recovery.py:40`) | never |
| `may_have_happened` | unconfirmed | never |
| `not_run` | blocked | never |
| `stopped` | cancelled | never |
| `check_failed` | failed | never (its check found the effect absent; not a passing failure) |

Retries also require an idempotent step of tier ≤ 1 (`runtime.py:689-690`) and fit in `MAX_RECOVERIES = 3` per task in
one session. The budget only stops work; every try runs the same stored `ActionSpec` through the same checks.

## 2. Interrupted work (exists)

| Situation | What happens | Evidence |
|---|---|---|
| Exit or crash with a stored task open | at start every `LIVE` task becomes `interrupted` (`TaskStore.interrupt_open`, `taskstore.py:363-374`); nothing re-runs by itself | `test_longtask`, `test_orchestrator` |
| A step left `running` | "may have happened": a check of its effect runs before going on; found → `skipped` + `Confirmation(how="found")`; not found → asked again | `longtask.py:198-200`, `taskstore.CONFIRMED` |
| Resume | only by "resume the task" and a fresh approve; every stored spec re-checked against the registry (`orchestrator.resumable`, `:218-235`) | EXECUTION_STATE_MACHINE §3.2 |
| Autopilot plan | `state/autopilot.json` (`FORMAT = 2`) kept for `KEPT` states; an in-flight round is looked up in the task store, never assumed | `autopilot.py:95-97`, `:395-420` |
| Damaged SQLite file | set aside as `*.corrupt-<UTC>` and an empty one started; `problem` says so | `taskstore` docstring; `paths.set_aside` |
| Persistence failure while running | a failed save is reported, not a crash (S2) | S2 report, cited; disk-full is **not benchmarked** |

## 3. Rules (directive §6–§7), mapped

| Directive rule | Model |
|---|---|
| Do not equate process termination with rollback | Stop kills the process group; the step's outcome is what its records show (`cancelled`, or `unconfirmed` if it may have acted). Rollback exists only where a compensating action exists: `filejournal` put-back for file operations |
| Reconcile actual state before retrying external effects | never retry `unconfirmed`; after a restart, check the effect (`longtask`); `targets` re-validates before any tier ≥ 1 step |
| Preserve verified results when cleanup fails | `completed` is settled (EXECUTION_STATE_MACHINE §5); agent answers are saved before leftover cleanup (S2). FINALIZING becomes a state only when a durable cleanup can fail after a verified result |
| Persistence failures do not crash the app | holds for `taskstore`, `contextstore`, audit append (S2/S3); **gap:** a fault-injection test for disk-full on `TaskStore.move` |
| Process-group escape and cleanup overlap are documented risks | documented (SECURITY_BOUNDARY_MAP §4); **gap:** a regression test that a helper which calls `setsid` is reported, not silently missed |

## 4. Gaps, as later units (not unit 1)

1. **Disk-full on durable transitions** (`TaskStore.move`, `mark_step`, `checkpoint`): fault-injection tests with
   `tests/faults.py`; expected behaviour: the step does not start if `running` could not be written.
2. **Escape detection:** after Stop, list processes whose parent chain started from a Voice OS helper but left its
   group; report, never signal unproven ones.
3. **Enforced transitions:** `TaskStore.move` refuses a transition not in `TASK_TRANSITIONS` (behaviour change; needs
   the conformance test from unit 1 to stay green first).

## 5. Observability for recovery (proposed)

- A `correlation_id` created with the `ActionSpec` (`action_id` already exists: `"<task id>:<step index>"`), written
  into every audit record of that action and into the step's checkpoint, so "why did it fail" can join them.
- Event names are the lifecycle transitions (`task.running→verifying`), not free text.
- `audit.jsonl` rotation by size with the newest kept (MEM-006), and a hash chain per file (tamper evidence) after
  rotation exists. Nothing new may carry a value `audit.redact` would remove.
