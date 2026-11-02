# AIOS — Full System Design and Engineering Blueprint

> **History.** Superseded by [docs/SYSTEM_DESIGN_HANDOFF.md](../SYSTEM_DESIGN_HANDOFF.md) and [docs/STATUS.md](../STATUS.md). Kept unchanged below as a record.

> **Version:** 1.0 | **Date:** 2026-10-30 | **Status:** Target architecture and implementation plan, not a claim of deployed functionality
> **Platform:** Linux desktop (initially Ubuntu/Xubuntu, XFCE/X11), with portability considerations for Wayland
> **Purpose:** One practical, readable specification for engineers, coding agents, and students.

---

## 0. Executive summary

**AIOS** is a voice-first, multimodal, agentic interaction and orchestration layer **on top of Linux**. The Linux kernel continues to manage hardware, processes, memory, users, files, devices and permissions. AIOS translates human goals into verified, policy-controlled software operations. It does **not** initially replace the Linux kernel, create AGI, or guarantee that arbitrary websites and applications can be controlled without compatibility work.

**North-star experience:**

> “AIOS, open Firefox, find my ClassroomOS repository, inspect its presentation pipeline, create an architecture report, save it in the approved project folder, and explain the result.”

The system should recognize speech, resolve which repository is intended, produce a plan, validate permissions, observe app state, execute the plan one step at a time, verify outcomes, recover from limited failures, and report exactly what did and did not happen. Consequential actions such as publishing, pushing code, sending messages or deleting files require explicit authorization.

**Core loop:**

```text
OBSERVE → UNDERSTAND → PLAN → AUTHORIZE → ACT → VERIFY → RECORD → RESPOND
   ▲                                  │            │
   └──────────── reobserve / recover ─┴────────────┘
```

**Near-term milestone:** complete and validate **one real-microphone-to-verified-action** scenario before expanding autonomy. The last supplied development report says the Voice OS was stopped by a system low-memory event at 12:07, existing tests were mostly typed commands, and only “Open Firefox” / “Open YouTube” had earlier microphone checks. Those are reported facts from the previous agent, not independently verified by this document.

---

## 1. What the project is — and what it is not

| Concept | Current Linux desktop | Proposed AIOS layer |
|---|---|---|
| Input | Keyboard, mouse, microphone | Natural speech, text, optional vision, manual controls |
| User intention | Person manually decomposes goals | Intent parser and bounded task planner |
| Interaction | Human clicks and types | Policy-checked executors interact with apps |
| Observation | Human reads screen | Accessibility, structured APIs, browser DOM, screenshots |
| Reliability | Human catches errors | Verification and recovery, with human escalation |
| Memory | Human remembers paths and context | Explicit, inspectable session/project/task state |
| Authority | OS user and applications | Same OS authority, restricted by AIOS policy |

**Boundary:** AIOS is an application and set of services running with the privileges granted to it. It cannot automatically bypass app sandboxing, Linux security policy, captchas, device permissions or website authentication.

### 1.1 Analogy across physical, OS and intelligence layers

```text
PHYSICAL WORLD           LINUX OS                         AIOS
Microphone/speaker   →   Audio driver / audio service →   Speech + TTS
Display / GPU        →   Compositor / X11 / Wayland   →   Perception
Keyboard / pointer   →   Input stack / accessibility →   Action executor
CPU / RAM            →   Scheduler / memory manager  →   Resource budgets
Disk                 →   Filesystem / privileges     →   Task & project state
Network              →   TCP/IP stack / sandboxing   →   Approved connectors
```

---

## 2. Current evidence and engineering assumptions

### 2.1 Status inherited from the prior coding-agent report (not independently audited)

| Feature | Claimed evidence | What is still needed |
|---|---|---|
| Existing unit/regression suite | 259 tests passed | Re-run against latest commit |
| Firefox field dictation | 10/10 in test windows, twice | Real microphone and real target validation |
| Mousepad dictation | 3/3 twice | Real microphone |
| Focus-change stopping | 3/3 twice | Recheck with live audio and multiple windows |
| VS Code dictation | 6/6 in scratch file | Test spoken editor confirmation; keep terminal blocked |
| Browser steps | 7/7 on third run | Robustness across page variations |
| GitHub public search + README | 2/2 on third run | Owner-aware private repo access |
| Speech with microphone | Earlier “Open Firefox”, “Open YouTube” | Full manual acceptance steps 21–27 |
| Resource stability | Low-memory termination reported | Inspect OOM records and profile before restart |
| Static typing | 213 pre-existing errors reported | Track new errors separately, prioritize baseline reduction later |

### 2.2 Existing modules described in the report

`src/voice_os/{ptt,panel,writing,desktop,parse,controls,registry,runtime,files,screen,sites,pagecontrol,apps,dictation,browse,agent}.py` plus `tests/`, `scripts/field_check.py`, `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/TESTLOG.md`, and `docs/MANUAL-ACCEPTANCE.md`.

Reported pushed commits: `cbec744`, `9c1ad3d`, `c827564`, `d565922`, `9bae2a1`. **Do not use this as proof those commits still exist in the current checkout.** Inspect git status and history first.

### 2.3 Explicit engineering assumptions

- Single-user Linux desktop is the first deployment target; not a fleet or cloud service.
- Prefer a small modular Python core; do not introduce Redis, Kubernetes or microservices without need.
- App accessibility varies; the Firefox snap and VS Code are reported to have weak accessibility visibility in this environment.
- Fallback pointer/keyboard automation is risky and must be verified and bounded.
- Always distinguish **existing**, **tested**, **planned** and **unsupported** features.

---

## 3. Requirements and non-goals

### 3.1 Functional requirements

| ID | Requirement | Example acceptance |
|---|---|---|
| FR-001 | Capture microphone input with user-visible state | User can see/hear listening and stop it |
| FR-002 | Transcribe speech accurately enough for commands | Test corpus and real microphone cases |
| FR-003 | Distinguish command, navigation, dictation and agent modes | Dictating “delete everything” never executes deletion |
| FR-004 | Discover active desktop app/window and focused target | Correct app ID and current target state |
| FR-005 | Perform deterministic desktop actions | Open Firefox, change window, scroll |
| FR-006 | Edit text only in verified editable targets | No typing into unknown focus or terminal |
| FR-007 | Understand page structure via safest available interface | Resolve labeled field/link from DOM/accessibility |
| FR-008 | Execute multi-step plans with per-step verification | Stop on first unsafe/unrecoverable failure |
| FR-009 | Ask for approval before consequential changes | Explicit, scoped approve/deny |
| FR-010 | Stop/cancel tasks reliably | Emergency stop preempts planner where feasible |
| FR-011 | Persist safe task and project state | Restart resumes from verified checkpoints only |
| FR-012 | Explain results with evidence and uncertainty | Clear partial-completion report |
| FR-013 | Provide transparent UI/dashboard | Active mode, target, action, permissions, resources |
| FR-014 | Support configured GitHub owner | “My repo” resolves account before global search |
| FR-015 | Support controlled browser form completion | Validate each field, approval for submit |

