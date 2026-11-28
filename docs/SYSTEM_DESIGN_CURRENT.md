# Voice OS and Layla system design

Snapshot: **20 November 2026, America/Vancouver**. Source baseline: **`9096ede6bbc378d8839d71474e7a21f09f1e8579`**. This describes the local checkout that was present when the project was rerun; it does not assume that another branch or the remote's newer commits are installed.

Voice OS is a voice-first operating layer for a Linux desktop. **Layla** is its assistant identity. **AIOS** names the broader operating-layer work, including a local Console, a project architecture Studio, and a simulated-workday Theater. The product runs as a user application over the existing desktop. It is not a replacement kernel, distribution, window manager, or general-purpose privileged agent.

The central design is: recognize speech locally, interpret fixed commands deterministically, prepare a typed action, compute its permission requirements in code, obtain any required approval, act through a bounded adapter, verify the result, and report evidence. Models help with open-ended intent and content, but do not define permissions.

## 1. Current implementation and scope

The repository contains the voice runtime, desktop and browser adapters, dictation and forms, approved-project tools, task orchestration and memory, cloud/local model routing, the authorization gateway, and all three AIOS applications. These components have progressed beyond the M8.1 text still present in the central status file. Dated batch records and source must be read alongside that older status.

Measured directly from this checkout:

| Item | Current source |
|---|---|
| Python runtime | 3.14.4; project requires Python >=3.14 |
| Python files under `src/voice_os/` | 185 |
| `test_*.py` files under `tests/` | 174 |
| Registry capabilities | 159 |
| Additional browser capability | `install_extension`, making 160 in the browser-enabled runtime |
| Registry base tiers | 71 tier 0, 63 tier 1, 19 tier 2, 6 tier 3; installer adds one tier 3 |
| Capability packs | 23 |
| Capability contract schema | 2 |
| Serialized prepared action format | 4 |
| Task / context SQLite schema | 4 / 2 |
| Gateway effect-event schema | `aios.effect-event/2` |
| Low-level effect guard mode | **`off`**; observe/enforce rollout remains pending |

Base-tier counts describe declarations. An action's actual tier can increase with its arguments, destination, context, or cloud route. Actor-owned operations such as dictation and schedule confirmation are additional authorization paths, not additional registry entries.

The implemented gateway is used by migrated action paths. That is distinct from universal enforcement at each low-level side-effect primitive: the latter has not been activated. Live microphone, browser, and desktop acceptance is also separate from automated coverage.

## 2. Product responsibilities and boundaries

| Area | Responsibility |
|---|---|
| Voice interaction | Push-to-talk, optional hands-free commands, visible listening state, spoken responses, pause and Stop |
| Desktop control | Open/focus allowlisted applications, inspect windows, navigate controls, pointer/keyboard actions, media and volume |
| Browser work | Navigate/search, inspect pages and results, read content, prepare forms and verify supported actions |
| Writing | Dictate into an identified field, revise text, recover/undo supported edits, ask before sending |
| Projects | Read approved roots, explain structure, inspect changes, propose/apply reviewed edits and run bounded commands |
| Tasks | Validate multi-step plans, execute serially, pause for approval, checkpoint, resume explicitly and preserve uncertainty |
| Memory | Remember selected context with provenance and expiry, expose recall/correction/forget operations |
| Console | Display recorded runtime activity, capabilities, dashboard data and local apps |
| Studio | Infer versioned project structure from static code and Git history |
| Theater | Generate a fictional one-hour desk simulation from Studio snapshots |

The runtime does not expose unrestricted shell execution to a model, use root helpers, bypass browser permission prompts, or derive authority from a page/document. Destructive, external submission, installation and similar actions use the applicable high-risk confirmation. Uncertain external outcomes are not silently converted into success.

The deployed desktop integration is X11-oriented. Wayland portability, complete concurrent voice supervision, universal primitive-level enforcement, and the proposed broad package refactor are not established properties of this snapshot.

## 3. System context and deployment

```mermaid
flowchart TB
    Person[Person] -->|speech or push-to-talk| Voice[Local audio and Vosk recognition]
    Person -->|buttons and hotkeys| UI[GTK orb and details window]
    CLI[voice-os run] --> Actor[Actor and deterministic command dispatch]
    Voice --> Admission[Hands-free admission]
    Admission --> Actor
    UI --> Actor
    Actor --> Tasks[Planner, autopilot and task orchestration]
    Actor --> Runtime[Runtime and capability registry]
    Tasks --> Runtime
    Actor --> Consent[Configured content and route consent]
    Tasks --> Consent
    Consent --> Models[Cloud providers or local Ollama]
    Runtime --> Gateway[Gateway decisions, approvals and scoped grants]
    Actor --> Gateway
    Gateway --> Adapters[Desktop, browser, files and project adapters]
    Adapters --> Desktop[Existing Linux desktop and applications]
    Adapters --> Proof[Outcome verification]
    Proof --> State[(Audit, effect events, task and context state)]
    Proof --> UI
    UI --> Speech[Piper or espeak output]
    Speech --> Person
    State --> Console[Local Console]
    Projects[Project files and Git objects] --> Studio[Studio static analysis]
    Studio --> Snapshots[(Versioned design snapshots)]
    Snapshots --> Theater[Theater simulation]
    Studio --> Console
    Theater --> Console
    Firefox[Firefox Bridge add-on] -->|structured observations only| Adapters
```

