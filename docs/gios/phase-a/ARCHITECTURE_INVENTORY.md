# Architecture inventory: Voice OS (Layla) mapped onto the AIOS-X planes (Phase A)

**Code described:** `docs/gios-phase-a` at `daee39c` = `main` `99666f5` (= `origin/main`, PR #26) plus the GIOS
documents; no source file differs from `main`. **Written:** 2026-11-11 by Claude Code, for Ahmad. No production
behaviour was changed, nothing was started, signalled or installed.

## 0. How this was made, and what the status words mean

- Every module in `src/voice_os/` (123 files) was read for its module docstring and, where a status needed it, its
  code. Each got one **primary plane** (the directive's §2), any **other planes** it serves, and one **proposed
  boundary** (the directive's §8). The classification is data: `tools/planes.tsv`. Counts per plane and boundary are
  computed from it by `tools/plane_report.py` (`tools/plane_report_output.md`).
- The directive's planes have no home for application tools (browser, desktop, files, coding agents). Here they are
  under **P07 (execution) with the boundary `adapters/…`**, which is where the directive's §8 and diagram 31 put them.
  `X` marks cross-plane modules (`contracts`, `packs`, `paths`, `task`, `text`, `__init__`).
- Status of a **module**:
  - **implemented**: on `main`, on a runtime path (reachable from `__main__`, `tools/plane_report_output.md`),
    exercised by tests that passed in the last full run (`fa61ecc`: 2434 passed, 0 failed, 6473 subtests;
    `state/backups/program/s2-2026-11-11/fullrun-fa61ecc.txt`, cited from `docs/reports/S2_SECURITY_2026-11-11_REPORT.md`;
    **not re-run in Phase A**; the collection was re-run: 2434 collected, the same number).
  - **partial**: implemented, but the code or a current record names a missing part (cited in the row).
  - **experimental**: a prototype path kept for compatibility (the `voice-os listen` engine).
  - **proposed-only** is used for directive features with no code at all (sections 1–2), never for a module.
- **Live acceptance is MANUAL-PENDING for almost everything.** "implemented" here means verified on fakes and
  harnesses, not on the real desktop, Firefox or microphone (AGENTS.md §5; S2 report "Not tested live").

## 1. The twelve planes at a glance

Module counts and test numbers are from `tools/plane_report_output.md` ("test cases in them" counts the collected
cases of every test file that imports at least one of the plane's modules directly; planes overlap).

| Plane | Primary modules (lines) | Directive features present | Overall | Main evidence and main gap |
|---|---|---|---|---|
| P01 Human Interaction | 18 (9,147) | voice, offline STT, wake word, push-to-talk, text input (`voice-os run`), TTS, orb/window | **partial** | Vosk `stt.py`, Piper `speech.py`, `handsfree.py`, `panel.py`, `orb.py`. No ASR/TTS interface (the only `Protocol` in the package is `llm.ChatModel`, `llm.py:153`); no barge-in (no `interrupt`/`barge` code in `speech.py`, `panel.py`, `handsfree.py`; KNOWN_LIMITS VOI-003); no remote devices |
| P02 Intent and Goal | 5 (3,610) | deterministic grammar, compound split, did-you-mean, plan "parts" | **partial** | `parse.py`, `controls.py`, `agent.py`, `fuzzy.py`, `taskplan.py` (parts in the person's words). No typed GoalSpec: goals are strings (`Task.goal`, `taskplan` parts); no deadline, preference, uncertainty or completion-criteria types (KNOWN_LIMITS FLOW-002, PLN-009) |
| P03 Cognitive | 9 (4,035) | provider chain, per-purpose routes, local fallback, consent routing | **partial** | `llm.ModelChain`, `llm.routed` (`llm.py:856`), `models.py` (local model by free memory), `report.AgentSettings.routes`. Routing is by purpose and configured order, not by declared capability; model output never authorises (tiers from `registry.tier_for`) |
| P04 Planning | 7 (3,077) | deterministic recipes, model plans checked in code, dependencies, replanning (2), budgets for long tasks | **partial** | `taskplan.py`, `stepcheck.py`, `recipes.py`, `autopilot.py`, `longtask.py`. Plans are flat step lists with dependencies, not a hierarchical goal graph; fixed limits (30 steps, 2 replans per goal; 10 steps / 300 s per orchestrated task) |
| P05 Multi-Agent | 5 (2,888) | external coding agents as read-only jobs, pipelines with quoted hand-off, board, one approval per pipeline | **partial** | `agentjobs.py`, `agentpipes.py`, `termagents.py`, `autofix.py`. No internal agent registry, manifests, delegation depth, quotas or result validation beyond quoting; "agents" are Claude Code/Codex processes, read-only only |
| P06 Security and Governance | 5 (2,637) + many secondary | default-deny allowlist, code-computed tiers, exact-target approval binding, expiry, single use, consent switches, redaction, Stop | **implemented (core), partial (breadth)** | `registry.tier_for` (`registry.py:313`), `policy.gate` (`policy.py`), `approvals.Broker` (`approvals.py:97`), `targets.py`, `audit.redact` (`audit.py:130`). `gate` is called only in `Runtime._begin_step` (`runtime.py:587`); other paths have their own checks (SECURITY_BOUNDARY_MAP.md). Audit is redacted but not tamper-evident |
| P07 Execution Kernel | 46 (22,589): 6 kernel, 5 execution, 35 adapters | step lifecycle, durable tasks (SQLite v4), checkpoints, cancellation, timeouts, bounded retries, failure classes, schedules, reversible file journal | **partial** | `runtime.py`, `orchestrator.py`, `taskstore.py`, `cancel.py`, `recovery.py`, `filejournal.py`, `schedules.py`. Retries only for idempotent tier ≤ 1 steps (`runtime.py:689-690`). Three state vocabularies (KNOWN_LIMITS PLN-005); no queue, worker pool or quota; process-group escape documented (S2 "Known limits left") |
| P08 Perception and World State | 12 (6,523) | window/app/tab/URL/project observation with source per field, freshness by tier, fused UI elements with confidence | **partial** | `snapshot.ContextSnapshot` (`snapshot.py:51`, `sources` per field, `REUSE_SECONDS`), `perception.py`, `contracts.observe_context`. No OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE vocabulary (only "stale" and a source name); no persistent world-state service |
| P09 Verification | 3 (582) + every capability's `verify` | per-capability verify, verify level declared, browser proof from several observations, visual before/after, test evidence | **partial** | `Capability.verify` + `verify_level` (`contracts.py:214-241`); `pageverify.py`, `visualcheck.py`, `devtools.py`. Of 145 capabilities, 76 verify the effect, 9 delivery and **60 are `self_reported`** (`docs/CAPABILITIES.md`, tallied) |
| P10 Memory | 4 (2,249) | session notes, context store with expiry and forgetting, project-keyed memory with correction and provenance, audit-backed recall | **partial** | `contextstore.py` (schema 2), `remember.py`, `recall.py`, `taskstore.py`. Pending writes lost on a crash; S3 durability/retention in progress; no semantic or procedural store |
| P11 Learning | 0 | offline benchmark and plan evaluation scripts, credit-aware skipping | **proposed-only** (framework) | `scripts/benchmark.py`, `tests/benchmark_suite.py` (36 simulated workflows, `docs/reports/PHASE8_BENCHMARK.md`), `scripts/plan_eval.py` ("never run against any provider", KNOWN_LIMITS LLM-007). Nothing adapts from results; that is consistent with the directive's "human-reviewed configuration changes" first |
| P12 Observability | 3 (613) + secondary | redacted audit JSONL, approval trail, model-usage log, memory log, "why", "what failed", task board | **partial** | `audit.py`, `approvals.Broker._write`, `llm.record_usage`, `memwatch.py`. No `logging` module use, no trace or correlation id (no `trace_id`/`span` anywhere in `src/`), audit never rotated, no metrics, no CI (`.github/` absent) |

## 2. Plane detail: directive feature → code

Status per feature: **I** implemented, **P** partial, **—** proposed-only (no code).

### P01 Human Interaction
| Feature | St | Evidence |
|---|---|---|
| Voice commands, push-to-talk | I | `panel.py` (button hold), `listen.record_held`, `ptt.Actor.accept` |
| Streaming speech recognition | P | `stt.py` Vosk, grammar pass then free pass; utterance-at-a-time, not streaming partials to the planner |
| Wake word | I | `handsfree.py` loudness gate, acts only when addressed ("Layla") |
| Text input | I | `voice-os run "phrase"` (`__main__.py:45`) |
| Voice output | I | `speech.py` Piper `en_US-amy-medium`, espeak fallback |
| Interruptions / barge-in | P | Stop by voice and button (`ptt.Actor.halt`, `panel.stop_now`); interrupting a spoken reply not found (VOI-003) |
| Replaceable ASR/TTS behind stable interfaces | — | concrete classes only; AGENTS.md §4 allows a `Protocol` only with two implementations |
| Remote devices | — | none |

### P02 Intent and Goal Understanding
| Feature | St | Evidence |
|---|---|---|
| Typed intent | P | `parse.Command` kinds, `files.FileIntent`, `taskplan` parts; per-path types, no common type |
| Goals, constraints, preferences, deadlines, completion criteria, uncertainty, dependencies | P | dependencies and `expects` per step (`taskplan.py`, `contracts.Capability.expects`); budgets only for "long task" (`longtask.LongRequest`); the rest — |
| "Not an unstructured string to an LLM" | P | the model never names a capability or tier (`planning.py` docstring, `stepcheck.py`); the goal itself is still a string |

### P03 Cognitive Intelligence
| Feature | St | Evidence |
|---|---|---|
| Interchangeable providers | I | `llm.CloudModel` for every OpenAI-compatible provider, `assistant` local Ollama and Claude, `ModelChain` fallback |
| Capability-based routing | P | routes by purpose (`report.PURPOSES`: plan, check, summary, code, change) and configured order; no capability declarations per model |
| Model decisions never authorise tools | I | tier from `registry.tier_for`, never model output (`registry.py:313` docstring; `stepcheck.py`) |
| Consent before external calls | I | `registry.ROUTED` binder + `route_tier` (cloud route = tier 2) (`registry.py:1127-1150`); `cloud_*` switches (`report.py:50-95`) |

### P04 Autonomous Planning
| Feature | St | Evidence |
|---|---|---|
| Deterministic task runtime first | I | `orchestrator.Orchestrator`, `recipes.py`, `fileplan.py` |
| Goal decomposition, typed task graph | P | `taskplan` parts + steps + dependencies; flat, one level |
| Dynamic / failure-aware replanning | P | `autopilot` replans at most twice; `recovery` classes |
| Resource-aware planning | — | none (the local model choice by free memory is in P03) |
| Human-approval checkpoints | I | tier 2/3 steps wait (`runtime.py:631-652`) |
| Explicit completion criteria | P | per-step `expects`; whole-goal criteria only as the model's final check (`autopilot`) |

### P05 Multi-Agent Orchestration
| Feature | St | Evidence |
|---|---|---|
| Agent registry, capability declarations | P | `agentjobs` fixed agent specs (Claude Code, Codex) with version check; capability *packs* are a plugin registry for tools, not agents |
| Supervisor-worker, typed delegation | P | `agentpipes`: sequential stages, earlier answers as quoted data |
| Bounded concurrency, depth limits, quotas | P | one job per agent at a time; no depth (no agent delegates); no quotas |
| Lifecycle monitoring | I | board, "what are the agents doing", Stop/Quit end every job (`agentjobs.stop_all`) |
| Delegated authority ≤ granted | I | jobs are read-only by request text and refused forbidden flags (`agentjobs.py:123`), and never use Voice OS's `state/` (S2 agent-jobs-lifecycle); note: refusing `state/` is not a read boundary for Codex's sandbox (S2 known limit) |
| Result validation, conflict detection | P | "compare the answers"; no automatic validation |

### P06 Security and Governance
See SECURITY_BOUNDARY_MAP.md for locations. Default-deny allowlist **I**; fine-grained per-capability tiers **I**;
exact-target binding **I** (`ActionSpec.digest`, `targets.py`); external-data consent **I**; least-privilege tools **P**
(allowlisted argv, no shell; jobs read-only by instruction); temporary credentials **—**; credential isolation **P**
(keys only from env / `~/.config/voice-os/.env`, scrubbed from prompts); tamper-evident audit **—** (append-only file,
no hash chain); redaction **I**; approval expiry **I** (15 s, `runtime.py:47`; 30 s for actor questions, `ptt.py:119`); capability revocation **P**
(Stop drops grants and leases; no per-capability revoke); risk classification **I**; emergency cancellation **I**
(Stop). Add-on install is tier 3 (`installcap.py:192`), the stronger rule the directive asks to keep.

### P07 Autonomous Execution Kernel
| Feature | St | Evidence |
|---|---|---|
| Job lifecycle, durable state | P | `taskstore.py` SQLite schema 4 (tasks, steps, specs, budgets, checkpoints); `autopilot.json` written whole; three state vocabularies |
| Queues, worker supervision, pools | — | one step at a time in-process; agent jobs are separate sessions |
| Process isolation | P | helpers in their own session/process group (`start_new_session=True`), killed by group (`cancel.py`); no sandbox |
| Checkpointing, recovery after restart | I | `longtask`, `taskstore` checkpoints, resume without repeating verified steps (Phase 11, merged) |
| Cancellation, timeouts | I | `CancelToken` child tokens, SIGTERM then SIGKILL after 0.3 s (`cancel.py:28`; agent jobs 0.4 s, `agentjobs.py:82`), per-capability `timeout_s` |
| Retries without blind side-effect repeats | I | only idempotent tier ≤ 1 (`runtime.py:689-690`); "may have happened" steps wait for approve |
| Idempotency / reconciliation / compensation | P | `idempotent` flag per capability; file journal put-back (`filejournal.py`); no general saga |
| Completed answers survive cleanup; persistence failure doesn't crash | P | agent answers saved before leftover cleanup (S2 agent-pipelines-robustness); failed save handled; disk-full not benchmarked |
| Resource quotas | — | none beyond step/time budgets |

### P08 Perception and World State
Active app and window **I** (`contracts.observe_context`, `dictation.window_in_use`); browser tabs and verified URLs
**P** (exact only with the Bridge add-on; title-only otherwise, open decision 4); filesystem and repository state
**P** (approved roots; read-only git); processes **P** (`procctl`, `xping`, own apps only); hardware **P** (`memwatch`,
`sysinfo`); devices **—**; provenance and timestamps **P** (`ContextSnapshot.sources` and `captured_at`; perception
`UIElement` source + confidence); OBSERVED/INFERRED/VERIFIED/UNKNOWN/STALE **—** as a vocabulary (only "stale",
`snapshot.STALE`).

### P09 Verification and Evaluation
Tool-result verification **P** (every capability has `verify`; 60 of 145 self-reported); filesystem postconditions
**I** (`filejournal`, `fileops`); browser navigation proof **I/P** (`pageverify`, address read-back with the Bridge;
title-only counts as likely success); test execution evidence **I** (`devtools`); repository verification **P**; user
acceptance criteria **—**; regression detection **I** for the code (2434 tests) but not as a runtime feature; security
evaluation **I** offline (36-workflow simulated benchmark, injection set); fault injection **I** in tests
(`tests/faults.py`, `Faults.on_grant`). "Not reported successful unless conditions hold": `contracts.classify` reads
the outcome from audit records (`contracts.py:515`), and an unverified step is not "verified".

### P10 Memory and Knowledge
Conversation context **I** (`Runtime.notes`, session); episodic task memory **I** (`taskstore`); semantic **—**;
procedural **P** (`recipes`, hand-written); project-specific **I** (`contextstore` project-keyed, Phase 8 M8.4);
execution history **I** (`audit.jsonl`, `recall`); world-state observations **P** (checkpoint `produced()`, 300 chars);
access control **P** (files 600/700); provenance and age in recall **I**; retention **P** (7-day expiry, S3 adds
per-report retention); versioning **P** (`PRAGMA user_version`); forgetting **I** (forget queue survives a crash);
recovery after persistence failure **P** (pending writes, not forgets, lost on a crash).

### P11 Learning and Optimization
Model, tool, strategy or resource selection learned from results **—**. What exists: the simulated benchmark and its
counters (`scripts/benchmark.py`), `scripts/plan_eval.py` (never run against a provider), a model without credit
skipped for 10 minutes (`feat/deepseek-routes`, merged), and the local model chosen by free memory (`models.py`).
Nothing changes configuration by itself, which matches the directive's "begin with explicit benchmark results and
human-reviewed configuration changes".

### P12 Observability and System Management
Structured logging **P** (JSONL audit and logs, no levels); correlated tracing **—** (task and step ids only,
NFR-005); metrics **—**; resource monitoring **P** (`memwatch`); task replay **—**; failure classification **I**
(`recovery.py:27-34`); audit correlation **P** (task/step ids, approval request ids); agent execution visualisation
**P** (spoken board, details window); configuration snapshots **—**; benchmarking **P** (offline only); secret-safe
observability **I** (`audit.redact`, usage log keeps numbers only, `llm.record_usage`).

## 3. Parameterisation and configuration (directive §3)

Configuration today is six plain-text files in `config/` (`agent.txt`, `approved-roots.txt`, `cloud-models.txt`,
`github-owner.txt`, `local-model.txt`, `spoken-names.txt`) plus `state/settings.json`. `report.load_settings`
(`report.py:64-95`) parses `agent.txt`: unknown names and bad values silently keep the defaults, there is no schema,
version, validation report or precedence order, and defaults are permissive for two consent switches
(`cloud_page_text = True`, `cloud_files = True`; files still need a tier-2 approve on a cloud route). Many limits are
constants in code (approval 15 s (`runtime.py:47`) and 30 s (`ptt.py:119`), 10 steps/300 s (`orchestrator.py:59-60`), 30 steps/2 replans, `REUSE_SECONDS`, `GRACE_SECONDS`). Status:
**partial**; a typed, versioned, validated parameter schema is **proposed-only**.

## 4. The proposed repository boundaries (directive §8), evaluated

Mapping every module to one boundary (`tools/planes.tsv`) gives the groups below
(`tools/plane_report_output.md`):

| Boundary | Modules | Lines | Fits as a package today? |
|---|---:|---:|---|
| adapters/browser, desktop, filesystem, coding, system, writing | 48 | 22,671 | as a namespace yes; they import interaction (`dictation`, `parse`, `text`) and security (`files`) back |
| interaction | 19 | 9,240 | `ptt.Actor` (1,945 lines) is the hub of everything (fan-out 46) |
| kernel / execution | 7 / 5 | 4,371 / 1,789 | `runtime` imports `registry`, which imports 38 implementations |
| planning | 7 | 2,878 | close; `stepcheck` defers into `ptt` |
| cognition | 6 | 2,964 | `llm ↔ assistant` cycle |
| security | 5 | 2,637 | `policy` and `approvals` are clean; `registry` and `targets` are composition roots, not policy |
| world_state | 7 | 3,563 | |
| memory | 3 | 2,045 | |
| contracts | 3 | 728 | `contracts.py` defers into `dictation`, `pagecontrol`, `targets` |
| agents | 3 | 2,386 | external coding agents only |
| verification | 2 | 351 | most verification lives in each capability's `verify` |
| observability / configuration / dashboard | 2 / 3 / 2 | 357 / 576 / 2,327 | |
| learning, benchmarks, documentation | 0 | 0 | `scripts/` and `tests/benchmark_*` hold benchmarks; `docs/` is documentation |

29 boundary pairs import each other (DEPENDENCY_GRAPH.md §4). **Conclusion:** the section 8 boundaries are a sound
*target vocabulary*, but moving code into them now would only rename the tangle. The directive's own rule fits: "do
not move working code unnecessarily; favour incremental extraction and compatibility adapters; start with a modular
monolith". The first boundary that can exist cleanly is a new `contracts` leaf that imports nothing from `voice_os`.

## 5. Every module

Columns: lines; primary plane; other planes; proposed boundary; status; test files that import it directly (a module
with 0 may still be exercised through an importer); evidence. Generated from `tools/planes.tsv` and
`tools/import_graph.json`.

| Module | Lines | Plane | Other planes | Boundary | Status | Tests | Evidence |
|---|---:|---|---|---|---|---:|---|
| `__init__` | 3 | X | - | - | implemented | 0 | package marker, __version__ 1.0.0 (pyproject says 0.1.0) |
| `__main__` | 387 | P01 | P12 | interaction | implemented | 7 | CLI: panel (default), listen, check, memory, hear, install, uninstall, autostart, bridge, run (__main__.py:32-45) |
| `a11y` | 700 | P08 | P07 | adapters/desktop | implemented | 8 | AT-SPI focus-safe fields; refuses stale frame, password field, duplicate tab |
| `actorschedules` | 384 | P07 | P01 | kernel | implemented | 0 | schedules made/listed/cancelled by voice, moved out of ptt (NFR-005.2); no test imports it directly, reached through the actor |
| `agent` | 166 | P02 | P04 | planning | implemented | 8 | splits one breath into commands before command verbs |
| `agentjobs` | 1329 | P05 | P07 P06 | agents | partial | 5 | coding agents as read-only jobs only; process identity same_process (agentjobs.py:591); S3 memory-durability branch changes it |
| `agentpipes` | 949 | P05 | P04 | agents | partial | 1 | read-only pipelines, earlier answers as quoted data, one approve submit per pipeline |
| `agents` | 122 | P05 | - | adapters/coding | implemented | 2 | opens Claude Code / Codex / Copilot Chat in VS Code by fixed entry point |
| `amo` | 153 | P07 | - | adapters/browser | implemented | 3 | addons.mozilla.org search |
| `appcatalog` | 608 | P07 | P08 | adapters/desktop | implemented | 6 | installed apps from desktop entries (pack) |
| `approvals` | 261 | P06 | P12 | security | implemented | 6 | Broker: one waiting request, digest-bound, single use, expiry, Stop cancels, lease for LEASABLE tier 2 (approvals.py:40-260) |
| `apps` | 199 | P07 | P06 | adapters/desktop | implemented | 6 | allowlisted app launch only |
| `assistant` | 352 | P03 | P10 | cognition | implemented | 20 | read-only answers about an approved project, local Ollama or Claude |
| `audit` | 160 | P12 | P06 P10 | observability | partial | 22 | append-only redacted JSONL (audit.py:130 redact); never rotated (no rotation code in audit.py); no trace id |
| `autofix` | 108 | P05 | P06 | agents | implemented | 1 | "fix the failing tests": one approve opens a bounded tier-2 lease |
| `autopilot` | 1092 | P04 | P07 P09 | planning | partial | 8 | observe-plan-validate-execute-verify loop; fixed limits only; 1092 lines (budget); S3 autopilot-reporting branch changes it |
| `awareness` | 164 | P08 | P03 | world_state | implemented | 1 | windows and OCR words of the front window; screenshot deleted after read |
| `bridge` | 656 | P08 | P07 | adapters/browser | implemented | 11 | paired Firefox add-on (0.2.2) reports page controls; live MANUAL-PENDING |
| `browse` | 556 | P07 | P08 | adapters/browser | implemented | 1 | read page, find text, tabs, GitHub READMEs (OCR) |
| `cancel` | 186 | P07 | P06 | execution | implemented | 60 | CancelToken with child tokens; process-group SIGTERM then SIGKILL after grace (cancel.py:133-175) |
| `choose` | 1258 | P03 | P07 | cognition | implemented | 1 | choose among options a window shows (pack) |
| `clicks` | 703 | P07 | P06 P09 | adapters/desktop | implemented | 3 | click by words via OCR; tier_for_label (clicks.py:149) |
| `clireadings` | 420 | P01 | - | interaction | implemented | 1 | shapes a command's scrubbed output for listening |
| `clispeak` | 517 | P02 | P07 P06 | adapters/system | implemented | 1 | plain words to one allowlisted command line, no shell, no model (pack) |
| `codehelp` | 344 | P03 | P09 | adapters/coding | implemented | 5 | read-only git and test-failure explanations; S3 process-and-git branch changes it |
| `commands` | 595 | P07 | P06 | execution | implemented | 7 | allowlisted argv, never a shell; tier_of (commands.py:375); S3 branch hardens git reads |
| `context` | 1609 | P08 | - | world_state | implemented | 1 | "where am i": app, parts, what they show (pack); OCR calibrated on one VS Code window (ARCHITECTURE section 14) |
| `contextstore` | 1234 | P10 | P06 | memory | partial | 4 | state/context.sqlite3 schema 2 (contextstore.py:54); pending memory writes lost on a crash (S2 report); S3 durability branch changes it |
| `contracts` | 548 | X | P06 P07 P09 | contracts | partial | 16 | Observation, ObservedTarget, DesktopContext, ActionRequest, Capability, TargetRef, ActionSpec (SPEC_FORMAT 4), ActionResult, Outcome; unversioned except ActionSpec; no GoalSpec/TaskSpec/AgentManifest |
| `controls` | 1415 | P02 | P07 | interaction | implemented | 12 | phrase tables to commands for page, media, volume, YouTube, computer; no model |
| `copying` | 79 | P07 | P06 | adapters/desktop | implemented | 2 | copy selection; paste only into a proven field |
| `desktop` | 438 | P07 | P08 | adapters/desktop | implemented | 11 | X11 keyboard, mouse, clipboard, windows (xdotool, wmctrl) |
| `desktopitems` | 179 | P07 | - | adapters/filesystem | implemented | 2 | folders on ~/Desktop by name (pack) |
| `devtools` | 231 | P09 | P07 | adapters/coding | implemented | 4 | runs an approved project's declared tests; says what failed |
| `dictate` | 205 | P01 | - | interaction | experimental | 1 | prototype "voice-os listen" path only (Engine at __main__.py:200); no tier, approval or field proof, so never presses Enter |
| `dictation` | 1386 | P01 | P08 | interaction | implemented | 7 | dictation into the field in use; terminals never a target |
| `draft` | 31 | P01 | - | interaction | implemented | 1 | private in-memory dictation draft |
| `editor` | 120 | P07 | - | adapters/coding | implemented | 2 | open an approved project file in VS Code at a line |
| `engine` | 240 | P01 | - | interaction | experimental | 5 | prototype listen engine: transcript to writing or action; only __main__ constructs Engine (__main__.py:200) |
| `everyday` | 168 | P01 | - | interaction | implemented | 1 | time, date, timers, reminders kept in memory only |
| `extension` | 704 | P07 | P06 | adapters/browser | implemented | 4 | add-on download in a throwaway profile |
| `extract` | 86 | P03 | - | cognition | implemented | 1 | Luhn key sentences, the no-model fallback |
| `fileagent` | 812 | P08 | P03 | adapters/filesystem | implemented | 3 | files by what they are (pack) |
| `filejournal` | 695 | P07 | P09 | execution | implemented | 2 | write-ahead journal, renameat2 NOREPLACE, verify each change, put back |
| `fileops` | 722 | P07 | P06 | adapters/filesystem | implemented | 1 | organize, move, rename, put back (pack) |
| `fileplan` | 642 | P04 | - | planning | implemented | 2 | file goals as a Plan of operations before anything changes |
| `files` | 983 | P06 | P10 | security | implemented | 34 | approved roots only; secret_line/secret_name/is_secret/scrub_text (files.py:440-647) |
| `fixes` | 232 | P07 | P03 | adapters/coding | implemented | 1 | proposes a fix across failing files; nothing written before approve |
| `folderpick` | 527 | P03 | P08 | adapters/filesystem | implemented | 2 | folders by purpose (pack) |
| `folders` | 108 | P07 | - | adapters/filesystem | implemented | 1 | open a listed home folder in Thunar, verified by window |
| `forms` | 1079 | P07 | P06 | adapters/browser | partial | 7 | inspect, preview fill (tier 2), submit after approve submit (tier 3); Phase 7 form effect-verification open (STATUS) |
| `fuzzy` | 682 | P02 | - | interaction | implemented | 2 | did-you-mean for misheard commands |
| `handsfree` | 356 | P01 | P06 | interaction | implemented | 4 | loudness gate, addressed speech only; hands-free tier 3 needs "Layla, approve submit" |
| `hints` | 694 | P01 | P08 | adapters/desktop | implemented | 2 | "show numbers" from OCR (pack) |
| `homefiles` | 190 | P07 | - | adapters/filesystem | implemented | 1 | read-only questions about home folders |
| `installcap` | 207 | P07 | P06 | adapters/browser | implemented | 5 | install a named add-on; tier 3 (installcap.py:192); SPEC section 9 says tier 2 (open decision 1) |
| `keyactions` | 1922 | P07 | P06 | adapters/desktop | implemented | 5 | keys, pointer, wheel per app with tiers in code (pack) |
| `layla` | 78 | P01 | - | interaction | implemented | 1 | name, self-introduction, spoken settings |
| `lifecycle` | 256 | P12 | - | configuration | implemented | 5 | single instance (flock), autostart/menu entries, quiet error log, settings.json |
| `listen` | 303 | P01 | - | interaction | implemented | 3 | microphone loop (arecord); panel uses its recording functions |
| `llm` | 876 | P03 | P06 | cognition | implemented | 8 | ChatModel Protocol, CloudModel, ModelChain, routes; scrub on every cloud prompt (llm.py:343-344); credits logged, never capped |
| `longtask` | 365 | P04 | P07 | kernel | implemented | 1 | step and time budget, checkpoint after each verified step, resume |
| `makefiles` | 291 | P07 | - | adapters/filesystem | implemented | 1 | new folders and text files, tier 1 |
| `media` | 397 | P07 | - | adapters/desktop | implemented | 2 | MPRIS playback and volume |
| `memwatch` | 197 | P12 | P08 | observability | implemented | 2 | memory of Voice OS and the machine from /proc, one line a minute |
| `menus` | 180 | P07 | - | adapters/desktop | implemented | 0 | menus by Alt mnemonic per program; reached in tests through the actor (tests/test_menus.py) |
| `models` | 288 | P03 | P11 | cognition | implemented | 1 | local model chosen by what is installed and fits in free memory (Ollama /api/tags, /api/ps) |
| `motion` | 102 | P01 | P07 | adapters/desktop | implemented | 3 | visible pointer glide and paced typing |
| `options` | 582 | P08 | P03 | world_state | implemented | 9 | options a window shows, from the accessibility tree |
| `orb` | 930 | P01 | P12 | dashboard | implemented | 3 | floating orb showing what was heard and answered (pack) |
| `orchestrator` | 490 | P07 | P04 | kernel | partial | 4 | several-step task, every step planned into an ActionSpec first; fixed limits 10 steps / 300 s (KNOWN_LIMITS FLOW-002) |
| `organize` | 191 | P07 | - | adapters/filesystem | implemented | 1 | move a download, tier 2, approval names the file |
| `packs` | 129 | X | P05 | contracts | implemented | 3 | capability pack loader: 20 modules via importlib (packs.py:57-77); no pack versions (INT-008) |
| `pagecontrol` | 1279 | P07 | P08 | adapters/browser | implemented | 16 | page keys, scrolling, YouTube results in the last-used Firefox |
| `pageverify` | 233 | P09 | - | verification | implemented | 1 | several observations compared after a browser action, never one alone |
| `panel` | 1397 | P01 | P12 | dashboard | implemented | 9 | the window behind the orb; Stop and Pause buttons (panel.py:880) |
| `parse` | 830 | P02 | P01 | interaction | implemented | 28 | one transcript to a command; grammar phrases |
| `patches` | 706 | P07 | P06 | adapters/coding | implemented | 4 | local model proposes a diff; nothing written before approve |
| `patchfiles` | 198 | P07 | P06 | execution | implemented | 1 | bounded snapshots, directory fds, O_NOFOLLOW; not a compare-and-swap (docstring) |
| `paths` | 120 | X | P06 P10 | configuration | implemented | 9 | ROOT/STATE; private 600/700 state, whole-file writes (paths.py:15-40); S3 durability branch changes it |
| `perception` | 618 | P08 | P09 | world_state | partial | 2 | UIElement fusion of Bridge, AT-SPI, OCR with source and confidence; feeds only "what can i click" and "where is" (PROGRAM_PHASES p9) |
| `planning` | 182 | P04 | P03 | planning | implemented | 1 | model plans only in known command phrases |
| `policy` | 18 | P06 | - | security | partial | 2 | gate(tier, read_only, dry_run), 18 lines; called only from Runtime._begin_step (runtime.py:587) |
| `procctl` | 736 | P07 | P06 | adapters/desktop | implemented | 2 | quit/force quit/restart allowlisted apps; S3 branch makes force quit tier 3 |
| `projectreport` | 242 | P07 | P03 | adapters/coding | implemented | 3 | written project summary without a model |
| `projects` | 285 | P08 | - | world_state | implemented | 2 | which approved project is meant; open in VS Code |
| `ptt` | 1945 | P01 | P02 P04 P06 P07 | interaction | implemented | 25 | the Actor: every turn, approvals of its own, Stop (ptt.py:1070 halt); 1945 lines, 46 imports |
| `recall` | 91 | P10 | P12 | memory | implemented | 1 | recent verified actions from the audit log |
| `recipes` | 184 | P04 | - | planning | implemented | 1 | plans for common goals without a model |
| `recovery` | 115 | P07 | P09 | execution | implemented | 1 | failure classes (recovery.py:27-34); bounded recovery for 3 of them |
| `registry` | 1150 | P06 | P05 P09 | security | implemented | 37 | CAPABILITIES (145, 70 from packs: docs/CAPABILITIES.md), validate, tier_for (registry.py:313), ROUTED consent routes (registry.py:1127) |
| `remember` | 720 | P10 | P01 | memory | implemented | 3 | what is remembered, said and forgotten by voice (pack) |
| `report` | 200 | P03 | P10 | configuration | implemented | 11 | AgentSettings from config/agent.txt (report.py:50-95): autonomy, cloud_* switches, providers, routes; unknown names keep defaults |
| `research` | 131 | P07 | - | adapters/browser | implemented | 2 | research sites by name |
| `resultlist` | 62 | P07 | - | adapters/browser | implemented | 0 | search results by count (pack); tested through the actor |
| `resume` | 69 | P07 | - | adapters/writing | implemented | 1 | fact-preserving local resume templates |
| `revision` | 34 | P01 | - | interaction | implemented | 0 | bounded regex typography corrections |
| `rewrite` | 104 | P03 | P01 | cognition | implemented | 0 | local-model rewrites of a draft as a preview; no test imports it directly |
| `runtime` | 1261 | P07 | P06 P09 P12 | kernel | implemented | 25 | plan, gate, approve, bind target, run, verify, audit (runtime.py:466-845) |
| `schedules` | 1005 | P07 | - | kernel | implemented | 1 | in-app schedules and download trigger; run only while Voice OS runs |
| `screen` | 593 | P08 | P07 | adapters/desktop | implemented | 17 | OCR words and click points (Tesseract) |
| `session` | 204 | P10 | P01 | interaction | experimental | 6 | writing session of the prototype listen engine (ARCHITECTURE section 13) |
| `sites` | 2368 | P07 | P06 | adapters/browser | implemented | 6 | allowlisted pages only; address never from the transcript |
| `snapshot` | 149 | P08 | P06 | world_state | implemented | 1 | ContextSnapshot with a source per field, freshness by tier (snapshot.py:40-103) |
| `speech` | 284 | P01 | - | interaction | implemented | 2 | Piper voice (Amy, "layla"), espeak fallback |
| `stepcheck` | 107 | P04 | P06 | planning | implemented | 2 | a model's plan step checked in code into an ActionSpec |
| `stt` | 187 | P01 | - | interaction | implemented | 2 | offline Vosk speech to text |
| `supervise` | 395 | P07 | P01 | kernel | partial | 1 | show plan, pause/resume task, retry after check, why failed; speech during a step reaches it only through Actor.supervisor.handle (STATUS) |
| `sysinfo` | 156 | P08 | - | world_state | implemented | 1 | memory and disk, read-only |
| `targets` | 225 | P06 | P08 | security | implemented | 1 | bind a target and compare it immediately before execution (identities and hashes only) |
| `task` | 51 | X | P07 | contracts | implemented | 10 | Task/Step dataclasses |
| `taskplan` | 505 | P04 | P02 | planning | implemented | 4 | checked plan: parts, steps, dependencies; <data> rule in the prompt (taskplan.py:471) |
| `taskstore` | 471 | P07 | P10 | kernel | implemented | 9 | state/tasks.sqlite3 schema 4 (taskstore.py:49), steps, specs, budgets, checkpoints |
| `termagents` | 380 | P05 | P01 | adapters/coding | implemented | 0 | dictation into Claude Code's or Codex's terminal box; Enter only after approve submit (pack); no test imports it directly |
| `testgen` | 104 | P07 | P03 | adapters/coding | implemented | 0 | propose a pytest file; written only after approve; no test imports it directly |
| `text` | 85 | X | P01 | interaction | implemented | 2 | spoken punctuation and phrase helpers |
| `visualcheck` | 118 | P09 | - | verification | partial | 1 | whole-window before/after Signature; region signatures not built (PROGRAM_PHASES p9) |
| `webcatalog` | 501 | P07 | - | adapters/browser | implemented | 1 | about 160 sites by name (pack) |
| `webplace` | 430 | P07 | - | adapters/browser | implemented | 1 | any other place by name (pack) |
| `webresults` | 96 | P07 | - | adapters/browser | implemented | 1 | search results by rank from page data |
| `windows` | 293 | P07 | P09 | adapters/desktop | implemented | 10 | maximize/minimize/restore/close checked against the window manager |
| `writing` | 519 | P07 | P01 | adapters/writing | implemented | 1 | insert into Mousepad and read it back |
| `xping` | 199 | P08 | - | adapters/desktop | implemented | 1 | _NET_WM_PING run as its own process (python -I) |