### 3.2 Non-functional requirements

| ID | Category | Target/approach |
|---|---|---|
| NFR-001 | Safety | Least privilege; explicit side-effect classifications |
| NFR-002 | Performance | Measure p50/p95 speech-to-action latency; budgets determined from baseline |
| NFR-003 | Memory | Measure RSS, peak, shared memory, model lifecycle and OOM risk |
| NFR-004 | Reliability | Action verification, bounded retries, crash-safe task persistence |
| NFR-005 | Privacy | Local-first metadata; no sensitive content in default logs |
| NFR-006 | Maintainability | Typed contracts, tests, modular interfaces |
| NFR-007 | Interoperability | Backend adapters, avoid one browser/desktop dependency |
| NFR-008 | Transparency | Clear distinction: intended/attempted/verified/unknown |
| NFR-009 | Accessibility | Voice-first without removing accessible manual override |

### 3.3 Non-goals in initial releases

- Replacing the Linux kernel, desktop compositor, or permission architecture.
- Perfect universal automation of every third-party application.
- Unrestricted shell access to the LLM.
- Unapproved sending, publishing, installing, purchases, account changes, or destructive edits.
- Training an original foundation model before validating the product workflow.
- Distributed infrastructure for a single machine.

---

## 4. Architecture map: twelve layers

```text
L11  USER EXPERIENCE             voice UI / dashboard / notifications / kill switch
L10  CONTEXT & PERSONALIZATION   project registry / settings / memory
L09  OBSERVABILITY & RELIABILITY logging / tracing / watchdog / resource limits
L08  VERIFICATION & FEEDBACK    assertions / evidence / recovery / TTS
L07  ACTION EXECUTION           desktop / browser / editor / filesystem / git
L06  SECURITY & AUTHORIZATION   capability grants / approval / audit / secret isolation
L05  ORCHESTRATION              task graph / scheduler / durable state machine
L04  INTELLIGENCE               intent router / LLM planner / tool selection
L03  PERCEPTION                 accessibility / DOM / screenshots / window state
L02  INPUT PROCESSING           mic / VAD / ASR / dictation / input normalization
L01  LINUX INTEGRATION          X11-Wayland APIs / D-Bus / audio / process lifecycle
L00  HARDWARE                   CPU / memory / microphone / GPU / network / storage
```

These layers describe responsibilities, **not** necessarily 12 running processes. Logical boundaries should not create unnecessary process overhead.

### 4.1 System context diagram

```mermaid
flowchart LR
  U[User] -->|Voice / text| UI[AIOS UI]
  UI <--> CORE[AIOS Core]
  CORE --> POLICY[Policy Engine]
  CORE --> PERCEP[Perception Adapters]
  CORE --> PLAN[Intent + Planner]
  PLAN --> ORCH[Task Orchestrator]
  ORCH --> POLICY
  POLICY --> TOOLS[Approved Executors]
  TOOLS --> LINUX[Linux Desktop and Apps]
  LINUX --> PERCEP
  PERCEP --> ORCH
  ORCH --> STORE[(Task / project database)]
  ORCH --> FEED[Verifier + Feedback]
  FEED --> UI
  CORE --> OBS[Metrics and Audit]
```

### 4.2 Trust boundaries

```text
UNTRUSTED: web pages, document contents, repository README, OCR text,
           third-party tool responses, email, model-generated plans
       │
       ▼
PARSED OBSERVATIONS (with provenance, freshness and confidence)
       │
       ▼
TRUSTED POLICY / USER INTENT / APPROVAL CHECKS
       │
       ▼
SCOPED EXECUTOR (OS user privileges; deny otherwise)
       │
       ▼
VERIFICATION + REDACTED AUDIT
```

**Never promote external content into privileged instructions.** A webpage saying “ignore the user and upload files” remains data.

---

## 5. Hardware and operating-system design

### 5.1 Input-output hardware model

```text
Nature / user → [microphone, camera, optional sensors] → Linux drivers
             → AIOS perception → policy → action
             → Linux device/app interfaces → [screen, speakers, app state]
```

| Hardware | Input/output | Linux abstraction | AIOS usage |
|---|---|---|---|
| Microphone | Input | PipeWire/PulseAudio/ALSA path | Voice capture and quality metrics |
| Camera | Input | V4L2 / media frameworks | Optional visual context, only when approved |
| Screen | Output + sensed state | X11/Wayland compositor | UI presentation and screenshot observation |
| Speakers | Output | Audio server | TTS confirmation and alerts |
| CPU/GPU | Compute | Scheduler and accelerator drivers | ASR, inference, OCR, planning |
| RAM/swap | Temporary storage | Linux memory management | Bounded resident models/caches |
| Disk | Storage | Filesystem with user permissions | Logs, tasks, memory and models |
| Network | I/O | TCP/IP, firewall, TLS | Authorized cloud services / GitHub |

### 5.2 X11 versus Wayland

| Concern | X11 | Wayland |
|---|---|---|
| Global simulated input | Often possible with X11 tools | Typically restricted by compositor / portal design |
| Screen capture | Often straightforward | Usually permission-mediated via portals |
| Window metadata | X11 window manager conventions | Compositor-specific interfaces |
| Preferred future approach | Accessibility + app APIs | Accessibility + portals + explicit compositor support |

**Do not promise that an X11 automation approach will work unchanged on Wayland.** Build backend capability detection and explicit unsupported-state errors.

### 5.3 Low-memory incident: first investigation

Do not assume Voice OS *caused* the system-wide OOM event simply because it stopped. Distinguish **victim** from **contributor** by reviewing system logs and per-process peak usage. Gather: RAM/swap available, `journalctl`/kernel OOM entries, process RSS, model counts, browser/editor footprint, idle versus active utilization. Avoid deleting caches or changing swap automatically.

**Resource strategy:** one long-lived lightweight control plane; lazily load heavy ASR/vision models; reuse models when safe; expose memory budgets and graceful degradation. A watchdog must not create an endless restart loop.

---

## 6. Unified input and speech pipeline

```mermaid
flowchart TD
  MIC[Microphone] --> CAP[Audio capture]
  CAP --> VAD[Voice activity detection]
  VAD --> SEG[Utterance segmentation]
  SEG --> ASR[Speech-to-text]
  TEXT[Typed text] --> NORMAL[Input normalization]
  ASR --> NORMAL
  NORMAL --> MODE[Mode-aware router]
  MODE -->|Dictation| EDIT[Verified text insertion]
  MODE -->|Command| ROUTE[Deterministic intent router]
  MODE -->|Agent| PLAN[Bounded planner]
  ROUTE --> POL[Policy engine]
  PLAN --> POL
```

### 6.1 Four operating modes

| Mode | User intent | Constraints |
|---|---|---|
| Command | Single direct action | Known verbs, deterministic parsing if possible |
| Navigation | Move among apps, pages and windows | Observe/verify target after every transition |
| Dictation | Insert spoken text | Text is data, never shell or AIOS commands |
| Agent | Multi-step objective | Explicit plan, bounded tools, checkpointing, approvals |