The normal deployment is one long-lived Python/GTK process. It owns the orb, details window, recognition workers, task state, in-process scheduling and optional embedded local services. Bounded subprocesses provide audio capture/playback, desktop helpers and explicitly requested project work. A local model server is a separate existing service, not something the runtime may replace or restart casually.

| Boundary | Implementation |
|---|---|
| Launch | [`voice-os`](../voice-os) sets `PYTHONPATH` and invokes the repository `.venv` |
| CLI | [`__main__.py`](../src/voice_os/__main__.py), default `panel` command |
| Desktop composition | [`panel.py`](../src/voice_os/panel.py) creates real adapters and the Actor |
| Single instance | [`lifecycle.py`](../src/voice_os/lifecycle.py) holds `state/panel.lock`; another launch requests the existing window |
| Browser observation server | Optional loopback Bridge at `127.0.0.1:47863` |
| Console server | Loopback `127.0.0.1`, automatically selected port by default |
| Local inference | Existing Ollama loopback service, discovered by the model manager |
| Durable files | Repository `state/`, excluded from source distribution |
| Credentials | Environment or `~/.config/voice-os/.env`; never copied into documentation |

The Console can run in its own foreground CLI process or as a thread inside Voice OS. Studio and Theater are Python packages with local HTML/CSS/JavaScript assets; they do not require an npm frontend build or a public hosting service.

## 4. Code organization

Most runtime modules remain directly under `src/voice_os/`. Newer app and settings packages are grouped in subdirectories. Logical layers below describe responsibilities, not a claim that all dependency directions are enforced by package boundaries.

| Layer | Principal source modules |
|---|---|
| Entry and user interface | `__main__`, `panel`, `orb`, `lifecycle`, `layla` |
| Speech | `listen`, `stt`, `handsfree`, `speech`, `text` |
| Interpretation | `ptt`, `parse`, `controls`, `agent`, `fuzzy`, `sites`, `phrases` |
| Execution contracts | `contracts`, `registry`, `packs`, `runtime`, `targets`, `snapshot` |
| Authorization and evidence | `authz`, `authgate`, `approvals`, `policy`, `audit`, `cancel` |
| Planning and supervision | `planning`, `taskplan`, `stepcheck`, `autopilot`, `orchestrator`, `longtask`, `supervise`, `recovery` |
| Desktop perception/action | `desktop`, `a11y`, `screen`, `awareness`, `perception`, `windows`, `clicks`, `keyactions` |
| Browser | `bridge`, `browse`, `pagecontrol`, `pageverify`, `webresults`, `research`, `extension`, `installcap` |
| Writing and forms | `dictation`, `writing`, `rewrite`, `revision`, `forms`, `resume` |
| Files and projects | `files`, `projects`, `fileops`, `makefiles`, `organize`, `readgit`, `commands`, `devtools`, `patches` |
| Models and disclosure | `llm`, `models`, `assistant`, `consent`, `cloudsend`, `report` |
| State and scheduling | `paths`, `session`, `taskstore`, `contextstore`, `remember`, `schedules`, `actorschedules` |
| Coding-agent coordination | `agents`, `agentjobs`, `agentpipes`, `termagents`, `autofix` |
| Local apps | `console/`, `studio/`, `theater/` |
| Settings navigation | `editorext`, `ossettings`, `nav/` |
| Development controls | `devgate`, `devgit`, `scripts/gate.py`, `scripts/test_report.py` |

Capability packs supply a `PACK` containing contracts, phrase matchers, grammar additions, validators and planner descriptions. Pack import rules avoid importing the half-built central registry/parser at module load. The current pack list is defined in [`packs.py`](../src/voice_os/packs.py); the complete user-facing capability inventory is generated in [`CAPABILITIES.md`](CAPABILITIES.md).

## 5. Voice and interaction flow

1. `listen.py` captures 16 kHz PCM through `arecord`, bounded by the held button or loudness-based utterance segmentation.
2. `stt.Transcriber` uses installed Vosk models. The small model supports command grammar decoding; freer decoding handles dictation and words outside the command grammar. Missing models cause a refusal, not an automatic download.
3. `panel.decode_hold()` chooses the relevant command/page/free/paused decoding path. The hands-free gate determines whether the recognized phrase is addressed to Layla.
4. `Actor.accept()` handles control words, current writing/task state and approval responses before ordinary command dispatch.
5. The resulting reply and evidence update the orb/details window and may be spoken by Piper. The configured Layla voice is Amy; espeak is the fallback when the voice assets or Piper are unavailable.

The orb indicates microphone activity, speaking, work, waiting approval and outcomes. A red indicator remains visible when the microphone is active. Hands-free defaults to on when no saved preference overrides it; the host check for this session reported it off. Hands-free mode accepts a narrow set of direct safe commands without a name; other requests use “Layla” or supported aliases. Named interactions open bounded follow-up/conversation windows. Tier-3 voice confirmation requires the addressed confirmation or its explicit UI control, with protection against the assistant hearing its own speech.

The panel currently suspends normal hands-free capture while its action worker runs or it speaks. Consequently, a spoken Stop cannot be assumed to arrive during an executing step. The Stop button/hotkey has an independent cancellation path. Live stop-to-last-effect latency remains a measurement requirement, with a target below 500 ms.

Sources: [`listen.py`](../src/voice_os/listen.py), [`stt.py`](../src/voice_os/stt.py), [`handsfree.py`](../src/voice_os/handsfree.py), [`panel.py`](../src/voice_os/panel.py), [`speech.py`](../src/voice_os/speech.py).

