# Voice OS (AIOS) architecture

**As of:** 2026-11-01, branch `feat/agent-engine-2026-11-01`: PR #5's work, PR #4 merged in, and the agent engine. Every box below names the module that does the work in `src/voice_os/`. Deeper notes on single topics are in [docs/architecture/](architecture/) (data flow, memory, reliability, security, task orchestration).

Voice OS is a local assistant for one X11/XFCE laptop. It hears speech with Vosk, decides what was meant with fixed rules first, checks every step against a permission tier computed in code, acts through desktop tools (xdotool, wmctrl, xclip, the accessibility tree, Tesseract OCR), checks that the action really happened, writes an audit record, and answers aloud with Piper. A language model is optional: it may plan with known commands, explain, or rewrite, and its output is data checked against the capability registry, never a command.

Counts at this commit: 79 modules, 70 registered capabilities (the developer-command and report capabilities of PR #4 included); tier 4 is refused by the parser and the policy).

## 1. The whole system

```mermaid
flowchart TD
    MIC[Microphone] --> LISTEN["listen.py / handsfree.py<br/>loudness segments speech;<br/>Gate admits only addressed speech"]
    BTN[Hold-to-talk button] --> LISTEN
    LISTEN --> STT["stt.py + panel.decode_hold<br/>Vosk small model:<br/>grammar pass, then free pass"]
    STT --> ACTOR["ptt.Actor.accept<br/>stop, approve/reject, dictation,<br/>help, reminders, site follow-ups"]
    TYPED["voice-os run 'phrase'"] --> ACTOR
    ACTOR -->|several commands| SPLIT["agent.split_steps<br/>(+ COMPOUNDS)"]
    SPLIT --> ORCH["orchestrator.Orchestrator<br/>check every step first,<br/>task state machine, limits"]
    ORCH -->|"one step at a time,<br/>back through the actor"| ACTOR
    ACTOR -->|one command| RUNTIME["runtime.Runtime.command<br/>runtime.plan → Task"]
    ACTOR -->|"'autopilot …', or not a command<br/>(autonomy auto)"| PILOT["autopilot.Autopilot<br/>plan → validate → execute →<br/>verify → recover → check"]
    PILOT <-->|"plans, decisions, checks"| LLM["llm.ModelChain<br/>OpenRouter gpt-4o → openrouter/free<br/>→ other keys → local Ollama"]
    PILOT -->|"checked plan<br/>(taskplan.build_plan)"| ORCH
    RUNTIME --> PARSE["parse.parse + controls.control_command<br/>+ files.interpret"]
    PARSE --> REG["registry.CAPABILITIES<br/>typed arguments, tier, timeout,<br/>run(), verify()"]
    REG --> POLICY["policy.gate + registry.tier_for<br/>allow / confirm / confirm_echo /<br/>preview / block"]
    POLICY -->|confirm| APPROVE["approvals.Broker<br/>single-use grant bound to<br/>capability + argument digest"]
    APPROVE --> RUN
    POLICY -->|allow| RUN["capability run()<br/>desktop.py, apps.py, browse.py,<br/>clicks.py, dictation.py, devtools.py …"]
    RUN --> VERIFY["capability verify()<br/>window title, read-back,<br/>file bytes, exit code"]
    VERIFY --> AUDIT["audit.AuditLog<br/>redacted JSONL"]
    VERIFY --> STORE["taskstore.TaskStore<br/>(tasks of several steps)"]
    AUDIT --> SPEAK["speech.py (Piper)<br/>spoken reply + window text"]
```

## 2. Voice pipeline

```mermaid
flowchart LR
    A[Audio frames] --> B["listen.py<br/>energy segmentation"]
    B --> C{"handsfree.Gate.admit"}
    C -->|"'AIOS …', 'hey AIOS …', 'computer …'<br/>or 2+ name-like sounds, or one 'ios',<br/>before a command or a sentence of commands"| D[addressed text]
    C -->|stop words, approval answers,<br/>dictation while on,<br/>8 s follow-up window| D
    C -->|anything else| X["ignored<br/>(shown, not acted on)"]
    D --> E["panel.decode_hold<br/>commands: grammar pass<br/>(parse.command_grammar + config/spoken-names.txt),<br/>free pass for queries<br/>page: page grammar + free speech<br/>free: n-best, spoken punctuation preferred<br/>(stt.pick_dictation)"]
    E --> F["ptt._words<br/>[unk] → ignored, except stop"]
    F --> G[ptt.Actor.accept]
    G --> H["speech.speak<br/>listening pauses while speaking"]
```

Inside a sentence, `parse.sentence_slips` mends a known mishearing ("which to vs code" → "switch to vs code") before the sentence is split. The grammar pass is what makes the small Vosk model usable for commands: a phrase that ranks first in the grammar pass wins. Phrases said after the name drift in the grammar pass unless the whole phrase is listed, so `a i o s start dictation`, `… stop dictation` and `… what can i say` are listed (synthetic voice: 0/4 → 6/6, 2026-11-01).

## 2a. Voice to action, one goal

```mermaid
sequenceDiagram
    actor You
    participant Gate as handsfree.Gate
    participant STT as panel.decode_hold (Vosk)
    participant Actor as ptt.Actor
    participant Pilot as autopilot
    participant Model as llm.ModelChain
    participant Orch as orchestrator
    participant Run as Runtime + capability
    You->>Gate: "AIOS, open GitHub, find my ClassroomOS repository, … tell me what changed"
    Gate->>STT: addressed speech
    STT->>Actor: words (grammar pass + spoken names)
    Actor->>Actor: fixed commands? split_steps? (no: not every part is a command)
    Actor->>Pilot: goal
    Pilot->>Model: request + screen as data (PLAN_SYSTEM)
    Model-->>Pilot: parts + steps (JSON)
    Pilot->>Pilot: validate: completeness, steps, needs, tiers (code)
    loop each run of steps
        Pilot->>Orch: phrases + tiers
        Orch->>Run: each step: re-check, gate, run, verify, audit
        Run-->>Orch: said + records
        Orch-->>Pilot: status + step states
        Note over Orch,You: tier 2 → "Say approve to …" → you say approve → it goes on
    end
    Pilot->>Model: evidence (CHECK_SYSTEM)
    Model-->>Pilot: parts judged + answer
    Pilot-->>You: outcome (Piper), what was not done and why
```

## 2b. Autonomous execution and recovery

```mermaid
flowchart TD
    G[goal] --> O[observe the screen] --> P[model plans parts + steps]
    P --> V{"valid and complete?<br/>(taskplan, code)"}
    V -->|no, first time| P2[sent back with the problems named] --> V
    V -->|no again| SAY1[say what cannot be planned]
    V -->|yes| R[run the next steps through the orchestrator]
    R --> S{step states}
    S -->|all verified| N{more steps?}
    N -->|"decide step"| D[model turns it into steps from the screen] --> R
    N -->|yes| R
    N -->|no| C[model checks the outcome from the evidence]
    S -->|waiting for approve| W[pause; resume after approve] --> R
    S -->|"unknown (may have happened)"| U[never repeated; say what to check] --> F
    S -->|failed| T{"repeatable and a passing failure,<br/>not retried yet?"}
    T -->|yes| R
    T -->|no| RP{"replans left (2)?"}
    RP -->|yes| P3[model replans the parts not done;<br/>a step that changed something is never repeated] --> R
    RP -->|no| B[skip the steps that need it; run the independent ones] --> N
    C -->|a part refuted, first time| P3
    C --> F[say the outcome: done parts, not done and why]
```

## 3. Task orchestration

```mermaid
stateDiagram-v2
    [*] --> created: split_steps gives 2+ steps,<br/>or an approved model plan
    created --> planned: every step checked first<br/>(fixed planner, registry, arguments, tier < 4,<br/>≤ 10 steps, no step > 3 times)
    created --> failed: any step refused → nothing runs
    planned --> running
    running --> verifying: step ran
    verifying --> running: verified → next step
    verifying --> completed: last step verified
    verifying --> failed: not verified (never repeated if it may have happened)
    running --> awaiting_approval: tier 2/3 step
    awaiting_approval --> running: approve (grant bound to that step)
    awaiting_approval --> cancelled: reject, expiry, Stop
    running --> cancelled: Stop (cancel token, subprocesses killed)
    running --> failed: 300 s limit
    completed --> [*]
```

Each step goes back through `Actor.accept` (`Actor._run_one`) exactly like a single spoken command, so it gets its own permission check, verification and audit record; the orchestrator reads the step's outcome from those records (`contracts.result_from_records`). Every state change is written to the task store (`state/tasks.sqlite3` for the window) first, so a crash leaves an interrupted task that `resume the task` re-checks before running anything.

## 4. Desktop interaction

```mermaid
flowchart TD
    CAP[capability run] --> WIN["windows.py / desktop.py<br/>wmctrl, xdotool:<br/>list, activate, title, class"]
    CAP --> APPS["apps.py<br/>allowlisted programs only;<br/>memwatch.launch_headroom<br/>before a new Firefox / VS Code"]
    CAP --> PAGE["browse.py / pagecontrol.py / sites.py<br/>keys to the browser in front,<br/>URLs built from allowlisted sites;<br/>YouTube results 1-10 (PR #4)"]
    CAP --> CMD["commands.py (PR #4)<br/>allowlisted argument lists in the approved<br/>project, no shell; 0 read · 1 open · 2 build/run"]
    CAP --> SEE["screen.py (Tesseract OCR)<br/>a11y.py (AT-SPI tree)<br/>bridge.py (optional Firefox add-on)"]
    CAP --> TYPE["dictation.py / writing.py / forms.py<br/>target proven first, inserted,<br/>read back; Enter never pressed"]
    CAP --> CLICK["clicks.py / menus.py<br/>accessible or OCR target,<br/>re-read before the click,<br/>consequential labels → tier 3"]
    CAP --> FILES["files.py / homefiles.py / folders.py / organize.py<br/>approved roots and home folders,<br/>secret files refused; a download moves<br/>only after approve, never over a file"]
    CAP --> CODE["devtools.py / patches.py / fixes.py / autofix.py<br/>tests, reviewed patches,<br/>all-or-none apply and undo"]
    CAP --> REPORT["projectreport.py / codehelp.py / extract.py<br/>facts from the project, git read-only,<br/>key sentences without a model"]
    WIN & APPS & PAGE & CMD & SEE & TYPE & CLICK & FILES & CODE & REPORT --> V["verify(): observed state<br/>(active window title, read-back text,<br/>saved bytes, exit code, OCR count)"]
```

## 5. Permission and safety controls

```mermaid
flowchart TD
    IN[Spoken or typed request] --> REF{"controls.refusal_line /<br/>parse refusals"}
    REF -->|sudo, rm, apt, shutdown,<br/>delete everything …| NO["refused: tier 4,<br/>never runs"]
    REF --> MAP{"maps to exactly one<br/>registered capability<br/>with valid arguments?"}
    MAP -->|no| NO2["'I cannot do that'"]
    MAP --> TIER["registry.tier_for(capability, arguments)<br/>computed in code; never from a model,<br/>a page or a file"]
    TIER --> G{"policy.gate"}
    G -->|tier 0-1| ALLOW[run]
    G -->|tier 2| ASK["'Say approve to …'<br/>approvals.Broker: single use,<br/>expires, Stop drops all"]
    G -->|tier 3: send, submit, pay, delete| ECHO["'Say approve submit to …'"]
    G -->|--dry-run| PREVIEW["preview only; logged dry_run"]
    G -->|--read-only and tier > 0| BLOCK[blocked]
    ASK --> ALLOW
    ECHO --> ALLOW
    ALLOW --> CANCEL["cancel.CancelToken checked between and<br/>during steps; tracked subprocesses killed"]
    CANCEL --> VER[verify] --> LOG["audit.redact: no secrets;<br/>page text, file names found,<br/>answers logged by length only"]
```

Untrusted text (pages, READMEs, files, command output) reaches a model only inside data blocks and cannot add a capability, raise a tier or approve anything. The one approval that covers more than one step is the lease of `fix the failing tests` (tier 2 run/apply/undo, one project, at most 7 uses, 10 minutes, ended by Stop).

## Where the state lives

| Path | What | Kept |
|---|---|---|
| `state/audit.jsonl` | every step: capability, arguments, tier, approval, outcome, verified, evidence | redacted; page text and found names by length |
| `state/tasks.sqlite3` | tasks of several steps and each step's state (the window; in memory for `voice-os run`) | last 200 |
| `state/reports/` | project summaries (new files, mode 600) | until you delete them |
| `state/acceptance/` | your acceptance answers; automated runs (`auto-*.json`) | until you delete them |
| `state/logs/memory.log` | one memory sample a minute | 256 KB, one rotation |
| `config/approved-roots.txt` | the projects Voice OS may read and change | you edit it |

## Known architectural limits

- X11 only (xdotool, wmctrl); Wayland is not started.
- Snap Firefox is outside the accessibility tree; page targets come from OCR unless the optional bridge add-on is installed.
- No local model fits in the memory free on this machine; model-backed features fall back (key sentences, failure lines) or say why.
- The small Vosk model is used for all speech (memory); long sentences with names it lacks ("classroom") lose words.
