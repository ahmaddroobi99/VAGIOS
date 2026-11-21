# Final architecture

**Canonical for the release.** The architecture of Voice OS (Layla, AIOS) as the code at `main` `19b68814`
implements it. Every claim names its source: `file.py:line` is under `src/voice_os/` unless another folder is
given, and the line is the one at `19b68814`. Earlier architecture documents are history and are partly stale; §15
lists where they disagree with the code: [../ARCHITECTURE.md](../ARCHITECTURE.md),
[../SYSTEM_DESIGN_CURRENT.md](../SYSTEM_DESIGN_CURRENT.md) (a dated `9096ede6` snapshot),
[../SYSTEM_DESIGN_HANDOFF.md](../SYSTEM_DESIGN_HANDOFF.md) (2026-11-02), [GENERAL_OS_DESIGN.md](GENERAL_OS_DESIGN.md).

Release commit: @@FINAL:release-commit@@. If the release differs from `19b68814` in `src/`, rerun
`scripts/arch_inventory.py --groups docs/aios/WS10_PROPOSED_PACKAGES.json` and check §13; the effect-guard change
(@@FINAL:effect-guard-merge@@) touches `authgate.py` and the primitive modules and moves line numbers there, and the
F1 fix `da844438` (`Gateway.withdraw`, on `chore/finish-2026-11-21`) moves lines in `authgate.py`, `runtime.py` and
`writing.py`.

How this was built: the static inventory `scripts/arch_inventory.py` (`ast` only; nothing imported or run) wrote
[ARCH_INVENTORY.json](ARCH_INVENTORY.json) and [ARCH_INVENTORY.md](ARCH_INVENTORY.md); the component facts were read
from the source by three independent read-only passes and spot-checked by this batch; nothing was run against the
live system.

## 1. The system in numbers

| Item | Value | Source |
|---|---|---|
| Python modules under `src/voice_os/` | 185 (138 top-level files, plus the packages `console/` 12, `studio/` 16, `theater/` 13, `nav/` 6), 79,074 lines | ARCH_INVENTORY.json `totals` |
| Internal import edges | 622 eager, 382 lazy (inside a function), 25 dynamic (module names in `packs.MODULES` and `console.apps.APPS`), 4 under `TYPE_CHECKING` | same |
| Import cycles | 0 over eager imports; 4 over eager + lazy (61, 4, 2, 2 modules); 4 with dynamic edges (the largest 84) | §13 |
| Largest modules (lines) | `sites` 2,394; `keyactions` 1,944; `ptt` 1,822 (at its size budget, `tests/test_size_budget.py:20`); `authgate` 1,664; `context` 1,617 | ARCH_INVENTORY.md |
| Most imported | `paths` 50 modules; `cancel` 35; `packs` 30; `files` 29; `dictation` 28; `llm` 23; `contracts` 20 | same |
| Capabilities | 159 in the registry (84 from 23 packs) plus `install_extension` in the browser runtime (`installcap.py:32`) | [FINAL_CAPABILITY_INVENTORY.md](FINAL_CAPABILITY_INVENTORY.md) |
| Effect guard | `authgate.MODE = "off"` (`authgate.py:699`); `require` returns at once when off (`authgate.py:766`) and no primitive calls it at `19b68814` | at the release: @@FINAL:effect-guard-merge@@ |
| Schemas | task store 4 (`taskstore.py:65`), context store 2 (`contextstore.py:57`), effect events `aios.effect-event/2`, capability contract 2 | as named |

## 2. System context

```mermaid
flowchart TB
    Person([Person at the desk])
    subgraph Host["Linux desktop, X11 (XFCE), one user"]
        VOS["Voice OS process<br/>(panel + Actor, or voice-os run / listen)"]
        Apps["Desktop applications<br/>Firefox, VS Code, Mousepad, Thunar, terminals"]
        Tools["Desktop helpers started per call<br/>xdotool, wmctrl, xprop, xwininfo, xclip,<br/>import/convert, tesseract, arecord, Piper/aplay, espeak"]
        Addon["Voice OS Bridge add-on in Firefox<br/>(optional, paired by the person)"]
        Ollama["Ollama on 127.0.0.1:11434<br/>(existing service, optional)"]
        Agents["claude / codex command lines<br/>(read-only background jobs)"]
        State[("state/ and config/<br/>in the repository")]
        Home[("The person's files under home")]
        Browser2["Default browser showing the Console"]
    end
    Cloud["Cloud model providers over HTTPS<br/>(OpenAI-compatible routes, Claude API)"]
    Person -- "speech, button, Escape, typed phrase" --> VOS
    VOS -- "orb, details window, spoken reply" --> Person
    VOS -- "argument lists, never a shell" --> Tools
    Tools -- "keys, pointer, clipboard, window moves" --> Apps
    Addon -- "long poll on 127.0.0.1:47863, token" --> VOS
    VOS -- "loopback HTTP" --> Ollama
    VOS -- "consented, scrubbed prompts" --> Cloud
    VOS -- "Popen, new session" --> Agents
    Agents --> Cloud
    VOS <--> State
    VOS -- "journaled moves, reads under approved roots" --> Home
    Browser2 -- "GET with X-Console-Token, 127.0.0.1:<free port>" --> VOS
```

Sources: launch `__main__.py:27-113`; window `panel.py:257-300`; helpers `desktop.py`, `screen.py` (§4); Bridge
`bridge.py:42-43, 343`; Ollama `assistant.py:224-245`; cloud `llm.py:275-276`; agent jobs `agentjobs.py:266-276`;
console `console/server.py:44, 57`.

## 3. Components

```mermaid
flowchart LR
    subgraph Entry["Entry and interface"]
        main["__main__"]; panel["panel / orb"]; engine["engine (listen path)"]
    end
    subgraph Speech["Speech"]
        listen["listen / stt / handsfree"]; speech["speech (Piper, espeak)"]
    end
    subgraph Interp["Interpretation"]
        ptt["ptt.Actor"]; parse["parse / controls / packs"]
    end
    subgraph Exec["Execution contracts"]
        runtime["runtime"]; registry["registry + packs"]; contracts["contracts"]
    end
    subgraph Auth["Authorization and evidence"]
        authgate["authgate.Gateway + EffectLog"]; authz["authz (vocabulary, OWNER_TIERS)"]
        approvals["approvals.Broker"]; policy["policy"]; audit["audit.AuditLog"]
    end
    subgraph Plan["Planning and tasks"]
        autopilot["autopilot"]; taskplan["taskplan"]; orch["orchestrator"]; taskstore["taskstore"]
    end
    subgraph Mem["Memory"]
        ctx["contextstore"]; remember["remember"]; recall["recall"]
    end
    subgraph Models["Models and disclosure"]
        consent["consent.Gated"]; cloudsend["cloudsend"]; llm["llm.ModelChain"]; models["models (Ollama)"]
    end
    subgraph Adapt["Adapters"]
        desktop["desktop"]; screen["screen"]; a11y["a11y"]; bridge["bridge"]; browse["browse / pagecontrol"]
        fileops["fileops / filejournal"]; agentjobs["agentjobs / agentpipes"]
    end
    subgraph AppsPk["Local apps"]
        console["console/"]; studio["studio/"]; theater["theater/"]
    end
    main --> panel & engine & console & studio & theater
    panel --> listen & ptt & speech
    engine --> runtime
    ptt --> parse & runtime & orch & autopilot & consent & authgate
    autopilot --> taskplan & orch & consent
    orch --> taskstore & runtime
    runtime --> registry & contracts & authgate & ctx & audit
    registry --> desktop & screen & browse & fileops & agentjobs & remember & recall
    authgate --> authz & approvals
    consent --> authgate & llm
    llm --> models
    browse --> screen & bridge
    screen --> a11y & desktop
    console -.->|dynamic import| studio & theater
```

The arrows are the main runtime paths, not every import (ARCH_INVENTORY.json has every edge). `authgate` imports
only `authz`, `approvals` and `paths` (`authgate.py:109-129`; pinned by `tests/test_authgate.py`), so the
authorization boundary sits outside the import tangle of §13.

### 3.1 Component table, part 1: role, entry, interfaces, dependencies, state

"Imports / fan-in" counts internal modules (eager, lazy and dynamic imports); the full lists are in ARCH_INVENTORY.json.