## 6. From intent to a prepared action

Fixed phrases take a deterministic path through `parse`, `controls`, pack matchers and `runtime.plan`. Control words do not need a language model. Multi-command splitting accepts a split only when its parts are recognizable. Fuzzy suggestions are bounded; a guess does not become general permission to act.

An open-ended request can use the configured model planner. The simple planner returns JSON containing at most eight short command phrases. The richer autopilot constructs a validated task plan with dependencies, observations and bounded recovery. Every proposed executable phrase must resolve to an existing capability with valid arguments. A model cannot add a capability, invent its tier, approve its own plan, or supply shell text for unrestricted execution.

The runtime prepares an immutable `ActionSpec` instead of storing only words to reinterpret later. It captures the capability, checked arguments, target identity, computed tier, execution/verification contract and preview binding. Before execution, the runtime checks that the stored contract still matches the registry and that the observed target is still the one approved.

```mermaid
sequenceDiagram
    actor User
    participant A as Actor
    participant R as Runtime
    participant G as Gateway
    participant T as Target and preview
    participant C as Capability
    participant L as Evidence stores
    User->>A: Command
    A->>R: Resolve command into typed step
    R->>R: Validate arguments and compute tier
    R->>G: Request decision
    R->>T: Bind identity and prepare preview
    alt Confirmation required
        R-->>User: Exact action, target and disclosure
        User->>A: Approve or reject
        A->>G: Confirm the pending request
    end
    R->>T: Revalidate prepared target and context
    R->>G: Enter scoped execution grant
    G->>L: Persist attempted event
    R->>C: Run with deadline and cancellation token
    C-->>R: Returned result
    R->>C: Verify observable result
    R->>L: Record outcome and verification evidence
    R-->>A: Structured outcome and reply
    A-->>User: Display and speak the result
```

A prepared step can be refused before acting if its arguments, capability contract, target, preview, route or relevant desktop context changed. Commands handled only by the Actor are not automatically eligible for a stored plan; plans require an executable registered contract.

## 7. Capability and result contracts

[`contracts.Capability`](../src/voice_os/contracts.py) requires these groups of fields:

| Contract area | Fields and purpose |
|---|---|
| Identity and input | `name`, allowed `arguments`, argument validator and optional bound arguments |
| Authorization | base `tier`, optional argument-specific tier calculation, declared `effects` and `category` |
| Execution | `run`, `timeout_s`, `retry_limit`, `idempotent`, optional binder and preview |
| Verification | `verify`, `verify_level`, `method`, `expects`, `target_kind` |
| Recovery/privacy | `rollback`, `reversible`, `private` |

Inputs are validated string-valued argument mappings under these contracts. Outputs combine the returned reply with a verifier's boolean/evidence and a structured result. Verification levels distinguish **observed effect**, **delivery**, and **self-report**. A returned function or delivered keystroke is not, by itself, proof of the final external outcome.

| Outcome | Meaning |
|---|---|
| `succeeded` | Verification supports the contract's success claim |
| `failed` | The operation failed according to available evidence |
| `blocked` | Policy, validation, approval or target checks prevented execution |
| `cancelled` | Stop/cancellation ended the operation |
| `waiting_approval` | The prepared action is waiting for its required response |
| `unknown` | The action may have happened, but its effect is unconfirmed |

Unknown outcomes do not trigger automatic repetition. Retries are bounded and permitted only where the operation's contract and observed outcome make them safe. The runtime also tracks late worker completion after a timeout so it cannot silently overlap a consequential retry.

## 8. Authorization, approvals and trust boundaries

[`authz.py`](../src/voice_os/authz.py) contains the tier policy, effect vocabulary and owner table. [`authgate.Gateway`](../src/voice_os/authgate.py) is the shared decision/grant boundary. [`approvals.Broker`](../src/voice_os/approvals.py) manages expiring, single-use approvals.

| Tier | Normal policy |
|---|---|
| 0 | Allow an eligible read/computation |
| 1 | Allow the bounded low-risk action |
| 2 | Ask for confirmation of the prepared action |
| 3 | Require the stronger named confirmation, such as `approve submit` |
| 4 | Refuse; never offer approval as an escape |

For ordinary capability actions, dry run returns a preview and read-only mode blocks acting tiers and persistent-memory changes even when a memory operation has tier 0. These modes do not guarantee zero model/network requests: separately configured model consent can authorize sends in either mode, except designated typing-only requests blocked in read-only mode. Delegated planning/resumption can also still ask questions. Owner/capability combinations absent from the code-owned table fail closed. Stop and halt remain available independently of normal action permissions.

Approvals are tied to the actual capability, arguments and prepared target/preview digest. Supported scoped leases have bounded time, use count, project and capability scope; they are not a blanket exemption from later content disclosure or changed-target checks.

The declared effect kinds are `keys`, `pointer`, `type`, `clipboard`, `spawn`, `signal`, `file_write`, `cloud_send`, `network`, `memory` and `schedule`. Declarations describe an action's possible effects. **They are not yet universally enforced at each primitive:** `authgate.MODE` is `off` in this checkout. The GATE-3 observe/enforce work remains a separate gate.

Trust boundaries:

- **Person → approval:** only an accepted user response or UI control can satisfy the pending request. A page, model answer, file or replayed record cannot approve.
- **Untrusted text → model:** pages, files and screen content are quoted as data and classified by content kind. Secret filtering and disclosure checks apply before sending.
- **Model → execution:** generated commands/JSON are validated against existing capability contracts.
- **Observation → identity:** a title, URL, PID, file identity or snapshot locates a target; it does not grant authority.
- **Repository → developer tools:** project contents and Git configuration are untrusted. Hardened readers avoid configured executable hooks/helpers and lazy network fetches.
- **Browser → local services:** Bridge and Console use separate tokens and loopback request checks; neither accepts page text as an authorization instruction.

## 9. Desktop and browser adapters

The desktop adapter uses X11/window-manager information, `xdotool`, `wmctrl`, clipboard helpers and application launchers. AT-SPI provides accessibility observations where available; OCR through Tesseract supplies another observation path. Helpers have bounded waits and task-owned cancellation. Captured screen images are transient rather than a continuous screenshot archive.

Targets are bound to appropriate evidence: window identifiers and process lifetimes, browser tab/URL identity, file metadata, repository roots, app-process sets, jobs or output directories. Revalidation happens after waiting for approval and immediately before acting. Missing or ambiguous identity can cause refusal. Same-title browser tabs remain weaker to distinguish without the Bridge.

The Firefox companion is a **reader**, not an action executor. Current add-on version is 0.3.0 (since b1741c3b; 0.2.2 before), using Manifest V2. It reads the active tab of the last-focused browser window and reports structured page observations; a private tab yields no report. Password fields/private windows are excluded; control names are derived from labels rather than current field values.

| Bridge property | Contract |
|---|---|
| Transport | Loopback HTTP, normally port 47863 |
| Pairing | Private token in `state/browser-bridge.token`, paired explicitly in the add-on |
| Challenge | `POST /v1/challenge`, asked without the token: the server proves it holds the pairing token (HMAC-SHA256 over nonce, context and port) before the add-on sends anything (add-on 0.3.0) |
| Poll | `GET /v1/poll`, long-poll for `snapshot` or `text` jobs |
| Reply | `POST /v1/result`, validated job result |
| Limits | 512,000-byte body, 400 controls, 200 headings, 40,000 page-text characters |
| Identity | Tab/window IDs, URL, title, viewport/geometry and reader source |
| Action | Actual keys/clicks remain in the Python desktop runtime |

Visible labels, form context and destination URLs can raise a click's tier. They cannot lower policy or supply approval. Extension installation uses the browser's own installation prompt; it does not edit profiles or bypass signing/permission prompts. The installer is added to the normal registry at browser-runtime construction.

Sources: [`desktop.py`](../src/voice_os/desktop.py), [`targets.py`](../src/voice_os/targets.py), [`screen.py`](../src/voice_os/screen.py), [`bridge.py`](../src/voice_os/bridge.py), [add-on README](../browser-extension/voice-os-bridge/README.md).

## 10. Writing, forms, files and project work

Writing has a bound target and explicit state. Dictation validates the focused field, inserts through supported accessibility/clipboard/keyboard paths, and checks the result where supported. Revision previews and approvals are connected to the text/field they refer to. Undo can restore a prior approved revision only while the relevant field and text still match; it is not a general ability to erase arbitrary content.

Sending a message and submitting a form are separate high-risk actions. A draft being present does not establish that it was sent. The runtime checks page/field identity and records an unknown outcome when it cannot observe enough evidence after submission. Form values come from user-approved profile facts and explicit input; unavailable personal facts must remain unknown. Browser/terminal accessibility limitations may prevent reliable insertion or send proof.

Approved project roots constrain runtime file reading and project actions. Proposed code edits are staged as reviewable changes, with bounded application/undo and test execution paths. `commands.py` uses an explicit argv allowlist and refuses shell operators, privilege escalation and disallowed paths. This does not prove the semantics of arbitrary project build scripts: an approved test/build command still executes that project's code.

File organization uses identity checks and journals so a move/rename can be verified and safely undone under supported conditions. Editor settings use parsed configuration and an undo journal. XFCE settings use supported `xfconf-query`/`gsettings` operations with policy and read-back; this is not unrestricted system configuration.

Sources: [`writing.py`](../src/voice_os/writing.py), [`dictation.py`](../src/voice_os/dictation.py), [`forms.py`](../src/voice_os/forms.py), [`commands.py`](../src/voice_os/commands.py), [`fileops.py`](../src/voice_os/fileops.py), [`editorext.py`](../src/voice_os/editorext.py), [`ossettings.py`](../src/voice_os/ossettings.py).

## 11. Planning, task state and recovery

The Actor owns the orchestrator, autopilot, long-task supervisor and the shared gateway. The orchestrator validates the complete task before execution, then runs prepared steps serially. Its default bounds are ten steps, 300 seconds and three repeats; long tasks provide their own budget. Autopilot has separate overall bounds, including 30 total steps, two replans and four decision expansions.

After a verified step, the task store persists outcome/evidence and relevant produced identifiers. A restart marks unfinished running/waiting work interrupted. Explicit resume revalidates the stored plan and target state; it does not repeat a completed or uncertain external operation solely because a checkpoint is missing.

Supervision supports plan/progress inspection, pause/resume, failure explanation and bounded retry. Retry requires evidence that a repeated action is appropriate. Recovery is classified by failure type, for example missing browser, network failure or a page that did not load. The implementation does not establish that all these spoken supervision commands can be heard during a busy microphone worker.

