# GIOS Phase B: architecture specification

Phase B of Ahmad's AIOS-X 2031 directive (`docs-GIOS/1.md` §10). Specifications only, each compared with the code at
`5f3afbf` (`origin/main` after PR #43 Phase A and PR #44 S3), with file:line evidence. Branch `docs/gios-phase-b`
(worktree `.claude/worktrees/gios-phase-b`); not merged or pushed. Written 2026-11-11 by Claude Code.

Ahmad's decisions of 2026-11-11 are binding here: types land only with real users (ADR-0001), budgets 1,945 / 1,092
(ADR-0002), everything stays in `src/voice_os/` (ADR-0003).

| Document | What it specifies |
|---|---|
| [TARGET_ARCHITECTURE.md](TARGET_ARCHITECTURE.md) | the target per plane, the baseline re-measured after S3, the leaf-first shape |
| [adr/](adr/README.md) | nine decision records, one decision each |
| [EXECUTION_STATE_MACHINE.md](EXECUTION_STATE_MACHINE.md) | one lifecycle vocabulary, the mapping of the five existing ones, allowed transitions (observed), findings |
| [DATA_CONTRACTS.md](DATA_CONTRACTS.md) | the lifecycle contract in full; every other directive contract proposed, with its first user |
| [SECURITY_MODEL.md](SECURITY_MODEL.md) | one authorisation decision every path calls; one `QuotedData` type; invariants |
| [PARAMETER_SCHEMA.md](PARAMETER_SCHEMA.md) | typed, versioned parameters reading today's `config/` unchanged |
| [RECOVERY_MODEL.md](RECOVERY_MODEL.md) | failure classes, interrupted work, the directive's recovery rules mapped, gaps |
| [MIGRATION_STRATEGY.md](MIGRATION_STRATEGY.md) | the pattern of every unit, persisted data, adapters, the Phase C order |
| [ROADMAP.md](ROADMAP.md) | the five generations with acceptance criteria and honest status |

The first Phase C unit (`src/voice_os/lifecycle_states.py` and its read-only adopters) is on the same branch, after
these documents.