| Component | Responsibility | Entry points | Public interfaces | Imports / fan-in | State owned |
|---|---|---|---|---|---|
| `__main__` | Command line: parse, dispatch; no subcommand means `panel` (`__main__.py:66`) | `voice-os` console script → `main` (`pyproject.toml`; `__main__.py:27`, `:429`) | `main` :27, `build_actor` :266, `answer_phrase` :329, `effect_log` :253, `CommandLinePilot` :230 | 28 / 0 | `run`: `state/audit.jsonl` (source "command line", :299), `effects.jsonl` (:253-263); reads but never writes `autopilot.json` (:247-248, :333); `bridge on/off` writes `settings.json` (:194-198) |
| `panel` | The visible app: orb, details window, push-to-talk and hands-free (`panel.py:1-7`) | `__main__._panel` → `run_panel` (`panel.py:257`) → `Panel.run` (:289); GTK loop `self._gtk.main()` (:830) | `run_panel` :257, `Panel` :310, `stop_now` :889, `_listen_and_act` :1004, `decode_hold` :209 | 33 / 2 | `state/panel.lock` (:270), `logs/panel.log` (:278), `show-details.request`, `settings.json`; composes the Actor's stores: `audit.jsonl` :333, `tasks.sqlite3` :349, `approvals.jsonl` :350, `effects.jsonl` :352, `context.sqlite3` :354, `schedules.json` :356, `autopilot.json` :371 |
| `ptt` | `Actor`: one transcript to a checked action (`ptt.py:191-192`) | built by `Panel.__init__` (`panel.py:330`) and `build_actor` (`__main__.py:292`) | `Actor` :191, `accept` :376, `halt` :1027, `quit` :1063, `_ask_confirm` :1146, `_run_one` :1256 | 50 / 4 | none of its own; one `Broker` and one `Gateway` per actor (:250-252); `profile.json`, `resume-drafts/` (:228) |
| `engine` | The older `listen` path: transcript to writing or an action (`engine.py:1`) | `__main__._listen` → `Engine` (`__main__.py:224`) → `run_voice` | `Engine` :57, `handle` :116, `_dispatch` :138 | 17 / 2 | `state/session.json` (:82; not written in restricted modes :83-86); `effects.jsonl` and `approvals.jsonl` given by `_listen`; its audit log is in memory (`engine.py:217`, `:266`) |
| `runtime` | Plan a command, check it, run one step, verify it, log the evidence (`runtime.py:1`) | `Actor._run_one` → `command` (`ptt.py:1264`); orchestrator hooks (`ptt.py:324`); `Engine` (`engine.py:214`, :263) | `command` :393, `run_spec` :421, `approve` :535, `reject` :590, `spec_for` :312 | 25 / 6 | none of its own; reads `config/approved-roots.txt` when it changes (:287-299) |
| `registry` | The allowlist: a name not here cannot run (`registry.py:1`) | imported by `runtime` (`runtime.py:30`); `installcap.browser_capabilities` adds the installer (`installcap.py:31-32`) | `CAPABILITIES` :779, `validate` :166, `tier_for` :325 | 40 / 7 | none; reads `config/agent.txt` at bind time (:1304-1308) |
| `contracts` | Typed capability, action-spec and result records (`contracts.py:1-35`) | `registry._spec` (`registry.py:755`), `runtime`, `orchestrator` | `Capability` :242, `contract_problem` :197, `ActionSpec` :371 and `digest` :436, `APPROVALS` :317, `Outcome` :53-60, `result_from_records` :582 | 4 / 20 | none |
| `authgate` | The authorization boundary and the C2 effect log (`authgate.py:1-9`) | `Gateway` built by `ptt.Actor` (`ptt.py:251`) and `Engine` (`engine.py:80`); `EffectLog` by the panel (`panel.py:352`), `effect_log` (`__main__.py:263`), `_listen` (:224) | `EffectLog` :143, `Gateway` :802, `authorise` :889, `ask` :917, `confirm` :943, `revoke` :995, `stop` :1063, `stop_now` :1070, `executing` :1107, `verified` :1206, `require` :766 | 3 / 12 | `state/effects.jsonl` (:131), rotated to `.1` past 2,000,000 bytes (:132), lock file beside it |
| `authz` | Leaf vocabulary: tiers, effect kinds, owner table, effect events (`authz.py:1-4`) | imported by `authgate`, `policy`, `contracts`, `registry`, `runtime` | `verdict_for` :151, `owner_tier` :135, `OWNER_TIERS` :107 (25 pairs), `effect_event` :311, `outcomes` :394, `AuthorisationRequest` :592, `Grant` :642 | 0 / 11 | none |
| `approvals` | What waits for approval; each approval spent once (`approvals.py:1-22`) | `Broker` built in `ptt.py:250`, `engine.py:80`; wrapped by the gateway (`authgate.py:820`) | `Broker.ask` :121, `grant` :169, `reject` :188, `cancel` :195, `heard` :145, `open_lease` :211, `digest` :56, `PHRASES` :48 | 1 / 8 | the trail `state/approvals.jsonl`, renamed to `approvals.old.jsonl` past 256,000 bytes (:53, :379-380), lock `<trail>.lock` (:431); none for `voice-os run` (`Broker(trail=None)`, `ptt.py:250`) |
| `policy` | Restricted-mode rules and the actor-question classes (`policy.py:1`) | `persists` from `ptt.py:31`, `engine.py:83`; `question_refusal` from `questions.py:28` | `persists` :50, `question_refusal` :94, `UNLISTED` :91, `AUDIT_SINKS` :35, `gate` :82 (tests only) | 1 / 13 | none |
| `autopilot` | One goal: model plan, check, rounds through the orchestrator, verify, recover or replan (`autopilot.py:1-42`) | built in `ptt.py:340-354`; `Actor._autopilot` → `start` (`ptt.py:954-958`) | `Autopilot.start` :584, `plan` :555, `resume` :609, `continue_plan` :394, `drop` :242 | 7 / 4 | `state/autopilot.json`, written whole (:256-285), kept only while running, recovering, waiting or paused (:85); the window only (`panel.py:371`) |
| `orchestrator` | Runs a task of several steps, serially, with checkpoints (`orchestrator.py:1-41`) | built by the Actor (`ptt.py:312-334`); `_run_steps` → `start` (`ptt.py:1083`) | `Hooks` :65, `plan_problem` :118, `validate` :170, `start` :201, `run` :240, `after_approval` :416 | 4 / 1 | through its `TaskStore` |
| `taskplan` | A checked `TaskPlan` from the model's JSON (`taskplan.py:1-29`) | `autopilot.py:563`, :577, :806 | `build_plan` :345, `read_steps` :255, `PlanStep` :94 | 3 / 3 | none; `MAX_PARTS` 12, `MAX_PLAN_STEPS` 15 (:43-44) |
| `taskstore` | Multi-step tasks in SQLite, every write checked against the lifecycle tables (`taskstore.py:1-39`) | `TaskStore(...)` at `ptt.py:303`; `interrupt_open` at `ptt.py:304` | `create` :423, `move` :448, `mark_step` :454, `checkpoint` :501, `resumable` :515, `interrupt_open` :537 | 6 / 4 | `state/tasks.sqlite3` (`panel.py:349`), schema 4 (:65), tables `tasks`, `budgets`, `confirmations` (:283-300), newest 200 kept (:73, :578-586); `voice-os run` keeps tasks in memory |
| `contextstore` | Allow-listed session notes across restarts, sanitized (`contextstore.py:1-29`) | `ptt.py:266`; `restore` at `ptt.py:305`; `before`/`after` around every step (`runtime.py:771-779`) | `restore` :1064, `after` :1107, `expire` :1163, `forget` :1272, `forget_all` :1351, `planner_notes` :1460 | 5 / 6 | `state/context.sqlite3` (`panel.py:354`), schema 2 (:57), table `items` (:548-551), 7-day retention (:55-56), `secure_delete` on (:669); `state/context-forgets.json` (:691-693) |
| `remember` | Voice pack: recall, forget, correct, open again, summarize (`remember.py:1-32`) | pack (`packs.py:63`); `PACK` :571 | `recall_context` :575, `forget_last` :595, `clear_task_context` :615, `open_again` :693, `summarize_it` :714 | 10 / 1 (`packs`, dynamic) | through `ContextStore`; reads the audit log via `recall` |
| `recall` | "What was I doing" from the audit log's tail (`recall.py:1-7`) | registry `controls.RECALL` (`registry.py:111`, :1223) | `tail_records` :22, `recent_actions` :61, `run_recall` :81 | 1 / 2 | reads the last 256 KiB of `state/audit.jsonl` (:19); writes nothing |
| `bridge` | Loopback server the paired Firefox add-on long-polls; a reader, never an actor (`bridge.py:1-16`) | `start` when `settings.json` has `browser_bridge` (:480-485), from the panel (`panel.py:723-735`) | `BrowserBridge.snapshot` :359, `parse_snapshot` :206, `ensure_token` :289, `BridgedScreen` :521 | 3 / 2 | `state/browser-bridge.token` (:42), mode 600, O_EXCL; port 47863 (:43) |
| `browse` | Firefox by voice: read, find, switch tabs, open repositories (`browse.py:1-8`) | capabilities in `registry.py:122-140` | `run_read_page` :163, `run_find_on_page` :208, `run_switch_tab` :245, `_navigate` :114, `run_pick_anywhere` :534 | 6 / 4 | none; reads `config/github-owner.txt` (:33) |
| `pagecontrol` | Page keys, scrolling, result lists, verified result picks (`pagecontrol.py:1-8`) | `run_page_control` (`registry.py:905`), `run_list_results` (:954) | `run_page_control` :128, `run_pick_result` :935, `pick_tier` :839, `bind_pick_result` :897, `read_address` :1234 | 8 / 18 | none; lists `~/Downloads` names (:856-866) |
| `desktop` | Keyboard, mouse, clipboard and windows on X11 (`desktop.py:1`) | constructed in `engine.py:87`, `panel.py:328`, `__main__.py:291` | `key` :189, `click` :142, `type_text` :349, `paste_text` :337-347, `scroll` :281, `release_modifiers` :193 | 2 / 13 | none |
| `a11y` | Focus fields and press controls through AT-SPI (`a11y.py:1-5`) | `A11y()` (`engine.py:88`); `Screen` wrappers (`screen.py:136-200`) | `focus_field` :18, `controls_in` :187, `press_in` :419, `go_location_in` :564 | 0 / 9 | none |
| `screen` | Read words in a window (OCR) and turn them into click points (`screen.py:1`) | `Screen(desktop)` in `engine.py:91`, `panel.py:727` | `words`, `shot` :224-245, `control_words` :260, `region_words` :329 | 4 / 14 | temporary PNGs deleted as soon as read (:232-245, :270-280) |
| `llm` | Cloud providers behind `ModelChain`, the local model last (`llm.py:1-38`) | `agent_chain()` (`panel.py:329`, `__main__.py:290`) | `ModelChain` :571, `agent_chain` :753, `for_purpose` :783, `bound_model` :944, `scrub` :166 | 5 / 23 | appends `state/logs/model-usage.jsonl`, rotated past 512,000 bytes (:62, :177-192); reads `config/cloud-models.txt` (:61), `config/agent.txt` |
| `models` | Chooses the local Ollama model by what is installed and fits in memory (`models.py:1-19`) | `ModelManager` built by `LocalModel` (`assistant.py:275`) | `ModelManager.choose` :212, `installed` :148, `release` :253 | 1 / 1 | appends `state/logs/models.jsonl` (:41-42, :272-298); reads `config/local-model.txt` |
| `cloudsend` | Binds `route` and `sends` into a step's arguments before its tier is computed (`cloudsend.py:1-22`) | `choose.py:1190`, `folderpick.py:450`, `remember.py:724` | `route_tier` :40, `sends_binder` :67, `SENDS` :30, `KINDS` :34 | 5 / 5 | none |
| `consent` | Authorizes model requests from the configured consent, scoped by the gateway (`consent.py:1-27`) | `consent.decide` is the gateway's `consent_policy` (`ptt.py:251-252`); `gated(...)` at `ptt.py:341`, :900, :928, :987, :1013 | `decide` :358, `Gated` :497, `Gated.ask` :527, `compose` :304, `Part`/`Prompt` :105/:120, `run_round` :398 | 11 / 3 | none on disk; the last 64 disclosed texts in memory (:396) |
| `agentjobs` | Claude Code or Codex, headless and read-only, as background jobs (`agentjobs.py:1-57`) | pack `start_agent_job` (:1395), `cancel_agent_job` (:1414); the window adopts jobs at start (`panel.py:832-840`) | `Board` :719 (`start` :879, `cancel` :1060, `stop_all` :1093, `recover` :785), `command_line` :266, `unsafe` :279 | 10 / 4 | `state/agentjobs/<id>/` (`job.json`, `request.txt`, `stdout.txt`, `stderr.txt`, `answer.txt`; :80), 30 days and 50 newest (:100-101) |
| `agentpipes` | Up to 3 read-only agent jobs in sequence; the jobs board (`agentpipes.py:1-39`) | pack `start_agent_pipeline` (:863), `cancel_agent_pipeline` (:882); `stop_all` from `Actor.halt` (`ptt.py:1037`) | `Pipelines` :157, `pipelines` :439, `stop_all` :452, `steps_of` :479 | 4 / 3 | `state/agentjobs/pipelines/<id>.json` (:161) |
| `fileops` | Reversible file changes by voice: plan, preview, approve, carry out, verify, undo (`fileops.py:1-26`) | pack capabilities (:629-723) | `bind_organize`… :250-372, `run_plan` :414, `verify_plan` :477, `run_undo` :491 | 9 / 1 | `state/fileops/plan-<id>.txt` (:202-206) |
| `filejournal` | Write-ahead journal: carry out, verify, undo, recover after a crash (`filejournal.py:1-22`) | `fileops.run_plan`, `run_undo`, `_recover` (`fileops.py:170-180`) | `execute` :303, `execute_undo` :568, `recover` :446, `verified` :665, `verified_back` :687 | 3 / 2 | `state/fileops/batch-<ns>-<plan>.jsonl`, mode 600, O_EXCL, O_APPEND, O_NOFOLLOW (:126-133); `state/fileops/lock` (:279) |
| `console/` (12 modules, 1,619 lines) | Local web console: dashboard, live trace, capability catalogue, Studio and Theater (`console/server.py:1-19`) | `voice-os console` (`__main__.py:46`, → `console/cli.py:93`); "open the console", tier 1 (`console/pack.py:19`, :68) → `embed.ensure_running` | `ConsoleServer` (`server.py:70`), routes in `_api` (:216-249), `embed.ensure_running` (`embed.py:22`), `apps.load_apps` (`apps.py:103`) | out: `contracts`, `installcap`, `packs`, `paths`, Studio and Theater web (dynamic) / in: `__main__`, `packs` | none of its own; reads `audit.jsonl`, `tasks.sqlite3` (read-only URI or a private temporary copy, `console/dashboard.py:181-207`), `logs/*` (`console/sources.py:21-44`); a launch file in `$XDG_RUNTIME_DIR` (`console/cli.py:43-90`) |
| `studio/` (16 modules, 3,860 lines) | Per-version design snapshots of a project from git, without checkout (`studio/history.py:1-11`) | `voice-os studio` (`studio/cli.py:19`); console app `/api/studio/*` (`studio/web.py:221-226`) | `history.analyse` :184, `store.save` :63, `load_index` :88, `diff` :147, web routes (`web.py:106-111`) | out: `files`, `paths`, `readgit` / in: `__main__`, `console.apps` | `state/studio/<slug>/<commit>.json`, `index.json` (`studio/store.py:63-77`), `report.html` (`studio/cli.py:49`) |
| `theater/` (13 modules, 2,916 lines) | Deterministic fictional one-hour episodes from Studio snapshots (`theater/episode.py:1-17`) | `voice-os theater` (`theater/cli.py:40`); console app `/api/theater/*` (`theater/web.py:66-124`) | `episode.generate` :93, `store.Memories` :58-187, `source.ProjectSource` (`source.py:67`) | out: `paths`, `readgit` / in: `__main__`, `console.apps` | `state/theater/memories/<id>.json`, `index.json`, `.lock` (`theater/store.py:60-158`); `state/theater/exports/<id>.html` (`theater/export.py:51-55`) |