Task lifecycle and outcome are different concepts. A task may be running, paused or interrupted; an individual action may have succeeded, failed, been cancelled or remained unknown. Persisted state transitions are checked transactionally, and approvals retained for history are not automatically reusable after restart.

Sources: [`orchestrator.py`](../src/voice_os/orchestrator.py), [`autopilot.py`](../src/voice_os/autopilot.py), [`taskstore.py`](../src/voice_os/taskstore.py), [`longtask.py`](../src/voice_os/longtask.py), [`supervise.py`](../src/voice_os/supervise.py).

## 12. Models and information disclosure

Speech recognition and default speech output are local. Open-ended reasoning/content generation uses `llm.ModelChain`, configured per purpose: planning, checks, summaries, code explanation and code changes. Configured cloud fallback routes and a local Ollama option are selected within time/cancellation budgets.

The startup check reported configured OpenRouter/DeepSeek routes, other provider fallbacks and an installed local `qwen3:4b`. These are local configuration facts, **not fresh evidence of provider availability or answer quality**. No cloud completion was requested for this documentation. The installed local model was unavailable to this run because of memory headroom; fixed commands still have their deterministic path.

`consent.Prompt` is composed of classified `Part` values. Private kinds travel with observations, stored replies and resumed state. Unknown classification is conservative. Disallowed parts are omitted whole rather than merely having their label changed. Content can include user words, screen/page text, files, command output and choice/result lists, each with its appropriate disclosure rule.

`consent.Gated` obtains a gateway-computed, one-use consent tied to owner, capability, purpose, route and content kinds. Configuration is reread for each decision. A missing/unreadable file or an unrecognized setting/invalid route line closes cloud routing. An invalid sharing-switch value denies that category. An omitted switch in an otherwise readable file inherits its default: page text, command output and files default to allowed; screen and choice text default to denied. Requests and retries check Stop, and late responses must not restart work after cancellation.

Some cloud-backed capabilities bind their prospective disclosure into a tier-2 action preview. Other model requests rely on previously configured sharing consent. The system therefore does not promise a new interactive approval before every cloud call. Direct model-client calls are also part of the pending primitive-level guard work.

Secrets come from the environment or the private user configuration file. Key-shaped values are scrubbed from prompts/logs. Runtime memory is not a vector database or an unrestricted transcript archive, although writing/session and draft stores can contain the actual user text needed for recovery.

Sources: [`llm.py`](../src/voice_os/llm.py), [`models.py`](../src/voice_os/models.py), [`consent.py`](../src/voice_os/consent.py), [`cloudsend.py`](../src/voice_os/cloudsend.py), [`report.py`](../src/voice_os/report.py).

## 13. State and data model

State is local. New state files normally use mode 600 and new directories mode 700. `paths.write_private` writes a temporary file, flushes/fsyncs it and atomically replaces the target. Its directory sync is best effort; effect logging uses a stricter directory-sync helper that reports failure. Existing permissions are not universally repaired by these helpers.

| Location | Purpose and retention/boundary |
|---|---|
| `state/tasks.sqlite3` | Schema 4; task plans, statuses, budgets, confirmations and checkpoints; 200 newest tasks |
| `state/context.sqlite3` | Schema 2; sanitized project/task context with provenance; default seven-day retention |
| `state/context-forgets.json` | Pending forget keys/scopes, retried after storage failures |
| `state/autopilot.json` | Resumable unfinished plan, not permission to replay uncertain effects |
| `state/session.json` | Writing mode, target/chunks and legacy session state; can hold dictated text |
| `state/settings.json` | UI, hands-free and Bridge preferences |
| `state/profile.json`, `state/resume-drafts/` | Approved personal profile and generated resume drafts |
| `state/form-drafts.jsonl` | Prepared form records |
| `state/schedules.json` | Format 1 schedule state and identifiers |
| `state/audit.jsonl` | Action, approval, outcome and evidence records; redacted/private fields |
| `state/approvals.jsonl` | Separate approval trail |
| `state/effects.jsonl`, `.1`, `.lock` | Durable correlated gateway effect events, rotation and locking |
| `state/fileops/` | File-operation write-ahead/recovery/undo journals |
| `state/nav/` | Editor/desktop settings undo journals |
| `state/reports/` | Saved reports and summaries |
| `state/logs/` | Panel lifecycle, memory and model-use telemetry |
| `state/studio/<slug>/` | Versioned architecture snapshots/index and optional report |
| `state/theater/memories/` | Deterministic episode memories and index |
| `state/theater/exports/` | Standalone episode HTML players |

Task database tables:

```text
tasks(id, goal, source, status, steps, step_states, tiers,
      created, updated, screen, specs, results)
budgets(task_id, steps, seconds, used_steps, used_seconds, stopped)
confirmations(task_id, idx, capability, digest, how, at)
```

Prepared specs/results are serialized records inside the task row. A step checkpoint stores outcome, verified status, bounded evidence, produced identifiers, timestamp and failure class. Transitions use persisted state and `BEGIN IMMEDIATE` rather than trusting only an in-memory task copy.

Context database:

```text
items(scope, item, task, value, created, updated, expires,
      capability, action_id, audit_task_id, verified)
primary key: (scope, item)
```

The context allowlist covers places, results/searches, opened pages/files, summaries and created items. Raw page bodies, arbitrary session notes, window IDs and secret-shaped content do not become generic memory. Summaries expire by their individual timestamps. Forget/correction operations check durable state and report failure honestly; a failed disk write is not described as successful forgetting.