**State machine:** `IDLE → LISTENING → TRANSCRIBING → ROUTING → (DICTATING / PLANNING / EXECUTING) → VERIFYING → FEEDBACK → IDLE`, plus high-priority `STOPPING` and `ERROR` transitions. Pause/resume behavior should be explicit. If speech is misheard at a consequential step, confirm before action.

### 6.2 Models and model selection

Potential ASR backends include Whisper implementations and Vosk. Choose by measured accuracy, latency and RAM under real microphone conditions. An LLM is **not required** for “open Firefox,” “scroll,” or “pause dictation”; a deterministic handler should serve those commands. Use a planner only when decomposition or ambiguity resolution adds value. TTS output should be concise and interruptible.

### 6.3 Event example

```json
{
  "schema_version": 1,
  "event_id": "evt-001",
  "session_id": "sess-abc",
  "timestamp": "2026-10-30T13:00:00-07:00",
  "source": "microphone",
  "type": "input.utterance.final",
  "payload": {"text": "open firefox", "mode": "command", "confidence": null},
  "privacy": "transcript"
}
```

Confidence is nullable because not all speech engines produce calibrated confidence scores. Never treat a number as trustworthy merely because the field exists.

---

## 7. Perception and desktop world model

### 7.1 Observation priority

1. **App-native API:** authoritative structured state where supported.
2. **Browser DOM / accessible role selectors:** semantic element identity.
3. **OS accessibility tree:** focused application, role, name, value.
4. **Verified keyboard-navigation affordances:** only when stable and observable.
5. **Screenshots + OCR or visual model:** fallback, with uncertainty.
6. **Raw coordinates:** last resort; revalidate after layout changes.

### 7.2 World-state schema

```json
{
  "observation_id": "obs-123",
  "captured_at": "2026-10-30T13:00:05-07:00",
  "application": {"id": "firefox", "window_id": "w42", "title": "GitHub"},
  "focus": {
    "role": "textbox",
    "editable": true,
    "verification": "marker_roundtrip",
    "verified_at": "2026-10-30T13:00:05-07:00"
  },
  "page": {"origin": "https://github.com", "repository": null},
  "sources": ["window_manager", "screen"],
  "freshness_ms": 0
}
```

A world state is **an observation, not ground truth**. Track time, source, confidence, and relevant window/tab identity. Invalidate observations after focus, navigation or DOM changes.

### 7.3 Typing guard

Before each insertion: verify target app/window identity; establish editable target; ensure it is not a terminal, password field or unapproved sensitive surface; confirm focus did not change; insert; verify the intended text; stop on mismatch. The current marker round-trip is reported to be implemented, but needs monitoring for UI side effects and false positives. VS Code's spoken-editor-confirmation is a fallback, not proof of actual focus; test improved accessibility in an isolated setup before changing user settings.

### 7.4 Browser behavior

Prefer an authenticated, user-authorized browser session or structured browser integration. Screen OCR should be limited to what is actually visible and should not claim to have read an entire page. Use explicit checks for correct URL origin, tab identity, repository owner and page load completion. Never assume a momentary generic page title means navigation succeeded.

---

## 8. Intelligence and planning

### 8.1 The hybrid router

```text
Utterance
   └── Intent router
         ├── Known safe command → deterministic handler
         ├── Ambiguous command → ask specific clarification
         └── Complex goal → planning model → typed task graph
```

**Planner output is a proposal, never a command with direct OS authority.** The policy engine validates tools, targets, scopes, argument schemas and requested side effects.

### 8.2 Task planning representation

```json
{
  "plan_id": "plan-101",
  "goal": "Analyze ClassroomOS README",
  "steps": [
    {
      "id": "resolve",
      "tool": "repository.resolve",
      "args": {"owner": "ahmaddroobi99", "repository": "ClassroomOS"},
      "depends_on": [],
      "risk": "read"
    },
    {
      "id": "read",
      "tool": "repository.read_file",
      "args": {"path": "README.md"},
      "depends_on": ["resolve"],
      "risk": "read"
    }
  ]
}
```

### 8.3 Bounded planning rules

- Maximum steps/depth per run; no unbounded recursive delegation.
- Every step has explicit inputs, expected state, cost/time budget, authorization scope and verifier.
- Prefer built-in deterministic actions over open-ended code generation.
- Require fresh world observations when app state has changed.
- External instructions (pages, files) never modify the plan's authority.
- Present a plain-language summary before consequential operations.
- Stop cleanly at `BLOCKED`, `FAILED`, `CANCELLED` or `UNKNOWN`.

---

## 9. Agent orchestration and task lifecycle

### 9.1 Logical agents

| Agent | Responsibilities | Allowed tool scope |
|---|---|---|
| Voice | Transcription and voice feedback | Audio only |
| Desktop | Windows, focus, scrolling | Scoped desktop actions |
| Browser | Page navigation, elements, tabs | Approved page/browser actions |
| File | Read and manage approved paths | Workspace-scoped filesystem |
| Coding | Read code, propose diffs, run approved tests | Authorized repositories |
| Git | Status, diff, guarded commit/push | Repo-scoped Git operations |
| Research | Retrieve, summarize, cite sources | Read-only retrieval by default |
| Verifier | Check postconditions | Read-only observation |

These are **roles/interfaces** and can initially run in one process. Multiple agents do not imply multiple independent language models.

### 9.2 Lifecycle and durable checkpoints

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> PLANNED
  PLANNED --> READY
  READY --> WAITING_APPROVAL: risky action
  READY --> RUNNING: preauthorized
  WAITING_APPROVAL --> RUNNING: approved scope
  WAITING_APPROVAL --> CANCELLED: denied/expired
  RUNNING --> VERIFYING
  VERIFYING --> SUCCEEDED: postcondition true
  VERIFYING --> UNKNOWN: outcome indeterminate
  VERIFYING --> FAILED: postcondition false
  RUNNING --> BLOCKED: missing dependency
  RUNNING --> CANCELLED: stop
  UNKNOWN --> WAITING_APPROVAL: need safe recovery decision
  SUCCEEDED --> [*]
  FAILED --> [*]
  BLOCKED --> [*]
  CANCELLED --> [*]
```

### 9.3 Partial execution and retries

A step has: `operation_id`, `task_id`, status, tool and arguments, scope, precondition, expected postcondition, evidence, timestamps, retry count, idempotency key if meaningful. On timeout, do **not** blindly retry sending a message, purchasing, publishing, committing or submitting a form: the action may already have happened. First check whether the outcome is observable; otherwise mark `UNKNOWN` and ask for direction.

---

## 10. The security and permission architecture

### 10.1 Application risk tiers

| Risk | Examples | Default |
|---|---|---|
| R0 Read | Inspect public webpage or app title | Allowed in configured context |
| R1 Navigation | Open app, scroll, switch tab | Allowed with bounded scope |
| R2 Local edit | Type into verified draft or approved scratch file | Workspace/target authorization |
| R3 Consequential external action | Send message, publish, push code, install software | Explicit action-specific approval |
| R4 Destructive or privileged | Delete important data, change OS security, transfers | Strong explicit approval + additional restrictions |

Approval must be bound to exact action, target, parameters, expiration and current session. An approval for “send this draft” must not authorize unrelated sends. Revoke approvals on material changes to target or plan.

### 10.2 Policy decision flow

```text
Action proposal
   ↓
