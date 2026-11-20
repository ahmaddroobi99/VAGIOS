# GIOS Phase A: repository reconnaissance

Phase A of Ahmad's AIOS-X 2031 directive (`docs-GIOS/1.md` §10): an inventory of the real repository, with evidence,
before any architectural change. **No production behaviour changed**: this folder holds documents and three
read-only analysis scripts. Branch `docs/gios-phase-a` (worktree `.claude/worktrees/gios-phase-a`), from `docs/gios`
= `main` `99666f5` + the GIOS documents. Written 2026-11-11 by Claude Code; not merged or pushed.

| Document | What it answers |
|---|---|
| [ARCHITECTURE_INVENTORY.md](ARCHITECTURE_INVENTORY.md) | every module mapped to the 12 planes and the §8 boundaries, implemented / partial / experimental, per-feature status per plane |
| [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md) | the real import graph: edge classes, cycles, hubs (`ptt`, `runtime`, `registry`, `autopilot`), boundary-level coupling |
| [OWNERSHIP_AND_TESTS.md](OWNERSHIP_AND_TESTS.md) | who may change what, which modules open branches own now, the test inventory by category and plane, the benchmark against §9, gaps |
| [SECURITY_BOUNDARY_MAP.md](SECURITY_BOUNDARY_MAP.md) | where tiers, approvals, consent, untrusted-input quoting, secret withholding, process identity and Stop are enforced (file:line), and which planes they cover |
| [UNRESOLVED_AND_DEBT.md](UNRESOLVED_AND_DEBT.md) | MANUAL-PENDING checks, Ahmad's open decisions, S3 work in progress, compatibility constraints, a 20-item debt register |
| `tools/` | `import_graph.py`, `plane_report.py`, `ownership.py` (read source and git only; `mypy --strict` and ruff clean), their outputs, `planes.tsv` (the classification) and `collect_only.txt` (the raw collection) |

## Main findings

1. **A large, real, tested system, mostly unproven live.** 123 files, 58,886 lines, 145 registered capabilities
   (70 from 20 capability packs); **2,434 tests collected** (re-run in Phase A, collection only) in 121 files, every
   file in one of 7 categories (unit 635, integration 270, speech 241, browser 296, memory 94, safety 676, agents 222);
   the last full run on record passed all 2,434 with 6,473 subtests (`fa61ecc`, cited, not re-run). Live desktop,
   Firefox and microphone acceptance is MANUAL-PENDING almost everywhere.
2. **Against the 12 planes:** Security and Governance is the strongest plane (core implemented: code-computed tiers,
   a single-use digest-bound approval broker, consent routes, redaction, Stop). Learning and Optimization is
   proposed-only (a simulated benchmark exists, nothing adapts). Every other plane is partial; the largest gaps are
   typed goals (P02), capability-based model routing (P03), a hierarchical goal graph (P04), an internal agent
   model (P05), a world-state vocabulary with OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE (P08), effect verification
   for the 60 of 145 capabilities that are `self_reported` (P09), and tracing/metrics (P12).
3. **The code loads acyclically but runs as one tangle.** The module-level import graph has no cycle; with the 174
   deferred imports and the 20 dynamic pack loads, 62 of 123 modules form one strongly connected component, and the
   §8 boundaries, applied to today's modules, would give 29 mutually dependent package pairs. `contracts.py` is not a
   leaf. `ptt.py` (fan-out 46) and `registry.py` (38 module-level imports) are the hubs. **Moving code into the §8
   directories now would rename the tangle, not remove it.**
4. **One policy gate, several askers.** `policy.gate` has exactly one call site (`runtime.py:587`); forms, the
   actor's own questions and revisions ask through the same broker, and the field-send path has its own binding.
   Untrusted-data quoting is re-implemented in several places.
5. **Four lifecycle vocabularies** for one concept (for example `awaiting_confirmation`, `awaiting_approval`,
   `waiting_approval`): `Task.status`, `taskstore.STATUSES`, `contracts.Outcome`, the autopilot session. This is the
   most concrete, self-contained foundation problem the repository shows.
6. **Work in flight owns 14 modules.** The three S3 batches (`autopilot`, `taskplan`; `agentjobs`, `contextstore`,
   `fileagent`, `pagecontrol`, `paths`, `schedules`, `taskstore`; `codehelp`, `commands`, `procctl`, new `readgit`)
   and a WIP `fix/p7-save` (`makefiles`). One S3 review still requests changes (git `%G?` running `gpg.program`).
