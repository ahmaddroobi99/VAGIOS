# AIOS master document — Voice OS (Layla) in one place

**Snapshot:** `main` `4cb28e9` (2026-11-17, PR #62 merged) plus the 2026-11-17 program design (`0733483`), written on
branch `aios/docs` for Ahmad's brief of 2026-11-17. Counts in §3 were read from the code at this snapshot; statuses in
§4 were judged against `main`. Nothing here is merged or pushed.

## Contents

1. [How to use this document](#1-how-to-use-this-document)
2. [Vision: from Voice OS to AIOS](#2-vision-from-voice-os-to-aios)
3. [The system today](#3-the-system-today)
   - [3.1 The numbers](#31-the-numbers-read-from-the-code) · [3.2 Voice → action pipeline](#32-the-voice--action-pipeline) ·
     [3.3 Subsystems](#33-subsystems-by-domain) · [3.4 Safety model](#34-the-safety-model) ·
     [3.5 State files](#35-state-files)
4. [Requirements catalogue](#4-requirements-catalogue)
   - [4.0 At a glance](#40-at-a-glance) · [4.1 SPEC](#41-spec-docsspecmd--m0-to-m7-and-the-cross-cutting-requirements) ·
     [4.2 Phase 7](#42-phase-7) · [4.3 Phase 8](#43-phase-8) · [4.4 Phases 9–12](#44-phases-912) ·
     [4.5 AIOS requirement docs](#45-aios-requirement-documents) · [4.6 20-hour plan](#46-the-20-hour-autonomous-plan-and-the-stage-0-baseline) ·
     [4.7 Inbox specs](#47-inbox-aios-build-specification-and-deferred-phases-1625-outside-the-repo) ·
     [4.8 GIOS](#48-gios-docsgios-phase-a-debt-phase-b-adrs-and-units-phase-c-c0-c1-i-n-rfcs) ·
     [4.9 Security](#49-security-sweeps-and-reviews-s0s3-phase-7-review-and-audit-reports) ·
     [4.10 The 2026-11-17 brief](#410-the-2026-11-17-brief) · [4.11 Contradictions](#411-contradictions-between-documents)
5. [Decisions in force](#5-decisions-in-force)
6. [Known limits, open issues and live checks](#6-known-limits-open-issues-and-live-checks)
7. [Branches and pull requests](#7-branches-and-pull-requests)
8. [Work breakdown: processes and subtasks](#8-work-breakdown-processes-and-subtasks)
9. [Document map](#9-document-map)

## 1. How to use this document

- **What it replaces.** Reading the 180 documentation files (about 3.8 MB: `docs/`, `README.md`, `AGENTS.md`,
  `CLAUDE.md`, `PROMPTS.md`) to learn what Voice OS is, what was asked of it, what is built, what waits for Ahmad and
  what comes next. Each row cites the file (or commit, test, PR) it rests on; open the source for the reasons and the
  evidence. Links are relative to `docs/`.
- **What it does not replace.** The standing rules ([AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md)), the
  append-only logs ([DECISIONS.md](DECISIONS.md), [TESTLOG.md](TESTLOG.md), `log.d/`, `status.d/`), the generated
  catalogue ([CAPABILITIES.md](CAPABILITIES.md)) and the live checklists (§6.3). It is a summary; where it and a
  source differ, the source and git win.
- **Which source wins.** git history of `main` and merged PRs > `docs/status.d/*`, `docs/log.d/*` (2026-11-11 to 16,
  not yet collected) > [STATUS.md](STATUS.md) (last folded 2026-11-09/11; stale in parts) > reports and matrices >
  older plans. Where documents disagree it is said, and §4.11 collects the disagreements.
- **Status words (§4).** **Done**: in `main` with automated tests, and any live check passed or none is needed.
  **Partial**: part in `main` (the cell says what is missing). **Open**: not built. **Manual-pending**: the automated
  part is in `main`; only Ahmad's live check at the machine remains (§6.3 names where its steps are). **Deferred**:
  postponed by a decision or by the brief itself. **Superseded**: replaced by a later decision or design.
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
| 2026-11-14 to 11-16 | Phase C directives: C0 baseline, read-only strict, "safe direct" commands, C1 action registry, I-1 "ask every time" | Foundation before features: one contract per action, nine inconsistencies fixed first | C0, C0.x, C1 design, I-1 merged (PRs #49–#62); I-2..I-9 and C1.1..C1.5 open |
| 2026-11-17 | The general operating layer ([aios/GENERAL_OS_DESIGN.md](aios/GENERAL_OS_DESIGN.md) §0) | See below | In progress tonight on seven worktrees (§8.1) |

**The 2026-11-17 brief** (Ahmad, condensed in the design's §0), and what answers each point:

| # | Ahmad asked for | Answered by | Status |
|---|---|---|---|
| 1 | Finish the project: every requirement checked as applied; delivered as one piece; all documentation summarised in one, the remaining work split into subtasks | This document (DOCS); integration on `feat/aios-general-os` | This file: §4 and §8. Integration: Open |
| 2 | Voice to action with the effect model (C1: every action declares what it does to the world) | EFFECTS (C1.1, C1.2, C1.3, C1.5) after SAFETY (I-4, I-5, I-9, I-3) | In progress tonight |
| 3 | A general autonomous operating layer: coding help, writing ideas, a real-time logger and dashboard, reading the screen, moving between tabs and folders, browsing, the editor and its agents, editor extensions and their properties, any OS setting | Existing subsystems (§3.3); CONSOLE (dashboard and live log); NAV (editor extensions, OS settings) | In progress tonight |
| 4 | Clean code and folders | REFACTOR (design §8), on its own branch after integration | Open; conflicts with ADR-0003 unless Ahmad approves (§4.11) |
| 5 | A System Design Studio with version control (one design per version, diffs, a product lifecycle) | STUDIO (`voice_os.studio`) | In progress tonight |
| 6 | A Theater ("movie OS"): watch about an hour of an agent at a desk in a fictional company over a five-year lifecycle; each episode kept as a memory | THEATER (`voice_os.theater`) | In progress tonight |

## 3. The system today

### 3.1 The numbers (read from the code)

Measured at `0733483` by read-only introspection (`PYTHONPATH=src python -c "from voice_os.registry import
CAPABILITIES; …"`, `installcap.browser_capabilities()`, `packs.packs()`); the app was not started.

| What | Count | Source |
|---|---|---|
| Modules in `src/voice_os/` | 131, 62,230 lines, one flat package ([ADR-0003](gios/phase-b/adr/0003-modular-monolith-no-folder-moves.md)) | `find src/voice_os -name '*.py'` |
| Test files | 129 `tests/test_*.py` (plus `conftest.py`, fixtures, the benchmark suite) | `find tests` |
| Whole suite | 2780 passed, 0 failed, 0 skipped at `844fd50`; 2780 passed, 7027 subtests at `4cb28e9` (recorded in PR #63, not merged) | [log.d I-1 fix testlog](log.d/2026-11-16-i1-cloud-disclosure-fix.testlog.md); PR #63 |
| Static checks | `mypy --strict src` clean (131 files), `ruff` clean, catalogue current | same testlog |
| Capabilities | 145 in `voice_os.registry.CAPABILITIES`; 146 with `install_extension`, which `installcap.browser_capabilities()` adds (this explains the 145/146 difference between [CAPABILITIES.md](CAPABILITIES.md) and the C1 inventory) | introspection |
| By base tier | 0: 64 · 1: 60 · 2: 15 · 3: 6, plus `install_extension` = 7 · 4: none registered (tier 4 means "never") | `Capability.tier` |
| Argument-dependent tier | 21 declare `tier_of` (e.g. `press_keys`, `click_pointer`, `summarize_page`); [C1 inventory](gios/phase-c/C1_ACTION_INVENTORY.md) counts 17 whose tier actually rises | `Capability.tier_of` |
| Method | read 47 · subprocess 38 · file 20 · keys 15 · model 10 · click 7 · atspi 4 · speech 4 | `Capability.method` |
| Verification level | effect 76 · self_reported 60 · delivered 9 | `Capability.verify_level` |
| Target kind | window 32 · none 27 · project 23 · folder 15 · tab 15 · site 12 · app 11 · file 5 · job 5 | `Capability.target_kind` |
| Other contract flags | idempotent 72 / not 73 · private (audit keeps lengths) 43 · `stores` (changes memory; blocked in read-only) 6 · preview before approval 6 · `bind` (exact arguments before the tier) 30 | `Capability` fields |
| Capability packs | 20 packs, 70 capabilities | `packs.packs()` |
| Tier 3 capabilities | `force_stop_app`, `install_option`, `send_message`, `start_agent_job`, `start_agent_pipeline`, `submit_form`, `install_extension` | introspection |
| Tier 2 capabilities | `apply_change`, `close_window`, `explain_with_claude`, `move_back`, `move_download`, `move_files`, `organize_files`, `rename_files`, `restart_app`, `run_tests`, `save_summary_file`, `stop_app`, `undo_change`, `undo_files`, `use_option` | introspection |
| Firefox Bridge add-on | version 0.2.2 (`../browser-extension/voice-os-bridge/manifest.json`); never paired live | manifest |
| Runtime and tools | Python ≥ 3.14; `vosk==0.3.45`, `anthropic==1.15.0`; dev `pytest 9.0.3`, `mypy 1.19.1`, `ruff 0.16.10` | `../pyproject.toml` |
| Models | cloud chain in `../config/cloud-models.txt` and `../config/agent.txt` (DeepSeek v4.1 flash via OpenRouter first, then GPT-4o, Groq, Gemini, Cerebras, free routers); local `qwen3:0.6b` at `127.0.0.1:11434` as last resort (installed or not: unverified) | config files |
| Command line | `voice-os panel` (default) · `listen` · `check` · `memory` · `hear` · `install` · `uninstall` · `autostart` · `bridge` · `run` | `../src/voice_os/__main__.py` |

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
| 7 | Contract | `registry`, `contracts.Capability`, `ActionSpec` (format 4) | Each step carries capability, checked arguments, target, tier, retries, idempotence, timeout, verify method | Required fields with no default (M8.1) |
| 8 | Claim and bind | `Runtime._claimed`, `Runtime._bind`, `targets.locate` | Exact arguments and target identity (window id + pid, tab, project, file, form) before any tier | The approval covers what will run |
| 9 | Policy | `registry.tier_for`, `registry.validate`, `policy.gate` | Tier computed from capability and arguments | Never from a model or a page; read-only and dry run block; tier 4 refused |
| 10 | Approval | `approvals.Broker` | Tier 2 waits ~15 s for "approve"; tier 3 ~30 s for "approve submit" | Single use, bound to capability, argument and preview digest, target fingerprint, tier, deadline |
| 11 | Run | `Runtime._once`, `cancel`, `snapshot` | Worker thread within `timeout_s`; a cancel token between and during steps; process groups killed on Stop | Tier ≥ 2 refused on stale context; Stop to last side effect 280–300 ms on fakes |
| 12 | Verify | each `verify()`, `visualcheck`, `pageverify`, `forms` re-read, `stepcheck` | Outcome: succeeded, failed, blocked, cancelled, waiting, unknown | "Unknown" (may have happened) is never retried |
| 13 | Record and reply | `audit.AuditLog`, `taskstore`, `speech`, `orb`, `panel` | `state/audit.jsonl`; task checkpoints; Piper speaks; the orb lamp shows Done, Failed, Refused, Stopped, Unconfirmed or Approval | Secrets scrubbed; private capabilities keep lengths only |

Known gaps in the chain: 60 acting paths outside the runtime have no contract and 36 of them write no audit row; a
planned step can be taken outside the gate (I-9); a spoken Stop is not heard while a step runs (§6.1).

### 3.3 Subsystems by domain

| Domain | Modules | What it does today | Main limits (§6.1) | Docs |
|---|---|---|---|---|
| Speech and voice | `listen`, `stt`, `speech`, `handsfree`, `layla`, `ptt`, `parse`, `fuzzy`, `text`, `dictate` (the `listen` prototype) | Push-to-talk and hands-free; Layla (Piper Amy, espeak fallback); "safe direct" commands; did-you-mean | Small Vosk model; no barge-in; spoken Stop only between steps; mishearings of "approve" | [USER_GUIDE](USER_GUIDE.md), [PHASE7_SPEECH_RESULTS](PHASE7_SPEECH_RESULTS.md) |
| Desktop | `apps`, `appcatalog`, `windows`, `desktop`, `keyactions`, `menus`, `clicks`, `hints`, `screen`, `a11y`, `awareness`, `context`, `xping`, `procctl`, `media`, `motion`, `sysinfo`, `desktopitems` | Open and focus apps, windows, keys and pointer, clicks by words or numbers, "where am I", quit/force quit, media and volume | X11 only; OCR-calibrated on one VS Code window; one monitor | [ARCHITECTURE](ARCHITECTURE.md) §8 |
| Browser and the Bridge | `sites`, `webcatalog`, `webplace`, `webresults`, `browse`, `pagecontrol`, `pageverify`, `bridge`, `research`, `resultlist`, `extension`, `installcap`, `amo`; add-on `../browser-extension/voice-os-bridge/` | Allowlisted sites, ~160 catalogue sites, any place by name, results by rank, page reading, verified navigation; add-on reports visible controls; add-on installs in a throwaway profile | Bridge never paired live; add-on trusts any listener; title-only "likely success" | [phase7/browser](phase7/browser.md) |
| Dictation, writing, forms | `dictation`, `writing`, `draft`, `copying`, `forms`, `rewrite`, `revision`, `resume`, `session` | Dictation into a proven field; Mousepad writer; form preview, fill (tier 2) and submit (tier 3, re-read after); rewrites as previews; factual resume drafts | No resume tailoring; no field length limits; password fields not detected by type | [USER_GUIDE](USER_GUIDE.md) |
| Files | `files`, `fileagent`, `folderpick`, `folders`, `homefiles`, `fileops`, `fileplan`, `filejournal`, `organize`, `makefiles`, `paths` | Search approved roots, files and folders by meaning, reversible file plans with a journal and "put everything back" | Files only, never folders; bounded discovery | [phase7/fileops](phase7/fileops.md) |
| Development and coding agents | `projects`, `editor`, `codehelp`, `assistant`, `commands`, `clispeak`, `clireadings`, `devtools`, `readgit`, `patches`, `patchfiles`, `fixes`, `autofix`, `testgen`, `projectreport`, `agents`, `termagents`, `agentjobs`, `agentpipes` | Explain a project, allowlisted command lines, run tests, propose/apply/undo patches, tests by voice, Codex and Claude Code as read-only tier-3 jobs and pipelines | Read-only is an instruction, not a sandbox; I-4 (`propose_fix` binding) | [phase7/agents](phase7/agents.md), [phase10/agent-pipelines](phase10/agent-pipelines.md) |
| Memory | `contextstore`, `remember`, `recall`, `report`, `sessiononly`, `restricted` | `state/context.sqlite3` (schema 2, by project), remember/correct/forget by voice, recall from the audit log | Pending writes lost on a crash; forgets ask nothing (I-8) | [phase7/memory](phase7/memory.md), [architecture/memory](architecture/memory.md) |
| Planning, autopilot, long tasks, schedules | `agent`, `engine`, `orchestrator`, `taskplan`, `planning`, `stepcheck`, `recipes`, `autopilot`, `longtask`, `supervise`, `recovery`, `schedules`, `actorschedules`, `everyday`, `taskstore`, `lifecycle_states` | Several steps per sentence, checked model plans, recovery by failure class, voice supervision, long tasks with budgets and checkpoints, in-app schedules and a download trigger | Actor-only steps refused in plans; supervision only between steps | [AUTONOMY](AUTONOMY.md), [architecture/task-orchestration](architecture/task-orchestration.md) |
| Perception | `perception`, `visualcheck`, `snapshot`, `screen`, `context` | Fused elements (accessibility, Bridge, OCR), "where is", before/after window signatures, freshness of what was seen | No region signatures; `run_click` keeps its own lookup | [PROGRAM_PHASES_8_12](PROGRAM_PHASES_8_12.md) p9 |
| Models and choice | `llm`, `models`, `cloudsend`, `choose`, `options`, `extract` | Provider chain with routes, local model if it fits, the I-1 disclosure, choosing among on-screen options | Cloud-first chain; I-2 open | [AUTONOMY](AUTONOMY.md) |
| UI | `panel`, `orb`, `lifecycle`, `memwatch` | The orb and details window, Settings, start at login, one instance, memory watch | — | [USER_GUIDE](USER_GUIDE.md) |
| Contracts and safety core | `contracts`, `registry`, `packs`, `policy`, `approvals`, `runtime`, `cancel`, `targets`, `audit`, `task`, `taskstore` | One capability contract, tiers in code, one broker, the audit log | One `policy.gate` caller; two audit writers | [gios/phase-c/C1_ACTION_REGISTRY](gios/phase-c/C1_ACTION_REGISTRY.md) |
| Development gate | `devgate`, `devgit`, `devlogs`; `../scripts/gate.py` | Checks before each agent commit: types, lint, catalogue, budgets, logs, secrets, trailers, microphone claims, revert | Local only; no CI | [process/PS2_WORKFLOW](process/PS2_WORKFLOW.md) |
| In progress tonight (not in `main`) | `voice_os.console`, `voice_os.studio`, `voice_os.theater`, `editorext`, `ossettings` | Dashboard and live log; system design with versions; the Theater; editor extensions and OS settings | — | [aios/GENERAL_OS_DESIGN](aios/GENERAL_OS_DESIGN.md) |

### 3.4 The safety model

| Tier | Meaning ([CAPABILITIES](CAPABILITIES.md)) | What the person says | Base count | Examples |
|---|---|---|---|---|
| 0 | Read only | Nothing; runs at once | 64 | `read_page`, `list_windows`, `recall_context`, `where_am_i` |
| 1 | Reversible, ordinary | Nothing; the plan is shown | 60 | `launch_application`, `open_site`, `switch_tab`, `click_control` (plain label) |
| 2 | Changes something that matters | "approve" (~15 s) | 15 | `move_files`, `apply_change`, `run_tests`, `close_window`, `stop_app` |
| 3 | Leaves the computer or is final | "approve submit" (~30 s); hands-free needs "Layla, approve submit" or the button | 7 | `send_message`, `submit_form`, `force_stop_app`, `install_extension`, agent jobs |
| 4 | Never | Refused | 0 | privileged arguments (`registry._PRIVILEGED`), system commands, shutdown, formatting |

- **Policy is code.** The tier comes from the capability and its arguments (`registry.tier_for`, `tier_of`); a click
  whose label holds a consequential word (send, buy, pay, delete, install, publish …) is tier 3; page words may raise
  a tier, never lower it ([§5.2](#52-safety-policy-and-approvals)).
- **Approvals** are single-use, bound to the prepared ActionSpec digest (preview and target included); a changed
  target, an expired or reused grant is refused (M8.1, PRs #20, #23). "yes" is never an approval.
- **Read-only and dry run** (`--read-only`, `--dry-run`): no persistent change to protected state, no external change;
  the audit sinks and Ahmad's named exceptions excepted (PRs #49, #50, #57).
- **Hands-free and the wake word.** Layla (PR #24). "Safe direct" (PR #58): with nothing waiting, a whole fixed
  phrase of tier 0–1 acts without her name (406 such phrases after I-1); clicks, writing, recipes, run-time tiers and
  anything that deletes, cancels, overwrites or sends need her name; while an approval waits only its answers, stop
  words and named speech act. PR #63 (not merged) records that hands-free was turned off in the running process until
  the I-1 live checks pass.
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
  grants and kills process groups. The open safety findings are I-2..I-9 (§4.8) and C1's 11 smaller items.

### 3.5 State files

Everything Voice OS creates under `state/` is mode 600 in 700 folders (old files in the main checkout keep 664/775
until Ahmad's one-time chmod). Full table: [ARCHITECTURE](ARCHITECTURE.md) §13.

| Path | Holds | Format and rule |
|---|---|---|
| `state/audit.jsonl` | Every step: goal, capability, arguments, tier, approval, outcome, verified, evidence | Append-only, never rotated; secrets scrubbed; private = lengths |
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
| `~/.config/voice-os/.env` | Provider keys | Must be 600 or it is ignored; never logged, spoken or prompted |