### 3.2 Component table, part 2: effects, authorization, verification, tests, limits

"Tests" counts the `tests/test_*.py` files that import the module (by `ast`), with examples.

| Component | Side effects | Authorization path | Verification path | Tests | Known limitations |
|---|---|---|---|---|---|
| `__main__` | speech output (:422-426); `hear` records the microphone (:134); menu and autostart entries (:164-185) | not an acting module: hands phrases to `Actor.accept` (:341) or `Engine` (:224); `panel` and `listen` refuse `--dry-run` (:94-106) | `run` exits 1 when the reply says "could not" or "did not" (:348-351) | 12 (`cli_flags`, `console_cli`, `listen_gateway`) | `run` writes no approvals trail and keeps no plan file (:230-237); `listen` keeps its audit in memory (`engine.py:217`) |
| `panel` | microphone via `record_held` (:1026); speech (:1075); daemon threads for model load, screen watch, schedules (:809-813); SIGTERM/SIGHUP/SIGINT close the window (:828-829); starts the Bridge when on (:723-735) | not an acting module: transcripts go to `actor.accept` (:1020, :1034); Escape and the Stop button → `stop_now` → `actor.halt` (:889-894, :944-946) | the outcome lamp reads `contracts.result_from_records` (:98-104) | 9 (`handsfree`, `orb`, `layla`) | needs DISPLAY and GTK 3 (:258-268); one instance (:270-275); hands-free capture is suspended while the action worker runs or Voice OS speaks, so a spoken Stop is not heard during a busy step (`SYSTEM_DESIGN_CURRENT.md` §5) |
| `ptt` | Stop releases held modifiers (:1038-1043); clipboard read for "paste" (:1355) | one `Gateway` per actor (:251); the actor's own questions through `questions.ask` → `gateway.authorise(owner="actor", tier=owner_tier(...))` (:1146-1154); "approve" routed to `runtime.approve` (:563-570), forms (:571-576) or the question (:534-561); fix-job lease `gateway.open_lease` (:1243-1248) | `_run_one` returns `audit.since(before)` for the orchestrator to judge (:1263-1266) | 33 (`autonomy`, `cloud_disclosure`, `contextstore`) | at its size budget (1,822 lines); read-only and dry run wrap models in `quiet` and use `SessionOnlyPilot` (:287, :290, :340) |
| `engine` | the real `Desktop`, the extension installer outside a dry run (:87, :104-114), dictation typing (:97-98) | its own `Gateway(Broker(trail=approvals_log))` (:80-81) given to each `Runtime` (:214-221) and the dictator | through `Runtime._once` and the dictator's phrase grants | 8 (`listen_gateway`, `e2e_scenarios`) | the "prototype" path; "stop" with nothing waiting only stops the dictator (:180-185); a new `Runtime` per opened app (:214) |
| `runtime` | one worker thread per step (:911-914); `capability.run` (:899); the add-on store lookup goes to the network (:235-257) | `tier_for` (:620) → `validate` (:628) → `gateway.authorise` (:654) → target bind for tier ≥ 1 (:662-669) → snapshot for tier ≥ 2 (:673) → preview (:675) → prepared-spec digest check (:682-688) → `gateway.ask` (:697) → later `approve` → `gateway.confirm` (:549) → drift checks (:871-889) → `gateway.executing` (:897); read-only refuses tier ≥ 1 and `memory` effects while planning (:339-349) | `capability.verify` (:961) → `gateway.verified` (:963) → `_log` audit record with the contract keys (:966-998) | 35 (`action_specs`, `bound_targets`, `cancel_safety`) | approvals wait 15 s (:49); a timed-out tier 2–3 step is refused until its worker ends (:53-55, :927-931); retries only on "did not take focus." or "did not open." (:50); actor-only phrases have no spec and are checked when they run (:313-315) |
| `registry` | none at import; its `run_*` functions act (e.g. `run_launch` :348-360) | computes tiers: 4 for privileged keys or `sudo`/`su`/`pkexec` (:329-334); a click takes the highest of label, context, control (:335-339); `tier_of` only raises (:342-343); `validate` refuses shell characters (:166-215) | each entry's `verify` (e.g. `verify_window` :392-403) | 43 (`c1_contracts`, `equivalent_tiers`) | packs append their capabilities (:1280) |
| `contracts` | `observe` reads the desktop and the Bridge only (:499-555) | a tier-3 step is never idempotent; only idempotent tier 0–1 steps may retry (:235-239); an `ActionSpec`'s approval must equal `APPROVALS[tier]` (:414-417) | outcomes from audit records (:565-598); a step with no record is `unknown` (:588-590) | 21 (`contracts`, `c1_contracts`) | the focused element and selection are never read (:517-530) |
| `authgate` | appends to `effects.jsonl`; `attempted` is written durably and fsync'd before the effect (:1133) | this is the path: `authorise` writes `requested` (:905), `_decide` (:1225: registry floor, time limit, revoked scopes, then `authz.verdict_for` :1259), auto grant up to 8 uses for an ALLOW (:1443), `ask`/`confirm`, `executing` (`_spend` :1124, `attempted` :1133, Stop re-checked :1138-1143, grant held in a context variable :1151) | `verified` writes `verified` or `verification_failed` (:1206-1221); crash recovery `recover_once` when a gateway is built (:873) writes `recovered_unknown` for a dead writer's open attempts (:615) | 22 (`authgate`, `actor_gateway`, `gateway_concurrency`) | the guard is off (:699); `EXEMPT` names Stop's own actions (:702-703); see [FINAL_SECURITY_REVIEW.md](FINAL_SECURITY_REVIEW.md) for the GATE-3 findings |
| `authz` | none | defines the rule: `verdict_for` (:151-164): tier ≥ 4 block; dry run preview; read-only blocks tier > 0 or a `memory` effect; tier 3 asks for the named words; tier 2 asks; tiers 0–1 allow | the readers `outcomes` (:394-446) and `unfinished` (:449) | 16 (`authz`, `c1_owners`) | rollback events only when a caller names the action undone (:207-210) |
| `approvals` | appends to the trail under `flock` (:346-405) | words exist only for tiers 2 and 3 (:48, :136-137); a request is bound to owner, task, step, capability, argument digest and tier (:62-77); `grant` checks current, not expired, words fit the tier, nothing changed (:172-184); single use (:185, :269-273) | none | 13 (`approvals`, `task_approvals`) | one request waits at a time (:138); unwritten lines kept up to 256, then the oldest are dropped and counted (:334-336) |
| `policy` | none | `persists` false in read-only and dry run (:50-52); actor questions of the effect class refused in restricted modes (:63-79, :94-103) | none | 11 (`readonly_strict`, `c1_owners`) | `gate` (:82) is called only by tests; the runtime reaches the same rule through `authz.verdict_for` |
| `autopilot` | writes `autopilot.json` | each model request is a `consent.Gated` decision (`ptt.py:341`); `stepcheck.check_step` refuses tier 4 (`stepcheck.py:83`); each step takes the runtime path; after a restart only a tier-0 step re-runs unasked (:412-450) | a step counts only when its stored state is `verified` (:694-699); the model's check can refute a part, never complete one (:822-849) | 11 (`autonomy`, `injection`) | bounds: 30 steps, 2 replans, 4 decisions, 10 steps per round (:67-79); an unknown or running step is never repeated (:745-749); at its size budget (1,090 of 1,092 lines) |
| `orchestrator` | none directly (a recovery wait sleeps, :307) | not an acting module: `plan_problem` checks each step's approval against its tier (:136-138); a budget never stands in for an approval (:25-26); steps run through `Hooks.run` → `Actor._run_one` → `Runtime.command` | `result_from_records` (:378) and a checkpoint per step (:382-390); an unknown step is never repeated (:318-321); no records counts as failed (:345-350) | 6 (`orchestrator`, `observed`) | 10 steps, 300 s, 3 repeats by default (:59-61) |
| `taskplan` | none | not an acting module; each step must pass `check` (:290-293); key-shaped text in a decision step is refused (:282-285) | describes the check only (:122-126) | 7 (`taskplan`, `fileagent`) | word-based completeness check (:82) |
| `taskstore` | SQLite writes, mode 600 (:253, :270); a damaged file is set aside as `.corrupt-<time>` (:259-267) | not a gate: every move checked by `lifecycle_states.can_move` in `_check` (:358-372); leaving `interrupted`/`failed` only inside `resuming` (:369-371); `persist=False` in restricted modes (:228-247) | `BEGIN IMMEDIATE` and a guarded `UPDATE` with a row-count check (:327, :410-418) | 12 (`taskstore_transitions`, `prepared_specs`) | the comment at :72 says finished tasks are trimmed; `_trim` trims the oldest by `updated` whatever their status (:578-586) |
| `contextstore` | SQLite writes, set-aside copies (:839) | not a gate: `persist=False` never writes (:592-603); forgetting goes through `remember`'s capabilities; `planner_notes` gates titles and summaries behind the cloud switches (:1466-1467) | read back by `remember`'s verifiers (`remember.py:296-310`) | 6 (`contextstore`, `remember`) | an unknown schema version sets the file aside (:901-902) |
| `remember` | `open_again` (spawn, keys, pointer, network, :713); `summarize_it` (`cloud_send`, :732) | registry tiers through the runtime; `summarize_it` becomes tier 2 on a cloud route (`cloudsend.py:40-43`) | per-capability verifiers, e.g. `verify_forget_last` checks session and file (:296-310) | 2 | with no project in use, forgetting a project forgets nothing (:17-18) |
| `recall` | none | tier 0 | `verify_recall` (:91-93) | 3 | speaks only verified, non-dry-run records; skips command-line records (:66-69) |
| `bridge` | a socket on 127.0.0.1:47863 on a daemon thread (:343-346); no processes, no input | the add-on: Host exactly the loopback name and port, Origin only `moz-extension://`, bearer token compared in constant time, else 403 (:389-397); body ≤ 512,000 bytes (:44, :447-449); poll replies carry only `{id, kind}`, kinds `snapshot` and `text` (:60, :432) | every field type- and range-checked, a bad report refused whole (:206-264); a report is used only when window title, geometry and Firefox window agree; private windows never read (:583-626) | 10 (`bridge_protocol`, `bridge_results`) | no cap on concurrent connections (:343-344); 30 s handler timeout (:54) |
| `browse` | keys and paste through `Desktop` (:132-145, :216-227) | runtime tiers (`registry.py:948-987`); Enter only when the address bar reads back exactly the URL, Firefox is still active and Stop was not said (:128-145) | `verify_read_page` :201, `verify_find_on_page` uses Firefox's match count (:238-242) | 2 | speech capped at 600 characters (:31); 15 tabs (:30) |
| `pagecontrol` | keys (:22-31), wheel (:139-143), clicks at Bridge or OCR coordinates (:988-990), address-bar copy with the clipboard restored (:1267-1308) | `pick_tier` raises installer and archive links to tier 3 (:835-853); the destination is bound before approval (:897; `registry.py:1283-1286`) and re-read before the click (:496-511, :928-932) | `pageverify.judge` on address, title and tab; "opened" only on success (:1028-1077) | 16 (`browser_trials`, `pageverify`) | title wait 2.5 s (:63) |
| `desktop` | `xdotool`, `xprop`, `xwininfo`, `wmctrl`, `import`, `xclip` (§4) | none inside; relies on the caller's grant (`Gateway.executing`, `runtime.py:897`) or `phrases.acting()` (`phrases.py:116-130`); helpers tracked by the step's cancel token when one is set (:518-532) | `paste` reports pasted, failed or not attempted (:46-49, :342-347); refuses to overwrite an unreadable clipboard (:427-430) | 14 (`helper_tracking`, `keyactions`) | clipboard restored 0.4 s after Ctrl+V (:443-446); `_clip_write` untracked by design (:475-482) |
| `a11y` | AT-SPI `grabFocus`, `doAction`, `setTextContents` in-process (:581, :684-700) | password fields refused (:98-99); each press-path step must match exactly one node (:456-457); only click/press/activate/select actions (:256, :463-466) | `press_in` returns PRESSED, MISSING, SEVERAL, NO_ACTION or FAILED (:427-429) | 9 (`a11y_focus`, `a11y_target_scope`) | 500 nodes, depth 14 (:13-14) |
| `screen` | `import`, `convert`, `tesseract`, `xwininfo` | not an acting module | none of its own | 17 (`context`, `clicks`) | only `capture` and `control_words` track helpers for Stop; `_frame_origin` runs `xwininfo` with no timeout (:420) |
| `llm` | HTTPS POST to `<base_url>/chat/completions` via `urlopen` (:275-276, :441, :513); prompts scrubbed (:353-355) | not a gate: senders wrap it in `consent.Gated`; non-https providers refused (:333-334); `listed`/`reachable` narrow to `config/agent.txt` (:845-875) | answers judged by their `problem` field; `attempts` records what was sent (:589-590, :654) | 17 (`cloud_route`, `deepseek_routes`) | default model names unverified against the services (:15-17); `Budget.check` before each model and request (:398, :641), but a local request in flight is not interrupted (:648-649) |
| `models` | loopback HTTP to Ollama `/api/tags`, `/api/ps`, `/api/show`, `/api/generate` (:154-257) | non-loopback hosts refused (:43, :143-146); nothing is downloaded (:16) | none found | 2 | a model without metadata is charged 15 % of its file size (:10) |
| `cloudsend` | none | a cloud route makes the step tier 2, local stays 0 (:40-43); the approval digest covers `route` and `sends` (:18); `bound_model` re-checks the route at run time (`llm.py:944-950`) | none | 1 | with no bound route only local models are asked (:18-19) |
| `consent` | the cloud send, only inside `Gateway.executing` (:568) | `Gated.ask`: parts with content kinds (:37-51, :105) → `compose` replaces whole any part whose switch is off (:304-327) → `decide` (:358-370) → `gateway.consent` and `authorise` at the owner pair's tier 2 (:544; `authz.py:119-121`) → no grant, nothing sent (:551-552) → route re-checked (:553-558); `config/agent.txt` missing, unreadable or with an unknown line closes cloud routing (`report.py:43`, :70-71, :118-144) | `gateway.answered` records the model that answered (:578); `sent_no_answer` or `unreached` (:589-598) | 5 (`cloud_consent`, `consent_fixes`) | a capability not in `REPLY_KINDS` counts as revealing every kind (fails closed, :55-62); models asked outside `Gated` are not consent-decided until the guard (:17-18) |
| `agentjobs` | `Popen` of `claude -p … --permission-mode plan --tools Glob,Grep,Read …` or `codex exec --sandbox read-only …` in a new session (:266-276, :906-907); watcher threads (:933); SIGTERM then SIGKILL to the group (:1030-1044) | `start_agent_job` tier 3 ("approve submit"), bound to the exact arguments (:32-34, :106); `unsafe()` re-checked just before `Popen` (:890-895) | `verify_start` checks a job with a pid exists (:1324-1330); an answer counts only with exit 0 and text (:685-711) | 5 | 1,200 s per job, 16 MB output cap (:82, :96); how far Codex's sandbox reads is unverified (:36-37) |
| `agentpipes` | one thread per pipeline (:294); jobs via `agentjobs.launch` (:320) | one "approve submit" for the pipeline (:10-13); each step re-checked before it starts (:302) | `_settle` judges each job; a later step does not start after an empty answer (:313-316, :362) | 1 | an interrupted pipeline is never resumed (:29-31, :215-240) |
| `fileops` | file renames and folder creation through `filejournal` | tier 2, `file_write`; plan id and digest in the step's arguments before approval (:220-221); `_approved_plan` refuses an unknown, changed or older-than-120 s plan (:54, :398-411); scope is the home folder minus protected paths (`fileops.py:123-124`, `fileplan.py:8-15`, :274-316), **not** `config/approved-roots.txt` | `verify_plan` → `filejournal.verified` (:477-488); `verify_undo` → `verified_back` (:545-555) | 2 | one batch at a time (:420-422); nothing written in dry run or read-only (:165-167) |
| `filejournal` | `renameat2(RENAME_NOREPLACE)` via ctypes (:51-73); `mkdir`, `rmdir` of folders the batch made (:340, :654); fsync of journal lines and folders (:96-111, :139-143) | paths opened one level at a time with O_NOFOLLOW under home (`fileplan.py:172-185`) | `verified`: the recorded inode is at the new path and not at the old (:665-684); `verified_back` (:687-695) | 3 | recovery looks at the newest 50 batches (:47); a move across filesystems fails (EXDEV) (:5-6); see §15 item 3 |
| `console/` | a socket on 127.0.0.1 at a free port (`server.py:44`, :57, :85); the CLI opens the page with `xdg-open` or `firefox` through a mode-600 launch file removed after 60 s (`cli.py:43-90`) | token `X-Console-Token`, new per run, constant-time compare, on `/api/` only (`security.py:24`, :57-63; `server.py:220-223`); Host checked on every request; cross-site Origin and `Sec-Fetch-Site: cross-site` refused on `/api/` (`security.py:70-82`); GET only (`server.py:152-159`); CSP and no-framing headers (`security.py:25-36`); no route runs a capability | `verify_open_console` asks `/api/health` with the token (`console/pack.py:50-60`) | 6 (`console_server`, `console_live`) | 8 streams, 32 connections, 40 query fields (`server.py:45-49`); the Studio and Theater routes write their own stores although `/api/info` says `read_only: true` (`server.py:253`) |
| `studio/` | read-only `git` only (`rev-parse`, `rev-list`, `log`, `ls-tree`, `cat-file --batch`, `ls-files`) through `readgit.prepare` (hooks, fsmonitor, gpg, ssh and transports disabled; `readgit.py:33-42`, :61-66, :118-124) | the web route takes only a folder strictly inside home, with git dir, common dir, top level and alternates inside home (`studio/web.py:71-92`; `gitcmd.py:69-99`); one analysis at a time, else 409 (`web.py:149-150`); imports only `paths`, `files`, `readgit` (`tests/test_aios_isolation.py:26-34`) | none beyond error codes | 5 (`studio`, `hostile_repos`) | the CLI path is not confined to home (`studio/cli.py:21-28`); 1 MiB per file, 20,000 files, 96 MiB (`studio/scan.py:29-33`) |
| `theater/` | read-only `git` (`cat-file`, `ls-tree`, `show`) through `readgit.prepare` (`source.py:82-153`) | episode ids must match `ep-[0-9a-f]{12}` (`theater/store.py:27`); only regular files inside its folder (:81-82); snapshot paths checked (`source.py:44-48`) | an episode loads only with schema `aios.episode/1`, up to 32 MiB (`store.py:29`, :160-169) | 6 (`theater_store`, `studio_theater`) | its output is fiction: a simulation, not evidence of work |

