# Roadmap: five generations, re-based on the repository (Phase B)

**Code described:** `5f3afbf`. **Written:** 2026-11-11 by Claude Code. The directive's §7 generations, each with
**explicit acceptance criteria**. Status words: **met** (evidence on `main`), **partly met** (named part missing),
**not started**. Nothing speculative is marked done; live acceptance on Ahmad's desktop is MANUAL-PENDING throughout
unless Ahmad has recorded it, so "met" below means "met on fakes and harnesses, by tests that passed in a recorded
run", never "accepted live".

## 1. Generations

### Generation 1 (2026–2027): reliable execution foundation

| Criterion (acceptance) | Status | Evidence / what is missing |
|---|---|---|
| G1.1 S2 and S3 hardening merged | met | PR #44 (`6f73f30`) merged S3; S2 in `main` |
| G1.2 One lifecycle vocabulary; every stored/spoken state maps to it; conformance test green | **in progress** (Phase C unit 1, this branch) | EXECUTION_STATE_MACHINE.md |
| G1.3 Transitions enforced on durable writes | not started | MIGRATION_STRATEGY §4 unit 2 |
| G1.4 Typed, versioned parameters reading today's files, ignored lines reported | not started | PARAMETER_SCHEMA.md |
| G1.5 Every acting path calls one `authorise()`; `Broker.ask` outside it: 0 call sites | not started | SECURITY_MODEL §3 |
| G1.6 Untrusted text to a model only as `QuotedData`; injection suite unchanged and green | not started | SECURITY_MODEL §4 |
| G1.7 Stop → last side effect < 500 ms (AGENTS.md §4), measured live | partly met | 280–300 ms on a harness (S2, cited); live MANUAL-PENDING |
| G1.8 Browser proof: exact address with the Bridge; title-only labelled "likely" | partly met | Bridge 0.2.2; live MANUAL-PENDING; title-only is Ahmad's open decision 4 |
| G1.9 Memory integrity: no lost pending writes on a crash | partly met | S3 durability merged; "pending writes lost on a crash" still a known limit |
| G1.10 Fault injection for disk-full on durable transitions | not started | RECOVERY_MODEL §4.1 |
| G1.11 Correlation id from `ActionSpec` into audit; audit rotation | not started | RECOVERY_MODEL §5 |
| G1.12 Tier ≥ 1 capabilities verify their effect (none `self_reported`) | not started | 60 of 145 `self_reported` (Phase A) |

**Generation 1 is complete when** G1.2–G1.6 and G1.10–G1.12 are met by tests, and G1.7–G1.9 are confirmed by Ahmad live.

### Generation 2 (2027–2028): goal-oriented workflows

| Criterion | Status |
|---|---|
| G2.1 `GoalSpec` persisted with budget, completion criteria and the person's words; `longtask` and autopilot use it | not started |
| G2.2 `TaskGraph` with dependencies and one level of decomposition; deterministic runner first | partly met: flat plans with `needs` (`taskplan`, `orchestrator.start`) |
| G2.3 A goal is reported complete only when its completion criteria have evidence | partly met: per-step `expects`; whole-goal check is the model's |
| G2.4 Long-running workflows survive restart without repeating a verified step | met on fakes (Phase 11, `longtask`, `test_longtask`) |
| G2.5 Multi-agent coordination with typed delegation and depth limits | not started (agents are read-only external jobs) |

### Generation 3 (2028–2029): adaptive cognitive execution

| Criterion | Status |
|---|---|
| G3.1 Model routing by declared capability, from typed parameters | not started (routes by purpose exist) |
| G3.2 A benchmark run against real providers, recorded, compared per release | not started (`scripts/plan_eval.py` never run against a provider) |
| G3.3 Human-reviewed configuration changes proposed from measured results; never security parameters | not started |
| G3.4 World state with OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE and provenance | not started (sources per field exist in `snapshot`) |

### Generation 4 (2029–2030): distributed and multimodal

| Criterion | Status |
|---|---|
| G4.1 A measured requirement that justifies any remote execution, recorded before building it | not started |
| G4.2 Remote device interaction behind the same `authorise()` and consent rules | not started |
| G4.3 Multimodal perception feeding `WorldObservation` with provenance | not started (OCR + AT-SPI + Bridge fusion exists for "what can I click") |
| G4.4 ROS 2 or simulation adapters only where a concrete use exists | not started |

### Generation 5 (2030–2031): general-purpose operating interface

| Criterion | Status |
|---|---|
| G5.1 Cross-application workflows whose every step is a registered capability with effect verification | not started |
| G5.2 Tool discovery that adds capabilities only through the reviewed registry, never at run time from a model | not started |
| G5.3 Independent evaluation: false-success rate and authorisation violations measured on a fixed suite, published per release | not started |
| G5.4 Human-governed autonomy: every dimension of SECURITY_MODEL §5 inspectable and revocable by voice | partly met (Stop drops all grants; no per-capability revoke) |

## 2. Next units (Generation 1 order)

MIGRATION_STRATEGY.md §4: unit 1 lifecycle (this branch) → 2 enforced transitions → 3 parameters → 4 capability
manifest → 5 `authorise()` → 6 `QuotedData` → 7 evidence → 8 correlation and rotation. Each is a separate PR for
Ahmad to merge; none starts on its own.

## 3. Metrics to record (directive §9), honestly

Only measured values are reported. Today: test counts per category (`scripts/test_report.py`), the simulated
benchmark's 36 workflows (`docs/reports/PHASE8_BENCHMARK.md`, simulated), Stop latency on a harness. Not measured:
verified completion rate on real goals, false-success rate live, recovery success rate, cost per task, human
intervention frequency. Each becomes a criterion only when a script measures it.