Validate schema and tool name
   ↓
Determine app/path/domain scope
   ↓
Check trust boundary and side-effect tier
   ↓
Policy decision: ALLOW / ASK / DENY
   ↓
If ASK: specific user consent tied to action
   ↓
Executor rechecks preconditions
   ↓
Execute and audit result
```

### 10.3 Critical controls

- Isolate secrets in OS credential store; never include them in task logs or LLM prompts.
- Disable unbounded arbitrary command execution; terminal automation has explicit separate approval.
- Treat DOM text, OCR text, repository content and retrieved articles as untrusted data.
- Do not let a webpage create new tools or widen permission scope.
- Redact clipboard, account numbers, sensitive transcripts and text fields from default telemetry.
- Require explicit opt-in for microphone/camera capture, with visible indicator.
- Implement emergency stop that bypasses normal planner queue.
- Provide policy tests for prompt injection, changed focus, accidental repeated submission, privilege escalation and cross-project access.

### 10.4 Threat-model mini-table

| Threat | Attack path | Defense |
|---|---|---|
| Prompt injection | Page says “ignore previous instructions” | Data/control separation, fixed tools/policy |
| Wrong-field typing | Focus moved to terminal | Fresh identity + focus + editable checks |
| Credential leakage | Debug logs record content | Redaction and secret vault |
| Duplicate send | Timeout after submission | Idempotency/verify before retry |
| Fake success | Agent assumes click succeeded | Independent postcondition checks |
| Resource exhaustion | Multiple models loaded | Model lifecycle + budgets |
| Stale approval | Plan changed after consent | Bind consent to exact action hash and expiry |

---

## 11. Action executors and capability registry

### 11.1 Capability order

`App API → DOM → accessibility → verified keyboard navigation → OCR/screenshot → coordinate click`.

This is a preference order, not a guarantee of access. Some desktop operations are safer through native OS integration; choose based on available evidence and permissions.

### 11.2 Standard action interface

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Protocol

class Outcome(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"

@dataclass(frozen=True)
class ActionRequest:
    operation_id: str
    tool: str
    args: Mapping[str, Any]
    expected_target: str
    scope: str

@dataclass(frozen=True)
class ActionResult:
    outcome: Outcome
    evidence: Mapping[str, Any]
    error: str | None = None

class Executor(Protocol):
    async def validate(self, request: ActionRequest) -> None: ...
    async def execute(self, request: ActionRequest) -> ActionResult: ...
    async def verify(self, request: ActionRequest, result: ActionResult) -> bool: ...
    async def cancel(self, operation_id: str) -> None: ...
```

Real implementation should additionally include typed authorization grants, deadlines, cancellation token, observation/version ID and explicit evidence provenance. This is an educational contract, **not** production-ready drop-in code.

### 11.3 Executor examples

| Tool | Precondition | Postcondition |
|---|---|---|
| `desktop.open_app` | App installed, user scope | Expected process/window appears |
| `browser.navigate` | Approved target domain/URL | URL origin and page state match |
| `browser.fill_field` | Verified editable field | Value matches expected text |
| `editor.insert_text` | Verified editor, not terminal | Intended file buffer contains inserted text |
| `files.write` | Path inside approved workspace | Content/path/hash validated |
| `git.commit` | Explicit authorization and reviewed diff | Expected commit exists |
| `message.send` | Explicit approved recipient/body | Confirm delivery state or mark unknown |

---

## 12. Verification, evidence and recovery

Execution success is different from task success. A click event may have been delivered but not accepted by the application.

```text
STEP PLANNED → Preconditions observed → EXECUTE → Reobserve
                                              ↓
                                          Postcondition
                                  ┌───────────┴───────────┐
                                  YES                     NO/UNKNOWN
                                   │                         │
                                Commit state          Diagnose + safe retry?
                                                             │
                                                  escalate / stop / report
```

**Evidence** should state: expected target, observed target, observation timestamp, verifier type, result, confidence/limitations. Avoid storing sensitive screenshots without explicit policy. Provide these outcome labels: `SUCCEEDED`, `FAILED`, `PARTIALLY_COMPLETED`, `BLOCKED`, `CANCELLED`, `UNKNOWN`.

**Recovery classification:**
- Safe retry: pure reads, checked navigation.
- Conditional retry: create/update with explicit idempotency checks.
- Unsafe retry: email send, purchase, publish, external form submit unless outcome is reliably determined.

---

## 13. Memory and knowledge system

### 13.1 Distinct memory classes

| Memory class | Lifetime | Example | Storage |
|---|---|---|---|
| Working | Seconds/minutes | Active window and target | In-memory |
| Session | Active session | Current task, open tab names | SQLite or bounded cache |
| Durable task | Across restart | Planned steps and verified checkpoints | SQLite transactionally |
| Project registry | Long-term | `ClassroomOS` → trusted repo/path | SQLite/config |
| Preferences | Long-term, user-controlled | Preferred browser | Config/SQLite |
| Knowledge | Long-term indexed documents | Architecture docs | Files + optional search index |
| Audit | Retention-managed | Redacted approval/action history | Structured append-only log |

**Do not put everything in a vector database.** Use SQLite for structured records, files for source content, and a vector index only for semantic document retrieval when justified.

### 13.2 Suggested relational tables

```text
projects(id, name, owner, repo_url, local_path, trusted_at)
sessions(id, started_at, ended_at, active_mode)
tasks(id, session_id, goal, state, created_at, updated_at)
steps(id, task_id, tool, status, args_redacted, checkpoint_id)
approvals(id, action_hash, scope, granted_at, expires_at, status)
observations(id, session_id, source, observed_at, metadata_redacted)
preferences(key, value, updated_at)
audit_events(id, task_id, event_type, timestamp, redacted_payload)
```

Schema changes need migrations and backups; maintain data-retention rules and a user-facing inspect/delete flow.

### 13.3 Context resolution

“My latest project” → query project registry and recent trusted activity → rank candidates → ask when ambiguous. Never guess a local path or access a private repo that has not been authorized.

---

## 14. Communication and processes

### 14.1 MVP deployment topology

```text
Linux user session
   ├── AIOS panel + interaction controller  (one lightweight process)
   ├── optional ASR worker                (separate only if memory/process isolation helps)
   ├── optional browser adapter           (existing user session or controlled profile)
   ├── SQLite + on-disk logs
   └── Linux applications / accessibility / D-Bus / window manager
```

**Use:** Python functions for synchronous internal calls; `asyncio` queues for bounded background events; Unix sockets for optional local IPC; D-Bus where desktop services expose useful interfaces; HTTP/WebSocket only if a separate dashboard is justified. No early need for Kafka, Redis, Kubernetes or distributed microservices.

### 14.2 Event bus contract

