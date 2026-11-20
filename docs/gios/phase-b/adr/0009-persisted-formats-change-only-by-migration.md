# ADR-0009: Persisted formats change only by an explicit, one-way, backed-up migration

- **Status:** Accepted for Phase C unit 1 (unit 1 changes no persisted format)
- **Context:** Persisted formats with readers: `state/tasks.sqlite3` schema 4 (`taskstore.py:49`),
  `state/context.sqlite3` schema 2 (`contextstore.py:56`), stored `ActionSpec` `SPEC_FORMAT = 4` (`contracts.py:264`),
  `state/autopilot.json` `FORMAT = 2` (`autopilot.py:97`), `state/schedules.json` `FORMAT = 1` (`schedules.py:66`), and
  the audit record keys (`runtime.py:845-875`) read back by `recall`, `classify`, `supervise` and "what failed".

## Decision

A Phase C unit either leaves every persisted byte as it was, or bumps that format's version number with a one-way
migration that (1) copies the file aside first, (2) has a test that opens a file of the previous version, and (3) is
named in the unit's PR. A leaf contract that names stored values (for example `lifecycle_states.STORED_TASK`) maps the
stored strings; it never writes new ones.

## Consequences

- Unit 1 is a pure in-memory mapping: `taskstore.STATUSES` and `STEP_STATES` keep the same tuples, in the same
  order (tested for equality with the literals).
- A future V2 `previewed` status is schema 5 with a migration (EXECUTION_STATE_MACHINE §2.2).
