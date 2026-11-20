# Decisions: GIOS Phase B and Phase C unit 1 (branch docs/gios-phase-b, 2026-11-11)

Per-batch entry file (Ahmad approved per-batch files instead of editing docs/DECISIONS.md). Times are the git commit times of the change each entry
records (`git log --format=%cI`, UTC-7).

## 2026-11-11 12:56 — Ahmad's three Phase A defaults recorded as ADR-0001, 0002, 0003

- **Decision:** types land only with real users; budgets ptt.py 1,945 / autopilot.py 1,092, never raised; everything
  stays in `src/voice_os/`, no §8 folder moves.
- **Alternatives:** the directive's unused contracts first; `main`'s older 1,987 / 1,159 caps; §8 packages with shims.
- **Reason / evidence:** Ahmad's word (2026-11-11); `tests/test_size_budget.py:15`; import graph re-run on `5f3afbf`
  (124 modules, 62-module runtime component, unchanged).

## 2026-11-11 12:57 — One lifecycle vocabulary that maps, not renames (ADR-0004, ADR-0009)

- **Decision:** `lifecycle_states.State` (15 states) maps the five existing vocabularies (`Task.status`,
  `taskstore.STATUSES`, `taskstore.STEP_STATES`, `contracts.Outcome`, `autopilot.Session.state`); stored strings are
  unchanged; only states some vocabulary produces are members (VALIDATING, PLANNING, TIMED_OUT, FINALIZING wait).
- **Alternatives:** rename stored statuses (a migration for no user benefit); extend `Outcome` (not a leaf, not a
  lifecycle); put the enum in `taskstore` (heavy edge for `recall`).
- **Evidence:** transitions recorded from `src/voice_os` while 356 existing tests ran (0 failed); see testlog.

## 2026-11-11 12:57 — The transition tables are checked, not enforced, in unit 1

- **Decision:** a conformance test records the code's transitions and fails on any not allowed; enforcing in
  `TaskStore.move` is unit 2 (a refused write is a behaviour change). `test_supervise` is left out of the conformance
  run because one test continues a finished task directly (`tests/test_supervise.py:335-348`), which no production
  path does.

## 2026-11-11 12:57 — Findings kept as they are (not fixed in unit 1)

Dry run of a stored task stored as `cancelled`; "dictation is on" stores `completed` with steps not run; `unknown`
stored as `failed`; `Outcome.BLOCKED` covers dry runs; `recall` and `classify` define "done" differently (agree on
every writer seen). EXECUTION_STATE_MACHINE §2.2. Each is a later, separately approved unit.

## 2026-11-11 13:01 — ADR-0005 to 0008

New contracts are leaf modules (accepted for unit 1); one `authorise()` (proposed); `QuotedData` (proposed); parameter
schema reading today's files (proposed). Proposed ones get no code until Ahmad accepts.

## 2026-11-11 13:12 — Unit 1 adopters: taskstore constants, what failed, recall

- `taskstore.STATUSES`, `OPEN`, `STEP_STATES` derived from the mapping (equal to the old literals, tested); new
  `taskstore.RESUMABLE` replaces the SQL literal in `resumable`.
- `AuditLog.last_failure`: skips records whose outcome maps outside `NOT_ACHIEVED` (exactly the old WAITING/CANCELLED
  skip, because a `verified is False` record never classifies as SUCCEEDED).
- `recall`: `record_completed` (the same rule: `verified is True` and not `dry_run`).
- `ptt.py`, `autopilot.py` not touched (1,945 / 1,092 lines).
- New test file categorised as `integration` in `scripts/test_report.py` (its conformance class runs integration tests).

## 2026-11-11 13:29 — Review round 1 (gios-phase-b.review.json, request_changes): transition tables corrected

- **Must:** `interrupted → completed` and `failed → completed` added: `LongTasks.go_on` stores a resumed task
  completed when `plan_resume` skipped its last step (`longtask.py:162`, `:166`, `:362-364`). `waiting_approval →
  completed` was already allowed (runtime `awaiting_confirmation → verified`, and the same `go_on`).