State migrations and corrupt-file recovery require care: opening a newer store may migrate it, and reverting source alone is not a complete database rollback. Damaged stores are set aside with bounded retained copies. Historical acceptance records should be checked before loading production state with a different revision.

Sources: [`paths.py`](../src/voice_os/paths.py), [`taskstore.py`](../src/voice_os/taskstore.py), [`contextstore.py`](../src/voice_os/contextstore.py), [`session.py`](../src/voice_os/session.py).

## 14. Scheduling

Scheduling is a thread inside the panel process, not cron or a new system service. A five-second tick checks due work only when the runtime is idle, unpaused, not dictating and not waiting for a question/approval. Recurrence kinds include once, after, daily, weekdays and download-completion events.

The store permits 20 active schedules and keeps up to 50 records. Explicit future timing is bounded to seven days. Missed/offline occurrences are reported and skipped, and work delayed beyond the supported grace period is not replayed indefinitely.

Creation asks for confirmation and binds the approved capability/tier. When due, the runtime checks that the command still means the approved action; higher-risk steps retain their own approval requirements. Screen-position-dependent actions, approval words and nested schedules are excluded. Cancellation is gateway-mediated and distinguishes cancellation before a write from a completed state change.

Sources: [`schedules.py`](../src/voice_os/schedules.py), [`actorschedules.py`](../src/voice_os/actorschedules.py).

## 15. Console

The Console presents local activity, a dashboard, a capability catalog and the app directory. It cannot execute a runtime capability or grant an approval. Its core readers consume audit/task/panel/memory/model-use files. The live timeline currently follows the action audit and associated logs, not the separate `effects.jsonl` event stream directly.

| Surface | Main endpoints |
|---|---|
| Core metadata | `/api/health`, `/api/info`, `/api/apps` |
| Activity | `/api/live/recent`, `/api/live/stream` using server-sent events |
| Dashboard/catalog | `/api/dashboard`, `/api/capabilities` |
| Apps | `/apps/studio/`, `/apps/theater/`, corresponding `/api/<app>/...` routes |

Authentication uses a per-run token passed initially in the launch URL and sent as `X-Console-Token` for API requests. Host/Origin checks restrict access, and CSP/no-framing/no-referrer/no-store policies apply. Browser opening goes through a temporary private HTML launch file so the token is not put in the browser process's command-line arguments. There is no cross-origin CORS API.

The server caps connections at 32 and SSE streams at eight. Live cursors track inode and byte offset, read complete lines, and reset on truncation/rotation. Polling is normally 250 ms with 15-second heartbeats. Database readers use read-only access with a private temporary-copy fallback.

“Read-only Console” means no runtime control and read-only core telemetry. **Studio analysis and Theater generation can write their own derived stores through app GET routes.** Analysis can run within the Voice OS process when embedded. Full-log dashboard scans and idle connection occupancy remain performance/availability limitations.

Sources: [`console/server.py`](../src/voice_os/console/server.py), [`console/security.py`](../src/voice_os/console/security.py), [`console/apps.py`](../src/voice_os/console/apps.py), [`console/live.py`](../src/voice_os/console/live.py).

## 16. Studio

Studio creates architecture views by deterministic static analysis. It does not import or run analyzed Python code, use a model to invent architecture, or claim that its call sequences are observed runtime traces.

```mermaid
flowchart LR
    Input[Working tree and sampled Git versions] --> Scan[Bounded source scan]
    Scan --> Facts[Python AST and JS import facts]
    Facts --> Resolve[Resolve modules and dependencies]
    Resolve --> Graph[Components, classes, cycles and layers]
    Graph --> Sequence[Bounded static call outlines]
    Sequence --> Store[(Versioned design snapshots)]
    Store --> Views[SVG, Mermaid, HTML and version diffs]
    Store --> Episode[Theater episode input]
```

Python analysis extracts imports, classes, fields/methods, functions, entry points and call sites. JavaScript/TypeScript imports use pattern matching; other languages contribute file/line inventory rather than equivalent deep analysis. Eager and lazy imports are distinguished, and typing-only imports do not count as runtime edges.

Graph processing uses strongly connected components, layered dependency layout, transitive reduction and constrained community grouping. These are structural heuristics. Dynamic dispatch, callbacks, calls through values and arbitrary object-attribute resolution are incomplete by design.

| Bound | Default/current value |
|---|---|
| Input scan | 1 MiB per file, 20,000 files, 96 MiB total |
| Static sequences | Three module hops, 40 steps, 14 resolved calls per function, 32 sequences |
| Historical versions | Eight by default; CLI maximum 40, web maximum 20 |
| Simultaneous analyses | One per Studio instance; overlap returns HTTP 409 |

Git history is read from objects without checking out revisions. First-parent versions are sampled across time and a changed worktree can be included. Parsed facts are cached by blob ID and path. Hardened Git reads restrict helpers/transports and lazy fetches. Web project selection is confined below the home directory and checks repository storage locations; it is broader than the voice runtime's approved-root registry. CLI input uses its own directory validation.

Storage schemas are `aios.design/1`, `aios.design-index/1` and `aios.design-diff/1`. A snapshot includes project/version, language/statistics, components/dependencies, modules/classes, entrypoints/sequences, external dependencies, cycles and analysis metadata. Source snapshot dictionaries remain a less strongly typed boundary than the runtime's action contracts.

