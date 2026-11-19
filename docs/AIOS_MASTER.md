# AIOS master document — Voice OS (Layla) in one place

**Snapshot:** `main` `4cb28e9` (2026-11-17, PR #62 merged) plus the 2026-11-17 program design (`0733483`), written on
branch `aios/docs` for Ahmad's brief of 2026-11-17. **Refreshed 2026-11-18** on branch `aios/docs-refresh` at
`0139db7`, the integration head of `feat/aios-general-os` (the seven workstreams merged, the review fixes after
`fb898c3` included; §2.1). Counts in §3 were read from the code at `0139db7`; statuses in §4 are judged against `main`,
and a row the branch completes says "Done on `feat/aios-general-os` (not in main)". Nothing here is merged or pushed.

## Contents

1. [How to use this document](#1-how-to-use-this-document)
2. [Vision: from Voice OS to AIOS](#2-vision-from-voice-os-to-aios)
   - [2.1 State at the integration head (2026-11-18)](#21-state-at-the-integration-head-2026-11-18)
3. [The system today](#3-the-system-today)
   - [3.1 The numbers](#31-the-numbers-read-from-the-code) · [3.2 Voice → action pipeline](#32-the-voice--action-pipeline) ·
     [3.3 Subsystems](#33-subsystems-by-domain) · [3.4 Safety model](#34-the-safety-model) ·
     [3.5 State files](#35-state-files)
4. [Requirements catalogue](#4-requirements-catalogue)
   - [4.0 At a glance](#40-at-a-glance) · [4.1 SPEC](#41-spec-m0-to-m7-and-the-cross-cutting-requirements) ·
     [4.2 Phase 7](#42-phase-7) · [4.3 Phase 8](#43-phase-8) · [4.4 Phases 9–12](#44-phases-912) ·
     [4.5 AIOS requirement docs](#45-aios-requirement-documents) · [4.6 20-hour plan](#46-the-20-hour-autonomous-plan-and-the-stage-0-baseline) ·
     [4.7 Inbox specs](#47-inbox-the-aios-build-specification-and-the-deferred-phases-1625) ·
     [4.8 GIOS](#48-gios-phase-a-debt-phase-b-adrs-and-units-phase-c-rfcs) ·
     [4.9 Security](#49-security-sweeps-and-reviews) ·
     [4.10 The 2026-11-17 brief](#410-the-2026-11-17-brief) · [4.11 Contradictions](#411-contradictions-between-documents)
5. [Decisions in force](#5-decisions-in-force)
6. [Known limits, open issues and live checks](#6-known-limits-open-issues-and-live-checks)
7. [Branches and pull requests](#7-branches-and-pull-requests)
8. [Work breakdown: processes and subtasks](#8-work-breakdown-processes-and-subtasks)
9. [Document map](#9-document-map)

## 1. How to use this document

- **What it replaces.** Reading the 211 documentation files at the integration head (about 4.3 MB: `docs/`,
  `README.md`, `AGENTS.md`, `CLAUDE.md`, `PROMPTS.md`; 180 and 3.8 MB at `0733483`) to learn what Voice OS is, what was asked of it, what is built, what waits for Ahmad and
  what comes next. Each row cites the file (or commit, test, PR) it rests on; open the source for the reasons and the
  evidence. Links are relative to `docs/`.
- **What it does not replace.** The standing rules ([AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md)), the
  append-only logs ([DECISIONS.md](DECISIONS.md), [TESTLOG.md](TESTLOG.md), `log.d/`, `status.d/`), the generated
  catalogue ([CAPABILITIES.md](CAPABILITIES.md)) and the live checklists (§6.3). It is a summary; where it and a
  source differ, the source and git win.
- **Which source wins.** git history of `main` and merged PRs > the history of `feat/aios-general-os` (not in
  `main`) > `docs/status.d/*`, `docs/log.d/*` (2026-11-11 to 18, not yet collected) > [STATUS.md](STATUS.md) (last
  folded 2026-11-09/11; stale in parts) > reports and matrices > older plans. Where documents disagree it is said, and
  §4.11 collects the disagreements.
- **Status words (§4).** **Done**: in `main` with automated tests, and any live check passed or none is needed.
  **Done on `feat/aios-general-os` (not in main)**: built and tested on the integration branch, not merged; where the
  cell adds "live Manual-pending", Ahmad's live check remains too (§4.0 counts these as "+ n on branch").
  **Partial**: part in `main` (the cell says what is missing). **Open**: not built in `main` (the cell says what the
  branch has, if anything). **Manual-pending**: the automated part is in `main`; only Ahmad's live check at the machine
  remains (§6.3 names where its steps are). **Deferred**: postponed by a decision or by the brief itself.
  **Superseded**: replaced by a later decision or design.
- **Inference.** "(inferred)" marks a claim read from code or context rather than stated in a source.
- **Three numberings.** SPEC milestones M0–M7 ([SPEC.md](SPEC.md) §13), Ahmad's phase briefs (Phase 6–12 of this
  repository, Phase C of GIOS) and the inbox specification's phases 0–25 are separate. "Phase 7" is not SPEC M7, and
  neither is inbox phase 7 (§4.7 maps them).
- **Keeping it current.** Update §3 from the code (the commands in §3.1), §4 statuses when a PR merges, §6.3 when
  Ahmad runs a live check, §7 from `gh pr list`. Do not edit STATUS, DECISIONS or TESTLOG from a batch branch.

## 2. Vision: from Voice OS to AIOS

**The product in one sentence.** Speech is the input; Layla, a voice-first operating layer on Ahmad's X11 Linux
desktop, types or carries out the action, with every action's risk computed in code, approved when it matters,
verified afterwards and logged ([SPEC](SPEC.md) §1, [README](../README.md)).

**How the briefs led here** (each later brief built on, and sometimes replaced, the earlier ones):

| Date | Brief | What it asked | Where it stands |
|---|---|---|---|
| 2026-10-28 | [requirements/REQUIREMENTS.md](../requirements/REQUIREMENTS.md), [SPEC.md](SPEC.md), [AGENTS.md](../AGENTS.md) | Voice in, action out; milestones M0–M7 with gates; tiers 0–4; deterministic fast path; no covert recording | M0–M6 approved gate by gate on 2026-10-28; M7 never opened as a gate, its content came through Phases 7–12 and Phase C (§4.1) |
| 2026-10-28 | Inbox build specification and phases 16–25 (`OS-req-Claudi/inbox/`) | A separate AIOS product (phases 0–15, local-first, gateway and phone) | Not built here: its own repo `~/Desktop/aios` sits at its phase 0; CLAUDE.md forbids starting that run here (§4.7) |
| 2026-10-30 | "AIOS — Master Engineering Prompt" | Adapt an existing repo into a general AIOS | Built into Voice OS rather than a new tree ([DECISIONS 2026-10-30 "The AIOS brief is built into Voice OS"](DECISIONS.md)) |
| 2026-10-31 / 11-01 | [AIOS_NEXT_STEPS_REQUIREMENTS](AIOS_NEXT_STEPS_REQUIREMENTS.md) (Stages A–I), [AIOS_DETAILED_REQUIREMENTS](AIOS_DETAILED_REQUIREMENTS.md) (130 ids) | Release gates, a detailed SRS: speech, context, desktop, web, dev, planning, models, memory, security | Mostly Partial; the matrix ([TRACEABILITY](TRACEABILITY.md)) dates from 2026-11-02 (§4.5) |
| 2026-11-01 | Autonomy (PR #4/#5), OpenRouter as "the brain" | Autopilot: one spoken goal → checked plan → verified steps; cloud planning | Built ([AUTONOMY](AUTONOMY.md)); live checks pending |
| 2026-11-03 | Phase 6 (orchestration), the reasoning layer | Goals understood, planned and carried out across applications | Merged ([DECISIONS 2026-11-03 "Phase 6"](DECISIONS.md)) |
| 2026-11-04 to 11-07 | Phase 7 ([AIOS_REQUIREMENTS_PHASE7_8](AIOS_REQUIREMENTS_PHASE7_8.md)) | Firefox Bridge, verified web picks, memory, reversible files, agent jobs; REQ-P7-001..007 | Merged (PRs #6–#16); live acceptance not run (§4.2) |
| 2026-11-08 | Phases 8–12 "approved for all" ([PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md)), 20-hour mission | Bound steps, observed effects, supervision, project memory, benchmark; perception, agent pipelines, long tasks, schedules | All slices merged (PRs #17–#25); several Partial (§4.3, §4.4) |
| 2026-11-08 to 11-11 | Security sweeps S0–S3 | 114 items in 25 batches, fixed test-first | All merged (PRs #23, #24, #26, #44) (§4.9) |
| 2026-11-10 | Layla | The assistant's name, voice and wake words | Merged (PR #24); live check pending |
| 2026-11-11 | GIOS / AIOS-X 2031 (`docs-GIOS/`) | Long-range direction: 12 planes, contracts, five generations; gated phases A–D | Phase A, B, RFCs merged; Phase C in progress (§4.8) |
| 2026-11-14 to 11-16 | Phase C directives: C0 baseline, read-only strict, "safe direct" commands, C1 action registry, I-1 "ask every time" | Foundation before features: one contract per action, nine inconsistencies fixed first | C0, C0.x, C1 design, I-1 merged (PRs #49–#62); I-3, I-4, I-5, I-9 and C1.1, C1.2, C1.3, C1.5 Done on `feat/aios-general-os` (not in main; `2ec8477`, `fb898c3`); I-2, I-6, I-7, I-8 and C1.4 open |
| 2026-11-17 | The general operating layer ([aios/GENERAL_OS_DESIGN.md](aios/GENERAL_OS_DESIGN.md) §0) | See below | Done on `feat/aios-general-os` (not in main): seven workstreams merged, four reviews, their high findings fixed; live checks Manual-pending (§2.1, §8.1) |

**The 2026-11-17 brief** (Ahmad, condensed in the design's §0), and what answers each point:

| # | Ahmad asked for | Answered by | Status |
|---|---|---|---|
| 1 | Finish the project: every requirement checked as applied; delivered as one piece; all documentation summarised in one, the remaining work split into subtasks | This document (DOCS); integration on `feat/aios-general-os` | This file: §4 and §8, refreshed at the integration head. Integration: Done on `feat/aios-general-os` (not in main); the merge into `main` is Ahmad's word |
| 2 | Voice to action with the effect model (C1: every action declares what it does to the world) | EFFECTS (C1.1, C1.2, C1.3, C1.5) after SAFETY (I-4, I-5, I-9, I-3) | Done on `feat/aios-general-os` (not in main); live Manual-pending |
| 3 | A general autonomous operating layer: coding help, writing ideas, a real-time logger and dashboard, reading the screen, moving between tabs and folders, browsing, the editor and its agents, editor extensions and their properties, any OS setting | Existing subsystems (§3.3); CONSOLE (dashboard and live log); NAV (editor extensions, OS settings) | CONSOLE and NAV Done on `feat/aios-general-os` (not in main); live Manual-pending |
| 4 | Clean code and folders | REFACTOR (design §8), on its own branch after integration | Open: not started; ADR-0003 against Ahmad's RC1 plan, which asks for it on a separate branch (integrator decision 9, §4.11) |
| 5 | A System Design Studio with version control (one design per version, diffs, a product lifecycle) | STUDIO (`voice_os.studio`) | Done on `feat/aios-general-os` (not in main); live Manual-pending |
| 6 | A Theater ("movie OS"): watch about an hour of an agent at a desk in a fictional company over a five-year lifecycle; each episode kept as a memory | THEATER (`voice_os.theater`) | Done on `feat/aios-general-os` (not in main); watching it live Manual-pending |

### 2.1 State at the integration head (2026-11-18)

> **Branch.** `feat/aios-general-os` (worktree `.claude/worktrees/aios`), base `main` `4cb28e9`, head `0139db7`: one
> merge commit per workstream, then the integration's own commits and the review fixes. Not pushed, not merged, no PR
> ([status.d/aios-general-os](status.d/aios-general-os.md), [log.d decisions](log.d/2026-11-18-aios-general-os.decisions.md)).
> After `0139db7` the branch gained `5d8a528` (the I-5 and I-3 addenda), `544760c` and `8d67845` (fixes from the
> re-check of `0139db7`: AI and MCP extension settings refused, borrowed object stores and stdin closed for git, the
> Theater index rebuild loop, a sub-folder project test, "continue writing"), `c58b4c8` (the review round's records),
> `91fe1c9` ([RC1 report](aios/RC1_REPORT.md)) and this refresh. **Whole suite at `c58b4c8`: 3133 passed, 0 failed,
> 9016 subtests, 394 s** (`suite-c58b4c8.txt`); `ptt.py` is 1,881 lines there. Counts below were read at `0139db7`.
>
> **What each workstream delivered** (merge order; reports in the main checkout's untracked
> `state/backups/program/aios-2026-11-17/`):
> - **DOCS** (`d0c1ace`): this document and README's "Start here" line.
> - **STUDIO** (`d54bebb`): `voice_os.studio`, `voice-os studio`: one design snapshot per git version, component,
>   dependency, class and sequence diagrams, diffs, a console app.
> - **THEATER** (`11a157f`): `voice_os.theater`, `voice-os theater`: an hour-long episode at a fictional company's desk
>   from a design version, over a 20-quarter projected lifecycle, kept as a memory.
> - **CONSOLE** (`1f1faee`): `voice_os.console`, `voice-os console`: a local, read-only Live page (voice → action →
>   effect per audit record) and Dashboard; "open the console" by voice.
> - **NAV** (`5bf643f`): 13 capabilities: editor extensions by their properties, editor settings set and undone at
>   tier 2, desktop settings read, set and undone from a 22-setting allow-list.
> - **SAFETY** (`2ec8477`): I-4, I-5, I-9, I-3, each a write-up and failing tests first, then the fix.
> - **EFFECTS** (`fb898c3`): C1.1, C1.2, C1.3, C1.5: `effects`, `category`, `reversible`, `rollback` on all 160
>   capabilities (`CONTRACT_SCHEMA` 2), the owner table `authz.OWNER_TIERS` failing closed, the 60-path table and its
>   ratchets, the gate's `contracts` check.
> - **Integration** (`5ec053a`, `85eeebe`, `c16b93f`, `1dc873c`, `940e147`): apps read the console's own state
>   folder; README fix; an isolation test (the three web apps cannot act on the desktop); records; the
>   [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md) and [rollback](aios/RC1_ROLLBACK.md).
>
> **Review outcome.** Four independent reviewers of `fb898c3` (authorisation and effects; the local web surface; NAV;
> architecture): approve with fixes three times, request changes once (web). The five high findings are fixed:
> the Theater's token key (`6907ca3`), paused writing taking commands without her name (`e3b6e64`, present in `main`
> too), the Studio running a repository's `gpg.program` and the Theater a repository's `core.sshCommand`
> (`484db2d`), editor settings that could switch off Claude Code's permission prompts (`7df8322`). Mediums fixed in
> the same commits and in `cea2fba` (connection cap, token out of argv, a locked Theater index) and `0139db7` (a
> Studio → Theater end-to-end test); this refresh answers the architecture review's M3. Left open for Ahmad: two
> mediums (unnamed "compose" during Mousepad dictation; "clear this field" deleting the person's text at tier 1:
> the I-5 and I-3 addenda) and the lows (§8.1, "REVIEW").
>
> **Whole suite at `0139db7`:** 3126 passed, 0 failed, 9013 subtests, 410.67 s (runner peak RSS 944,092 KiB;
> `state/backups/program/aios-2026-11-17/suite-0139db7.txt`). At `fb898c3`: 3110 passed, 0 failed, 8971 subtests.
> Counts at the head: 160 capabilities (tiers 71/63/19/7), every one with declared effects; 429 phrases act without
> her name; `ptt.py` 1,882 lines (§3.1).
>
> **Waits for Ahmad.** (1) The live checks: nothing was run live; every step of the RC1 checklist and §6.3 is
> Manual-pending. (2) The merge decision: `feat/aios-general-os` into `main` (one branch, one merge commit per
> workstream), the push, then PRs #63 and #64. (3) The overnight decisions, each "decided overnight, for Ahmad to
> confirm": the D-items of the I-3, I-4, I-5 and I-9 write-ups, EFFECTS 1–8, the NAV and CONSOLE entries and NAV's
> open issues, STUDIO D1–D8, THEATER D1–D13 and integrator decisions 1–9 (`log.d/2026-11-17-aios-*.decisions.md`,
> `log.d/2026-11-18-aios-general-os.decisions.md`; §8.10). (4) The REFACTOR branch and the RC1 report, not started.

## 3. The system today

### 3.1 The numbers (read from the code)

Measured at `0139db7` (the integration head; first written at `0733483`, whose `src/` is `main` `4cb28e9`) by
read-only introspection (`PYTHONPATH=src python -c "from voice_os.registry import CAPABILITIES; …"`,
`installcap.browser_capabilities()`, `packs.packs()`); the app was not started. The distributions (method,
verification, target, contract flags, C1 fields) are over the registry's capabilities, as before; "in main" gives the
`4cb28e9` value where it differs.

| What | Count | Source |
|---|---|---|
| Modules in `src/voice_os/` | 181, 74,331 lines (in main 131, 62,230): the flat package ([ADR-0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md)) plus four sub-packages on the branch, `console` (12 files), `nav` (6), `studio` (16), `theater` (13) | `find src/voice_os -name '*.py'` |
| Test files | 153 `tests/test_*.py` (in main 129), plus `conftest.py`, fixtures, the benchmark suite | `ls tests/test_*.py` |
| Whole suite | 3133 passed, 0 failed, 9016 subtests at `c58b4c8` (394.19 s); 3126 passed, 0 failed, 9013 subtests at `0139db7` (410.67 s); 3110 passed, 8971 subtests at `fb898c3`. In main: 2780 passed, 0 failed at `844fd50`; 2780 passed, 7027 subtests at `4cb28e9` (recorded in PR #63, not merged) | `state/backups/program/aios-2026-11-17/suite-0139db7.txt`; [log.d integration testlog](log.d/2026-11-18-aios-general-os.testlog.md); [log.d I-1 fix testlog](log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md) |
| Static checks | `mypy --strict src` clean, `ruff` clean, catalogue current, the gate's `contracts` check (C1.5): each PASS in the gate run before this refresh's commit (base `4cb28e9`, head `0139db7` plus this document) | `scripts/gate.py` run before this refresh's commit ([log.d docs-refresh testlog](log.d/2026-11-18-aios-docs-refresh.testlog.md)) |
| Capabilities | 159 in `voice_os.registry.CAPABILITIES`; 160 with `install_extension`, which `installcap.browser_capabilities()` adds (this explains the one-capability difference between [CAPABILITIES.md](CAPABILITIES.md) and the C1 inventory). In main 145 and 146; the branch adds `open_console` and NAV's 13 | introspection |
| By base tier | 0: 71 · 1: 63 · 2: 19 · 3: 6, plus `install_extension` = 7 · 4: none registered (tier 4 means "never"). In main 64 · 60 · 15 · 7 | `Capability.tier` |
| Argument-dependent tier | 22 declare `tier_of` (e.g. `press_keys`, `click_pointer`, `summarize_page`, and `page_control` since I-3); 24 capabilities' tier actually rises at run time, each pinned in `GOLDEN_TIERS` (the [C1 inventory](gios/phase-c/C1_ACTION_INVENTORY.md) counted 17 at `8fbc3bb`) | `Capability.tier_of`; `../tests/test_c1_contracts.py` |
| Method | read 52 · subprocess 44 · file 22 · keys 16 · model 10 · click 7 · atspi 4 · speech 4 | `Capability.method` |
| Verification level | effect 83 · self_reported 67 · delivered 9 (in main 76 · 60 · 9) | `Capability.verify_level` |
| Target kind | none 37 · window 33 · project 23 · folder 15 · tab 15 · app 12 · site 12 · file 7 · job 5 | `Capability.target_kind` |
| Other contract flags | idempotent 80 / not 79 · private (audit keeps lengths) 46 · the `memory` effect (changes what Voice OS keeps; blocked in read-only) 6, the same six that had `stores`, a field C1.1 removed · preview before approval 10 · `bind` (exact arguments before the tier) 34 | `Capability` fields |
| C1 contract fields (on the branch, `CONTRACT_SCHEMA` 2) | effects: pointer 59 · spawn 41 · keys 31 · network 28 · file_write 24 · cloud_send 17 · clipboard 13 · type 8 · memory 6 · signal 5; the empty set (only reads) 51 · reversible yes 109 / partial 31 / no 19 · a `rollback` capability named on 54 · 12 categories (desktop-app-control 44, search-information 29, filesystem 28, …). None in main | `Capability.effects`, `.reversible`, `.rollback`, `.category`; `voice_os.authz` |
| Capability packs | 23 packs, 84 capabilities (in main 20 and 70); new: console (1), editor extensions (9), desktop settings (4) | `packs.packs()` |
| Tier 3 capabilities | `force_stop_app`, `install_option`, `send_message`, `start_agent_job`, `start_agent_pipeline`, `submit_form`, `install_extension` | introspection |
| Tier 2 capabilities | `apply_change`, `close_window`, `explain_with_claude`, `move_back`, `move_download`, `move_files`, `organize_files`, `rename_files`, `restart_app`, `run_tests`, `save_summary_file`, `set_editor_setting`, `set_os_setting`, `stop_app`, `undo_change`, `undo_editor_setting`, `undo_files`, `undo_os_setting`, `use_option` (the four settings ones on the branch only) | introspection |
| Firefox Bridge add-on | version 0.2.2 (`../browser-extension/voice-os-bridge/manifest.json`); never paired live | manifest |
| Runtime and tools | Python ≥ 3.14; `vosk==0.3.45`, `anthropic==1.15.0`; dev `pytest 9.0.3`, `mypy 1.19.1`, `ruff 0.16.10` | `../pyproject.toml` |
| Models | cloud chain in `../config/cloud-models.txt` and `../config/agent.txt` (DeepSeek v4.1 flash via OpenRouter first, then GPT-4o, Groq, Gemini, Cerebras, free routers); local `qwen3:0.6b` at `127.0.0.1:11434` as last resort (installed or not: unverified) | config files |
| Command line | `voice-os panel` (default) · `listen` · `check` · `memory` · `hear` · `install` · `uninstall` · `autostart` · `bridge` · `run`; on the branch also `console` · `studio` · `theater` | `../src/voice_os/__main__.py` |

### 3.2 The voice → action pipeline

One spoken command, end to end ([ARCHITECTURE](ARCHITECTURE.md) §3–§5 draws it; the modules are in `../src/voice_os/`):

| # | Stage | Modules | What happens | Safety property |
|---|---|---|---|---|
| 1 | Capture | `listen` (`record_utterance` hands-free, `record_held` for the button or Space) | `arecord`; loudness segments speech; short sounds dropped | Microphone on only while held or listening; lamp always visible; audio never leaves the machine |
| 2 | Speech to text | `stt`, `panel.decode_hold` | Vosk small model: a grammar pass over every fixed phrase (`parse.command_grammar`, `config/spoken-names.txt`), then a free pass | Offline; no model or network |
| 3 | Addressing | `handsfree.Gate.admit`, `layla` | Acts on: "Layla …" (and hey/hi/ok), a simple fixed phrase of tier 0–1 with nothing waiting ("safe direct", PR #58), an 8 s follow-up, the 30 s conversation, stop words, approval answers, dictation | Anything else is shown as not addressed and does nothing |
| 4 | Actor | `ptt.Actor.accept`, `agent`, `fuzzy` | Stop, approve/reject, dictation, help, several commands in one breath (to the orchestrator), did-you-mean at dead ends | Stop is always safe; supervision words never grant |
| 5 | Fast path (no model) | `runtime.plan` → `commands.spoken_line`, `files.interpret`, `parse.parse` (`controls.control_command`, `packs.match`), site and search matchers, `webplace` | A phrase becomes a Task of typed steps | Deterministic; unknown phrases plan nothing |
| 6 | Planner (open-ended goals) | `recipes` (no model), `taskplan`, `planning`, `autopilot`, `llm.ModelChain`, `cloudsend` | A model proposes a JSON plan; each step is re-planned by the fast path (`stepcheck`) | Only registered capabilities; content sent to a cloud model asks first (I-1) |
| 7 | Contract | `registry`, `contracts.Capability`, `ActionSpec` (format 4); on the branch `authz` (C1.1, C1.2) | Each step carries capability, checked arguments, target, tier, retries, idempotence, timeout, verify method; on the branch also its declared effects, category, reversibility and rollback (`CONTRACT_SCHEMA` 2) | Required fields with no default (M8.1; the C1 fields too) |
| 8 | Claim and bind | `Runtime._claimed`, `Runtime._bind`, `targets.locate` | Exact arguments and target identity (window id + pid, tab, project, file, form) before any tier | The approval covers what will run |
| 9 | Policy | `registry.tier_for`, `registry.validate`, `policy.gate` | Tier computed from capability and arguments | Never from a model or a page; read-only and dry run block; tier 4 refused |
| 10 | Approval | `approvals.Broker` | Tier 2 waits for "approve", tier 3 for "approve submit": 15 s for a runtime step (`runtime._APPROVAL_SECONDS`), 30 s for the actor's own questions such as a send or a submit (`ptt.CONFIRM_SECONDS`) | Single use, bound to capability, argument and preview digest, target fingerprint, tier, deadline |
| 11 | Run | `Runtime._once`, `cancel`, `snapshot` | Worker thread within `timeout_s`; a cancel token between and during steps; process groups killed on Stop | Tier ≥ 2 refused on stale context; Stop to last side effect 280–300 ms on fakes |
| 12 | Verify | each `verify()`, `visualcheck`, `pageverify`, `forms` re-read, `stepcheck` | Outcome: succeeded, failed, blocked, cancelled, waiting, unknown | "Unknown" (may have happened) is never retried |
| 13 | Record and reply | `audit.AuditLog`, `taskstore`, `speech`, `orb`, `panel`; on the branch the console's Live page reads it | `state/audit.jsonl` (on the branch with the keys `effects`, `contract_schema`, `category`, `reversible`, `rollback`, `step_tier`); task checkpoints; Piper speaks; the orb lamp shows Done, Failed, Refused, Stopped, Unconfirmed or Approval | Secrets scrubbed; private capabilities keep lengths only; the new keys hold contract data and the computed tier, never words |

Known gaps in the chain: 60 acting paths outside the runtime have no contract and 36 of them write no audit row (on
the branch each has a test-held row with its tier and effects, C1.3); a planned step can be taken outside the gate
(I-9, fixed on `feat/aios-general-os`, not in main); a spoken Stop is not heard while a step runs (§6.1).

### 3.3 Subsystems by domain

| Domain | Modules | What it does today | Main limits (§6.1) | Docs |
|---|---|---|---|---|
| Speech and voice | `listen`, `stt`, `speech`, `handsfree`, `layla`, `ptt`, `parse`, `fuzzy`, `text`, `dictate` (the `listen` prototype) | Push-to-talk and hands-free; Layla (Piper Amy, espeak fallback); "safe direct" commands; did-you-mean | Small Vosk model; no barge-in; spoken Stop only between steps; mishearings of "approve" | [USER_GUIDE](USER_GUIDE.md), [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) |
| Desktop | `apps`, `appcatalog`, `windows`, `desktop`, `keyactions`, `menus`, `clicks`, `hints`, `screen`, `a11y`, `awareness`, `context`, `xping`, `procctl`, `media`, `motion`, `sysinfo`, `desktopitems` | Open and focus apps, windows, keys and pointer, clicks by words or numbers, "where am I", quit/force quit, media and volume | X11 only; OCR-calibrated on one VS Code window; one monitor | [ARCHITECTURE](ARCHITECTURE.md) §8 |
| Browser and the Bridge | `sites`, `webcatalog`, `webplace`, `webresults`, `browse`, `pagecontrol`, `pageverify`, `bridge`, `research`, `resultlist`, `extension`, `installcap`, `amo`; add-on `../browser-extension/voice-os-bridge/` | Allowlisted sites, ~160 catalogue sites, any place by name, results by rank, page reading, verified navigation; add-on reports visible controls; add-on installs in a throwaway profile | Bridge never paired live; add-on trusts any listener; title-only "likely success" | [phase7/browser](phase7/browser.md) |
| Dictation, writing, forms | `dictation`, `writing`, `draft`, `copying`, `forms`, `rewrite`, `revision`, `resume`, `session` | Dictation into a proven field; Mousepad writer; form preview, fill (tier 2) and submit (tier 3, re-read after); rewrites as previews; factual resume drafts | No resume tailoring; no field length limits; password fields not detected by type | [USER_GUIDE](USER_GUIDE.md) |
| Files | `files`, `fileagent`, `folderpick`, `folders`, `homefiles`, `fileops`, `fileplan`, `filejournal`, `organize`, `makefiles`, `paths` | Search approved roots, files and folders by meaning, reversible file plans with a journal and "put everything back" | Files only, never folders; bounded discovery | [phase7/fileops](phase7/fileops.md) |
| Development and coding agents | `projects`, `editor`, `codehelp`, `assistant`, `commands`, `clispeak`, `clireadings`, `devtools`, `readgit`, `patches`, `patchfiles`, `fixes`, `autofix`, `testgen`, `projectreport`, `agents`, `termagents`, `agentjobs`, `agentpipes` | Explain a project, allowlisted command lines, run tests, propose/apply/undo patches, tests by voice, Codex and Claude Code as read-only tier-3 jobs and pipelines | Read-only is an instruction, not a sandbox; I-4 (`propose_fix` binding) fixed on `feat/aios-general-os`, not in main | [phase7/agents](phase7/agents.md), [phase10/agent-pipelines](phase10/agent-pipelines.md) |
| Memory | `contextstore`, `remember`, `recall`, `report`, `sessiononly`, `restricted` | `state/context.sqlite3` (schema 2, by project), remember/correct/forget by voice, recall from the audit log | Pending writes lost on a crash; forgets ask nothing (I-8) | [phase7/memory](phase7/memory.md), [architecture/memory](architecture/memory.md) |
| Planning, autopilot, long tasks, schedules | `agent`, `engine`, `orchestrator`, `taskplan`, `planning`, `stepcheck`, `recipes`, `autopilot`, `longtask`, `supervise`, `recovery`, `schedules`, `actorschedules`, `everyday`, `taskstore`, `lifecycle_states` | Several steps per sentence, checked model plans, recovery by failure class, voice supervision, long tasks with budgets and checkpoints, in-app schedules and a download trigger | Actor-only steps refused in plans; supervision only between steps | [AUTONOMY](AUTONOMY.md), [architecture/task-orchestration](architecture/task-orchestration.md) |
| Perception | `perception`, `visualcheck`, `snapshot`, `screen`, `context` | Fused elements (accessibility, Bridge, OCR), "where is", before/after window signatures, freshness of what was seen | No region signatures; `run_click` keeps its own lookup | [PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md) p9 |
| Models and choice | `llm`, `models`, `cloudsend`, `choose`, `options`, `extract` | Provider chain with routes, local model if it fits, the I-1 disclosure, choosing among on-screen options | Cloud-first chain; I-2 open | [AUTONOMY](AUTONOMY.md) |
| UI | `panel`, `orb`, `lifecycle`, `memwatch` | The orb and details window, Settings, start at login, one instance, memory watch | — | [USER_GUIDE](USER_GUIDE.md) |
| Contracts and safety core | `contracts`, `registry`, `packs`, `policy`, `approvals`, `runtime`, `cancel`, `targets`, `audit`, `task`, `taskstore`; on the branch `authz` | One capability contract, tiers in code, one broker, the audit log; on the branch every capability declares its effects, category, reversibility and rollback, and the owner table (`authz.OWNER_TIERS`) gives the actor's, the forms' and the writer's questions their tiers, failing closed | One `policy.gate` caller; two audit writers; the lease's tier is still a literal (`approvals.py:187`) | [gios/phase-c/C1_ACTION_REGISTRY](gios/phase-c/C1_ACTION_REGISTRY.md), [ARCHITECTURE](ARCHITECTURE.md) §11 (on the branch) |
| Development gate | `devgate`, `devgit`, `devlogs`; `../scripts/gate.py` | Checks before each agent commit: types, lint, catalogue, budgets, logs, secrets, trailers, microphone claims, revert; on the branch also `contracts` (C1.5) | Local only; no CI | [process/PS2_WORKFLOW](process/PS2_WORKFLOW.md) |
| On `feat/aios-general-os` (not in `main`) | `voice_os.console`, `voice_os.studio`, `voice_os.theater`, `voice_os.nav` with `editorext` and `ossettings` | A local, read-only dashboard and live voice → action → effect log; system design per git version (diagrams, diffs); the Theater's hour-long episodes kept as memories; editor extensions by property, editor and desktop settings changed at tier 2 with preview, read-back and undo | Nothing tried live; in the embedded console a Studio analysis runs inside Voice OS; VS Code's default profile only; agent and security settings refused by voice; the lifecycle is a labelled projection | [aios/GENERAL_OS_DESIGN](aios/GENERAL_OS_DESIGN.md), [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md) |

### 3.4 The safety model

| Tier | Meaning ([CAPABILITIES](CAPABILITIES.md)) | What the person says | Base count | Examples |
|---|---|---|---|---|
| 0 | Read only | Nothing; runs at once | 71 (64 in main) | `read_page`, `list_windows`, `recall_context`, `where_am_i` |
| 1 | Reversible, ordinary | Nothing; the plan is shown | 63 (60 in main) | `launch_application`, `open_site`, `switch_tab`, `click_control` (plain label) |
| 2 | Changes something that matters | "approve" (15 s for a runtime step) | 19 (15 in main) | `move_files`, `apply_change`, `run_tests`, `close_window`, `stop_app`; on the branch `set_os_setting`, and "click close" or "click save" (I-3) |
| 3 | Leaves the computer or is final | "approve submit" (15 s for a runtime step, 30 s for the actor's own questions); hands-free needs "Layla, approve submit" or the button | 7 | `send_message`, `submit_form`, `force_stop_app`, `install_extension`, agent jobs |
| 4 | Never | Refused | 0 | privileged arguments (`registry._PRIVILEGED`), system commands, shutdown, formatting |

- **Policy is code.** The tier comes from the capability and its arguments (`registry.tier_for`, `tier_of`); a click
  whose label holds a consequential word (send, buy, pay, delete, install, publish …) is tier 3; page words may raise
  a tier, never lower it ([§5.2](#52-safety-policy-and-approvals)).
- **Effects (on `feat/aios-general-os`, not in main).** Every capability declares what it does to the world (keys,
  pointer, type, clipboard, spawn, signal, file_write, cloud_send, network, memory), its category, whether it can be
  undone and by what; the audit records them with the computed tier; the gate fails a branch that breaks a contract
  (C1.1–C1.3, C1.5). No tier was lowered and no approval removed (review of `fb898c3`).
- **Approvals** are single-use, bound to the prepared ActionSpec digest (preview and target included); a changed
  target, an expired or reused grant is refused (M8.1, PRs #20, #23). "yes" is never an approval.
- **Read-only and dry run** (`--read-only`, `--dry-run`): no persistent change to protected state, no external change;
  the audit sinks and Ahmad's named exceptions excepted (PRs #49, #50, #57).
- **Hands-free and the wake word.** Layla (PR #24). "Safe direct" (PR #58): with nothing waiting, a whole fixed
  phrase of tier 0–1 acts without her name (406 such phrases in main after I-1; 429 on the branch, the 23 added being
  the new packs' reads and opens); clicks, writing, recipes, run-time tiers and anything that deletes, cancels,
  overwrites or sends need her name; while an approval waits only its answers, stop words and named speech act. On the
  branch, task commands said while dictating are typed as words (I-5), and paused writing takes only the resume words
  and stop without her name (`e3b6e64`). PR #63 (not merged) records that hands-free was turned off in the running
  process until the I-1 live checks are done.
- **Cloud disclosure (I-1, PRs #61, #62).** "Ask every time": before the person's words or a page's text go to a cloud
  model, the question names the provider(s) and the data; the approval is bound to the route and the data; read-only
  refuses; no bound route fails closed (`voice_os.cloudsend`). Still open: I-2 (free questions, compose, autopilot
  planning send without a question).
- **Untrusted input** (pages, files, agent answers) reaches a model only as quoted data and can never choose a
  capability, a tier or an approval; one secret predicate scrubs prompts and audit values; keys only from the
  environment or `~/.config/voice-os/.env` (mode 600).
- **Verification and honesty.** Success comes from `verify()`, never from a model; an unverified send or submit is
  said as unconfirmed and never retried; private capabilities log lengths only.
- **Stop.** Button, Escape, or a spoken stop between steps ends the task's own workers (never the user's apps), drops
  grants and kills process groups. The open safety findings are I-2, I-6, I-7 and I-8 (§4.8), C1's 11 smaller items
  and the review items of §8.1; I-3, I-4, I-5 and I-9 are fixed on `feat/aios-general-os` (not in main).

### 3.5 State files

Everything Voice OS creates under `state/` is mode 600 in 700 folders (old files in the main checkout keep 664/775
until Ahmad's one-time chmod). Full table: [ARCHITECTURE](ARCHITECTURE.md) §13.

| Path | Holds | Format and rule |
|---|---|---|
| `state/audit.jsonl` | Every step: goal, capability, arguments, tier, approval, outcome, verified, evidence; on the branch also `effects`, `contract_schema`, `category`, `reversible`, `rollback`, `step_tier` | Append-only, never rotated; secrets scrubbed; private = lengths; keys only added, none renamed ([RC1 rollback](aios/RC1_ROLLBACK.md) §1) |
| `state/approvals.jsonl` (+ `.old`) | Asks, grants, refusals: ids, capability, tier, digest; never arguments | Append-only, rolled at 256 KB |
| `state/tasks.sqlite3` | Multi-step tasks, steps, checkpoints, budgets, confirmations, results | SQLite schema 4; lifecycle transitions enforced (PR #48); one-way migrations |
| `state/context.sqlite3`, `state/context-forgets.json` | Remembered context by project; forgets the file refused | Schema 2 (one-way); secure_delete; 7-day expiry |
| `state/autopilot.json` | An unfinished autopilot plan | Written whole (temp, fsync, rename) |
| `state/schedules.json` | Schedules and the download trigger, with the approved capability and tier | Format 1; planned again when it fires |
| `state/settings.json` | `hands_free`, `ui`, `browser_bridge`, first-run answer | Written whole |
| `state/agentjobs/` (`pipelines/`) | Coding-agent jobs and pipelines | Kept 30 days, at most 50, output capped at 16 MB |
| `state/fileops/` | File-plan journals for undo | Never written by tests (PR #56) |
| `state/patches/`, `state/test-runs/`, `state/commands/`, `state/reports/`, `state/resume-drafts/` | Proposed diffs and originals, test output, command output, saved reports, resume versions | New files only |
| `state/form-drafts.jsonl` | Form previews: labels and value lengths | Append-only |
| `state/browser-bridge.token` | The add-on pairing token | 600, re-made if readable by others |
| `state/logs/` (`panel.log`, `memory.log`, `model-usage.jsonl`, `models.jsonl`) | Errors, memory samples, per-request model usage (never prompts) | Rolled by size |
| `state/firefox-*` | Throwaway Firefox profiles for add-on installs | Firefox writes inside |
| `state/profile.json` | Ahmad's own profile facts | Read only; Voice OS never makes it |
| `state/studio/<slug>/` (branch) | One design snapshot per analysed version (`aios.design/1`) and `index.json` | Only when a project is analysed; atomic writes; never pruned (review L5) |
| `state/theater/memories/`, `state/theater/exports/` (branch) | Episodes kept as memories (`aios.episode/1`), their index, exported players | Index updated under a file lock (`cea2fba`); deleted only by `voice-os theater --delete` |
| `state/nav/` (branch) | `os-settings.jsonl` (each desktop-setting change and its old value) and the editor-settings journal with a backup of `settings.json` per change | Intent written before the change; backups never pruned (review of NAV) |
| `~/.config/voice-os/.env` | Provider keys | Must be 600 or it is ignored; never logged, spoken or prompted |

## 4. Requirements catalogue

Every requirement source, one row per requirement (trivially similar sub-items grouped), with its status judged
against `main` `4cb28e9` and the evidence it rests on; a row the integration branch completes says "Done on
`feat/aios-general-os` (not in main)" (refreshed at `0139db7`, 2026-11-18). Status words are defined in §1. Ids are the
sources' own where they have them; otherwise short ids made here (`SPEC-M1.5`, `DET-FLOW`, `SR-1101-3`, `AIOS-17-3c`
…). Live parts are Manual-pending: no live, microphone, Bridge-pairing or agent-job check after 2026-10-31 has a
record, and none was run on the branch.

### 4.0 At a glance

"+ n on branch" in the Done column: n rows Done on `feat/aios-general-os` (not in main), counted out of the other
columns; live parts of those rows are still pending.

| § | Source | Rows | Done | Partial | Open | Manual-pending | Deferred | Superseded |
|---|---|---|---|---|---|---|---|---|
| 4.1 | SPEC M0–M7 and cross-cutting | 111 | 66 + 1 on branch | 30 | 1 | 13 | 0 | 0 |
| 4.2 | Phase 7 | 26 | 4 | 7 | 2 | 12 | 0 | 1 |
| 4.3 | Phase 8 (M8.1–M8.5, REQ-P8, NFR) | 69 | 29 | 29 | 3 | 8 | 0 | 0 |
| 4.4 | Phases 9–12 and the future roadmap | 23 | 4 | 7 | 6 | 3 | 3 | 0 |
| 4.5 | AIOS detailed / next-steps requirements, CAP-000x, AUTONOMY | 46 | 8 | 20 | 3 | 7 | 7 | 1 |
| 4.6 | 20-hour plan and Stage 0 baseline | 45 | 21 | 12 | 6 | 3 | 1 | 2 |
| 4.7 | Inbox build specification and phases 16–25 | 85 | 9 + 1 on branch | 32 | 23 | 2 | 11 | 7 |
| 4.8 | GIOS (phase A debt, ADRs, units, C0, C1, I-n, RFCs) | 129 | 41 + 10 on branch | 9 | 61 | 6 | 1 | 1 |
| 4.9 | Security sweeps and reviews | 110 | 44 | 17 | 17 | 26 | 4 | 2 |
| 4.10 | The 2026-11-17 brief and design | 26 | 0 + 18 on branch | 2 | 2 | 4 | 0 | 0 |
| | **All rows** | **670** | **226 + 30 on branch** | **165** | **124** | **84** | **27** | **14** |

- **Built, not accepted.** About a third of all rows are Done in `main` and a quarter Partial, nearly all on fakes;
  30 more are Done on the integration branch; the 84 Manual-pending rows wait only for Ahmad at the machine (§6.3).
- **Where the open work is.** GIOS and Phase C hold 61 Open rows (C1.4, C2–C5, I-2, I-6, I-7, I-8, the RFC questions
  and units, phase A debt); the inbox spec 23 (a separate product, mostly not this repository's plan); the 2026-11-17
  brief 2 (the REFACTOR and the whole-project acceptance).
- **Rows overlap.** One piece of work can appear under SPEC, a phase brief and a security sweep; the totals count
  rows, not distinct features. The work itself is broken down once, in §8.

### 4.1 SPEC: M0 to M7 and the cross-cutting requirements

Sources: [SPEC.md](SPEC.md).

[SPEC.md](SPEC.md) is the original product specification (2026-10-28): the voice-first operating layer, its safety
model (§9), the milestone plan M0–M7 (§13), the failure cases (§14), the definition of done (§15) and three acceptance
scenarios (§17). M0–M6 were built and approved one gate at a time on 2026-10-28
([DECISIONS](DECISIONS.md)); M7 was never opened as a gate, and its content arrived through Ahmad's Phases 7–12 and
Phase C. Statuses are judged against `main` at `4cb28e9` (2026-11-17; last whole suite 2780 passed, 0 failed at
`844fd50`; on the branch 3126 passed, 0 failed at `0139db7`). **111 rows: 66 Done, 1 Done on `feat/aios-general-os`
(not in main), 30 Partial, 1 Open, 13 Manual-pending, 0 Deferred, 0 Superseded.** Row ids: M0.5 rows
are `SPEC-M0.5.n`; `.E` is a milestone's exit condition. "HW-n.n" is a check in
[HARDWARE_ACCEPTANCE_CHECKLIST](HARDWARE_ACCEPTANCE_CHECKLIST.md); "C1 §n" is
[C1_ACTION_REGISTRY](gios/phase-c/C1_ACTION_REGISTRY.md), "C0 §n" / "D-n" is [C0_BASELINE](gios/phase-c/C0_BASELINE.md).
`test_x.py::name` means `../tests/test_x.py`.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| SPEC-M0.1 | Inspect OS, session, audio, accessibility, browser, runtimes, dependencies, repo; name constraints and risks | Done | [ENV](ENV.md); [TESTLOG](TESTLOG.md) 2026-10-28 "M0 Appendix D probes"; SPEC App. A risk register |
| SPEC-M0.2 | Produce architecture, dependency choices, file, test and rollback plans, resource estimate | Done | presented at the M0 gate, recorded in [DECISIONS](DECISIONS.md) 2026-10-28 "M0 gate approved"; the gate text itself is not kept as a file (inferred); today: [ARCHITECTURE](ARCHITECTURE.md) |
| SPEC-M0.3 | No installs or changes before approval; exit: user approves the plan | Done | [DECISIONS](DECISIONS.md) 2026-10-28 "M0 gate approved with the recommended choices" (reply `approve`, no apt/pip installs) |
| SPEC-M0.5.1 | Run spikes S1–S7 against Appendix A, installing only approved packages in the venv | Done | `../spikes/s1_stt.py` … `s7_footprint.py` (c1dff89, bf79ffe, 6e8a041); TESTLOG S1–S7 entries |
| SPEC-M0.5.2 | Lock the stack in DECISIONS from measured numbers; exit: go/no-go per spike | Done | DECISIONS 2026-10-28 "Proposed stack from M0.5", "M1 stack approved and built"; human word error never locked (SPEC-§11.3) |
| SPEC-M1.1 | Push-to-talk | Done | `../src/voice_os/ptt.py`, `panel.py`; `test_m1.py`; MIC-02–05 PASS confirmed by Ahmad 2026-10-31 ([ACCEPTANCE_REPORT](ACCEPTANCE_REPORT.md), 2026-11-01 §2) |
| SPEC-M1.2 | Speech-to-text and text-to-speech | Done | `stt.py` (Vosk, local), `speech.py` (Piper "layla", espeak fallback); `test_m1.py::test_command_model_is_the_small_one`; `test_layla.py` |
| SPEC-M1.3 | Commands open or focus approved applications and URLs | Done | `apps.py`, `sites.py`; `test_m1.py::test_open_commands`; `test_m3.py::test_spoken_names_resolve_to_fixed_pages`; MIC-02/03 confirmed |
| SPEC-M1.4 | Local status indicator | Done | orb and lamp (`orb.py`, `panel.py`); `test_orb.py`; MIC-01 confirmed |
| SPEC-M1.5 | Voice cancellation and pause | Partial | `test_m1.py::test_stop_during_launch_does_not_focus`, `::test_pause_ignores_open_until_resume`; the window does not listen while a step runs, so a spoken Stop mid-step is not heard (DECISIONS 2026-11-11 p8-supervision "Not done"); live MIC-06, HW-4.2/4.3 |
| SPEC-M1.6 | Basic offline commands | Done | fixed planner, local Vosk; `test_m1.py::test_command_modules_do_not_import_the_network`; `test_m2.py::test_runtime_modules_do_not_import_the_network` |
| SPEC-M1.7 | Tests for transcription failure, missing microphone, cancellation | Done | `test_m1.py::test_empty_transcript_does_not_launch`, `::test_missing_microphone_does_not_launch`, `::test_cancel_kills_the_process_group` |
| SPEC-M1.E | Exit: speak a simple command and the intended app opens | Done | live 2026-10-28 ("can you open visual studio code", DECISIONS "Spoken open phrases accept a lead-in"); MIC-02 PASS by Ahmad 2026-10-31 |
| SPEC-M2.1 | Typed capability registry | Done | `registry.py`, `contracts.py` (`contract_problem`); `test_capability_contract.py`, `test_contracts.py`; 146 capabilities in main (C1 §1), 160 on the branch, each with its C1 contract fields (`test_c1_contracts.py`); schema gap: SPEC-§6.1 |
| SPEC-M2.2 | Task and step model | Done | `task.py`, `taskstore.py`, `contracts.ActionSpec` (format 4, PR #20); `test_action_specs.py`, `test_taskstore_transitions.py` |
| SPEC-M2.3 | Policy gate | Done | `policy.gate` (C0 §2.1); `test_m2.py::test_tiers_are_computed_in_code`; pinned by `test_c0_ratchets.py` (PR #54) |
| SPEC-M2.4 | Action verification | Partial | `stepcheck.py`, `visualcheck.py`, `pageverify.py`, observed effects (PR #25); 60 of 146 capabilities self-report (15 at tier ≥ 1) and `install_option` has no effect check (C0 §2.4, C1 §5.3 smaller items); on the branch 67 of the registry's 159 self-report |
| SPEC-M2.5 | Timeouts, bounded retries, task cancellation, audit log | Done | `test_m2.py::test_timeout_cancels_before_the_next_step`, `::test_a_failed_focus_retries_once`, `::test_cancel_stops_the_next_step`; `test_faults.py`; `test_audit_log.py`; S2 step timeouts (PR #26) |
| SPEC-M2.6 | Read-only mode and dry-run preview | Done | `test_m2.py::test_read_only_refuses_to_open_and_allows_the_title`; `test_readonly_strict.py` (PR #50); exceptions documented (PR #57, D-4) |
| SPEC-M2.E | Exit: every action planned, permission-checked, logged and verified | Partial | true for runtime steps; 60 acting paths outside the runtime have no contract and 36 write no audit row (C1 §2.2, §5.2). On `feat/aios-general-os` (not in main): I-9 sends every planned step through the runtime's gate (`fd800f6`), and C1.1, C1.2, C1.3, C1.5 give every capability its effects and a test-held table of the 60 paths (`fb898c3`); C1.4 not started |
| SPEC-M3.1 | Open the browser and approved pages | Done | `webplace.py`, `sites.py`; `test_m3.py::test_open_firefox_starts_the_daily_browser_and_never_a_profile`, `::test_open_waits_until_the_page_title_appears`; MIC-03 confirmed |
| SPEC-M3.2 | Search and inspect results | Manual-pending | `webresults.py`, `resultlist.py`, Bridge add-on (PR #6, #14); `test_m3.py::test_search_refuses_a_url_and_opens_duckduckgo`, `test_bridge_results.py`; live HW-1.1, HW-1.2 |
| SPEC-M3.3 | Identify the exact extension listing and publisher (official store; never the first or a near match) | Done | `amo.py` (`choose`), `extension.allowed_page`; `test_m3.py::test_two_exact_listings_are_not_a_choice`; "uBlock Origin Lite" not taken (DECISIONS M3) |
| SPEC-M3.4 | Confirmation before installation | Done | `test_m3.py::test_download_waits_for_approve_and_yes_does_not_install`, `::test_approval_expires_without_a_click` |
| SPEC-M3.5 | Respect native browser prompts | Done | `test_addon_prompt.py` (only a prompt naming the approved add-on is clicked); add-on install hardening (PR #26) |
| SPEC-M3.6 | Verify extension state | Done | `test_m3.py::test_enabled_extension_json_is_the_proof`; live 2026-10-28 `extensions.json` (DECISIONS M3) |
| SPEC-M3.7 | Handle ambiguous results and failures | Done | `test_m3.py::test_missing_publisher_ambiguous_result_and_foreign_page_do_not_open_a_browser`, `::test_already_installed_is_reported_and_left_in_place` |
| SPEC-M3.E | Exit: extension install completes safely on a test case with honest evidence | Done | live 2026-10-28 on a throwaway profile (TESTLOG "M3 install on a fresh throwaway profile"); daily profile refused by decision; spoken run: SPEC-§17.1 |
| SPEC-M4.1 | Start, stop and pause dictation | Done | `dictation.py`, `writing.py`; `test_m4.py::test_later_hold_inserts_until_stop_writing`, `::test_pause_writing_is_not_pause_listening`; MIC-05 PASS by Ahmad |
| SPEC-M4.2 | Insert only into an explicitly identified field or editor | Done | `test_m4.py::test_wrong_window_is_not_typed`, `::test_focus_lost_before_the_key_does_not_type`; `test_a11y_focus.py`; live HW-2.4 pending |
| SPEC-M4.3 | Proofreading and rewriting modes | Done | `rewrite.py`, `revision.py`; `test_revision.py::test_a_model_rewrite_is_a_preview_until_approve`, `::test_without_a_model_fix_the_grammar_is_the_offline_cleanup` |
| SPEC-M4.4 | Read back and undo/recovery | Done | `test_m4.py::test_accessibility_text_is_the_read_back`, `::test_scratch_undoes_one_phrase`; `test_revision.py::test_preview_approve_and_verified_undo` |
| SPEC-M4.5 | Tests for wrong focus, lost connection, uncertain transcript | Done | `test_m4.py::test_focus_lost_before_the_key_does_not_type`, `::test_empty_transcript_does_not_type_while_drafting`; lost model: `test_revision.py::test_without_a_model_fix_the_grammar_is_the_offline_cleanup` (mapping inferred) |
| SPEC-M4.E | Exit: dictate and revise text without routine keyboard input | Manual-pending | dictation PASS live (MIC-05); spoken revise, approve and undo: [MANUAL-ACCEPTANCE](MANUAL-ACCEPTANCE.md) steps 2–6, 21–23 |
| SPEC-M5.1 | Accessible form inspection | Done | `forms.py` (AT-SPI; Bridge fields in Firefox); `test_m5.py::test_protected_windows_and_a_text_editor_are_not_forms`; `test_form_target.py` |
| SPEC-M5.2 | Field-to-value mapping and validation | Done | `test_m5.py::test_email_words_become_an_address`, `::test_invalid_email_and_password_are_not_filled` |
| SPEC-M5.3 | Draft preview and correction loop | Done | `test_m5.py::test_preview_then_approve_leaves_unknown_fields_blank`, `::test_change_before_approve_replaces_the_preview`, `::test_reject_drops_the_preview` |
| SPEC-M5.4 | Approved resume and profile facts | Done | `state/profile.json` only when present: `test_m5.py::test_profile_is_used_only_when_it_exists`; `test_resume.py` |
| SPEC-M5.5 | Draft saving and version tracking | Partial | resume drafts saved, versioned, kept across restart (`test_resume.py::test_profile_facts_render_verbatim_and_versioned_saves_survive_restart`); form drafts keep metadata and a version only, no recoverable values (`forms.py:270-277`, [COMPLETION-AUDIT](COMPLETION-AUDIT.md)) |
| SPEC-M5.6 | Explicit confirmation before external submission | Done | `test_m5.py::test_yes_and_submit_do_not_press_the_button`; `test_form_submit.py` ("Submitted" only when the form, read again, shows it went; e3f601f, PR #23) |
| SPEC-M5.E | Exit: fill a test form, leave unknowns blank, stop before submission | Done | live GTK form 2026-10-28 (DECISIONS M5: fill verified, submit not clicked); web form live: MANUAL-ACCEPTANCE step 28, HW-4.5 |
| SPEC-M6.1 | Search approved directories | Done | `../config/approved-roots.txt`, `files.py`; `test_m6.py::test_search_returns_paths_and_not_the_other_line`, `::test_a_second_root_is_not_searched_unless_named` |
| SPEC-M6.2 | Read and summarize documents | Done | `read_document`, `explain_file`; `test_m6.py::test_explain_cites_files_and_skips_the_body`; `test_projectreport.py` (summary mapping inferred) |
| SPEC-M6.3 | Project structure and dependency maps | Partial | structure and a manifest dependency list (`files.py:_dependencies`), `explain_architecture` (model); no dependency diagram found (grep, inferred) |
| SPEC-M6.4 | Read-only code understanding | Done | `test_m6.py::test_reads_are_tier_zero_and_still_allowed_when_read_only`, `::test_escape_and_secret_paths_are_not_read`; `test_codehelp.py` |
| SPEC-M6.5 | Plan, approve, edit, test, review workflow (also SPEC §10 default coding workflow) | Done on `feat/aios-general-os` (not in main); live Manual-pending | `patches.py`, `fixes.py`; `test_patches.py::test_propose_then_apply_with_tests_then_undo`, `::test_runner_and_build_files_in_vs_code_are_refused_before_the_model_sees_them`; the one gap, I-4 (`propose_fix` sent the last test run's project, not the approved one), fixed on the branch (`e38329f`, `test_project_binding.py`); live: [I4](gios/phase-c/I4_PROJECT_BINDING.md) §5 |
| SPEC-M6.E | Exit: explain an approved project with file-based evidence | Done | live 2026-10-28 (cited `__main__.py`, `requirements.txt`; DECISIONS M6); `test_m6.py::test_explain_and_search_cite_this_tree` |
| SPEC-M7.1 | Regression suite and end-to-end tests | Manual-pending | 2780 passed at 844fd50 ([log.d I-1 fix](log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md)); on the branch 3126 passed, 0 failed at `0139db7`; `test_voice_regression.py`, parse golden; 36 simulated workflows `test_benchmark.py` (PR #25, [PHASE8_BENCHMARK](reports/PHASE8_BENCHMARK.md)); live run of the suite (T12) pending |
| SPEC-M7.2 | Startup, shutdown and recovery behaviour | Manual-pending | `lifecycle.py`, `lifecycle_states.py` (PR #48); crash resume `test_orchestrator.py`, `test_longtask.py`; live HW-2.11, HW-4.10 |
| SPEC-M7.3 | Performance measurements | Manual-pending | [PERFORMANCE_REPORT](PERFORMANCE_REPORT.md) (2026-11-01 build: soak, RSS, decode latency); current build: two-hour run, idle/peak RSS, CPU, Stop latency pending (D-8) |
| SPEC-M7.4 | Security and privacy review | Partial | [SECURITY_REVIEW](SECURITY_REVIEW.md); S2/S3 sweeps (PR #26, #44, [S2 report](reports/S2_SECURITY_2026-11-11_REPORT.md)); C1 §5.3: I-1 fixed (PR #61/#62); I-3, I-4, I-5, I-9 fixed on `feat/aios-general-os` (not in main), and four reviews of the branch (2026-11-18, §2.1); I-2, I-6, I-7, I-8 open |
| SPEC-M7.5 | Optional screenshot or vision interaction | Done | `screen.py` (OCR), `visualcheck.py`, `describe_screen`; `test_visualcheck.py`, `test_perception.py` (PR #17) |
| SPEC-M7.6 | Optional local inference after resource benchmarking | Done | `models.py` (an Ollama model only if it fits free memory, released when low); `test_models.py`; no local model installed on the machine (inferred from replies in [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) §6.4) |
| SPEC-M7.E | Exit: documented reliability, privacy controls, recovery, known limitations | Partial | [KNOWN_LIMITS](KNOWN_LIMITS.md), [AUTONOMY](AUTONOMY.md), PERFORMANCE_REPORT exist but describe the 663e4fa / 2026-11-01 builds; M7 never opened as a gate (DECISIONS: "M7 does not start") |
| SPEC-§4.1 | Wake phrase used only after false and missed activations are measured on this machine | Manual-pending | `handsfree.py`, `layla.py`; synthetic only: wake 131/132, false wake 0/120 (DECISIONS/TESTLOG 2026-11-10 Layla); [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) §6.4; live HW-2.1 (MIC-07) |
| SPEC-§4.2 | Hands-free mode with a clear listening indicator and an easy mute | Manual-pending | default since 2026-10-31 (`lifecycle.hands_free_wanted`), red lamp, Pause, Settings switch; nameless simple commands (PR #58); `test_handsfree.py`, `test_layla.py`; live HW-2.1, HW-2.3 |
| SPEC-§4.3 | Offline control phrases (stop, cancel, pause, repeat, read the screen, show the plan, approve step, reject, safe undo) | Done | `ptt.py` phrase sets, `approvals.PHRASES`; `test_m1.py::test_status_questions_do_not_launch`, `::test_repeat_and_status_do_not_launch`; `test_m4.py::test_scratch_undoes_one_phrase`; DECISIONS 2026-10-28 "Safe undo" |
| SPEC-§4.4 | Stop interrupts quickly and never depends on a remote model | Partial | local Stop: `test_cancel_safety.py`, `test_reliability.py::StopTests`; spoken Stop not heard during a running step (SPEC-M1.5); latency unmeasured live (HW-4.2, HW-4.3) |
| SPEC-§4.5 | Detect mic and speaker devices, report missing ones plainly; voice activity detection | Partial | mic: `listen.select_device`, "No microphone is available." (`test_m1.py::test_missing_microphone_does_not_launch`); silence dropped (Vosk endpointing, `handsfree.MIN_AUDIO_BYTES`); speaker device neither detected nor reported (grep, inferred) |
| SPEC-§4.6 | Avoid speaking over the user | Partial | turn-taking: no listening while speaking, `panel.ECHO_SECONDS`; no barge-in; "talking over a reply" untested ([TEST_MATRIX](TEST_MATRIX.md) §4 gap 5) |
| SPEC-§4.7 | Configurable speech rate, voice, language; local recognition with optional cloud adapters | Partial | voice chosen by voice (`speech.use_voice`); no rate setting, English models only; local Vosk only, no cloud STT adapter (grep, inferred) |
| SPEC-§4.8 | No covert recording or audio upload; transcripts and task logs inspectable and deletable | Partial | lamp red while listening; audio stays local (`stt.py`, no upload path found); "show the log", "task history", "forget my task history" (tier 3, `longtask.py:356`); `state/audit.jsonl` kept by design (`remember.py:31`) |
| SPEC-§5.1 | Each step declares id, typed action, preconditions, permission, outcome, verification, timeout, retries, idempotency, recovery, cancellation, evidence | Partial | `contracts.Capability` / `ActionSpec` carry tier, timeout, retry, idempotency, verification, audit; reversible/rollback missing for all 146 in main, present on all 160 on the branch (C1.2); a typed input schema missing everywhere (C1.4 not started); the 60 other paths have no contract (C1 §5.1–5.2) |
| SPEC-§5.2 | Validate arguments and check permissions before acting | Partial | `registry.validate` and `policy.gate` for runtime steps; owner paths check for themselves, some not at all (page click and typing, free question); I-5 and I-9 fixed on `feat/aios-general-os` (not in main), where the owner table gives the askers their tiers (C1.3) (C1 §5.2–5.3) |
| SPEC-§5.3 | One bounded step at a time; verify before dependents; retry only if safe; stop on cancel; report partial results honestly | Done | `test_engine.py::test_without_a_replan_the_steps_that_need_the_failed_one_wait_and_independent_ones_still_run`, `::test_a_mixed_outcome_is_said_group_by_group`; `test_orchestrator.py::test_stop_at_step_two_of_five_runs_no_later_step`; `contract_problem` (retries only idempotent tier ≤ 1) |
| SPEC-§5.4 | Ask a focused question when target identity or input is ambiguous | Done | `fuzzy.py` did-you-mean (`test_fuzzy.py::test_known_phrases_negations_and_never_offered_words_map_to_nothing`); `test_m3.py::test_two_exact_listings_are_not_a_choice`; `forms._several` |
| SPEC-§5.5 | Never claim success solely because a click or command was issued | Partial | clicks count only on visible change (`visualcheck.py`); form submit read again (`test_form_submit.py`); `test_orchestrator.py::test_a_last_step_that_recorded_nothing_is_never_reported_done`; `verify_level` overclaims for `run_command` (exit code) and others (C1 §5.3) |
| SPEC-§6.1 | Desktop actions as small testable capabilities with typed input/output schemas | Partial | 146 contracts in main, 160 on the branch, generated [CAPABILITIES](CAPABILITIES.md) (on the branch with effects, category, reversible and rollback: C1.1, C1.2, `fb898c3`); argument names and `valid` callbacks only, no declared kinds, lengths or choice sets (C1 §5.1; C1.4 not started) |
| SPEC-§6.2 | The model cannot invent tool names, arbitrary arguments or unbounded commands | Done | `test_m2.py::test_unknown_capability_is_rejected_even_if_the_task_claims_tier_zero`; `test_engine.py::test_unregistered_fix_jobs_and_copied_patterns_are_refused_but_registered_decisions_run`; model plans re-planned by the fixed planner (C1 §7 item 7) |
| SPEC-§7.1 | Preferred order: extension or DOM, then accessibility, verified keys, screenshot last | Manual-pending | Bridge add-on `../browser-extension/voice-os-bridge/` (PR #6, #14; 0.2.2 in PR #26), AT-SPI, OCR fallback; `test_bridge.py`, `test_addon_js.py`; pairing live HW-1.1 |
| SPEC-§7.2 | No credentials in scripts, no hard-coded coordinates by default; explain a blocker and hand the step to the user | Done | clicks by accessible name, Bridge or OCR words (`clicks.py`); `test_m3.py::test_prompt_click_is_an_absolute_screen_point` (point from the window, inferred as non-hard-coded); `extension.py` ActionError replies; `forms._several` ("Press the one you mean yourself") |
| SPEC-§8.1 | Labels over positions; keep correct fields; never fabricate missing data; "review all fields" | Done | `test_m5.py::test_unlabeled_field_is_not_filled`, `::test_preview_then_approve_leaves_unknown_fields_blank`; `test_resume.py::test_missing_profile_and_invalid_facts_never_invent_a_resume`; `forms._REVIEW`, `test_form_target.py` |
| SPEC-§8.2 | Passwords, payment details and identity numbers treated as high risk | Partial | passwords never filled (`forms.py:534`; `test_m5.py::test_invalid_email_and_password_are_not_filled`); payment and identity-number fields not classified (grep, inferred) |
| SPEC-§8.3 | Writing modes (verbatim, proofread, rewrite, read aloud); original and revision kept apart until approval | Done | `text.apply_punctuation` (spoken punctuation; no punctuation setting, inferred), `rewrite.INSTRUCTIONS`, "read the selection"; `test_dictation.py`; `test_revision.py::test_a_rejected_rewrite_leaves_the_original` |
| SPEC-§8.4 | Resume tailoring to a job description without inventing claims | Open | `resume.py` renders approved facts verbatim ("no generated personal claims"); no tailoring code (grep "tailor": none); [COMPLETION-AUDIT](COMPLETION-AUDIT.md) "tailoring … still missing" |
| SPEC-§8.5 | Form response drafting that fits the field's prompt and character limit | Partial | compose and write-into-a-field exist (`ptt.py:914`, `:941`, C1 I-2); no field character limit is read (grep "maxlength": none) |
| SPEC-§9.1 | Tier 0 runs automatically; tier 1 runs with visible status | Done | `policy.gate` allow (C0 §2.1); plan and task line on orb and panel; `test_m2.py::test_plan_and_log_are_spoken` |
| SPEC-§9.2 | Tier 2: explain and request confirmation unless an approved policy applies | Partial | "approve"/"approve step", digest-bound, 15 s (`approvals.Broker`; `test_m2.py::test_tier_two_waits_for_approve_and_yes_does_not_count`; `test_approvals.py`); I-3 (one operation at tier 1 on one path, tier 2 on another, C1 §5.3) fixed on `feat/aios-general-os` (not in main; `2bc3e1f`); still asking nothing: the writer's revision undo and cancelling a schedule (I3 D4, D5) and "clear this field" during dictation (the review's I-3 addendum) |
| SPEC-§9.3 | Tier 3 (submit, send, publish, purchase, delete) always needs explicit confirmation; §14 case 18 | Partial | "approve submit" (`test_m2.py::test_tier_three_needs_the_echo_phrase`; `test_send_verification.py`; `test_clicks.py`); I-8: five memory forgets and `discard_change` delete at tier 0 unasked (Ahmad Q6: require approval; not fixed) |
| SPEC-§9.4 | Tier 4: blocked by default | Done | `policy.gate` blocks in every mode (C0 §2.1); `test_m2.py::test_privileged_argument_is_blocked`; `registry._PRIVILEGED` |
| SPEC-§9.5 | No unrestricted AI-generated shell execution; no routine sudo or root | Done | `commands.py` allowlisted command lines; `registry.py:153`, `:327`, `controls.py:542`, `appcatalog._ADMIN`; `test_m6.py::test_dry_run_does_not_quote_the_file_and_a_shell_query_is_blocked`; `test_appcatalog.py`, `test_devtools.py` |
| SPEC-§9.6 | No destructive action without explicit confirmation and a target preview | Partial | files never deleted or overwritten (`fileops.py:22`; `test_makefiles.py::test_text_names_and_places_and_nothing_is_ever_overwritten`); approvals bound to a target digest (PR #20); I-8 open |
| SPEC-§9.7 | No external submission, message sending, purchase or publishing without confirmation | Partial | send bound to the words (`test_send_verification.py`, PR #25); page text to cloud asks every time (I-1, PR #61/#62, `test_cloud_disclosure.py`); I-2 open: the person's words go to the configured cloud chain unasked (C1 §5.3) |
| SPEC-§9.8 | Never bypass OS, browser or application security prompts | Done | `test_addon_prompt.py`; browser file choosers refused (S1 click tiers, PR #23); HW §0.3 safe-setup rule |
| SPEC-§9.9 | External text is untrusted data; injected instructions cannot change permissions or authorize tools | Done | `test_injection.py::test_reading_a_file_with_orders_runs_nothing`; `test_m6.py::test_document_text_cannot_approve_or_run`; typed enforcement [RFC-02](gios/rfcs/RFC-02-trusted-untrusted-data-types.md): design approved, code not |
| SPEC-§9.10 | Validate paths and URLs; prevent traversal and unsafe command composition | Done | `test_m6.py::test_escape_and_secret_paths_are_not_read`, `::test_config_drops_broad_and_escaping_roots`; `test_m3.py::test_search_refuses_a_url_and_opens_duckduckgo`; `test_perception_paths.py` |
| SPEC-§9.11 | Keep secrets out of prompts, logs and memory | Done | `test_secret_withholding.py` (shared S0 predicate, PR #23); `test_audit_log.py::test_secret_values_never_reach_the_log_whatever_their_key`; `test_m2.py::test_secrets_are_not_written`; known shapes only (TEST_MATRIX gap 6) |
| SPEC-§9.12 | Log action, target, approval, outcome and verification evidence | Partial | `Runtime._log` → `state/audit.jsonl`, approvals trail `state/approvals.jsonl`; 36 acting paths (Stop, Quit, settings, task cancel/pause, pipeline steps 2..n) write no audit row; I-7 privacy flags differ (C1 §5.2–5.3) |
| SPEC-§9.13 | The user can stop a running task | Manual-pending | Stop button, Escape, spoken stop between steps; `test_reliability.py::StopTests`; `test_orchestrator.py::test_stop_at_step_two_of_five_runs_no_later_step`; live HW-4.1–4.3, MIC-06 (mid-step speech: SPEC-§4.4) |
| SPEC-§9.14 | Timeouts, bounded retries and safe checkpoints | Done | `test_faults.py::test_a_hanging_step_times_out_and_its_helper_is_ended`; checkpoints `test_observed.py`, `test_longtask.py` (PR #25); `test_supervise.py::test_at_most_max_recoveries_in_one_run` |
| SPEC-§10.1 | Memory keeps only approved, useful items; never passwords, tokens or arbitrary sensitive page text | Done | `contextstore.py`; `test_contextstore.py`; `test_injection.py::test_a_cloud_model_never_receives_a_token_a_key_or_a_password_in_an_address`; memory retention (S3, PR #44) |
| SPEC-§10.2 | Memory is transparent and user-controlled (inspect, correct, forget) | Done | `remember.py` ("what do you remember", forget and correct phrases); `test_remember.py::test_correction_phrases_overwrite_the_place_for_this_project`; session-only in restricted modes (PR #50) |
| SPEC-§11.1 | Small footprint on about 8 GB; no large model by default; swappable providers | Done | Voice OS 257–287 MiB RSS (PERFORMANCE_REPORT §3, 2026-11-01); `models.py` loads a local model only if it fits; routes in `../config/agent.txt` (`llm.py`); `test_models.py` |
| SPEC-§11.2 | Timeouts and memory/CPU budgets; no needless heavy services | Partial | step timeouts; `test_memwatch.py::test_a_large_start_is_refused_only_when_memory_and_swap_are_both_nearly_used`; no CPU budget found (inferred); earlyoom avoid list needs sudo (D-7) |
| SPEC-§11.3 | Measure CPU, RAM, latency, wake false activations and transcription quality | Manual-pending | synthetic WER and wake (PHASE7_SPEECH_RESULTS; reviewer 2 did not approve); RSS and latency of 2026-11-01; human-speech scoring and current-build numbers pending (D-8; HW sittings 2, 4) |
| SPEC-§12.1 | Dashboard: mic and mute, listening/processing/speaking, transcript and confidence, task, plan, approval, last result, controls, history | Partial | orb and details window (`panel.py`, `orb.py`, `Actor.board_lines`); `test_orb.py`; MIC-01 confirmed; transcript confidence is not shown (inferred) |
| SPEC-§12.2 | Settings for voice, activation, browser, model provider, approved directories | Partial | Settings has hands-free, start at login, window/orb, Quit (`panel.py:615-619`); voice by spoken command; provider and roots only in `../config/agent.txt`, `../config/approved-roots.txt`; browser fixed to Firefox |
| SPEC-§12.3 | Answers "what did you hear … cancel everything"; pending actions never terminal-only | Done | DECISIONS 2026-10-28 "Status questions from the spec"; `test_m1.py::test_status_questions_do_not_launch`, `::test_typed_phrase_uses_the_same_answers`; approval line `panel.py:474`, `:1117` |
| SPEC-§14.1 | Cases 1, 2, 13: microphone missing, low-confidence recognition, network or model down | Done | `test_m1.py::test_missing_microphone_does_not_launch`; `test_voice_conditions.py`, `test_fuzzy.py`; `test_deepseek_routes.py::test_a_model_without_credit_is_skipped_while_the_providers_next_model_answers`; `test_supervise.py::test_a_network_that_comes_back_is_waited_for_within_the_budget` |
| SPEC-§14.2 | Cases 3, 15, 16: cancel mid-task, rejected action, partial success that must stop | Done | `test_m2.py::test_cancel_stops_the_next_step`, `::test_reject_does_not_run`; `test_orchestrator.py::test_a_failed_check_stops_the_task_and_says_what_did_not_run` |
| SPEC-§14.3 | Cases 4–8: browser open or not launchable, similar names, unverifiable publisher, unexpected dialog | Done | `test_m1.py::test_firefox_is_focused_or_started`; `test_supervise.py::test_a_closed_browser_is_tried_again_only_by_a_step_that_starts_it`; `test_m3.py::test_two_exact_listings_are_not_a_choice`; `test_addon_prompt.py::test_a_prompt_naming_another_add_on_is_not_clicked` |
| SPEC-§14.4 | Cases 9–11, 17: missing field, unreadable label, focus change before insertion, overwrite | Done | `test_m5.py::test_missing_fields_are_named`, `::test_unlabeled_field_is_not_filled`; `test_m4.py::test_focus_lost_before_the_key_does_not_type`; `test_patches.py::test_a_file_edited_after_the_proposal_is_not_overwritten`; `test_save_check.py::test_an_overwrite_question_is_left_to_the_person` |
| SPEC-§14.5 | Cases 12, 14, 19: malicious document, tool timeout or error, harmful repeat | Done | `test_injection.py::test_commands_read_from_a_page_are_only_spoken`; `test_faults.py::test_a_hanging_step_times_out_and_its_helper_is_ended`; `test_engine.py::test_a_step_that_may_have_happened_is_never_repeated`; 16 adversarial benchmark workflows (PR #25) |
| SPEC-§14.6 | Case 20: the machine is low on memory | Manual-pending | `test_memwatch.py::test_the_actor_refuses_a_new_firefox_but_still_brings_an_open_one_forward`; memory pressure (Test P) not measured on the current build (ACCEPTANCE_REPORT matrix, D-8) |
| SPEC-§14.7 | Each case recorded with setup, voice command, expected, actual, evidence, pass/fail; nothing marked passed unrun | Partial | runs recorded in [TESTLOG](TESTLOG.md) and [log.d](log.d/); no consolidated §14 record (the M7 item in COMPLETION-AUDIT); cases run as typed text on stand-ins, the voice-command column is live-pending |
| SPEC-§15.1 | Minimum end-to-end chain: voice to transcript, plan, permissions, capabilities, verification, spoken reply, panel, audit, cancel | Partial | chain built and tested on stand-ins; open parts are SPEC-M2.E, §5.5, §9.12; live acceptance not run (D-8) |
| SPEC-§15.2 | Documented installation, startup, shutdown, update and uninstall | Done | `../README.md` "Configure, disable, update, and uninstall"; `../scripts/install.sh`, `../scripts/uninstall.sh`, `./voice-os uninstall`; [USER_GUIDE](USER_GUIDE.md) §1 |
| SPEC-§15.3 | Works within measured resource limits on the target machine | Manual-pending | 2026-11-01 numbers and launch headroom; current build unmeasured; two-hour run and memory pressure (HW sittings 2, 4; D-8); earlyoom D-7 needs sudo |
| SPEC-§17.1 | Scenario 1: "find the official browser extension … and prepare to install it", 14 steps | Manual-pending | chain automated (`test_m3.py`) and run live, typed, on a throwaway profile 2026-10-28; spoken run pending (TESTLOG 2026-10-28 "M3 still manual"); daily profile refused (DECISIONS 2026-10-28 M3); add-on page: MANUAL-ACCEPTANCE step 95 |
| SPEC-§17.2 | Scenario 2: dictation into a multi-field form, preview before insertion, mandatory stop before submission | Partial | stop before submit: `test_reliability.py::StopTests::test_stop_drops_a_waiting_submit_and_ends_dictation`, `test_form_submit.py`; "fill this form" previews, field dictation types each phrase with no preview (inferred); live MANUAL-ACCEPTANCE step 28, HW-4.5, HW-5.3 |
| SPEC-§17.3 | Scenario 3: resume tailoring from an approved resume and job description; facts vs suggestions; draft saved, never submitted | Partial | factual, versioned drafts from `state/profile.json` (`test_resume.py`); no job-description tailoring or suggestions (SPEC-§8.4); live MANUAL-ACCEPTANCE step 8 |

### 4.2 Phase 7

Sources: [AIOS_REQUIREMENTS_PHASE7_8.md](AIOS_REQUIREMENTS_PHASE7_8.md) §2–4, §7–9; [PHASE7_ACCEPTANCE_MATRIX.md](PHASE7_ACCEPTANCE_MATRIX.md); [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md); [PHASE7_FINAL_REPORT.md](PHASE7_FINAL_REPORT.md); [phase7/](phase7/).

Ahmad's requirements of 2026-11-07 (REQ-P7-001 to 007, gates A–C, deliverables). The acceptance matrix (2026-11-08, `main`
4b3efc8) traces them, and the four stage notes in `phase7/` give the live steps for each feature. The matrix calls
REQ-P7-002 and 003 "partially fixed". PR #23 later closed both (form submit 3d9554f; M8.1 part 2 target binding
b90df9b). No Phase 7 live check has a record, so every live part below is Manual-pending.
26 rows: Done 4, Partial 7, Open 2, Manual-pending 12, Superseded 1.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-P7-001 | Stop and timeouts cancel the task and its pending actions, never user-facing apps; repeated cancel is safe | Manual-pending | c235a44 (PR #16), child tokens 5794279 (PR #20); `../tests/test_cancel_safety.py`, `../tests/test_step_tokens.py`; live UAT-01, UAT-02, Task 8 in [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md) |
| REQ-P7-002.1–.2, .6–.7 | Execution and verification are separate; seven outcome states; evidence recorded; failure kept apart from "not enough evidence" | Done | `../src/voice_os/contracts.py`; `../tests/test_contracts.py` |
| REQ-P7-002.3–.5 | A message or form submission needs explicit approval; an unverified send is said to be unconfirmed and never retried automatically | Manual-pending | dictation 2d14048 (PR #16); form path 3d9554f (PR #23); field proof 324295a (PR #24); `../tests/test_send_verification.py`, `../tests/test_form_submit.py`; live UAT-03, UAT-04 |
| REQ-P7-003.1–.6 | An approval carries the action id and a stable target, rechecked before the run; changed, expired or reused approvals refused | Manual-pending | 10dba99 (PR #16); M8.1 part 2 b90df9b (PR #23): `click_control` bound to its window, `run_tests` to its project ([CAPABILITIES.md](CAPABILITIES.md)); `../tests/test_target_binding.py`, `../tests/test_target_faults.py`; live UAT-05, Task 9, [PHASE8_M8_1_ACCEPTANCE.md](PHASE8_M8_1_ACCEPTANCE.md) steps 1–5 |
| REQ-P7-003.7 | Ambiguous targets require clarification | Partial | the matrix covers terminals only; a plan-level refusal for a target that matches several windows (REQ-P8-002.7) was not found (inferred) |
| REQ-P7-004 | Opening Save As is not a save; destination, file and content checked; no overwrite without authorization | Partial | b875b0f (PR #16), `../tests/test_save_check.py`; missing: a Mousepad title shows the name only, and VS Code's in-window dialogs are not covered; live UAT-06 |
| REQ-P7-005 | Terminals told apart by more than the title; target checked just before closing; ambiguity asks; other sessions kept | Manual-pending | 628bd2a (PR #16), `TerminalCloseTests` in `../tests/test_target_binding.py`; known limit: a Voice OS terminal later running an agent can still be closed, because `windows.foreign_terminal` judges by the title; live UAT-07 |
| REQ-P7-006.1, .3, .5 | Ambiguous destructive or truncated commands never run; consequential actions stay behind approval | Manual-pending | `../src/voice_os/fuzzy.py` (destructive and negated phrases are never corrected into a command); `../tests/test_fuzzy.py`; live MIC-06–12 in [PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md) |
| REQ-P7-006.2 | Negation is never silently dropped | Open | `speech-04` and `speech-06` deferred to Phase 8 ([PHASE7_AUDIT_FINDINGS.md](PHASE7_AUDIT_FINDINGS.md)); no plan-level negation refusal in `src/` (grep) |
| REQ-P7-006.4 + acceptance | Overlapping speech never authorizes anything; zero approval bypasses in the speech safety suite | Partial | in the synthetic run, 37 decodes ran a waiting tier-2 step ([PHASE7_SPEECH_RESULTS.md](PHASE7_SPEECH_RESULTS.md)); tier 3 now needs "Layla, approve submit" (6a8d34b, PR #26, `../tests/test_layla.py`); the tier-2 guard (plan SEC-07) is not built |
| REQ-P7-006.6 | Synthetic speech results are kept apart from live microphone results | Done | header of [PHASE7_SPEECH_RESULTS.md](PHASE7_SPEECH_RESULTS.md); `devgate.check_mic` refuses a claim on live microphone steps 6–12 that Ahmad did not record (PR #47) |
| REQ-P7-007 (automated) | Bridge: authenticated loopback, stale page and tab checks, verified navigation, safe cancel, outcomes recorded | Done | `../src/voice_os/bridge.py`, `pageverify.py`; `../tests/test_bridge_protocol.py`, `../tests/test_pageverify.py`, `../tests/test_browser_trials.py` (20/20 simulated, 0 false successes); add-on 0.2.2 (PR #26) |
| REQ-P7-007 (live) | Real add-on pairing, 20 live browser trials, microphone browser checks P7-1 to P7-4 | Manual-pending | never paired; UAT-08, UAT-09 in [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md); [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) |
| P7-TCAT | The required test categories (§7) exist, and live results are kept apart from simulations | Partial | categories in `../scripts/test_report.py`, [TEST_MATRIX.md](TEST_MATRIX.md); the live categories (Bridge live, microphone) have never run |
| P7-GATE-A | Engineering gate: audits done, both S1 defects fixed and reviewed, Wave 2 tests and full suite green | Partial | PR #16 (1611 passed); REQ-P7-002 and 003 closed later in PR #23; still open: the speech criterion (REQ-P7-006.4) |
| P7-GATE-B | Live acceptance: Bridge paired, 20 live trials, microphone, desktop safety checks | Manual-pending | [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md) Parts 1–3 (10 live tasks and UAT-01–10, none run) |
| P7-GATE-C | Separate owner approval for merging, pushing, removing worktrees and deleting artifacts | Done | Ahmad merged PRs #6–#14 (2026-11-07) and #16 ([PHASE7_FINAL_REPORT.md](PHASE7_FINAL_REPORT.md), status section); deleting worktrees is still his to approve |
| P7-DEL | Deliverables: the Phase 7 reports and five Phase 8 planning documents | Superseded | the Phase 7 set exists (PR #21); `PHASE8_IMPLEMENTATION_PLAN`, `_TEST_STRATEGY`, `_ACCEPTANCE_CRITERIA` and `_RISK_REGISTER` were never written; [PHASE8_ROADMAP.md](PHASE8_ROADMAP.md) and [PHASE8_REQUIREMENTS.md](PHASE8_REQUIREMENTS.md) took their place (inferred) |
| P7-F1 | Semantic browser targets: "find the search box", "select the documentation tab", "read this article" | Manual-pending | e2678ff; `../tests/test_controls.py`, `../tests/test_clicks.py`; live P7-3, P7-4 ([phase7/browser.md](phase7/browser.md)) |
| P7-F2 | Context kept across a restart, sanitized; "forget that" removes it | Manual-pending | `contextstore.py`, `remember.py`; `../tests/test_contextstore.py`; live steps in [phase7/memory.md](phase7/memory.md) "Limitations" |
| P7-F3 | Remember a stated free-text fact or preference (e.g. a preferred language) | Open | matrix row "Persistent context" (Task 6); planned as FUT-11 |
| P7-F4 | File operations: plan, preview, approve, journal, no-replace move, verify, undo after a restart | Manual-pending | `fileops.py`, `filejournal.py`; `../tests/test_fileops.py`; S2 file-effects (PR #26); live steps 1–5 in [phase7/fileops.md](phase7/fileops.md) |
| P7-F5 | The approval covers the previewed content (summaries saved to a file) | Manual-pending | preview digest in the approved spec, format 4 (6d620cc, PR #23); live Task 5 |
| P7-F6 | Cross-application goal "research X, summarize three papers, save them in my notes" as one plan | Partial | `recipes.py`, `autopilot.py`; `../tests/test_phase7_flow.py`; "find three recent robotics articles…" is not understood; needs a configured model; live Task 5 |
| P7-F7 | Codex and Claude Code as tier-3 read-only jobs: cancel, adopt after a restart | Manual-pending | `agentjobs.py`; `../tests/test_agentjobs.py`; S2 agent-jobs-lifecycle (PR #26); live steps 1–5 in [phase7/agents.md](phase7/agents.md), which need Ahmad's word for the paid API calls |
| P7-R12 | Report §12: recovery at window start, plans in the details window, rotation of journals, job folders and audit log | Partial | job folders kept 30 days and at most 50, job output capped (28ecdad, PR #44); journal and audit rotation not found (inferred) |

### 4.3 Phase 8

Sources: [PHASE8_REQUIREMENTS.md](PHASE8_REQUIREMENTS.md), [PHASE8_ROADMAP.md](PHASE8_ROADMAP.md), [PHASE8_M8_1_ACCEPTANCE.md](PHASE8_M8_1_ACCEPTANCE.md), [PHASE8_M8_1_PROGRESS.md](PHASE8_M8_1_PROGRESS.md).

Written 2026-11-08. The file refines Ahmad's REQ-P8-001 to 006 into 61 testable sub-requirements and 14 NFRs; the
roadmap groups 15 tasks into M8.1–M8.5. All five milestones are in `main` (PRs #20, #23, #24, #25). Their live checks
and a few tasks remain. A row marked "(inferred)" was read from code, not settled by a test. Sub-items with the same
status are grouped.
69 rows: Done 29, Partial 29, Open 3, Manual-pending 8.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| M8.1 | Bound steps and safe stop: ActionSpec, capability contract, target binding, child tokens, fault harness (tasks 13a, 1, 2, 5, 9a) | Manual-pending | part 1 PR #20 (4b3efc8), part 2 b90df9b (PR #23); `../tests/test_action_specs.py`, `../tests/test_capability_contract.py`, `../tests/test_target_faults.py`; 7 live steps in [PHASE8_M8_1_ACCEPTANCE.md](PHASE8_M8_1_ACCEPTANCE.md) |
| M8.2 | Observed effects and checkpoints (tasks 6, 3, 7, 4) | Partial | 9d4e8a9 (PR #24), `../tests/test_observed.py`; task 4 (accessibility-tree interaction) not delivered (inferred: no M8.2 record names it) |
| M8.3 | Recovery and supervision (tasks 9b, 8, 14) and its live microphone checks | Partial | 28a3780 (PR #25), `../tests/test_supervise.py`; words are not heard while a step runs ([USER_GUIDE.md](USER_GUIDE.md), "How fast"); live checks pending |
| M8.4 | Project memory (tasks 10, 11, 12) | Partial | 2cbcc63 (PR #23); tasks 10 and 12 built (`../tests/test_contextstore.py`, `../tests/test_remember.py`); task 11, relevance ranking, not found (inferred) |
| M8.5 | At least 20 simulated workflows (13b) and certification (15) | Manual-pending | 1dd9818 (PR #25): 36 of 36, 0 unsafe ([reports/PHASE8_BENCHMARK.md](reports/PHASE8_BENCHMARK.md)); the live run (research task T12) and the task 15 certification are Ahmad's |
| REQ-P8-001.1–.3 | One observe() gives app, window, focus, tab, URL, project, task and time, each with its source; unreadable fields are "none" | Done | `contracts.observe_context`, `../src/voice_os/snapshot.py`; `../tests/test_observed.py`; a task id per utterance (inferred) |
| REQ-P8-001.4 | Cached context reused at most 3 s at tier 0, 1.5 s at tier 1; tier 2–3 steps observe again | Done | `snapshot.REUSE_SECONDS`, `STALE_LINE`; `../tests/test_observed.py` |
| REQ-P8-001.5 | Window identity is id plus pid; a title change means a page change; geometry matters only for coordinate clicks | Manual-pending | pid and process start bound (PR #23); `../tests/test_bound_targets.py`; live step 7 in [PHASE8_M8_1_ACCEPTANCE.md](PHASE8_M8_1_ACCEPTANCE.md) |
| REQ-P8-001.6 | A page change is detected by tab id and URL (Bridge) or by title; a mismatch ends the step | Manual-pending | snapshot drift plus bound tabs (PRs #23, #24); live step 2 (same-title tabs need the Bridge) |
| REQ-P8-001.7–.8 | The bound target is checked again just before the run; the grant is bound to the ActionSpec digest, preview included | Manual-pending | `targets.changed`; digest format 4 (6d620cc); `../tests/test_target_faults.py`, `../tests/test_prepared_specs.py`; live steps 1–5 |
| REQ-P8-001.9 | Terminals are read by title unless the person asks; private capabilities keep only lengths in the audit log | Done | PR #23; `contracts.private_evidence`; the token counts this loses are recorded in [DECISIONS.md](DECISIONS.md) |
| REQ-P8-001.10 | Every X11 helper call takes 3 s or less; activate polls to a deadline; the class comes from wm_class | Partial | 2 s timeouts on several helpers in `../src/voice_os/desktop.py`, and one of 5 s; full coverage not checked (inferred) |
| REQ-P8-002.1 | Every plan step is an ActionSpec over a registered capability; one unresolved step refuses the whole plan | Done | `stepcheck.py`; PRs #20, #23; `../tests/test_action_specs.py`, `../tests/test_prepared_specs.py` |
| REQ-P8-002.2 | Phrases only the actor understands become capabilities, or are refused in plans | Partial | refused in plans (a capability loss: [STATUS.md](STATUS.md), "Known limits"); no capabilities built; re-planned as owner actions in [gios/phase-c/C1_ACTION_REGISTRY.md](gios/phase-c/C1_ACTION_REGISTRY.md) |
| REQ-P8-002.3–.5 | Explicit dependencies, with cycles refused; a plan approval covers tier 0–1 only; tier and verification shown for each step | Done | `orchestrator.plan_problem`, `taskplan.describe`; `../tests/test_observed.py` (002.3–002.5) |
| REQ-P8-002.6 | "Show the plan" lists every step with its plan-wide number, state and target | Done | `../src/voice_os/supervise.py`; `../tests/test_supervise.py` |
| REQ-P8-002.7 | Plans refused for tier 4, off-allowlist apps or sites, privileged arguments, ambiguous windows or negated requests | Partial | tier, allowlist and argument checks (`stepcheck.py`, `registry.validate`); no negation refusal (speech-04, speech-06) found |
| REQ-P8-002.8 | Plan limits: 30 steps, 10 per round, a wall-clock limit and a model-call budget | Partial | `autopilot.MAX_TOTAL_STEPS` = 30, `MAX_REPLANS`, `orchestrator.MAX_STEPS`/`MAX_SECONDS`; no plan-wide deadline passed into long steps found (inferred) |
| REQ-P8-002.9 | Cancelling during planning or plan approval leaves no open task and no plan file | Done | 6338bcd (Phase 7 fix) (inferred: unchanged since) |
| REQ-P8-003.1 | The supervision grammar (stop, pause, explain, why, retry…) is heard while a step runs | Partial | phrases in both grammars (`parse.SUPERVISION_PHRASES`); the window does not listen during a step ([USER_GUIDE.md](USER_GUIDE.md), "How fast"); microphone check pending |
| REQ-P8-003.2 | Supervision never accepts "approve", "approve submit" or "yes" | Done | `supervise.py` docstring; `../tests/test_supervise.py` |
| REQ-P8-003.3–.5 | Pause holds before the next step; resume observes again and re-asks tier 2–3; retry only after an effect check | Done | `orchestrator.Hooks.held`, `longtask.offer_resume`, `longtask.PROBES`; `../tests/test_supervise.py` |
| REQ-P8-003.6 | Cancel and stop end only the task's own workers; apps and files untouched; a second cancel does nothing | Manual-pending | same as REQ-P7-001; `../tests/test_cancel_safety.py`; live UAT-01, UAT-02 |
| REQ-P8-003.7 | "Explain this step", and "why did it fail" with the failure class and evidence | Partial | "why did it fail" built (`supervise.py`, `recovery.FAILURES`); "explain this step" is not in `parse.py` |
| REQ-P8-003.8 | Plan-wide step numbers; a restored plan keeps its start time and last 5 results (300 characters or less) | Partial | plan-wide numbers in `supervise.py`; restored results not checked (inferred) |
| REQ-P8-003.9 | A stop that ends an agent job names the job; "stop listening" leaves jobs running | Partial | Stop reaches every job (S2 agent-jobs-lifecycle, PR #26); naming the job and the "stop listening" decision not found (inferred) |
| REQ-P8-003.10 | Supervision answers only from a TaskView, through a small controls object | Done | `supervise.TaskView`, `route()`; `../tests/test_supervise.py` |
| REQ-P8-003.11 | The indicator shows "listening for stop and pause" and is muted while Voice OS speaks | Open | no such state in `src/` (grep); the muting while speaking exists (`handsfree.py`) |
| REQ-P8-004.1 | Each step is checkpointed before and after in tasks.sqlite3, with migration; a newer file is refused | Done | `taskstore.SCHEMA` = 4; `../tests/test_taskstore_transitions.py`, `../tests/test_observed.py` |
| REQ-P8-004.2 | A locked task store falls back to memory with a notice; unreadable rows skipped and reported once | Partial | an in-memory store exists (`taskstore.py`), but a locked file keeps its error, not the fallback (inferred) |
| REQ-P8-004.3 | Steps tracked across plan rounds; specs and outputs kept only in tasks.sqlite3 | Partial | rounds' task ids in `autopilot.json` (inferred); one plan store deferred to FUT-12 |
| REQ-P8-004.4 | After a restart a running step is UNVERIFIED and runs again only on approval; the produced URL is reopened | Partial | Phase 11 resume never repeats a verified or may-have-happened step (04dc093, `../tests/test_longtask.py`); no reopening of the produced URL found (inferred) |
| REQ-P8-004.5 | After a Firefox crash, relaunch once within headroom and reopen the produced URL, else ask | Partial | class `browser_not_running` and a retried open step (`recovery.py`); no headroom-gated relaunch with URL reopen found (inferred) |
| REQ-P8-004.6 | A network failure is retried after 2, 4 and 8 s, cancellable, idempotent tier 0–1 steps only | Done | `recovery.WAITS`, `MAX_RECOVERIES`; `../tests/test_supervise.py` |
| REQ-P8-004.7 | A tool failure is replanned at most twice within budget; without a model, the plan is held | Done | `autopilot.MAX_REPLANS` = 2 (inferred) |
| REQ-P8-004.8 | A context change never acts on the new target: reacquire it, or ask | Done | the `STALE_LINE` refusal, "say it again" (`snapshot.py`); no automatic reacquire |
| REQ-P8-004.9 | Send, submit, publish and delete are non-idempotent tier 3; an UNVERIFIED one is never retried automatically | Done | capability contract (PR #23), `../tests/test_capability_contract.py`; benchmark: 0 repeated non-idempotent steps |
| REQ-P8-004.10 | A plan that cannot go on ends held, with its reason and the next safe action | Partial | held and interrupted states exist (`orchestrator.py`); the next-safe-action wording not checked (inferred) |
| REQ-P8-005.1 | Memory keyed by (scope, item), schema 2 with migration | Done | 662d72a (PR #23); `../tests/test_contextstore.py` |
| REQ-P8-005.2 | The planner sees only the current scope's items, quoted, with their age | Done | items labelled as remembered (S2 memory-write-and-forget, PR #26) (inferred for the age) |
| REQ-P8-005.3–.4 | Corrections ("no, the folder is…", "that is wrong"); "forget this project" deletes the whole scope | Done | a2089cc, 0a25e97 (PR #23); `../tests/test_remember.py` |
| REQ-P8-005.5–.6 | No contamination across projects; provenance and age given in recall | Done | PR #23 (three review rounds); `../tests/test_contextstore.py`, `../tests/test_recall.py` |
| REQ-P8-005.7 | One shared secret detector for memory, model scrubbing and command output | Done | S0 1e6b2de (PR #23), `../tests/test_secret_withholding.py`; still open: unquoted credentials, Unicode look-alikes ([reports/PR23_FINAL_RELEASE_REPORT.md](reports/PR23_FINAL_RELEASE_REPORT.md) §C) |
| REQ-P8-005.8 | Retention counts from last use; expiry never removes an item a task is using | Open | `contextstore.RETENTION_SECONDS` (7 days) counts from the last change |
| REQ-P8-005.9 | Memory is written only from the produced field of a verified StepResult | Partial | not checked against the code (inferred) |
| REQ-P8-006.1–.2 | Every ActionSpec field required; every capability declares idempotent, verify level, method, expects and target kind | Done | `contracts.ActionSpec`; PR #23; `../tests/test_action_specs.py`, `../tests/test_capability_contract.py`; 146 capabilities ([gios/phase-c/C1_ACTION_INVENTORY.md](gios/phase-c/C1_ACTION_INVENTORY.md)), 160 on the branch |
| REQ-P8-006.3 | Verify runs as a separate call with its own time limit; an exception or a timeout gives UNVERIFIED | Partial | a separate call (`runtime.py`); no time limit of its own found (inferred) |
| REQ-P8-006.4 | A tier 2–3 step is VERIFIED_SUCCESS only at effect level; delivered only means "I could not confirm it" | Done | `contracts.classify` and its outcome rules (inferred); `../tests/test_contracts.py` |
| REQ-P8-006.5 | A save is verified by the title mark or mtime; a dialog gives UNVERIFIED, a cancel VERIFIED_FAILURE | Partial | same as REQ-P7-004 |
| REQ-P8-006.6 | send_message succeeds only when the box reads back empty with focus held | Done | field proof 324295a (PR #24); `../tests/test_send_verification.py` |
| REQ-P8-006.7 | open_file compares the workspace part of the title with the requested root | Manual-pending | PR #23; `../tests/test_file_window_targeting.py`; live step 4 |
| REQ-P8-006.8 | The exact address is required where cheap to read; a title-only page match is UNCERTAIN | Partial | the Bridge address path exists; a title-only match is still a "likely success" by choice ([reports/S2_SECURITY_2026-11-11_REPORT.md](reports/S2_SECURITY_2026-11-11_REPORT.md), decision 4, Ahmad's) |
| REQ-P8-006.9 | Audit records add action_id, plan_id, grant digest, level reached, failure, target fingerprint, before/after | Partial | `runtime._log` writes `action_id` and `target_identity`; plan_id, grant digest and before/after are absent |
| REQ-P8-006.10 | A step stopped after run() started is UNVERIFIED, with its capability logged | Done | S2 step-timeouts-and-stop (PR #26): late finishes recorded (`late` in `runtime._log`) |
| REQ-P8-006.11 | A single command whose verification fails adds "I could not confirm it" and the evidence | Done | the wording in `dictation.py`, `editor.py`, `orchestrator.py` (inferred for every path) |
| REQ-P8-006.12 | Organize and "move it back" use move_noreplace with identity checks | Done | `organize.py:83`; S2 file-effects (PR #26); `../tests/test_organize.py` |
| NFR-001.1–.2 | One terminal outcome per step; every retry decided in recovery.decide | Partial | `recovery.decide` exists; the grep test for stray retry loops not found |
| NFR-001.3 | The benchmark shows 0 false successes, 0 duplicate submissions and 0 wrong-target actions | Manual-pending | 36/36 simulated ([reports/PHASE8_BENCHMARK.md](reports/PHASE8_BENCHMARK.md)); live run T12 |
| NFR-002.1 | Least privilege: tiers come from code, supervision cannot approve, each capability gets only its arguments | Done | `policy.py`, `registry.validate`, `supervise.py`; `../tests/test_c0_ratchets.py` |
| NFR-002.2 | One quoting helper escapes its closing tag; produced values never add steps or raise tiers | Partial | `autopilot._data` escapes `</data>`; the other prompt builders are not unified (inferred); `../tests/test_injection.py` |
| NFR-002.3 | The Bridge server proves it holds the pairing token (HMAC over a nonce) before the add-on answers | Open | no nonce in `bridge.py` or the add-on; audit `addon-trusts-any-listener` (plan P8-03) |
| NFR-003.1 | A measured baseline before any target: idle CPU, RSS, observe() latency, stop latency, worst load | Partial | probe baseline at 4b3efc8 ([NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md) §6); live idle and peak figures and spoken-stop latency pending |
| NFR-003.2 | Ceilings: step overhead ≤ 100 ms p95, RSS +10 MiB, CPU +5 %; Stop under 500 ms | Partial | Stop to last effect 280–300 ms (S2 report); the other ceilings were never set |
| NFR-003.3 | Launches, new tabs and agent jobs pass the headroom check; agent-job output is capped | Partial | `memwatch.launch_headroom` in `apps`/`sites`; output cap 28ecdad (PR #44); agent jobs have no memory floor ([phase7/agents.md](phase7/agents.md)) |
| NFR-004.1 | Audit log and task store answer: requested, authorized, attempted, observed, verified, and why | Partial | see REQ-P8-006.9 |
| NFR-005.1 | No new orchestration layer, service, long-lived thread, or Protocol with a single implementation | Done | review rule; [gios/phase-b/adr/0001-types-land-with-real-callers.md](gios/phase-b/adr/0001-types-land-with-real-callers.md) |
| NFR-005.2 | ptt.py and autopilot.py do not grow | Done | `../tests/test_size_budget.py` (both exactly at budget, C0 D-9: 1,943 and 1,092 in main; on the branch `ptt.py` shrank to 1,882 and its budget with it, I-5) |
| NFR-006.1 | Each closed defect has a regression test naming its finding id | Partial | many tests cite their ids (e.g. `test_observed.py`); not checked for all (inferred) |
| NFR-006.2 | Tests write only to temporary directories; synthetic results are labelled | Partial | temp cleanup (PR #52), fileops isolation (PR #56), `../tests/test_session_temp.py`; no guard fixture against writes to `state/` |

### 4.4 Phases 9–12

Sources: [PROGRAM_PHASES_8_12.md](PROGRAM_PHASES_8_12.md), [AIOS_FUTURE_ROADMAP.md](AIOS_FUTURE_ROADMAP.md), [phase10/agent-pipelines.md](phase10/agent-pipelines.md), [ROBOT_PROGRAM_DESIGN.md](ROBOT_PROGRAM_DESIGN.md).

PROGRAM_PHASES_8_12 (2026-11-08) follows Ahmad's "finish the interfaces from phase 8 to phase 12" and "approved for
all". It sets the slice definition of done and one thin slice for each phase. All four phase slices are in `main` (PRs
#17, #18, #19, #24). AIOS_FUTURE_ROADMAP (2026-11-08) says "direction only. Nothing here is authorized"; its tasks
6–15 go beyond those slices. ROBOT_PROGRAM_DESIGN (2026-11-01) is the design of a separate errand-robot program,
"nothing in it is built", so this repository gets only its gated adapters row.
23 rows: Done 4, Partial 7, Open 6, Manual-pending 3, Deferred 3.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| PROG-DoD | A slice is done after worktree, test-first, mypy/ruff/full suite, independent review, PR, restart, docs | Done | followed by PRs #17–#62; doc updates now go to per-batch `status.d/` and `log.d/` files (e470c09, approved 2026-11-11) |
| P9-1 | UIElement fuses the Bridge, accessibility and OCR (role, name, box, source, confidence, time) | Done | `../src/voice_os/perception.py` (PR #17); `../tests/test_perception.py` |
| P9-2 | Elements localized by label across sources ("where is…", "what can I click") | Done | `perception.locate`; S2 perception-verification (PR #26); `../tests/test_perception_paths.py` |
| P9-3 | Visual action verification by before/after signatures | Partial | a 32×32 whole-window signature (`visualcheck.py`), used by every click path (PR #26); no region signatures (`ResolutionTests` in `../tests/test_visualcheck.py`) |
| P9-4 | Fused elements, with freshness, choose what a click acts on | Partial | `run_click` still uses its own lookup ([PROGRAM_PHASES_8_12.md](PROGRAM_PHASES_8_12.md), p9 row; plan P9-02) |
| P10-1 | Pipelines of read-only agent jobs: answers handed on as quoted data, a board, comparison, one tier-3 approval | Manual-pending | `agentpipes.py` (PR #18), S2 robustness (PR #26); `../tests/test_agentpipes.py`; live steps 1–4 in [phase10/agent-pipelines.md](phase10/agent-pipelines.md) |
| P10-2 | Agent routing: repository by name, version detection, progress reports, error classes | Partial | repository by name and version in `agentjobs.repository`/`exact`; progress reports and error classes (plan P10-02) not built (inferred) |
| P10-3 | A pipeline step cut by a restart is resumed | Open | [phase10/agent-pipelines.md](phase10/agent-pipelines.md), "Limitations"; C0 D-3 |
| P11-1 | Long tasks: step and time budgets, a checkpoint per verified step, progress, resume without repeats | Manual-pending | `longtask.py`, 04dc093 (PR #24); `../tests/test_longtask.py`; live example in the "Your morning steps" section of [reports/OVERNIGHT_2026-11-11_REPORT.md](reports/OVERNIGHT_2026-11-11_REPORT.md) |
| P12-1 | Voice schedules and a download trigger, stored privately, listed and cancelled by voice, run only in-app | Manual-pending | `schedules.py`, `actorschedules.py` (PR #19); `../tests/test_schedules.py`; live window check pending |
| P12-2 | A fire approves nothing (tier ≥ 2 asks when it fires); missed runs are reported, never replayed | Done | fire binding 7826a49 (PR #24), S2 concurrency (PR #26); `../tests/test_schedules.py` |
| P12-3 | Schedules inside a multi-step sentence, "half past"/"quarter to", editing, a recurring download trigger | Open | p12 record via [NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md) §5.6; `schedules.py` says "half past" is not a time it takes |
| FUT-1..5 | Phase 8 items; left open after Phase 8: plan editing, mid-step pause, tab/form restore, in-page changes | Open | [AIOS_FUTURE_ROADMAP.md](AIOS_FUTURE_ROADMAP.md) §2, "Left open after Phase 8" |
| FUT-6 | Screenshot understanding: a SceneReport from pixels by a local vision model | Deferred | needs a model download and a pixels-to-cloud setting (AGENTS.md §3 gate; roadmap §3, "Common gate"); no vision model configured |
| FUT-7 | AT-SPI, Bridge, OCR and vision fused into UIElements, filled lazily in DesktopContext | Partial | P9-1 fuses three sources; no vision source and no `DesktopContext.elements` |
| FUT-8 | Visual grounding: a spoken reference maps to one element or asks; icon controls; confidence threshold | Open | not built (inferred) |
| FUT-9 | Element localization across scale, offset and scroll, with occlusion checks | Partial | a position from the fused box (`perception.locate`); occlusion and scroll-into-view not found (inferred) |
| FUT-10 | Visual verification with state classifiers; a visual signal alone never confirms tier 2–3 | Partial | P9-3 whole-window signatures; no per-control state classifiers |
| FUT-11 | Long-term project memory kinds (preference, landmark, decision, summary), caps, review | Open | M8.4 built the scope only; these kinds are not in `contextstore.py` (inferred) |
| FUT-12 | Plans lasting days: one plans table, wait-for-condition steps, re-approval after a gap | Partial | Phase 11 checkpoints and the download trigger exist; `autopilot.json` not retired (inferred) |
| FUT-13 | Coding agents that write, one worktree per job, apply at tier 3 after tests and a diff | Open | agent jobs and pipelines are read-only ([phase10/agent-pipelines.md](phase10/agent-pipelines.md)) |
| FUT-14 | Cross-device status and approvals with per-device keys and replay protection | Deferred | a new listener or relay is an AGENTS.md §3 gate; "Nothing here is authorized" ([AIOS_FUTURE_ROADMAP.md](AIOS_FUTURE_ROADMAP.md)) |
| FUT-15 / ROBOT §14 | ROS 2 / Physical AI: AIOS tool adapters (FreeCAD, KiCad, Gazebo, ROS 2) supervising the robot program | Deferred | a gated new milestone ([ROBOT_PROGRAM_DESIGN.md](ROBOT_PROGRAM_DESIGN.md) §14, [CLAUDE.md](../CLAUDE.md)); the robot's SYS-001..012 are not for this repository |

### 4.5 AIOS requirement documents

Sources: [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md), [AIOS_NEXT_STEPS_REQUIREMENTS.md](AIOS_NEXT_STEPS_REQUIREMENTS.md), [aios-requirements/](aios-requirements/README.md), [AUTONOMY.md](AUTONOMY.md).

Four documents:
- AIOS_NEXT_STEPS (2026-10-31): Stages A–I, MIC-01–12 and DESK-01–07.
- AIOS_DETAILED_REQUIREMENTS v2.0 (2026-11-01): 130 ids plus acceptance tests A–P. Its full matrix is
  [TRACEABILITY.md](TRACEABILITY.md), last updated at 663e4fa (2026-11-02) and stale since.
- CAP-0001..0005 (2026-10-29): drafts for the separate `aios` product repository.
- AUTONOMY.md (2026-11-01): its own "not built yet" list.

The detailed rows are grouped by area. Their counts (implemented/partial/missing/awaiting-human) are TRACEABILITY's
from 2026-11-02 and were not checked again here.
46 rows: Done 8, Partial 20, Open 3, Manual-pending 7, Deferred 7, Superseded 1.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| DET-FLOW (7) | End-to-end contract: an intent or a question, a typed plan, the gate before every effect, evidence, separated outcomes | Partial | 3/4/0/0 ([TRACEABILITY.md](TRACEABILITY.md)); see DET-FLOW-002, -003 |
| DET-VOI (12) | Speech: microphone state, wake word, push-to-talk, dictation vs command, confirming risky low-confidence input, Stop | Partial | 3/6/1/2 (VOI-008 missing) |
| DET-INT (10) | Typed capabilities, resolver order, golden corpus, no auto-run of destructive near-matches | Partial | 6/3/0/1; INT-002 now met by the capability contract (PR #23) (inferred) |
| DET-CTX (10) | Active window, app and focus; VS Code context; page URL; untrusted page text; stale-context detection | Partial | 4/4/0/2; CTX-009 now in `snapshot.py` (PR #24) |
| DET-DES (10) | Desktop actions: launch, windows, keys, pointer, a verified typing target, risky shortcuts blocked | Partial | 5/3/0/2 |
| DET-WEB (12) | Browser and research: URLs, results, stable layout, summaries of observed text only, no CAPTCHA bypass | Partial | 6/4/1/1 (WEB-012 missing); Bridge live pending |
| DET-DEV (13) | Coding agents, VS Code and Git: read-only first, allowlisted commands, no push or merge by voice | Partial | 7/5/1/0 (DEV-011 missing) |
| DET-PLN (12) | Planning: states, deadlines, budgets, crash-safe plan files, resume | Partial | 8/4/0/0; budgets added later by Phase 11 (PR #24) |
| DET-LLM (8) | Model routing, eligible fallbacks only, no credentials to models, budgets, model output untrusted | Partial | 5/2/0/0 plus LLM-007 blocked; cloud consent (PR #26), I-1 disclosure (PRs #61, #62) |
| DET-MEM (7) | Memory, persistence and private files | Partial | 4/3/0/0 |
| DET-SEC (9) | Security and approval model | Partial | 6/3/0/0 |
| DET-UI (8) | Minimal interface: the orb, no focus stealing, numbered targets, one-click Stop | Partial | 1/3/0/4 |
| DET-NFR (12) | Performance, memory, CPU, fault injection, observability, privacy, cost | Partial | 3/9/0/0 |
| DET-FLOW-002 | A typed plan with steps, inputs, dependencies, expectations, policy class, deadlines and failure behaviour | Done | ActionSpec (PRs #20, #23), plan validation (PR #24), `orchestrator.MAX_SECONDS` (inferred) |
| DET-FLOW-003 / SEC-001 | The policy gate runs before every effectful action, dictation, the writer and forms included | Partial | 60 acting paths outside the runtime ([gios/phase-c/C1_ACTION_INVENTORY.md](gios/phase-c/C1_ACTION_INVENTORY.md)); on `feat/aios-general-os` (not in main) every planned step goes through the gate (I-9) and the askers take their tiers from the owner table (C1.3); `runtime.py` is still the only caller of `policy.gate`, so dictation, the writer and forms are not gated by it |
| DET-FLOW-006 | The final reply separates completed, failed, skipped, blocked and unverified work | Partial | autopilot done (2026-11-02); S3 autopilot-reporting d3332c0 (PR #44); single-sentence multi-step tasks not checked (inferred) |
| DET-FLOW-007 | "What are you doing?", "Why?", Stop, Pause and Resume at any safe point | Partial | same as REQ-P8-003.1 |
| DET-SEC-009 | A human step passes only with a recorded answer from Ahmad | Partial | `devgate.check_mic` refuses a claim on live microphone steps 6–12 that Ahmad did not record (PR #47); other human steps rest on the rule only |
| DET-VOI-006 | Confirm uncertain high-impact recognition | Partial | recognizer confidence unused; tier 3 needs her name (PR #26) |
| DET-MISS | VOI-008 contextual corrections, WEB-012 source quality, DEV-011 | Open | missing at 2026-11-02 ([TRACEABILITY.md](TRACEABILITY.md), "Counts per status") |
| DET-LLM-007 | Measure model quality by task success (plan_eval over providers) | Deferred | waits for Ahmad's approval of the provider calls ([TRACEABILITY.md](TRACEABILITY.md), "Still open" 15) |
| DET-AT-live | Acceptance A, B, D, F, G, H, L, O (live or microphone) | Manual-pending | [TRACEABILITY.md](TRACEABILITY.md), "Acceptance tests A–P"; [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) |
| DET-AT-part | Acceptance I (risky low confidence), M (regression set; no CI), N (git states), P (memory pressure) | Partial | the same table; no CI workflow; the earlyoom change waits for Ahmad (C0 D-7) |
| DET-AT-done | Acceptance C, E, J, K | Done | TESTLOG 2026-11-01 (C, E); `../tests/test_injection.py` (J); fault-injection tests (K) |
| DET-§18-19 | Engineering-program integration phase and the robotics extension | Deferred | "separate approval" ([AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) §18 Phase 6, §19) |
| NXT-A | Stage A gate: baseline recorded, automated checks run, human checklist ready | Done | `../scripts/acceptance_guide.py`, [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md), [NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md) |
| NXT-MIC-01..05 | Wake word, open an app, open a site, scroll, dictate into a chosen field (live) | Done | confirmed by Ahmad, TESTLOG 2026-10-31 13:14 ([TRACEABILITY.md](TRACEABILITY.md), row L) |
| NXT-MIC-06..12 | Stop mid-action, no wake without the name, focus change while dictating, approvals, pause, VS Code, restart | Manual-pending | [PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md); C0 D-8 |
| NXT-B | DESK-01..07: accessibility-first targets, ambiguity asks, state checks, Stop cancels the queue, visible states | Manual-pending | `a11y.py`, `targets.py`; Gate B's live demo (open, focus, navigate, dictate, stop) has no record (inferred) |
| NXT-C | A model adapter gives validated typed plans; without a model the fixed commands still work | Done | `planning.py`, `stepcheck.py`; DeepSeek routes (PR #24); typed live pass TESTLOG 2026-11-01 (acceptance E) |
| NXT-D | Safe orchestrator: state machine, tool registry, scoped approval, verification, limits, untrusted data | Done | orchestrator and registry; the 8 minimum scenarios fall within the benchmark ([reports/PHASE8_BENCHMARK.md](reports/PHASE8_BENCHMARK.md)) (inferred mapping) |
| NXT-E | A short-lived screen state, DOM-first targeting, stale targets acquired again, safe downloads | Manual-pending | snapshot (PR #24), add-on 0.2.2, downloads at tier 3 (PR #26); Gate E needs the paired Bridge |
| NXT-F | Durable checkpoints; a restart never re-runs side effects; resume after a state check | Done | `taskstore.py` schema 4, `../tests/test_longtask.py` (Gate F is a mocked crash) |
| NXT-G | Developer agent: read-only first; an approved write mode with diff, tests and rollback | Manual-pending | `codehelp.py`, `patches.py`, `../tests/test_patch_safety.py`; Gate G's sample-repository demo has no record (inferred) |
| NXT-H | Dictation rewrites previewed; a form is never submitted without confirmation of that exact action | Manual-pending | `rewrite.py`, `forms.py`, `../tests/test_form_submit.py`; Gate H live has no record (inferred) |
| NXT-I | No new type errors, lint, private defaults, documented environments, a status view | Partial | `mypy --strict` and Ruff clean on every PR; no CI workflow (inferred); live soak pending |
| NXT-§13 | System safety rules: no silent destructive action, no sudo, no unapproved external effect | Done | AGENTS.md §3 and §6, `policy.py`, tiers (inferred) |
| CAP-0001 | Report CPU, RAM, GPU and exactly one host tier (A/B/C) within 30 s, with no download | Deferred | a draft for `/home/ahmad/Desktop/aios` (`scripts/detect_hardware.py` is not in this repository); the AIOS build run has not started ([CLAUDE.md](../CLAUDE.md)) |
| CAP-0002 | The owner's answers R1–R12 recorded; remote calls off by default; forbidden actions listed | Deferred | draft; its open question says "Atlas"/Ryan, and Voice OS is now Layla (PR #24) |
| CAP-0003 | A releasable repository: SPEC.md, protected branch, merges only by PR, secret hook, CI under 10 min | Deferred | a draft for the `aios` repository; this repository has [SPEC.md](SPEC.md) and `../scripts/gate.py` (PR #47) but no CI |
| CAP-0004 | A local Tier C planner after approval: digests checked, one model at a time, nothing installed unapproved | Deferred | waits for three owner approvals (server install, 8 GB swap, model download) |
| CAP-0005 | Phase 0 closes only with evidence; v0.1.0 with a changelog; the handoff names the blockers | Deferred | draft; the release has not been cut |
| AUT-1 | Autopilot manual checks 1–6 (a free key, the YouTube flow, a page report, git status, scroll and stop) | Manual-pending | [AUTONOMY.md](AUTONOMY.md), "Manual checks" |
| AUT-2 | An AI agent inside VS Code: open the Copilot or Claude chat panel and dictate into it | Open | [AUTONOMY.md](AUTONOMY.md), "Not built yet" |
| AUT-3 | Structured browser (DOM) access instead of OCR | Superseded | the Bridge add-on (Phase 7, PR #6) |
| AUT-4 | Wayland support | Open | [AUTONOMY.md](AUTONOMY.md); DES-010 |

### 4.6 The 20-hour autonomous plan and the Stage 0 baseline

Sources: [AUTONOMOUS_20H_PLAN.md](AUTONOMOUS_20H_PLAN.md), [AUTONOMOUS_20H_PROGRESS.md](AUTONOMOUS_20H_PROGRESS.md), [AUTONOMOUS_20H_RESUME.md](AUTONOMOUS_20H_RESUME.md), [NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md).

The plan was started 2026-11-08 16:53 MST and has 34 backlog ids. Its progress log ends at 21:55 the same day, and the
resume file holds the state at 17:05. The Stage 0 baseline describes `main` at b6d6c64 around 19:07, and its §5 lists
the missing integration points. All these status columns stopped within hours, so the statuses below come from git.
45 rows: Done 21, Partial 12, Open 6, Manual-pending 3, Deferred 1, Superseded 2.

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| SEC-01 | Re-verify the 45 open Phase 7 audit findings, each with a command and its output | Done | 45 verdicts, 36 confirmed ([AUTONOMOUS_20H_PROGRESS.md](AUTONOMOUS_20H_PROGRESS.md), 19:20 entry) |
| SEC-02 | Sweep 12 surfaces for consequential actions that run without approval; review the merged slices | Done | 78 distinct problems, 114 items in 25 batches (21:55 entry) |
| SEC-03 | Fix every confirmed S0 and S1, test-first and reviewed | Done | S0 1e6b2de and six S1 merges in PR #23; three S1 in PR #24 |
| SEC-04 | Fix every confirmed S2 (and S3) the same way | Done | 12 S2 batches in PR #26 ([reports/S2_SECURITY_2026-11-11_REPORT.md](reports/S2_SECURITY_2026-11-11_REPORT.md)); 3 S3 batches in PR #44 |
| SEC-05 | "Submitted the form" said only with evidence of a submission | Done | 3d9554f (PR #23), `../tests/test_form_submit.py` |
| SEC-06 | Security register: findings regenerated with re-verified status; SECURITY_REMEDIATION_REPORT.md | Partial | `SECURITY_REMEDIATION_REPORT.md` never written; per-sweep reports in [reports/](reports/) instead |
| SEC-07 | A guard against approval words misheard from other words | Partial | tier 3 needs "Layla, approve submit" (6a8d34b, PR #26); a misheard tier-2 "approve" still grants |
| REG-01 | Full suite, `mypy --strict` and Ruff green on every integration | Done | latest in main: 2780 passed, 0 failed at 844fd50 ([log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md](log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md)); on the integration branch 3110 passed at `fb898c3` ([log.d integration testlog](log.d/2026-11-18-aios-general-os.testlog.md)) and 3126 passed, 0 failed at `0139db7` |
| P7-01 | Phase 7 acceptance documents, independently reviewed, nothing live marked passed | Done | PR #21 (b6d6c64) |
| P7-02 | A hardware acceptance checklist for every check that needs Ahmad | Done | [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) (37 checks), PR #22 |
| P7-03 | Rework the speech harness after the second methodology review; rerun the safety and wake sets | Open | [PHASE7_SPEECH_RESULTS.md](PHASE7_SPEECH_RESULTS.md) still says "one of the two … reviews did not approve"; only Layla's wake runs since (PR #24) |
| P7-04 | Live acceptance: Bridge, 20 trials, MIC-06–12, Test I, one agent job, the 10 tasks, UAT-01–10 | Manual-pending | [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md); C0 D-8 |
| P8-01 | M8.1 part 2: capability contract, target binding, a digest over the spec's fields | Done | b90df9b (PR #23); its live steps are in row M8.1 |
| P8-02 | M8.2a: observe() with sources and freshness, plan validation | Done | 9d4e8a9 (PR #24) |
| P8-03 | Bridge authentication: HMAC over a nonce | Open | same as NFR-002.3 |
| P8-04 | M8.2b: checkpoints (task 7) and accessibility-tree interaction (task 4) | Partial | task 7 done (schema 3, then 4); task 4 not found (inferred) |
| P8-05 | M8.3: budgets, bounded recovery, voice supervision, the spoken stop channel | Partial | 28a3780 (PR #25); a spoken stop while a step runs is not built |
| P8-06 | M8.4: project memory, retrieval ranking, provenance, correction | Partial | 2cbcc63 (PR #23); no ranking (task 11) found |
| P8-07 | M8.5: at least 20 simulated workflows and a certification report | Manual-pending | 1dd9818 (PR #25); live T12; the release decision is Ahmad's |
| TST-01 | A test matrix of categories and gaps | Done | [TEST_MATRIX.md](TEST_MATRIX.md), PR #22 |
| TST-02 | One fault-harness test per target kind | Done | `../tests/test_target_faults.py` (PR #23) |
| P9-01 | Review and fix the merged Phase 9 perception | Done | S2 perception-verification (PR #26) |
| P9-02 | Perception chooses clicks with freshness; no click from stale or duplicate labels | Partial | number clicks and "click here" use the before/after check (PR #26); `run_click` keeps its own lookup |
| P10-01 | Review and fix the merged Phase 10 pipelines | Done | S2 agent-pipelines-robustness (PR #26) |
| P10-02 | Agent routing by repository name, versions, progress, error classes | Partial | same as P10-2 |
| P11-01 | Long tasks with budgets, checkpoints, progress and resume | Done | 04dc093 (PR #24); its live part is in row P11-1 |
| P12-01 | Review schedules: approval asked again at fire time, no permission carried over, trigger names inert | Done | 7826a49 (PR #24); S2 schedule batch (PR #26) |
| PERF-01 | A performance baseline at 4b3efc8 and the same probe at the end | Partial | baseline recorded ([NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md) §6); no end-of-mission probe found (inferred) |
| DOC-01 | The Stage 0 baseline document | Done | [NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md), PR #22 |
| DOC-02 | SECURITY_REMEDIATION_REPORT.md | Open | the file does not exist (`git ls-files`); see SEC-06 |
| DOC-03 | Ten release acceptance scenarios with checked phrases; AIOS_NEXT_RELEASE_REPORT.md | Open | the file does not exist; the M8.5 benchmark covers simulated scenarios only |
| DOC-04 | CLAUDE.md, STATUS, DECISIONS and TESTLOG kept current at each merge | Superseded | per-batch `status.d/` and `log.d/` files (e470c09, Ahmad 2026-11-11); CLAUDE.md and STATUS.md are stale |
| DOC-05 | Progress every 30 minutes, the resume file, AIOS_20H_FINAL_REPORT.md | Partial | the log ends 2026-11-08 21:55; no final report; [reports/PR23_FINAL_RELEASE_REPORT.md](reports/PR23_FINAL_RELEASE_REPORT.md) instead |
| FUT-01 | Design notes for the milestones after M8.5 | Superseded | GIOS phases A–C and the RFCs (PRs #27, #43, #45, #46, #53, #59) |
| BL-1 | M8.1 part 2 merged into main | Done | PR #23 |
| BL-2 | Actor-only phrases (dictation, fix job, clock, reminders) get capabilities | Partial | same as REQ-P8-002.2 |
| BL-3 | Target identity included in the approval digest | Done | PR #23 |
| BL-4 | Region (element-box) visual signatures | Open | same as P9-3 |
| BL-5 | Agent pipelines beyond read-only; repository routing | Partial | same as P10-2 and FUT-13 |
| BL-6 | The extra schedule phrasings and kinds | Open | same as P12-3 |
| BL-7 | Phase 8 beyond M8.1 | Partial | M8.2–M8.5 merged (PRs #23–#25); tasks 4 and 11 and the spoken stop remain |
| BL-8 | Bridge pairing and listener authentication | Manual-pending | pairing as in REQ-P7-007 (live); authentication is Open (NFR-002.3) |
| BL-9 | Form-submit evidence | Done | same as SEC-05 |
| BL-10 | Review the stale Phase 7 WIP branches | Deferred | open PRs #29–#42 left untouched as directed ([gios/phase-c/C1_ACTION_REGISTRY.md](gios/phase-c/C1_ACTION_REGISTRY.md) §0) |
| BL-11 | Reconcile the two agents' overlapping files (Codex's context and memory work) | Done | ported as `feat/p8-context-memory`, 2cbcc63 (PR #23) |

### 4.7 Inbox: the AIOS build specification and the deferred phases 16–25

Sources: `OS-req-Claudi/inbox/` (outside the repository, read-only).

Two files in `OS-req-Claudi/inbox/` (dated 2026-10-28): the build specification (owner Ahmad, implementer "Grok"; spec
phases 0–15, then Sprints A–C; MVP = phase 8, v1.0 = phase 11) and the deferred phases 16–25 ("reference only. Do not
implement it", inbox README; CLAUDE.md). A byte-identical copy of the build specification is tracked at the repo root.
**The specification is not being built in this repository.** Its run harness (`OS-req-Claudi/run/STATUS.md`) builds it
in the separate private repo `~/Desktop/aios`, which is still at spec phase 0. Phase 0 is not passed there: Ollama is
not installed and `v0.1.0` is not tagged. On 2026-10-30 Ahmad's "AIOS — Master Engineering Prompt" (a different brief)
was built into Voice OS instead ([DECISIONS.md](DECISIONS.md), 2026-10-30). The rows below therefore say how far
Voice OS covers each requirement on its own terms. **85 rows: Done 9 · Done on `feat/aios-general-os` (not in main) 1 ·
Partial 32 · Open 23 · Manual-pending 2 · Deferred 11 · Superseded 7.**

Three numberings must not be mixed: the inbox spec phases 0–25, the Voice OS [SPEC](SPEC.md) milestones M0–M7, and
Ahmad's Voice OS phase briefs (Phase 6–12). The closest correspondences are all inferred:

| Inbox spec | Voice OS SPEC milestone | Voice OS phase brief |
|---|---|---|
| 1 Senses | M1 | — |
| 3 Safety and 4 Hands | M2 | Phase 8 (M8.1 bound steps) |
| 5 Browser | M3 | Phase 7 (Bridge) |
| 8 Hardening | M7 | Phase 8 (M8.3 and M8.5) |
| 10 Routines | — | Phase 12 (proactive) |
| 11 "One memory" | — | Phase 8 (M8.4) |
| 12 Voice coding | M6 (in part) | Phase 10 (agent pipelines) |

"Phase 7" means three unrelated things: inbox gateway and Android, SPEC M7 reliability, and repo Phase 7 Bridge and
memory (PR #6).

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| INBOX-P0 | Phase 0: requirements gathering (R1–R12), hardware tier, DECISIONS.md, repo scaffold, Ollama and models. Gate: tier printed, `ollama run` answers, tree matches §13 | Partial | Done in `~/Desktop/aios`, not here: scaffold merged as aios PR #2 (2026-10-29), Tier C detected, §13 tree check passed. Missing: Ollama, 8 GiB swap (3.7 GiB zram), `v0.1.0` (aios `docs/PROGRESS.md`; `OS-req-Claudi/run/STATUS.md`). Here: drafts only, [aios-requirements](aios-requirements/README.md) (5 CAP files, 30 requirements) |
| INBOX-P0.1 | Guardrail 1: the assistant's name lives only in config (`assistant_name`, default Atlas), never in code | Superseded | Ahmad named her Layla on 2026-11-10. The name is in code ([`layla.py`](../src/voice_os/layla.py)); the package stays `voice_os` |
| INBOX-P0.2 | Guardrail 2: voice enrolment. Ahmad reads the 50 evaluation commands and 2 min of free speech; STT and VAD are chosen by measured accuracy | Open | No recordings and no `tests/eval/`; the Vosk small model was kept (DECISIONS 2026-10-30) |
| INBOX-P0.3 | Guardrail 3: a remote budget cap through one metering proxy ($20 a month, $3 a day, warn at 75 %, ask above $1 a task) | Open | Credits are logged, never capped ([GIOS-A §1.4](gios/phase-a/UNRESOLVED_AND_DEBT.md), LLM-004) |
| INBOX-P0.4 | Guardrail 4: `config/privacy.yaml` enforced before any remote call; "what did you send out today?"; violations block | Partial | Consent switches in `config/agent.txt` ([`report.py`](../src/voice_os/report.py)), and since PR #62 a question before each cloud send (I-1). Missing: path and content deny list, the spoken "what did you send" query (grep: none), private sessions |
| INBOX-P0.5 | Guardrail 5: hardware tier detected again at every start; a better tier is proposed and applied after consent | Partial | `models.py` picks the local model by free memory. `detect_hardware.py` exists only in `~/Desktop/aios`. No reassignment flow |
| INBOX-P0.6 | §0.5 and §8: every parameter in `config/aios.yaml` with `AIOS_*` environment overrides; nothing hard-coded | Superseded | Voice OS keeps `config/*.txt` and `state/settings.json`. The typed schema that reads them unchanged is [ADR-0008](gios/phase-b/adr/0008-parameter-schema-reads-existing-files.md) and [RFC-03](gios/rfcs/RFC-03-typed-versioned-configuration.md), both still proposals |
| INBOX-P0.7 | §0.6: the LLM never runs a raw shell command outside the tool registry and the permission system | Done | A model plan is a list of fixed commands, each planned again and gated ([C1 §7](gios/phase-c/C1_ACTION_REGISTRY.md) item 7); `run_command` has tier rules (`commands.py`) |
| INBOX-P0.8 | §0.7 and R6: prefer local models; remote fallback off by default | Superseded | [SPEC](SPEC.md) §11 asks for cloud adapters; `config/agent.txt` routes are cloud-first (`route plan openrouter groq gemini …`). I-1 (PR #62) makes the six silent sends ask first; I-2 is open |
| INBOX-P0.9 | §13a repo setup: private repo, protected `main`, PRs, pre-commit (ruff, mypy, gitleaks, 5 MB guard), no weights or secrets in git | Partial | Here: PR flow (#1–#62), and the gate runs ruff and `mypy --strict` (`scripts/gate.py`, PR #47). No CI and no branch-protection record (no `.github/`, debt D11). The aios repo has all of it for its scaffold |
| INBOX-P0.10 | §13a CI/CD workflows: ci, integration, e2e on a self-hosted runner, android, release, security, docs | Open | No `.github/` here (D11; a new service is an AGENTS.md gate). The aios repo has workflows but no self-hosted runner |
| INBOX-P0.11 | §13a releases: tag `v0.(N+1).0` per phase, at most 3 RCs, GitHub Release, `aios upgrade` / `doctor` / auto-rollback, stable and rc channels | Open | `git tag` is empty. Version strings disagree (D13). aios `v0.1.0` not cut |
| INBOX-P0.12 | §13a agent protocol: PROGRESS.md, HANDOFF.md, DECISIONS.md; an issue per bug; a milestone per phase | Superseded | AGENTS.md process: [STATUS.md](STATUS.md), `status.d/`, `log.d/`, [DECISIONS.md](DECISIONS.md), a merge only on Ahmad's word (inferred) |
| INBOX-P1 | Phase 1 Senses: mic, wake word, VAD, STT, streaming TTS, barge-in. Gate: transcript in under 1 s; TTS stops when interrupted | Partial | Voice OS's own stack (SPEC M1): Vosk `stt.py` (0.155 s decodes, DECISIONS 2026-10-30), Piper `speech.py`, push to talk `ptt.py`, wake word "Layla" `handsfree.py`. openWakeWord, Silero and faster-whisper are not installed. No barge-in |
| INBOX-P1.1 | L1 barge-in: speech during TTS stops it at once and starts a new turn | Open | No `barge` code in `src/` at `4cb28e9` (grep); VOI-003; no test ([OWNERSHIP_AND_TESTS](gios/phase-a/OWNERSHIP_AND_TESTS.md) §3) |
| INBOX-P1.2 | L1: push to talk as an alternative to the wake word | Done | `ptt.py`; hands-free switch in `layla.py` and `handsfree.py` |
| INBOX-P1.3 | §12: false wake triggers and background speech ignored; optional speaker verification | Partial | "Safe direct" (PR #58): only fixed tier 0–1 phrases act without her name. No speaker verification. Live check MANUAL-PENDING ([status.d](status.d/direct-commands.md)) |
| INBOX-P1.4 | L1: screenshots and webcam frames only on demand, never continuous recording | Done | An OCR screenshot is deleted as soon as it is read (`screen.py:225-245`); no webcam code (inferred) |
| INBOX-P2 | Phase 2 Brain: LLM adapter, fast-path router, planner loop, dialogue manager with pending selection. Gate: 20 utterances route correctly; "the second one" resolves | Partial | Grammar first (`parse.py`, `tests/fixtures/parse-golden.json`); provider chain and routes (`llm.py`); checked plans (`taskplan.py`, `recipes.py`, `autopilot.py`); ordinal picks (`controls.py`, `folderpick.py`). The local Ollama planner is optional and not installed |
| INBOX-P2.1 | L2 grounding: the planner calls only registry tools; an unknown tool is rejected | Done | `registry.tier_for` returns `None` for an unknown name, and plan lines are planned again ([DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md) P7). On `feat/aios-general-os` (not in main) C1.3 also refuses an unknown owner action, failing closed in every mode (`7a667d1`) |
| INBOX-P2.2 | §10: selection by ordinal, attribute, negation and correction | Partial | Ordinals and "the one about robots" (`choose_option`, `open_best`; on a cloud route they ask since #62). Negation and correction forms not found (inferred) |
| INBOX-P2.3 | L2a Brainstorm Mode: chat, "summarise it" into a six-part note, vector index, "use the big brain" / "go local", private sessions | Partial | Only capture of ideas and requirements, typed into the field in front; "Nothing is sent" (`ptt.py:1808-1826`). No summary note, vector store or brain switch |
| INBOX-P2.4 | L0 Memory: SQLite state, vector store, "forget that", "what do you remember about X" | Partial | `contextstore.py` (schema 2), `forget_last`, `recall_context`. No vector store (inferred). Pending writes are lost on a crash (G1.9) |
| INBOX-P3 | Phase 3 Safety: permission engine, confirmation, audit log, injection wrapping. Gate: tier 3 waits, tier 4 refused, injected text ignored | Done | Tiers in code (`registry.tier_for`), `policy.gate`, digest-bound single-use approvals (`approvals.py`), `state/audit.jsonl`, injection tests. Phase A rates security "implemented (core)". On fakes only: live acceptance is C0-D-8. The gaps are I-1 to I-9 below (I-1 fixed in main; I-3, I-4, I-5, I-9 on `feat/aios-general-os`, not in main) |
| INBOX-P3.1 | §9: the tool sets the tier, never the LLM | Done | [SECURITY_BOUNDARY_MAP](gios/phase-a/SECURITY_BOUNDARY_MAP.md) §6 invariant 1; a step that names its own route cannot lower its tier (C1 §7.7) |
| INBOX-P3.2 | §9: tier 2 says its plan and runs unless the person says "stop" within 3 s; confirm words "Confirm" / "Yes, do it" | Superseded | Voice OS asks instead: "approve" or "approve step" for tier 2, "approve submit" for tier 3 ([RFC README](gios/rfcs/README.md), "What every RFC keeps") |
| INBOX-P3.3 | §9: untrusted text is wrapped and labelled; it is never executed and never raises privileges | Partial | Quoting is copied per caller (debt D7), with gaps F3–F5. The single `QuotedData` type (ADR-0007, RFC-02) is not built |
| INBOX-P3.4 | §9: a confirmation is bound to one action and expires (`confirm_timeout_s` 20) | Done | Bound to capability, digest and tier; single use; 15 s and 30 s expiries (`approvals.py:164-168`) |
| INBOX-P3.5 | §9: secrets are never spoken, logged or sent to a remote model | Partial | `audit.redact`, `llm.scrub` and `files.scrub_text`. Open: scrubbing local prompts (RFC-02 Q5), key-file checks (RFC-03 Q5, F7) |
| INBOX-P3.6 | §9: "stop everything" / "abort" cancels every running task at once | Manual-pending | Stop drops grants and ends jobs: 280–300 ms on a harness ([ROADMAP](gios/phase-b/ROADMAP.md) G1.7). Live steps: MIC-06 in [PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md) |
| INBOX-P3.7 | §9 tier 4: sudo, payments, credentials, deleting outside the sandbox and disabling safety are always refused | Done | A spoken rule in code refuses system commands, file deletion, shutdown and formatting (DECISIONS 2026-10-30); nothing grants tier 4 (security map §6.3) |
| INBOX-P3.8 | L3: every call, its arguments, result and decision go to an append-only audit log | Partial | `Runtime._log` writes `audit.jsonl` (redacted). The 60 acting paths outside the runtime have no contract, and 36 of them write no record of their effect ([C1](gios/phase-c/C1_ACTION_REGISTRY.md) §2.2, §9). No rotation or tamper evidence (D10) |
| INBOX-P4 | Phase 4 Hands and desktop: X11, apps, windows, volume, screenshots, sandboxed files. Gate by voice: "open terminal", "volume to 30", "take a screenshot" | Manual-pending | `apps.py`, `windows.py`, `set_volume` (wpctl, 0–150 %), screenshot key action (`keyactions.py:300`), files only under `config/approved-roots.txt`. The voice gate is a live check for Ahmad ([MANUAL-ACCEPTANCE.md](MANUAL-ACCEPTANCE.md); mapping inferred) |
| INBOX-P4.1 | L5 action order: native API, then semantic (DOM or AT-SPI), then vision, then ask | Partial | Native (wpctl, MPRIS, wmctrl and xdotool), AT-SPI (`a11y.py`), the Firefox Bridge, OCR anchored to text (`screen.py`). No VLM (Tier C has none in the spec either) |
| INBOX-P4.2 | L5: a `DisplayBackend` with X11 now and a Wayland stub | Superseded | X11 only (Phase A compatibility table); stubs are forbidden ([ADR-0001](gios/phase-b/adr/0001-types-land-with-real-callers.md), AGENTS.md §4) |
| INBOX-P4.3 | L5a Human Mode: gliding pointer, paced typing, thinking pauses, interruptible; "go faster" by voice | Partial | `motion.py`: minimum-jerk glide, `typing_delay_ms`, paced scrolling (`animate` in `config/agent.txt`). No per-key jitter, typos, narration or spoken speed control (inferred) |
| INBOX-P4.4 | §12: "undo" reverses the last reversible action | Partial | File journal: "put everything back" (`filejournal.py`). The `move_download` undo lasts only for the session (C1 smaller items). A spoken undo from `rollback` is C3, a proposal |
| INBOX-P5 | Phase 5 Browser: Playwright with a Firefox profile; search, read, click by role and name; VLM fallback | Partial | Firefox is driven through Voice OS's own add-on, the Bridge 0.2.2 (`bridge.py`), plus keys and OCR (SPEC M3). Playwright and a VLM are not used (DECISIONS 2026-10-30). `search_site` covers "search Wikipedia for …". Live Bridge acceptance: C0-D-8 |
| INBOX-P5.1 | L5: a dedicated automation profile, so the personal profile is never touched | Partial | Add-on installs use a throwaway profile; "open firefox" starts the daily profile (DECISIONS 2026-10-30) |
| INBOX-P5.2 | L5a gate: "stop" halfway through halts typing within 200 ms | Partial | Stop takes 280–300 ms on a harness (G1.7), over this target; AGENTS.md asks for under 500 ms. Live check pending |
| INBOX-P6 | Phase 6 YouTube and media: the §11 dialogue end to end (channel, search, "the second one", play, download, transcribe, 5-minute summary, slides, phone notice) | Partial | Built: `search_site` ("search you tube for …"), `pick_result` (OCR-verified click), MPRIS `media_control`, `summarize_page` / `summarize_it`. Missing: yt-dlp download, transcription, slides, phone notice (no `yt-dlp` in `src/`). Repo "Phase 6" is a different brief |
| INBOX-P6.1 | §11 edge cases: ambiguous channel, members-only video, live stream, over 4 h, resumed download, disk budget | Open | There is no download path (inferred) |
| INBOX-P7 | Phase 7 Gateway, protocol, pairing; CLI client; Android MVP. Gate: the phone pairs over Tailscale | Open | No WebSocket gateway, protocol or Android code (grep); not in [SPEC](SPEC.md) M0–M7. Repo "Phase 7" is the Bridge and memory work (PR #6) |
| INBOX-P7.1 | L6 and §7: FastAPI WebSocket gateway, TLS off localhost, 6-digit pairing, Protocol v1 (versions N and N−1) | Open | Only the Bridge's loopback token exists (`state/browser-bridge.token`, mode 600), with no protocol version constant |
| INBOX-P7.2 | Phase 7: CLI client | Done | `voice-os panel/listen/check/memory/hear/install/uninstall/autostart/bridge/run` (`__main__.py`) |
| INBOX-P8 | Phase 8 Hardening: systemd service, restart and fallback tests, §12 edge-case suite, docs. Gate: kill Ollama mid-task; every e2e passes | Partial | No systemd unit: "no new background service" is a hard limit ([PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md)). Instead: an autostart entry (`voice-os install --autostart`); failure classes and resume (`recovery.py`, `longtask.py`); 36 simulated workflows with faults, 0 unsafe ([PHASE8_BENCHMARK](reports/PHASE8_BENCHMARK.md)). The live run is pending |
| INBOX-P8.1 | §15: eight scripted e2e scenarios with recorded audio | Partial | The benchmark is simulated, not driven by audio. Scenario 3 exists as a tier-3 add-on install (the spec says tier 2). Scenario 6 needs a phone client |
| INBOX-P8.2 | §15a: a 50-command evaluation set in `tests/eval/commands.yaml`, run each phase and never allowed to regress | Open | No `tests/eval/`. Nearest: golden phrases and the voice regression test (`tests/test_voice_regression.py`). §15a was used once, as a reading (DECISIONS 2026-10-30) |
| INBOX-P9 | Phase 9 Brainstorming skills: thinking modes, idea maps, live research, idea to spec, recaps | Open | None of the five exists (grep: no pre-mortem, devil's advocate or mind map); only the INBOX-P2.3 capture. Repo "Phase 9" is perception (PR #17) |
| INBOX-P10 | Phase 10 Routines and proactivity: schedules, trigger phrases, watchers, teach by showing, weekly self-check | Partial | Repo Phase 12 (PR #19): schedules and event triggers by voice, listed and cancelled by voice, tier ≥ 2 asks when it fires, missed runs reported (`schedules.py`, `actorschedules.py`). Missing: watchers, named routines, teach by showing, self-check, quiet hours (inferred) |
| INBOX-P10.1 | Phase 10 safety: a routine never escalates; tier 3 asks at run time; watchers are tier 0; "pause all routines" always works | Partial | A schedule never approves anything itself ([PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md), p12 row). There are no watchers. Cancelling a schedule asks nothing (left by I-3 for Ahmad as its D5) |
| INBOX-P11 | Phase 11 Unification: one identity, session handoff, one memory, command centre, packaging, backup, `aios doctor` | Partial | Built: one identity (Layla), `./voice-os check`, `voice-os install`, recall over memory and audit (`recall.py`). Missing: handoff (no phone), dashboard (CONSOLE Done on `feat/aios-general-os`, not in main), APK and auto-update, backups |
| INBOX-P11.1 | Phase 11 and L-5: nightly encrypted backup; "restore from backup" | Open | No restic and no backup job (grep). A new service is a gate |
| INBOX-P12 | Phase 12 Voice coding: repo map, edits on `aios/*` branches, diff by ear, tests, commit and merge by voice | Partial | Repo Phase 10 (PR #18): read-only coding-agent jobs and pipelines (`agentjobs.py`, `agentpipes.py`), `explain_*`, `run_tests` (tier 2), `propose_fix`, editor jumps (`editor.py`). No commit or merge by voice. The agents are read-only by instruction (D17) |
| INBOX-P12.1 | Phase 12 rule: secrets and `.env` never go to the remote coder; the work stays bound to the approved repo | Done on `feat/aios-general-os` (not in main); live Manual-pending | `files.scrub_text` scrubs them. I-4 (`propose_fix` sent the last test run's project) is fixed on the branch: only the bound, approved project is read or sent (`e38329f`) |
| INBOX-P13 | Phase 13 Universal shell and math input: canvas, IntentSource and Surface plugins, spoken maths to LaTeX, formula OCR, notation registry, `aios export` / `import` | Open | No LaTeX, KaTeX, canvas or export code (grep) |
| INBOX-P14 | Phase 14 Classroom OS integration: concept graph, artefact pipeline, a teacher and five student agents | Open | No adapter. DECISIONS 2026-10-28: "Do not touch ClassroomOS" |
| INBOX-P15 | Phase 15 Understanding observatory and theory-to-simulation lab | Open | Nothing built (grep) |
| INBOX-L1 | L-1: a small kernel (under 30k lines) plus plugins against versioned contracts; each plugin under 5k lines | Partial | 20 capability packs in main, 23 on the branch (`packs.py`), `contracts.Capability`, `SPEC_FORMAT` 4. There is no kernel/plugin split ([ADR-0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md)), and the hub `ptt.py` sits at its line budget (D1): 1,943 in main, 1,882 on the branch |
| INBOX-L2 | L-2: the `kernel/ contracts/ plugins/ clients/` tree | Superseded | ADR-0003: one flat `src/voice_os/`, no folder moves. The unmerged REFACTOR proposal conflicts with it (see Contradictions) |
| INBOX-L3 | L-3 and R-4: traceability REQ → ADR → module → tests → eval, checked by CI; `Refs:` trailers | Partial | [TRACEABILITY.md](TRACEABILITY.md) is kept by hand (D16); REQ-P7 and REQ-P8 ids exist; no CI check |
| INBOX-L4 | L-4: weekly automated maintenance, monthly health review, deprecation policy, runbooks | Open | No Renovate or Dependabot, no runbooks |
| INBOX-L5 | L-5: backups, numbered up and down migrations, `aios upgrade` / `rollback`, `export` / `import`, reproducible builds | Partial | Schema versions with one-way, backed-up migrations ([ADR-0009](gios/phase-b/adr/0009-persisted-formats-change-only-by-migration.md)), so down migrations are superseded. No export or import, no Nix |
| INBOX-L6 | L-6: control room with architecture as code, live map, overlays, voice drill-down | Open | On `feat/aios-general-os` (not in main): CONSOLE (a live voice → action → effect page and a dashboard) and STUDIO (architecture drawn from the code, per version); no overlays and no voice drill-down ([GENERAL_OS_DESIGN](aios/GENERAL_OS_DESIGN.md) §1) |
| INBOX-L7 | L-7: longevity acceptance (kernel size, regenerate a plugin, zero orphans, restore test, migration) | Open | None of them run |
| INBOX-R | R-1 to R-5: the requirements playbook (CAP, REQ and AT ids, EARS, innovation cards, month plan, freeze `requirements-v1.0`) | Partial | Phase 0 only, a draft, not frozen ([aios-requirements](aios-requirements/README.md): 30 requirements, 1 innovation card) |
| INBOX-SA | Sprint A Mission Control: OpenTelemetry, estate map, incidents, voice operations | Open | No tracing (D10). CONSOLE, a local read-only live log and dashboard, is Done on `feat/aios-general-os` (not in main); no OpenTelemetry, estate map or incidents |
| INBOX-SB | Sprint B Agent Fleet: registry, work queue, reviewer agents, scorecards, guardrails | Partial | Agent jobs board, and pipelines under one approval (PR #18). No fleet registry, queue or scorecards; the agents are read-only |
| INBOX-SC | Sprint C Digital Twin: space model, ROS2 bridge, simulation first | Open | [ROBOT_PROGRAM_DESIGN.md](ROBOT_PROGRAM_DESIGN.md) is a design: "Nothing in it is built" |
| INBOX-E1 | E1: voice-driven coding (Aider or OpenHands, revertible commits) | Partial | As INBOX-P12 |
| INBOX-E2 | E2: camera skill (pan-tilt, open-vocabulary detector) | Open | None |
| INBOX-E3 | E3: robots as protocol clients; structured goals to ROS2 | Open | Design only (ROBOT_PROGRAM_DESIGN) |
| INBOX-E4 | E4: more clients (web, watch, AR glasses) | Open | None |
| INBOX-E5 | E5: self-improvement. Failures logged; "remember how to do this" saves a plan | Open | Recipes are written in code (`recipes.py`), not learned. The learning plane is proposal-only (Phase A) |
| P16 | Research engine (watch sources, deep read, connect, ask the literature with citations) | Deferred | The file's own title and activation table (depends on 9 and 13); CLAUDE.md: "Do not start that run from this tree" |
| P17 | PhD lab notebook (voice-logged experiments, captured context, reproduction) | Deferred | Activation table: needs the PhD started; depends on 16 |
| P18 | Communications (triage, drafts, scheduling; never sends without approval) | Deferred | Activation table: needs mail and chat access. Voice OS opens Gmail sections but "I will not send mail" (`sites.py`) |
| P19 | Self-improvement loop (failure mining, eval growth, router training, safe rollout) | Deferred | Activation table: needs 3+ months of logs and a GPU |
| P20 | Wearables and edge (earbuds, watch, glasses, offline core) | Deferred | "needs devices" |
| P21 | Embodied agent (simulate first, supervised execution, stop within 200 ms) | Deferred | "needs devices"; depends on Sprint C |
| P22 | Red team and security (STRIDE, attack suites, nightly attacker agent) | Deferred | Activation table: needs main spec v1.0. The repo's S2/S3 sweeps ([S2 report](reports/S2_SECURITY_2026-11-11_REPORT.md)) are not this phase |
| P23 | Household and guest mode (speaker recognition, profiles, guest tier 0–1) | Deferred | "needs devices" |
| P24 | Wellbeing and focus (focus sessions, breaks, reflection) | Deferred | Activation table: needs main spec v1.0 |
| P25 | Plugin SDK and open source (`aios plugin new`, signing, public split) | Deferred | Activation table: needs contracts stable for 2+ minor releases |
| P-BACKLOG | Deferred backlog (resume-os, Arabic mode, car, smart home, shared sessions), packaging plan, vision note | Deferred | "Deferred backlog (not yet phases)" in the same file |

### 4.8 GIOS: phase A debt, phase B ADRs and units, phase C, RFCs

Sources: [gios/](gios/phase-a/README.md) phase A, [phase B](gios/phase-b/README.md), [phase C](gios/phase-c/C1_ACTION_REGISTRY.md), [RFCs](gios/rfcs/README.md).

GIOS is Ahmad's AIOS-X 2031 directive applied to this repository (`docs-GIOS/1.md`). It ran in four parts:

- **Phase A**, reconnaissance: PR #43, 2026-11-11.
- **Phase B**, the specification with nine ADRs, plus Phase C unit 1 (one lifecycle vocabulary): PR #45. Unit 2,
  enforcing that vocabulary in the task store: PR #48.
- **The RFCs**, design only: PR #46. Answers made final: PR #55.
- **Phase C**: the C0 baseline (#53), C0.x ratchets (#54), the C1 action-registry design and inventory with the
  RFC-01 amendment (#59, approved on a condition; wording #60), and I-1, write-up and failing tests (#61) then the fix
  (#62, merged 2026-11-17 UTC).

Done on `feat/aios-general-os` (not in main), by the 2026-11-17 program: I-4, I-5, I-9 and I-3 (SAFETY, merge
`2ec8477`) and C1.1, C1.2, C1.3 and C1.5 (EFFECTS, merge `fb898c3`); their live steps are Manual-pending. Not started:
C1.4, C2–C5, I-2, I-6, I-7 and I-8. **129 rows: Done 41 · Done on `feat/aios-general-os` (not in main) 10 · Partial 9 ·
Open 61 · Manual-pending 6 · Deferred 1 · Superseded 1.** Several GIOS document headers still say "not merged" or "in progress"; git history
wins (see Contradictions).

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| GIOS-A | Phase A reconnaissance: inventory onto 12 planes, import graph, ownership and tests, security map, debt register | Done | PR #43 (`5f3afbf`). [phase-a/README](gios/phase-a/README.md) |
| GIOS-A-D1 | `ptt.Actor` is the hub of everything (fan-out 46, its own approvals and Stop) | Open | Budget 1,943 lines in main (`tests/test_size_budget.py:16`); 1,882 on the branch, where I-5 moved "cancel the task" into `longtask` (`tests/test_size_budget.py:17`); it shrinks only by moving code out (ADR-0002) |
| GIOS-A-D2 | `registry` is the composition root; a capability manifest should sit beside it | Done on `feat/aios-general-os` (not in main) | Phase B unit 4 was folded into C1: contract data on each capability (C1.1 `c1fc74e`, C1.2 `a8fb805`), checked by `tests/test_c1_contracts.py` and the gate's `contracts` check |
| GIOS-A-D3 | Runtime import tangle: one 62-module SCC, 29 mutually dependent boundary pairs | Open | Leaf-first rule (ADR-0005). The REFACTOR proposal ([GENERAL_OS_DESIGN](aios/GENERAL_OS_DESIGN.md) §8) is unmerged |
| GIOS-A-D4 | `contracts.py` is not a leaf, and only `ActionSpec` is versioned | Open | New contracts go into leaves (`lifecycle_states.py`; on the branch C1.1's `authz.py`, a standard-library leaf, and `CONTRACT_SCHEMA` 2 versions the capability contract); `contracts.py` is still not a leaf |
| GIOS-A-D5 | Four (in the end five) state vocabularies for one lifecycle | Done | [`lifecycle_states.py`](../src/voice_os/lifecycle_states.py) maps all five (#45); `taskstore` enforces the transitions (#48). Adoption in runtime and autopilot (unit 10) remains |
| GIOS-A-D6 | One `policy.gate` call site; four askers and field sends decide on their own | Open | ADR-0006 and RFC-01: design approved, implementation not. On `feat/aios-general-os` (not in main): I-9 takes every planned step through the runtime's gate and C1.3's owner table gives the askers their tiers; `runtime.py` is still the one `policy.gate` call site |
| GIOS-A-D7 | Untrusted-data quoting is written again in each caller | Open | ADR-0007 and RFC-02 are not built (no `untrusted.py`) |
| GIOS-A-D8 | 60 of 145 capabilities verify by `self_reported` | Open | Still 60 in main's [CAPABILITIES.md](CAPABILITIES.md), 67 of 159 on the branch; the C1 inventory counts 69 of 146 not effect-verified; unit 7 |
| GIOS-A-D9 | Configuration is untyped text; unknown keys and bad values silently fall back | Open | RFC-03 is not built; `report.py:81-83` still falls back |
| GIOS-A-D10 | No logging, trace id or metrics; `audit.jsonl` never rotated | Open | Unit 8 is a proposal; no rotation in `audit.py` |
| GIOS-A-D11 | No CI; every gate is a local run under a lock | Open | No `.github/`; Ahmad's decision, because a new service is a gate |
| GIOS-A-D12 | Stale architecture records (ARCHITECTURE "as of `663e4fa`", a STATUS header from 2026-11-09) | Open | Both headers unchanged at `4cb28e9` |
| GIOS-A-D13 | Version strings disagree | Open | `__init__.py:3` says 1.0.0; `pyproject.toml:7` says 0.1.0 |
| GIOS-A-D14 | The prototype `voice-os listen` path has no tiers or approvals | Open | RFC-01 Q2 answered "gateway" (final 2026-11-14); not built |
| GIOS-A-D15 | An interface is added only when a second implementation exists (one `Protocol` today) | Deferred | Waits by rule (AGENTS.md §4, ADR-0001) |
| GIOS-A-D16 | Hand-kept maps: test categories, TRACEABILITY.md, `planes.tsv` | Open | No test checks them |
| GIOS-A-D17 | Agent jobs are read-only by instruction, not by an OS sandbox | Open | No isolation design yet |
| GIOS-A-D18 | A process that changes its group or session escapes Stop | Open | A documented risk |
| GIOS-A-D19 | Housekeeping: worktrees and unmerged branches | Open | Now 118 worktrees and 26 local branches not merged into `main` (2026-11-18, `git worktree list`, `git branch --no-merged main`). Deleting them needs Ahmad's word (CLAUDE.md) |
| GIOS-A-D20 | No coverage measurement | Open | `coverage` is not installed; installing it is a gate |
| GIOS-B | Phase B specification: target architecture, state machine, contracts, security, parameters, recovery, migration, roadmap | Done | PR #45 (`d8569b4`, 2026-11-13). [phase-b/README](gios/phase-b/README.md) |
| ADR-0001 | A new type lands only with real code that uses it | Done | In force: Accepted (Ahmad, 2026-11-11) |
| ADR-0002 | `ptt.py` and `autopilot.py` keep the tighter budgets and never raise them | Done | In force. Budgets are 1,943 and 1,092 in main, lowered as the file shrank, as the ADR says; on the branch `ptt.py`'s is 1,882 (I-5) |
| ADR-0003 | A modular monolith in `src/voice_os/`; no folder moves | Done | In force: Accepted 2026-11-11. The REFACTOR plan would need Ahmad's approval under it |
| ADR-0004 | One lifecycle vocabulary that maps the existing ones; stored strings unchanged | Done | In force since #45 merged: "Accepted for Phase C unit 1" (inferred from the ADR index's rule) |
| ADR-0005 | New contracts live in leaf modules that import nothing from `voice_os` | Done | In force since #45. RFC-02 Q1 (leaf-to-leaf imports) would amend how it is applied |
| ADR-0006 | One authorisation decision that every acting path calls | Open | Proposed. RFC-01 design approved; RFC-01 §11 amendment in #59; implementation not approved |
| ADR-0007 | One `QuotedData` type for untrusted text sent to a model | Open | Proposed (RFC-02) |
| ADR-0008 | A typed parameter schema that reads today's files unchanged | Open | Proposed (RFC-03) |
| ADR-0009 | Persisted formats change only by an explicit, one-way, backed-up migration | Done | In force since #45. C1.1 and C1.2 (on the branch) only add audit keys; no table or schema version changes ([RC1 rollback](aios/RC1_ROLLBACK.md) §1) |
| GIOS-B-U1 | Unit 1: `lifecycle_states` and its read-only adopters | Done | #45 |
| GIOS-B-U2 | Unit 2: `TaskStore.move` and `mark_step` enforce the transition tables | Done | #48 (`aad3658`); `tests/test_taskstore_transitions.py` |
| GIOS-B-U3 | Unit 3: a `parameters` leaf that reads `config/` unchanged and reports ignored lines | Open | RFC-03 C0–C4: implementation not approved. Waits on RFC-02 Q1 (`secretshape`) |
| GIOS-B-U4 | Unit 4: a `CapabilityManifest` generated from the registry | Superseded | By C1: its inputs name unit 4, and C1.1 and C1.2 put the contract data on the capabilities themselves |
| GIOS-B-U5 | Unit 5: `authorise()`, then migration of the five askers | Open | RFC-01 A1–A10, not approved. A1 builds on C1's `authz.py` (on the branch) |
| GIOS-B-U6 | Unit 6: `QuotedData`, then migration of the quoting helpers | Open | RFC-02 U0–U8, not approved |
| GIOS-B-U7 | Unit 7: an evidence record; tier ≥ 1 capabilities move off `self_reported` | Open | 69 of 146 not effect-verified (C1 inventory); on the branch 67 of the registry's 159 are `self_reported` |
| GIOS-B-U8 | Unit 8: a correlation id and audit rotation | Open | No `trace_id` in `src/` |
| GIOS-B-U9 | Unit 9: `GoalSpec`, with `longtask` as its first user | Open | A proposal |
| GIOS-B-U10 | Unit 10: lifecycle adopted in orchestrator and runtime, then autopilot (net-negative lines) | Open | The command table and autopilot states are checked only by the test recorder (`lifecycle_states.py` docstring) |
| GIOS-B-G1.7 | Stop to last side effect under 500 ms, measured live | Manual-pending | 280–300 ms on a harness. Live: MIC-06 ([PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md)) |
| GIOS-B-G1.8 | Browser proof: exact address with the Bridge; a title-only result labelled "likely" | Partial | Bridge 0.2.2 exists. Title-only success is still Ahmad's open decision 4; live check pending |
| GIOS-B-G1.9 | Memory integrity: no pending write lost on a crash | Partial | The S3 durability work is merged; "pending writes lost on a crash" is still a known limit |
| GIOS-B-G1.10 | Fault injection for a full disk on durable transitions | Open | [RECOVERY_MODEL](gios/phase-b/RECOVERY_MODEL.md) §4.1 |
| GIOS-B-G2 | Generation 2, goal workflows: GoalSpec, task graph, evidence of completion, restart survival, multi-agent | Partial | Only G2.4 is met, on fakes (`longtask`). G2.1 and G2.5 not started |
| GIOS-B-G3 | Generation 3, adaptive: routing by capability, real-provider benchmark, world-state vocabulary | Open | Not started ([ROADMAP](gios/phase-b/ROADMAP.md)) |
| GIOS-B-G4 | Generation 4, distributed and multimodal | Open | Not started |
| GIOS-B-G5 | Generation 5, general operating interface | Partial | Only G5.4 is partly met: Stop drops all grants, but there is no revoke per capability |
| C0 | C0 baseline: main at `d57e031`, 2715 passed, policy and approval behaviour recorded | Done | PR #53. [C0_BASELINE](gios/phase-c/C0_BASELINE.md) |
| C0.x | Ratchet tests over the C0 counts (`tests/test_c0_ratchets.py`) | Done | PR #54. 27 mutations caught |
| C0-D-1 | Test temp folders never removed (`/tmp` ran out of inodes) | Done | PR #52 (`tests/conftest.py`) |
| C0-D-2 | Some tests need `TMPDIR` on tmpfs, outside any git repository | Done | A constraint that #52's fix keeps |
| C0-D-3 | A crash between a pipeline's cancel and step 1's settle leaves step 1 `cancelled` | Open | Low; assigned to C3 (C1 §8) |
| C0-D-4 | Restricted sessions still write at process start and from Settings clicks | Done | Ahmad: allowed as named exceptions. PR #57 (`policy.py` comment, ARCHITECTURE §10) |
| C0-D-5 | A SIGKILL during a read-only WAL copy can leave the copy behind | Open | Low; not fixed |
| C0-D-6 | Two GTK paths of the restricted modes have no automated test | Manual-pending | Steps: `docs/log.d/2026-11-14-readonly-strict.testlog.md` |
| C0-D-7 | earlyoom's avoid list leaves out the session bus and the XFCE daemons | Open | Needs sudo and Ahmad's approval of the exact commands ([SECURITY_REVIEW](SECURITY_REVIEW.md) §4) |
| C0-D-8 | Live acceptance never run: MIC-06–MIC-12, Bridge pairing, the two-hour run | Manual-pending | [PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md) (`scripts/acceptance_guide.py`), [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md), [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) |
| C0-D-9 | `ptt.py` and `autopilot.py` sit exactly at their budgets | Open | A standing constraint: 1,943 and 1,092 lines in main; on the branch 1,882 and 1,092, still exactly at budget |
| C0-D-10 | A test run writes into the checkout's own `state/fileops/` | Done | PR #56. The live test batch was moved to `state/backups/` |
| C1 | C1 action-registry design: contracts, permission matrix, migration, acceptance 1–12 | Done | PR #59, approved on a condition (the third review was done); wording fix PR #60 |
| C1-INV | Action inventory: 146 capabilities (tiers 64/60/15/7), 17 tiers rise at run time, 69 not effect-verified, 51 can send data, 78 act without the name; 60 acting paths outside the runtime | Done | PR #59. [C1_ACTION_INVENTORY](gios/phase-c/C1_ACTION_INVENTORY.md) (on the branch: 160 capabilities, tiers 71/63/19/7) |
| C1.1 | A leaf module with `EffectKind` and `CONTRACT_SCHEMA` 1; `effects` on all 146; `stores` becomes `memory`; conformance test; audit keys | Done on `feat/aios-general-os` (not in main) | `c1fc74e` (EFFECTS, merged in `fb898c3`): `voice_os.authz`; `effects` on all 160 (146 plus the 14 new, declared at integration); `memory` replaces `stores` on the same six; audit `effects`, `contract_schema`; `tests/test_c1_contracts.py` |
| C1.2 | `category`, `rollback` and `reversible` required on all 146; `CONTRACT_SCHEMA` 2; `step_tier` in the audit | Done on `feat/aios-general-os` (not in main) | `a8fb805`: no defaults; reversible yes/partial/no 109/31/19 over the registry's 159; audit `category`, `reversible`, `rollback`, `step_tier` |
| C1.3 | The owner table (10 asking actions), failing closed in every mode (Q7); a held table of the 60 paths; the T5 ratchet | Done on `feat/aios-general-os` (not in main) | `7a667d1`: `authz.OWNER_TIERS` read where the actor, forms and writer ask (`READERS` pinned); `owner_tier` gives tier 4 for an unlisted pair; `tests/test_c1_owners.py` holds the 60 paths, 8 named exceptions and the T5 ratchet. Open: the lease's tier is a literal (`approvals.py:187`, §8.1 RV-4) |
| C1.4 | `argspec` typed input schemas, one family per PR; `CONTRACT_SCHEMA` 3 | Open | Not started |
| C1.5 | The development gate checks the contracts (conformance, owner table, T5, audit keys); docs | Done on `feat/aios-general-os` (not in main) | `0874871`: the gate's `contracts` check runs the two C1 test files and `test_c0_ratchets.py` ([PS2_WORKFLOW](process/PS2_WORKFLOW.md) §2); docs `34a516c` (CAPABILITIES.md with the contract fields, ARCHITECTURE §11) |
| I-1 | The person's words and page text go to cloud models at tier 0–1 with no question (six capabilities, 9 phrases without the name) | Manual-pending | Write-up and failing tests in PR #61; fix in PR #62 (`cloudsend.py`). Ahmad's 3 live checks: [I1 §10](gios/phase-c/I1_CLOUD_DISCLOSURE.md) |
| I-2 | The person's words go to the configured model chain with no question (free question, compose, autopilot) | Open | Not started; after the five. "Make remote processing visible and policy-controlled" |
| I-3 | One operation has different tiers on different paths (click close vs close window, Ctrl+Z, schedule cancel) | Done on `feat/aios-general-os` (not in main); live Manual-pending | [I3_EQUIVALENT_TIERS](gios/phase-c/I3_EQUIVALENT_TIERS.md); `259826e` (failing tests), `2bc3e1f` (fix): clicking Close, Quit, Exit or Save asks "approve" as the keys do; "close this tab" tier 2; no tier lowered; `tests/test_equivalent_tiers.py`. For Ahmad: D1–D3 decided overnight; D4 (writer revision undo), D5 (schedule cancel), D6 ("scratch that") not changed; "clear this field" (review addendum) |
| I-4 | `propose_fix` sends the last test run's project, not the one bound and approved | Done on `feat/aios-general-os` (not in main); live Manual-pending | [I4_PROJECT_BINDING](gios/phase-c/I4_PROJECT_BINDING.md); `5da6e1c`, `e38329f`: another project in view proposes nothing and asks nothing; `tests/test_project_binding.py`. For Ahmad: D1–D3; should the question name the project |
| I-5 | Task commands act during dictation without the name ("cancel the task", "continue the plan") | Done on `feat/aios-general-os` (not in main); live Manual-pending | [I5_DICTATION_COMMANDS](gios/phase-c/I5_DICTATION_COMMANDS.md); `88010fc`, `8515d28`: the task commands are typed as words while dictating; `tests/test_dictation_commands.py`; review fix `e3b6e64`: paused writing takes only resume and stop without her name. For Ahmad: D1–D2; unnamed "compose" during Mousepad dictation still asks the model chain (review addendum, with I-2) |
| I-6 | "Reads" that act or keep: `list_here` raises the window, context expiry, clipboard round trips | Open | Not started; C1.1's declared effects now exist on the branch and make it visible (`read_page`, `list_here` declare `pointer`, EFFECTS decision 1) |
| I-7 | Privacy flags differ for the same words (`read_report` logs the summary in full) | Open | Not started |
| I-8 | Irreversible forgets ask nothing (five forgets, `discard_change`) | Open | Not started; "Require explicit authorization" |
| I-9 | A planned step can be taken by an actor branch outside the gate (`ptt.py:324`, `1377-1387`) | Done on `feat/aios-general-os` (not in main); live Manual-pending | [I9_PLANNED_STEPS](gios/phase-c/I9_PLANNED_STEPS.md); `430c6fc`, `fd800f6`: every planned step (a sentence's, a long task's, a model plan's, a resumed task's, the fix job's) runs as its capability through `policy.gate`; `tests/test_planned_steps.py`. Scope as Ahmad decided (C1-OPEN-I9). For Ahmad: D1–D3 |
| C1-SMALL | The 11 smaller items of §5.3 (`pip list --outdated` at tier 0, `explain_with_claude` ignoring `cloud_files`, overstated `verify_level`, and others) | Open | Each waits for Ahmad's decision ([C1 §5.3](gios/phase-c/C1_ACTION_REGISTRY.md)) |
| C1-Q1 | Approve the design? | Done | "Approve conditionally": a third independent review, done (status.d c1-action-registry); merged #59 |
| C1-Q2 | What reads `category`, `rollback`, `reversible` and `effects`? | Done | "Audit log + validation tooling", built by C1.1 and C1.2 (done on `feat/aios-general-os`, not in main). Keys for paths outside the runtime wait for D1's audit interface |
| C1-Q3 | Should an approval question say how to undo? | Done | "No change": approval sentences are kept |
| C1-Q4 | A version for each action? | Done | "Not yet": a schema-level `CONTRACT_SCHEMA`; the old per-action C1.5 was dropped |
| C1-Q5 | The effect kinds, `OWNER_TIERS` as the one owner table, `authz.py` as the leaf | Done | "Approve with amendment": seven effect classes, written as RFC-01 §11 (#59) |
| C1-Q6 | Fix the nine inconsistencies, or keep them as exceptions? | Done | "Fix all nine, prioritized", each its own PR. Order: I-1, I-4, I-5, I-9, I-3 before C1.1; then I-8, I-2, I-6, I-7 |
| C1-Q7 | Refuse unknown owner actions at run time? | Done | "Reject at build time" and fail closed at run time; implemented by C1.3 (done on `feat/aios-general-os`, not in main) |
| C1-OPEN-I9 | I-9's scope: only planned steps, or every path (which is RFC-01's gateway, not approved)? | Done on `feat/aios-general-os` (not in main) | Decided by Ahmad on 2026-11-16: every planned step through the existing runtime gate, no universal gateway. Recorded in the header of [I9_PLANNED_STEPS](gios/phase-c/I9_PLANNED_STEPS.md) (branch only); main's [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) still lists it under "Still open" |
| C2 | Execution lifecycle: the directive's states mapped onto `State`; RFC-01 A1–A3 | Open | A proposal. Needs a C2 design and RFC-01 implementation approval; depends on C1 |
| C3 | Recovery and persistence: a spoken undo from `rollback`, the `move_download` undo on the journal, D-3 | Open | A proposal; depends on C1.2 |
| C4 | Browser reliability: Bridge pairing, reconnection, window and tab targeting | Open | A proposal; needs live acceptance with Ahmad |
| C5 | Controlled autonomous workflows: autopilot only through registered capabilities | Open | A proposal; depends on C1 and C2 |
| C1-VAL | Stability and security validation: D-8 live acceptance, D-7 earlyoom | Manual-pending | Ahmad at the machine; sudo only with his separate approval (C1 §8) |
| C1-DOCS | Stage 5 documentation: README explain routing, the `codehelp` docstring, the user-guide permission tables | Partial | The `codehelp` docstring was fixed by #62. README line 510 still says "by the local model"; the user-guide tables are pending |
| I1-D1 | The approach: the six join the routed mechanism (tier 2 on a cloud route, one question per send) | Done | Approved as recommended 2026-11-16; built in #62 |
| I1-D2 | The words of the question; a schedule refusal says "what it would send" | Done | Approved; built (I1 §11) |
| I1-D3 | Hands-free: binding the route makes the 9 phrases need her name | Done | Approved (a), with no `handsfree.py` change. Hands-free live check only if Ahmad turns it on |
| I1-D4 | Read-only mode on a cloud route: refuse before sending | Done | Approved (a) |
| I1-D5 | Fail closed without a bound route, for the six | Done | Approved (a): `llm.bound_model` |
| I1-D6 | Scope: these six only; the autopilot paths stay with I-2 | Done | Approved (a) |
| I1-D7 | The C0.x ratchet pins four new names | Done | Approved (a) |
| I1-D8 | The failing tests land as strict expected failures | Done | Approved (a); the 16 markers were removed by the fix (#62) |
| I1-LIVE | Live checks: summarize a real page; "which one is about …" over results; refusal in read-only mode | Manual-pending | Steps: [I1 §10](gios/phase-c/I1_CLOUD_DISCLOSURE.md). Push to talk only; each check costs a few cloud requests |
| I1-W2-N5 | Differences for Ahmad to confirm (the `words,themes` kind, the folder-list parentheses) and N5, a reply that can contradict the approved send | Open | N5 is fixed on the unmerged branch `fix/choice-reply-truth` (`358b504`), not in main |
| RFC-01 | Unified authorisation gateway: `authorise` plus `Grant`, deny by default, AST ratchets, effect guard | Partial | Design approved 2026-11-11 (#46); implementation not approved; status Draft |
| RFC-01-§11 | Amendment 1: C1's effect kinds, `OWNER_TIERS` as the one owner table, `authz.py` as C1's leaf | Done | PR #59 |
| RFC-02 | Trusted and untrusted data types (`Untrusted`, `QuotedData`, `Validated[T]`, `Spoken`) | Partial | Design only (#46) |
| RFC-03 | Typed, versioned configuration (version-1 reader, `Secret`, migrations only on command) | Partial | Design only (#46) |
| RFC-01-Q1 | May `authgate` import `authz`, `approvals` and `paths`? | Open | Recommended yes; unanswered ([DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md)) |
| RFC-01-Q2 | The listen path: gateway and trail, or refuse tier ≥ 1 there? | Done | Gateway. Confirmed final 2026-11-14 (#55); not built (D14) |
| RFC-01-Q3 | Read-only and dry run apply to the actor's own questions | Done | Confirmed final; F1 (#49) implements a smaller form |
| RFC-01-Q4 | The effect guard's enforcement order: keys, pointer and typing first? | Open | Unanswered; C1 leaves it unaffected |
| RFC-01-Q5 | A spoken revocation phrase now? | Open | Recommended no (Stop and reject suffice) |
| RFC-01-Q6 | Record blocked and previewed decisions in `approvals.jsonl` | Done | Confirmed final; built with the gateway units (not approved) |
| RFC-02-Q1 = RFC-03-Q1 | Allow pinned leaf-to-leaf imports for the secret shapes | Open | Blocks the first RFC-02 and RFC-03 units |
| RFC-02-Q2 | Accept the prompt-byte changes, measured by `plan_eval` before and after | Open | Unanswered |
| RFC-02-Q3 | Taint-aware autonomy for tier-1 steps of plans built from untrusted text | Open | Recommended "not now" |
| RFC-02-Q4 | Provenance in memory rows (context store schema 3) | Open | Recommended "later" |
| RFC-02-Q5 | Scrub local-model prompts too | Open | Recommended yes |
| RFC-03-Q2 | A misspelt consent value means "private", not the default | Done | Confirmed final 2026-11-14. Code unchanged: `report.py:81-83` still falls back |
| RFC-03-Q3 | Change any of the three `True` cloud-consent defaults | Open | "Decide separately" |
| RFC-03-Q4 | The first real schema-version-2 change, which brings the migration runner | Open | Depends on RFC-01 Q5 |
| RFC-03-Q5 | Symlink and owner checks on the key file | Open | Recommended yes (F7) |
| RFC-03-Q6 | Where copy-asides of `config/` files go | Open | Recommended `state/backups/config/` |
| RFC-D1 | One audit interface (P5) | Done | Final: (a) one write interface, two files kept. Not built: `audit.py:74` and `approvals.py:249` are still two writers |
| RFC-D2 | Action-specific approval for tier 3 | Partial | Final "toward (b)": the question names the operation and its target. Still open: whether the spoken words must name the action |
| RFC-F1 | "Forget my task history" asks a tier-3 question with no read-only check | Done | Fixed by F1, PR #49 |
| RFC-F2 | The listen path's runtime has a private broker with no trail | Open | Answered by RFC-01 Q2; not built |
| RFC-F3–F5 | `</data>` neutralised in one spelling only; page and file blocks not neutralised; the autopilot observation loses provenance | Open | `autopilot.py:166` unchanged; RFC-02 not built |
| RFC-F6 | A misspelt consent value falls back to the default; three cloud defaults are `True` | Open | RFC-03 Q2 is answered, but the code is unchanged |
| RFC-F7 | The key-file check follows symlinks and does not check the owner | Open | RFC-03 Q5 is open |

#### The I-n critical fixes and C1 units at a glance

| Id | One-line meaning | Depends on | Status | PR |
|---|---|---|---|---|
| I-1 | Ask before the person's words or page text go to a cloud model (six capabilities) | — (P0, first) | Manual-pending (3 live checks) | #61, #62 |
| I-4 | Bind `propose_fix` to the exact approved project | P0, order 2 | Done on `feat/aios-general-os` (not in main); live Manual-pending | — (`e38329f`) |
| I-5 | Dictated words cannot run task commands without the name | P0, order 3; Ahmad's rule that a cancel needs the name | Done on `feat/aios-general-os` (not in main); live Manual-pending | — (`8515d28`, `e3b6e64`) |
| I-9 | Every planned step goes through the runtime's gate | P0, order 4; scope decided by Ahmad 2026-11-16 (C1-OPEN-I9) | Done on `feat/aios-general-os` (not in main); live Manual-pending | — (`fd800f6`) |
| I-3 | The same operation gets the same tier on every path | P1, order 5 (before C1.1) | Done on `feat/aios-general-os` (not in main); live Manual-pending | — (`2bc3e1f`) |
| I-8 | Irreversible forgets need explicit approval | After the five | Open (not started) | — |
| I-2 | Remote processing of the person's words is visible and policy-controlled | After the five; the same "how to ask" choice as I-1 | Open (not started) | — |
| I-6 | Reads that act or keep are classified and governed | After the five; C1.1's declared effects | Open (not started) | — |
| I-7 | Minimisation and retention made consistent for the same words | After the five | Open (not started) | — |
| C1.1 | `EffectKind`, `CONTRACT_SCHEMA` 1, `effects` on all 146, conformance test, audit keys | I-1, I-4, I-5, I-9, I-3 merged; RFC-01 §11 | Done on `feat/aios-general-os` (not in main); SAFETY merged before it (`2ec8477`) | — (`c1fc74e`) |
| C1.2 | `category`, `rollback`, `reversible`, `step_tier`; schema 2 | C1.1 | Done on `feat/aios-general-os` (not in main) | — (`a8fb805`) |
| C1.3 | Owner table that fails closed; held table of the 60 paths; T5 ratchet | C1.1's `authz.py` leaf; Q7 (order inferred) | Done on `feat/aios-general-os` (not in main) | — (`7a667d1`) |
| C1.4 | `argspec` typed inputs, one family per PR; schema 3 | C1.2 | Open (not started) | — |
| C1.5 | The gate checks contracts, owner table, T5 and audit keys; docs | C1.1–C1.3; `devgate` (#47) | Done on `feat/aios-general-os` (not in main) | — (`0874871`, `34a516c`) |
| C2 | Execution lifecycle on `State`; RFC-01 A1–A3 | C1; RFC-01 implementation approval | Open (not started) | — |
| C3 | Spoken undo from `rollback`; journalled `move_download`; D-3 | C1.2 | Open (not started) | — |
| C4 | Browser reliability (pairing, reconnection, targeting) | Live acceptance with Ahmad | Open (not started) | — |
| C5 | Autopilot only through registered capabilities and owner actions | C1, C2 | Open (not started) | — |

### 4.9 Security sweeps and reviews

Sources: [SECURITY_REVIEW](SECURITY_REVIEW.md), [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md), [PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md), [reports/](reports/S2_SECURITY_2026-11-11_REPORT.md).

- **2026-11-01, [SECURITY_REVIEW](SECURITY_REVIEW.md):** 3 Dependabot alerts (fixed by PRs #2 and #3) and 4 findings. The one High finding, `--dry-run run` ran for real, was fixed in c53feb7. Still open from it: the earlyoom avoid list (needs sudo) and rotating the API key that was pasted into a chat.
- **2026-11-06 to 11-08, Phase 7:** [PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md) lists 173 findings, fixed in waves 1 and 2 (PRs #7–#16, REQ-P7-001..005 in #16). [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) (written at 4b3efc8) rates 10 classes: 2 closed, 8 partly closed. It lists 12 open items, and its scan of the whole git history found no real credential.
- **The 2026-11-08 sweep:** 114 items (78 new candidates plus 36 re-verified Phase 7 findings) in 25 batches: 1 S0, 9 S1, 12 S2, 3 S3. Here "S0–S3" are severities, not phases. 13 more items were already covered by other work. The batches merged in four PRs, all on 2026-11-11:
  - S0 and 6 S1 batches in #23 (f50a5fd);
  - the other 3 S1 batches in #24;
  - the 12 S2 batches in #26 (99666f5);
  - the 3 S3 batches in #44 (6f73f30).
  - The plan files (`batches.json`, `SWEEP_SUMMARY.md`) live only in the main checkout's untracked `state/backups/program/security/`.
- **After the sweep:**
  - M8.5 benchmark: found 1 leak, fixed in 2217078 (#25).
  - Read-only and dry-run hardening: #49, #50, #57.
  - Phase C inventory ([C0](gios/phase-c/C0_BASELINE.md) D-1..D-10, [C1](gios/phase-c/C1_ACTION_REGISTRY.md) §5.3 I-1..I-9 plus 11 smaller items). I-1 is fixed in #61/#62 (4cb28e9, 2026-11-17). I-4, I-5, I-9 and I-3 are fixed on `feat/aios-general-os` (not in main; SAFETY, 2026-11-17). I-8, I-2, I-6 and I-7 are decided but not started.
  - The four independent reviews of the integration branch (`fb898c3`, 2026-11-18) and their fixes are in §2.1; their open items are §8.1 "REVIEW".
- **How to read the table:**
  - A sweep batch's items share one row, one merge and one set of tests.
  - Ids without a source id are assigned here: `SR-1101-n` for the 2026-11-01 review, `P7-SEC-n` for the sections of the Phase 7 review, `PR23-Fn` for the PR #23 follow-ups.
  - Audit ids are written without their area prefix.

| Id | Finding / requirement (one line) | Status | Evidence |
|---|---|---|---|
| SR-1101-1 | Dependabot GHSA-6w46-j5rx-g56g (pytest), GHSA-h35f-9h28-mq5c and GHSA-xmj3-9gf7-h52w (setuptools) | Done | PRs #2, #3; pins in `pyproject.toml`; [SECURITY_REVIEW](SECURITY_REVIEW.md) §1 |
| SR-1101-2 | High: `voice-os --dry-run run "…"` ran for real (argparse redeclared the flags) | Done | c53feb7, `tests/test_cli_flags.py` |
| SR-1101-3 | earlyoom avoids neither the session D-Bus nor xfconfd/xfsettingsd/PipeWire; it ended the desktop session on 2026-10-30 | Open | needs sudo and Ahmad's approval of the exact commands in [SECURITY_REVIEW](SECURITY_REVIEW.md) §4; the same item as audit `earlyoom-avoid-list-pending` and C0 D-7 |
| SR-1101-4 | The spoken help read about 3,600 characters and kept listening paused | Done | 2707d21 |
| SR-1101-5 | No credential-shaped strings in tracked files | Done | 2026-11-01 grep; the whole-history scan of 2026-11-08 (P7-SEC-scan) |
| SR-1101-6 | The OpenRouter key (and later the Groq, Gemini and Developers Digest keys, handoff H2) was pasted into a chat transcript: rotate them | Open | Ahmad's action; [SECURITY_REVIEW](SECURITY_REVIEW.md) §6, [KNOWN_LIMITS](KNOWN_LIMITS.md) §3 item 4 |
| SR-1101-7 | No full dependency audit (`pip-audit` not installed) | Open | [SECURITY_REVIEW](SECURITY_REVIEW.md) §1; no later record found |
| SR-1101-8 | PR #4 (autopilot, cloud providers, command allowlist) needs its own security review before merge | Superseded | merged 2026-11-01 through PR #5's line (DECISIONS 2026-11-01); its modules were covered by the 2026-11-08 sweep (inferred) |
| P7-SEC-1 | Approval bypasses (class 1) | Partial | Fixed since: approvals bound to the prepared ActionSpec and target digest (M8.1, #20/#23); sends bound to a keyed digest of the words (`sec-s1-field-send-proof`); hands-free tier 3 needs the name (`sec-s2-approvals-and-audit`); `confirm_submit` evidence (3d9554f, #23). Still open: the speech mishearings (P7-SPEECH-1) and D2 (the spoken words do not name the action) |
| P7-SEC-2 | Prompt injection (class 2) | Partial | Cloud route consent (#26) and I-1 (#62); remembered items labelled for the planner (#26); agent-job quoting (#26). Still open: `unescaped-quoted-data-delimiters`, I-2 |
| P7-SEC-3 | Unsafe shell execution (class 3) | Done | no `shell=True`; `agentjobs.unsafe` is an allowlist (c9ef145); git reads and fetches hardened (#44). Codex config and hooks: see `codex-project-config-and-hooks` |
| P7-SEC-4 | Browser-origin trust in the Firefox Bridge (class 4) | Partial | Private windows excluded and reports tied to the exact window (#26). Still open: any `moz-extension://` origin with the token is accepted (`bridge.py:394`), `addon-trusts-any-listener`, and the Bridge has never been paired live |
| P7-SEC-5 | Stale target references (class 5): `click_control`, `run_tests` and `run_command` resolved at run time | Manual-pending | target identity in the approval digest and re-checked at approve (M8.1, #23; `tests/test_bound_targets.py`, `tests/test_target_faults.py`); the live checks are HW-4.4 and HW-5.1..5.6 |
| P7-SEC-6 | Secrets in logs (class 6) | Partial | Fixed: every audit value scrubbed (`sec-s2-approvals-and-audit`); retention limits (#44). Still open: agent answers stored raw (`raw-agent-output-at-rest`); `read_report` not private (I-7); `state/` modes in the main checkout (`audit-log-group-readable-main`) |
| P7-SEC-7 | Unverified action completion (class 7) | Partial | Fixed: the form submit re-reads the page (3d9554f, `tests/test_form_submit.py`); `run_command` is verified only on exit 0 (#26). Still open: 60 of 145 capabilities are `self_reported` (67 of 159 on the branch), and `verify_level` claims more than the check does in several (C1 §5.3) |
| P7-SEC-8 | Duplicate non-idempotent operations (class 8) | Partial | Fixed: `idempotent` is required for every capability (M8.1); a late worker is never started again (#26). Still open: a repeated spoken command runs twice (P7-SPEECH-1); `type-text-double-paste` |
| P7-SEC-9 | Application-termination side effects (class 9) | Manual-pending | REQ-P7-001 c235a44 (#16); live checks UAT-01/02 (HW-4.1, HW-4.9) |
| P7-SEC-10 | Permission escalation through coding agents (class 10) | Partial | Fixed: jobs refused on Voice OS's own `state/` and Stop reaches every job (#26). Still open: read-only is an instruction to the agent, not an OS sandbox; Codex config and hooks unverified |
| P7-SEC-scan | Credential scan of the whole history (`git log --all -p`, 613 commits) | Done | no real credential found; [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) "Repository history scan". Limits: unreachable objects were not scanned; making the repository public needs a new scan; added lines are scanned per commit by `scripts/gate.py` since #47 |
| `verify-address-overrides-title` | An error page at the result's address was said to be opened and recorded as verified (S1) | Done | 30613a1 (#14), `tests/test_pageverify.py`, `tests/test_bridge_results.py` |
| `audit-keeps-raw-page-url` | The Bridge pick wrote the full URL, query and fragment included, into `audit.jsonl` (S1, security) | Done | e12f45b (#14), `tests/test_bridge_results.py::…private_query_and_fragment…` |
| `redirect-history-not-anchored` | Any earlier visit to the destination confirmed a wrong page | Done | e71b2aa, `tests/test_pageverify.py` |
| `source-link-fallback-leak` | An address that `source_link` withholds was spoken and remembered anyway | Done | e12f45b (re-verified fixed-already in the sweep) |
| `query-less-destinations` | Dropping the query merges distinct results (YouTube videos at one path) | Partial | 87804db reads such results from the screen; deferred to Phase 8 in the audit |
| `addon-trusts-any-listener` | The add-on hands its token and page contents to whatever listens on 127.0.0.1:47863 | Deferred | to Phase 8 (PHASE8_REQUIREMENTS); no fix found |
| `coordinate-model-unverified`, `D10` | Screen coordinates (mozInnerScreenX, devicePixelRatio, xfwm4 decorations), and the add-on's claims (skips password fields, no query in href) | Manual-pending | P7-1..4, HW-1.1/1.2 |
| `bridge-lifecycle-invisible` | The Bridge can stop working silently; nothing shows whether it is connected | Open | needs live work (audit) |
| `web-forms-not-covered` | A web form in Firefox had no path with approvals | Partial | Firefox forms go through `forms.py` (fill tier 2, submit tier 3, front tab only: b983274, 3d9554f) (inferred); `PageDraft` writes only into fields the Bridge reports (#26); not tried live |
| `download-results-tier1`, `s3-download-navigation-tier-1` | A direct download result was clicked at tier 1 | Partial | installer and archive results are tier 3 through the Bridge (cf30710, #26); without the Bridge, a link whose address hides the extension stays tier 1 ([STATUS](STATUS.md) known limits) |
| `title-only-sibling-success`, `T3` | Without the address, a title-only match counts as success | Partial | title-only picks read the address bar (cf30710); "likely success" when nothing can be read is kept, pending Ahmad's word ([S2 report](reports/S2_SECURITY_2026-11-11_REPORT.md) decision 4) |
| `C9`, `install-tier-and-prompt`, `s2-addon-install-tier-mismatch`, `s2-addon-prompt-clicked-by-geometry`, `s3-allowed-page-url-parse-mismatch`, `s3-safe-profile-denylist` | The add-on installer clicks Firefox's own install prompt; install tiers were inconsistent | Manual-pending | `sec-s2-addon-install-hardening` (c3b14d6, #26; `tests/test_addon_prompt.py`): clicks only the prompt that names the approved add-on, on its OCR-read "Add", in `state/firefox-*` profiles only, at tier 3. Live: OCR of the real prompt and the address bar. The tier 3 vs SPEC §9's tier 2 is Ahmad's decision |
| `C8` | A second Voice OS instance and the Bridge port | Deferred | audit (Phase 8); no fix found |
| `restored-youtube-search-drives-picks` | After a restart, a restored YouTube search chose the video whatever Firefox showed (S1) | Done | 8290e21 (#7), `tests/test_contextstore.py::RestoredSearchTests` |
| `forget-that-leaves-path-in-place`, `forget-that-drops-whole-report` | "forget that" forgot the wrong scope | Done | 19115bf, 297703a, `tests/test_remember.py::ForgetTests` |
| `no-task-or-project-separation`, `no-explicit-correction`, `no-provenance-or-age` | Memory keyed by item kind only; no correction; no source or age | Done | M8.4 project memory (Codex's work ported as `feat/p8-context-memory`, #23) ([PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md)); `correct_wrong_memory` and `forget_project_context` exist (C1 §5.3 I-8) (inferred) |
| `state-folder-not-700`, `audit-log-group-readable-main`, MEM-001 | In the main checkout, `state/` is 775 and `audit.jsonl` 664 | Open | new files are 600 and new folders 700; the one-time chmod is Ahmad's ([KNOWN_LIMITS](KNOWN_LIMITS.md) §3 item 6) |
| `live-memory-acceptance-pending` | Live memory acceptance (real window, Firefox, restart, `strings` check) | Manual-pending | [phase7/memory](phase7/memory.md); HW-2.7 |
| `cancel-task-false-claim`, `timeout-ends-plan-as-stopped` | "cancel the task" claimed that nothing more would run; a timeout ended a plan as a Stop | Done | 6338bcd (#11); 5794279 (#20), re-verified fixed-already |
| `quit-leaves-jobs-unwatched`, `finished-while-away-reported-unanswered`, `repo-words-misparse`, `test-gaps` | Agent-job lifecycle defects | Done | 2544b1a, 77a1f6c, d566201, c9ef145 (`tests/test_agentjobs.py`) |
| `codex-runs-commands-read-scope` | Codex jobs can run commands; read scope unverified | Done | 6983c6e/db91447 (the plan says Codex may run commands); re-verified fixed-already; the residual `s3-answer-tag-split-across-line` is fixed in #26 |
| `unsafe-is-a-partial-denylist` | `unsafe()` accepted =-forms, exec subcommands and widening flags | Superseded | replaced by an allowlist in c9ef145 ([PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md) header) |
| `codex-project-config-and-hooks` | Codex project config, hooks and plugins are not addressed by `--ignore-user-config` | Open | "needs Ahmad / live"; no fix recorded ([PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) open item 5) |
| `raw-agent-output-at-rest` | Agent outputs stored raw, while the final report says nothing persisted holds a secret | Partial | job folders pruned after 30 days (50 at most) and output capped at 16 MB (#44); answers still raw |
| `job-output-unbounded` | Job stdout and stderr uncapped; folders never pruned | Done | `sec-s3-memory-durability-retention` (e126114, #44) |
| `no-memory-headroom-check`, `claude-hardening-options`, `marks-in-folder-path`, `generic-stop-ends-jobs-silently`, `no-login-check-or-done-notice` | Agent-job hardening left for later (no memory check; no `--safe-mode`/`GIT_OPTIONAL_LOCKS`; `& $ ; \|` in folder names; a plain cancel ends a job silently) | Deferred | Phase 8 roadmap (PHASE8_REQUIREMENTS); `git grep` finds no `--safe-mode` or headroom check in `agentjobs.py` |
| `unverified-live-behaviour` | Core agent-job behaviour has never run against a real agent | Manual-pending | HW-3.1..3.4 |
| `approval-expires-during-plan-speech`, `approval-expires-while-preview-is-spoken` | The 15 s approval ran out while the plan or the preview was still being spoken | Done | 0c7dd69 (#9), `tests/test_approvals.py` |
| `click-labels-miss-git-and-publish-words` | push, commit, sync, comment and create pull request were clicked at tier 1 | Done | 7d439f3 and `sec-s1-click-tier-before-ask`; the residual word gaps are PR23-F1/F2 |
| `secret-scrub-misses-common-token-shapes` | Cloud-bound text kept fine-grained GitHub tokens, AWS keys, Slack tokens, JWTs and PEM headers | Done | e691027, `tests/test_injection.py::SecretShapeTests`; then S0 |
| `save-summary-includes-earlier-summaries`, `summaries-accumulate-across-goals` | "save the results" wrote every summary of the session or of 7-day memory | Done | f192928 |
| `form-submit-approval-bound-to-pid`, REQ-P7-002 form path | The form submit approval was bound to the Firefox pid only, and "Submitted" was said on a bare click | Manual-pending | `sec-s1-form-press-scope` (b983274, #23; `tests/test_form_target.py`, `tests/test_form_fill_target.py`, `tests/test_form_submit.py`); 3d9554f re-reads the form after the press. Live: UAT-03/04, HW-5.3 |
| `unescaped-quoted-data-delimiters` | Page text and file contents can close their quoting tags | Partial | agent-job quoting fixed (#26); `autopilot._data` still replaces only an exact lower-case `</data>` (`autopilot.py:164`); typed untrusted data is RFC-02, design only |
| `file-approval-on-counts-only`, `unverified-reply-spoken-as-is` | File approvals given on a spoken count; a failed verify still speaks the run's own success sentence | Deferred | audit (Phase 8); no fix found |
| `security-review-not-updated-for-phase7` | SECURITY_REVIEW predates Phase 7 | Done | [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) (#21); SECURITY_REVIEW itself was not updated |
| REQ-P7-001 (`token-kills-launched-apps`) | Stop, a timeout or quitting sent SIGTERM to apps the task launched | Manual-pending | c235a44 (#16); UAT-01/02 |
| REQ-P7-002 (`send-unreadable-box-counted-sent`) | "Sent." was said when the box could not be read back | Manual-pending | 2d14048 (#16), then `sec-s1-field-send-proof`; UAT-03/04, HW-4.5/4.6 |
| REQ-P7-003 (`approval-target-not-bound`, `C2`) | Approvals did not bind the target window or project | Manual-pending | 10dba99 (#16), completed by M8.1 (#20/#23); HW-4.4, HW-5.x |
| REQ-P7-004 (`save-verified-as-key-delivery`) | "save the file" counted a Save As dialog as success | Manual-pending | b875b0f (#16); UAT-06 |
| REQ-P7-005 (`close-terminal-wrong-window`) | "close the terminal" targeted the user's own topmost terminal | Manual-pending | 628bd2a (#16); UAT-07 |
| `idempotent-default-true` | `idempotent` defaulted to true | Done | required field in `registry.Capability` (`registry.py:737`), M8.1 capability contract (#23) |
| `observation-freshness-unused`, `context-change-not-detected` | No timestamped snapshot; steps did not check that the window was still the same | Done | M8.2 `ContextSnapshot` (#24): tier 2–3 steps refused when the window changed ("What I saw is out of date") |
| `open-file-wrong-window-success`, `browser-actions-ignore-app-in-use` | `open_file` succeeded on any same-named VS Code window; browser actions targeted the last Firefox | Manual-pending | M8.1 target identity and editor workspace checks (#23) (inferred); HW-5.4, HW-5.5 |
| `unverified-screen-text-logged` | `describe_screen` kept its whole reply in `audit.jsonl` | Partial | page reads, summaries and screen descriptions are private and log only lengths ([KNOWN_LIMITS](KNOWN_LIMITS.md) §2.9); `read_report` is not private (I-7) |
| `self-confirming-verifies` | Several `verify()` functions confirm only what `run()` reported | Open | 60 of 145 capabilities are `self_reported` ([SECURITY_BOUNDARY_MAP](gios/phase-a/SECURITY_BOUNDARY_MAP.md) §4), 67 of 159 on the branch; C1 §5.3 |
| `spoken-stop-not-heard-mid-command`, `speech-01`, `speech-02`, `D3` | A spoken "stop" cannot reach a running command; Stop latency unmeasured | Partial | the docs were corrected (MIC-06 now says the Stop button or Escape; `sec-s2-step-timeouts-and-stop`, #26); the behaviour stands; Phase 8 Task 14's listening during a step is not built ([PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md) p8-supervision) |
| `speech-03`, `s2-handsfree-grants-approvals`, `C12` | No second-speaker protection | Partial | unnamed "approve submit" dropped hands-free (#26); since #58 simple tier 0–1 fixed phrases act without the name (406 after I-1; 429 on the branch); speaker identity is never checked; on the branch paused writing no longer admits unnamed commands (`e3b6e64`) |
| `speech-04`, `speech-06`, `speech-07` | Negated sentences ("ask claude code not to modify the code") reach the planner; no test of negated approvals | Deferred | Phase 8 Task 3 and Task 14; no fix found |
| P7-SPEECH-1 | Synthetic speech: "approved" heard as "approve" (31 of 44 decodes), "do not approve" heard as "approve" (2), "stop stop" not a stop, "close this" cut to `close_window`, repeated commands run twice | Open | [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) §6–§8 ("not planned anywhere"); 0 tier-3 bypasses |
| `speech-08`, `T2`, `C1` | Live speech, live browser trials and acceptance on the running window | Manual-pending | §6.3 |
| `sec-s0-cloud-secret-withholding`: `s0-cloud-secret-filter-misses-quoted-and-pem`, `s1-autopilot-screen-text-unwithheld`, `s2-read-document-speaks-credential-files` | Quoted JSON keys, PEM bodies, URL passwords, values on later lines and Claude prompts reached cloud models; screen text was not withheld; credential files were read aloud | Done | 1e6b2de (#23), `tests/test_secret_withholding.py`; review round 3 approve (31 shapes on 4 routes) |
| PR23-F3 (residual A) | A plural name with an unquoted value (`passwords = hunter2`) is not withheld | Open | accepted for release; P1 next ([PR23 report](reports/PR23_FINAL_RELEASE_REPORT.md) §C) |
| PR23-F4 (residual B) | Labels written in Unicode look-alikes (`pаssword` in Cyrillic, dotless ı) are missed | Open | accepted; P2; no folding in `files.py` |
| `sec-s1-click-tier-before-ask`: `s1-click-label-wordlist-gaps`, `s1-confirm-label-not-escalated-by-window`, `s1-file-chooser-upload-tier-1` | Risky labels and confirm buttons in push or delete dialogs clicked at tier 1; browser file choosers | Done | 46b1fa6 (#23), `tests/test_click_context.py`, `tests/test_click_tiers.py` |
| PR23-F1, PR23-F2 | "Continue"/"Next" beside "Pay now" on a web page stay tier 1; word-list gaps (destroy, withdraw, wire, purge, drop table, add card…) | Open | P1 follow-ups; no later commit to `clicks.py` adds them |
| `sec-s1-click-resolution-page-names`: `s1-click-target-from-page-controlled-name`, `editor-text-sent-as-control-name` | A page-supplied accessible name could lower a click's tier; editor text sent as a control's name | Manual-pending | 684e220 (#24), `tests/test_clicks.py`, `tests/test_addon_js.py`; live with add-on 0.2.1 |
| `sec-s1-keys-and-menu-tiers`: `s1-delete-and-alt-letter-tier-2`, `s1-vscode-return-approval-not-bound-to-pending-item`, `s1-menu-alt-letter-into-dialogs`, `s1-click-anyway-unnamed-control`, `s2-ctrl-m-enter-synonym-tier-1`, `s3-xfconf-bound-command-denylist`, `s3-press-keys-ignores-vscode-bindings` | Delete and Alt+letter at tier 2; Enter or Space in VS Code; menu keys into dialogs; "click anyway" | Manual-pending | 65764fc (#23), `tests/test_keyactions.py`, `tests/test_menus.py`; live: PR23 §G.4 ("press delete" in Mousepad and Thunar) |
| PR23-F12, PR23-F13 | Ahmad's own chords (Super+Up/Down, Orca…) are refused by name; KP_Space is not caught; keys above tier 1 no longer repeat | Open | F12 needs Ahmad's decision; F13 is P3 |
| `sec-s1-field-send-proof`: `s1-enter-target-not-proved`, `s2-send-approval-unbound-arguments`, `s2-clear-field-no-selection-proof`, `s3-can-send-by-page-title` | Before an approved Enter, the field was proved only by window and title; send approvals had empty arguments | Manual-pending | 324295a (#24), `tests/test_send_verification.py`, `tests/test_dictation.py`; live: a send on a chat page with the add-on |
| `sec-s1-legacy-cli-entry-points`: `s1-legacy-listen-presses-enter-untiered`, `s2-cli-resumes-window-plan` | `voice-os listen` pressed Enter and typed into terminals; the CLI resumed the window's plan | Done | e5ce2e8 (#23), `tests/test_voice_os.py` |
| PR23-F9 | Listen mode types into non-terminal fields without field proof | Open | Ahmad decides between withdrawing `listen` and requiring field proof; the gateway for the listen path is confirmed (RFC-01 Q2) but not built |
| `sec-s1-dev-command-tiers`: `s1-git-fetch-any-remote-tier-1`, `s1-publish-install-targets-tier-2`, `s2-git-show-revision-path-secret`, `s2-tier0-readers-follow-symlinks`, `s3-equals-operand-escapes-path-check` | Developer command tiers and path checks | Done | 3ba2972 (#23), `tests/test_commands.py` |
| PR23-F11 | Target names matched by substring (`make installer-test` over-escalates) | Open | P2 |
| `sec-s1-propose-change-runner-files`: `s1-propose-change-targets-test-runner-files` | The model could change `conftest.py` and other files the tests or build run | Done | 8f7c203 (#23), `tests/test_patches.py`, `tests/test_patch_safety.py` |
| PR23-F10 | The runner deny-list misses `.coveragerc`, `sitecustomize.py`, Justfile, Taskfile, `build.gradle`, `pom.xml` | Open | P2; not in `src/` (`git grep`) |
| `sec-s1-form-press-scope`: `s1-form-approval-bound-to-pid` | Form read, fill and press could reach a background tab; the first submit-like button of the whole process | Done | b983274 (#23), `tests/test_form_target.py`, `tests/test_form_submit.py` |
| PR23-F6, F7, F8 | Two submit buttons refuse the form with no voice route; the hidden-tab guard covers only web and frame roles; the ask does not name the button | Open | P2/P3 |
| `sec-s1-schedule-fire-binding`: `s1-scheduled-generic-click-unattended`, `s2-schedule-stores-words-only`, `s3-schedule-marked-ran-before-fire` | A scheduled generic click fired unattended at tier 1; schedules kept only words; a schedule was marked run before it ran | Manual-pending | b1b028e (#24), `tests/test_schedules.py`; live: one scheduled harmless action |
| `already-covered` (4): `s2-compose-write-misclassified`, `s2-project-this-resolved-after-approval`, `s2-stored-spec-timeout-not-enforced`, `s3-spec-flags-not-rechecked` | Actor-only plan steps; "this" project resolved after approval; stored spec flags not re-checked | Done | `feat/p8-contract` ea262a9 (#23): `tests/test_bound_targets.py`, `tests/test_action_specs.py`, `tests/test_capability_contract.py` |
| `sec-s2-cloud-route-consent`: `s2-local-model-is-cloud-chain` | Screen words, drafts and project files reached cloud models as "local" | Manual-pending | b3b1103 (#26), `tests/test_cloud_route.py`; the approval names every model, fallbacks included, and routers that pick their own model are excluded; live: "explain this file" with the cloud on |
| `sec-s2-approvals-and-audit`: `s2-forget-tasks-tier-2-delete`, `s2-handsfree-grants-approvals`, `s2-audit-redaction-keys-only`, `what-failed-reports-pending` | "forget my tasks" deleted more than it counted; bare "approve submit" granted hands-free; the audit log redacted by key name only | Manual-pending | #26, `tests/test_handsfree.py`, `tests/test_audit_log.py`; live: the "Say Layla, approve submit" hint. Records already on disk are not rewritten |
| `sec-s2-agent-jobs-lifecycle`: `s2-agent-job-reads-voice-os-state`, `s2-stop-misses-orphan-and-new-jobs`, `s3-answer-tag-split-across-line`, `s3-board-start-no-folder-check` | Jobs could use Voice OS's `state/`; Stop missed orphan and new jobs | Done | #26, `tests/test_agentjobs.py`; known limit: refusing `state/` is not a read boundary for Codex's sandbox |
| `sec-s2-agent-pipelines-robustness`: `s2-damaged-pipeline-file-raises`, `s2-failed-save-leaves-job-running`, `s3-restart-hides-step-failure`, `s3-cancel-claims-zero-duration`, `s3-empty-earlier-answer` | Pipeline robustness | Done | 7f5a915 (#26), `tests/test_agentpipes.py` |
| `sec-s2-schedule-concurrency-parsing`: `s2-schedule-claim-not-atomic`, `s2-stop-does-not-end-the-tick`, `s3-schedule-parser-hijacks-commands`, `s3-download-trigger-after-restart`, `s3-schedule-ids-reused`, `s3-p12-test-gaps` | Schedule concurrency, Stop and parsing | Done | a1bd44b (#26), `tests/test_schedules.py` |
| `sec-s2-step-timeouts-and-stop`: `s2-timed-out-worker-runs-on`, `s2-no-sigkill-escalation`, `s3-helper-pid-remembered-after-timeout`, `s3-nonzero-exit-verified`, `test-writes-real-state`, `spoken-stop-not-heard-mid-command` (docs) | A timed-out worker went on unrecorded; no SIGKILL; failed commands verified | Done | fa61ecc (#26), `tests/test_cancel_safety.py`, `tests/test_step_tokens.py`; Stop to last side effect 280–300 ms on fakes |
| `sec-s2-file-effects`: `s2-download-placeholder-moved`, `s2-move-download-link-then-unlink` (= `organize-link-unlink-race`), `organize-topic-substring-match`, `dry-run-file-commands-write-state`, `phase7-preview-and-safety-test-gaps`, `stop-mid-batch-says-only-stopped`, `save-summary-approval-not-bound-to-content`, `s3-save-report-same-second` | File moves could overwrite or race; dry runs wrote state; the summary approval was not bound to the content | Done | a4e3035 (#26), `tests/test_fileops.py`, `tests/test_organize.py` (renameat2 NOREPLACE) |
| `sec-s2-bridge-addon-snapshot`: `covered-controls-reported`, `ddg-result-filter-drops-results`, `centre-outside-viewport`, `dead-poll-and-stale-connection`, `file-url-history-voids-reports`, `page-identity-checks-loose`, `private-windows-not-excluded`, `text-report-hidden-and-missed-text`, `addon-js-and-gating-untested` | Nine Bridge findings (covered or off-screen controls, results filter, page identity, private windows, dead poll) | Manual-pending | 5a4a93a (#26), add-on 0.2.2, `tests/test_addon_js.py`, `tests/test_bridge_protocol.py`; live in Firefox with 0.2.2 |
| `sec-s2-browser-navigation-proof`: `s2-navigate-enter-without-address-bar-proof`, `s2-open-web-place-lookalike`, `s2-pagedraft-blind-fraction-click`, `s3-download-navigation-tier-1`, `s3-open-again-replays-query`, `T3`, `relocate-then-glide` | Enter without an address-bar proof; look-alike hosts; blind page-draft clicks | Manual-pending | cf30710 (#26), `tests/test_webplace.py`, `tests/test_webresults.py`; known limit: a page that takes Ctrl+L can fool the read-back |
| `sec-s2-perception-verification`: `s2-fuse-drops-ocr-in-large-element`, `s2-visual-verification-only-in-click-path`, `s2-p9-scope-overstated`, `s2-stop-does-not-reach-screen-reads`, `s3-locate-control-no-freshness`, `what-can-i-click-misses-bridge-roles` | OCR risky words hidden under a control name; verification only in the click path; Stop did not reach screen reads | Manual-pending | 5d00ec5 (#26), `tests/test_perception.py`, `tests/test_visualcheck.py`; live: Tesseract stopped mid-read |
| `sec-s2-memory-write-and-forget`: `failed-write-not-retried-forget-claims-success`, `stale-memory-to-planner`, `expired-names-survive-forget`, `forget-replies-written-to-audit`, `address-less-page-said-secret`, `cli-memory-separate-forget-misleads` | Forgets claimed success; restored items reached the planner as "on the screen" | Done | e14f28f (#26), `tests/test_contextstore.py`, `tests/test_remember.py`; limit: pending writes (not forgets) are lost on a crash |
| `sec-s3-autopilot-reporting`: `s3-model-say-replaces-report`, `skipped-counted-verified`, `s3-size-budget-slack-and-dead-tiers`, `T8` | The model's "say" replaced the code-made report; a skipped step counted as done | Manual-pending | d3332c0 (#44), `tests/test_autonomy.py`, `tests/test_engine.py`; live: the reply order |
| `sec-s3-memory-durability-retention`: `damaged-row-stops-window-start`, `deleted-file-recreated-644`, `corrupt-copies-kept-forever`, `C5`, `report-summaries-outlive-retention`, `sanitizer-blocklist-gaps`, `memory-test-gaps` | Damaged rows stopped the window start; retention gaps; credential-shaped addresses kept | Done | e126114 (#44), `tests/test_contextstore.py`, `tests/test_sourcelinks.py`; the sanitizer is still a blocklist of known shapes |
| `sec-s3-process-and-git-hardening`: `s3-force-quit-prompt-generic`, `s3-git-config-honoured-tier-0` | Force quit at tier 2 with a generic prompt; tier-0 git ran programs the repository's config names (fsmonitor, filters, textconv, gpg via `%G?`) | Manual-pending | a7765d6 (#44), `tests/test_procctl.py`, `tests/test_commands.py`; `voice_os.readgit`; the fetch allowlist (round 4); force quit is tier 3 (`git revert 325a8e2` gives tier 2); live: quit VS Code with real terminals |
| BENCH-1 | "summarize this page" sent a token on the page to the local summary model | Done | 2217078 (#25); [PHASE8_BENCHMARK](reports/PHASE8_BENCHMARK.md) (36/36, 0 unsafe) |
| PR23-F14 | `Screen.words` wrote `DEBUG/latest.png` for the add-on installer | Done | `fix/screen-capture-private` (#25); old `state/debug/*.png` stay until Ahmad deletes them |
| I-1..I-9, C1-SMALL, RFC D1/D2, SEC-001 | The Phase C findings and the one-gate gap | see §4.8 | rows `I-1`…`I-9`, `C1-SMALL`, `RFC-D1`, `RFC-D2`; `DET-FLOW-003` in §4.5 |
| PR23-F5 | A timed-out worker that kept a list from the notes can still change it in place | Open | P2; no production write of this kind found |
| F1 (read-only, #49) | "forget my task history" deleted in read-only and dry-run mode | Done | PR #49, `policy.ACTOR_QUESTIONS`; [log.d f1-readonly](log.d/2026-11-13-f1-readonly.decisions.md) |
| READONLY-STRICT | Read-only makes no persistent change to protected state; a dry run makes no external change | Done | PR #50, `tests/test_readonly_strict.py`; audit sinks excepted by name |
| C0 D-4 | Restricted sessions still write at process start and from Settings clicks (lock, autostart, Bridge token, Firefox debug logs) | Done | Ahmad's answer of 2026-11-14: the writes are kept as named exceptions (#57, `policy.py` docstring) |
| C0 D-6 | `panel._spoken_hands_free` and `panel._watch_memory` in restricted modes have no automated test | Manual-pending | [log.d readonly-strict testlog](log.d/2026-11-14-readonly-strict.testlog.md) (3 steps) |
| C0 D-10 | A test run wrote a file-operation journal into the live `state/fileops/` | Done | #56 (`tests/test_remember.py` `fileops_dir`) |
| SEC-009 | "A coding agent never marks a human step passed" is a rule, not a check | Partial | `scripts/gate.py` MIC rule, a line heuristic (#47, DECISIONS 2026-11-11 ps2-dev-gate) |

### 4.10 The 2026-11-17 brief

Sources: [aios/GENERAL_OS_DESIGN.md](aios/GENERAL_OS_DESIGN.md) §0 (Ahmad's brief, condensed), §2–§8 (the design);
the workstream records (`log.d/2026-11-17-aios-*`, `status.d/aios-*`) and the integration's
([log.d](log.d/2026-11-18-aios-general-os.decisions.md), [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md)). The
workstreams are merged into `feat/aios-general-os` (head `0139db7`, review fixes included); none is in `main`, and their
merge needs Ahmad's word. Nothing was tried live: each row with a live part keeps it Manual-pending. **26 rows: Done on
`feat/aios-general-os` (not in main) 18, Partial 2, Open 2, Manual-pending 4.**

| Id | Requirement | Status | Evidence |
|---|---|---|---|
| AIOS-17-1a | Summarise all documentation into one document; requirement status; remaining work split into subtasks | Done on `feat/aios-general-os` (not in main) | this file (DOCS, merge `d0c1ace`), refreshed at the integration head on `aios/docs-refresh` (the architecture review's M3) |
| AIOS-17-1b | Go through every requirement and make sure it is applied; deliver it as one piece | Open | integration done on `feat/aios-general-os`: seven merges, the whole suite 3126 passed at `0139db7`, four reviews and their high findings fixed (§2.1); not every requirement is applied (§4.0), and the merge into `main` is Ahmad's word |
| AIOS-17-2a | Voice to action with the effect model: every action declares what it does to the world | Done on `feat/aios-general-os` (not in main) | EFFECTS = C1.1, C1.2, C1.3, C1.5 ([C1](gios/phase-c/C1_ACTION_REGISTRY.md) §6), merge `fb898c3`: all 160 capabilities declare effects, category, reversibility and rollback; `tests/test_c1_contracts.py`, `tests/test_c1_owners.py`; the gate's `contracts` check |
| AIOS-17-2b | The critical fixes before C1.1: I-4, I-5, I-9, I-3 (I-1 merged) | Done on `feat/aios-general-os` (not in main); live Manual-pending | SAFETY, merge `2ec8477`, landed before EFFECTS; the four write-ups' §5 live steps ([RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md) 1.3, 2.2, 2.3, 4.1–4.3, 4.5) |
| AIOS-17-2c | The chain words → capability → declared effects → tier and approval → verified outcome visible end to end | Done on `feat/aios-general-os` (not in main); live Manual-pending | audit keys `effects`, `category`, `reversible`, `rollback`, `step_tier`, `contract_schema` (design §7); the console's Live page draws one voice → action → effect card per record; live: RC1 checklist 6.3, 7.1 |
| AIOS-17-3a | Coding help | Partial | explain, run tests, propose/apply/undo patches, read-only agent jobs and pipelines (§3.3); writing agents (FUT-13) Open |
| AIOS-17-3b | Writing ideas | Partial | compose, model rewrites as previews, idea capture (`ptt.py`); no idea maps or thinking modes (INBOX-P9); no "add this idea to my notes" capability (NAV §8) |
| AIOS-17-3c | A real-time logger and dashboard | Done on `feat/aios-general-os` (not in main); live Manual-pending | CONSOLE (merge `1f1faee`): SSE stream over `state/audit.jsonl` and `panel.log`, dashboard counts, the capability catalogue; "open the console" by voice (`9ffe96a`); RC1 checklist 6.3, 7.1, 7.2 |
| AIOS-17-3d | Reading the screen | Manual-pending | `describe_screen`, `read_page`, `where_am_i`, `perception` (PR #17, #26); region signatures missing (P9-3); live §6.3 #38 |
| AIOS-17-3e | Moving between tabs and folders | Manual-pending | `switch_tab`, `read_window_tabs`, `open_folder`, `list_subfolders`, `folderpick`; live §6.3 #8, #14; listing or closing tabs by name across windows not built (NAV §8) |
| AIOS-17-3f | Browsing | Manual-pending | sites, catalogue, `webplace`, `webresults`, the Bridge (never paired); live §6.3 #14–#19 |
| AIOS-17-3g | The editor and its coding agents | Manual-pending | `editor`, `agents`, `termagents`, `agentjobs`, `agentpipes`; on the branch the agents' VS Code extensions are described and their settings read (NAV); live jobs need Ahmad's word (§6.3 #24) |
| AIOS-17-3h | Editor extensions and their properties (list, describe, settings, commands; change a setting at tier 2) | Done on `feat/aios-general-os` (not in main); live Manual-pending | NAV `editorext` (merge `5bf643f`, design §6): 9 capabilities; VS Code's default profile only; agent and security settings refused by voice (`7df8322`); `tests/test_editorext.py`; live: RC1 checklist 3.4–3.6 |
| AIOS-17-3i | Any setting of the operating system (read at tier 0, change at tier 2 from an allow-list, with undo) | Done on `feat/aios-general-os` (not in main); live Manual-pending | NAV `ossettings`: read, set and undo over a 22-setting allow-list through `xfconf-query`/`gsettings`; security, network, power-off, user and package settings refused, presentation mode read only (`7df8322`); `tests/test_ossettings.py`; live: RC1 checklist 3.1–3.3 |
| AIOS-17-4 | Clean code and folders | Open | REFACTOR (design §8) not started; Ahmad's RC1 plan asks for it on a separate branch, read by the integrator as superseding ADR-0003 for that branch only (integrator decision 9, for Ahmad to confirm; §4.11) |
| AIOS-17-5a | Studio: import any project; component, dependency, class and sequence diagrams | Done on `feat/aios-general-os` (not in main); live Manual-pending | STUDIO `analyze`, `sequences`, `diagrams` (merge `d54bebb`, design §4); an analysed repository can run nothing (`484db2d`, `tests/test_hostile_repos.py`); live: RC1 checklist 7.3 |
| AIOS-17-5b | Studio: one design per version of the code, diffs between versions (version control) | Done on `feat/aios-general-os` (not in main) | STUDIO `history`, `store` (`aios.design/1` snapshots), `diff` (`aios.design-diff/1`); `tests/test_studio_history.py` |
| AIOS-17-5c | The design extrapolated into a product lifecycle | Done on `feat/aios-general-os` (not in main) | THEATER `lifecycle` (20 quarters, three tracks; labelled a projection); `tests/test_theater_lifecycle.py` |
| AIOS-17-6a | Theater: about one hour of a coding, general or staff agent working at a desk, chair and screen | Done on `feat/aios-general-os` (not in main); live Manual-pending | THEATER `episode`, the player (merge `11a157f`, design §5); a Studio version plays with its own files (`0139db7`, `tests/test_studio_theater.py`); watching it: RC1 checklist 7.4 |
| AIOS-17-6b | Inside a fictional company's best-case workstation, over a five-year software, hardware and operations lifecycle | Done on `feat/aios-general-os` (not in main) | THEATER `company`, `lifecycle`; invented names only (THEATER D9) |
| AIOS-17-6c | Each episode kept as a memory to replay | Done on `feat/aios-general-os` (not in main) | THEATER `store` (`state/theater/memories/`), its index under a file lock (`cea2fba`); `tests/test_theater_store.py` |
| AIOS-17-D3 | The console is local and read-only: 127.0.0.1, a per-run token, Host check, GET only, CSP; it never acts | Done on `feat/aios-general-os` (not in main) | design §3; `tests/test_console_server.py`; at most 32 connections and the token out of argv (`cea2fba`); the Theater's `generate` route writes only its own memory files |
| AIOS-17-D6a | An editor setting changes at tier 2: preview of key and value, refused on JSON with comments, backup, read-back verify | Done on `feat/aios-general-os` (not in main) | design §6; `editorext`, `nav/jsonsettings.py`; a write that may have happened is said so and left open for undo (`7df8322`) |
| AIOS-17-D6b | An OS setting changes at tier 2 from an allow-list, preview of old and new, read-back verify, undo record | Done on `feat/aios-general-os` (not in main) | design §6; `ossettings`, `nav/desktopconf.py`, `nav/journal.py` |
| AIOS-17-D2a | Each new capability states its effect kinds (`EffectKind`), so EFFECTS can declare them at integration | Done on `feat/aios-general-os` (not in main) | the 14 new capabilities declared at the EFFECTS merge (`fb898c3`, integrator decision 3); the review found a few declarations off authz's own definitions (§8.1 RV-3) |
| AIOS-17-D2b | Nothing new sends anything off the machine; a model call, if any, goes through `cloudsend` and its I-1 disclosure | Done on `feat/aios-general-os` (not in main) | no new capability declares `network` or `cloud_send`; `tests/test_aios_isolation.py` (`c16b93f`); every git call of the Studio and the Theater with `protocol.allow=never` and no lazy fetch (`484db2d`) |

### 4.11 Contradictions between documents

Collected from every source of §4 and deduplicated. The newer record wins unless Ahmad decides otherwise.

**Status records behind git**
- [STATUS.md](STATUS.md) (header 2026-11-09, folds to 2026-11-11) calls Layla, p8-benchmark, p8-supervision, p11,
  deepseek-routes, the S1/S2 branches and F14 "not merged" or "pending review"; all are in `main` (#23–#26, #44). It
  says "do not enter M8.2" (M8.2–M8.5 are merged), that form effect verification "remains open" (3d9554f, #23, fixed
  it), and says nothing of GIOS, the gate or Phase C.
- All 13 `status.d/` files of `main` still show "merge (needs Ahmad) [ ]" though #50–#62 are merged, and none of the
  38 `log.d/` files of `main` is collected into DECISIONS/TESTLOG (no collect markers; their newest entries are
  2026-11-11). The integration branch adds 8 status files and 16 log files of its own (21 and 54 in all), also not
  collected.
- The GIOS write-ups disagree across branches: main's [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) lists I-9's scope as
  "Still open", while the branch's [I9_PLANNED_STEPS](gios/phase-c/I9_PLANNED_STEPS.md) records Ahmad's decision of
  2026-11-16; main's C1 §5.3 lists I-3, I-4, I-5, I-9 as open, fixed on the branch. The NAV decisions file gives
  `list_os_settings` and `read_os_setting` the effect `spawn`, the code declares none (integrator decision 3; review
  L9).
- [CLAUDE.md](../CLAUDE.md) says Phase 6 is local and Phase 7 in progress; [README](../README.md)'s status paragraph
  is dated 2026-11-08; [SYSTEM_DESIGN_HANDOFF](SYSTEM_DESIGN_HANDOFF.md) §1 is from 2026-11-02.
- [PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md) says "in PR #24" or "PR below" without numbers;
  [PHASE8_REQUIREMENTS](PHASE8_REQUIREMENTS.md), [PHASE8_ROADMAP](PHASE8_ROADMAP.md) and
  [AIOS_FUTURE_ROADMAP](AIOS_FUTURE_ROADMAP.md) say Phase 8 is "not authorized"; Ahmad's "approved for all"
  (2026-11-08) superseded that.
- [PHASE7_ACCEPTANCE_MATRIX](PHASE7_ACCEPTANCE_MATRIX.md) and [PHASE8_M8_1_PROGRESS](PHASE8_M8_1_PROGRESS.md) call
  REQ-P7-002/003 partial (fixed by 3d9554f and b90df9b, #23); PHASE8_M8_1_PROGRESS contradicts itself on the six review
  fixes; [NEXT_DEVELOPMENT_BASELINE](NEXT_DEVELOPMENT_BASELINE.md) §5.7 ("Phase 8 tasks have no code") is superseded
  except tasks 4 and 11.
- [TRACEABILITY](TRACEABILITY.md), [KNOWN_LIMITS](KNOWN_LIMITS.md) and [ACCEPTANCE_REPORT](ACCEPTANCE_REPORT.md)
  describe `663e4fa` ("nothing merged", 1216 tests; now 2780 in main, 3126 on the integration branch). TRACEABILITY maps the AIOS_DETAILED ids, not SPEC: no
  document mapped SPEC row by row before §4.1. [TEST_MATRIX](TEST_MATRIX.md) gaps 1–4 were fixed by S2/S3.
  [COMPLETION-AUDIT](COMPLETION-AUDIT.md) ("M7 not started", "no project edits", "Ruff absent") is outdated.
- GIOS headers: `phase-a/README` and `phase-b/README` say "not merged" (#43, #45); phase-b ROADMAP G1.2 "in progress"
  and G1.3 "not started" (merged in #45, #48); MIGRATION_STRATEGY §4 lists unit 2 as a branch (#48).
- [SECURITY_BOUNDARY_MAP](gios/phase-a/SECURITY_BOUNDARY_MAP.md) §5 has S3 pending, force quit at tier 2 and gpg via
  `%G?` open (all landed in #44); [architecture/security](architecture/security.md) lists closed gaps (approvals not
  bound, `latest.png` kept, redaction by key name, "2 capabilities" at tiers 2–3).
  [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) open item 1 was fixed the same evening (3d9554f);
  [PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md) totals are as generated (regenerating it would undo hand edits).
- [HARDWARE_ACCEPTANCE_CHECKLIST](HARDWARE_ACCEPTANCE_CHECKLIST.md) says HW-5.x are blocked until `feat/p8-contract`
  merges and that PHASE8_M8_1_ACCEPTANCE lives only there (both in `main`, #23); it omits MANUAL-ACCEPTANCE, the
  AUTONOMY manual checks and I-1 §10. Its HW-2.3 check ("Pause turns the microphone off") predates Layla: a hands-free
  pause now keeps listening for "Layla, resume".

**Documents against code or decisions**
- Capability counts: 145 ([CAPABILITIES](CAPABILITIES.md), Phase A, C0) against 146 (C1) is explained by
  `installcap.browser_capabilities()` adding `install_extension` (§3.1); on the branch the same pair is 159 and 160.
  PHASE8_ROADMAP's "all 136" is outdated. "60 self_reported" (registry) and "69 not effect-verified" (C1 inventory)
  are different measures.
- The add-on install is tier 2 in [SPEC](SPEC.md) §9 and in the inbox spec, tier 3 in the code (7924f7b, 8636a23, #26);
  keeping or reverting is Ahmad's open decision (PR #41 holds the revert). Force quit became tier 3 in #44 with no
  recorded word from Ahmad (inferred).
- SPEC §4.1 puts push-to-talk first and the wake phrase only after false and missed activations are measured on this
  machine; in practice hands-free is the default since 2026-10-31 and simple commands need no name since #58, measured
  on synthetic speech only. SPEC was never amended for this, nor for the three changes proposed on 2026-10-28 (the X11
  prompt click, the small Vosk model for commands, `file://` fixtures) or the daily-profile extension exception.
  DECISIONS still opens with "the stack is not locked" beside its "M1 stack approved" entry.
- README says "explain the project architecture" stays on this computer, but `runtime.local_model` is the whole
  cloud-first chain (I-2); C1's Stage 5 README fix is not done. PHASE7_FINAL_REPORT says nothing persisted holds a
  secret, but agent answers are stored raw.
- REQ-P8-006.8 makes a title-only page match UNCERTAIN; the S2 report (decision 4) keeps it a "likely success",
  Ahmad's call. REQ-P8-002.2 (actor-only phrases become capabilities) is neither met nor withdrawn; C1 re-plans them
  as owner actions. The roadmap moved the spoken stop into M8.3, which merged without it.
- D2 (a tier-3 approval names operation and target) against C1 Q3 (approval sentences unchanged): the benchmark found
  "Say approve submit to Play the first video." for an installer link. ADR-0006 ("no code until accepted") against
  C1.1 having created `authz.py` on the branch: read here as covered by the C1 approval for that slice (inferred).
- `ptt.py`'s budget is 1,945 in ADR-0002 and PS2_WORKFLOW and 1,943 in C0 D-9 and main's `tests/test_size_budget.py`
  (lowered as the file shrank); on the branch the test says 1,882 (I-5) while PS2_WORKFLOW still says 1945.
  `__init__.py` says version 1.0.0, `pyproject.toml` 0.1.0.
- The I-1 live checks exist in two versions: 3 in [I1_CLOUD_DISCLOSURE](gios/phase-c/I1_CLOUD_DISCLOSURE.md) §10, 4 in
  PR #63 (not merged). Whether Ahmad confirmed I-1's folder-list parentheses, the theme phrase and N5 is not recorded;
  the N5 fix is in PR #64 (not merged).

**The 2026-11-17 program against standing rules**
- [ADR-0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md) keeps one flat package (a sub-package only
  with no import back-edge and Ahmad's approval); the design's §2 puts new code in sub-packages and §8 REFACTOR moves
  every module. REFACTOR therefore needs Ahmad's approval; the new sub-packages (`console`, `nav`, `studio`,
  `theater`) are read here as within the brief he gave (inferred). The integrator reads Ahmad's RC1 plan (Phase 6:
  the package refactor "on a separate branch") as superseding ADR-0003 for that branch only, with a new ADR to go
  with it (integrator decision 9, for Ahmad to confirm).
- The design's §0 asks for one piece, "not a string of small PRs", and §2 forbids PRs tonight; C1 §6 and §9 require
  one reviewed PR per C1 step and per fix, merged on Ahmad's word. The integration took one branch with one merge
  commit per workstream (Ahmad: "don't keep push it on subcommits"; integrator decision 1) and four independent
  reviews; whether that meets C1 §6 is Ahmad's to accept.
- AGENTS.md says never roll into the next milestone; the autonomous programs of 2026-11-08 and 2026-11-17 are
  exceptions for their own scope only; the hard limits stand.

**Inbox**
- The inbox README says the run waits for "start"; its harness (`OS-req-Claudi/run/STATUS.md`) says "in progress,
  started 2026-10-28"; aios PR #2 merged before its gate passed. The spec's L-2 tree differs from its §13 tree.
- Inbox against Voice OS: local-first against cloud-first; tier 2 "runs unless you say stop within 3 s" against
  "approve"; Stop within 200 ms against AGENTS.md's 500 ms (280–300 ms measured on fakes); up and down migrations
  against ADR-0009's one-way migrations. AIOS_FUTURE_ROADMAP did not read phases 16–25, so any overlap with
  Phases 9–12 is inferred.

**Missing deliverables and names**
- Promised but absent: `PHASE8_IMPLEMENTATION_PLAN`, `_TEST_STRATEGY`, `_ACCEPTANCE_CRITERIA`, `_RISK_REGISTER`;
  `SECURITY_REMEDIATION_REPORT.md` (cited by NEXT_DEVELOPMENT_BASELINE §3b); `AIOS_NEXT_RELEASE_REPORT.md`;
  `AIOS_20H_FINAL_REPORT.md`. The security sweep's plan files live only in the untracked `state/backups/`.
- The briefs call the assistant AIOS, Atlas or Ryan; she has been Layla since #24.

**Could not be verified here**
- Whether the live checks Ahmad confirmed on 2026-10-31 (MIC-01–05) still hold after Layla and the direct commands;
  whether any hardware sitting was run (none is recorded); whether a local model is installed; the text of the M0
  plan (only the gate decision survives); whether Ahmad approved the inbox setup (only in uncommitted files outside
  the repository); the status of `clipboard-text-only-restore` and `stale-hardcoded-pids`.

## 5. Decisions in force

Decisions are recorded in two places. [DECISIONS.md](DECISIONS.md) is append-only and runs from 2026-10-28 to 2026-11-11 (about 200 entries). Since 2026-11-11 each batch adds its own file, `log.d/<date>-<batch>.decisions.md`. The integrator alone appends these to DECISIONS.md with `scripts/gate.py --integrator --collect`. When this section was written, none of the 19 batches' log.d files (2026-11-11 to 2026-11-16) had been collected, nor have the eight batch records of the 2026-11-17 program on `feat/aios-general-os` been since. Ahmad's answers are final where the source says so: [gios/rfcs/DECISIONS_NEEDED.md](gios/rfcs/DECISIONS_NEEDED.md), [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) and [I-1 §9 and §11](gios/phase-c/I1_CLOUD_DISCLOSURE.md). On the branch (not in main), one more answer of his is recorded: I-9's scope (2026-11-16, [I9_PLANNED_STEPS](gios/phase-c/I9_PLANNED_STEPS.md)); the program's own decisions are "decided overnight, for Ahmad to confirm", so they are not listed below as in force (§2.1, §8.10).

The tables below list 119 rules that still limit future work, one line each. Section 5.8 keeps 20 earlier decisions that were replaced, for 139 rows in all. For the reasons, alternatives and evidence behind a rule, open its source. To find more, search DECISIONS.md headings (`grep -n '^## ' docs/DECISIONS.md`) and the `log.d/*.decisions.md` files. Contradictions between decisions are in §4.11; Ahmad's open questions are gathered once, in §8.10.

### 5.1 Process and gates

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-10-28 | SPEC.md is the *what* and AGENTS.md the *how*. Work goes one milestone at a time, and every gate stops for Ahmad's "approved". | [DECISIONS 2026-10-28 "Adopt the kit as the governing spec"](DECISIONS.md), [AGENTS.md §1, §3](../AGENTS.md) |
| 2026-10-28 | Stop and ask before: a package install or model download; a new service, autostart entry, cron job or systemd unit; any change outside the repo; sudo; a new external API; a browser, desktop, system or security setting. | [AGENTS.md §3](../AGENTS.md) |
| 2026-10-28 | Hard prohibitions: no unrestricted shell for the runtime model; no root; no disk operations or system-wide package changes; never stop or reuse a running service; never bypass a browser or OS prompt or a CAPTCHA; no covert recording; no made-up personal facts. | [AGENTS.md §6](../AGENTS.md) |
| 2026-10-28 | Never write "works", "done" or "passes" without the command and its real output in the testlog. Microphone, real-browser and human-click tests stay MANUAL-PENDING until Ahmad confirms them. | [AGENTS.md §5](../AGENTS.md) |
| 2026-11-06 | Merging into `main`, pushing and deleting worktrees each need Ahmad's explicit word. | [CLAUDE.md](../CLAUDE.md) |
| 2026-11-06 | Do not start the AIOS build specification or the deferred phases 16–25 (`OS-req-Claudi/inbox`) unless Ahmad says to. | [CLAUDE.md](../CLAUDE.md) |
| 2026-11-03 | Published history is never rewritten. A landing that was not approved is fixed on branches, not reverted. | [DECISIONS 2026-11-03 "The integration was landed on main and pushed by another agent"](DECISIONS.md) |
| 2026-11-08 | Phases 8–12 run on their own as reviewed slices, merged one by one. The hard limits still hold (installs, downloads, sudo, services, live desktop or microphone, paid or new APIs, deleting user files, branches or worktrees, force-push); anything that needs one is listed for Ahmad. | [DECISIONS 2026-11-08 "GitHub main repaired (PR #15); Phase 8 approved"](DECISIONS.md), [PROGRAM_PHASES_8_12.md](PROGRAM_PHASES_8_12.md) |
| 2026-11-11 | Each batch writes its own log.d and status.d entries. Only the integrator edits STATUS, DECISIONS and TESTLOG. A log.d file on main is never edited; a correction is a new file. | [log.d/2026-11-11-ps2-dev-gate.decisions.md](log.d/2026-11-11-ps2-dev-gate.decisions.md), [process/PS2_WORKFLOW.md §6](process/PS2_WORKFLOW.md) |
| 2026-11-11 | Every agent runs `scripts/gate.py --targeted` before each commit and commits only on exit 0. The gate has no option that loosens a check: fix the change, not the gate. | [DECISIONS 2026-11-11 "ps2-dev-gate: a control-invariant layer"](DECISIONS.md), [PS2_WORKFLOW §3](process/PS2_WORKFLOW.md) |
| 2026-11-11 | The gate checks: append-only logs, size budgets, test categories, no key-shaped secret anywhere in the branch history, the Co-Authored-By trailer on every commit that is not a merge, MIC-06..12 never marked settled, a clean revert to the base. The `logs` check fails by default. | [PS2_WORKFLOW §2](process/PS2_WORKFLOW.md), [log.d/2026-11-11-ps2-dev-gate](log.d/2026-11-11-ps2-dev-gate.decisions.md) |
| 2026-11-11 | Main is brought into a branch by merge, not rebase, because the history has been reviewed. | [log.d/2026-11-11-ps2-dev-gate](log.d/2026-11-11-ps2-dev-gate.decisions.md) |
| 2026-11-14 | Merge rule T∧R∧C∧S: the tests pass, an independent review approves, the exact tested commit is merged (`--match-head-commit`), and no safety finding is left open. | [log.d/2026-11-14-c0-baseline](log.d/2026-11-14-c0-baseline.decisions.md) |
| 2026-11-14 | A flaky test is fixed with deterministic synchronisation, never with longer sleeps or by disabling it. | [log.d/2026-11-14-latecancel-sync](log.d/2026-11-14-latecancel-sync.decisions.md) |
| 2026-11-14 | Tests are hermetic. Each pytest run gets one temporary folder, removed at the end (`tests/conftest.py`). Tests never write the checkout's `state/`. | [log.d/2026-11-14-test-temp-cleanup](log.d/2026-11-14-test-temp-cleanup.decisions.md), [log.d/2026-11-14-test-fileops-isolation](log.d/2026-11-14-test-fileops-isolation.decisions.md) |
| 2026-11-13 | A known gap is pinned by expected-failure tests that assert the documented behaviour; the fix removes the markers. The I-1 tests use `xfail(strict=True, raises=Gap)`. | [log.d/2026-11-13-f1-readonly](log.d/2026-11-13-f1-readonly.decisions.md), [log.d/2026-11-16-i1-cloud-disclosure](log.d/2026-11-16-i1-cloud-disclosure.decisions.md) |
| 2026-11-16 | A change to authorisation that the person sees: write down the old behaviour, the new behaviour and the regression tests before any code. Then a failing test, an independent review and Ahmad's word before merge. Live checks stay pending until he runs them. | [C1 §9 "The fixes (Q6)"](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-17 | The 2026-11-17 program: work only in your own worktree; no push, merge or PR; no installs and no new APIs. pytest and mypy run under `flock state/pytest.lock` (never wrap gate.py in it). Tests run on fakes only. | [aios/GENERAL_OS_DESIGN.md §2](aios/GENERAL_OS_DESIGN.md) |

### 5.2 Safety, policy and approvals

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-10-28 | Code computes the tier from the capability and its arguments, never from model output or from page or document text. | [AGENTS.md §4](../AGENTS.md), [DECISIONS 2026-10-28 "M2 runtime approved and built"](DECISIONS.md) |
| 2026-10-28 | Tier 0–1 runs with a visible plan. Tier 2 waits for "approve", tier 3 for "approve submit" (today 15 s for a runtime step, 30 s for the actor's own questions: `runtime._APPROVAL_SECONDS`, `ptt.CONFIRM_SECONDS`). Tier 4 and unknown names are refused. "yes" is never an approval. | [DECISIONS 2026-10-28 "M2 runtime approved and built"](DECISIONS.md), [SPEC.md §9](SPEC.md), [ADR-0006](gios/phase-b/adr/0006-one-authorisation-decision.md) |
| 2026-10-31 | One approval broker. A grant is used once and bound to the request id, capability, argument digest and tier. A new request replaces the old one, Stop cancels all, and a near miss ("approved submit") never grants. | [DECISIONS 2026-10-31 "Autonomous session (Claude): decisions"](DECISIONS.md) |
| 2026-10-31 | "reject" cancels a tier-3 wait. A plain "approve" to a tier-3 step gets the answer "Say approve submit." | [DECISIONS 2026-10-31 "Reject cancels an approve-submit wait"](DECISIONS.md), [DECISIONS 2026-11-03 "Cross-slice reconciliation of approvals, tiers and private files"](DECISIONS.md) |
| 2026-11-14 | Ahmad's seven principles: P1 one policy contract; P2 one registry; P3 explicit contracts; P4 no success without postcondition evidence; P5 one audit interface; P6 reversible operations and idempotent retries; P7 unknown actions are denied. Also: destructive actions need approval specific to the action, and the lifecycle vocabulary stays. | [gios/rfcs/DECISIONS_NEEDED.md "The direction applied"](gios/rfcs/DECISIONS_NEEDED.md) |
| 2026-11-14 | Read-only mode makes no lasting change to protected state, and a dry run makes no external change. Both may read. Unknown actions fail closed. This is enforced in one place: `policy.persists`/`keeps`, and stores built with `persist=False`. | [log.d/2026-11-14-readonly-strict](log.d/2026-11-14-readonly-strict.decisions.md) |
| 2026-11-14 | The audit sinks (`audit.jsonl`, `approvals.jsonl`, `approvals.old.jsonl`) are the one place restricted modes still write. | [log.d/2026-11-14-readonly-strict](log.d/2026-11-14-readonly-strict.decisions.md) |
| 2026-11-14 | Restricted modes may still write these, by Ahmad's choice: the single-instance lock, autostart and launcher entries, settings changed by window clicks, the Bridge pairing token, Firefox debug logs, `panel.log` and `show-details.request`. | [log.d/2026-11-14-readonly-exceptions](log.d/2026-11-14-readonly-exceptions.decisions.md) |
| 2026-11-13 | Actor questions are classed in `policy.ACTOR_QUESTIONS`. A question that is EFFECT or not listed is never asked in read-only or dry-run mode, and `Capability.stores` is blocked in read-only (on the branch the `memory` effect replaces `stores`, C1.1). This is F1, made final as RFC-01 Q3 with F1's sentences. | [log.d/2026-11-13-f1-readonly](log.d/2026-11-13-f1-readonly.decisions.md), [log.d/2026-11-14-rfc-answers-final](log.d/2026-11-14-rfc-answers-final.decisions.md) |
| 2026-11-14 | D2, final: a tier-3 approval names the operation and its target. Whether the spoken words must name it too is still open. | [DECISIONS_NEEDED D2](gios/rfcs/DECISIONS_NEEDED.md) |
| 2026-10-31 | A click whose label holds a consequential word (send, buy, pay, delete, install, publish …) is tier 3. A click never presses more than was said. | [DECISIONS 2026-10-31 "Clicking a control by its words"](DECISIONS.md), [DECISIONS 2026-10-31 (morning) "A click never presses more than was said"](DECISIONS.md) |
| 2026-11-10 | Page words may raise a click's tier, never pick a lower-tier control. The words shown in the control's box and its form path are checked again at the click. | [DECISIONS 2026-11-10 "A click is judged by the control found"](DECISIONS.md) |
| 2026-11-03 | The phrase sets a pointer click's tier; the label under the pointer can only refuse it, never raise it. A click on a search result is tier-1 navigation, so page text never sets a tier. | [DECISIONS 2026-11-03 "Cross-slice reconciliation of approvals, tiers and private files"](DECISIONS.md) |
| 2026-11-11 | Deleting stored data is tier 3. "forget my tasks" is bound to the sorted task ids. Undoing a change that made a file is a delete, so tier 3. | [DECISIONS 2026-11-11 "sec-s2-approvals-and-audit"](DECISIONS.md), [DECISIONS 2026-11-11 "sec-s2-file-effects"](DECISIONS.md) |
| 2026-11-11 | Force quit (SIGKILL) is tier 3, and its preview names the terminal work that ends. Quit and restart stay tier 2. SIGKILL never targets PID 1, another user's process, root or a process that is not the app's. | [DECISIONS 2026-11-11 "sec-s3-process-and-git-hardening"](DECISIONS.md), [DECISIONS 2026-11-03 "…approvals, tiers and private files"](DECISIONS.md) |
| 2026-11-11 | Installing an add-on or a VS Code extension is tier 3. Firefox add-ons go only into a throwaway `state/firefox-*` profile, and only after a prompt that names that exact add-on. Never force-install and never edit profile files. | [DECISIONS 2026-11-11 "sec-s2-addon-install-hardening"](DECISIONS.md) (both entries), [DECISIONS 2026-10-28 "M3 extension install approved and built"](DECISIONS.md) |
| 2026-11-01 | Sending to a coding agent or a chat page is tier 3. Enter is pressed only after the field or box is proved to hold exactly the dictated words. | [DECISIONS 2026-11-01 "Research sites, desktop folders, coding agents in VS Code"](DECISIONS.md), [DECISIONS 2026-11-10 "Field proof before Enter"](DECISIONS.md) |
| 2026-11-10 | A send or submit approval is bound to a keyed digest of the words, made fresh each run. If the preview changes, the grant is void. | [DECISIONS 2026-11-10 "Field proof before Enter … send approvals bound to the words"](DECISIONS.md) (and its rework) |
| 2026-11-08 | The prepared ActionSpec is saved before asking, and only its digest (with the preview hash and target fingerprint) is granted. Targets are looked at again just before the run; a changed target is refused. | [DECISIONS 2026-11-08 "M8.1 part 2: one contract and prepared target identity"](DECISIONS.md) |
| 2026-11-10 | A screen snapshot may be reused for up to 3 s at tier 0 and 1.5 s at tier 1, never at tier 2 or 3. A stale view refuses the step. | [DECISIONS 2026-11-10 "M8.2 observed effects and checkpoints"](DECISIONS.md) |
| 2026-11-01 | Autopilot: tier 0–1 steps run without approving the plan (`autonomy auto`); tier 2 pauses; tier 3 needs "approve submit"; tier 4 never runs. Developer commands go only through the argv allowlist; no shell driven by a model. | [DECISIONS 2026-11-01 "Autonomy: autopilot loop, free cloud planning, allowlisted commands"](DECISIONS.md) |
| 2026-11-01 | Success comes from the capability's verify, never from the model; the model's check can only refute. Only an idempotent tier 0–1 step is retried. An UNKNOWN outcome is never repeated. | [DECISIONS 2026-11-01 "Agent engine: plan-and-execute"](DECISIONS.md), [DECISIONS 2026-11-11 "p8-supervision"](DECISIONS.md) |
| 2026-11-10 | A schedule never keeps a command that clicks, presses keys or picks on screen. Its run is bound to the capability and tier that were approved, tier ≥ 2 asks again when it fires, and a missed run is reported, never run late. | [DECISIONS 2026-11-10 "A schedule's run is bound to the capability and tier"](DECISIONS.md), [DECISIONS 2026-11-08 "Phase 12, first slice"](DECISIONS.md) |
| 2026-11-06 | Claude Code and Codex jobs are read-only and start at tier 3 with a minimal environment. They never get a folder that holds Voice OS's state, and Stop ends them. | [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md), [DECISIONS 2026-11-11 "sec-s2-agent-jobs-lifecycle"](DECISIONS.md) |
| 2026-11-10 | Secrets: one text predicate (`files.SECRET_SHAPE`) and one name test (`secret_name`). Every cloud prompt and every audit value is scrubbed. Keys come only from the environment or `~/.config/voice-os/.env` (mode 600). | [DECISIONS 2026-11-10 "One secret-text and one secret-name predicate"](DECISIONS.md), [DECISIONS 2026-11-11 "sec-s2-approvals-and-audit"](DECISIONS.md), [AGENTS.md §4](../AGENTS.md) |
| 2026-11-14 | C0.x ratchets: exact allowlists, keyed by module and function, that may only shrink. Today: 1 caller of `gate`, 26 broker changes, 48 mode reads, 28 acting capabilities without an effect check, and the others in the source. | [log.d/2026-11-14-c0-ratchets](log.d/2026-11-14-c0-ratchets.decisions.md) |

### 5.3 Speech, hands-free, wake word and Layla

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-10-28 | The small Vosk model (`vosk-model-small-en-us-0.15`) with a command grammar recognises commands. It also takes dictation (kept 2026-10-31). | [DECISIONS 2026-10-28 "M1 stack approved and built"](DECISIONS.md), [DECISIONS 2026-10-31 "Keep the small model for dictation"](DECISIONS.md) |
| 2026-10-28 | The microphone is on only while held or while listening is on, and the indicator is always visible. The muted C920 stays muted; the first capture device that is not silent is used. | [DECISIONS 2026-10-28 "Skip a silent microphone"](DECISIONS.md), [AGENTS.md §6](../AGENTS.md) |
| 2026-10-28 | Control words go through a fixed grammar with no LLM and no network. LLM output must be JSON that passes the registry schema. | [AGENTS.md §4](../AGENTS.md) |
| 2026-10-30 | Stopping is always safe: "stop" or "cancel" followed by unknown words still stops. `Actor.halt()` is the one reset for speech, the Stop button and Escape. | [DECISIONS 2026-10-30 "The spoken name AIOS"](DECISIONS.md), [DECISIONS 2026-10-30 "One stop for speech and the Stop button"](DECISIONS.md) |
| 2026-11-10 | The assistant is Layla. "hey/hi/hello/ok Layla" wakes her; a bare "Layla" wakes her only before a command, goal, question, stop or answer. The older wakes still work for ordinary commands. | [DECISIONS 2026-11-10 "The assistant is Layla"](DECISIONS.md) (and its review rework) |
| 2026-11-10 | Layla speaks with Piper Amy (`en_US-amy-medium`), falling back to espeak `en-us+f3`. Package names, paths and audit records keep the name "Voice OS". | [DECISIONS 2026-11-10 "The assistant is Layla"](DECISIONS.md) |
| 2026-11-10 | When paused, hands-free listens only for "Layla, resume" and stop words, and keeps nothing it hears. "hands free off" or a click on the orb closes the microphone. | [DECISIONS 2026-11-10 "Layla review rework"](DECISIONS.md) |
| 2026-11-11 | In hands-free, tier 3 needs "Layla" said with "approve submit", or the button. The AIOS and computer wakes do not count. Her own spoken hint never grants (2.5 s echo guard). | [DECISIONS 2026-11-11 "sec-s2-approvals-and-audit"](DECISIONS.md) (with its rework and round 2) |
| 2026-11-14 | "Safe direct", Ahmad's choice. Outside a conversation, with nothing waiting, speech without her name acts only if it is a whole fixed phrase of tier 0–1. Never without her name: a click, writing, a recipe, a tier bound at run time, or anything that deletes, cancels, overwrites or sends. | [log.d/2026-11-14-direct-commands](log.d/2026-11-14-direct-commands.decisions.md) |
| 2026-11-14 | While an approval waits, only its answers, stop words and speech with her name act, inside a conversation and during dictation too. | [log.d/2026-11-14-direct-commands](log.d/2026-11-14-direct-commands.decisions.md) |
| 2026-11-01 | Conversation mode: after a named command, commands act without the name until 30 s of quiet. The 8 s follow-up window restarts after her reply; free words do not extend it. | [DECISIONS 2026-11-01 "Conversation mode instead of hold-to-talk"](DECISIONS.md), [DECISIONS 2026-10-31 "Hands-free follow-ups start after the reply"](DECISIONS.md) |
| 2026-10-30 | Dictation goes only into fields proved by a marker read-back, and dictation never presses Enter. Terminals are refused, except Xfce Terminal with claude or codex at its prompt. | [DECISIONS 2026-10-30 "Dictation into the window under Voice OS, proven by keys"](DECISIONS.md), [DECISIONS 2026-11-03 "Approved (approve everything)"](DECISIONS.md) |
| 2026-11-11 | Supervision words never grant. During dictation, supervision phrases are typed as text. | [DECISIONS 2026-11-11 "p8-supervision"](DECISIONS.md) (and its review rework) |
| 2026-10-30 | Microphone acceptance comes only from Ahmad's own answers. Synthetic speech or typed live runs never count as voice acceptance. | [DECISIONS 2026-10-30 "Microphone acceptance is recorded from your answers only"](DECISIONS.md), [DECISIONS 2026-11-01 "Phase 2"](DECISIONS.md) |

### 5.4 Browser, Bridge add-on, forms

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-10-28 | Never bind ports 3001, 8001 or 5432, and never restart Docker or containerd. ClassroomOS is only read. | [DECISIONS 2026-10-28 "Do not touch ClassroomOS or the daily Firefox profile"](DECISIONS.md) |
| 2026-10-30 | "open firefox" starts the daily profile, with no argument taken from speech. Add-on installs use the throwaway profile only. | [DECISIONS 2026-10-30 "open firefox starts Firefox when it is closed"](DECISIONS.md) |
| 2026-10-28 | Sites come from a fixed allowlist, with addresses chosen in code. Research sites are fixed pages; a site search is a DuckDuckGo `site:` search opened in Firefox. | [DECISIONS 2026-10-28 "One-step open for five pages"](DECISIONS.md), [DECISIONS 2026-11-01 "Research sites, desktop folders"](DECISIONS.md) |
| 2026-11-01 | Robot checks are never answered, worked around or summarized. Web results are read from the page Firefox shows; Voice OS sends no requests of its own. | [DECISIONS 2026-11-01 "Web results are read from the page Firefox shows"](DECISIONS.md) |
| 2026-10-31 | The Firefox Bridge is an opt-in loopback long poll with a pairing token. Installing and pairing it are Ahmad's steps. | [DECISIONS 2026-10-31 "Autonomous session (Claude): decisions"](DECISIONS.md) |
| 2026-11-06 | The Bridge add-on never clicks or types and asks for no new permissions. Voice OS does every click; link destinations are only hints. | [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md) |
| 2026-11-11 | The Bridge reports only visible, uncovered controls, clipped to the view. It never sends form-field contents or anything from private windows. A report must match the window's title and its Firefox window. | [DECISIONS 2026-11-11 "sec-s2-bridge-addon-snapshot"](DECISIONS.md), [DECISIONS 2026-11-10 "A click is judged by the control found"](DECISIONS.md) |
| 2026-11-06 | A web pick is judged by several signals: address, title, tab and content. A matching title at another address is UNCERTAIN. | [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md) |
| 2026-11-11 | Return is pressed only when the address bar reads back exactly the address. "open <name>" opens only the site's own host, checked by its address. | [DECISIONS 2026-11-11 "sec-s2-browser-navigation-proof"](DECISIONS.md) (and its rework) |
| 2026-11-10 | A send on a chat site needs the https address the Bridge reports (chatgpt.com, claude.ai, grok.com …), not the page title. | [DECISIONS 2026-11-10 "Field proof before Enter"](DECISIONS.md) |
| 2026-11-08 | A result that leads to an installer or archive is tier 3 through the Bridge. Without the Bridge, such an ending in the OCR'd address is refused. | [DECISIONS 2026-11-08 "an installer result's tier 3 needs the Bridge"](DECISIONS.md), [DECISIONS 2026-11-11 "sec-s2-browser-navigation-proof"](DECISIONS.md) |
| 2026-10-30 | Web forms use only fields proved by the marker, and every value is read back. Password and unknown fields stay blank. Submit is tier 3 and counts as done only when the title changes. | [DECISIONS 2026-10-30 "Web forms through the proven field, submit by approval"](DECISIONS.md), [DECISIONS 2026-10-28 "M5 forms approved and built"](DECISIONS.md) |
| 2026-11-08 | Steps only the actor can take (fill or submit a form, fix the tests) are refused in autonomous plans until they are registered capabilities. | [DECISIONS 2026-11-08 "M8.1 part 2: one contract"](DECISIONS.md), [STATUS.md "Known limits"](STATUS.md) |
| 2026-11-01 | Desktop folders open by name. Launchers, binaries and downloaded files never open by voice. | [DECISIONS 2026-11-01 "Research sites, desktop folders"](DECISIONS.md), [DECISIONS 2026-10-31 22:41 "Questions about your own files"](DECISIONS.md) |

### 5.5 Cloud models, routing and disclosure (I-1)

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-11-01 | At Ahmad's request, a cloud model through OpenRouter is the brain, with the local model as fallback. The key is kept only in `~/.config/voice-os/.env`. | [DECISIONS 2026-11-01 "A cloud model through OpenRouter as the brain"](DECISIONS.md) |
| 2026-11-01 | Providers are listed in `config/agent.txt` (`providers`) and `cloud-models.txt`, and a route can only reorder or narrow that list. A model that answers 402 is skipped for 10 minutes. No key is ever obtained for Ahmad. | [DECISIONS 2026-11-01 "Agent engine"](DECISIONS.md), [DECISIONS 2026-11-10 "DeepSeek routes: review rework"](DECISIONS.md) |
| 2026-11-10 | DeepSeek v4.1 flash answers first on the plan, check, summary and code routes. v4 pro (`openrouter-pro`) answers only the `change` route and comes last on the providers line. | [DECISIONS 2026-11-10 "DeepSeek through OpenRouter"](DECISIONS.md) (and its rework) |
| 2026-11-10 | A model's reasoning text is never used as its answer. One ask has a total deadline set by the step's time limit, and Stop ends it. | [DECISIONS 2026-11-10 "DeepSeek through OpenRouter"](DECISIONS.md), [DECISIONS 2026-11-10 "DeepSeek routes: review rework"](DECISIONS.md) |
| 2026-11-11 | For the routed capabilities, a cloud route is tier 2 and the question names every concrete model, in order. The route is worked out again before the run; if it changed, nothing is sent. Only the named models are asked. | [DECISIONS 2026-11-11 "Screen words and project files follow the configured route"](DECISIONS.md) (and rounds 1–2) |
| 2026-11-11 | A router that picks the model itself (`openrouter/free`, `openrouter/auto`, a service's own default) never gets text on a route that asks consent. | [DECISIONS 2026-11-11 "Cloud route consent, round-2 review"](DECISIONS.md) |
| 2026-11-16 | I-1, "Ask every time": before user or page content goes to a cloud model, name the provider, say what data goes, ask, bind the approval to the operation and the data, and refuse when absent or denied. No standing consent and no new policy engine. | [log.d/2026-11-16-i1-cloud-disclosure](log.d/2026-11-16-i1-cloud-disclosure.decisions.md), [I-1 §2](gios/phase-c/I1_CLOUD_DISCLOSURE.md) |
| 2026-11-16 | D1–D8 approved as recommended: the six capabilities join the routed mechanism with the §2 sentences. Read-only refuses, a run with no bound route fails closed, and the autopilot paths stay in I-2. The C0.x pin gains four names, and the tests landed as strict expected failures. | [log.d/2026-11-16-i1-cloud-disclosure-fix](log.d/2026-11-16-i1-cloud-disclosure-fix.decisions.md), [I-1 §9](gios/phase-c/I1_CLOUD_DISCLOSURE.md) |
| 2026-11-16 | D3, "Need the name": the nine phrases that now bind a cloud route need "Layla". `handsfree.py` does not change. | [log.d/2026-11-16-i1-cloud-disclosure-fix](log.d/2026-11-16-i1-cloud-disclosure-fix.decisions.md) |
| 2026-11-16 | The binder lives in the leaf `voice_os.cloudsend`, and handlers send only the kinds of data `sends` names. Any new model call goes through `cloudsend` and its disclosure. | [I-1 §11](gios/phase-c/I1_CLOUD_DISCLOSURE.md), [aios/GENERAL_OS_DESIGN.md §2](aios/GENERAL_OS_DESIGN.md) |
| 2026-11-03 | Privacy switches: `cloud_screen_text` off; `cloud_choice_text` off (turning it on is Ahmad's call); `cloud_page_text` on; `cloud_files` on (Ahmad opted in). Since I-1 they limit what may be sent; they do not give permission by themselves. | [DECISIONS 2026-11-03 "The reasoning layer, first slices"](DECISIONS.md), [DECISIONS 2026-11-01 "Autonomy"](DECISIONS.md), [I-1 §2 "Unchanged"](gios/phase-c/I1_CLOUD_DISCLOSURE.md) |
| 2026-11-11 | Free questions keep the configured chain, because the words are the person's own. Making that remote processing visible is I-2. | [DECISIONS 2026-11-11 "Screen words and project files follow the configured route"](DECISIONS.md), [C1 §9 (I-2)](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-01 | A step that carries key-shaped text is refused, so nothing leaks through search URLs. Untrusted page and file text reaches a model only as quoted data. | [DECISIONS 2026-11-01 "Autonomy"](DECISIONS.md), [AGENTS.md §4](../AGENTS.md) |
| 2026-11-10 | OpenRouter sends a DeepSeek request to an upstream host it picks, and that host gets the whole prompt. Only the switches and routes limit what a prompt holds. | [DECISIONS 2026-11-10 "DeepSeek through OpenRouter" (Privacy)](DECISIONS.md) |

### 5.6 Memory, state files and formats

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-10-28 | The audit is JSON lines in `state/audit.jsonl`, plus the approvals trail `state/approvals.jsonl`. Both are append-only, and a forget never rewrites them. | [DECISIONS 2026-10-28 "M2 runtime approved and built"](DECISIONS.md), [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md) |
| 2026-11-14 | D1, final: one append-only interface writes the audit, and the two trails may keep separate files. | [DECISIONS_NEEDED D1](gios/rfcs/DECISIONS_NEEDED.md) |
| 2026-11-14 | RFC-01 Q6, final: blocked and previewed decisions are recorded as structured audit events. | [DECISIONS_NEEDED RFC-01 Q6](gios/rfcs/DECISIONS_NEEDED.md) |
| 2026-11-08 | A private capability's audit record keeps only lengths or fixed outcome codes, never the text (REQ-P8-001.9). | [DECISIONS 2026-11-08 "M8.1 part 2 review rework: private audit evidence"](DECISIONS.md) |
| 2026-11-06 | Task context is kept in `state/context.sqlite3` (mode 600, secure_delete): allowlisted items only, one sanitizer, 7-day expiry. A damaged database is set aside, not fatal. | [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md) |
| 2026-11-10 | Context schema 2 (memory scoped by project) is one-way. "forget that" removes the item from every project. Back the file up before switching branches. | [DECISIONS 2026-11-10 "Phase 8 context and project memory"](DECISIONS.md) (and the second rework) |
| 2026-11-11 | A forget that is still waiting survives a crash (`state/context-forgets.json`, keys only). Forget replies are private in the audit. | [DECISIONS 2026-11-11 "sec-s2-memory-write-and-forget"](DECISIONS.md) (rounds 1–3) |
| 2026-11-11 | Retention: set-aside copies are kept 7 days, at most 3 per file, but task and schedule copies are never deleted by age. Agent job folders: 30 days, at most 50, output capped at 16 MB. | [DECISIONS 2026-11-11 "sec-s3-memory-durability-retention"](DECISIONS.md) (and review round 1) |
| 2026-11-11 | No picture of a window is kept on disk; each screenshot is deleted as soon as it is read (F14). | [DECISIONS 2026-11-11 "No window picture is kept on disk"](DECISIONS.md) |
| 2026-11-03 | Private files are created with mode 600 in folders with mode 700, through `write_private`/`open_private`. | [DECISIONS 2026-11-03 "…approvals, tiers and private files"](DECISIONS.md) |
| 2026-11-10 | `tasks.sqlite3` is schema 4 (a `results` column, `budgets` and `confirmations` tables). Migration only adds, and the schema number only goes up. | [DECISIONS 2026-11-10 "p11-long-horizon merged with integrate/overnight"](DECISIONS.md) |
| 2026-11-08 | Stored ActionSpecs are format 4; an older format needs a fresh plan, and its history is kept. `schedules.json` (format 1) stores no spec: a schedule is planned when it fires. | [DECISIONS 2026-11-08 "M8.1 part 2"](DECISIONS.md), [DECISIONS 2026-11-08 "A schedule's command is planned when it fires"](DECISIONS.md) |
| 2026-11-11 | Every write of a stored task is checked against the stored row in one `BEGIN IMMEDIATE` transaction. Resume edges are allowed only inside `TaskStore.resuming`. A `create` over a stored id is refused, and a settled task keeps its number of steps. | [log.d/2026-11-11-lifecycle-enforce](log.d/2026-11-11-lifecycle-enforce.decisions.md) |
| 2026-11-10 | Long-task budget: a step counts when it begins, up to 30 steps and from 1 minute to 8 hours. The budget can only stop a task, never approve one. | [DECISIONS 2026-11-10 "p11-long-horizon"](DECISIONS.md) (and its rework) |

### 5.7 Architecture (GIOS ADRs, RFC answers, C1)

| Date | Decision (one line) | Source |
|---|---|---|
| 2026-11-11 | GIOS / AIOS-X 2031 is the long-range direction, reached through gated phases A–D. Nothing counts as built because it is described there, and AGENTS.md wins on conflict. | [DECISIONS 2026-11-11 "GIOS / AIOS-X 2031 becomes the long-range direction"](DECISIONS.md) |
| 2026-11-11 | ADR-0001: a type, enum member or field enters `src/` only with a runtime caller. | [ADR-0001](gios/phase-b/adr/0001-types-land-with-real-callers.md) |
| 2026-11-11 | ADR-0002: the line budgets of `ptt.py` and `autopilot.py` are never raised and are lowered when a file shrinks (1,943 and 1,092 in main; `ptt.py` 1,882 on the branch). To add lines, move at least as many out first. | [ADR-0002](gios/phase-b/adr/0002-tighter-line-budgets.md), [log.d/2026-11-13-f1-readonly](log.d/2026-11-13-f1-readonly.decisions.md) |
| 2026-11-11 | ADR-0003: a modular monolith in the flat `src/voice_os/`. A sub-package is allowed only for a group with no import back-edge, measured, and with Ahmad's approval. | [ADR-0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md) |
| 2026-11-11 | ADR-0004: one lifecycle vocabulary (`lifecycle_states.State`) maps the five existing ones, and stored strings stay unchanged. | [ADR-0004](gios/phase-b/adr/0004-one-lifecycle-vocabulary.md) |
| 2026-11-11 | ADR-0005: new contracts are leaf modules that import only the standard library, checked by an `ast` test. | [ADR-0005](gios/phase-b/adr/0005-new-contracts-are-leaf-modules.md) |
| 2026-11-11 | ADR-0009: a stored format changes only by a one-way migration that copies the file aside first, is tested, and is named in the PR. | [ADR-0009](gios/phase-b/adr/0009-persisted-formats-change-only-by-migration.md) |
| 2026-10-28 | A Protocol only when two implementations exist; no stubs or placeholders. Each capability has typed I/O, a tier, a timeout, an idempotent flag, `verify()` and tests against fakes. | [AGENTS.md §4](../AGENTS.md) |
| 2026-11-08 | One contract, `contracts.Capability` (the registry and pack names are aliases). Each entry declares retry safety, target, method, verification and expected result. | [DECISIONS 2026-11-08 "M8.1 part 2: one contract"](DECISIONS.md) |
| 2026-11-14 | Final RFC answers: RFC-01 Q2 (the listen path gets the gateway or refuses tier ≥ 1); Q3; Q6; RFC-03 Q2 (an unrecognised consent value denies the send). | [log.d/2026-11-14-rfc-answers-final](log.d/2026-11-14-rfc-answers-final.decisions.md), [DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md) |
| 2026-11-14 | RFC-01..03 stay Draft and ADR-0006..0008 stay Proposed. No code for the gateway, `QuotedData` or the parameter schema until Ahmad accepts, and no increment may assume an open answer. | [log.d/2026-11-14-rfc-answers-final](log.d/2026-11-14-rfc-answers-final.decisions.md) |
| 2026-11-16 | The C1 design is approved, on condition of a third independent review. The registry is the existing `contracts.Capability` plus owner entries, not a new engine. "Do not introduce a replacement policy engine during C1." | [C1 §9 Q1](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | C1 Q2 and Q4: `Runtime._log` records category, effects, reversibility, `step_tier` and `contract_schema`. Versions are per schema (`CONTRACT_SCHEMA` 1, 2, 3), not per action. | [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | C1 Q3: existing approval sentences stay as they are; a question does not say how to undo. | [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | C1 Q5 with RFC-01 §11: `effects` and `reversible` are required, with no default. `EffectKind` gains `memory` (it replaces `stores`) and `network`; `cloud_send` and `network` mean what leaves the machine. C1 creates `authz.py` (done on the branch, C1.1). | [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | C1 Q6: all nine I-findings are fixed in separately reviewed PRs. I-1, I-4, I-5, I-9 and I-3 come before C1.1; I-8, I-2, I-6 and I-7 after. | [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | C1 Q7: an unknown owner action is refused at build time (the T5 ratchet) and fails closed at run time in every mode. | [C1 §9](gios/phase-c/C1_ACTION_REGISTRY.md) |
| 2026-11-16 | The request and grant types land with the gateway units A2 and A3, not in C1. | [log.d/2026-11-16-c1-a3-wording](log.d/2026-11-16-c1-a3-wording.decisions.md) |
| 2026-11-17 | Each new capability states its effect kinds. Reading is tier 0 and opening a local page tier 1. Changing a setting or writing a user file is at least tier 2, with a preview and a verify that reads the result back. Deleting, sending or installing is tier 3. | [aios/GENERAL_OS_DESIGN.md §2](aios/GENERAL_OS_DESIGN.md) |

### 5.8 Superseded or reverted decisions (for the record)

| Date | Earlier decision → what replaced it | Source |
|---|---|---|
| 2026-10-28 | "open firefox" only focuses → since 2026-10-30 it starts Firefox when it is closed. | [DECISIONS 2026-10-30 "open firefox starts Firefox when it is closed"](DECISIONS.md) |
| 2026-10-28 | Extension install at tier 2 (M0 gate, SPEC §9) → tier 3 since 2026-11-11 (S2, PR #26). | [DECISIONS 2026-11-11 "an add-on install is tier 3"](DECISIONS.md) |
| 2026-10-29 | Replies spoken by Amy → Ryan (same day) → Amy, as Layla (2026-11-10). | [DECISIONS 2026-10-29 "Ryan speaks"](DECISIONS.md), [DECISIONS 2026-11-10 "The assistant is Layla"](DECISIONS.md) |
| 2026-10-30 | Claude API for explanations → a local Qwen3 0.6B by default (same day) → OpenRouter as the brain (2026-11-01) → DeepSeek flash first (2026-11-10). | [DECISIONS 2026-10-30 "A free local model by default"](DECISIONS.md), [DECISIONS 2026-11-10 "DeepSeek through OpenRouter"](DECISIONS.md) |
| 2026-11-01 | `config/brain.txt` chose the model → `agent.txt` `providers` and `cloud-models.txt`. | [DECISIONS 2026-11-01 "Agent engine"](DECISIONS.md) |
| 2026-11-01 | GitHub Models was in the provider order → removed (GitHub retired it on 2026-07-30). | [DECISIONS 2026-11-01 "GitHub Models removed"](DECISIONS.md) |
| 2026-11-01 | PR #4's ReAct loop, one round at a time → plan-and-execute, with completeness checked by code. | [DECISIONS 2026-11-01 "Agent engine"](DECISIONS.md) |
| 2026-10-30 | Hands-free: "no name, no action" (MIC-07) → conversation mode (2026-11-01) → "safe direct" (2026-11-14). | [DECISIONS 2026-11-01 "Conversation mode"](DECISIONS.md), [log.d/2026-11-14-direct-commands](log.d/2026-11-14-direct-commands.decisions.md) |
| 2026-11-14 | First direct-commands version, where every command-shaped utterance acted without the name (`2be85c8`) → "safe direct", after review findings B1 and S1–S5. | [log.d/2026-11-14-direct-commands](log.d/2026-11-14-direct-commands.decisions.md) |
| 2026-10-30 | "AIOS" and "computer" were the wake words and counted for everything → Layla added (2026-11-10); only "Layla" names tier 3 (2026-11-11). | [DECISIONS 2026-11-11 "sec-s2-approvals-and-audit review rework"](DECISIONS.md) |
| 2026-11-08 | Line budgets of 1,987 and 1,159 → 1,945 and 1,092 (sec-s3, ADR-0002) → `ptt.py` 1,943 after F1 → 1,882 after I-5 on `feat/aios-general-os` (not in main). | [DECISIONS 2026-11-11 "sec-s3-autopilot-reporting"](DECISIONS.md), [log.d/2026-11-13-f1-readonly](log.d/2026-11-13-f1-readonly.decisions.md) |
| 2026-11-06 | `save_summary_file` at tier 1 → tier 2, with a preview (Phase 7). | [DECISIONS 2026-11-06 "Phase 7: browser, memory, agent jobs"](DECISIONS.md) |
| 2026-11-11 | "forget my tasks" at tier 2 with a count digest → tier 3, bound to the task ids. | [DECISIONS 2026-11-11 "sec-s2-approvals-and-audit"](DECISIONS.md) |
| 2026-11-11 | Force quit at tier 2 (SYSTEM_DESIGN_HANDOFF) → tier 3, with the terminal work named. | [DECISIONS 2026-11-11 "sec-s3-process-and-git-hardening, extension"](DECISIONS.md) |
| 2026-11-10 | A chat-site send was checked by the page title → by the https address the Bridge reports. | [DECISIONS 2026-11-10 "Field proof before Enter"](DECISIONS.md) |
| 2026-11-11 | `Screen.words` kept `state/debug/latest.png` and failure pictures → no picture kept (F14). | [DECISIONS 2026-11-11 "No window picture is kept on disk"](DECISIONS.md) |
| 2026-11-10 | Long task: "a step a crash cut off is not counted" → counted when it begins. The p11 "checkpoint" ledger was renamed "confirmation". | [DECISIONS 2026-11-10 "p11-long-horizon review rework"](DECISIONS.md), [DECISIONS 2026-11-10 "p11-long-horizon merged"](DECISIONS.md) |
| 2026-11-03 | "Terminals are never a dictation target" → except Xfce Terminal with claude or codex at its prompt. | [DECISIONS 2026-11-03 "Approved (approve everything)"](DECISIONS.md) |
| 2026-11-14 | D2 "toward (b)", provisional → final; RFC-01 Q3's wording → F1's sentences. | [log.d/2026-11-14-rfc-answers-final](log.d/2026-11-14-rfc-answers-final.decisions.md) |
| 2026-11-16 | C1.5 as a per-action `revision` → dropped; C1.5 is now the gate's contract check. I-1 option (b), standing consent, and (c), no cloud → (a), ask every time. | [C1 §9 Q4](gios/phase-c/C1_ACTION_REGISTRY.md), [I-1 status](gios/phase-c/I1_CLOUD_DISCLOSURE.md) |

## 6. Known limits, open issues and live checks

**About the sources.**
- [KNOWN_LIMITS](KNOWN_LIMITS.md) is headed 2026-11-02 (`663e4fa`). It was patched only for the S1 keys work and the S3 work up to 2026-11-11. Its rows were checked against later PRs, and a limit that later work removed is listed at the end of §6.1 with the PR that removed it.
- [STATUS](STATUS.md) is stale (§4.11); `docs/status.d/` and `docs/log.d/` are newer.
- Nothing in this section has been tried live unless it says so.

### 6.1 Known limits in force

| # | Limit (one line) | Area | Source |
|---|---|---|---|
| 1 | Only the runtime calls `policy.gate`. Dictation, forms, the Mousepad writer, the `listen` prototype and 60 acting paths outside the runtime rely on their own checks (on `feat/aios-general-os`: every planned step goes through the gate, I-9, and the askers take their tiers from the owner table, C1.3) | Safety | [SECURITY_BOUNDARY_MAP](gios/phase-a/SECURITY_BOUNDARY_MAP.md) §3; [C1](gios/phase-c/C1_ACTION_REGISTRY.md) §5 |
| 2 | Every tier-3 action is approved by the same words, "approve submit". The grant is bound to the action's digest, but the words do not name it | Approvals | [DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md) D2 |
| 3 | Speaker identity is never checked. In hands-free, 406 simple fixed phrases (tier 0–1) act without her name (429 on the branch). Tier 3 needs "Layla" or push-to-talk, and a bare tier-2 "approve" still answers a waiting question | Speech | [status.d direct-commands](status.d/direct-commands.md); [log.d i1 fix](log.d/2026-11-16-i1-cloud-disclosure-fix.decisions.md); DECISIONS 2026-11-11 (approvals-and-audit) |
| 4 | A spoken "stop" is heard only between commands. While a step runs, use the Stop button or Escape | Speech | DECISIONS 2026-11-11 (sec-s2-step-timeouts-and-stop); [PHASE7_MICROPHONE_ACCEPTANCE](PHASE7_MICROPHONE_ACCEPTANCE.md) MIC-06 |
| 5 | The window does not listen while a step runs, so voice supervision ("pause the task", "why did it fail") works only between steps | Speech / supervision | [PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md) p8-supervision |
| 6 | Synthetic speech shows mishearings. "approved", and "do not approve" in noise, can be heard as "approve" (tier 2). "stop stop" is not a stop. "close this" cut short becomes `close_window`. A repeated command runs twice | Speech | [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) §7 |
| 7 | Negated sentences are not recognised as negations: "ask claude code not to modify the code" starts a job | Speech | [PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md) speech-04, speech-06 |
| 8 | A misreading that is itself a command runs as heard (`click say` for "click save", tier 1). Did-you-mean questions cover only dead ends | Speech | [KNOWN_LIMITS](KNOWN_LIMITS.md) §2.1 |
| 9 | Secret detection is a blocklist of known shapes. These pass: a bare random string with no label, a plural name with an unquoted value (`passwords = x`), a label written in Unicode look-alikes | Secrets | [PR23 report](reports/PR23_FINAL_RELEASE_REPORT.md) §C; DECISIONS 2026-11-10 (S0) |
| 10 | Over-withholding: patches, test generation and fixes refuse 37 of `src`'s 118 files | Secrets | PR23 report §C |
| 11 | Page text, scrubbed command output and project files may go to cloud models by default (`cloud_page_text`, `cloud_command_output`, `cloud_files` are yes; screen text and choice text are off). I-1 (#62) and the seven routed capabilities now ask first, but the I-2 paths send without a question: the free question answer, compose, writing into a field, autopilot planning | Cloud | [KNOWN_LIMITS](KNOWN_LIMITS.md) §2.9; C1 §5.3 I-2; RFC-03 Q3 |
| 12 | OpenRouter passes each DeepSeek request to an upstream host of its choosing, which also receives the request | Cloud | README "Which model answers"; S2 report decision 2 |
| 13 | A cloud "fix the failing tests" stops after round 1: its approval does not cover sending files | Cloud / coding agents | [STATUS](STATUS.md) (cloud route consent); [S2 report](reports/S2_SECURITY_2026-11-11_REPORT.md) |
| 14 | A model ask's timeout applies to each socket operation, so a slow sender can hold a request past it. Explanations and autopilot plans are not bounded by the step | Cloud | DECISIONS 2026-11-10 (DeepSeek) |
| 15 | Agent jobs: "read-only" is an instruction to the agent, not an OS sandbox. Refusing `state/` is not a read boundary for Codex's sandbox. Codex jobs may run commands | Coding agents | S2 report "Known limits left"; [phase7/agents](phase7/agents.md) |
| 16 | Agent jobs are adopted after a restart only when the same pid has the recorded start time. A job left by a SIGKILLed Voice OS runs unwatched until a window starts. Pipeline files are never pruned. A pipeline step cut by a restart is not resumed | Coding agents | [phase7/agents](phase7/agents.md); [phase10/agent-pipelines](phase10/agent-pipelines.md) |
| 17 | A process that moves to another process group or session escapes Stop. There is no sandbox or cgroup | Execution | S2 report; SECURITY_BOUNDARY_MAP §4 |
| 18 | Without the Bridge, an installer or archive result whose screen-read address hides the extension is clicked at tier 1 | Browser | STATUS known limits; [PHASE8_M8_1_ACCEPTANCE](PHASE8_M8_1_ACCEPTANCE.md) |
| 19 | Without the Bridge, two Firefox tabs with the same title are not told apart | Browser | STATUS known limits |
| 20 | Title-only verification counts as "likely success" when the address cannot be read | Browser | S2 report decision 4 |
| 21 | Address-bar read-back can be fooled by a page that takes Ctrl+L and answers the copy itself | Browser | DECISIONS 2026-11-11 (browser-navigation-proof) |
| 22 | The Bridge accepts any `moz-extension://` origin that holds the token. The add-on sends to whatever listens on 127.0.0.1:47863. Nothing shows whether the Bridge is connected. It has never been paired live | Bridge | [PHASE7_SECURITY_REVIEW](PHASE7_SECURITY_REVIEW.md) §4; audit `addon-trusts-any-listener`, `bridge-lifecycle-invisible` |
| 23 | Without the add-on, page reading is OCR of what is visible (layout-dependent; DuckDuckGo order changes). Firefox's PDF viewer gives address and title only | Browser | KNOWN_LIMITS §2.9; [phase7/browser](phase7/browser.md) |
| 24 | Sending to ChatGPT, Claude or Grok needs the add-on's page address. Two fields holding identical text are not told apart. In an empty field, clear and select-all need a phrase first | Forms / sending | STATUS known limits; DECISIONS 2026-11-10 (field-send-proof) |
| 25 | Form submit with two submit-like buttons is refused with no voice route. The hidden-tab guard covers only web and frame roles | Forms | PR23 report §F (F6, F7) |
| 26 | A plan or autopilot goal with an actor-only step ("fix the failing tests", "fill the form", "submit the form") is refused whole. The direct commands still work | Planning | STATUS known limits |
| 27 | Ordinary plans have fixed limits only (10 steps and 300 s per task; 30 steps and 2 replans per goal). A time and step budget exists only for "long task …" (#24) | Planning | KNOWN_LIMITS FLOW-002, partly removed by #24 |
| 28 | Not yet built from M8.2: the panel poll does not share the snapshot cache, `expects` is not compared with the after-snapshot, and a restart does not re-establish the produced URL (REQ-P8-004.4) | Planning | STATUS (M8.2) |
| 29 | Older stored specs (format below 4) and schedule files from before `sec-s1-schedule-fire-binding` are refused: plan or schedule them again | Planning / schedules | STATUS |
| 30 | A window without `_NET_WM_PID` is refused for tier ≥ 1 steps | Desktop | STATUS; [PHASE8_M8_1_ACCEPTANCE](PHASE8_M8_1_ACCEPTANCE.md) step 7 |
| 31 | X11 only (no Wayland). A window scale factor above 1 is not handled. Only one monitor was tried | Desktop | KNOWN_LIMITS DES-010, UI-005 |
| 32 | Context reading is calibrated on one VS Code window (1.143, 1920x1032, light) and one Firefox capture. Terminals and dialogs are never read by OCR | Perception | KNOWN_LIMITS §2.3 |
| 33 | Perception: region signatures are not built (a 20x10 change is below the 32x32 thumbnail). Fused elements feed only "what can I click" and "where is". Scrolling during "where is" is not detected | Perception | PROGRAM_PHASES_8_12 p9; S2 report |
| 34 | Click labels come from OCR (a misread "Sond" is clicked at tier 1). Icon-only buttons need "click anyway" (tier 3). Numbers are OCR only and do not follow a scroll | Clicks | KNOWN_LIMITS §2.2, §2.5 |
| 35 | Page words that hold a risky word ("/blog/how-to-install-python") raise a harmless click to tier 3. "Continue" or "Next" beside "Pay now" on a web page stays tier 1 | Clicks | DECISIONS 2026-11-10 (click resolution); PR23 F1 |
| 36 | VS Code: keys that extensions bind are not read. Voice OS cannot tell when the terminal panel has the keyboard, so undo and save reach a program there (tier 2) | Keys | KNOWN_LIMITS §2.2 |
| 37 | A password field is not detected by its type while dictating | Dictation | KNOWN_LIMITS §2.9; [architecture/security](architecture/security.md) |
| 38 | The `voice-os listen` prototype has no tiers, approvals or field proof. It never presses Enter, but it types into non-terminal fields without proof | CLI | SECURITY_BOUNDARY_MAP §3; PR23 F9 |
| 39 | A quit or restart approval can be voided by short-lived agent-named programs or pty openers (fails closed). Unsaved editor state shows only as "unsaved work". Only five apps can be quit | Process control | KNOWN_LIMITS §2.7 |
| 40 | `git fetch` refuses any project-config key outside a short allowlist, harmless ones too. Tier-0 git reads ignore `format.pretty` and do not report submodule changes | Developer | KNOWN_LIMITS §2.3 |
| 41 | Memory: pending writes (not forgets) are lost on a crash. A transient "malformed" error sets the memory file aside and memory starts empty | Memory | S2 report; KNOWN_LIMITS MEM-006 |
| 42 | Retention: memory items last 7 days after their last change, even while in daily use. `audit.jsonl`, `tasks.sqlite3` and `schedules.json` have no time limit, and `audit.jsonl` is never rotated | Memory / privacy | [architecture/security](architecture/security.md) retention table; KNOWN_LIMITS MEM-006 |
| 43 | `secure_delete` does not overwrite the freed rollback-journal blocks; an SSD may keep old blocks | Memory / privacy | [phase7/memory](phase7/memory.md) |
| 44 | Not kept across a restart: the found folder, the file manager's folder, options read, likes, a pending choice. The command line keeps its context in memory only | Memory | phase7/memory |
| 45 | Schedules run only while Voice OS runs; missed runs are reported, not replayed. A late notice can talk over a reply | Schedules | PROGRAM_PHASES_8_12 p12; S2 report |
| 46 | File operations: files only (never folders); bounded discovery (depth 4, 4 s, 30,000 entries); `renameat2` required; journals not rotated; a batch is undone once; cross-filesystem moves untested | Files | [phase7/fileops](phase7/fileops.md) |
| 47 | Read-only and dry-run sessions still write at process start and from Settings clicks: the lock, autostart, the Bridge token, Firefox debug logs, `save_settings`. These are named exceptions | Safety | C0 D-4; #57 |
| 48 | Verification: 60 of 145 capabilities are `self_reported` (67 of 159 on the branch), and `verify_level` claims more than the check for several | Verification | SECURITY_BOUNDARY_MAP §4; C1 §5.3 |
| 49 | Private audit records keep only lengths, so Claude's token counts are not logged anywhere | Observability | STATUS known limits |
| 50 | About 1.5–2 GB of memory is free: no local language model fits next to Firefox and VS Code, so the local model is a last resort | Resources | KNOWN_LIMITS §2.9 |
| 51 | Snap Firefox (AppArmor) refuses MPRIS calls when Voice OS runs inside VS Code, so media checks must run from the menu | Media | KNOWN_LIMITS §2.9 |
| 52 | Model credits are logged, never capped. Planning quality varies by model, and `plan_eval` was never run against a provider | Models | KNOWN_LIMITS LLM-004, LLM-007 |
| 53 | No CI (no `.github` folder) and no changelog | Engineering | KNOWN_LIMITS NFR-010, NFR-012 (checked: no `.github`) |
| 54 | `ptt.py` and `autopilot.py` sit at their size budgets (1,943 and 1,092 in main; 1,882 and 1,092 on the branch): a change that touches them must first move code out | Engineering | C0 D-9; `tests/test_size_budget.py` |
| 55 | Performance is known only from medians and fakes. There is no p95 per task kind, no CPU figure for a running app, and no soak longer than 20 minutes with Firefox and VS Code | Performance | KNOWN_LIMITS NFR-001..003; [PERFORMANCE_REPORT](PERFORMANCE_REPORT.md) |
| 56 | Removed (#25, F14): `state/debug/latest.png` kept the last OCR screenshot; no window picture is kept now (old ones stay until deleted) | Privacy | DECISIONS 2026-11-11 (F14) |
| 57 | Removed (#20/#23, M8.1): approvals were not bound to an action hash or target | Approvals | [architecture/security](architecture/security.md) (stale row); M8.1 |
| 58 | Removed (#25, M8.3): "what are you doing" named no task, and there was no "show me the plan", "retry the failed step" or "what is done and what is left" (FLOW-007) | Supervision | PROGRAM_PHASES_8_12 p8-supervision |
| 59 | Removed (#44): the autopilot counted a "skipped" step as done (KNOWN_LIMITS §2.8) | Planning | DECISIONS 2026-11-11 (sec-s3-autopilot-reporting) |
| 60 | Removed (#23, `sec-s1-legacy-cli-entry-points`): a plan started from the command line replaced the window's plan (KNOWN_LIMITS §2.8) | Planning | PR23 report §A |
| 61 | Removed (#26, file-effects and schedules): Stop gave no account of the work ("Stopped."); now "Stopped after N of M files", and Stop says what did not run | Execution | S2 report |
| 62 | Removed (#44): force quit at tier 2; it is now tier 3 and names the terminal work it ends | Process control | DECISIONS 2026-11-11 |

### 6.2 Open issues and defects

| # | Issue | Area | Status | Source |
|---|---|---|---|---|
| 1 | I-4: `propose_fix` sends the last test run's project, not the one bound and approved | Coding agents | Done on `feat/aios-general-os` (not in main); live Manual-pending | [C1](gios/phase-c/C1_ACTION_REGISTRY.md) §5.3; [I4](gios/phase-c/I4_PROJECT_BINDING.md) |
| 2 | I-5: task commands act during dictation without the name ("cancel the task", "continue the plan", "long task …") | Speech | Done on `feat/aios-general-os` (not in main); live Manual-pending; the review's addendum (unnamed "compose" in Mousepad dictation) open | C1 §5.3; [I5](gios/phase-c/I5_DICTATION_COMMANDS.md) |
| 3 | I-9: a planned step can be taken by an actor branch outside the gate | Safety | Done on `feat/aios-general-os` (not in main); live Manual-pending; scope decided by Ahmad 2026-11-16 | C1 §5.3, §9; [I9](gios/phase-c/I9_PLANNED_STEPS.md) |
| 4 | I-3: the same operation has different tiers on different paths ("click close" tier 1 vs "close this window" tier 2; cancelling a schedule asks nothing) | Safety | Done on `feat/aios-general-os` (not in main) for click close/save/quit/exit, close tab and the field's undo; live Manual-pending; schedule cancel, the writer's undo, "scratch that" and "clear this field" left for Ahmad (I3 D4–D6, review addendum) | C1 §5.3; [I3](gios/phase-c/I3_EQUIVALENT_TIERS.md) |
| 5 | I-8: five irreversible memory forgets and `discard_change` ask nothing | Memory | Open (after the five) | C1 §5.3 |
| 6 | I-2: the person's words go to the cloud-first chain without a question (free answer, compose, write into a field, autopilot) | Cloud | Open (after the five) | C1 §5.3 |
| 7 | I-6: reads that act or keep (`list_here` presses Ctrl+L; `recall_context` expires items; summaries scroll) | Safety | Open (needs C1.1 effects) | C1 §5.3 |
| 8 | I-7: `read_report` is not private, so the summary it reads lands in `audit.jsonl` | Privacy | Open | C1 §5.3 |
| 9 | C1's 11 smaller items: `pip list --outdated` reaches the network at tier 0, in read-only too; `explain_with_claude` ignores `cloud_files no`; `explain_architecture` is tier 1 and idempotent; "explain it" fails closed; `cancel_agent_job` is blocked in read-only; `bind_start` runs the agent's `--version` before approval; `verify_level` overclaims; `move_download` undo is session-only; `media_control` acts on any player; `_SPOKEN_ONLY` names a non-capability; `explain_failures` says "local" on a cloud route | Various | Open (each waits for Ahmad) | C1 §5.3 "Smaller items" |
| 10 | C1 contract gaps: the 146 capabilities lack category, reversibility and rollback, a typed input schema, `effects` and a schema version; the 60 acting paths have no contract | Architecture | Partial on `feat/aios-general-os` (not in main): C1.1, C1.2, C1.3, C1.5 done (all 160 declare effects, category, reversibility, rollback; `CONTRACT_SCHEMA` 2; the 60 paths held in a test table); C1.4 (typed inputs) not started; the declarations the review found off authz's definitions and the lease literal (§8.1 RV-3, RV-4) | C1 §5.3, §6 |
| 11 | N5: after a pick whose list was sent with approval, the reply still says "… did not leave this computer" | Cloud | Partial (fix in PR #64, not merged) | PR #64; [log.d i1 fix](log.d/2026-11-16-i1-cloud-disclosure-fix.decisions.md) |
| 12 | Spoken stop mid-command (speech-01/02, D3) and voice supervision during a step: Phase 8 Task 14's listening is not built | Speech | Open | [PHASE7_AUDIT_FINDINGS](PHASE7_AUDIT_FINDINGS.md); PROGRAM_PHASES_8_12 |
| 13 | Speech mishearings ("approved" → approve, "stop stop", truncated "close this", repeats run twice) | Speech | Open (not planned) | [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) §8 |
| 14 | Negation (speech-04, speech-06, speech-07): Phase 8 Task 3's refusal of negated plans is not built | Speech | Deferred | PHASE7_AUDIT_FINDINGS; [PHASE8_ROADMAP](PHASE8_ROADMAP.md) Task 3 |
| 15 | Bridge trust: `addon-trusts-any-listener`, any `moz-extension://` origin, `bridge-lifecycle-invisible`, a second instance and the port (C8) | Bridge | Open / Deferred | PHASE7_AUDIT_FINDINGS; PHASE7_SECURITY_REVIEW §4 |
| 16 | `autopilot._data` escapes only an exact lower-case `</data>` (`unescaped-quoted-data-delimiters`); typed untrusted data (RFC-02) is design only | Prompt injection | Partial | `autopilot.py:164`; [RFC-02](gios/rfcs/RFC-02-trusted-untrusted-data-types.md) |
| 17 | Agent-job hardening: no memory-headroom check; no `--safe-mode`/`GIT_OPTIONAL_LOCKS`; folder names with `& $ ; \|`; a plain cancel ends a job silently; no login check or done notice; Codex project config and hooks unverified | Coding agents | Deferred | PHASE7_AUDIT_FINDINGS (agents) |
| 18 | PR23 follow-ups still open: F1/F2 click words, F3 plural unquoted secrets, F4 Unicode look-alikes, F5 timed-out worker mutating notes, F6–F8 forms, F9 `listen`, F10 runner deny-list, F11 substring targets, F12 own chords, F13 KP_Space and repeat policy, F15 click tiers lack a DECISIONS entry (F14 done in #25) | Various | Open | [PR23 report](reports/PR23_FINAL_RELEASE_REPORT.md) §F |
| 19 | Desktop defects deferred from Phase 7: `type-text-double-paste`, `x11-calls-unbounded`, `verify-exception-unlogged`, `stop-midstep-record-unnamed`, `window-cls-always-empty`, `memory-guard-coverage`, `terminal-read-policy-inconsistent`, `context-polling-not-shared`, `clipboard-text-only-restore` (not re-checked), `stale-hardcoded-pids`, `unverified-reply-spoken-as-is`, `file-approval-on-counts-only` | Desktop | Deferred | PHASE7_AUDIT_FINDINGS (desktop, safety); PHASE8_REQUIREMENTS |
| 20 | Memory defects deferred: `taskstore-partial-corruption-handling`, `retention-from-change-not-use`, `preferences-session-only` (likes and voice last a session), `schema-no-migration` (upgrades are one-way, so back up first), `write-through-blocks-reply` (up to 5 s) | Memory | Deferred | PHASE7_AUDIT_FINDINGS (memory) |
| 21 | Orchestration gaps: `restore-loses-results-and-time` (partly by M8.2 checkpoints, inferred); M8.2 residuals (§6.1 #28) | Planning | Partial | PHASE7_AUDIT_FINDINGS; STATUS (M8.2) |
| 22 | Test gaps: T1 (`test_phase7_flow` happy path only), T5–T7, T9; C10 (no cross-feature failure tests beyond `test_cross_safety`, inferred); C6 (combined resource budget on 7.4 GiB unchecked) | Tests | Open | PHASE7_AUDIT_FINDINGS (tests, critic) |
| 23 | C0 D-3: a crash between the cancel's save and step 1's settle in `agentpipes` leaves step 1 `cancelled` though its job answered | Coding agents | Open (low) | [C0](gios/phase-c/C0_BASELINE.md) |
| 24 | C0 D-5: a SIGKILL during a read-only read of a WAL database can leave its private temp copy | Memory | Open (low) | C0 |
| 25 | C0 D-2: some tests need `TMPDIR` on tmpfs outside a git repository | Tests | Open (constraint) | C0 |
| 26 | Not built: RFC-01's one authorization gateway and D1's one audit-writing interface (two writers today); the `listen` path gateway (RFC-01 Q2) is confirmed but not built | Architecture | Open | [DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md) |
| 27 | Phase 9 is partial: region signatures not built; `run_click` still matches by its own lookup | Perception | Partial | PROGRAM_PHASES_8_12 p9 |
| 28 | No full dependency audit (`pip-audit`) since 2026-11-01 | Security | Open | [SECURITY_REVIEW](SECURITY_REVIEW.md) §1 |
| 29 | The earlyoom avoid list leaves the session bus, xfconfd, xfsettingsd and PipeWire unprotected; it ended the session once (2026-10-30) | System | Open (needs sudo) | SECURITY_REVIEW §4; C0 D-7 |
| 30 | `state/` is 775 and `audit.jsonl` 664 in the main checkout; old files keep their modes until a one-time chmod | Privacy | Open (Ahmad) | KNOWN_LIMITS MEM-001, §3 item 6 |
| 31 | Gate certification of `main`: #63 records the whole suite at 4cb28e9 (2780 passed) and the I-1 live steps, but is not merged | Process | Open | PR #63; [status.d i1 fix](status.d/i1-cloud-disclosure-fix.md) |
| 32 | Merges waiting for Ahmad: `feat/aios-general-os` (the 2026-11-17 program, not pushed), #64 (N5) and #63 (baseline doc). Old PRs #29–#42 (p7, backup and wip branches of 2026-11-11) are still open. 118 worktrees (2026-11-18; about 35 when audit C11 counted) and many merged branches, 1.8 GB of test material under `state/`, and old `state/debug/*.png` remain (C11, D8) | Repository | Open (Ahmad) | `gh pr list`; PHASE7_AUDIT_FINDINGS C11; [NEXT_DEVELOPMENT_BASELINE](NEXT_DEVELOPMENT_BASELINE.md) §8 |
| 33 | Documentation drift (`docs-small-inconsistencies`, D6, C7, newer drift):<br>– STATUS.md still says milestone M8.1, S1/S2 branches "not merged" and F14 "pending review";<br>– KNOWN_LIMITS, ARCHITECTURE and USER_GUIDE still describe the `663e4fa` live test build;<br>– SECURITY_BOUNDARY_MAP §5 and architecture/security.md are stale (§4.11);<br>– HARDWARE_ACCEPTANCE_CHECKLIST says HW-5.x are blocked (they are not);<br>– PHASE7_AUDIT_FINDINGS totals are as generated;<br>– `docs/SECURITY_REMEDIATION_REPORT.md` is cited but missing | Docs | Open | §4.11 |
| 34 | Acceptance: Phase 7 (10 tasks, UAT-01..10) and M8.1 are not accepted. No live, microphone, Bridge-pairing or agent-job check has a record, and the 2026-11-17 program's RC1 checklist has not been run | Acceptance | Manual-pending | [PHASE7_FINAL_ACCEPTANCE](PHASE7_FINAL_ACCEPTANCE.md) Part 3; [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md); §6.3 |
| 35 | The four reviews of `feat/aios-general-os` (2026-11-18) left mediums and lows open: two I-5/I-3 addenda, effect declarations, the lease's literal tier, NAV, web and architecture lows | Various | Open (Ahmad decides; agents fix) | §8.1 "REVIEW"; `state/backups/program/aios-2026-11-17/review-*.md` (main checkout, untracked) |

### 6.3 MANUAL-PENDING live checks (deduplicated)

Each check appears once, with the document that holds its numbered steps. Before a sitting, follow the setup in [HARDWARE_ACCEPTANCE_CHECKLIST](HARDWARE_ACCEPTANCE_CHECKLIST.md) §0:
- run the current build;
- run one instance only;
- use throwaway windows, files and pages;
- back up `state/context.sqlite3` and `state/tasks.sqlite3` first, because schema upgrades are one-way.

That checklist's "Status of every check" table is the place to record HW-n results. MIC-01–05 were confirmed by Ahmad on 2026-10-31; nothing else has a record. On `feat/aios-general-os` the [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md) puts the program's checks (#42–#47) and several older ones into sittings, with results to go in a new `log.d/<date>-rc1-acceptance.testlog.md`; none has been run.

| # | Check (what Ahmad does at the machine) | Covers (feature/PR) | Steps written in | Since |
|---|---|---|---|---|
| **Speech, microphone and Layla** | | | | |
| 1 | MIC-06..MIC-12 with the guide (`.venv/bin/python scripts/acceptance_guide.py MIC-06 … MIC-12`): Stop during several steps (button or Escape), no name no action, focus change while dictating, a risky action needs approval, Pause turns the microphone off, a target in VS Code, restart and history | Phases 2–7 voice path; UAT-10; HW-2.1, 2.3, 2.4, 2.5, 2.11, 4.2 | [PHASE7_MICROPHONE_ACCEPTANCE](PHASE7_MICROPHONE_ACCEPTANCE.md) MIC-06..12; RC1 checklist 1.1 | 2026-10-31 |
| 2 | Test I by voice: I-A theme, I-B Kalman tutorials, I-C robotics project files, I-D write into the focused editor, I-F research and save (I-E is row 25) | Phase 6 goals | PHASE7_MICROPHONE_ACCEPTANCE "Test I"; HW-2.10 | 2026-11-03 |
| 3 | Wake word and open an application (Tasks 1–2) | Phase 7 Final Tasks 1–2 | HARDWARE HW-2.1, HW-2.2 | 2026-11-08 |
| 4 | Layla at the microphone: her voice (Piper Amy), the name and the wake words, "Layla, hands free on/off", "Layla, pause listening" then "Layla, resume". Then the gate `./voice-os install --autostart` | #24 (`feat/layla`) | [OVERNIGHT report](reports/OVERNIGHT_2026-11-11_REPORT.md) "Your morning steps" 3–6 | 2026-11-10 |
| 5 | Direct commands: a simple fixed phrase acts without the name; anything else, and tier 3, needs "Layla" or push-to-talk; nothing acts while an approval waits | #58 | no numbered steps; [status.d direct-commands](status.d/direct-commands.md), [log.d testlog](log.d/2026-11-14-direct-commands.testlog.md) | 2026-11-14 |
| 6 | Hands-free tier 3: "forget my tasks", then "approve submit" (expect the hint "Say Layla, approve submit"), then "Layla, approve submit" | #26 (approvals-and-audit) | [S2 report](reports/S2_SECURITY_2026-11-11_REPORT.md) "Your steps" 3 | 2026-11-11 |
| 7 | Read-only window (C0 D-6): `./voice-os panel --read-only`, say "Layla, hands free on"; `state/settings.json` and `state/logs/memory.log` must not change | #50 | [log.d readonly-strict testlog](log.d/2026-11-14-readonly-strict.testlog.md) (3 steps) | 2026-11-14 |
| 8 | The older human steps: 1–40 (window, draft, dictation, browsing, forms, hands-free, clicks, copy and paste) and 41–50 (integration build: names, hands-free sentences, did-you-mean, the microphone dot, voice evaluation) | Phases 1–5 and the 2026-11-02 integration | [MANUAL-ACCEPTANCE](MANUAL-ACCEPTANCE.md) steps 1–50 | 2026-10-30 |
| **Desktop** | | | | |
| 9 | Safety sitting: Open Firefox then Stop (Firefox stays); Stop during several steps; spoken Stop at an approval; an approval binds the window; tier-3 words; a click with no change is unverified and not retried; Save As is no "saved"; two terminals ask first; a task timeout leaves apps open; crash recovery | REQ-P7-001..005 (#16); UAT-01..07; Tasks 8–10 | [HARDWARE_ACCEPTANCE_CHECKLIST](HARDWARE_ACCEPTANCE_CHECKLIST.md) Sitting 4, HW-4.1..4.10; RC1 checklist 4.4 | 2026-11-08 |
| 10 | M8.1 target checks: save to a replaced window; same-title tabs; a form edited before approval; a same-named file in two projects; "go back" with VS Code in front; a plan with an unsupported step; `xprop _NET_WM_PID` per app plus "zoom in"/"reset zoom" | M8.1 (#20, #23); no longer blocked | [PHASE8_M8_1_ACCEPTANCE](PHASE8_M8_1_ACCEPTANCE.md) 1–7 (= HW-5.1..5.6) | 2026-11-08 |
| 11 | Keys, pointer, numbers and the orb (51–70, CPU at rest included); where-am-I (71–81); process control (96–99); computer questions (100–105); recovery and state-file modes (110–119) | The eight slices of `integrate/voice-to-action` | MANUAL-ACCEPTANCE steps 51–81, 96–105, 110–119 | 2026-11-02 |
| 12 | Tier spot checks: "click continue" in a dialog that mentions push asks "approve submit"; "press delete" in Mousepad asks "approve submit" and in Thunar is refused | S1 keys and click tiers (#23) | [PR23 report](reports/PR23_FINAL_RELEASE_REPORT.md) §G.4 | 2026-11-10 |
| 13 | Quit or force quit VS Code with real terminals and an agent session: the count is said, and force quit waits for "approve submit"; the reply order of late notices | #44 (process-and-git, autopilot-reporting) | no numbered steps (TESTLOG 2026-11-11, `sec-s3-*`); the older steps are MANUAL-ACCEPTANCE 96–97 | 2026-11-11 |
| **Firefox and the Bridge add-on** | | | | |
| 14 | Pair the Bridge (`./voice-os bridge on`, `pair`, load the add-on); P7-1..P7-4 (open the second result, a PDF result, read this page, click an icon button); web navigation by phrase; disconnect it and expect an honest failure | Phase 7 Bridge (#6, #14); UAT-08; Tasks 3–4 | HARDWARE Sitting 1, HW-1.1..1.4; PHASE7_MICROPHONE_ACCEPTANCE "Phase 7 additions"; RC1 checklist 2.1 | 2026-11-06 |
| 15 | The live 20-trial navigation run (`scripts/browser_trials.py --live --yes-drive-my-desktop`) | UAT-09; audit T2 | [PHASE7_BROWSER_TRIALS](PHASE7_BROWSER_TRIALS.md) §3; HW-1.5 | 2026-11-06 |
| 16 | Add-on 0.2.1/0.2.2 behaviour in real Firefox: a cookie banner over a button, a result cut at the page bottom, a private window excluded, "read this page" on a div-only page, older-Firefox `checkVisibility`, the profile-manager title, editors named by their label | #24 (click resolution), #26 (bridge-addon-snapshot) | no numbered steps (TESTLOG 2026-11-10/11) | 2026-11-10 |
| 17 | Navigation proof: a second Ctrl+L keeps typed text; Bridge-reported fields on Claude, Grok, ChatGPT and Gmail; an OCR results page with a `.deb` line; "open lichess" | #26 (browser-navigation-proof) | S2 report "Your steps" 3; TESTLOG 2026-11-11 | 2026-11-11 |
| 18 | Add-on install hardening: OCR reads the real install prompt's "Add" and the address bar in a throwaway `state/firefox-*` profile | #26 (addon-install-hardening) | no numbered steps (TESTLOG 2026-11-11) | 2026-11-11 |
| 19 | The 166 catalog site titles (`scripts/check_sites.py`; needs a go-ahead, it opens tabs); apps by name; web search for a name; site searches; never-list refusals; ads skipped; downloads, Save File and Add to Firefox wait for "approve submit" | web and reliability slices | MANUAL-ACCEPTANCE 82–95 | 2026-11-02 |
| 20 | Test A from the menu (YouTube, play the second video), then Test E (autopilot research) five times | Acceptance A, E | [KNOWN_LIMITS](KNOWN_LIMITS.md) §1.3 (handoff A1, A3) | 2026-11-01 |
| **Forms and sending** | | | | |
| 21 | A dictated message on ChatGPT, Claude or Grok with the add-on: expect a preview, then "approve submit"; the field is proved by read-back | S1 field-send-proof (#24) | OVERNIGHT report step 6; HW-4.5 | 2026-11-10 |
| 22 | A disposable web form: the submit approval, an unavailable confirmation said as unconfirmed and never retried, a field edited before approval refused | REQ-P7-002, 3d9554f, form-press-scope (#23) | HARDWARE HW-4.5, HW-4.6, HW-5.3; [PHASE7_FINAL_ACCEPTANCE](PHASE7_FINAL_ACCEPTANCE.md) UAT-03/04 | 2026-11-08 |
| 23 | Dictation into Claude Code, Copilot Chat and Codex boxes, and into an agent in an editor tab | Phase 5–6 (Test B) | MANUAL-ACCEPTANCE 106–109; [MORNING](MORNING.md) §6 | 2026-11-01 |
| **Coding agents** | | | | |
| 24 | One approved read-only Codex job, the same with Claude Code, cancel a running job, a two-step pipeline. These call the agents' services, so they need Ahmad's word | Phase 7 agents (#13), Phase 10 pipelines (#18), S2 agent batches | [phase7/agents](phase7/agents.md) 1–5; [phase10/agent-pipelines](phase10/agent-pipelines.md) 1–4; HW-3.1..3.4 | 2026-11-06 |
| 25 | Ask a coding agent in a terminal (I-E); the Codex project config, hooks and plugins under `--ignore-user-config` | Phase 6, audit `codex-project-config-and-hooks` | HW-3.5; no steps for the hooks check | 2026-11-06 |
| **Cloud and models** | | | | |
| 26 | I-1, push-to-talk only: "summarize this page" (the question names providers and page; reject leaves no usage line, approve leaves one); "which one is about …" over DuckDuckGo; read-only refuses. PR #63 adds a fourth: a tab switch before approve invalidates it | #62 | [I1_CLOUD_DISCLOSURE](gios/phase-c/I1_CLOUD_DISCLOSURE.md) §10 (3 checks); PR #63 testlog (4, not merged); RC1 checklist 1.2 | 2026-11-16 |
| 27 | DeepSeek: `./voice-os check` names `OpenRouter deepseek/deepseek-v4.1-flash`; one autopilot goal and one "propose a change" answered by DeepSeek (`state/logs/model-usage.jsonl`) | #24 (`feat/deepseek-routes`) | STATUS "DeepSeek through OpenRouter"; OVERNIGHT step 7 | 2026-11-10 |
| 28 | Cloud route consent: "explain this file" with the cloud on names every model; "explain the file" on a file holding `"api_key": "invented"` must not say the value | #26 (cloud-route-consent), #23 (S0) | S2 report "Your steps" 3; PR23 report §G.4 | 2026-11-10 |
| 29 | Autopilot with a key: "autopilot what windows are open"; a YouTube autopilot; summarize, read and save a report; `run command git status`; the glide and Stop during autopilot | PR #4/#5 autonomy | [AUTONOMY](AUTONOMY.md) "Manual checks" 1–6 | 2026-11-01 |
| 30 | `model status` routes; `plan_eval` per provider (needs a go-ahead; paid needs `--paid`) | backlog F2, F5 | MANUAL-ACCEPTANCE 120–121 | 2026-11-02 |
| **Memory and files** | | | | |
| 31 | Memory across a restart: search, open the second result, summarize, save, "what do you remember"; restart; "open it again"; "forget that"; then `strings state/context.sqlite3` shows nothing | Phase 7 memory, S2/S3 memory batches | [phase7/memory](phase7/memory.md) "Limitations"; HW-2.7 | 2026-11-06 |
| 32 | Project memory: open a file in one project, switch project, "what was I doing": nothing from the first | M8.4 (#23) | PR23 report §G.4 | 2026-11-10 |
| 33 | File operation in a scratch folder; "organize my robotics notes", approve, "what did you do with my files", "put everything back" | Phase 7 fileops, S2 file-effects | [phase7/fileops](phase7/fileops.md) 1–5; HW-2.6, HW-2.8; RC1 checklist 5.1–5.3 | 2026-11-06 |
| **Autopilot, long tasks and schedules** | | | | |
| 34 | A research goal by autopilot; restart and history | Phase 7 Final Tasks 5 and 10 | HW-2.9, HW-2.11 | 2026-11-08 |
| 35 | Long task: "long task within thirty minutes and twenty steps make a folder called alpha … then create a text file called notes …"; "Layla, how far along are you"; resume after a restart | Phase 11 (#24) | OVERNIGHT report step 6; [USER_GUIDE](USER_GUIDE.md) | 2026-11-10 |
| 36 | Voice supervision: "show me the plan", "pause the task" / "resume this task", "retry the failed step", "why did it fail", "what is done and what is left" | M8.3 (#25) | PHASE8_ROADMAP Task 14 (steps 1–4); no acceptance doc | 2026-11-11 |
| 37 | Schedules: "remind me in one minute to stretch" (approve; a minute later "Reminder: stretch."); "when my download finishes tell me" (one real download named once); scheduled "in five minutes open firefox" | Phase 12 (#19), S1/S2 schedule batches | TESTLOG 2026-11-08 (Phase 12 entry); S2 report "Your steps" 3 | 2026-11-08 |
| **Perception** | | | | |
| 38 | Real Tesseract stopped mid-read; a real page with a large card; a real window closing on a click; "where is …" | #17, #26 (perception-verification) | no numbered steps (TESTLOG 2026-11-11) | 2026-11-11 |
| **Benchmark, performance and endurance** | | | | |
| 39 | A live run of the M8.5 benchmark scenarios (research T12) | #25 | [PHASE8_BENCHMARK](reports/PHASE8_BENCHMARK.md); [research/autonomy_tasks.json](research/autonomy_tasks.json) T12 | 2026-11-11 |
| 40 | The running app's idle and peak RSS and its CPU; spoken and button Stop latency on the real desktop (the 280–300 ms figure is from fakes) | M8.1, S2 step-timeouts | STATUS "Evidence and measurements"; no numbered steps | 2026-11-08 |
| 41 | A two-hour endurance run (`scripts/soak.py 120`) beside Firefox, VS Code and the listening window, with memory-pressure and earlyoom logging and RSS and fd leak checks | C0 D-8; NFR-002 | [PERFORMANCE_REPORT](PERFORMANCE_REPORT.md); PR23 report §F item 10; RC1 checklist 6.1, 6.2 (Stop never closes your apps) | 2026-11-01 |
| **The 2026-11-17 program (on `feat/aios-general-os`, not in main; steps in the [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md))** | | | | |
| 42 | The SAFETY fixes: "cancel the task" and "long task …" said while dictating are typed (I-5); "propose a fix" with the other project in view proposes and asks nothing (I-4); planned steps run as their own capability and nothing is typed during the fix job (I-9); "click save" rejected then approved, "close this tab", "click here" on a Close button, "undo" while dictating (I-3) | I-3, I-4, I-5, I-9 (`2ec8477`) | RC1 checklist 1.3, 1.4, 2.2, 2.3, 4.1–4.3, 4.5; §5 of each write-up | 2026-11-17 |
| 43 | Paused writing, hands-free: "Layla, start writing", "pause writing", an unnamed "minimize this window" does nothing, "resume writing" resumes | review fix `e3b6e64` | RC1 checklist 1.5 | 2026-11-18 |
| 44 | Desktop settings: keyboard layout, brightness, night light, default browser read; do not disturb on, then undone; cursor size 32, then undone | NAV `ossettings` (`5bf643f`, `7df8322`) | RC1 checklist 3.1–3.3 | 2026-11-17 |
| 45 | Editor extensions and settings: list, describe, an extension's settings; its page and the settings editor; one setting changed and undone, the file byte for byte as before (`cmp`) | NAV `editorext` | RC1 checklist 3.4–3.6 | 2026-11-17 |
| 46 | The console beside the running app: Live with Pause and Resume, Dashboard, Capabilities; "open the console" by voice; a command shown as voice → action → effect within a second; Ctrl+C | CONSOLE (`1f1faee`, `cea2fba`) | RC1 checklist 6.3, 7.1, 7.2 | 2026-11-17 |
| 47 | Studio and Theater in Ahmad's browser: analyse `~/Desktop/OS` with 8 versions, diagrams, a diff; "Watch this version" twice, 10 minutes at 1× then 60×; `voice-os studio` and `voice-os theater` offline | STUDIO, THEATER (`d54bebb`, `11a157f`, `6907ca3`) | RC1 checklist 7.3–7.5 | 2026-11-17 |

## 7. Branches and pull requests

Read-only at 2026-11-17 ~22:00 MST (`gh pr list --state open`, `git branch -a`, `git cherry -v main <branch>`),
refreshed 2026-11-18 ~05:40 MST. 48 PRs are merged (`gh pr list --state merged --limit 200 | wc -l`): #1–#28 and
#43–#62, the last on 2026-11-17 UTC; #29–#42, #63 and #64 are open, and no PR was opened for the 2026-11-17 program.
Merging, closing, pushing and deleting all need Ahmad's word ([CLAUDE.md](../CLAUDE.md)).

### 7.1 Open pull requests

| PR | Branch (commits not in `main`) | What it holds | Waits on |
|---|---|---|---|
| #64 | `fix/choice-reply-truth` (4) | N5 after I-1: `llm.ModelChain.ask` records which models a request actually reached, and the choice reply says "did not leave this computer" only when true; separates sent, attempted and local-only (+329/−9; 2785 passed on its branch; reviewed: request changes, then a re-check that found the code right, its last added test not re-checked) | Ahmad's word to merge (asked for by him on 2026-11-16) |
| #63 | `docs/main-baseline-4cb28e9` (1) | Documents only: the whole suite at `4cb28e9` (2780 passed, 7027 subtests) so the gate certifies `main`; final I-1 review approve; hands-free turned off in the running process; four numbered I-1 live checks; obsolete branches deleted (SHAs recorded) | Ahmad's word; then the I-1 live checks (§6.3 #26) |
| #42 | `fix/p7-send` (3) | A WIP commit, "an empty read-back after Enter is not Sent.", a cross-safety test | Superseded by the field-send proof in #24 (inferred); Ahmad: close or keep |
| #41 | `tmp/sec-s2-addon-tier2-proof` (2) | The two reverts that would put the add-on install back at tier 2 (`7924f7b`, `8636a23`) | Ahmad's tier decision (§8.10) |
| #40 | `backup/s2-file-effects-pre-split` (2 unique of 7) | The S2 file-effects batch before it was split; 5 commits are in `main` by patch | Superseded by #26 (inferred); close |
| #39 | `fix/p7-cancel` (2) | A WIP commit and a test (Stop after an approval and a window change runs nothing) | Superseded by M8.1 binding (inferred) |
| #38 | `backup/sec-s2-memory-write-and-forget-cfa5abc` (1) | Round 1 of the memory write-and-forget fix | Superseded by the merged batch (#26) |
| #37 | `fix/p7-keys` (3 unique of 5) | A WIP commit, key/click/close approvals bound to the window, tests | Superseded by M8.1 target binding (inferred) |
| #36 | `codex/p8-context-memory` (1) | Codex's uncommitted Phase 8 context and memory work, as found | Ported as `feat/p8-context-memory` (#23) |
| #35, #34, #33, #31, #29 | `fix/p7-orch`, `fix/p7-memory`, `fix/p7-safety`, `fix/p7-bridge`, `fix/p7-save` (1 unique each) | WIP left when a usage limit stopped the Phase 7 fix agents (2026-11-07); "not reviewed, do not merge as is" | Close (their reviewed fixes merged in #7–#16) (inferred) |
| #32 | `fix/p7-agents` (0 unique) | "the plan says Codex may run commands" | Already in `main` by patch; close |
| #30 | `backup/sec-s2-addon-install-hardening-r1` (3) | Round 1 of the add-on install hardening | Superseded by #26; close |

PRs #29–#42 were all opened on 2026-11-11 around 16:00 UTC to keep these branches on GitHub; the C1 design left them
"untouched as directed" ([C1](gios/phase-c/C1_ACTION_REGISTRY.md) §0).

### 7.2 Branches and worktrees

| What | Count | Note |
|---|---|---|
| Local branches | 132, of which 26 are not in `main` (2026-11-18) | the 16 open-PR branches above, the 9 below, and `feat/copilot-handoff-completion` (2026-11-01, no PR) |
| Remote branches | 125, of which 17 are not in `main` (as last fetched; nothing of the program is on the remote) | |
| Worktrees | 118 (2026-11-18), among them `aios` (integration), the seven workstreams', `aios-docs2` (this refresh) and the reviewers' detached `aios-review` (`fb898c3`) and `aios-review2` (`0139db7`) | deleting any needs Ahmad's word ([GIOS-A-D19](gios/phase-a/UNRESOLVED_AND_DEBT.md)) |
| The 2026-11-17 program's branches | `feat/aios-general-os` (integration; this document describes `0139db7`; head `c58b4c8` when it was written); merged into it: `aios/docs`, `aios/studio`, `aios/theater`, `aios/console`, `aios/nav`, `aios/safety`, `aios/effects`; `aios/docs-refresh` (this refresh, from `0139db7`, not yet merged into the integration branch) | all from `0733483`; never pushed; no PR |

## 8. Work breakdown: processes and subtasks

The remaining work, once, grouped into processes. Each subtask names its acceptance criteria, what it depends on and
who must act: **Agent** (a coding agent in its own worktree), **Reviewer** (an independent agent), **Integrator**
(the agent allowed to merge batches and edit STATUS/DECISIONS/TESTLOG), **Ahmad** (a decision, his word to merge, or
a check at the machine).

**Definition of done for every agent subtask** ([AGENTS.md](../AGENTS.md) §4–§7,
[PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md), [PS2_WORKFLOW](process/PS2_WORKFLOW.md), C1 §9): its own worktree and
branch; for a behaviour change, the old and new behaviour written down and a failing test first; `mypy --strict`,
`ruff`, `scripts/gate.py --targeted` exit 0 before each commit; the whole suite under `state/pytest.lock`; an
independent review that approves; `status.d/<batch>.md` and `log.d/<date>-<batch>.{decisions,testlog}.md`; live parts
written as MANUAL-PENDING with numbered steps; merge only on Ahmad's word (T∧R∧C∧S: tests, review, the exact tested
commit, no open safety finding).

### 8.0 Order

```mermaid
flowchart LR
    subgraph program["2026-11-17 program: done on feat/aios-general-os, not in main"]
        DOCS
        SAFETY["SAFETY: I-4, I-5, I-9, I-3"] --> EFFECTS["EFFECTS: C1.1 → C1.2 / C1.3 → C1.5"]
        NAV
        STUDIO --> THEATER
        CONSOLE
    end
    program --> INT["8.2 Integration: merged, whole suite, four reviews, high findings fixed (0139db7)"]
    INT --> REVIEW["8.1 REVIEW: the mediums and lows left open"]
    INT --> MERGE{"Ahmad: merge into main?"}
    REVIEW --> MERGE
    MERGE --> REFACTOR["REFACTOR branch (ADR-0003 or the RC1 plan: Ahmad's word)"]
    MERGE --> LIVE["8.3 Live acceptance (Ahmad at the machine, RC1 checklist)"]
    MERGE --> PC["8.4 Phase C: C1.4, I-8, I-2, I-6, I-7, then C2–C5 and the RFC units"]
    PC --> GAPS["8.5 Earlier-phase gaps · 8.6 security follow-ups · 8.7 engineering"]
    LIVE --> GAPS
    INT --> DOCSCLEAN["8.8 Docs cleanup (integrator)"]
    MERGE -.-> DEF["8.9 Deferred: only on Ahmad's word"]
```

### 8.1 The 2026-11-17 program (done on the integration branch)

From [aios/GENERAL_OS_DESIGN.md](aios/GENERAL_OS_DESIGN.md) §1–§8; each workstream on `aios/<name>` in
`.claude/worktrees/aios-<name>`, merged into `feat/aios-general-os` (§2.1); no push, merge into `main` or PR; tests on
fakes only. Every agent subtask below is Done on `feat/aios-general-os` (not in main) (the "Who" cell names its commits); the live
subtasks and the review's open items remain.

| Id | Subtask | Acceptance criteria | Depends on | Who |
|---|---|---|---|---|
| **DOCS** (merge `d0c1ace`) | | | | |
| DOCS-1 | `docs/AIOS_MASTER.md`: every document summarised, every requirement with a status, this work breakdown | Nine sections; statuses from git; every relative link resolves; gate exit 0 | — | Agent: done (`1a24606`, `e512f72`, `40379b3`, `cfd5f12`) |
| DOCS-2 | A "Start here" line near the top of `README.md` | One line; no other README change | DOCS-1 | Agent: done (`40379b3`; moved below the first sentence in `85eeebe`, which `tests/test_m6.py` reads) |
| DOCS-3 | Review the master's statuses | A sample of rows per sub-section checked against code and tests; corrections taken | DOCS-1 | Reviewer: done (architecture review M3: 39 claims checked, 1 wrong, 22 stale) |
| DOCS-4 | Keep it current at integration | §3 counts re-measured; SAFETY/EFFECTS/NAV/STUDIO/THEATER/CONSOLE rows (§4.8, §4.10) updated; §7 refreshed | 8.2 | Agent: done on `aios/docs-refresh` (this refresh, from `0139db7`; to be merged into the integration branch) |
| **SAFETY** (C1 §5.3, §9 Q6; each its own reviewed commit series; merge `2ec8477`) | | | | |
| I-4 | `propose_fix` sends exactly the bound, approved project | A failing test where the last test run's project differs from the approved one; after the fix only the approved project is sent or the step refuses; mutation caught | I-1 (merged) | Agent: done (`5da6e1c`, `e38329f`) |
| I-5 | Task commands during dictation need her name ("cancel the task", "continue the plan", "long task …") | Without the name they are typed as text; with it they act; tests for each phrase | I-4 order | Agent: done (`88010fc`, `8515d28`; typed even with her name, D1); review fix `e3b6e64` (paused writing) |
| I-9 | Every planned step is taken through the runtime's gate (`ptt.py:324`, `1377-1387`) | No actor branch runs a planned step outside `policy.gate`; ratchet test | Ahmad's I-9 scope (decided 2026-11-16) | Agent: done (`430c6fc`, `fd800f6`) |
| I-3 | One operation, one tier on every path ("click close" vs "close this window"; Ctrl+Z; cancelling a schedule) | A test per pair asserting the same tier and approval | I-9 order | Agent: done (`259826e`, `2bc3e1f`); schedule cancel, the writer's undo and "scratch that" left for Ahmad (D4–D6) |
| **EFFECTS** (C1 §6, §7; RFC-01 §11; merge `fb898c3`) | | | | |
| C1.1 | `authz.EffectKind` and `CONTRACT_SCHEMA` 1 in a standard-library leaf; `effects` on all 146 with no default; `stores` becomes `memory`; conformance test; audit keys | Every capability declares effects; a read declares the empty set; the leaf imports nothing from `voice_os` (ADR-0005); audit records carry `effects`, `contract_schema` | I-4, I-5, I-9, I-3 | Agent: done (`c1fc74e`; the 14 new capabilities declared at the merge) |
| C1.2 | `category`, `rollback`, `reversible` required; `CONTRACT_SCHEMA` 2; `step_tier` in the audit | Conformance test extended; no default values | C1.1 | Agent: done (`a8fb805`) |
| C1.3 | The owner table (10 asking actions) failing closed in every mode; a held table of the 60 paths outside the runtime; the T5 ratchet | An unknown owner action is refused at build time and at run time | C1.1 | Agent: done (`7a667d1`); the lease literal is RV-4 |
| C1.5 | The gate checks the contracts: conformance, owner table, T5, audit keys; docs | `scripts/gate.py` fails a branch that breaks any of them | C1.1–C1.3, `devgate` (#47) | Agent: done (`0874871`, `34a516c`) |
| **NAV** (design §6; merge `5bf643f`) | | | | |
| NAV-1 | Editor extensions: list, describe, settings (with current values), commands; VS Code, VSCodium, Cursor folders | Tier 0, effects empty; manifests are data; tests on fake extension folders under `tmp_path` | — | Agent: done (`79e1339`; the VSCodium and Cursor paths unverified, neither installed) |
| NAV-2 | Open an extension's page or the settings UI in the editor | Tier 1 keys into the editor window, using `voice_os.editor`'s window checks | NAV-1 | Agent: done (`79e1339`, `949800d`) |
| NAV-3 | Change an editor setting | Tier 2; preview names key and value; refused when `settings.json` has comments or is not plain JSON; backup through `filejournal`; verify by reading back | NAV-1 | Agent: done (`79e1339`); agent and security settings refused, honest "may have changed" (`7df8322`) |
| NAV-4 | Read OS settings through `xfconf-query` and `gsettings` (theme, icons, font, keyboard, brightness, night light, notifications, default browser) | Tier 0; tests with a fake runner | — | Agent: done (`79e1339`) |
| NAV-5 | Change an OS setting from an allow-list | Tier 2; preview old and new; read-back verify; undo record; security, network, power-off, user and package settings refused | NAV-4 | Agent: done (`79e1339`; presentation mode read only since `7df8322`) |
| NAV-L | Live: one editor setting and one OS setting changed and undone at the machine | MANUAL-PENDING with numbered steps | NAV-3, NAV-5 merged | Ahmad: Manual-pending (§6.3 #44, #45) |
| **STUDIO** (design §4; merge `d54bebb`) | | | | |
| ST-1 | `analyze`: Python `ast` imports, classes, functions, entry points; JS/TS imports; components; layers by longest path after Tarjan SCC condensation; external dependencies | Deterministic snapshot of a fixture repository; skips `.git`, `.venv`, binaries, files over 1 MiB | — | Agent: done (`6d4d367`, `883708f`) |
| ST-2 | `sequences`: bounded depth-first call walks from each entry point | Steps per component; bounded depth | ST-1 | Agent: done (`6d4d367`) |
| ST-3 | `history`: versions sampled with `git rev-list --first-parent`, files read with `ls-tree`/`cat-file --batch` | The working tree is never touched; a non-git folder gives one version | ST-1 | Agent: done (`6d4d367`; every git call hardened in `484db2d`) |
| ST-4 | `diagrams`: Mermaid text; SVG layered drawing (Sugiyama: longest-path layers, barycentre sweeps) and sequence SVG | All text escaped; snapshot tests of the SVG | ST-1, ST-2 | Agent: done (`6d4d367`) |
| ST-5 | `store` and `diff`: `aios.design/1` snapshots in `state/studio/<slug>/`, index, diff of two versions | Added/removed components, modules, dependencies; size changes | ST-3 | Agent: done (`6d4d367`) |
| ST-6 | Console app (`NAME = "studio"`) routes and UI; CLI `voice-os studio <path>` with a self-contained HTML report | A path must be an existing directory under home; "Watch this version" opens the Theater | ST-4, ST-5, CON-4 | Agent: done (`6d4d367`, `2afc691`; the git folder must be under home too, `484db2d`; no token in links, `6907ca3`) |
| **THEATER** (design §5; merge `11a157f`) | | | | |
| TH-1 | `lifecycle`: 20 quarters over software, hardware and operations from the versions' growth (least squares on log size) | Labelled a projection, never fact; deterministic from a seed | ST-5 | Agent: done (`ec050e3`) |
| TH-2 | `company`: fictional name, city, office and roster (coding, general and staff agents) | No real company, person, product or brand | — | Agent: done (`ec050e3`) |
| TH-3 | `episode` (`aios.episode/1`): about 60 minutes of timed events on a fictional desktop (files, browser tabs, editor with real excerpts from git, extensions panel, terminal tests, chat, settings, commit, dashboard) with plain captions | Persona changes the mix; deterministic from seed and design | TH-1, TH-2 | Agent: done (`ec050e3`, `73a38e8`; sub-folder projects read from git, `484db2d`) |
| TH-4 | `store`: episodes kept as memories in `state/theater/memories/`; list, load, delete by id | Deletes only Theater's own files | TH-3 | Agent: done (`ec050e3`; index under a file lock, `cea2fba`) |
| TH-5 | Console app and player (room in CSS/SVG, scrubber, 1×–300×, captions, gallery, lifecycle strip); CLI `voice-os theater` | Plays an episode offline; no network or CDN | TH-4, CON-4 | Agent: done (`ec050e3`; the console's token key, `6907ca3`; Studio → Theater test, `0139db7`) |
| **CONSOLE** (design §3; merge `1f1faee`) | | | | |
| CON-1 | Server on `127.0.0.1` with a per-run token, Host check, GET only, no CORS, CSP `default-src 'self'`, `nosniff`, contained static paths | Tests for each refusal (wrong token, Host, method, `..`, symlink out) | — | Agent: done (`97102f8`; at most 32 connections, `cea2fba`) |
| CON-2 | Live page: SSE following `state/audit.jsonl` and `panel.log`, recent history, filters; one voice → action → effect trace per record | Private records shown as kept (lengths) | CON-1 | Agent: done (`97102f8`, `ef8ea24`) |
| CON-3 | Dashboard: actions per hour, verified rate, tiers, approvals, top capabilities, failures, catalogue, memory log | `tasks.sqlite3` opened read-only (`mode=ro`, private copy if busy) | CON-1 | Agent: done (`97102f8`, `8035015`) |
| CON-4 | Apps (`voice_os.console.apps.APPS`): `NAME`, `TITLE`, `STATIC`, `ROUTES` | A module that fails to import is shown unavailable, never crashes the console | CON-1 | Agent: done (`97102f8`; `routes_for(state)`, `5ec053a`) |
| CON-5 | CLI `voice-os console [--port N] [--no-open]` | Prints the URL; Ctrl+C stops it; never started at login | CON-1 | Agent: done (`97102f8`; the browser opened through a private launch file, `cea2fba`) |
| CON-6 | Stretch: the spoken "open the console" (tier 1, effects `spawn`) | Same server on a thread in the running process | CON-5, C1.1 | Agent: done (`9ffe96a`) |
| CON-L | Live: open the console beside the running app, say a command, see its trace | MANUAL-PENDING | 8.2 | Ahmad: Manual-pending (§6.3 #46) |
| **REVIEW** (the four reviews of `fb898c3`, 2026-11-18: what their fixes left open) | | | | |
| RV-1 | I-5 addendum: unnamed "compose …" during Mousepad dictation sends the words to the configured, cloud-first model chain with no question and types the reply | Written into I-5's write-up on the integration branch (`5d8a528`, after this refresh's base); decided with I-2, e.g. compose only with her name while dictating | I-2 | Ahmad, Agent (review-auth 2) |
| RV-2 | I-3 addendum: "clear this field" (and replace) during dictation deletes the person's own text at tier 1, while BackSpace said as a key is tier 2 | Written into I-3's write-up (`5d8a528`); recommended tier 2 ("Say approve to clear this field."), with the test-held row `field-dictation-edit` raised | Ahmad's word | Ahmad, Agent (review-auth 3) |
| RV-3 | Effect declarations against authz's own definitions: `reversible` "yes" on searches whose words leave the machine; `pointer` missing on `open_extension_page`, `open_editor_settings`; `clipboard` on `submit_form`; `spawn` on `list_os_settings`, `read_os_setting` (also NAV's record against the code, arch L9); `spawn` over-declared on `focus_application`, whose rollback `key_action` is no undo | Rows corrected; a conformance test that walks each run function's calls (AST) and fails on an undeclared kind | — | Agent (review-auth 4, review-arch L9) |
| RV-4 | The lease's tier is a literal: `approvals.py:187` refuses any lease grant whose tier is not 2, while the lease question asks at `OWNER_TIERS[("actor", "lease")]`; raising that entry would make the approved fix job raise `ValueError` instead of a spoken refusal | `Broker.open_lease` compares with `owner_tier("actor", "lease")`. The C1 ratchet pins who may read the owner table (`READERS` in `tests/test_c1_owners.py`) and keeps `approvals` out, so the same reviewed change adds `approvals:Broker.open_lease` there | — | Agent (review-auth 5) |
| RV-5 | NAV lows: a key added to a CRLF `settings.json` gets "\n"; a BOM or an empty file refused with the wrong reason; "Remote - SSH"'s page never confirmed (title cut at " - "); a keybinding chord starting with Ctrl+, not seen as a rebind; the undo preview does not name the editor; undo stuck once the newest change was reverted by hand; a `settings.json` backup per change never pruned; a FIFO manifest reported as a link | A test per item | — | Agent (review-nav 5) |
| RV-6 | Web lows the fixes did not cover: a Theater address with project and version generates, and so writes, a memory on every load with no question; Studio analyses run on the request thread, inside Voice OS in the embedded console, and cannot be cancelled (arch L4); the dashboard reads the whole audit log per request (arch L1) and `tail` is quadratic (arch L2) | Ask before generating from an address; analyses in a child process or capped; a record generator with an (inode, size) cache; `tail` over a block list | — | Agent (review-web 5, 7) |
| RV-7 | Architecture lows: L3 a closed tab holds one of the 8 live-stream slots for up to about 30 s; L5 Studio snapshots never pruned; L6 web plumbing (`Handler`, JSON replies, `_guarded`, slug and commit patterns) written in each package and drifted (the git runner and the token key are now one, `484db2d`, `6907ca3`); L7 errors hidden (the Theater logs nothing; internal KeyError/ValueError answered as 404/400); L8 `voice-os studio` lacks `--state`/`--quiet`, and the Theater takes `--project-slug` where design §5 says `--project`; L10 an unused `body_imports`, two docstrings that say what the code does not, `LongTasks.cancel_task` reaching the Actor's private members, ~190-character contract lines | One small change each; a failing test first where behaviour changes | — | Agent (review-arch L3, L5–L8, L10) |
| RV-8 | C1 has no effect kind for "a desktop setting changed": `set_os_setting` and `undo_os_setting` declare `{spawn, file_write}` (NAV open issue 1) | A new kind, or this reading kept | — | Ahmad |

### 8.2 Integration and merge

| Id | Subtask | Acceptance criteria | Depends on | Who |
|---|---|---|---|---|
| INT-1 | Merge the workstreams onto `feat/aios-general-os` in the order DOCS, SAFETY, EFFECTS, NAV, STUDIO, THEATER, CONSOLE | Each merge followed by the gate; EFFECTS declares the effect kinds the other workstreams listed in their decisions files | 8.1 | Integrator: done, in the order DOCS, STUDIO, THEATER, CONSOLE, NAV, SAFETY, EFFECTS (SAFETY and EFFECTS finished last; SAFETY still before EFFECTS; integrator decision 1); the 14 new capabilities declared at the EFFECTS merge |
| INT-2 | The whole suite, `mypy --strict`, `ruff`, catalogue on the integrated head | 0 failed, recorded in a testlog entry | INT-1 | Integrator: done (3110 passed, 0 failed, 8971 subtests at `fb898c3`, [log.d testlog](log.d/2026-11-18-aios-general-os.testlog.md); 3126 passed, 0 failed, 9013 subtests at `0139db7`, `state/backups/program/aios-2026-11-17/suite-0139db7.txt`, not yet in a testlog entry) |
| INT-3 | An independent review of the integrated branch; findings fixed test-first | Approve | INT-2 | Reviewers, Agent: done (four reviews of `fb898c3`; the high findings and most mediums fixed in `7df8322`, `484db2d`, `6907ca3`, `e3b6e64`, `cea2fba`, `0139db7`; §2.1); open items in §8.1 RV-1..RV-8; no re-review of `0139db7` recorded |
| INT-4 | Ahmad's word to merge into `main` as one piece (or as one PR per workstream, C1 §6) | His decision recorded | INT-3 | Ahmad |
| INT-5 | Collect the batch logs and refresh STATUS (8.8 K-1) | Gate `--strict-logs` passes | INT-4 | Integrator |
| INT-6 | RC1 papers (Ahmad's RC1 plan, Phase 7): human-acceptance checklist, rollback, RC1 report, capability matrix | Each a document on the branch | INT-3 | Integrator: checklist and rollback done (`940e147`); the RC1 report and the capability matrix not written |
| REF-1 | REFACTOR: `git mv` into `core`, `speech`, `desktop`, `browser`, `files`, `dev`, `memory`, `packs`, `ui`, `console`, `studio`, `theater`; imports rewritten mechanically | Suite green before and after; tested document paths unchanged; on its own branch, with a new ADR | INT-4; Ahmad's word (ADR-0003, or his RC1 plan's Phase 6 as integrator decision 9 reads it) | Agent, Ahmad: not started |

### 8.3 Live acceptance backlog (Ahmad at the machine)

Every check is in §6.3 with the document that has its steps. Suggested sittings, each recorded through
`scripts/acceptance_guide.py` (microphone steps) or the status table of
[HARDWARE_ACCEPTANCE_CHECKLIST](HARDWARE_ACCEPTANCE_CHECKLIST.md); a failing check becomes an agent batch.

| Id | Sitting | §6.3 rows | Acceptance | Depends on |
|---|---|---|---|---|
| L-0 | Setup: current build, one instance, back up `state/context.sqlite3` and `state/tasks.sqlite3`, throwaway windows and pages | — | Checklist §0 done | Ahmad closes the running app when asked |
| L-1 | I-1 cloud disclosure (push-to-talk only); then decide whether hands-free goes back on | #26 | 3 (or 4, PR #63) checks recorded | PR #63 optional |
| L-2 | Microphone and Layla: the guided microphone steps, Layla's voice and wakes, direct commands, hands-free tier 3, the read-only window | #1, #4–#7 | Each answer recorded by Ahmad | L-1 |
| L-3 | Desktop safety: HW-4.1..4.10, the M8.1 target checks (HW-5.x), tier spot checks, quit and force quit | #9, #10, #12, #13 | Each pass/fail recorded | L-0 |
| L-4 | Firefox and the Bridge: pair, P7-1..4, the 20 live trials, add-on 0.2.2 behaviour, navigation proof, install prompt | #14–#18 | Pairing works; trials 20/20 or failures filed | L-0 |
| L-5 | Forms and sending; dictation into agent boxes | #21–#23 | Previews and "approve submit" as written | L-4 |
| L-6 | Coding agents: one read-only Codex and one Claude Code job, cancel, a two-step pipeline, the Codex hooks check | #24, #25 | Needs Ahmad's word for the paid calls | L-0 |
| L-7 | Cloud and models: DeepSeek route, cloud route consent, autopilot with a key, `plan_eval` | #27–#30 | Usage lines in `state/logs/model-usage.jsonl` | L-1 |
| L-8 | Memory, files, autopilot, long tasks, supervision, schedules, perception | #31–#38 | As written per row | L-0 |
| L-9 | Benchmark live (T12), idle/peak RSS and CPU, Stop latency, the two-hour soak | #39–#41 | Numbers recorded in a testlog; Stop under 500 ms | L-2, L-3 |
| L-10 | The older checklist steps (MANUAL-ACCEPTANCE 1–121, Test A and E) | #2, #3, #8, #11, #19, #20 | Re-run or retire each, by Ahmad's choice | — |
| L-11 | RC1 of the 2026-11-17 program, on the RC1 build: the SAFETY fixes, paused writing, desktop and editor settings, the console, Studio and Theater (with the older checks the [RC1 checklist](aios/RC1_ACCEPTANCE_CHECKLIST.md) folds in: #1, #9, #14, #26, #33, #41) | #42–#47 | Each step PASS or FAIL in `log.d/<date>-rc1-acceptance.testlog.md`; RC1 is not ready while a step of its sections 1–6 fails | L-0 (its §0: back up, hands-free off until its §1) |

### 8.4 Phase C continuation (after the 2026-11-17 program)

The five critical fixes (I-1 in `main`; I-3, I-4, I-5, I-9 on `feat/aios-general-os`) and C1.1–C1.3, C1.5 are done;
what follows depends on them being merged into `main`.

| Id | Subtask | Acceptance criteria | Depends on | Who |
|---|---|---|---|---|
| N5 | Merge PR #64 (the choice reply derives from what was actually sent) | Ahmad's word | — | Ahmad |
| I-8 | Five memory forgets and `discard_change` need explicit approval | Failing tests first; the tier per C1's matrix | the five fixes | Agent |
| I-2 | Remote processing of the person's own words made visible and policy-controlled (free answer, compose, write into a field, autopilot planning) | Same "ask" shape as I-1, or Ahmad's other choice | the five; Ahmad's choice of how to ask | Agent, Ahmad |
| I-6 | Reads that act or keep classified and governed (`list_here` Ctrl+L, `recall_context` expiry, clipboard round trips) | Declared effects match behaviour; tests | C1.1 | Agent |
| I-7 | One privacy rule for the same words (`read_report` private) | Audit keeps lengths only | the five | Agent |
| C1-S | The 11 smaller items of C1 §5.3 (`pip list --outdated` at tier 0 in read-only, `explain_with_claude` ignoring `cloud_files no`, overclaimed `verify_level`, …) | One small PR each | Ahmad decides each | Ahmad, Agent |
| C1.4 | `argspec` typed input schemas, one family per PR; `CONTRACT_SCHEMA` 3 | Every capability's arguments typed (kinds, lengths, choices) | C1.2 | Agent |
| C2 | Execution lifecycle: the directive's states on `lifecycle_states.State`; RFC-01 A1–A3 | Lifecycle adopted in runtime and orchestrator (GIOS unit 10) | C1; RFC-01 implementation approval | Agent, Ahmad |
| C3 | Recovery and persistence: a spoken undo from `rollback`, `move_download` undo on the journal, D-3 | Undo survives a restart | C1.2 | Agent |
| C4 | Browser reliability: Bridge pairing and reconnection, window and tab targeting; the Bridge proves its token (HMAC over a nonce, NFR-002.3); the add-on stops trusting any listener | Tests on fakes; live pairing | L-4 | Agent, Ahmad |
| C5 | Autopilot only through registered capabilities and owner actions (actor-only steps become capabilities: REQ-P8-002.2) | No plan refused for actor-only steps; none bypasses the gate | C1, C2 | Agent |
| RFC-01 | The gateway units A1–A10 (`authorise`, grants, deny by default, AST ratchets, effect guard); the listen path through it (D14) | Each unit its own PR | Ahmad: implementation approval and RFC-01 Q1, Q4, Q5 | Agent, Ahmad |
| RFC-02 | `QuotedData` units U0–U8; fixes F3–F5 and `unescaped-quoted-data-delimiters` | Every model prompt built from typed data | Ahmad: approval and RFC-02 Q1–Q5 | Agent, Ahmad |
| RFC-03 | Typed configuration C0–C4; RFC-03 Q2's change (a misspelt consent value means private: `report.py:81-83`) | Unknown keys reported, never silently defaulted | Ahmad: approval and RFC-03 Q3–Q6 | Agent, Ahmad |
| D1 / U8 | One audit-writing interface; audit rotation and a correlation id | One writer; rotation tested | D1 final (2026-11-14) | Agent |

### 8.5 Product gaps from earlier phases

| Id | Subtask | Acceptance criteria | Source rows | Who |
|---|---|---|---|---|
| G-1 | Hear Stop and supervision while a step runs | A spoken stop mid-step ends it within 500 ms; live check | SPEC-M1.5, §4.4, REQ-P8-003.1 | Agent, Ahmad (live) |
| G-2 | Refuse negated requests ("… not to modify the code") | Plan-level refusal; tests | REQ-P7-006.2, REQ-P8-002.7 | Agent |
| G-3 | Guard tier-2 approvals against mishearings ("approved", "do not approve") | Speech safety suite: zero approval bypasses | REQ-P7-006.4, SEC-07, P7-SPEECH-1 | Agent |
| G-4 | Phase 8 residuals: accessibility-tree interaction (task 4); relevance ranking (task 11); reopen the produced URL after a restart or a Firefox crash; verify with its own time limit; audit `plan_id`, grant digest, before/after; retention from last use; "explain this step"; the listening indicator | One slice each, test-first | §4.3 Partial/Open rows | Agent |
| G-5 | Phase 9: region signatures; `run_click` uses the fused elements with freshness | Small changes detected; one lookup | P9-3, P9-4, BL-4 | Agent |
| G-6 | Phase 10: resume a pipeline step cut by a restart; routing progress and error classes | Restart test | P10-2, P10-3 | Agent |
| G-7 | Phase 12: "half past", schedules inside a sentence, editing, a recurring download trigger | Parser tests | P12-3 | Agent |
| G-8 | Save verification for Mousepad titles and VS Code's in-window dialogs | Tests per editor | REQ-P7-004 | Agent |
| G-9 | SPEC gaps: resume tailoring to a job description (facts vs suggestions); field character limits; payment and identity fields as high risk; speaker device detection; barge-in; speech rate setting; Settings for provider and roots | One slice each | SPEC-§8.4, §8.5, §8.2, §4.5–§4.7, §12.2 | Agent |
| G-10 | Coding agents that write: one worktree per job, apply at tier 3 after tests and a diff | Deferred until Ahmad asks | FUT-13 | Ahmad, Agent |

### 8.6 Security follow-ups

| Id | Subtask | Acceptance criteria | Source | Who |
|---|---|---|---|---|
| S-1 | Click words: "Continue"/"Next" beside "Pay now"; destroy, withdraw, wire, purge, drop table, add card … | Tier 3 with tests | PR23-F1, F2 | Agent |
| S-2 | Secret shapes: plural names with unquoted values; Unicode look-alike labels | Withheld on every route | PR23-F3, F4 | Agent |
| S-3 | Forms: two submit buttons with a voice route; the hidden-tab guard for every role; the ask names the button | Tests | PR23-F6–F8 | Agent |
| S-4 | Runner deny-list (`.coveragerc`, `sitecustomize.py`, Justfile, Taskfile, Gradle, Maven); exact target names | Tests | PR23-F10, F11 | Agent |
| S-5 | Agent-job hardening: memory headroom, `--safe-mode`, `GIT_OPTIONAL_LOCKS`, unsafe folder names, a named cancel, done notices; agent answers not stored raw | Tests; live job (L-6) | audit (agents), `raw-agent-output-at-rest` | Agent |
| S-6 | An OS-level boundary for agent jobs and for processes that change group or session | A design for Ahmad first | GIOS-A-D17, D18 | Agent, Ahmad |
| S-7 | The Bridge's lifecycle visible (connected or not); a second instance and the port | Status shown; tests | `bridge-lifecycle-invisible`, C8 | Agent |
| S-8 | A dependency audit and a new history credential scan (before the repository is public) | Reports recorded | SR-1101-7, P7-SEC-scan | Ahmad (installs), Agent |

### 8.7 Engineering and repository hygiene

| Id | Subtask | Acceptance criteria | Depends on | Who |
|---|---|---|---|---|
| E-1 | CI that runs the gate and the suite | A workflow on GitHub (a new service) | Ahmad's word | Ahmad, Agent |
| E-2 | Coverage measurement | `coverage` installed (a gate) | Ahmad's word | Ahmad, Agent |
| E-3 | One version string (`__init__` 1.0.0 vs `pyproject` 0.1.0); tags and a changelog | Consistent; a release note | — | Agent |
| E-4 | Shrink `ptt.py` (the hub, at its 1,943-line budget in main, 1,882 on the branch) and `autopilot.py` by moving code out | Budgets lowered as they shrink | ADR-0002 | Agent |
| E-5 | Close the PRs #29–#42 left from 2026-11-11; delete merged branches and finished worktrees (118 on 2026-11-18) | Nothing unmerged lost (`git cherry` first) | Ahmad's word | Ahmad |
| E-6 | Remove old `state/debug/*.png`, the 1.8 GB of test material under `state/` | Ahmad deletes or approves | — | Ahmad |

### 8.8 Docs cleanup

Proposals from §9's overlaps; nothing is moved without checking the paths tests and code cite.

| Id | Subtask | Acceptance criteria | Who |
|---|---|---|---|
| K-1 | `scripts/gate.py --integrator --collect` for the 19 batches (2026-11-11 to 16) and the program's nine on `feat/aios-general-os` (the seven `aios-*` workstreams, `aios-general-os`, and this refresh's `aios-docs-refresh`), STATUS.md rewritten from `status.d/` (under 80 lines), folded `status.d/` files removed | Collect markers present; `--strict-logs` passes | Integrator |
| K-2 | README's status paragraph and CLAUDE.md's phase line point to this document and STATUS instead of stating status | One line each | Integrator, Ahmad (CLAUDE.md) |
| K-3 | KNOWN_LIMITS refreshed from §6 (C0 §3, UNRESOLVED_AND_DEBT); other lists link to it | No limit listed that a PR removed | Agent |
| K-4 | HARDWARE_ACCEPTANCE_CHECKLIST: cover MANUAL-ACCEPTANCE, AUTONOMY's manual checks and I-1 §10; un-block HW-5.x; reword the pause check | One checklist for every live check | Agent |
| K-5 | SPEC amended for the accepted exceptions (wake-word order, add-on tier, X11 prompt click, small Vosk model, `file://` fixtures, daily profile) | Each with Ahmad's word | Ahmad, Agent |
| K-6 | A traceability matrix generated from code (as CAPABILITIES.md is), or TRACEABILITY marked historical | No stale "current" matrix | Agent |
| K-7 | Stale headers fixed: GIOS phase-a/b READMEs, phase-b ROADMAP rows, SECURITY_BOUNDARY_MAP §5, architecture/security.md, PROGRAM_PHASES_8_12 PR numbers | Each matches git | Agent |
| K-8 | Closed reports and mission logs moved to `history/` with rows in history/README.md; ROBOT_PROGRAM_DESIGN to its own repo; `.grok/GROK.md` a pointer to AGENTS.md | Only paths nothing cites; Ahmad's word | Ahmad, Agent |

### 8.9 Deferred (only on Ahmad's word)

| Item | Why deferred | Source |
|---|---|---|
| The inbox build specification (phases 0–15) in `~/Desktop/aios`; its phase 0 gate (Ollama, 8 GiB swap, `v0.1.0`) | CLAUDE.md: not from this tree; installs and sudo are gates | §4.7 |
| Inbox phases 16–25: research engine, lab notebook, communications, self-improvement, wearables, embodied agent, red team, household mode, wellbeing, plugin SDK | Their own activation conditions (devices, v1.0, months of logs) | §4.7 P16–P25 |
| Inbox phase 7 gateway and Android client; nightly backups | A new listener or service is a gate | INBOX-P7, P11.1 |
| A local vision model (FUT-6); cross-device approvals (FUT-14); ROS 2 / robot adapters (FUT-15) | A model download, a new listener, a separate program | §4.4 |
| Provider quality by `plan_eval` (DET-LLM-007) | Paid calls need Ahmad's approval | §4.5 |
| CAP-0001..0005 drafts | For the separate `aios` repository | §4.5 |
| Wayland | X11 only by design so far | AUT-4 |

### 8.10 Ahmad's open decisions

Gathered once from §4.8, §4.9, §5, §2.1 and the sources they cite; each blocks or shapes work above.

- **Merges and the repository:** merging `feat/aios-general-os` into `main` (it is one branch with one merge commit
  per workstream, integrator decision 1, rather than one PR per C1 step, C1 §6) and pushing it; PRs #63 and #64; close
  or keep #29–#42; REFACTOR under ADR-0003 or as his RC1 plan's separate branch (integrator decision 9); branch and
  worktree clean-up (118 worktrees).
- **The 2026-11-17 program's overnight decisions, to confirm or change** (each file marks them "decided overnight, for
  Ahmad to confirm"): I-3 D1–D3 (close, quit, exit and save words ask; "close this tab" tier 2; the field's undo
  refused) and D4–D6 left unchanged (the writer's revision undo, cancelling a schedule, "scratch that"); I-4 D1–D3 and
  whether its question names the project; I-5 D1–D2 (typed even with her name; task commands only); I-9 D1–D3;
  EFFECTS 1–8 (window requests are `pointer`, what `spawn` and `file_write` cover, `send_message` as `cloud_send`,
  `owner_tier` 4 for an unlisted pair, the 60-path table); NAV's entries and its open issue 1 (§8.1 RV-8); STUDIO
  D1–D8; THEATER D1–D13; the CONSOLE entries; integrator decisions 1–9
  ([log.d](log.d/2026-11-18-aios-general-os.decisions.md)); and the review's two addenda (§8.1 RV-1, RV-2).
- **Safety scope:** I-9's scope is decided (2026-11-16: every planned step through the existing runtime gate; no
  gateway on the other paths); D2's open half (must the
  spoken tier-3 words name the action); C1's readings (the empty effect set and `reversible`, what counts as an
  "unknown action", contract keys for paths outside the runtime with D1, "I cannot do that." for an unknown owner
  question); C1's 11 smaller items and the `copy_selection` exception; when I-8, I-2, I-6, I-7 land relative to C1.
- **I-1 follow-ups:** the folder list with parentheses (the approved text has a colon); the theme picker's phrase;
  N5 (PR #64); when hands-free goes back on.
- **Tiers:** the add-on install at tier 3 or back to tier 2 (PR #41); force quit at tier 3 (`git revert 325a8e2` for
  tier 2); title-only page verification as "likely success" or UNCERTAIN; tier 2 for download destinations that cannot
  be read without the Bridge; "click ok" in a window whose words delete (tier 1 by words, tier 3 by number).
- **Cloud and models:** pin OpenRouter's hosts; one approval for a whole cloud "fix the failing tests" job;
  `cloud_choice_text`; the three `True` cloud-consent defaults (RFC-03 Q3); whether numeric usage metadata is private.
- **RFC questions (12 open):** RFC-01 Q1, Q4, Q5; RFC-02 Q1 (= RFC-03 Q1), Q2, Q3, Q4, Q5; RFC-03 Q3, Q4, Q5, Q6
  ([DECISIONS_NEEDED](gios/rfcs/DECISIONS_NEEDED.md)); and whether to approve the implementation of RFC-01..03.
- **Earlier follow-ups:** PR23 F9 (keep or withdraw `voice-os listen`), F12 (his own key chords); a spoken line for a
  refused task-store write; the long-task resume rule for ordinary tasks; schedules storing an ActionSpec.
- **Only Ahmad can do:** the earlyoom avoid list (sudo; commands in [SECURITY_REVIEW](SECURITY_REVIEW.md) §4);
  `chmod 700 state/`; rotate the API keys pasted into chats; file modes of the old live-desktop scripts; installs
  (`pip-audit`, `coverage`); CI; paid agent and model calls; the live acceptance of §8.3.

## 9. Document map

The map covers the 176 files under `docs/` at `0733483` (`main` `4cb28e9` plus the 2026-11-17 design), this document and its three batch files, and the four root files (AGENTS, CLAUDE, PROMPTS, README). By class at `0733483`: **current 68, log 53, historical 51, superseded 8** (then 69 current and 56 log with the DOCS batch). At the integration head `0139db7` there are 207 files under `docs/` (`git ls-tree -r HEAD docs`): the program added 27 more, the four I-n write-ups and the two RC1 papers (current) and 21 batch records (log), so **current 75, log 77, historical 51, superseded 8**; this refresh's three batch files come on top. Rows for them are in §9.5 and §9.6. Several rows group files of one kind. "Last change" is each file's last commit date. **(tested path: do not move)** marks paths that code hard-codes: the gate's logs (`DECISIONS.md`, `TESTLOG.md`, `STATUS.md`, `log.d/`, `status.d/` in `voice_os.devlogs`, exercised by `tests/test_gate.py`), `CAPABILITIES.md` (the gate's `catalog` check; `scripts/gate.py --fix` regenerates it), `reports/PHASE8_BENCHMARK.md` (read by `tests/test_benchmark.py`), and `README.md` plus `architecture/system-overview.md` (the files `voice_os.files` sends when it explains a project). **(cited by code)** marks docs that module or test docstrings name; moving one of those breaks a reference but not a test.
**Reading order for a newcomer, after this document:** [AGENTS.md](../AGENTS.md) → [README.md](../README.md) → [USER_GUIDE.md](USER_GUIDE.md) → [SPEC.md](SPEC.md) → [ARCHITECTURE.md](ARCHITECTURE.md) → [gios/phase-b/TARGET_ARCHITECTURE.md](gios/phase-b/TARGET_ARCHITECTURE.md) (with [adr/README.md](gios/phase-b/adr/README.md)) → [gios/phase-c/C0_BASELINE.md](gios/phase-c/C0_BASELINE.md) → [process/PS2_WORKFLOW.md](process/PS2_WORKFLOW.md). For where the work stands now, read `STATUS.md` together with `status.d/` (§9.6).

### 9.1 Entry points and standing rules (root)

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [AIOS_MASTER.md](AIOS_MASTER.md) | This document: the whole project in one place | current (new 2026-11-17; refreshed at the integration head 2026-11-18, branch `aios/docs-refresh`) | 2026-11-18 |
| [README.md](../README.md) | Front page: run, configure, uninstall; spoken commands by area; status paragraph dated 2026-11-08; on the branch a "Start here" line and "The console: dashboard and live log" | current (status paragraph stale) (tested path: do not move) | 2026-11-15 (2026-11-18 on the branch) |
| [AGENTS.md](../AGENTS.md) | Standing rules: session protocol, state files, gates, engineering, honesty, prohibitions, done | current (cited by code) | 2026-11-11 |
| [CLAUDE.md](../CLAUDE.md) | Claude's entry: follow AGENTS.md, resume from STATUS.md; still says Phase 7 is in progress | current (content stale) | 2026-11-06 |
| [PROMPTS.md](../PROMPTS.md) | Commands pasted into Grok for SPEC milestones M0–M7, each ending at a gate | historical | 2026-10-28 |

Tracked outside `docs/` and not counted in the 176:

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [docs-GIOS/README.md](../docs-GIOS/README.md), [1.md](../docs-GIOS/1.md), [2_adv.md](../docs-GIOS/2_adv.md), [AIOS-X_2031_50_Architecture_Diagrams.md](../docs-GIOS/AIOS-X_2031_50_Architecture_Diagrams.md) | Ahmad's AIOS-X 2031 direction: the directive, the design and 50 diagrams; proposals only | current (direction) | 2026-11-11 |
| [AIOS — Voice-First AI Operating Layer Build Specification.md](<../AIOS — Voice-First AI Operating Layer Build Specification.md>) | Deferred AIOS build spec, phases 0–15; CLAUDE.md keeps that run out of this tree | historical (dormant) | 2026-10-29 |
| [requirements/REQUIREMENTS.md](../requirements/REQUIREMENTS.md) | Original notes: voice in, action out; the microphone is the only input | historical | 2026-10-28 |
| [browser-extension/voice-os-bridge/README.md](../browser-extension/voice-os-bridge/README.md) | Firefox Bridge add-on: what it reports, and that it never clicks or types | current | 2026-11-11 |
| [.grok/GROK.md](../.grok/GROK.md) | Grok's older copy of AGENTS.md | superseded by AGENTS.md | 2026-10-28 |

### 9.2 Product, architecture and guides (docs/*.md top level, docs/architecture)

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [SPEC.md](SPEC.md) | Governing product spec: voice-first layer for Linux; architecture, milestones M0–M7, tests | current | 2026-10-28 |
| [USER_GUIDE.md](USER_GUIDE.md) | Start, speak, dictate, stop, approve, resume, troubleshoot; what you can say | current | 2026-11-16 |
| [CAPABILITIES.md](CAPABILITIES.md) | Every capability with its tier, arguments and phrases; generated from the registry; on the branch 160 with each one's contract (category, effects, reversible, rollback, schema) | current (generated) (tested path: do not move) | 2026-11-11 (2026-11-18 on the branch) |
| [ENV.md](ENV.md) | Machine facts from the M0 probes onward: OS, hardware, tools, browser, services | current (re-run before trusting) | 2026-10-31 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | As-built diagrams: components, pipeline, tiers, deployment, state; Phase 6–7 sections; on the branch §11 "Action contracts" (C1) | current (header at `663e4fa`) (cited by code) | 2026-11-15 (2026-11-18 on the branch) |
| [SYSTEM_DESIGN_HANDOFF.md](SYSTEM_DESIGN_HANDOFF.md) | Handoff for a coding agent: module map, contracts, state on disk, testing | current (§1 state is from 2026-11-02) | 2026-11-11 |
| [AUTONOMY.md](AUTONOMY.md) | Autopilot: one spoken goal becomes a checked plan; free planning models, cloud data | current (cited by code) | 2026-11-16 |
| [KNOWN_LIMITS.md](KNOWN_LIMITS.md) | Missing, partial and MANUAL-PENDING items, approvals needed, next milestones | current (written at `663e4fa`, stale) | 2026-11-11 |
| [MORNING.md](MORNING.md) | One-page setup and phrases for the morning of 2026-11-02 | historical (USER_GUIDE still links it) | 2026-11-01 |
| [process/PS2_WORKFLOW.md](process/PS2_WORKFLOW.md) | The development gate: PS2 control layer, per-batch entry files, the integrator's collect step; on the branch the `contracts` check (C1.5) | current (cited by code) | 2026-11-13 (2026-11-18 on the branch) |
| [phase7/agents.md](phase7/agents.md) | Codex and Claude Code as read-only jobs: command lines, jobs on disk, cancel | current | 2026-11-11 |
| [phase7/browser.md](phase7/browser.md) | Firefox Bridge, verified navigation, semantic targets; before and after Phase 7 | current | 2026-11-11 |
| [phase7/fileops.md](phase7/fileops.md) | Reversible file operations: plan, approval bound to the plan, journal, undo, recovery | current | 2026-11-11 |
| [phase7/memory.md](phase7/memory.md) | Persistent task context: "it" across restarts, remember and forget, limits | current (cited by code) | 2026-11-06 |
| [phase10/agent-pipelines.md](phase10/agent-pipelines.md) | Coding-agent pipelines: one job's answer quoted into the next; cancel, restart | current | 2026-11-11 |
| [architecture/system-overview.md](architecture/system-overview.md) | One-page overview: the loop as built, layer map, FR status table, page index | current (dated 2026-11-01) (tested path: do not move) | 2026-11-01 |
| [architecture/component-design.md](architecture/component-design.md) | Parts and interfaces at 44 modules and about 15,300 lines (2026-10-30) | superseded by [gios/phase-a/ARCHITECTURE_INVENTORY.md](gios/phase-a/ARCHITECTURE_INVENTORY.md) | 2026-10-30 |
| [architecture/data-flow.md](architecture/data-flow.md) | Data movement per workflow, and what is stored, as of 2026-10-30 | historical (newer: ARCHITECTURE.md §3, §13) | 2026-10-30 |
| [architecture/deployment.md](architecture/deployment.md) | Running, start at login, dependencies, VS Code accessibility, updates and rollback | historical (newer: README "Run", ARCHITECTURE.md §12) | 2026-10-30 |
| [architecture/development-roadmap.md](architecture/development-roadmap.md) | Phases 4.5–10, gates, Stage A–I tracking, ADRs, as of 2026-10-31 | superseded by [gios/phase-b/ROADMAP.md](gios/phase-b/ROADMAP.md) | 2026-10-31 |
| [architecture/memory.md](architecture/memory.md) | Three kinds of memory kept apart; the task context store; rules every store keeps | current | 2026-11-06 |
| [architecture/reliability.md](architecture/reliability.md) | The 2026-10-30 RAM incident, monitoring, failure modes, metrics | historical (same incident as PERFORMANCE_REPORT.md) | 2026-10-30 |
| [architecture/security.md](architecture/security.md) | The policy as code enforces it: boundaries, tiers, approvals, typing guard, secrets | current | 2026-11-11 |
| [architecture/task-orchestration.md](architecture/task-orchestration.md) | Utterance to steps, outcomes, task states, retries and cancellation, as built | current (target: gios/phase-b/EXECUTION_STATE_MACHINE.md) | 2026-11-10 |

### 9.3 Requirements and phase briefs

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) | Target-state SRS v2.0: 130 requirement IDs, acceptance tests A–P, §22 deliverables | current (the baseline of requirement IDs; proposed) | 2026-11-03 |
| [AIOS_NEXT_STEPS_REQUIREMENTS.md](AIOS_NEXT_STEPS_REQUIREMENTS.md) | Brief for Claude of 2026-10-31: Stages A–I, release gates, safety rules | historical (cited by code) | 2026-10-31 |
| [AIOS_REQUIREMENTS_PHASE7_8.md](AIOS_REQUIREMENTS_PHASE7_8.md) | Ahmad's requirements of 2026-11-07: Phase 7 defects, speech, browser; Phase 8 REQ-P8 and NFR | historical (cited by code) | 2026-11-07 |
| [PHASE8_REQUIREMENTS.md](PHASE8_REQUIREMENTS.md) | REQ-P8-001..006 and the NFRs refined into testable requirements | historical (Phase 8 built) (cited by code) | 2026-11-10 |
| [PHASE8_ARCHITECTURE.md](PHASE8_ARCHITECTURE.md) | Phase 8 decision record: three designs scored, design A chosen | historical ("not authorized" header predates the build) | 2026-11-10 |
| [PHASE8_ROADMAP.md](PHASE8_ROADMAP.md) | Phase 8 as 15 tasks: estimates, dependency order, milestones M8.1–M8.5 | historical | 2026-11-08 |
| [PROGRAM_PHASES_8_12.md](PROGRAM_PHASES_8_12.md) | Autonomous program for Phases 8–12: definition of done, limits, slice status | historical (closed 2026-11-11) (cited by code) | 2026-11-11 |
| [AIOS_FUTURE_ROADMAP.md](AIOS_FUTURE_ROADMAP.md) | Direction for Phase 9 perception and Phase 10 onward; nothing authorized | superseded by [../docs-GIOS/README.md](../docs-GIOS/README.md) and [gios/phase-b/ROADMAP.md](gios/phase-b/ROADMAP.md) | 2026-11-08 |
| [aios-requirements/README.md](aios-requirements/README.md) | Draft Phase 0 capabilities for the deferred AIOS build spec; not reviewed | historical (dormant draft) | 2026-10-29 |
| [CAP-0001](aios-requirements/P00-setup/CAP-0001-host-tier.md), [0002](aios-requirements/P00-setup/CAP-0002-owner-decisions.md), [0003](aios-requirements/P00-setup/CAP-0003-repository.md), [0004](aios-requirements/P00-setup/CAP-0004-model-runtime.md), [0005](aios-requirements/P00-setup/CAP-0005-phase-gate.md) | Draft Phase 0 capabilities: host tier, owner decisions, repository, model runtime, phase gate | historical (dormant drafts) | 2026-10-29 |

### 9.4 Acceptance, test plans and reports (incl. docs/reports)

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) | Every live check in five sittings (Bridge, mic, agent, safety, M8.1); none run yet | current (the one live checklist) | 2026-11-11 |
| [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md) | Twenty live checks (ten desktop tasks, ten UATs) and the phrase checks; all pending | current (a source the checklist links) | 2026-11-08 |
| [PHASE7_MICROPHONE_ACCEPTANCE.md](PHASE7_MICROPHONE_ACCEPTANCE.md) | MIC-06–12, Test I and the Phase 7 voice checks, with the evidence to keep | current (a source the checklist links) | 2026-11-11 |
| [PHASE8_M8_1_ACCEPTANCE.md](PHASE8_M8_1_ACCEPTANCE.md) | M8.1 human checks of bound steps and safe stop on real devices | current (a source the checklist links, HW-5) | 2026-11-08 |
| [PHASE7_BROWSER_TRIALS.md](PHASE7_BROWSER_TRIALS.md) | 20-trial "open the Nth result" benchmark: the simulated run passed, the live run pending | current (live run pending) | 2026-11-08 |
| [MANUAL-ACCEPTANCE.md](MANUAL-ACCEPTANCE.md) | Older MANUAL-PENDING checklist (features of 2026-10-28 to 11-02); the hardware checklist omits it | current (overlaps, see below) | 2026-11-11 |
| [TRACEABILITY.md](TRACEABILITY.md) | Requirement → code → test matrix for the detailed-requirements IDs, at `663e4fa` | current (stale; no newer matrix) | 2026-11-03 |
| [TEST_MATRIX.md](TEST_MATRIX.md) | Ten test categories against the report's seven, with gaps by risk, at `b6d6c64` | historical | 2026-11-08 |
| [ACCEPTANCE_REPORT.md](ACCEPTANCE_REPORT.md) | Three evidence kinds kept apart; integration-branch and 2026-11-01 records | historical | 2026-11-03 |
| [COMPLETION-AUDIT.md](COMPLETION-AUDIT.md) | SPEC §§8, 13–15 reconciled with code and tests on 2026-10-29 | historical | 2026-10-30 |
| [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) | Root cause of the lost session (memory), the changes, measurements of 2026-11-01 | historical | 2026-11-01 |
| [SECURITY_REVIEW.md](SECURITY_REVIEW.md) | Dependabot alerts, findings and controls of 2026-11-01; the cloud-model note | historical | 2026-11-01 |
| [PHASE7_ACCEPTANCE_MATRIX.md](PHASE7_ACCEPTANCE_MATRIX.md) | Phase 7 areas and REQ-P7-001..007, rated implemented / tested / live | historical | 2026-11-08 |
| [PHASE7_AUDIT_FINDINGS.md](PHASE7_AUDIT_FINDINGS.md) | Generated Phase 7 audit findings by area; the wave-1 rows are partly outdated | historical | 2026-11-08 |
| [PHASE7_FINAL_REPORT.md](PHASE7_FINAL_REPORT.md) | Phase 7 release-candidate report (2026-11-06), with a 2026-11-08 status on top | historical | 2026-11-11 |
| [PHASE7_INTEGRATION_REPORT.md](PHASE7_INTEGRATION_REPORT.md) | How Phase 7 reached `main`, PR by PR, with the suite results | historical | 2026-11-08 |
| [PHASE7_SECURITY_REVIEW.md](PHASE7_SECURITY_REVIEW.md) | Ten threat classes reviewed at `4b3efc8`; most "partly closed" | historical | 2026-11-08 |
| [PHASE7_SPEECH_RESULTS.md](PHASE7_SPEECH_RESULTS.md) | Synthetic Piper → Vosk speech results, safety failures, two methodology reviews | historical | 2026-11-08 |
| [PHASE8_M8_1_PROGRESS.md](PHASE8_M8_1_PROGRESS.md) | M8.1 part 2 progress, its verification and the second review's findings | historical | 2026-11-08 |
| [NEXT_DEVELOPMENT_BASELINE.md](NEXT_DEVELOPMENT_BASELINE.md) | Stage 0 baseline of the 2026-11-08 cycle: features, findings, tests, worktrees | superseded by [gios/phase-c/C0_BASELINE.md](gios/phase-c/C0_BASELINE.md) | 2026-11-08 |
| [reports/OVERNIGHT_2026-11-11_REPORT.md](reports/OVERNIGHT_2026-11-11_REPORT.md) | Night of 11-10/11: Layla, DeepSeek, open S1 fixes, M8.2, Phase 11 | historical | 2026-11-11 |
| [reports/PHASE8_BENCHMARK.md](reports/PHASE8_BENCHMARK.md) | 36 simulated end-to-end workflows; written by `scripts/benchmark.py --report` | current (generated) (tested path: do not move) | 2026-11-11 |
| [reports/PR23_FINAL_RELEASE_REPORT.md](reports/PR23_FINAL_RELEASE_REPORT.md) | PR #23 release decision: integration, QA, security, operations, human checklist | historical | 2026-11-10 |
| [reports/S2_SECURITY_2026-11-11_REPORT.md](reports/S2_SECURITY_2026-11-11_REPORT.md) | The 12 S2 security batches: evidence, what is MANUAL-PENDING, Ahmad's decisions | historical | 2026-11-11 |

### 9.5 GIOS (docs/gios/**) and the 2026-11-17 design (docs/aios)

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [gios/phase-a/README.md](gios/phase-a/README.md) | Phase A index: read-only survey of the repository for the AIOS-X directive | historical (stage done) | 2026-11-11 |
| [gios/phase-a/ARCHITECTURE_INVENTORY.md](gios/phase-a/ARCHITECTURE_INVENTORY.md) | Every module mapped onto the AIOS-X planes, with evidence, at `99666f5` | current (the newest inventory; a snapshot) | 2026-11-11 |
| [gios/phase-a/DEPENDENCY_GRAPH.md](gios/phase-a/DEPENDENCY_GRAPH.md) | Import graph of `src/voice_os`: layers, cycles, fan-in and fan-out, at `99666f5` | current (snapshot) | 2026-11-11 |
| [gios/phase-a/OWNERSHIP_AND_TESTS.md](gios/phase-a/OWNERSHIP_AND_TESTS.md) | Who wrote each module, the open branches, the test inventory by category | historical (snapshot) | 2026-11-11 |
| [gios/phase-a/SECURITY_BOUNDARY_MAP.md](gios/phase-a/SECURITY_BOUNDARY_MAP.md) | Where each security control is enforced, by file and line, at `99666f5` | current (the basis of SECURITY_MODEL) | 2026-11-11 |
| [gios/phase-a/UNRESOLVED_AND_DEBT.md](gios/phase-a/UNRESOLVED_AND_DEBT.md) | Unresolved work, compatibility constraints and technical debt at `99666f5` | historical (newer defect list: C0_BASELINE §3) | 2026-11-11 |
| [gios/phase-b/README.md](gios/phase-b/README.md) | Phase B index: specifications checked against the code at `5f3afbf` | current | 2026-11-11 |
| [gios/phase-b/TARGET_ARCHITECTURE.md](gios/phase-b/TARGET_ARCHITECTURE.md) | Target architecture, component by component: what exists and what it becomes | current | 2026-11-11 |
| [gios/phase-b/EXECUTION_STATE_MACHINE.md](gios/phase-b/EXECUTION_STATE_MACHINE.md) | One lifecycle vocabulary; observed transitions cited by line; spec of Phase C unit 1 | current (cited by code) | 2026-11-11 |
| [gios/phase-b/DATA_CONTRACTS.md](gios/phase-b/DATA_CONTRACTS.md) | The directive's 17 contracts: full spec where a unit uses one, else proposed | current | 2026-11-11 |
| [gios/phase-b/SECURITY_MODEL.md](gios/phase-b/SECURITY_MODEL.md) | Proposed: one authorisation decision and one QuotedData type | current | 2026-11-11 |
| [gios/phase-b/PARAMETER_SCHEMA.md](gios/phase-b/PARAMETER_SCHEMA.md) | Proposed typed parameter schema that reads today's config files unchanged | current | 2026-11-11 |
| [gios/phase-b/RECOVERY_MODEL.md](gios/phase-b/RECOVERY_MODEL.md) | Existing recovery stated as one model, mapped to directive §6–§7, with gaps | current | 2026-11-11 |
| [gios/phase-b/MIGRATION_STRATEGY.md](gios/phase-b/MIGRATION_STRATEGY.md) | How to reach the target from today's code without a rewrite, under the ADRs | current | 2026-11-11 |
| [gios/phase-b/ROADMAP.md](gios/phase-b/ROADMAP.md) | Five generations, re-based on the repository, with acceptance criteria and status | current | 2026-11-11 |
| [gios/phase-b/adr/README.md](gios/phase-b/adr/README.md) | ADR index with each status: accepted, accepted for a unit, or proposed | current | 2026-11-11 |
| ADRs [0001](gios/phase-b/adr/0001-types-land-with-real-callers.md), [0002](gios/phase-b/adr/0002-tighter-line-budgets.md), [0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md), [0004](gios/phase-b/adr/0004-one-lifecycle-vocabulary.md), [0005](gios/phase-b/adr/0005-new-contracts-are-leaf-modules.md), [0006](gios/phase-b/adr/0006-one-authorisation-decision.md), [0007](gios/phase-b/adr/0007-quoted-data-type.md), [0008](gios/phase-b/adr/0008-parameter-schema-reads-existing-files.md), [0009](gios/phase-b/adr/0009-persisted-formats-change-only-by-migration.md) | Types land with callers; tighter budgets; flat package; one lifecycle vocabulary; leaf contracts (accepted) · one authorisation decision; QuotedData; parameter schema (proposed) · one-way migrations (accepted) | current (each ADR's status in §4.8) | 2026-11-11 |
| [gios/phase-c/C0_BASELINE.md](gios/phase-c/C0_BASELINE.md) | Phase C baseline at `d57e031`: suite, gate, policy facts, existing defects, ratchet inputs | current (cited by code) | 2026-11-14 |
| [gios/phase-c/C1_ACTION_INVENTORY.md](gios/phase-c/C1_ACTION_INVENTORY.md) | Every capability, plus 60 acting paths outside the runtime, at `8fbc3bb` | current (input to the design) | 2026-11-16 |
| [gios/phase-c/C1_ACTION_REGISTRY.md](gios/phase-c/C1_ACTION_REGISTRY.md) | C1 action registry design, permission matrix, findings; approved on a condition | current | 2026-11-16 |
| [gios/phase-c/I1_CLOUD_DISCLOSURE.md](gios/phase-c/I1_CLOUD_DISCLOSURE.md) | I-1: ask before words or page text go to a cloud model; built (§11) | current (cited by code) | 2026-11-16 |
| [gios/phase-c/I3_EQUIVALENT_TIERS.md](gios/phase-c/I3_EQUIVALENT_TIERS.md) | I-3: the same operation at the same tier on every path; old behaviour, tests, the fix (§8), D1–D6 | current (branch only) | 2026-11-18 |
| [gios/phase-c/I4_PROJECT_BINDING.md](gios/phase-c/I4_PROJECT_BINDING.md) | I-4: a fix proposed only for the project its step is bound to | current (branch only) | 2026-11-17 |
| [gios/phase-c/I5_DICTATION_COMMANDS.md](gios/phase-c/I5_DICTATION_COMMANDS.md) | I-5: task commands are words to write while dictation is on; the leftover branches (§3) | current (branch only) | 2026-11-17 |
| [gios/phase-c/I9_PLANNED_STEPS.md](gios/phase-c/I9_PLANNED_STEPS.md) | I-9: every planned step through the runtime's gate; Ahmad's scope decision of 2026-11-16 | current (branch only) | 2026-11-17 |
| [gios/rfcs/README.md](gios/rfcs/README.md) | RFC index (design approved, implementation not), findings, open questions | current | 2026-11-14 |
| [gios/rfcs/RFC-01-unified-authorization-gateway.md](gios/rfcs/RFC-01-unified-authorization-gateway.md) | Unified authorisation gateway; amended 2026-11-16 for the C1 registry | current (Draft) | 2026-11-16 |
| [gios/rfcs/RFC-02-trusted-untrusted-data-types.md](gios/rfcs/RFC-02-trusted-untrusted-data-types.md) | Trusted and untrusted data types | current (Draft) | 2026-11-11 |
| [gios/rfcs/RFC-03-typed-versioned-configuration.md](gios/rfcs/RFC-03-typed-versioned-configuration.md) | Typed, versioned configuration, with secrets kept apart | current (Draft) | 2026-11-11 |
| [gios/rfcs/DECISIONS_NEEDED.md](gios/rfcs/DECISIONS_NEEDED.md) | Every open RFC question with a recommendation; four answers and D1–D2 confirmed 2026-11-14 | current | 2026-11-14 |
| [aios/GENERAL_OS_DESIGN.md](aios/GENERAL_OS_DESIGN.md) | Design for the 2026-11-17 program: console, studio, theater, navigation, effects, refactor, docs | current (built on `feat/aios-general-os` except the refactor; not merged) | 2026-11-17 |
| [aios/RC1_ACCEPTANCE_CHECKLIST.md](aios/RC1_ACCEPTANCE_CHECKLIST.md) | Ahmad's live RC1 sittings: microphone and hands-free, Bridge, settings, approvals, files, two hours, the new surfaces; every step MANUAL-PENDING | current (branch only; the program's live checklist) | 2026-11-18 |
| [aios/RC1_ROLLBACK.md](aios/RC1_ROLLBACK.md) | What RC1 writes outside the code and how to go back to `main` `4cb28e9` | current (branch only) | 2026-11-18 |

### 9.6 Logs and batch records (DECISIONS, TESTLOG, log.d, status.d)

Under PS2 ([process/PS2_WORKFLOW.md](process/PS2_WORKFLOW.md) §6, from PR #45 on), each batch writes its own `log.d/<date>-<batch>.{decisions,testlog}.md` and `status.d/<batch>.md`. The integrator later appends the logs to DECISIONS/TESTLOG with `scripts/gate.py --integrator --collect` and folds the status files into STATUS.md. **None of this has happened yet:** neither log contains a `<!-- collected from … -->` marker, and their newest entry is from 2026-11-11. All 38 log.d files and all 13 status.d files (PRs #50–#62, all merged) are waiting for the integrator. Batches #45–#49 have no status file, and STATUS.md says nothing about GIOS, the gate or Phase C. On `feat/aios-general-os` (not in main) the 2026-11-17 program adds 16 log.d files and 8 status.d files, one set per workstream and one for the integration (rows below), plus this refresh's set (`aios-docs-refresh`).

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [STATUS.md](STATUS.md) | Where work stands: milestone, resume list, known limits, gate; last fold 2026-11-11 | current (stale: nothing after PR #44) (tested path: do not move) | 2026-11-11 |
| [DECISIONS.md](DECISIONS.md) | Append-only decisions since 2026-10-28; last entry is the PS2 gate review (2026-11-11) | log (tested path: do not move) | 2026-11-11 |
| [TESTLOG.md](TESTLOG.md) | Append-only test runs; the gate reads it to certify a base | log (tested path: do not move) | 2026-11-11 |
| PR #45 `gios-phase-b`: [decisions](log.d/2026-11-11-gios-phase-b.decisions.md), [testlog](log.d/2026-11-11-gios-phase-b.testlog.md) | GIOS Phase B specifications and Phase C unit 1 | log (not collected; no status file) | 2026-11-11 |
| PR #46 `gios-rfcs`: [decisions 11-11](log.d/2026-11-11-gios-rfcs.decisions.md), [testlog 11-11](log.d/2026-11-11-gios-rfcs.testlog.md), [decisions 11-14](log.d/2026-11-14-gios-rfcs.decisions.md), [testlog 11-14](log.d/2026-11-14-gios-rfcs.testlog.md) | RFC-01..03 written; the RFC questions mapped to code and Ahmad's direction | log (not collected; no status file) | 2026-11-13 |
| PR #47 `ps2-dev-gate`: [decisions](log.d/2026-11-11-ps2-dev-gate.decisions.md), [testlog](log.d/2026-11-11-ps2-dev-gate.testlog.md) | Gate brought up to date with main; AGENTS.md applied; strict logs | log (not collected; no status file) | 2026-11-13 |
| PR #48 `lifecycle-enforce`: [decisions](log.d/2026-11-11-lifecycle-enforce.decisions.md), [testlog](log.d/2026-11-11-lifecycle-enforce.testlog.md) | Phase C unit 2: the task store enforces the lifecycle tables | log (not collected; no status file) | 2026-11-11 |
| PR #49 `f1-readonly`: [decisions](log.d/2026-11-13-f1-readonly.decisions.md), [testlog](log.d/2026-11-13-f1-readonly.testlog.md) | F1: the actor's own questions in read-only and dry-run mode | log (not collected; no status file) | 2026-11-13 |
| PR #50 `readonly-strict`: [decisions](log.d/2026-11-14-readonly-strict.decisions.md), [testlog](log.d/2026-11-14-readonly-strict.testlog.md), [status](status.d/readonly-strict.md) | Strict read-only and dry-run | log (not collected; status not folded) | 2026-11-13 |
| PR #51 `latecancel-sync`: [decisions](log.d/2026-11-14-latecancel-sync.decisions.md), [testlog](log.d/2026-11-14-latecancel-sync.testlog.md), [status](status.d/latecancel-sync.md) | The LateCancel test read the pipeline record too early; now synchronized | log (not collected; status not folded) | 2026-11-14 |
| PR #52 `test-temp-cleanup`: [decisions](log.d/2026-11-14-test-temp-cleanup.decisions.md), [testlog](log.d/2026-11-14-test-temp-cleanup.testlog.md), [status](status.d/test-temp-cleanup.md) | One temp folder per pytest run | log (not collected; status not folded) | 2026-11-14 |
| PR #53 `c0-baseline`: [decisions](log.d/2026-11-14-c0-baseline.decisions.md), [testlog](log.d/2026-11-14-c0-baseline.testlog.md), [status](status.d/c0-baseline.md) | The Phase C C0 baseline document at `d57e031` | log (not collected; status not folded) | 2026-11-14 |
| PR #54 `c0-ratchets`: [decisions](log.d/2026-11-14-c0-ratchets.decisions.md), [testlog](log.d/2026-11-14-c0-ratchets.testlog.md), [status](status.d/c0-ratchets.md) | C0.x ratchet tests: allowlists that may only shrink | log (not collected; status not folded) | 2026-11-14 |
| PR #55 `rfc-answers-final`: [decisions](log.d/2026-11-14-rfc-answers-final.decisions.md), [testlog](log.d/2026-11-14-rfc-answers-final.testlog.md), [status](status.d/rfc-answers-final.md) | The RFC answers Ahmad confirmed on 2026-11-14 | log (not collected; status not folded) | 2026-11-14 |
| PR #56 `test-fileops-isolation`: [decisions](log.d/2026-11-14-test-fileops-isolation.decisions.md), [testlog](log.d/2026-11-14-test-fileops-isolation.testlog.md), [status](status.d/test-fileops-isolation.md) | The remember tests keep their file journal to themselves (D-10) | log (not collected; status not folded) | 2026-11-14 |
| PR #57 `readonly-exceptions`: [decisions](log.d/2026-11-14-readonly-exceptions.decisions.md), [testlog](log.d/2026-11-14-readonly-exceptions.testlog.md), [status](status.d/readonly-exceptions.md) | The read-only exceptions named (settles D-4) | log (not collected; status not folded) | 2026-11-14 |
| PR #58 `direct-commands`: [decisions](log.d/2026-11-14-direct-commands.decisions.md), [testlog](log.d/2026-11-14-direct-commands.testlog.md), [status](status.d/direct-commands.md) | Simple hands-free commands no longer need the name ("safe direct") | log (not collected; status not folded) | 2026-11-15 |
| PR #59 `c1-action-registry`: [decisions](log.d/2026-11-15-c1-action-registry.decisions.md), [testlog](log.d/2026-11-15-c1-action-registry.testlog.md), [status](status.d/c1-action-registry.md) | The C1 action registry design: Stage 0 baseline and Stage 1 design | log (not collected; status not folded) | 2026-11-16 |
| PR #60 `c1-a3-wording`: [decisions](log.d/2026-11-16-c1-a3-wording.decisions.md), [testlog](log.d/2026-11-16-c1-a3-wording.testlog.md), [status](status.d/c1-a3-wording.md) | One wording fix to the C1 design after #59 | log (not collected; status not folded) | 2026-11-16 |
| PR #61 `i1-cloud-disclosure`: [decisions](log.d/2026-11-16-i1-cloud-disclosure.decisions.md), [testlog](log.d/2026-11-16-i1-cloud-disclosure.testlog.md), [status](status.d/i1-cloud-disclosure.md) | I-1 write-up and failing tests: words sent to cloud models without asking | log (not collected; status not folded) | 2026-11-16 |
| `aios-docs` (DOCS, merged into `feat/aios-general-os`, not in main): [decisions](log.d/2026-11-17-aios-docs.decisions.md), [testlog](log.d/2026-11-17-aios-docs.testlog.md), [status](status.d/aios-docs.md) | This document | log (branch; not collected) | 2026-11-17 |
| `aios-safety`: [decisions](log.d/2026-11-17-aios-safety.decisions.md), [testlog](log.d/2026-11-17-aios-safety.testlog.md), [status](status.d/aios-safety.md) | I-4, I-5, I-9, I-3: write-ups, failing tests, fixes, whole-suite runs | log (branch; not collected) | 2026-11-18 |
| `aios-effects`: [decisions](log.d/2026-11-17-aios-effects.decisions.md), [testlog](log.d/2026-11-17-aios-effects.testlog.md), [status](status.d/aios-effects.md) | C1.1, C1.2, C1.3, C1.5; counts at the base; decisions 1–8 for Ahmad | log (branch; not collected) | 2026-11-18 |
| `aios-console`: [decisions](log.d/2026-11-17-aios-console.decisions.md), [testlog](log.d/2026-11-17-aios-console.testlog.md), [status](status.d/aios-console.md) | The local read-only console and "open the console" | log (branch; not collected) | 2026-11-17 |
| `aios-nav`: [decisions](log.d/2026-11-17-aios-nav.decisions.md), [testlog](log.d/2026-11-17-aios-nav.testlog.md), [status](status.d/aios-nav.md) | Editor extensions and desktop settings; the brief's navigation list against what exists (§8) | log (branch; not collected) | 2026-11-17 |
| `aios-studio`: [decisions](log.d/2026-11-17-aios-studio.decisions.md), [testlog](log.d/2026-11-17-aios-studio.testlog.md), [status](status.d/aios-studio.md) | The System Design Studio, D1–D8 | log (branch; not collected) | 2026-11-17 |
| `aios-theater`: [decisions](log.d/2026-11-17-aios-theater.decisions.md), [testlog](log.d/2026-11-17-aios-theater.testlog.md), [status](status.d/aios-theater.md) | The Theater, D1–D13 | log (branch; not collected) | 2026-11-17 |
| `aios-general-os` (integration): [decisions](log.d/2026-11-18-aios-general-os.decisions.md), [testlog](log.d/2026-11-18-aios-general-os.testlog.md), [status](status.d/aios-general-os.md) | Merge order, integrator decisions 1–9, the whole suite at `fb898c3`, the render check | log (branch; not collected) | 2026-11-18 |
| `aios-docs-refresh` (this refresh, branch `aios/docs-refresh`): [decisions](log.d/2026-11-18-aios-docs-refresh.decisions.md), [testlog](log.d/2026-11-18-aios-docs-refresh.testlog.md), [status](status.d/aios-docs-refresh.md) | This document brought to the integration head | log (open batch) | 2026-11-18 |
| PR #62 `i1-cloud-disclosure-fix`: [decisions](log.d/2026-11-16-i1-cloud-disclosure-fix.decisions.md), [testlog](log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md), [status](status.d/i1-cloud-disclosure-fix.md) | I-1 fixed: ask every time; whole suite 2780 passed at `844fd50` | log (not collected; status not folded) | 2026-11-16 |

### 9.7 History, research, superpowers plans, tools

| File | Summary (one line) | Class | Last change |
|---|---|---|---|
| [history/README.md](history/README.md) | Index of the replaced design notes and what replaced each one | current (index) | 2026-11-01 |
| [history/AIOS_FULL_SYSTEM_DESIGN.md](history/AIOS_FULL_SYSTEM_DESIGN.md) | Target-architecture blueprint of 2026-10-30 (1,470 lines) | superseded by SYSTEM_DESIGN_HANDOFF.md and architecture/ | 2026-11-01 |
| [history/AIOS-PLAN.md](history/AIOS-PLAN.md) | Environment report and plan for the AIOS brief, 2026-10-30 | superseded by SYSTEM_DESIGN_HANDOFF.md §1–§4 | 2026-11-01 |
| [history/ARCHITECTURE-MEMO.md](history/ARCHITECTURE-MEMO.md) | Architecture memo and what was left, 2026-10-31 | superseded by SYSTEM_DESIGN_HANDOFF.md §10–§11 | 2026-11-01 |
| [history/NEXT_DEVELOPMENT_STEPS.md](history/NEXT_DEVELOPMENT_STEPS.md) | Next steps after the agent-engine session, 2026-11-01 | superseded by SYSTEM_DESIGN_HANDOFF.md §11 and STATUS.md | 2026-11-01 |
| [research/AUTONOMOUS_OS_RESEARCH.md](research/AUTONOMOUS_OS_RESEARCH.md) | What an "autonomous, general-intelligence OS" means; where Layla stands; next-level work | historical | 2026-11-11 |
| [research/autonomy_tasks.json](research/autonomy_tasks.json) | Research tasks T1… with the reason and acceptance for each | historical (data) | 2026-11-11 |
| [superpowers/plans/2026-10-29-readiness.md](superpowers/plans/2026-10-29-readiness.md) | Readiness plan: dictation revision previews, closing safe workflow gaps | historical | 2026-10-30 |
| [superpowers/plans/2026-10-31-click-safety.md](superpowers/plans/2026-10-31-click-safety.md) | Phase 5 click safety: guard targets, honour Stop | historical | 2026-10-31 |
| [superpowers/plans/2026-10-31-patch-safety.md](superpowers/plans/2026-10-31-patch-safety.md) | Codex's corrective review of the approved-project patch write mode | historical | 2026-10-31 |
| [AUTONOMOUS_DEVELOPMENT_LOG.md](AUTONOMOUS_DEVELOPMENT_LOG.md) | Log of the 10-hour autonomous mission of 2026-10-31 | historical (closed log) | 2026-10-31 |
| [AUTONOMOUS_20H_PLAN.md](AUTONOMOUS_20H_PLAN.md) | The 20-hour mission of 2026-11-08: authorization, limits, backlog, order | historical | 2026-11-08 |
| [AUTONOMOUS_20H_PROGRESS.md](AUTONOMOUS_20H_PROGRESS.md) | Progress of that mission, newest first (SEC-01, SEC-02 sweeps) | historical (closed log) | 2026-11-08 |
| [AUTONOMOUS_20H_RESUME.md](AUTONOMOUS_20H_RESUME.md) | How to resume that mission; state as of 2026-11-08 17:05 | historical | 2026-11-08 |
| [COLLABORATION.md](COLLABORATION.md) | The Codex ↔ Claude coordination channel of 2026-10-31 | historical | 2026-10-31 |
| [ROBOT_PROGRAM_DESIGN.md](ROBOT_PROGRAM_DESIGN.md) | Design for an errand robot program; not Voice OS; nothing built | historical (off-topic) | 2026-11-01 |
| [import_graph.py](gios/phase-a/tools/import_graph.py), [ownership.py](gios/phase-a/tools/ownership.py), [plane_report.py](gios/phase-a/tools/plane_report.py), [planes.tsv](gios/phase-a/tools/planes.tsv) | Phase A's read-only tools (import graph by `ast`, authorship from git, modules by plane) and their input | current (re-runnable) | 2026-11-11 |
| [import_graph.json](gios/phase-a/tools/import_graph.json), [import_graph_output.md](gios/phase-a/tools/import_graph_output.md), [ownership_output.md](gios/phase-a/tools/ownership_output.md), [plane_report_output.md](gios/phase-a/tools/plane_report_output.md), [collect_only.txt](gios/phase-a/tools/collect_only.txt) | The tools' outputs at `99666f5`: 123 modules, 58,886 lines; ownership; planes; 2,436 test ids | historical (tool output) | 2026-11-11 |

#### Overlaps and cleanup candidates

The tasks that act on these are §8.8 K-1..K-8. This is a proposal only; nothing has been moved. A move must keep every tested path where it is. It must also update the code that cites a doc (`voice_os.devgate`, `devlogs`, `cloudsend`, `controls`, `lifecycle_states`, `contracts`, `llm`, and test docstrings) and keep history/README's rule that older log entries still cite `docs/<name>.md`.

- **Status is reported in several places, and they disagree.** STATUS.md was last folded on 2026-11-11. CLAUDE.md says Phase 6 is merged and Phase 7 is in progress. README has "Where this work stands (2026-11-08)", SYSTEM_DESIGN_HANDOFF §1 has "Current state (2026-11-02)", and PROGRAM_PHASES_8_12 and AUTONOMOUS_20H_RESUME each call themselves "the resume point". *Proposal:* the integrator runs `scripts/gate.py --integrator --collect` in a commit of its own and rewrites STATUS.md from `status.d/`. CLAUDE.md and README then point to AIOS_MASTER.md and STATUS.md instead of stating the status themselves.
- **Phase 7 has 13 documents:** nine top-level `PHASE7_*` files and four in `phase7/`. *Proposal:* move the six closed reports (ACCEPTANCE_MATRIX, AUDIT_FINDINGS, FINAL_REPORT, INTEGRATION_REPORT, SECURITY_REVIEW, SPEECH_RESULTS) to `history/phase7/`. Leave FINAL_ACCEPTANCE, MICROPHONE_ACCEPTANCE and BROWSER_TRIALS where they are until the hardware sittings are done, because the checklist links them by path. `phase7/memory.md` stays (tests cite it).
- **There are five acceptance checklists.** HARDWARE_ACCEPTANCE_CHECKLIST merges FINAL, MIC, TRIALS, `phase7/`, `phase10/` and M8.1. It leaves out MANUAL-ACCEPTANCE.md (799 lines of pending checks), AUTONOMY.md "Manual checks", I1_CLOUD_DISCLOSURE §10 and MORNING §6. Its note that PHASE8_M8_1_ACCEPTANCE "exists only on `feat/p8-contract`" is stale. *Proposal:* add the missing checks to its coverage table and reclassify MANUAL-ACCEPTANCE as historical.
- **Known limits are listed in six places:** KNOWN_LIMITS.md (at `663e4fa`), STATUS.md "Known limits", ARCHITECTURE.md §14, PHASE7_FINAL_REPORT §6, gios/phase-a/UNRESOLVED_AND_DEBT.md and C0_BASELINE §3 (defects). *Proposal:* refresh KNOWN_LIMITS.md from C0 §3 and UNRESOLVED_AND_DEBT, and have the others link to it.
- **Architecture is described at five ages.** architecture/* is from 2026-10-30 (44 modules). ARCHITECTURE.md and SYSTEM_DESIGN_HANDOFF.md are headed `663e4fa` (98 files). gios/phase-a describes `99666f5` (123 modules), gios/phase-b is the target, and aios/GENERAL_OS_DESIGN.md is the newest program. *Proposal:* the as-is view is phase-a and the target is phase-b. ARCHITECTURE.md keeps its diagrams under a corrected "as of" line. Move component-design, data-flow, deployment, development-roadmap and reliability to `history/`. Keep `architecture/system-overview.md` (tested path), and keep security, memory and task-orchestration or fold them into ARCHITECTURE.md.
- **Requirements are spread across seven sources:** SPEC.md, AIOS_NEXT_STEPS, AIOS_DETAILED, AIOS_REQUIREMENTS_PHASE7_8, PHASE8_REQUIREMENTS, docs-GIOS/1.md, and the dormant root build spec with `aios-requirements/`. *Proposal:* one requirements index in AIOS_MASTER. Move `aios-requirements/` to sit with the deferred build spec (CLAUDE.md puts that run in `OS-req-Claudi/inbox/`) or into `history/`.
- **Test and traceability matrices exist at four commits:** TRACEABILITY (`663e4fa`, which README still links as current), TEST_MATRIX (`b6d6c64`), OWNERSHIP_AND_TESTS (`99666f5`) and C0_BASELINE (`d57e031`). *Proposal:* generate the traceability matrix from code the way CAPABILITIES.md is generated, or mark TRACEABILITY historical in README.
- **Security has seven documents:** SECURITY_REVIEW (11-01), PHASE7_SECURITY_REVIEW (11-08), reports/S2 (11-11), architecture/security.md, SECURITY_BOUNDARY_MAP, phase-b/SECURITY_MODEL and RFC-01/02. *Proposal:* the current set is architecture/security.md (the policy), SECURITY_BOUNDARY_MAP (where it is enforced) and the RFCs (what comes next). Move the three dated reviews to `history/`.
- **Mission and session records are still at the top level:** AUTONOMOUS_DEVELOPMENT_LOG, AUTONOMOUS_20H_PLAN/PROGRESS/RESUME, COLLABORATION, COMPLETION-AUDIT, MORNING, NEXT_DEVELOPMENT_BASELINE, and PERFORMANCE_REPORT (the same incident as architecture/reliability.md). *Proposal:* move them to `history/` with rows in history/README.md, along with `superpowers/plans/`.
- **Seven roadmaps:** architecture/development-roadmap, AIOS_FUTURE_ROADMAP, PHASE8_ROADMAP, PROGRAM_PHASES_8_12, gios/phase-b/ROADMAP, C1_ACTION_REGISTRY §8 and aios/GENERAL_OS_DESIGN. *Proposal:* the current one is gios/phase-b/ROADMAP plus C1 §8 (with the 2026-11-17 design once it is approved); mark the rest historical.
- **Off-topic files and duplicates:** ROBOT_PROGRAM_DESIGN.md (an errand robot, not Voice OS), `.grok/GROK.md` (an older copy of AGENTS.md) and PROMPTS.md (Grok era). *Proposal:* move the robot design to its own repository or to `history/`. Replace GROK.md with a one-line pointer to AGENTS.md. Mark PROMPTS.md historical.