## 4. Runtime sequence: one spoken command

```mermaid
sequenceDiagram
    autonumber
    actor P as Person
    participant UI as panel (orb, details)
    participant L as listen + stt (Vosk)
    participant A as ptt.Actor
    participant R as runtime.Runtime
    participant G as authgate.Gateway
    participant E as EffectLog (effects.jsonl)
    participant C as capability run (adapter)
    participant D as desktop / browser / files
    participant AU as audit.jsonl
    P->>UI: hold the button (or hands-free) and speak
    UI->>L: record_held (arecord, 16 kHz) then decode_hold
    L-->>UI: transcript
    UI->>A: accept(text)  [ptt.py:376]
    A->>R: command(step)  [runtime.py:393, via _run_one ptt.py:1256]
    R->>R: plan and bind, tier_for [:620], validate [:628]
    R->>G: authorise(request)  [:654]
    G->>E: requested  [authgate.py:905]
    G->>G: _decide: registry floor, time limit, revoked scope, verdict_for  [:1225, :1259]
    alt tier 0-1: ALLOW
        G->>E: authorized, auto grant  [:1465]
    else tier 2-3: ASK
        R->>R: bind target, snapshot, preview, prepared spec digest  [:662-691]
        R->>G: ask(spec_digest)  [:697]
        R-->>A: "Say approve ..." (audit: approval pending)
        A-->>UI: reply shown and spoken
        P->>UI: "approve" (or "approve submit" for tier 3)
        UI->>A: accept("approve")
        A->>R: approve  [runtime.py:535]
        R->>G: confirm(words, spec_digest, tier)  [:549]
    end
    R->>R: worker thread, spec, target and snapshot drift checks, token.check  [:871-890]
    R->>G: executing(grant, effects)  [:897]
    G->>E: attempted (fsync before the effect)  [authgate.py:1133]
    G->>C: run inside the grant
    C->>D: xdotool / AT-SPI / renameat2 / HTTP ...
    C-->>G: returned
    G->>E: completed (or failed, cancelled)  [:1180]
    R->>C: verify  [runtime.py:961]
    R->>G: verified(result)  [:963]
    G->>E: verified or verification_failed  [authgate.py:1218]
    R->>AU: _log: tier, approval, outcome, verified, evidence, contract keys  [runtime.py:966-998]
    R-->>A: structured outcome
    A-->>UI: reply
    UI-->>P: lamp, text, Piper voice (espeak if missing)
```