Sources: [`studio/analyze.py`](../src/voice_os/studio/analyze.py), [`studio/history.py`](../src/voice_os/studio/history.py), [`studio/scan.py`](../src/voice_os/studio/scan.py), [`studio/store.py`](../src/voice_os/studio/store.py), [`studio/web.py`](../src/voice_os/studio/web.py).

## 17. Theater

Theater turns a Studio version into a **fictional simulation**, not a live desktop agent or evidence that the shown work occurred. It generates a 3,600-second episode using a deterministic seed, version, persona and quarter. Personas are coding, general and staff.

Scenes cover files, browser, editor, extensions, editor settings, terminal, chat, system settings, commit and dashboard, plus framing scenes. Displayed project text comes from bounded read-only Git/working-tree sources or synthesized design records. The player is a local animation and can be exported as standalone HTML.

The five-year lifecycle projection spans 20 quarters across software, hardware and operations. Its size-growth model fits log-size observations, falls back to a prior when history is inadequate, bounds growth and uses a saturation model. Those values are scenario assumptions, not validated forecasts or actual future measurements.

Episode schema is `aios.episode/1`; the memory index is `aios.theater-memories/1`; lifecycle data uses `aios.lifecycle/1`. Deterministic episode IDs use a hash of generation parameters. The store validates identifiers, rejects symlinks, limits loaded episode size to 32 MiB and serializes index writes across threads/processes. Web routes expose generation/list/read functions; there is no web delete route in the current module.

Sources: [`theater/episode.py`](../src/voice_os/theater/episode.py), [`theater/lifecycle.py`](../src/voice_os/theater/lifecycle.py), [`theater/store.py`](../src/voice_os/theater/store.py), [`theater/web.py`](../src/voice_os/theater/web.py).

## 18. Cancellation, durability and observability

Each utterance/task owns cancellation state, and each execution step receives a child token. Tokens are checked during waits and between steps; tracked helper subprocesses receive termination followed by kill after the supported grace interval. User applications launched by an action are not all treated as disposable helper processes.

`Actor.halt()` first cancels/revokes in memory, stops owned jobs and releases held modifiers. Audit I/O follows the immediate stop work, so waiting for a log lock does not delay initiating cancellation. This is a design property covered by automated tests, not a fresh measurement of the microphone path.

The system keeps three distinct evidence streams:

| Stream | Meaning |
|---|---|
| Action audit | Capability, computed tier, approval, result, verification and supporting evidence |
| Approval trail | Asked/granted/rejected/revoked permission history |
| Effect events | Correlated decision/attempt/completion/failure/verification/recovery events |

The effect writer persists an attempted event before entering the acting block. If required evidence cannot be kept, the action fails closed. Lock waits are bounded; rotation retains unresolved attempts; startup recovery records unfinished attempts belonging to a dead writer as unknown while leaving live writers' attempts open. A completed effect event and a verified outcome are separate facts. Private capabilities retain bounded metadata/lengths instead of their raw reply content in the action audit.

Memory telemetry records process resource use; model telemetry records bounded usage information. These are diagnostics, not proof of real-world success. Long-lived audit files, Studio snapshots and settings backups do not all have a uniform pruning policy, so storage growth remains an operational concern.

Sources: [`cancel.py`](../src/voice_os/cancel.py), [`authgate.py`](../src/voice_os/authgate.py), [`audit.py`](../src/voice_os/audit.py), [`memwatch.py`](../src/voice_os/memwatch.py).

## 19. Configuration and operation

| File | Configuration responsibility |
|---|---|
| `pyproject.toml` | Python package, pinned runtime/dev dependencies and tool settings |
| `config/approved-roots.txt` | Runtime file/project allowlist |
| `config/agent.txt` | Autonomy, sharing switches, provider routes and related runtime choices |
| `config/cloud-models.txt` | Cloud model route identifiers |
| `config/local-model.txt` | Local model preferences |
| `config/spoken-names.txt` | Spoken aliases |
| `config/github-owner.txt` | Configured account interpretation |
| `state/settings.json` | Per-user UI/listening/Bridge preferences |

Pinned Python dependencies are Vosk 0.3.45 and Anthropic 1.15.0; development pins are pytest 9.0.3, mypy 1.19.1 and Ruff 0.16.10. GTK/AT-SPI and desktop/audio helpers come from the machine environment, not those Python package declarations. Piper and speech/model assets must already be installed or separately approved.

Normal commands, from the repository root:

```bash
./voice-os check
./voice-os
./voice-os run --dry-run "open mousepad"
./voice-os --read-only
./voice-os console --no-open
./voice-os studio . --history 8 --out state/studio-report
./voice-os theater --list
```

The top-level Studio parser supports `path`, `--history` and `--out`. For its additional state-directory/quiet options, invoke the dedicated module:

```bash
PYTHONPATH=src .venv/bin/python -m voice_os.studio.cli . --history 8 --state state/design-run --quiet
```

A second normal launch brings forward the existing application; it does not reload that process's imported code. `--read-only` on a second launch does not retroactively change the existing process's mode. Use the application's Quit control before a deliberate fresh launch in a different mode.

Disable listening through the orb/settings or supported hands-free command. Quit through the details window's application controls. Autostart/menu lifecycle commands exist, but changing them is a separate explicit operation under the project's approval rules. Uninstall removes launcher/autostart entries; deletion of retained user state is a separate decision. This documentation run did not change those settings.

## 20. Verification of this snapshot

The project was invoked again with `./voice-os`. It exited 0 with **“Voice OS is already running. Its window is in front.”** This confirms the launcher acknowledged the existing instance; it does not certify that the already-running process had reloaded the source snapshot or that a human saw the window.

