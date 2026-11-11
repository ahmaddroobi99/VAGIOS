# Target architecture (Phase B)

**Code described:** branch `docs/gios-phase-b` from `origin/main` `5f3afbf` (PR #43, Phase A, and PR #44, the three S3
batches, both merged). Line numbers below are at `5f3afbf`. **Written:** 2026-11-11 by Claude Code, for Ahmad. This is
a specification: nothing here is implemented by being written. Each component says what exists, what it becomes, and
the first change that would move it; "proposed" means no code yet.

**Binding decisions (Ahmad, 2026-11-11):** a new type lands only with real code that uses it (ADR-0001); the line
budgets are `ptt.py` 1,945 and `autopilot.py` 1,092 and never grow (ADR-0002, `tests/test_size_budget.py:15`);
everything stays in `src/voice_os/`, no §8 folder moves, incremental extraction only (ADR-0003).

## 0. Baseline after S3 (re-measured for this phase)

Phase A measured `99666f5`. With the S3 batches merged, the import-graph tool was re-run on `5f3afbf`
(`.venv/bin/python -I docs/gios/phase-a/tools/import_graph.py --json <scratch>`; output kept in the session
scratchpad, not committed):

| Measure | Phase A (`99666f5`) | Now (`5f3afbf`) |
|---|---:|---:|
| modules / lines in `src/voice_os/` | 123 / 58,886 | **124 / 59,630** (new `readgit.py`) |
| internal import edges (module / deferred / typing / dynamic) | 438 / 174 / 3 / 20 | **440 / 174 / 3 / 20** |
| load-time cycles | none | **none** |
| largest runtime strongly connected component | 62 modules | **62 modules** (same members) |
| `ptt.py` / `autopilot.py` lines (budget) | 1,945 / 1,092 | **1,945 / 1,092** (budget 1,945 / 1,092 now on `main`) |

So the Phase A conclusions still hold: the package loads acyclically and runs as one 62-module tangle; the only clean
place for new architecture is a new leaf module that imports nothing from `voice_os`.

## 1. Shape: a modular monolith with leaf contracts

```mermaid
flowchart TB
    subgraph leaves["New leaf modules (import nothing from voice_os)"]
        LS["lifecycle_states<br/>(Phase C unit 1)"]
        QD["quoted (proposed)"]
        PS["parameters (proposed)"]
        EV["evidence (proposed)"]
    end
    subgraph today["Existing modules, unchanged in place"]
        I["interaction: ptt, panel, parse, controls, handsfree, stt, speech"]
        K["kernel: runtime, orchestrator, taskstore, longtask, supervise, schedules"]
        P["planning: autopilot, taskplan, stepcheck, recipes"]
        S["security: registry.tier_for, policy.gate, approvals.Broker, targets"]
        C["cognition: llm, assistant, models"]
        A["adapters: 48 capability modules"]
        M["memory: contextstore, remember, recall, audit"]
    end
    K --> LS
    M --> LS
    P -. later .-> LS
    C -. later .-> QD
    K -. later .-> EV
    S -. later .-> PS
```

Rules of the shape:

1. **Leaves first.** A new architectural type lives in a module with no `voice_os` import, so it cannot join the
   62-module tangle (DEPENDENCY_GRAPH §4: only 13 modules are leaves today). Existing modules adopt it; it never
   imports them back.
2. **Adapt, do not rename.** Persisted strings (`taskstore` statuses, `ActionSpec` fields, audit record keys) stay
   byte-identical; a leaf type maps them. A rename of anything on disk is a migration (MIGRATION_STRATEGY.md).
3. **Code moves out of hubs, never into them.** `ptt.py` and `autopilot.py` are at their budgets; a change to either
   removes at least as many lines as it adds (ADR-0002).
4. **One decision per concern.** Tier from `registry.tier_for` (`registry.py:313`), permission from `policy.gate`
   (`policy.py:6`), approval from `approvals.Broker` (`approvals.py:97`), lifecycle meaning from `lifecycle_states`.
   A new path calls these; it does not re-derive them.

## 2. The twelve planes: existing component → target component

Status words: **I** implemented on `main` (tests on fakes; live acceptance mostly MANUAL-PENDING), **P** partial,
**—** proposed only. "First change" is the smallest step that would move the plane, with the ADR or document that
specifies it.

