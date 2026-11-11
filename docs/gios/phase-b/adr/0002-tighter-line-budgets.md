# ADR-0002: `ptt.py` and `autopilot.py` keep the tighter line budgets

- **Status:** Accepted (Ahmad, 2026-11-11, decision 2)
- **Context:** Phase A found `main` capping `ptt.py` at 1,987 and `autopilot.py` at 1,159 lines while the S3 program
  treated 1,945 and 1,092 as binding (`docs/gios/phase-a/DEPENDENCY_GRAPH.md` §5). With S3 merged, `main` now enforces
  the tighter numbers: `BUDGET = {"ptt.py": 1945, "autopilot.py": 1092}` (`tests/test_size_budget.py:15`), and both
  files are exactly at their budget (`wc -l`: 1,945 and 1,092 at `5f3afbf`).

## Decision

The budgets are 1,945 and 1,092 lines and are never raised. A budget is lowered to the file's size whenever the file
shrinks (the test's docstring already says so). Any change that adds lines to either file must first move at least
as many out, into a module that is not a hub.

## Consequences

- Phase C unit 1 does not touch either file. The lifecycle is adopted first by modules with room (`taskstore`,
  `audit`, `recall`).
- Adopting the lifecycle in `autopilot` or `ptt` (EXECUTION_STATE_MACHINE §6) is a later unit that must be net
  zero or negative in lines for these files.
- `ptt.Actor` (fan-out 46, DEPENDENCY_GRAPH §3) is reduced only by extraction (debt D1).

## Alternatives considered

- *Keep `main`'s old 1,987 / 1,159 caps:* superseded; S3 already lowered them.
- *Remove the budget:* rejected; it is the only brake on the hub growing (NFR-005.2).