A separate fresh CLI process ran `./voice-os run --dry-run "open mousepad"` against this source. It exited 0 with `heard: open mousepad` and `Mousepad would be opened.` This exercises deterministic command preparation and preview without requesting an application launch; audible playback was not human-confirmed.

| Check on 20 November 2026 | Result |
|---|---|
| Host `./voice-os check` | Exit 0; command/dictation models, listed desktop helpers, GTK/accessibility and three microphone devices found |
| Sandbox startup check | Exit 1 because microphone devices were not visible; host check above resolved that environment distinction |
| `.venv/bin/ruff check src tests scripts` | Exit 0, `All checks passed!` |
| `PYTHONPATH=src .venv/bin/python scripts/capability_catalog.py --check` | Exit 0, catalog up to date |
| `./voice-os run --dry-run "open mousepad"` | Exit 0, `Mousepad would be opened.` |
| Selected documentation gate: `size,append_only,categories,secrets,mic,logs` | All six checks passed, exit 0; this was not the full pre-commit gate |
| Focused automated suites | Not run: the shared test lock remained occupied through 60-second and 600-second waits; both lock commands exited 1 before pytest started |
| Full-suite rerun | Not performed in this session; available memory was approximately 0.6–0.8 GiB and previous whole-suite runs exceeded 1 GiB runner RSS |
| Microphone/speaker/browser/real action acceptance | **MANUAL-PENDING** |

The host check took 0.92 s wall time with 68,672 KiB peak RSS; the launcher invocation took 0.75 s with 68,720 KiB peak RSS. These are short command measurements, not the long-lived application's peak load or voice latency. Existing process inspection observed PID 3130 at 22,188 KiB resident memory at that instant; it is not a controlled idle benchmark.

The fresh CLI dry run took 6.27 s wall time with 44,280 KiB peak RSS and 8% CPU, including the reply/output path. It is not a command-recognition latency benchmark. Detailed commands, outputs and the focused-suite disposition are in [the session test log](log.d/2026-11-20-system-design-current.testlog.md). Raw local evidence is under `state/verification/system-design-current/`.

For human confirmation:

1. Confirm Layla's existing details window is visible and its microphone indicator matches the saved hands-free setting. Turn hands-free off before a controlled push-to-talk check if needed.
2. Use push-to-talk for a harmless read/help phrase, and confirm the transcript and spoken response.
3. Run the appropriate existing acceptance steps for desktop/browser actions and approval rejection; do not infer those results from the startup check.
4. Use the Stop button during a controlled task, and measure stop-to-last-effect separately from speech recognition latency.

## 21. Remaining design and acceptance limits

- **Gateway rollout:** caller migration is implemented, but low-level guard mode remains off. Do not claim universal interception of every side effect or direct model-client call.
- **Concurrent voice control:** the panel does not normally listen while its action worker runs. UI Stop is the available independent route; concurrent spoken supervision needs further work and measurement.
- **Proof strength:** some capabilities verify delivery/self-report rather than a final external effect. Ambiguous sends, forms, clicks or timeouts must preserve uncertainty.
- **Model readiness:** configured model names do not prove a working provider account. The local model currently fails the memory-headroom check.
- **Desktop dependence:** X11 tools, accessibility quality, browser geometry and Bridge pairing determine reliability. Same-title tabs and unsupported field readers can block or weaken observations.
- **Source execution:** allowlisted build/test commands still execute project-controlled code. Hardened read-only Git inspection and approved project command execution are separate trust boundaries.
- **Local apps:** Console core telemetry is read-only; app analysis/generation writes derived stores. Studio work can compete with the voice process for CPU and RAM when embedded.
- **Static/synthetic products:** Studio diagrams are inferred from source; Theater stories/projections are synthetic. Neither proves end-to-end runtime behavior.
- **Retention:** not every audit/snapshot/backup store is automatically pruned. Persistent writing/profile/draft data is sensitive even when context memory is filtered.
- **State of acceptance:** historical branch notes contain stale “not merged” statements, and the central status is older than the current code. No milestone or enforcement gate is advanced by this documentation.

## 22. Source map and governing documents

| Document | Role |
|---|---|
| [SPEC.md](SPEC.md) | Original product requirements, milestone acceptance and risk register |
| [AGENTS.md](../AGENTS.md) | Engineering, safety and approval process |
| [AIOS_MASTER.md](AIOS_MASTER.md) | Broader project inventory and workstream context; read with its recorded date |
| [AIOS general operating-layer design](aios/GENERAL_OS_DESIGN.md) | Console/Studio/Theater/settings integration design |
| [Gateway inventory](aios/GATEWAY_INVENTORY.md) | Gateway migration paths and coverage context |
| [Gateway batch status](status.d/aios-gateway.md) | Dated GATE-1/GATE-2 work and pending GATE-3 |
| [Capability catalog](CAPABILITIES.md) | Generated contracts, tiers and spoken entry points |
| [User guide](USER_GUIDE.md) | User-facing operation and recovery |
| [Known limits](KNOWN_LIMITS.md) | Existing limitations and manual acceptance caveats |
| [Development gate workflow](process/PS2_WORKFLOW.md) | Verification, append-only batch logs and integration controls |

This snapshot is an implementation design and rerun record. It preserves the difference between implemented code, fresh automated evidence, historical evidence, and behavior that still requires a person at the desktop.