- **Should:** every allowed move now names a line that makes it (module comments, EXECUTION_STATE_MACHINE §3);
  moves with no writer at `5f3afbf` removed (task: created → failed/blocked, ready → paused, recovering →
  paused/waiting_approval/interrupted, paused → recovering/waiting_approval/interrupted, interrupted → ready/failed,
  failed → ready; step: ready → failed, failed → skipped). Kept with a cited writer: created → cancelled (drop,
  `autopilot.py:276-277`), failed → interrupted (`orchestrator.py:278-285` on a resumed run).
- The "every live state may be interrupted" invariant is narrowed to the stored open statuses (`taskstore.OPEN`),
  which is what `interrupt_open` does; the autopilot never interrupts.
- Finding 7 added: a resume can store `completed` over a step that "may have happened" and was left to the person.
- Conformance run: test_supervise included except `test_the_retry_cap_is_kept_with_the_task_across_its_continuations`.
- Vocabulary checks use `ast` (every `.status`/`.state` assignment including conditional branches in the named
  modules, every `.move(…, "<status>")` in voice_os, `_mark`/`mark_step`/`Resumption` marks) instead of regexes.
- Step `ready → completed` kept, cited to `orchestrator.after_approval` (`:423`), with the note that production marks
  the step running first (`ptt.py:556`, `:1177`).

## 2026-11-11 13:53 — Review round 2 (request_changes): two removals restored, a command level added

- **Must:** step `failed → skipped` restored ("retry the failed step" that cannot tell: `supervise.py:383-384`, default
  mark `longtask.py:82`, applied `longtask.py:357`); task `recovering → paused` restored (pause during a failed
  round: `autopilot.py:742`, `:765`, `:656-657`, `:751`). Both driven by new tests.
- **Found while re-examining every removed move by driving it:** V1 `Task.status` "verified" is a command's *last
  step*; a two-step command (`installcap.py:98-131`) goes on to `failed`, `cancelled`, `blocked` or
  `awaiting_confirmation` after it (`runtime.py:548-552`; seen in `test_cancel_safety`). Mapped at the task level
  this read as a finished task starting again. Decision: V1 is checked at its own level `command`
  (`COMMAND_TRANSITIONS`); the task level keeps only V2 and V5 moves, so the V1-only task edges (ready →
  waiting_approval/completed/blocked/previewed, waiting_approval → failed/blocked) moved to the command level.
  Finding 8 in EXECUTION_STATE_MACHINE §2.2. The mapping tables are unchanged.
- **Should:** step `pending → failed` restored beside `pending → completed`, both labelled "direct call only"
  (`orchestrator.after_approval` `:423`/`:433`; the actor marks running first, `ptt.py:556`/`:1177`); finding 7
  names the retry path (`supervise.py:383-384` then `longtask.py:362-364`); module docstring re-wrapped to 120.
- Refused moves still refused, each driven (EXECUTION_STATE_MACHINE §3.1 table and §4): created → failed/blocked;
  ready → paused; recovering → waiting_approval/interrupted; paused → recovering/waiting_approval/interrupted;
  interrupted → ready/failed; failed → ready.

## 2026-11-11 14:01 — Review round 3 (approve) polish

- `SETTLED` stated as a task- and step-level rule (module comment, EXECUTION_STATE_MACHINE §2): at the command level
  a verified `Task.status` goes on to the next step (finding 8).
- Task `waiting_approval → failed` allowed as a direct-call-only move (`orchestrator.after_approval` `:434` without
  `approving()` first), like the same call's step `pending → failed` (`:433`); the "only V1 makes them" wording fixed.
- Citations: command `ready → cancelled` is `runtime.py:476` (`_stopped`); `:901` (`_dropped`) acts only on the
  waiting step; `:506` sets blocked ("no longer valid").
- `lifecycle_states.level_of(vocabulary)` (RUNTIME_TASK → command, STORED_TASK and AUTOPILOT → task, STORED_STEP →
  step; OUTCOME and copies raise ValueError); its user is the conformance recorder, and an enforcing writer (unit 2).
