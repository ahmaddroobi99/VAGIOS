# ADR-0004: One lifecycle vocabulary that maps the five existing ones

- **Status:** Accepted for Phase C unit 1 (Ahmad reviews it with the PR)
- **Context:** Five vocabularies describe one lifecycle: `Task.status` (`task.py:38`, set in `runtime.py`),
  `taskstore.STATUSES` (`taskstore.py:52-56`), `taskstore.STEP_STATES` (`taskstore.py:60`), `contracts.Outcome`
  (`contracts.py:51-58`), `autopilot.Session.state` (`autopilot.py:141-143`). Phase A rated this the most concrete
  self-contained foundation problem (debt D5, severity H). The directive asks for a durable state machine with defined
  transitions (`docs-GIOS/1.md` §6).

## Decision

Add `src/voice_os/lifecycle_states.py` with one `State` enum (15 states), the groups `LIVE`, `RESUMABLE`,
`NOT_ACHIEVED`, `SETTLED`, `RESUME_FROM`, a mapping table per existing vocabulary, task- and step-level transition
tables, and `record_completed`. **The existing vocabularies are mapped, not renamed:** every stored and spoken string
stays as it is. Adoption starts with read-only users (`taskstore` constants, `audit.last_failure`, `recall`), whose
replies must be identical.

## Consequences

- One place answers "is this open / resumable / a failure / proved done" for every vocabulary.
- The transition tables are first checked by a conformance test that records what the code does today
  (EXECUTION_STATE_MACHINE §4); enforcing them in `TaskStore.move` is a later unit, because a refused write is a
  behaviour change.
- Findings the mapping exposes (dry run stored as `cancelled`, `completed` with steps not run, `unknown` stored as
  `failed`, two rules for "done") are recorded, not fixed, in unit 1 (EXECUTION_STATE_MACHINE §2.2).

## Alternatives considered

- *Rename the stored statuses to the directive's words:* rejected; a schema migration of `tasks.sqlite3` for no user
  benefit, and the autopilot plan file and audit log would still differ.
- *Extend `contracts.Outcome`:* rejected; `contracts.py` is not a leaf (it defers into `dictation`, `pagecontrol`,
  `targets`) and `Outcome` is an outcome, not a lifecycle.
- *Put the enum in `taskstore`:* rejected; `taskstore` imports `contracts`, `paths`, `recovery`, `snapshot`, so
  `recall` (a leaf today) would gain a heavy edge.