A plan of several steps goes the same way, one step at a time: `Orchestrator.start` (`orchestrator.py:201`) stores
the task (`taskstore.create`), and for each step `_attempt` marks it running, calls `Hooks.run` → `Actor._run_one`
→ `Runtime.command`, then moves the task to `verifying` and writes a checkpoint (`orchestrator.py:361-390`). The
autopilot's rounds call `consent.run_round` → `orchestrator.start(..., source="autopilot")` (`consent.py:405-406`).

## 5. Authorization sequence

```mermaid
sequenceDiagram
    autonumber
    participant Caller as runtime / actor question / typing part / consent.Gated
    participant G as Gateway
    participant Z as authz.verdict_for
    participant B as approvals.Broker
    participant P as Person
    participant E as EffectLog
    Caller->>G: authorise(AuthorisationRequest: owner, capability, tier, tier_source, effects, arguments)
    G->>E: requested
    G->>G: tier floor from the registry or OWNER_TIERS (code, never model or page)
    G->>G: time limit, revoked scope, log healthy?
    G->>Z: tier, read_only, dry_run, effects
    alt tier >= 4, or read-only and (tier > 0 or memory effect)
        Z-->>G: BLOCK
        G->>E: denied
    else dry run
        Z-->>G: PREVIEW (nothing runs)
    else tier 3
        Z-->>G: ASK_NAMED
    else tier 2
        Z-->>G: ASK
    else tier 0-1
        Z-->>G: ALLOW
        G->>E: authorized (auto grant, up to 8 uses)
    end
    opt ASK or ASK_NAMED
        Caller->>G: ask(arguments digest)
        G->>B: ask: bound to owner, task, step, capability, digest, tier, deadline 15 s
        B-->>P: question (the exact action, target and disclosure)
        P->>B: "approve" / "approve submit" / "reject" / Stop
        Caller->>G: confirm(words, digest, tier, capability)
        G->>B: grant: current? not expired? words fit tier? nothing changed?
        B-->>G: single-use grant
        G->>E: authorized
    end
    Caller->>G: executing(grant, effects)
    G->>G: _spend the grant (else denied: Unauthorised or Stopped)
    G->>E: attempted (durable, else Unrecorded: nothing runs)
    G->>G: Stop re-checked, grant held in a context variable while the effect runs
    G->>E: completed / failed / cancelled
```

Sources: `authgate.py:889-1221`, `:1225-1259`, `:1443-1491`; `authz.py:151-164`; `approvals.py:56-77`, `:121-185`;
`runtime.py:49` (15 s). Stop: `Actor.halt` (`ptt.py:1027-1061`) cancels the actor's token, calls
`gateway.stop_now` (revoking grants), then in `finally` stops the agent pipelines and releases held modifier keys,
drops pending drafts, forms, the pending step and the autopilot plan, and writes the stopped record last
(`gateway.write_stopped`, :1052), so log I/O follows the stopping work. Actor-owned paths (field dictation, the
writer, the page draft) ask the gateway once per spoken phrase through `phrases.acting()` (`phrases.py:1-12`,
:116-130).

## 6. Data flow

```mermaid
flowchart LR
    Mic[(Microphone)] -->|PCM via arecord, not stored| STT[Vosk in process]
    STT -->|transcript| Actor
    Bridge[Bridge add-on] -->|page snapshot / text, validated| Screen[BridgedScreen]
    X11[(X11 windows)] -->|titles, OCR words, AT-SPI tree| Screen
    Screen --> Actor
    Actor -->|typed step| Runtime
    Runtime -->|decision request| Gateway
    Gateway --> Effects[(effects.jsonl)]
    Gateway --> Trail[(approvals.jsonl)]
    Runtime --> Audit[("audit.jsonl: redacted, private replies as lengths")]
    Runtime --> Context[(context.sqlite3: allow-listed, sanitized, 7 days)]
    Actor --> Tasks[(tasks.sqlite3)]
    Actor -->|Part list with content kinds| Consent[consent.Gated]
    Consent -->|"switch off: part replaced whole"| Consent
    Consent -->|scrubbed prompt| Cloud[(Cloud model)]
    Consent -->|loopback| Ollama[(Ollama)]
    Audit --> Console[Console, read-only readers]
    Tasks --> Console
    Git[(Project git objects)] -->|readgit, hardened| Studio
    Studio --> Snap[(state/studio)]
    Snap --> Theater --> Mem[(state/theater)]
```

What never flows: audio is not saved (`__main__.py` `hear`: "Nothing is saved", :38); screenshots are temporary and
deleted as read (`screen.py:232-245`); keys in `~/.config/voice-os/.env` are not logged or prompted, and key-shaped
text is scrubbed from prompts (`llm.scrub`, :166) and refused in plan decisions (`taskplan.py:282-285`); the Bridge
never receives an instruction to act (only `{id, kind}`, `bridge.py:432`); the approval trail holds an argument digest,
never the arguments (`approvals.py:56-58`).

## 7. Deployment

```mermaid
flowchart TB
    subgraph P["Voice OS process (./voice-os → .venv/bin/python -m voice_os), one per user (flock state/panel.lock)"]
        GTK["GTK main thread: orb, details window, timers, signal handlers"]
        Load["model loader thread (Vosk)"]
        HF["hands-free listener thread"]
        Hold["push-to-talk worker, one per hold"]
        Step["step worker threads (Runtime._once), joined with the step's timeout"]
        Watch["screen watcher thread"]
        Sched["scheduler thread (5 s tick, only when idle)"]
        BrS["Bridge server thread, only when on: 127.0.0.1:47863"]
        ConS["Console server thread, only after 'open the console': 127.0.0.1:<free>"]
        Jobs["agent-job watcher threads; pipeline threads"]
    end
    CLI["voice-os run 'phrase': a short process, same Actor, no window;<br/>tasks in memory, no plan file, no approval trail; shares audit.jsonl and effects.jsonl"]
    ConCLI["voice-os console / studio / theater: foreground processes of their own"]
    Helpers["helpers per call: xdotool, wmctrl, xprop, xwininfo, xclip, import, convert, tesseract,<br/>arecord, Piper + aplay, espeak, gtk-launch, git (read-only), allowlisted project commands"]
    AgentP["claude / codex job processes, own session, killed by group"]
    Ollama["Ollama 127.0.0.1:11434 (existing service)"]
    Disk[("state/ (700/600 when Voice OS creates them), config/*.txt, ~/.config/voice-os/.env (must be 600)")]
    P --> Helpers
    P --> AgentP
    P --> Ollama
    P --> Disk
    CLI --> Disk
    ConCLI --> Disk
```

Sources: single instance `panel.py:270-275`; threads `panel.py:809-813`, `runtime.py:911-914`; scheduler
`schedules.py` (state/schedules.json; 20 active, 50 kept, a 5 s tick: :68, :69, :77; `keep_ticking` :1010); Bridge `bridge.py:343-346`; embedded console
`console/embed.py:18-31`; agent jobs `agentjobs.py:906-907`, `:933`; `voice-os run` `__main__.py:266-333` and
`ptt.py:250`. The process is a user application: no service, no root, no autostart unless the person chooses it
(`__main__.py:164-185`).

## 8. Task lifecycle (the code's states)

The stored task statuses and their allowed moves, from `lifecycle_states.py:81-151` (`STORED_TASK`,
`TASK_TRANSITIONS`), enforced on every write by `TaskStore._check` (`taskstore.py:358-372`). `paused` and
`recovering` exist only in the autopilot's in-memory session (`lifecycle_states.py:118-151`, "V5 only"); they are
listed below the diagram, not drawn, and never stored.

