# Migration strategy (Phase B)

**Code described:** `5f3afbf`. **Written:** 2026-11-11 by Claude Code. How the target (TARGET_ARCHITECTURE.md) is
reached from today's code without a rewrite, under ADR-0001 (types with users), ADR-0002 (budgets), ADR-0003 (flat
package) and ADR-0009 (persisted formats).

## 1. The pattern of every unit

1. **Leaf first.** Add the new module; it imports nothing from `voice_os` (ADR-0005, tested by `ast`).
2. **Adopt by readers.** Change modules that only *read* the concept, with identical replies (existing tests unchanged,
   plus equality tests against today's constants).
3. **Conformance test.** Record what writers do today and check it against the new contract (unit 1's transition
   test is the model).
4. **Adopt by writers**, one module per unit, budgets respected; a behaviour change is named in the PR and approved.
5. **Remove the old spelling** only when no reader is left, and never for a persisted value without a migration.

## 2. Persisted data

| Store | Version now | Rule |
|---|---|---|
| `state/tasks.sqlite3` | schema 4 (`taskstore.py:49`) | unit 1: unchanged. Schema 5 (proposed: `previewed` status, `ConfigurationSnapshot`, correlation id) only with copy-aside, a schema-4 fixture test, and `PRAGMA user_version` bump |
| `state/context.sqlite3` | schema 2 (`contextstore.py:56`) | unchanged |
| stored `ActionSpec` | `SPEC_FORMAT = 4` (`contracts.py:264`) | unchanged; a bump refuses older specs (they are planned again), which is today's documented behaviour |
| `state/autopilot.json` | `FORMAT = 2` (`autopilot.py:97`) | unchanged (file is at budget) |
| `state/schedules.json` | `FORMAT = 1` (`schedules.py:66`) | unchanged |
| `state/audit.jsonl` | none; keys from `runtime.py:845-875` | keys only added, never renamed; rotation is a new file, not a format change |

All migrations are one-way, backed up first (STATUS: "back up first"), and run when the store opens.

## 3. Compatibility adapters

| Old | New | Adapter lives in |
|---|---|---|
| V1–V5 status strings | `lifecycle_states.State` | the mapping tables in `lifecycle_states` (data, not code in the old modules) |
| `contracts.Outcome` | `State` via `OUTCOME` | `lifecycle_states.OUTCOME` keyed by `Outcome` value |
| `report.AgentSettings`, `motion.MotionSettings` | `parameters.Effective` (proposed) | the old loaders call the new reader |
| per-caller quoting | `QuotedData` (proposed) | each caller, one per unit |
| `Broker.ask` call sites | `authorise()` (proposed) | each asker, one per unit |

## 4. Order of Phase C units (dependency-aware)

The directive's suggested order (§10 Phase C) is: contracts, configuration, capability registry, job lifecycle,
evidence, model gateway, goal graph, agents, observability, dashboard. The repository's evidence changes it in two
places: the **lifecycle comes first** (it is the smallest self-contained piece, every later unit uses its states, and
S3 has now released `taskstore`), and **authorisation comes before the model gateway** (D6 is a security gap; the
gateway is not).

| # | Unit | Depends on | Touches | Status |
|---|---|---|---|---|
| 1 | `lifecycle_states` + read-only adopters (`taskstore` constants, `audit.last_failure`, `recall`) | — | 1 new module, 3 small edits, tests | **this branch** |
| 2 | `TaskStore.move` enforces `TASK_TRANSITIONS`; `mark_step` enforces `STEP_TRANSITIONS` | 1 | `taskstore`, `longtask.go_on`, tests | branch `feat/lifecycle-enforce` (an illegal write raises; EXECUTION_STATE_MACHINE §7) |
| 3 | `parameters` reading `config/` unchanged + ignored-line report | — | new leaf; `report`, `motion` loaders | proposed |
| 4 | `CapabilityManifest` generated from the registry, checked by `capability_catalog.py --check` | — | new leaf; script | proposed |
| 5 | `authorise()` and migration of the five askers | — | new leaf; `forms`, `writing`, `runtime`; `ptt` only net-negative | proposed |
| 6 | `QuotedData` and migration of quoting helpers | — | new leaf; `agentjobs`, `supervise`; `autopilot` net-negative | proposed |
| 7 | Evidence: `EvidenceRecord`; tier ≥ 1 `self_reported` capabilities moved to effect checks | 1 | capability modules | proposed |
| 8 | Correlation id + audit rotation | 1 | `runtime._log`, `audit` | proposed |
| 9 | `GoalSpec` with `longtask` as first user | 1, 3 | `longtask` | proposed |
| 10 | Lifecycle adopted in `orchestrator`/`runtime`, then `autopilot` (net-negative lines) | 2 | kernel modules | proposed |

## 5. What stops a unit

A unit stops at Ahmad's gate when it needs: a persisted-format bump, a behaviour change users would hear, a change to
`ptt.py` or `autopilot.py` that is not net-negative, a new dependency, or anything outside the repository (AGENTS.md
§3).