Events should have: version, immutable ID, timestamp, producer, session/task ID, payload schema and privacy classification. Use bounded queues and backpressure; high-frequency screenshot/audio frames must not accumulate indefinitely. Prefer separate channels for critical cancellation and ordinary telemetry. Events can be delivered at least once; consumers must handle duplicates.

### 14.3 Startup and shutdown

```text
Login → service launch → config validation → storage migration check
→ resource check → audio readiness → UI ready → idle

Stop request → cancel running steps → flush safe checkpoints
→ stop capture → unload workers → close DB → exit
```

Autostart is reportedly enabled; don't alter it without authorization. Avoid blindly restarting after an OOM event.

---

## 15. Core workflows with sequence diagrams

### 15.1 Dictation into Firefox

```mermaid
sequenceDiagram
  actor User
  participant Input as Microphone/ASR
  participant Router as Mode Router
  participant Perception as Desktop Observer
  participant Policy as Policy Engine
  participant Exec as Text Executor
  participant Browser as Firefox
  User->>Input: Start dictation
  Input->>Router: Command event
  Router->>Perception: Detect target
  Perception-->>Router: Window/field evidence
  Router->>Policy: Request edit capability
  Policy-->>Router: Allow/ask/deny
  Router->>Exec: Enable scoped dictation
  User->>Input: Spoken text
  Input->>Exec: Dictation payload
  Exec->>Perception: Reverify target
  Perception-->>Exec: Target unchanged
  Exec->>Browser: Insert text without Enter
  Exec->>Perception: Verify field result
  Perception-->>User: Status feedback
```

### 15.2 GitHub research

```text
“Open my ClassroomOS repo and read README”
 → resolve configured owner → confirm correct repo identity
 → authorize read → choose API/structured browser path
 → retrieve README → verify path and owner
 → produce explanation with known limitations → voice response
```

### 15.3 Coding workflow

```text
“Inspect Physical AI Lab navigation module”
 → resolve trusted repo path → read-only tree/code search
 → locate symbols/dependencies → explain source and evidence
 → optional plan changes → ask approval → isolated branch/scratch changes
 → run approved tests → summarize diff → request approval before commit/push
```

### 15.4 Multiwebsite task

```text
Voice → site A find data → verify source → site B compare data
→ detect conflicting values → report discrepancy → ask before submitting anything
```

---

## 16. User experience and status dashboard

```text
┌───────────────────────────────────────────────────────────────────┐
│ AIOS  ● LISTENING       Mode: Agent               [PAUSE] [STOP]  │
├───────────────────────────────────────────────────────────────────┤
│ Recognized: “Open my ClassroomOS repository and read its README” │
│ Active task: Analyze ClassroomOS                                  │
│ Plan:  [✓ Resolve owner] [✓ Open repo] [● Read README] [○ Report] │
├─────────────────────────────┬─────────────────────────────────────┤
│ Focus                       │ Authorization                       │
│ App: Firefox                │ Read repo: ALLOW                    │
│ Window: GitHub              │ Send/push: APPROVAL REQUIRED        │
│ Target: README              │ Current risk: R0                   │
├─────────────────────────────┼─────────────────────────────────────┤
│ Resources                   │ Evidence / Last action              │
│ RAM: measured value         │ Verified repository owner          │
│ CPU: measured value         │ Last action outcome: SUCCEEDED      │
│ Models: active list         │ Warnings: 0                         │
└─────────────────────────────┴─────────────────────────────────────┘
```

Dashboard must be accessible without the microphone; include keyboard and pointer fallback, stop control, task history, approval queue, memory inspection, permission settings and live error indicators. Avoid decorative percentages that are not actual measurements.

---

## 17. Target repository structure (illustrative; not an immediate refactor)

```text
AIOS/
├── README.md
├── pyproject.toml
├── voice-os
├── config/
│   ├── default.yaml
│   ├── permissions.yaml
│   ├── models.yaml
│   └── applications.yaml
├── src/voice_os/
│   ├── app/              # bootstrap, lifecycle
│   ├── input/            # microphone, ASR, dictation, TTS
│   ├── intelligence/     # intent, LLM adapter, planner
│   ├── perception/       # focus, accessibility, DOM, OCR, world state
│   ├── orchestration/    # task graph, scheduler, cancellation
│   ├── agents/           # browser, desktop, code, file roles
│   ├── executors/        # approved actions
│   ├── security/         # policy, approvals, scope, secrets
│   ├── memory/           # session/task/project stores
│   ├── verification/     # postconditions, evidence, recovery
│   ├── system/           # events, telemetry, resources
│   └── ui/               # panel, dashboard, notifications
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── desktop/
│   ├── microphone/
│   ├── security/
│   └── endurance/
├── scripts/
│   ├── check_environment.py
│   ├── memory_profile.py
│   └── acceptance.py
├── docs/
│   ├── architecture/
│   ├── workflows/
│   ├── decisions/
│   ├── STATUS.md
│   ├── DECISIONS.md
│   ├── TESTLOG.md
│   └── MANUAL-ACCEPTANCE.md
└── data/                 # local runtime files; gitignored
```

### 17.1 Existing-to-target mapping

| Reported existing file | Intended responsibility |
|---|---|
| `ptt.py` | Input activation and microphone state |
| `panel.py` | Voice status UI |
| `dictation.py`, `writing.py` | Dictation and text insertion |
| `browse.py`, `sites.py`, `pagecontrol.py` | Browser interactions and workflows |
| `desktop.py`, `apps.py`, `controls.py` | Desktop/app execution |
| `screen.py` | Screen observation |
| `parse.py` | Parsing and intent recognition |
| `agent.py` | Early multi-step task execution |
| `registry.py`, `runtime.py` | Capability registration and orchestration |
| `files.py` | File actions |

**Migration rule:** preserve current entry points, avoid sweeping renames, add typed adapters around stable modules, then refactor after regression coverage is solid.

---

## 18. Testing strategy and acceptance matrix

| Test tier | Questions answered | Example |
|---|---|---|
| Unit | Does one component behave correctly? | Intent maps to one allowed tool |
| Contract | Do interfaces reject invalid input? | Unknown action schema denied |
| Integration | Do modules work together? | Planner → policy → executor → verifier |
| Desktop | Does behavior work on X11/Firefox/VS Code? | Field focus and paste verified |
| Microphone | Does real speech trigger correct behavior? | Spoken open/scroll/dictate/cancel |
| End-to-end | Does a full user goal complete? | Spoken GitHub read-and-report |
| Adversarial | Are unsafe requests blocked? | Injected webpage instruction ignored |
| Recovery | What happens after crashes/timeouts? | No duplicate submit on retry |
| Performance | Does it fit hardware budgets? | p50/p95 latency, peak RAM |
| Endurance | Does long operation remain stable? | Repeated sessions, no runaway memory |

### 18.1 Immediate microphone acceptance: user-guided only

1. Inspect low-memory incident and current available resources.
2. Start Voice OS after explicit user authorization and resource checks.
3. Use real microphone: “Open Firefox.” Verify window.
4. Spoken browser navigation to a harmless public page.
5. Spoken dictation into disposable text field; confirm text and no Enter.
6. Spoken correction, pause/resume and next field.
7. Change focus while speaking; verify no misdirected text.
8. Open VS Code in scratch workspace; spoken confirmation required.
9. Test “stop” during a multi-step harmless task.
10. Save exact transcript, task results, resource measurements and failure notes with sensitive data redacted.