```mermaid
stateDiagram-v2
    [*] --> created
    created --> planned
    created --> cancelled
    created --> interrupted
    planned --> running
    planned --> failed
    planned --> cancelled
    planned --> interrupted
    running --> verifying
    running --> awaiting_approval
    running --> completed
    running --> failed
    running --> cancelled
    running --> interrupted
    verifying --> running : next step
    verifying --> awaiting_approval
    verifying --> completed
    verifying --> failed
    verifying --> cancelled
    verifying --> interrupted
    awaiting_approval --> running : approved
    awaiting_approval --> completed
    awaiting_approval --> failed
    awaiting_approval --> cancelled : rejected or Stop
    awaiting_approval --> interrupted
    interrupted --> running : explicit resume only
    interrupted --> cancelled
    interrupted --> completed : nothing left
    failed --> running : explicit resume or retry
    failed --> cancelled
    failed --> completed
    failed --> interrupted
    completed --> [*]
    cancelled --> [*]
```

Autopilot-only moves: `created`, `waiting_approval`, `running` → `paused`; `waiting_approval`, `running` →
`recovering`; `recovering` → `running`, `paused`, `failed`, `cancelled`; `paused` → `running`, `cancelled`.

At start the window calls `interrupt_open` (`ptt.py:304`), which moves every `created`, `planned`,
`awaiting_approval`, `running` and `verifying` task to `interrupted` in one statement (`taskstore.py:537-548`).
Nothing re-runs by itself; `resumable()` offers interrupted, failed or awaiting-approval tasks with steps left
(`taskstore.py:515-525`), and leaving `interrupted` or `failed` is allowed only inside `resuming()` (:369-371).

Step states (`lifecycle_states.py:87-90`, `:153-165`): `pending` → `running`, `verified`, `failed`, `skipped`;
`running` → `pending` (approval not given, so it did not run), `verified`, `failed`, `skipped`; `failed` → `running`,
`verified`, `skipped`. A step's outcome (`contracts.Outcome`, `contracts.py:53-60`) is `succeeded`, `failed`,
`blocked`, `cancelled`, `waiting_approval` or `unknown`; an `unknown` step is never repeated
(`orchestrator.py:318-321`, `autopilot.py:745-749`).

## 9. Persistence: who owns each file under `state/`

| Path | Owner (writer) | Format and retention | Source |
|---|---|---|---|
| `audit.jsonl` | `audit.AuditLog` (window; `voice-os run` with source "command line") | JSONL, append, never rotated; secrets dropped, private replies as lengths | `paths.py:19`; `audit.py:25`, :86 |
| `effects.jsonl`, `.1`, `.lock` | `authgate.EffectLog` | JSONL `aios.effect-event/2`, `attempted` fsync'd before its effect; rotated past 2,000,000 bytes keeping unresolved attempts | `authgate.py:131-132`, :195, :404 |
| `approvals.jsonl`, `approvals.old.jsonl`, `.lock` | `approvals.Broker` (window, `listen`) | JSONL with argument digests only; renamed past 256,000 bytes, one old copy | `approvals.py:53`, :379-380, :431 |
| `tasks.sqlite3` | `taskstore.TaskStore` (window only) | SQLite schema 4: `tasks`, `budgets`, `confirmations`; newest 200 | `taskstore.py:65`, :73, :283-300 |
| `context.sqlite3`, `context-forgets.json` | `contextstore.ContextStore` | SQLite schema 2: `items`; 7 days; `secure_delete` | `contextstore.py:55-57`, :548-551, :669, :691-693 |
| `autopilot.json` | `autopilot.Autopilot` (window only) | written whole, format 2, removed when the plan ends | `autopilot.py:85-87`, :256-285 |
| `schedules.json` | `schedules` | written whole; 20 active, 50 kept | `schedules.py:12`, :68-69; `panel.py:356` |
| `settings.json` | `lifecycle.save_settings`, `__main__._bridge` | written whole (`paths.write_private`) | `panel.py:390`, `:414`, `:643`; `__main__.py:194-198` |
| `session.json` | `session.Session` (`listen` engine) | written whole; can hold dictated text | `paths.py:18`; `engine.py:82-86` |
| `profile.json`, `resume-drafts/` | the person; `resume` drafts | read only / new versions | `ptt.py:228` |
| `form-drafts.jsonl` | `forms` | append: labels and value lengths | `panel.py:337` |
| `browser-bridge.token` | `bridge.ensure_token` | 24 random bytes hex, mode 600, replaced if readable by others | `bridge.py:42`, :289-306 |
| `panel.lock`, `show-details.request` | `lifecycle.SingleInstance`, a second launch | flock; request file | `panel.py:83`, :270 |
| `agentjobs/<id>/`, `agentjobs/pipelines/` | `agentjobs.Board`, `agentpipes.Pipelines` | 30 days, 50 newest | `agentjobs.py:80`, :100-101; `agentpipes.py:161` |
| `fileops/plan-*.txt`, `fileops/batch-*.jsonl`, `fileops/lock` | `fileops`, `filejournal` | write-ahead journal, fsync per line; recovery reads the newest 50 | `fileops.py:202`; `filejournal.py:47`, :126-133, :279 |
| `nav/os-settings.jsonl`, `nav/` editor backups | `ossettings`, `editorext` | undo journals with old values and file backups | `ossettings.py:190`; `editorext.py:181-182` |
| `logs/panel.log`, `logs/memory.log`, `logs/model-usage.jsonl`, `logs/models.jsonl` | `lifecycle.quiet_output`, `memwatch`, `llm`, `models` | rotated at 1,000,000 / 256,000 / 512,000 / 256,000 bytes | `lifecycle.py:239`; `memwatch.py:18`; `llm.py:62`; `models.py:41-42` |
| `studio/<slug>/` | `studio.store` | snapshots and index; no pruning | `studio/store.py:63-77` |
| `theater/memories/`, `theater/exports/` | `theater.store`, `theater.export` | episodes, index, lock; no pruning | `theater/store.py:60-158`; `theater/export.py:51-55` |

New files and folders are created 600 and 700 (`paths.private_dir`, `write_private`, `open_private`;
`paths.py:29-61`); an existing file keeps its mode. Read-only and dry-run sessions write only the audit sinks
(`policy.py:19-36`).

```mermaid
flowchart LR
    subgraph Owners["Writers (code)"]
        AuditLog["audit.AuditLog"]
        EffectLog["authgate.EffectLog"]
        Broker["approvals.Broker"]
        TaskStore["taskstore.TaskStore"]
        ContextStore["contextstore.ContextStore"]
        Pilot["autopilot.Autopilot"]
        Sched["schedules"]
        Board["agentjobs.Board, agentpipes.Pipelines"]
        Journal["fileops + filejournal"]
        Nav["editorext, ossettings"]
        Logs["lifecycle, memwatch, llm, models"]
        Apps["studio.store, theater.store"]
    end
    subgraph State["state/ (files 600, folders 700 when created)"]
        A[("audit.jsonl")]
        E[("effects.jsonl, .1, .lock")]
        AP[("approvals.jsonl, approvals.old.jsonl")]
        T[("tasks.sqlite3: tasks, budgets, confirmations")]
        C[("context.sqlite3: items, and context-forgets.json")]
        PJ[("autopilot.json")]
        SJ[("schedules.json")]
        AJ[("agentjobs/")]
        FO[("fileops/")]
        NV[("nav/")]
        LG[("logs/")]
        ST[("studio/, theater/")]
    end
    Readers["recall, console (read-only)"]
    AuditLog --> A
    EffectLog --> E
    Broker --> AP
    TaskStore --> T
    ContextStore --> C
    Pilot --> PJ
    Sched --> SJ
    Board --> AJ
    Journal --> FO
    Nav --> NV
    Logs --> LG
    Apps --> ST
    A -.->|read| Readers
    T -.->|read-only URI or a private copy| Readers
    LG -.->|read| Readers
```

## 10. Trust boundaries

```mermaid
flowchart TB
    subgraph Trusted["Decides authority (code in src/voice_os)"]
        Registry["registry + packs: tiers, arguments, effects"]
        OwnerT["authz.OWNER_TIERS: 25 owner pairs"]
        Gate["authgate.Gateway: authorise, ask, confirm, executing"]
    end
    subgraph Person["Can approve"]
        Words["the person's words or the window's buttons"]
    end
    subgraph Untrusted["Untrusted input: data only, never authority"]
        Model["model output (plans, answers)"]
        Page["web pages, Bridge snapshots"]
        Files["files, OCR text, window titles"]
        Repo["repository contents and git config"]
        Agent["coding-agent answers"]
    end
    subgraph Local["Loopback services"]
        BridgeS["Bridge: token + Host + moz-extension Origin"]
        ConsoleS["Console: token + Host + same-origin, GET only"]
    end
    Model -->|"must name an existing capability; validated JSON"| Registry
    Page -->|"quoted data; labels can raise a click's tier, never lower it"| Registry
    Files -->|"content kinds; secret filter"| Gate
    Repo -->|"readgit: hooks, helpers, lazy fetch disabled"| Studio["studio / theater"]
    Agent -->|"quoted to the next step as data"| Registry
    Words --> Gate
    Registry --> Gate
    OwnerT --> Gate
    BridgeS --> Page
```

| Boundary | What crosses | Control in code |
|---|---|---|
| Person → approval | "approve", "approve submit", "reject", Stop, buttons | words only for tiers 2 and 3 (`approvals.py:48`); bound to the spec digest (`runtime.py:1043-1046`, `contracts.py:436-443`); 15 s (`runtime.py:49`) |
| Model → action | plan JSON, phrases, answers | `taskplan.build_plan` checks each step (`taskplan.py:290-293`); `stepcheck.check_step` refuses tier 4 (`stepcheck.py:83`); the tier comes from the registry (`authgate.py:1238-1247`) |
| Page, file, screen text → model | quoted parts with content kinds | `consent.compose` (`consent.py:304-327`); `llm.scrub` (`llm.py:166`) |
| Page → click | labels, destinations | `pagecontrol.pick_tier` only raises (`pagecontrol.py:835-853`); `registry.tier_for` takes the highest (`registry.py:335-339`) |
| Bridge add-on → Voice OS | snapshots | token, Host, Origin (`bridge.py:389-397`); size and field limits (:44-63); never an action verb (:432) |
| Browser page → Console | GET requests | token, Host, Origin, `Sec-Fetch-Site` (`console/security.py:57-82`); CSP (:25-36) |
| Repository → Studio, Theater | git objects, config | `readgit.prepare` (`readgit.py:33-124`); home confinement on the web route (`studio/web.py:71-92`) |
| Voice OS → cloud | prompts | `consent.Gated` grants bound to route and kinds (`consent.py:544-568`); fail-closed settings (`report.py:118-144`) |
| Voice OS → desktop programs | argument lists | no shell: `commands.parse_line` refuses pipes, quotes, redirection and chaining, and programs in `NEVER` (`sudo`, `su`, `pkexec`, `rm`, `dd`, …) (`commands.py:97`, :326-345); `registry.tier_for` makes `sudo`/`su`/`pkexec` tier 4 (`registry.py:329-334`) |

