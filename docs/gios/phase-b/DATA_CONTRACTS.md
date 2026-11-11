# Data contracts (Phase B)

**Code described:** `5f3afbf`. **Written:** 2026-11-11 by Claude Code. The directive lists 17 contracts
(`docs-GIOS/1.md` §5). Under ADR-0001 only what a concrete Phase C unit uses is specified in full; everything else is
**proposed**, with the existing type it would adapt and the first real user that would bring it in. Compared with what
exists in each row.

## 1. Rules for every contract

1. **Versioned where it is persisted or crosses a process.** A contract kept only in memory inside one process needs
   no version field; one written to disk or sent to another process carries `version: int` and a reader that refuses
   (or migrates) other versions — the pattern `ActionSpec` already follows (`SPEC_FORMAT = 4`, `contracts.py:264`;
   older specs refused).
2. **Identifiers and provenance.** A persisted record carries its own id, the id of what caused it (task, step,
   approval request), a UTC timestamp, and its `source` (which component or observation produced it). The audit
   record already carries `task_id`, `step_id`, `action_id`, `ts` (`runtime.py:845-875`).
3. **Leaf modules** (ADR-0005), frozen dataclasses or `str` enums, standard library only, `mypy --strict` clean.
4. **No secrets, no page text, no dictated words** in any persisted contract (as `taskstore` and the audit log today).
5. **Mapping before replacing.** An existing type is adapted (a function from old to new), not deleted, until every
   reader has moved.

## 2. Specified for Phase C unit 1: lifecycle vocabulary (`lifecycle_states`, contract L1)

Not persisted (it maps persisted strings; ADR-0009), so it has no version field; the module docstring names the
vocabulary as "lifecycle vocabulary 1" and a change to its members is reviewed as a contract change.

```text
class State(str, Enum):   created ready waiting_approval running verifying recovering paused interrupted
                          completed failed blocked cancelled unconfirmed previewed skipped      (values = the names)

LIVE, SETTLED, RESUMABLE, NOT_ACHIEVED, RESUME_FROM: frozenset[State]

RUNTIME_TASK, STORED_TASK, STORED_STEP, OUTCOME, AUTOPILOT: Mapping[str, State]   (read-only; insertion order =
                          the existing vocabulary's order where it has one, e.g. taskstore.STATUSES)

COMMAND_TRANSITIONS, TASK_TRANSITIONS, STEP_TRANSITIONS: Mapping[State, frozenset[State]]
can_move(level: "command" | "task" | "step", before: State, after: State) -> bool     same state → True
level_of(vocabulary: Mapping[str, State]) -> "command" | "task" | "step"     ValueError for OUTCOME or a copy
names(vocabulary: Mapping[str, State], states: Iterable[State]) -> tuple[str, ...]   in the vocabulary's order
record_completed(record: Mapping[str, Any]) -> bool    record["verified"] is True and not record.get("dry_run")
```

Semantics and every value: EXECUTION_STATE_MACHINE.md §2–§3. **Users in unit 1:** `taskstore` (`STATUSES`,
`OPEN`, `STEP_STATES`, the statuses `resumable` selects), `audit.AuditLog.last_failure` ("what failed"), `recall`
("what was i doing"). **Compatibility test:** the derived `taskstore` constants equal today's literals exactly.

## 3. Proposed contracts (no code until a unit brings each with its user)

Common header for every persisted one: `version`, `id`, `created_at` (UTC), `source`, `caused_by` (id).

| Contract | Proposed fields (beyond the header) | Exists today | First real user (unit) |
|---|---|---|---|
| **GoalSpec** | `words` (the person's own), `constraints`, `budget` (steps, seconds), `completion` (criteria text + checkable expects), `deadline`, `authorisation` (max tier the person allowed for this goal; never raises a tier) | `Task.goal: str` (`task.py:35`); `longtask.LongRequest` budgets; `taskplan` parts | `longtask` (it already parses a budget); later `autopilot` (budget-neutral) |
| **TaskSpec** | `goal_id`, `steps: tuple[StepSpec, …]`, `needs` (dependency indices), `state: State` | `taskplan.TaskPlan`; `StoredTask` (`taskstore.py`) | `orchestrator.start` (already takes `needs`) |
| **StepSpec** | `capability`, `arguments`, `expects`, `tier` (copied from `tier_for`, never set), `idempotent`, `timeout_s`, `retry_limit`, `state: State` | `task.Step` (`task.py:15-30`); `ActionSpec` (`contracts.py:321`) | adapter over `ActionSpec` when the orchestrator adopts the lifecycle |
| **ToolRequest / ToolResult** | — | `ActionSpec` (versioned, digest-bound) / `ActionResult` | none: the existing types *are* these; renaming would break approvals |
| **ApprovalRequest / AuthorizationDecision** | SECURITY_MODEL §3 | `approvals.Request`; `policy.gate` string | the `authorise()` unit (ADR-0006) |
| **ExecutionCheckpoint** | — | `taskstore.StepCheckpoint` (schema 4) + `Confirmation` | none: exists; gains `state` only with a schema migration |
| **EvidenceRecord / VerificationResult** | `level` (effect, delivered, self_reported: `VERIFY_LEVELS`, `contracts.py:175`), `observations` (what was compared), `verified: bool`, `failure` (`recovery` class) | `Capability.verify` → `(bool, str)`; audit `evidence` string | the evidence unit: start with tier ≥ 1 capabilities that are `self_reported` (debt D8) |
| **WorldObservation / StateEstimate** | `subject`, `value`, `status` ∈ OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE, `observed_at`, `source` | `snapshot.ContextSnapshot` (`sources` per field, `REUSE_SECONDS`); `perception.UIElement` (source, confidence) | `snapshot` (it already has a source per field and a freshness rule) |
| **CapabilityManifest** | name, tier, idempotent, timeout, verify_level, method, expects, target_kind, pack, version | `contracts.Capability` (`contracts.py:214-241`); `docs/CAPABILITIES.md` via `scripts/capability_catalog.py` | the catalog script: generate the manifest from the registry and check it (debt D2) |
| **AgentManifest** | agent, version check, allowed flags, read-only, workdir rule | `agentjobs` fixed specs | after an OS read boundary is designed (D17) |
| **TaskGraph** | nodes = TaskSpec, edges = needs, levels | flat plans only | Generation 2 (ROADMAP) |
| **MemoryRecord** | namespace, provenance, expiry, correction-of | `contextstore` rows (schema 2) | none until a namespace split is needed |
| **SystemEvent** | `name` (a lifecycle transition), `correlation_id`, ids, `at` | audit records (no correlation id) | the observability unit (RECOVERY_MODEL §5) |
| **ConfigurationSnapshot** | schema version, effective values, ignored lines, source files' hashes | none | the parameter-schema unit (PARAMETER_SCHEMA §6) |
| **QuotedData** | SECURITY_MODEL §4 | per-caller helpers | the QuotedData unit (ADR-0007) |

## 4. Compatibility and migration tests (required per contract when it lands)

- A *round-trip* test (to and from its stored form) and a *previous-version* test (reading a file or dict of the
  previous version gives the documented result: migrated or refused), as `tests/test_action_specs.py:148` does for `ActionSpec` ("a row an older Voice OS wrote is refused").
- An *equality* test where it replaces a constant (unit 1: `taskstore.STATUSES == (...)` literally).
- A *leaf* test: the module imports nothing from `voice_os` (`ast` scan).