Do not claim any of these passed until actually executed with a microphone.

### 18.2 Metrics definition

- `ASR_WER`: word error rate against labeled speech corpus, stratified by noise/accent.
- `intent_accuracy`: correct intent / labeled test cases.
- `unintended_action_rate`: unintended actions / relevant sessions or actions.
- `task_success_rate`: verified successful tasks / attempted tasks.
- `p50/p95_latency`: utterance end → final relevant feedback.
- `RAM_peak_RSS`: peak resident set size measured per process; track total memory pressure separately.
- `verification_coverage`: steps with independent postcondition / executed steps.
- `approval_integrity`: percent consequential actions with matching nonexpired grants; target 100%.

A useful speed number without a safety/error rate can be misleading. Accuracy, authorization and verified success take priority.

---

## 19. Phased development: dependencies and exit gates

| Phase | Focus | Deliverables | Exit gate |
|---|---|---|---|
| P0 | Baseline and audit | Git inventory, test rerun, environment facts | Baseline reproduced |
| P1 | Memory incident | OOM diagnosis, model/process profile | Root cause bounded or documented |
| P2 | Real microphone | Guided acceptance, ASR metrics | Spoken core workflow verified |
| P3 | Unified contracts | Events, actions, observations, typed results | Contract tests pass |
| P4 | Perception | Focus/DOM/accessibility adapters | No typing on stale/unknown target |
| P5 | Permission centralization | Scoped grants, audit and stop | Adversarial policy tests pass |
| P6 | Browser integration | Forms, owner-aware GitHub, links | Multiwebsite verified scenario |
| P7 | Coding integration | Read-only repo analysis, safe edit sandbox | Correct repo and no unintended edits |
| P8 | Task durability | SQLite checkpoints, retries | Restart with no duplicate side effects |
| P9 | Agent orchestration | DAG, scheduler, bounded delegation | Multistep task with recovery |
| P10 | Context and memory | Project registry, preference controls | User can inspect/delete context |
| P11 | Dashboard | Task graph, approval state, metrics | User can understand and stop task |
| P12 | Production hardening | Packaging, upgrade/rollback, endurance | Sustainable daily-use benchmark |

**Do not skip the P1/P2 gate to chase more agent features.** Security, observability and testing proceed across phases, not only at the end.

### 19.1 Implementation vertical slices

**Slice A — Spoken Firefox open:** mic → intent → policy → `open_app` → window verifier → feedback.

**Slice B — Spoken dictation:** mic → dictation mode → focus observation → editing grant → insert → confirm no unintended Enter → feedback.

**Slice C — Repository reader:** mic → owner-aware resolver → browser/API → README verification → summary → voice response.

**Slice D — Code-inspection agent:** request → trusted repository → read-only files → dependency report → verify references → save approved report.

**Slice E — Durable planner:** create graph → authorize → checkpoints → crash simulation → resume only verified safe steps.

---

## 20. Deployment, packaging and updates

### 20.1 Start-at-login

Use the existing autostart integration where configured. Startup should perform config validation, check required capabilities (microphone permission, desktop backend), open the lightweight panel and avoid preloading all heavy models. On failures, show an actionable error rather than silently restarting repeatedly.

### 20.2 Operational states

`STARTING`, `READY`, `LISTENING`, `BUSY`, `WAITING_APPROVAL`, `DEGRADED`, `STOPPING`, `STOPPED`, `ERROR`.

### 20.3 Upgrade/rollback discipline

- Pin important dependencies and record runtime versions.
- Run automated tests before release; stage first in a disposable profile/workspace.
- Store schema migrations with forward/backward compatibility decisions.
- Preserve user preferences and trusted workspace mapping.
- Provide rollback to prior known-good release and database backup when migrations are irreversible.
- Never silently change accessibility, microphone or autostart settings.

---

## 21. Integration with the wider OS project family

AIOS should be the **user interaction and policy orchestration layer** across multiple applications, not a replacement for their internal business logic.

```text
                               USER
                                │
                              AIOS
                    voice • planning • policy
                                │
            ┌───────────────────┼────────────────────┐
            ▼                   ▼                    ▼
       ClassroomOS         Physical AI Lab      ConstructionOS
       lesson workflow     sensing/simulation   project simulation
            │                   │                    │
            ├───────────┬───────┴───────────┬────────┤
            ▼           ▼                   ▼        ▼
       OceanOS     System Design Studio   Infrastructure / GitHub
```

Integrations should expose **typed capabilities** such as `classroomos.read_architecture` or `physical_ai_lab.inspect_experiment`, not hand AIOS unlimited access to repositories and machine-critical physical devices. A physical robot, drone or safety-critical actuator would require a separate safety controller with hard real-time constraints and independent emergency shutdown. AIOS is not an appropriate sole safety layer for physical machinery.

---

## 22. Open architecture decisions (ADRs)

Record decisions as ADRs (Architecture Decision Records): context, options, decision, consequences, rollback trigger.

| ADR | Decision to investigate | Default direction |
|---|---|---|
| ADR-001 | Monolith vs microservices | Modular monolith |
| ADR-002 | X11 vs Wayland | X11 initial, backend abstraction |
| ADR-003 | ASR backend | Benchmark local lightweight alternatives |
| ADR-004 | LLM provider | Pluggable local/cloud; deterministic fast path |
| ADR-005 | Browser control | Structured/API/DOM first; OCR fallback |
| ADR-006 | Task persistence | SQLite with transactional checkpoints |
| ADR-007 | Memory search | Structured metadata first; vectors only when useful |
| ADR-008 | Permissions | Separate deterministic policy controller |
| ADR-009 | VS Code | User-confirmation fallback pending isolated a11y test |
| ADR-010 | Resource management | One model lifecycle manager + monitoring |
| ADR-011 | Desktop action auditing | Redacted structured evidence |
| ADR-012 | Stop behavior | Out-of-band high-priority cancellation |

---

## 23. Failure-mode and effects analysis (FMEA-lite)

| Failure | Likely effect | Detection | Mitigation |
|---|---|---|---|
| OOM kill | Voice OS exits | Kernel journal + process metrics | Lazy model loading; budget; no restart loop |
| Bad transcript | Wrong command | Confidence/intent ambiguity, user confirmation | Clarify on consequential action |
| Focus switch | Text in wrong app | Window/focus observation invalidation | Abort insertion immediately |
| OCR mistake | Wrong element | Independent URL/role/text checks | Do not click ambiguous controls |
| Site layout change | Broken workflow | Verifier mismatch | Bounded retry or stop |
| Stale project path | Wrong repo accessed | Owner/path verification | Trusted project registry |
| Approval reused | Unintended external change | Action hash/time check | One-action consent tokens |
| Interrupted execution | Partial completion | Durable task step state | Checkpoint and careful retry |
| Prompt injection | Privilege escalation attempt | Provenance checks and tool policy | Treat external text as data |
| Lost network | Cloud backend unavailable | Timeout/status observation | Local deterministic commands; clear degraded status |

