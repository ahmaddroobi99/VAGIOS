# Dependency graph of `src/voice_os` (Phase A)

**Code described:** branch `docs/gios-phase-a` at `daee39c` = `main` `99666f5` (PR #26) plus the GIOS documents; no
source file differs from `main`. **Written:** 2026-11-11 by Claude Code. Every number on this page comes from
`tools/import_graph.py` and `tools/plane_report.py` in this folder; their full output is in
`tools/import_graph_output.md`, `tools/import_graph.json` and `tools/plane_report_output.md`. Nothing was imported or
run to make it: the tools read the source with `ast`.

Reproduce from the repository root:

```bash
/home/ahmad/Desktop/OS/.venv/bin/python -I docs/gios/phase-a/tools/import_graph.py \
    --json docs/gios/phase-a/tools/import_graph.json > docs/gios/phase-a/tools/import_graph_output.md
/home/ahmad/Desktop/OS/.venv/bin/python -I docs/gios/phase-a/tools/plane_report.py \
    docs/gios/phase-a/tools/collect_only.txt > docs/gios/phase-a/tools/plane_report_output.md
```

## 1. Size and edge classes

- **123 files, 58,886 lines** in `src/voice_os/` (121 modules plus `__init__` and `__main__`).
- **635 internal import edges**, each (importer, imported) pair counted once and put in one class:

| Class | Edges | Meaning |
|---|---:|---|
| module | 438 | runs when the importer loads |
| deferred | 174 | only inside a function body: runs when the function is called |
| typing | 3 | only under `if TYPE_CHECKING:` (`actorschedules → ptt`, `contextstore → report`, `task → snapshot`) |
| dynamic | 20 | `packs.packs()` loads the 20 modules named in `packs.MODULES` with `importlib` (`packs.py:57-77`) |

The deferred class is large (28% of runtime edges). It is how the code breaks load-order cycles, and it is a
documented rule for packs: "a pack that imports controls, registry, runtime, parse, sites or ptt at module level would
find them half-built. Such imports go inside functions (tests/test_packs.py checks it)" (`packs.py:13-16`).

## 2. Cycles (Tarjan's strongly connected components)

| Edge set | Components with more than one module |
|---|---|
| module-level only | **none**: the load-time graph is acyclic |
| module + deferred | one of **56** modules; `autopilot, ptt, stepcheck` (3); `listen, panel` (2) |
| module + deferred + dynamic | one of **62** modules; the same 3 and 2 |
| adding the 3 TYPE_CHECKING edges to module-level | `actorschedules, ptt` (type-only, never runs) |

So the package loads without a cycle, but at run time half of it (62 of 123 modules) is one strongly connected tangle:
any module in it can, through some call path, reach every other. 30 module pairs import each other directly; 17 of
them are a pack module importing `packs` while `packs` loads it dynamically, which is the intended plugin shape. The
other 13:

| Pair (A → B kind / B → A kind; M module-level, D deferred) | What it means |
|---|---|
| `contracts → targets` D / `targets → contracts` M | the typed-contract module reaches into target binding |
| `assistant → llm` D / `llm → assistant` M | the model client and the project-answer module own parts of each other |
| `agent ↔ controls` D/D, `choose ↔ folderpick` D/D, `pagecontrol ↔ pageverify` D/D | sibling helpers calling back |
| `browse → projects` D / `projects → browse` M | |
| `parse → sites` M / `sites → parse` D; `research ↔ sites`; `sites ↔ webcatalog` | phrase parsing and the site allowlist are interleaved |
| `listen → panel` D / `panel → listen` M | the microphone loop calls back into the window |

The 3-cycle `autopilot → stepcheck → ptt → autopilot` exists because `stepcheck` imports `ptt` inside a function
(deferred), to reach the actor's phrase check.

## 3. Hubs

Fan-in is how many modules import it (runtime edges); fan-out how many it imports (module-level + deferred, + dynamic).

| Module | Lines | Fan-in | Fan-out | Test files importing it | Role |
|---|---:|---:|---:|---:|---|
| `paths` | 120 | 36 | 0 | 9 | leaf: `ROOT`, `STATE`, private 600/700 writes |
| `files` | 983 | 27 | 3 | 34 | approved roots and the secret predicates; imports `controls` and `sites` at load |
| `packs` | 129 | 26 | 1 + 20 dynamic | 3 | capability-pack loader |
| `cancel` | 186 | 25 | 0 | 60 | leaf: `CancelToken`, process-group kill |
| `dictation` | 1386 | 25 | 4 | 7 | the window in use, field targets |
| `llm` | 876 | 21 | 5 | 8 | model chain, routes, `scrub` |
| `contracts` | 548 | 18 | 3 (all deferred) | 16 | typed records; **not a leaf** (defers into `dictation`, `pagecontrol`, `targets`) |
| `pagecontrol` | 1279 | 18 | 8 | 16 | Firefox page controls |
| `text` | 85 | 18 | 0 | 2 | leaf: phrase helpers |
| `controls` | 1415 | 15 | 11 | 12 | phrase tables → commands |

The four hubs the brief names:

| Module | Lines | Fan-in (who) | Fan-out | Test files | Notes |
|---|---:|---:|---:|---:|---|
| `ptt` | 1945 | 3 (`__main__`, `panel`, `stepcheck` deferred) | **46** (36 module + 10 deferred) | 25 | the `Actor`: every turn, Stop (`ptt.py:1070` `halt`), its own approvals (`ptt.py:1191`, `1216`); highest fan-out in the package; line budget (section 5) |
| `runtime` | 1261 | 5 (`actorschedules`, `engine`, `installcap`, `ptt`, `stepcheck`) | 23 (19 + 4) | 25 | `Runtime`: plan → `tier_for` → `gate` → bind target → approve → run → verify → audit (`runtime.py:466-845`); the only caller of `policy.gate` (`runtime.py:587`) |
| `registry` | 1150 | 7 (`fileagent`, `fuzzy`, `installcap`, `planning`, `runtime`, `stepcheck`, `targets`) | **38**, all module-level | 37 | composition root of the 145 capabilities: it imports every capability's implementation at load time; `tier_for` at `registry.py:313`, `ROUTED` at `registry.py:1127` |
| `autopilot` | 1092 | 3 (`__main__`, `handsfree`, `ptt`) | 7 (5 + 2) | 8 | narrow: depends on `contracts`, `llm`, `paths`, `stepcheck`, `taskplan` (+ `packs`, `recipes` deferred); line budget |

Reachability over runtime edges: from `__main__` 121 of 123 modules (not `__init__`, and not `xping`, which `procctl`
runs as a separate `python -I xping.py` process); from `panel` 120; from `ptt` 109; from `autopilot` 109 (through
`stepcheck → ptt`); from `runtime` 92; from `registry` 87.

```mermaid
flowchart LR
    main["__main__ (CLI)"] --> panel["panel (window)"]
    main --> autopilot
    panel --> ptt["ptt.Actor<br/>fan-out 46"]
    panel -.-> listen
    listen --> engine["engine (prototype listen)"]
    ptt --> runtime["runtime.Runtime<br/>fan-out 23"]
    ptt --> autopilot["autopilot<br/>fan-out 7"]
    ptt --> orchestrator
    autopilot --> stepcheck
    stepcheck -.->|deferred| ptt
    stepcheck --> registry
    runtime --> registry["registry<br/>fan-out 38"]
    runtime --> policy["policy.gate"]
    runtime --> approvals["approvals.Broker"]
    runtime --> audit
    registry --> packs["packs<br/>20 dynamic"]
    registry --> adapters["38 capability modules<br/>(adapters, cognition, world state)"]
    packs -.->|importlib| packmods["20 pack modules"]
    adapters --> leaves["leaves: paths, cancel, text, a11y"]
```

## 4. Boundary-level view (the directive's section 8 boundaries)

`tools/plane_report.py` groups modules by the proposed boundary each was assigned in `tools/planes.tsv` (see
ARCHITECTURE_INVENTORY.md) and counts module-level + deferred edges between different boundaries.

- **29 boundary pairs import each other** (of 20 groups). Every adapter group is mutually dependent with
  interaction, security, execution, kernel, planning, cognition, memory, world_state, verification and agents.
- Heaviest flows: interaction → adapters 48, security → adapters 31 (the registry importing implementations, and
  `targets` deferring into 13 modules), adapters → interaction 27 (adapters calling `dictation`, `parse`, `text`).
- What the would-be `contracts/` modules import: `contracts → dictation, pagecontrol, targets` (deferred);
  `packs → contracts`; `task → contracts`. What the would-be `security/` modules import: `policy → nothing`;
  `approvals → paths`; `files → controls, paths, sites`; `targets →` 14 modules; `registry →` 38 modules.

Consequence for Phase B: moving existing modules into the section 8 directories would not produce layered packages;
it would produce 29 mutually dependent packages. Only 13 modules import nothing from `voice_os` at all: `a11y`,
`cancel`, `clireadings`, `extract`, `paths`, `policy`, `recall`, `recipes`, `revision`, `sysinfo`, `text`,
`visualcheck`, `xping` (fan-out 0 over module, deferred and dynamic edges). A new contracts layer has to be
added as a true leaf (importing nothing from `voice_os`), with the existing modules adapting to it, rather than
extracted from `contracts.py` as it is.

## 5. Constraints the graph must respect

- `tests/test_size_budget.py` on `main` caps `ptt.py` at 1,987 and `autopilot.py` at 1,159 lines (NFR-005.2). They
  are 1,945 and 1,092. The S3 branch `fix/sec-s3-autopilot-reporting` lowers the caps to exactly 1,945 and 1,092
  (`git show fix/sec-s3-autopilot-reporting:tests/test_size_budget.py`); the S2 addendum already treats those as the
  rule ("neither may grow", `state/backups/program/s2-2026-11-11/S3_ADDENDUM.md`). Any Phase C change that touches
  either file must remove at least as many lines as it adds.
- `tests/test_packs.py` enforces the pack import rule quoted in section 1.
- The graph above is of `main`. The three S3 branches change `agentjobs`, `autopilot`, `codehelp`, `commands`,
  `contextstore`, `fileagent`, `pagecontrol`, `paths`, `procctl`, `schedules`, `taskplan`, `taskstore`, and add a new
  module `readgit.py` (`git diff --stat 99666f5...fix/sec-s3-*`, read 2026-11-11 15:50 UTC). Re-run the tools after
  they land.

## 6. Limits of this graph

- Only `voice_os` internal imports. Third-party and subprocess dependencies (xdotool, wmctrl, xprop, xclip,
  tesseract, arecord, Piper, Ollama, Firefox) are not edges here; `docs/ENV.md` and `docs/ARCHITECTURE.md` §12 list
  them.
- An import is not a call. A deferred edge may sit on a path that never runs in practice; the 62-module component
  means "can reach", not "does reach".
- Calls through objects passed around (`ctx`, the `Runtime` given to capabilities as their context, the `Actor`
  given to packs' `claim`) are not imports and are invisible here. They make the real coupling larger, not smaller.
- `tests_of` counts direct imports only; a test that reaches a module through the actor is not counted for it
  (for example `tests/test_menus.py` exercises `menus` through `tests.test_controls._actor`).