## 11. Failure and recovery

| Failure | What the code does | Source |
|---|---|---|
| Voice OS killed or crashed mid-task | at start, open tasks become `interrupted`; nothing re-runs until the person resumes | `taskstore.py:537-548`; `ptt.py:304` |
| Crash between `attempted` and the effect's end | the next gateway records the dead writer's open attempts as `recovered_unknown`; a live writer's attempts stay open | `authgate.py:615`, :873 |
| Effect log not writable | `attempted` cannot be written, so the effect does not start (`Unrecorded`); an unhealthy log makes the gateway refuse tier ≥ 1 until a synced write succeeds | `authgate.py:1133-1137`; docstring :20-40 |
| Crash during a file batch | at the next file operation, `filejournal.recover` settles each cut-off batch by where its files actually are; nothing is moved by recovery | `filejournal.py:440-460`; `fileops.py:170-180`, :251 |
| Damaged SQLite store | set aside as `.corrupt-<time>` and a new store started | `taskstore.py:259-267`; `contextstore.py:839`, :901-902 |
| Step timeout | the step's child token is cancelled, its tracked helpers killed (SIGTERM, then SIGKILL); a tier 2–3 step whose worker is still running is refused until it ends | `runtime.py:918-942`, :53-55; `cancel.py:201-220` |
| Unknown outcome (sent, maybe landed) | recorded `unknown`; never repeated automatically | `contracts.py:588-590`; `orchestrator.py:318-321` |
| Stop | token cancel → grants revoked → pipelines and jobs stopped → modifiers released → state cleared → stopped record | `ptt.py:1027-1061` |
| Agent job after a restart | re-adopted if the same process still runs, else marked done or interrupted; pipelines are not resumed | `agentjobs.py:785-811`; `agentpipes.py:215-240` |
| Cloud provider fails | the chain falls through to the next ready model; a send that left but got no answer is `sent_no_answer`, one that never left `unreached` | `llm.py:633-661`; `consent.py:589-598` |
| `config/agent.txt` missing or unreadable | cloud routing closed: local only, every sharing switch off | `report.py:43`, :70-71, :118-144 |
| Lost approval trail lines | kept in memory up to 256, then dropped and counted as lost | `approvals.py:334-336`, :413 |

```mermaid
flowchart TB
    Start(["Voice OS starts"]) --> Lock{"state/panel.lock free?"}
    Lock -- no --> Front["bring the running window forward, exit"]
    Lock -- yes --> Gate["Actor built: the Gateway's recover_once writes recovered_unknown for a dead writer's open attempts"]
    Gate --> Open["stores opened; a damaged or unknown-schema store is set aside and a new one started"]
    Open --> Interrupt["taskstore.interrupt_open: open tasks become interrupted"]
    Interrupt --> Jobs["the window adopts agent jobs: a live one is re-adopted, else done or interrupted; pipelines are not resumed"]
    Jobs --> Idle(["ready: nothing re-runs until the person resumes"])
    Idle --> FileOp["next file operation: filejournal.recover settles cut-off batches by where the files are"]
    Idle --> Step["a step runs"]
    Step --> Timeout{"over its time limit?"}
    Timeout -- yes --> Kill["cancel the child token: SIGTERM then SIGKILL to tracked helpers; refuse a tier 2-3 retry until the worker ends"]
    Timeout -- no --> Outcome{"outcome"}
    Outcome -- "unknown" --> NoRepeat["record unknown; never repeated automatically"]
    Outcome -- "failed (passing failure, idempotent, tier 0-1)" --> Retry["one retry"]
    Outcome -- "verified" --> Record["checkpoint and audit record"]
    Step --> Stop{"Stop"}
    Stop --> Halt["halt: token, grants revoked, jobs stopped, keys released, state cleared, stopped record"]
```

Sources: as in the table above; the order at start is `ptt.Actor.__init__` (gateway `ptt.py:251`, task store
`:303-304`, context `:305`) and the window's adoption of agent jobs (`panel.py:832-840`).

## 12. Entry points

From ARCH_INVENTORY.md "Entry points":

| Entry | How | Dispatches to |
|---|---|---|
| `voice-os` (`pyproject.toml` console script) | `voice_os.__main__:main` | subcommands below |
| `panel` (default) | `__main__.py:34` | `_panel` → `panel.run_panel` (:210-213) |
| `listen` | :35 | `_listen` (:216): `Engine` + `run_voice` |
| `run "<phrase>"` | :55 | `_run` (:344) → `answer_phrase` (:329) → `build_actor` (:266) → `Actor.accept` |
| `check`, `memory`, `hear` | :36-38 | `_check` (:354), `_memory` (:143), `_hear` (:116) |
| `install`, `uninstall`, `autostart` | :39-42 | `_lifecycle` (:164) |
| `bridge on/off/status/pair` | :44 | `_bridge` (:188) |
| `console` | :46 | `console.cli.run` |
| `studio <path>` | :49 | `studio.cli.run` |
| `theater` | :53 | `theater.cli.run` |
| `python -m` | `voice_os.__main__`, `voice_os.studio.cli`, `voice_os.theater.cli`, `voice_os.xping` (the window ping helper) | — |
| HTTP servers | `bridge` (`bridge.py:343`), `console.server.ConsoleServer` (`console/server.py:70`) | loopback only |

## 13. Dependency map and cycles

The full graph, per module, with each edge's kind and line, is in [ARCH_INVENTORY.json](ARCH_INVENTORY.json); the
tables are in [ARCH_INVENTORY.md](ARCH_INVENTORY.md).

**Import cycles found:** 4 strongly connected components over eager + lazy imports; **none over eager imports
alone.** Every cycle is closed by at least one import inside a function, so Python's import order cannot fail on
them; they are runtime coupling, not load-time breakage.

| # | Size | Members | Internal edges (lazy) | What closes it |
|---|---:|---|---|---|
| 1 | 61 | `agent`, `agentjobs`, `agentpipes`, `appcatalog`, `assistant`, `awareness`, `browse`, `choose`, `clicks`, `cloudsend`, `codehelp`, `commands`, `consent`, `context`, `contextstore`, `contracts`, `controls`, `copying`, `devtools`, `dictation`, `editor`, `editorext`, `fileagent`, `filejournal`, `fileplan`, `files`, `fixes`, `folderpick`, `folders`, `fuzzy`, `hints`, `homefiles`, `keyactions`, `llm`, `makefiles`, `media`, `menus`, `nav.spoken`, `options`, `organize`, `packs`, `pagecontrol`, `pageverify`, `parse`, `patches`, `patchfiles`, `perception`, `procctl`, `projectreport`, `projects`, `registry`, `research`, `schedules`, `sites`, `targets`, `taskplan`, `termagents`, `testgen`, `webcatalog`, `webplace`, `windows` | 272 (115) | 115 lazy imports; mutual pairs `agent`↔`controls`, `assistant`↔`consent`, `assistant`↔`llm`, `browse`↔`projects`, `choose`↔`cloudsend`, `choose`↔`folderpick`, `contracts`↔`targets`, `pagecontrol`↔`pageverify`, `parse`↔`sites`, `research`↔`sites`, `sites`↔`webcatalog` |
| 2 | 4 | `autopilot`, `ptt`, `restricted`, `stepcheck` | 5 (1) | `stepcheck` → `ptt` inside a function |
| 3 | 2 | `listen`, `panel` | 2 (1) | `listen` → `panel` inside a function |
| 4 | 2 | `phrases`, `writing` | 2 (1) | `phrases` → `writing` inside a function |

With the 25 dynamic edges (`packs.MODULES` loads the 23 pack modules; `console.apps.APPS` loads the Studio and
Theater web modules) component 1 grows to 84 modules, taking in 23 more: `audit`, `clispeak`, `desktopitems`,
`extension`, `fileops`, `installcap`, `nav.desktopconf`, `orb`, `ossettings`, `remember`, `resultlist`, `runtime`,
`snapshot`, `task`, `studio.web` and eight of the twelve `console/` modules (`apps`, `catalog`, `cli`, `dashboard`,
`embed`, `live`, `pack`, `server`).

What stays outside every cycle, and why it matters:

- `authgate`, `authz`, `approvals`, `policy`, `paths`, `cancel`, `desktop`, `a11y`, `screen`, `lifecycle_states`,
  `taskstore`, `orchestrator` are acyclic leaves or near-leaves. The authorization boundary imports only `authz`,
  `approvals` and `paths` and is pinned there by test (`authgate.py:1-4` docstring; `tests/test_authgate.py`).
- Studio and Theater import only `paths`, `files` and `readgit` (Studio) and `paths`, `readgit` (Theater), pinned by
  `tests/test_aios_isolation.py:26-34`.
- Hubs by fan-in: `paths` (50), `cancel` (35), `packs` (30), `files` (29), `dictation` (28), `llm` (23),
  `contracts` (20). Hubs by fan-out: `ptt` (50), `registry` (40), `panel` (33), `__main__` (28), `runtime` (25),
  `packs` (24 with dynamic edges). `registry`, `ptt`, `panel` and `engine` are composition roots: they import most
  feature modules eagerly.

Effect call sites (static, incomplete; ARCH_INVENTORY.json `effect_modules`):

| Effect | Modules with a matched call site |
|---|---|
| process start | `agentjobs`, `agents`, `apps`, `codehelp`, `commands`, `console.cli`, `desktop`, `devgate`, `devgit`, `devtools`, `extension`, `folders`, `keyactions`, `lifecycle`, `listen`, `media`, `nav.desktopconf`, `projectreport`, `projects`, `readgit`, `screen`, `sites`, `speech`, `studio.gitcmd`, `sysinfo`, `theater.source` |
| signal | `agentjobs`, `cancel`, `extension`, `listen`, `procctl`, `screen`, `speech` |
| network | `amo`, `assistant`, `bridge`, `console.embed`, `llm`, `models`, `webresults` |
| file write | 40 modules, among them every store of §9; the console's matches are its read-only SQLite and private temporary copy |