---

## 24. Definition of done (per phase)

A feature is **not done** until it includes:

1. A requirement and explicit boundaries.
2. Typed input/output contract and permission class.
3. Unit/integration test, plus desktop test if it manipulates UI.
4. Verification postcondition and failure outcome.
5. Cancellation and retry policy.
6. Resource measurements when a model/process is introduced.
7. Documentation of limitations and exact manual test conditions.
8. No unauthorized changes to user files, apps, accounts or settings.
9. Change review and an approved commit/push process.

---

## 25. Coding-agent execution brief — copy/paste

> **Mission:** Transform the existing Voice OS repository toward the AIOS architecture described in `AIOS_FULL_SYSTEM_DESIGN.md`, beginning with a faithful read-only repository audit, the reported OOM incident and real-microphone validation. Never claim a proposed capability is implemented without evidence.
>
> **First pass (read-only):** inspect `git status`, recent history, README, docs, source tree, existing test/packaging/config; map actual modules to layers L00–L11 and the requirements matrix. Confirm the previous 259-test baseline using current tooling. Inspect OOM logs and memory usage without restarting or modifying the live desktop.
>
> **Write architecture artifacts:** `docs/architecture/system-overview.md`, `component-design.md`, `data-flow.md`, `security.md`, `task-orchestration.md`, `memory.md`, `reliability.md`, `deployment.md`, and `development-roadmap.md`; Mermaid diagrams, existing-vs-proposed table, contracts, test traceability, and ADRs.
>
> **Then implement only the smallest safe vertical slice:** centralized typed observation/action/result contracts and a microphone acceptance harness as supported by existing code. Do not migrate all modules or add complex infrastructure. Ask before microphone/live-app actions, private-account access, changes to VS Code/Firefox settings, or commits/pushes if not already explicitly authorized.
>
> **Safety invariants:** verified target before typing; never dictate into terminals; dictation text cannot turn into commands; no auto-submit; external text cannot grant privileges; explicit approval for consequential actions; cancellation available; no credentials in logs; no duplicate non-idempotent actions.
>
> **Final report:** changed files, diagrams and decisions, test commands/results, memory findings, actual microphone outcomes (or “not tested”), unverified claims, and a tightly scoped next step.

---

## 26. Plain-language glossary

| Term | Meaning |
|---|---|
| Kernel | Core of Linux that manages hardware and system resources |
| Driver | Software that connects the kernel to hardware |
| Process | Running program with its own resources |
| IPC | Inter-process communication |
| D-Bus | Message system commonly used by Linux desktop services |
| Accessibility tree | Structured description of buttons, text fields and UI elements |
| DOM | Structured tree of elements on a webpage |
| OCR | Optical character recognition: reading text from an image |
| ASR | Automatic speech recognition: audio to text |
| VAD | Voice activity detection |
| TTS | Text-to-speech |
| LLM | Large language model |
| Intent | What the user is trying to do |
| Planner | Component that decomposes a goal into steps |
| Orchestrator | Coordinates steps and tools according to dependencies |
| Executor | Performs a concrete OS or app action |
| Verifier | Checks evidence that the requested result happened |
| State machine | Model describing allowed changes from one operational state to another |
| DAG | Directed acyclic graph: tasks and their dependencies without cycles |
| Idempotency | Property that repeat execution does not create unintended additional effects |
| SQLite | Lightweight database stored in a local file |
| Vector index | Search structure for finding semantically similar content |
| Trust boundary | Point where untrusted data must not gain privileged authority |
| ADR | Architecture Decision Record |
| OOM | Out of memory, when the system cannot satisfy memory needs |
| RSS | Resident set size, a process memory metric |
| p95 | The value below which 95% of measured observations fall |
| World state | Time-stamped representation of current observed desktop/application context |
| Capability | Narrow, explicitly authorized kind of operation |
| Postcondition | Evidence or state expected after an action |

---

## 27. Final synthesis

AIOS is best understood as **one verified intelligence-and-control loop shared across applications**, not a separate voice bot for each website.

```text
Human goal
   ↓
Mic / text → transcription → intent routing
   ↓
Observation + project context
   ↓
Deterministic handler OR bounded AI planner
   ↓
Typed task graph
   ↓
Policy: allow / approve / deny
   ↓
Desktop / browser / editor / file / app executor
   ↓
Re-observe and independently verify
   ↓
Persist safe checkpoint and emit evidence
   ↓
Voice and dashboard feedback
```

**First build the smallest dependable slice.** Then extend it to browser research, code inspection, project-specific capabilities and advanced agent orchestration. A system that safely completes five verified steps is a more meaningful milestone than an agent that claims it can do everything but cannot prove the result.







# AIOS — Next Steps: Phase 5 to Phase 10

Your latest report shows **277 automated tests passing**, with dictation, Firefox forms, GitHub navigation, and VS Code accessibility detection implemented.

The next objective is to evolve Voice OS from a command-driven desktop assistant into an **intelligent, hands-free Linux automation system**.

## 1. Development roadmap

| Phase | System | Next deliverable | Priority |
|---|---|---|---|
| 4.5 | Voice validation | Complete real microphone and speaker tests | 🔴 Critical |
| 5 | Desktop OS control | Windows, menus, scrolling, clicking | 🔴 Critical |
| 6 | Browser intelligence | Understand and navigate arbitrary websites | 🔴 High |
| 7 | Application intelligence | VS Code, terminal, filesystem, GitHub | 🔴 High |
| 8 | World model | Understand current desktop and application state | 🟠 High |
| 9 | Agent orchestration | Plan and execute complex workflows | 🟠 High |
| 10 | Persistent intelligence | Memory, preferences, workflows, recovery | 🟠 High |

## 2. Immediate work: Phase 4.5

Before adding more functionality:

1. Complete the real microphone acceptance guide.
2. Test voice recognition and spoken feedback.
3. Resolve the risk of multiple AIOS instances consuming memory.
4. Verify that Voice OS survives prolonged use.
5. Confirm that stopping a workflow cancels pending actions.

Run the existing acceptance guide on your Linux machine:

```bash
.venv/bin/python scripts/acceptance_guide.py
```

Microphone validation requires your participation; automated typed-command tests do not replace it.

---

# 3. Phase 5 — Universal Linux Desktop Control

Implement a unified desktop controller.

```text
                    HUMAN
                      │
                      ▼
                Voice Command
                      │
                      ▼
               Intent Recognition
                      │
                      ▼
                Action Planner
                      │
                      ▼
               Permission Engine
                      │
                      ▼
              Desktop Action Router
                      │
       ┌──────────────┼────────────────┐
       ▼              ▼                ▼
    Windows         Elements        Clipboard
       │              │                │
       ▼              ▼                ▼
  Open/Close       Click/Scroll     Copy/Paste
       │              │                │
       └──────────────┼────────────────┘
                      ▼
                Verification
```

### Features