7. **Checked claims from the directive:** the work of PRs #24 and #25 is in `main`: PR #25's merge commit is `74a2890`, and `integrate/overnight` (PR #24's branch, `b991a07`) is an ancestor of `main`; there is no separate PR #24 merge commit, so how GitHub closed #24 was not verified; the add-on install
   is tier 3 "approve submit" (`installcap.py:192`), the stronger rule the directive asks to keep; "246 coding-agent
   pipeline tests" was a targeted S2 batch run of several files, not the pipeline tests alone (30 cases in
   `test_agentpipes.py`). New: PR #28 was merged on GitHub (`eefa1f0`, seen on `feat/ps2-dev-gate`) with no file
   change; whether `origin/main` moved was not fetched.

## Conflicts to resolve before Phase C (for Ahmad)

- **Directive vs AGENTS.md on stubs.** The directive's suggested first deliverable (versioned GoalSpec, TaskSpec,
  AgentManifest, CapabilityManifest) would be new types; AGENTS.md §4 and PROGRAM_PHASES rule 2 forbid empty modules
  and placeholders, and allow a `Protocol` only with two implementations. Proposed reading: each new contract lands
  only together with a real path that uses it (for example a CapabilityManifest generated from the registry and
  checked by the catalog test; a lifecycle state machine that `taskstore` and "what failed" read through).
- **Size budgets.** `main` enforces 1,987/1,159 lines; the program treats 1,945/1,092 as binding (S3). Phase C
  should assume the tighter numbers.
- **Directive §8 package layout vs "do not move working code".** Recommended: keep the modular monolith in
  `src/voice_os/`; add leaf modules; no directory moves until a boundary has no back-edges.

## Proposed Phase B order

Phase B writes specifications only, each compared with the code mapped here. Proposed order, by dependency and by
what the S3 work leaves untouched:

1. **Baseline after S3.** Wait for the three S3 batches to be merged or set aside; re-run `tools/*.py` on the new
   `main` and update these numbers (cheap: three commands).
2. **Execution state machine and core contracts (ADR-001, ADR-002).** One typed lifecycle for task, step and
   outcome, with an explicit mapping from each of the four current vocabularies; versioned `GoalSpec`, `TaskSpec`,
   `CapabilityManifest`, `Evidence` as a new *leaf* module (no `voice_os` imports), each with its first real user.
   Compares with `contracts.py`, `task.py`, `taskstore.py`, `taskplan.py`, `orchestrator.py`.
3. **Security model (ADR-003).** From SECURITY_BOUNDARY_MAP §6: one authorisation decision every path calls,
   `QuotedData` as the only way text reaches a model, invariants as tests. Compares with `policy`, `approvals`,
   `registry.tier_for`, `targets`, the quoting helpers.
4. **Parameter schema (ADR-004).** A typed, versioned schema that reads today's `config/*.txt` and `settings.json`
   unchanged and reports unknown keys; the constants that become parameters, and which never may (tiers, phrases).
5. **Evidence and verification model.** The `verify_level` taxonomy, what "verified" means per target kind, and a
   plan to move tier ≥ 1 capabilities off `self_reported`.
6. **Recovery and observability model.** Failure classes (`recovery.py`) mapped to the directive's taxonomy; a
   correlation id carried from the `ActionSpec` into audit records; audit rotation and tamper evidence.
7. **Migration strategy and roadmap.** Leaf-first extraction, compatibility adapters, the schema migrations kept
   one-way with backups, the line budgets; then the five-generation roadmap re-based on these findings.

**Likely first Phase C unit** (to be confirmed in Phase B): the lifecycle state machine plus versioned contracts in
a new leaf module, adopted first by read-only consumers (`taskstore` status mapping, `recall`, "what failed"),
touching neither `ptt.py`, `autopilot.py` nor any S3-owned module. It is small, independently testable, changes no
behaviour, and every later unit (job lifecycle, evidence, gateway, goal graph) needs it.

## Verified here, cited, and inferred

- **Verified in Phase A** (commands in the documents and `docs/TESTLOG.md`): test collection (2,434), the import
  graph and every number derived from it, file:line locations, branch tips and diffs, schema and format constants,
  line counts, the add-on version, the capability tallies from `docs/CAPABILITIES.md`, pid 3192 running (`ps`, read
  only).
- **Cited, not re-run:** pass/fail of the suite, mypy, ruff and catalog check at `fa61ecc`; benchmark results;
  Stop latency; S3 review verdicts.
- **Inferred:** the plane, boundary and status assigned to each module (`tools/planes.tsv`, a judgement from
  docstrings and code); what is "likely first" for Phase C; whether `origin/main` moved after PR #28.