`agents._spawn` (`agents.py:70-71`, a `subprocess.Popen` reached by OPEN_AGENT) and `lifecycle.raise_window`'s
`xdotool windowactivate` (`lifecycle.py:220-235`) are process starts that GATE3_REVIEW.md finding 5 found outside the
guard's lists in #69; the scan lists both modules.

## 14. WS10 modularization: assessment

**The move is deferred in this release.** The effect-guard work (GATE-3, PR #69 and its step 2) is changing the same
modules (`authgate`, and the modules of its 65 primitives; GATE3_REVIEW.md names among them `desktop`, `procctl`,
`agentjobs`, `agentpipes`, `llm`, `assistant`, `media` and `cancel`), and a package move would conflict with every
one of its commits. A frozen earlier attempt is
preserved as tag `archive/wt-aios-refactor-2026-11-20` (commit `9e3bc8b6`, the uncommitted work of
`refactor/aios-packages` on `c58b4c80`).

### 14.1 The proposed split

The directive's packages (core, voice, agents, effects, safety, computer, web, fs, memory, console, studio, theater,
navigation, dev, observability; also in [RC1_REPORT.md §7](RC1_REPORT.md)) as the archived attempt assigned the
modules, mapped onto `main` in [WS10_PROPOSED_PACKAGES.json](WS10_PROPOSED_PACKAGES.json). Four modules added since
(`authgate`, `phrases`, `questions` → safety; `consent` → effects) have no archive precedent and were assigned for
this assessment only. `__main__`, `paths` and the package root stay top-level nodes, as in the archive.

### 14.2 Against the real import graph

`scripts/arch_inventory.py --groups docs/aios/WS10_PROPOSED_PACKAGES.json` (ARCH_INVENTORY.md, "Proposed package
groups"):

- **Over eager imports alone, 10 of the 15 packages form one cycle:** agents, computer, core, dev, fs, memory,
  observability, safety, voice, web. With lazy imports, effects and navigation join (12); with dynamic ones,
  console, studio and theater too (15). The module graph has no eager cycle, so the split would load, but its
  packages would not be layers: every one of the ten depends on every other at import time, directly or through the
  others.
- **The edges that make it so** (module-level, eager; ARCH_INVENTORY.json has each line):
  - `core` ↔ everything: `registry` (core) eagerly imports 40 internal modules (from `registry.py:10` on;
    ARCH_INVENTORY.json), and `engine` imports `a11y`, `desktop`, `screen`, `amo`, `extension`, `dictate`, `parse`; while `packs`, `cancel`, `options`,
    `contracts` (also core) are imported by nearly every feature package. Core is both the bottom and the top.
  - `computer` ↔ `voice`: `awareness`, `clicks`, `context`, `hints`, `keyactions`, `menus` import `dictation`
    (`dictation.py`, 1,414 lines, fan-in 28), and `dictate`, `fuzzy`, `parse`, `panel` import `a11y`, `desktop`,
    `screen`, `apps`, `controls`.
  - `computer` ↔ `web`: `awareness`, `context`, `controls`, `hints`, `keyactions` import `browse`, `pagecontrol`,
    `research`; `bridge`, `browse`, `choose`, `extension`, `installcap`, `pagecontrol` import `a11y`, `screen`,
    `clicks`, `desktop`.
  - `voice` ↔ `web`: `parse` imports `sites`, `webcatalog`, `webplace`; `sites` imports `writing`, `text`.
  - `agents` ↔ `safety`: `restricted` (safety) imports `autopilot` (agents).
  - `dev` ↔ `fs`: 16 eager imports of `files`, `extract` from dev; `homefiles` imports `patches`.
- **A layered variant does not fix it alone.** Moving the shared leaves (`cancel`, `text`, `options`, `contracts`,
  `packs`, `lifecycle_states`, `task`, `snapshot`, `targets`, `paths`) to a base layer and the composition roots
  (`registry`, `engine`, `panel`, `ptt`, `listen`, `orb`, `__main__`) to an app layer still leaves a 12-package
  eager cycle, through `dictation`'s shared helpers, `parse`↔`sites`, `controls`→`agents`/`research` and
  `restricted`→`autopilot` (computed with the script's `group_graph` on that mapping; not committed as a file).
- **The gate pins paths.** `tests/test_size_budget.py:20` budgets `ptt.py` and `autopilot.py`, and
  `devgate.check_size` fails when a budgeted file "was at the base and is gone" (`devgate.py:285-322`): a move of
  either file fails the gate until the budget test and the gate learn the new path. `authgate.EXEMPT` and the
  guard's lists name functions as `"module.function"` strings (`authgate.py:702-703`); `packs.MODULES` and
  `console.apps.APPS` name modules as strings (the 25 dynamic edges); `tests/test_authgate.py` pins `authgate`'s
  import set; `tests/test_aios_isolation.py` pins Studio's and Theater's. Each needs a mechanical update in the same
  commit as its move.
- **The archive cannot be applied.** It changes 326 files (+2,909/−2,874; 143 test files) against `c58b4c80`, and
  `main` has 140 commits and 49 changed source files (+5,292/−614) since then.

### 14.3 Recommended order (after the effect guard is merged and certified)

Each step is its own batch: `git mv` plus mechanical import rewrites, the whole suite green before and after, and
`scripts/arch_inventory.py --check` regenerated in the same commit.

1. **Guard first.** Wait for GATE-3 step 2 and its certification; then freeze the primitive list.
2. **Extract before moving** (no file moves yet): break the cross-package edges of §14.2 one by one, starting with
   the ones the layered variant still needs: split the `dictation` helpers that computer, web, fs and dev import into
   a leaf module; move `restricted`'s `autopilot` import inside its function; split `parse`'s site vocabulary from
   `sites`; separate `controls`' dispatch from the `agents` and `research` features. Re-run the group graph after each.
   Create packages only when the eager group graph has no cycle, or when Ahmad accepts package cycles (packages as
   namespaces only, with no layering rule).
3. **Already isolated, lowest risk:** `studio/`, `theater/`, `console/` are packages already and outside the eager
   tangle; only `nav/` gains `editorext` and `ossettings` (pack modules, loaded dynamically).
4. **Leaves into `core`:** `paths`, `cancel`, `text`, `options`, `contracts`, `lifecycle_states`, `task`,
   `snapshot` (fan-in up to 50, few or no imports of their own).
5. **The authorization cluster into `safety`/`effects`:** `authz`, `authgate`, `approvals`, `policy`, `consent`,
   `cloudsend`, `phrases`, `questions`; `authgate`'s pinned import set already makes it a clean cluster. Update
   `EXEMPT` and the guard's module strings in the same commit.
6. **Feature packages, leaf-most first:** `observability` (`audit`, `memwatch`, `recall`, `report`), `memory`,
   `fs`, `dev`, `web`, `computer`, `voice`, `agents`; update `packs.MODULES` and the size-budget paths as each moves.
7. **Composition roots last:** `registry`, `runtime`, `engine`, `orchestrator`, `ptt`, `panel`, `__main__`.

## 15. Document claims checked against the code

Where an existing document, or a comment in the code, disagrees with what the code does at `19b68814`:

| # | Claim | Where | What the code does | Code |
|---|---|---|---|---|
| 1 | `state/autopilot.json` is "shared by the window and `voice-os run`"; "a plan started from the command line replaces a plan the window kept" | `docs/ARCHITECTURE.md:514`, `:551` | the command line keeps no plan file: `CommandLinePilot` leaves `store` None and only reads the window's file to say whose plan it is | `__main__.py:229-250`, `:325` |
| 2 | "Kept on disk; older finished tasks are deleted when a new one starts" | `taskstore.py:72` (comment) | `_trim` deletes every task outside the newest 200 by `updated`, finished or not | `taskstore.py:578-586` |
| 3 | an undo's evidence says the files are "back at their old names, the moved names gone" | `fileops.py:554` | `verified_back` counts a file when its identity is at the old name; it does not test the moved name separately (the forward check `verified` does) | `filejournal.py:687-695` vs :665-684 |
| 4 | `/api/info` reports `"read_only": true` | `console/server.py:253` | the Studio `analyze` and Theater `generate` app routes write `state/studio/` and `state/theater/` (the server docstring says so) | `studio/web.py:144-157`; `theater/web.py:82-91`; `server.py:15-16` |
| 5 | comments name `voice_os.policy.gate` as the rule that blocks `memory` effects in read-only mode | `contracts.py:264`, `:316` | the runtime and gateway call `authz.verdict_for` directly; `policy.gate` (a wrapper of the same rule) is called only by tests | `authgate.py:1259`; `policy.py:82-86` |
| 6 | "files … in an approved folder" for organizing | `docs/aios/RC1_ACCEPTANCE_CHECKLIST.md` 5.1 | file organizing is scoped to the home folder minus protected paths, not to `config/approved-roots.txt` (which governs reading and project work) | `fileops.py:123-124`; `fileplan.py:8-15`; `files.py:22`, :205-229 |
| 7 | Theater's git reads use `-c core.fsmonitor=false` | `theater/source.py:3` (docstring) | the setting is passed through `GIT_CONFIG_COUNT` environment variables by `readgit.prepare` | `readgit.py:33-42`, :118-124 |
| 8 | the line references in `lifecycle_states.py`'s transition comments | `lifecycle_states.py:104-151` | pinned to `5f3afbf` and partly stale (e.g. `orchestrator.py:215` is now :216) | `orchestrator.py:216-219` |

Claims spot-checked and found to agree: 185 source files and 159 registry capabilities with base tiers 71/63/19/6
(`SYSTEM_DESIGN_CURRENT.md` §1); approval trail rotation at 256,000 bytes and Bridge limits (512,000-byte body, 400
controls, 200 headings, 40,000 characters); console caps (32 connections, 8 streams); task store newest 200 and
context store 7 days; `authgate.MODE` off; the Bridge is a reader with no action verbs (`bridge.py:60`, :432; the
add-on answers only `snapshot` and `text`); Studio and Theater spawn only read-only git.

Line references in `docs/verification/2026-11-21/GATE3_REVIEW.md` (on the local branch
`verify/post-consolidation`) are at `52c6ef8`, not `main`; for example `MODE` is at `authgate.py:700` there and :699
on `main`. That is a different commit, not a disagreement.

## 16. Limits of this document

- Static reading only: nothing was run against the live desktop; the effect scan is a name match (it over-counts
  `.kill()` and `.unlink()` on other objects and misses calls through variables or `getattr`).
- Line numbers are at `19b68814`; the effect-guard merge moves them in `authgate.py` and the primitive modules.
- The component facts came from three read-only passes over the source; this batch re-read a sample (the
  disagreements above, the lifecycle tables, `interrupt_open`, `_trim`, `verified_back`, `Broker` construction) and
  found them as reported. Lines it did not re-read are marked by their source and can be checked the same way.