| Plane | Exists (evidence) | Target component | First change |
|---|---|---|---|
| P01 Interaction | I: Vosk `stt.py`, Piper `speech.py`, `handsfree.py`, `panel.py`, `ptt.Actor` | unchanged; ASR/TTS `Protocol` only when a second implementation exists (AGENTS.md §4) | none in Phase C; barge-in (VOI-003) is a product item |
| P02 Intent and goal | P: `parse.Command`, `taskplan` parts, `longtask.LongRequest` budgets; goals are strings (`task.py:35`) | `GoalSpec` (proposed, DATA_CONTRACTS §3.1) carrying the person's words, constraints, budget and completion criteria | lands with `longtask` as its first user (it already has a budget type) |
| P03 Cognition | P: `llm.ModelChain`, `llm.routed`, routes by purpose (`report.py:44` `PURPOSES`) | a model gateway that routes by declared capability; model output never authorises | after the parameter schema (routes become typed parameters) |
| P04 Planning | P: flat plans with dependencies (`taskplan.py`), 2 replans (`autopilot.py:79`), recipes | `TaskSpec`/`StepSpec` graph (proposed); planners behind it | after `GoalSpec`; `taskplan.TaskPlan` is the adapter |
| P05 Agents | P: external coding agents as read-only jobs (`agentjobs.py`), pipelines (`agentpipes.py`) | `AgentManifest` (proposed) generated from `agentjobs`' fixed specs | not before an OS-level read boundary is designed with Ahmad (debt D17) |
| P06 Security | I (core): `tier_for`, `gate` (one call site `runtime.py:587`), `Broker`, `targets`, consent switches, `audit.redact` | one `authorise()` every path calls; `QuotedData` as the only way untrusted text reaches a model (SECURITY_MODEL.md) | `authorise()` wraps `gate` + broker for the four askers (ADR-0006) |
| P07 Execution | P: `runtime`, `orchestrator`, `taskstore` schema 4, `cancel`, `recovery`, `filejournal` | one lifecycle (EXECUTION_STATE_MACHINE.md) enforced by `taskstore.move`; evidence-gated completion | **Phase C unit 1: `lifecycle_states`** with read-only adopters |
| P08 World state | P: `snapshot.ContextSnapshot` with `sources` per field (`snapshot.py`), `perception.UIElement` confidence | `WorldObservation` with OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE (proposed) | lands with `snapshot` as its first user |
| P09 Verification | P: `Capability.verify` + `verify_level` (`contracts.py:175`, `230`); 60 of 145 `self_reported` | `EvidenceRecord` (proposed); "completed" only with effect or delivery evidence | lifecycle COMPLETED already requires a verified record (unit 1, `record_completed`) |
| P10 Memory | P: `contextstore` schema 2 (`contextstore.py:56`), `recall`, `taskstore` | namespaces per directive §2; unchanged stores | none in Phase C; S3 retention merged |
| P11 Learning | —: offline benchmark only (`scripts/benchmark.py`) | human-reviewed parameter changes from measured results | after the parameter schema; never self-modifying |
| P12 Observability | P: redacted JSONL audit, no trace id (no `trace_id` in `src/`), never rotated | a correlation id from `ActionSpec` into audit; rotation; hash chain later (RECOVERY_MODEL §5) | after unit 1 (the lifecycle gives the event names) |

## 3. Component contracts that already exist (kept as they are)

| Contract | Where | Version | Kept because |
|---|---|---|---|
| `ActionSpec` | `contracts.py:321` | `SPEC_FORMAT = 4` (`contracts.py:264`) | approvals are bound to its digest (`runtime.py:490-495`, tier recomputed at 491); a format change invalidates stored specs (they are refused, `ActionSpec.from_dict`) |
| `Capability` | `contracts.py` (`verify_level` field at `contracts.py:230`) | unversioned | 145 registrations; `scripts/capability_catalog.py --check` keeps `docs/CAPABILITIES.md` equal to it |
| `Outcome` | `contracts.py:51-58` | unversioned | read from audit records by `classify` (`contracts.py:515`); mapped, not replaced (EXECUTION_STATE_MACHINE §3) |
| `StepCheckpoint` | `taskstore.py:92` | `taskstore.SCHEMA = 4` (`taskstore.py:49`) | the stored per-step evidence; `outcome` holds an `Outcome` value |
| Audit record | `runtime.py:845-875` (`_log`) | none | read back by `recall`, `classify`, `supervise`, "what failed": an internal interface (UNRESOLVED_AND_DEBT §2) |
| Autopilot plan file | `autopilot.py:97` | `FORMAT = 2` | resumed after a restart (`KEPT`, `autopilot.py:95`) |

## 4. What this architecture does not do

- No new services, daemons, queues or frameworks (directive §0.10; AGENTS.md §3 makes a background service a gate).
  The "distributed" deployment profile stays proposed until a measured requirement exists.
- No package directories (ADR-0003). The §8 names are used as a *vocabulary* in the inventory (`planes.tsv`), not as
  folders.
- No change to tiers, approval phrases, consent defaults or the add-on's tier 3 (`installcap.py:196`).
- No new `Protocol` without two implementations (AGENTS.md §4).

## 5. Compared with what exists: the gaps this specification closes first

1. **Lifecycle (debt D5).** Five vocabularies today, not four: `Task.status` (runtime), `taskstore.STATUSES`,
   `taskstore.STEP_STATES`, `contracts.Outcome`, `autopilot.Session.state`. EXECUTION_STATE_MACHINE.md gives one
   vocabulary and the mapping; Phase C unit 1 implements it.
2. **Authorisation spread (D6).** SECURITY_MODEL.md specifies one decision function; proposed for a later unit.
3. **Quoting re-implemented (D7).** SECURITY_MODEL.md §4 specifies `QuotedData`; proposed.
4. **Untyped configuration (D9).** PARAMETER_SCHEMA.md specifies a schema that reads today's files unchanged; proposed.
5. **No correlation (D10).** RECOVERY_MODEL.md §5; proposed.

The order of Phase C after unit 1 is in ROADMAP.md §2 and MIGRATION_STRATEGY.md §4.