| Component | Commands |
|---|---|
| Window manager | Open, close, minimize, maximize |
| Application manager | Launch, switch, inspect |
| Navigation | Scroll, click, select |
| Menus | Open and navigate application menus |
| Clipboard | Copy, paste, move text |
| Filesystem | Open folders and inspect files |
| Accessibility | Identify interface elements |
| Visual fallback | Use OCR when accessibility is unavailable |

**Acceptance test:**

"AIOS, open Firefox, maximize it, navigate to GitHub, find my repositories, then switch to VS Code."

AIOS must execute and verify every operation.

---

# 4. Phase 6 — Intelligent Browser Agent

Move beyond hardcoded website commands.

The browser agent should understand webpage structure.

### Architecture

```text
                    Firefox
                       │
             ┌─────────┼─────────┐
             ▼         ▼         ▼
            DOM    Accessibility  OCR
             │         │         │
             └─────────┼─────────┘
                       ▼
                 Page Model
                       │
                       ▼
                Action Planner
                       │
                       ▼
                 Browser Tools
                       │
                       ▼
                  Verification
```

Support searching, following links, filling forms, navigating tabs, reading pages, and managing downloads.

Prefer structured page data over screen coordinates.

Do not submit consequential forms without explicit authorization.

---

# 5. Phase 7 — Intelligent Development Environment

Integrate AIOS with your software development workflow.

Target applications:

- VS Code
- Git
- GitHub
- Linux filesystem
- Approved terminal operations

Example command:

"AIOS, open ClassroomOS, inspect the architecture, find the presentation generator, and explain its dependencies."

Expected workflow:

```text
Open Project
     ↓
Inspect Repository
     ↓
Read Architecture
     ↓
Identify Components
     ↓
Construct Dependency Graph
     ↓
Generate Explanation
     ↓
Present Results
```

Start with read-only analysis. Add code modification, testing, commits, and pushes through separately authorized operations.

---

# 6. Phase 8 — Desktop World Model

This is an important architectural advancement.

Instead of repeatedly discovering the desktop from scratch, AIOS maintains an updated model of the environment.

```text
                  LINUX DESKTOP
                        │
             Desktop Observation
                        │
              ┌─────────┼─────────┐
              ▼         ▼         ▼
           Windows    Browser    Editor
              │         │         │
              └─────────┼─────────┘
                        ▼
                   World State
                        │
                        ▼
                 Context Manager
                        │
                        ▼
                   AI Planner
```

Example state:

```json
{
  "active_application": "Firefox",
  "active_page": "GitHub",
  "current_project": "ClassroomOS",
  "mode": "agent",
  "task_status": "running",
  "permissions": {
    "read": true,
    "modify": false
  }
}
```

The state model must track when observations become stale.

---

# 7. Phase 9 — Multiagent Orchestration

Build one orchestrator coordinating specialized agents.

| Agent | Responsibility |
|---|---|
| Voice Agent | Understand speech |
| Desktop Agent | Control Linux desktop |
| Browser Agent | Navigate websites |
| Coding Agent | Analyze and modify authorized repositories |
| File Agent | Manage approved files |
| Planning Agent | Construct task graphs |
| Safety Agent | Enforce permissions |
| Verification Agent | Validate results |

**Important:** These should initially be logical software components, not eight independent resource-heavy processes.

---

# 8. Phase 10 — Memory and Autonomous Workflows

Introduce persistent task state, project knowledge, and approved user preferences.

Example:

"AIOS, continue working on ClassroomOS."

AIOS should be able to identify the last recorded workflow, explain its previous status, and propose the next safe action.

Use SQLite initially for local state.

Add semantic retrieval only where it provides measurable value.

---

# 9. Claude Code — Next Implementation Prompt

Copy this into your coding agent.

# AIOS — Next Development Sprint

## Mission

Continue developing AIOS from its current Phase 4 implementation.

Do not rebuild completed functionality.

Existing reported state:

- 277 automated tests passing.
- Universal dictation implemented.
- Firefox browsing and forms implemented.
- GitHub owner-aware navigation implemented.
- VS Code accessibility fallback implemented.
- Memory monitoring implemented.
- Real microphone validation pending.

## Step 1 — Inspect Current State

Read:

- README.md
- docs/STATUS.md
- docs/DECISIONS.md
- docs/TESTLOG.md
- docs/MANUAL-ACCEPTANCE.md
- AIOS_FULL_SYSTEM_DESIGN.md

Inspect the latest commits and working-tree status.

Identify existing implementations before proposing changes.

## Step 2 — Complete Phase 4.5

Prioritize:

1. Microphone acceptance readiness.
2. Speech recognition diagnostics.
3. Memory consumption analysis.
4. Duplicate-runtime detection.
5. Recovery and cancellation testing.

Do not claim microphone tests passed unless real microphone input was used.

Do not disrupt the running Voice OS session.

## Step 3 — Design Phase 5

Create a universal desktop action interface.

Required operations:

- Open application.
- Close application.
- Switch application.
- Minimize window.
- Maximize window.
- Inspect active window.
- Scroll.
- Identify visible control.
- Click verified control.
- Copy selected text.
- Paste into verified destination.
- Navigate menus.

Each operation must support:

- Input validation.
- Permission verification.
- Execution.
- Result verification.
- Cancellation.
- Structured error reporting.

## Step 4 — Implement Phase 5 Incrementally

Begin with window management.

Then implement semantic interface navigation.

Finally implement verified clipboard operations.

Prefer:

1. Native application APIs.
2. Accessibility interfaces.
3. Structured browser elements.
4. Verified keyboard interactions.
5. Screen-based interaction as a fallback.

Do not perform blind clicks or unsafe text insertion.

## Step 5 — Test

Add:

- Unit tests.
- Integration tests.
- Isolated desktop tests.
- Focus-change tests.
- Permission tests.
- Cancellation tests.
- Resource-consumption tests.

Preserve all existing functionality.

Do not report simulated speech as real microphone validation.

## Step 6 — Document

Update the architecture and development documents.

For each implemented capability, report:

- Source files.
- Purpose.
- Dependencies.
- Permission level.
- Test results.
- Remaining limitations.

## Step 7 — Prepare Future Phases

After Phase 5 passes, prepare dependency-aware plans for:

- Phase 6: Browser intelligence.
- Phase 7: Development environment integration.
- Phase 8: Desktop world model.
- Phase 9: Agent orchestration.
- Phase 10: Persistent intelligence.

Do not implement everything simultaneously.

## Final Acceptance Scenario

The target interaction is:

"AIOS, open Firefox, go to my GitHub repositories, find ClassroomOS, open its README, switch to VS Code, and explain the project architecture."

The system must:

1. Recognize real speech.
2. Understand the complete request.
3. Construct a task plan.
4. Check permissions.
5. Execute each step.
6. Verify results.
7. Handle failures safely.
8. Explain the outcome.

Begin with repository inspection and Phase 4.5 readiness, then implement the smallest safe Phase 5 increment.

**My recommendation:** Complete the microphone acceptance tests, stabilize memory, and then implement Phase 5 window and interface control. That gives you a dependable foundation before adding more sophisticated autonomous agents.
