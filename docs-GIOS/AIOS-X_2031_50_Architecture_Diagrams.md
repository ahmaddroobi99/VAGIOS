# AIOS-X 2031 — 50 System Architecture Diagrams

> **Purpose:** Proposed five-year, model-independent voice-to-action autonomous OS architecture. **Not a verified inventory** of the current AIOS repository. Existing capabilities and test statuses must be checked against live code before implementation.

## Reading guide

- **Mermaid** diagrams render in GitHub-flavored Markdown and many Markdown editors. Plain-text **ASCII** diagrams remain usable in terminals.
- Every diagram includes its architectural purpose, recommended build artifact, and an acceptance test.
- **Hard invariants:** independent authorization; no self-escalating agent permissions; external side-effect reconciliation before retry; independent outcome verification; no unapproved merge/push/deployment; manual microphone acceptance stays pending until actually tested.
- **Architecture shape:** local-first modular monolith with typed contracts; remote and robotics adapters are optional extensions.

## Index

### I. Foundation and boundaries
- [01. System-of-systems hierarchy](#diagram-01)
- [02. Twelve-plane architecture](#diagram-02)
- [03. Control plane versus data plane](#diagram-03)
- [04. Runtime domain boundaries](#diagram-04)
- [05. Five-year capability hierarchy](#diagram-05)

### II. Input, goals and planning
- [06. End-to-end voice-to-action](#diagram-06)
- [07. Human-interaction component tree](#diagram-07)
- [08. Voice command sequence](#diagram-08)
- [09. Interruption and barge-in](#diagram-09)
- [10. Typed goal hierarchy](#diagram-10)
- [11. Goal decomposition tree](#diagram-11)
- [12. Planning and replanning sequence](#diagram-12)
- [13. Task dependency graph](#diagram-13)

### III. Models, agents and governance
- [14. Cognitive model gateway](#diagram-14)
- [15. Model selection decision sequence](#diagram-15)
- [16. Agent organization hierarchy](#diagram-16)
- [17. Agent capability registry](#diagram-17)
- [18. Agent delegation sequence](#diagram-18)
- [19. Security trust boundaries](#diagram-19)
- [20. Authorization decision tree](#diagram-20)
- [21. Approval handshake sequence](#diagram-21)
- [22. Cloud consent data flow](#diagram-22)

### IV. Execution and application adapters
- [23. Durable execution kernel](#diagram-23)
- [24. Job lifecycle state machine](#diagram-24)
- [25. Execution step sequence](#diagram-25)
- [26. Crash recovery sequence](#diagram-26)
- [27. Cancellation and cleanup ownership](#diagram-27)
- [28. External side-effect transaction saga](#diagram-28)
- [29. Filesystem reversible change sequence](#diagram-29)
- [30. Coding pipeline execution](#diagram-30)
- [31. Firefox Bridge layered architecture](#diagram-31)
- [32. Browser navigation proof sequence](#diagram-32)
- [33. Browser add-on install sequence](#diagram-33)

### V. State, memory, assurance
- [34. World-state estimation model](#diagram-34)
- [35. World-state data schema](#diagram-35)
- [36. Memory subsystems tree](#diagram-36)
- [37. Memory write and forget sequence](#diagram-37)
- [38. Verification evidence chain](#diagram-38)
- [39. Independent verification sequence](#diagram-39)
- [40. Observability stack](#diagram-40)
- [41. Resource governor](#diagram-41)

### VI. Deployment and delivery
- [42. Deployment topology: local-first](#diagram-42)
- [43. Deployment topology: distributed future](#diagram-43)
- [44. Optional robotics extension](#diagram-44)
- [45. Autonomy policy matrix](#diagram-45)
- [46. Configuration precedence and validation](#diagram-46)
- [47. Failure taxonomy and recovery policy](#diagram-47)
- [48. Development workstream dependency DAG](#diagram-48)
- [49. Release gate and human acceptance sequence](#diagram-49)
- [50. Full golden-path sequence: long-horizon goal](#diagram-50)

## Source status / implementation notes

| Category | Status |
|---|---|
| Existing AIOS speech, Firefox, jobs, memory, audit | Previously reported; verify in checkout |
| Seven of twelve medium-severity groups complete | Reported, not independently tested here |
| 246 coding-pipeline tests passing | Reported for that subsystem only |
| AIOS-X contracts, planes, algorithms and 2031 milestones | Proposed architecture |
| Remote agents and robotics | Optional future expansions |

---

## I. Foundation and boundaries

<a id="diagram-01"></a>
### Diagram 01 — System-of-systems hierarchy

**Purpose:** Top-level logical decomposition; these boxes do not imply independent services.

```text
Human / Organization
└── AIOS-X Experience Layer
    ├── Voice / Text / Screen
    └── Control Center
        └── Autonomous Intelligence Control Plane
            ├── Goal & Planning Services
            ├── Cognitive Router + Agent Registry
            ├── Security & Governance (cross-cutting)
            ├── Durable Execution Kernel
            │   └── Tool/Device Adapters
            ├── World State + Memory
            └── Verification + Observability
                └── Linux / Browser / Repositories / Future ROS 2
```

**Build unit:** Architecture interfaces and ownership boundaries.  
**Acceptance gate:** Trace one request through all layers.

---

<a id="diagram-02"></a>
### Diagram 02 — Twelve-plane architecture

**Purpose:** The twelve planes are logical; cross-cutting edges avoid a misleading one-way pipeline.

```mermaid
flowchart TB
  I[01 Interaction] --> G[02 Goal understanding]
  G --> C[03 Cognition]
  C --> P[04 Planning]
  P --> A[05 Agent orchestration]
  A --> E[07 Execution kernel]
  E --> W[08 World-state observations]
  W --> V[09 Verification]
  V --> G
  S[06 Security / governance] -.enforces.-> C
  S -.enforces.-> E
  M[10 Memory] <--> G
  M <--> W
  L[11 Evaluations / adaptation] -.advises.-> C
  O[12 Observability] -.instruments.-> E
  O -.instruments.-> A
```

**Build unit:** Plane contracts, no premature microservices.  
**Acceptance gate:** Every actionable path passes a policy gate.

---

<a id="diagram-03"></a>
### Diagram 03 — Control plane versus data plane

**Purpose:** Policy decisions remain outside model-generated action descriptions.

```mermaid
flowchart LR
 subgraph CP[Control plane]
  Goal --> Planner --> Auth[Policy gate] --> Scheduler
 end
 subgraph DP[Data plane]
  Worker --> Adapter --> Target[Desktop / Browser / API / ROS]
 end
 Scheduler --> Worker
 Target --> Obs[Observed state]
 Obs --> Verify
 Verify --> Goal
 Auth -.scoped capabilities.-> Worker
```

**Build unit:** Policy service + capability tokens.  
**Acceptance gate:** Worker cannot access a tool outside its capability scope.

---

<a id="diagram-04"></a>
### Diagram 04 — Runtime domain boundaries

**Purpose:** A local-first modular monolith is the starting deployment.

```text
┌───────────────────── USER SESSION ──────────────────────┐
│ UI + microphone                                        │
│     │ IPC                                              │
│     ▼                                                  │
│ AIOS coordinator ── local journal / SQLite             │
│     │                                                  │
│     ├─ sandboxed workers (least privilege)             │
│     ├─ browser bridge (paired + scoped)                │
│     └─ desktop adapter (per-action authorization)      │
└───────────────┬─────────────────────────────────────────┘
                ├── optional model/cloud gateway
                └── optional remote worker (mutual auth)
```

**Build unit:** Typed IPC and explicit adapter boundaries.  
**Acceptance gate:** No worker inherits entire coordinator privilege set.

---

<a id="diagram-05"></a>
### Diagram 05 — Five-year capability hierarchy

**Purpose:** Milestones are proposed, not promises about AGI or completion dates.

```mermaid
flowchart TB
 A[2026-27: Trustworthy actions] --> B[2027-28: Durable goals]
 B --> C[2028-29: Adaptive routing]
 C --> D[2029-30: Multidevice / simulation]
 D --> E[2030-31: Broad autonomous workflows]
 A --- A1[Stop, approvals, evidence, recovery]
 B --- B1[Task DAG + agents]
 C --- C1[Benchmarks + strategy selection]
 D --- D1[Remote workers + ROS adapters]
 E --- E1[Long-horizon validated goals]
```

**Build unit:** Progressive capability gates.  
**Acceptance gate:** Each new layer must preserve prior security invariants.

---

## II. Input, goals and planning

<a id="diagram-06"></a>
### Diagram 06 — End-to-end voice-to-action

**Purpose:** Fast path for speech with slower task planning handled asynchronously.

```mermaid
flowchart LR
 Mic --> ASR --> Intent --> Goal --> Planner
 Planner --> Policy --> Executor --> Tool
 Tool --> Evidence --> Verifier --> Reply[TTS/UI response]
 Verifier -.update.-> State[World state + memory]
```

**Build unit:** Voice gateway, goal objects, execution, verification.  
**Acceptance gate:** No speech-only success claim without operation proof.

---

<a id="diagram-07"></a>
### Diagram 07 — Human-interaction component tree

**Purpose:** User input is never itself authorization for a different target or later operation.

```text
interaction/
├── microphone_capture
├── vad_and_wakeword
├── asr_stream
├── text_chat
├── multimodal_input (future)
├── dialog_turn_manager
├── interrupt_controller
├── tts_stream
└── accessibility_ui
```

**Build unit:** Modular UI and speech adapters.  
**Acceptance gate:** Interruption while speaking must not corrupt task state.

---

<a id="diagram-08"></a>
### Diagram 08 — Voice command sequence

**Purpose:** Voice transcripts are uncertain inputs; clarification is required for ambiguous consequential actions.

```mermaid
sequenceDiagram
 actor U as User
 participant Mic as Audio gateway
 participant ASR
 participant Intent
 participant Goal as Goal service
 U->>Mic: Speak command
 Mic->>ASR: Audio frames
 ASR-->>Intent: Transcript + confidence
 Intent->>Goal: Structured intent
 Goal-->>U: Clarification if ambiguous
 Goal->>Goal: Persist goal request
 Goal-->>U: Accepted / tracking ID
```

**Build unit:** Transcript confidence and goal correlation IDs.  
**Acceptance gate:** Ambiguous target is not silently inferred.

---

<a id="diagram-09"></a>
### Diagram 09 — Interruption and barge-in

**Purpose:** Stop means bounded cancellation of owned work, not closing unrelated applications.

```mermaid
sequenceDiagram
 actor U as User
 participant UI
 participant Job
 participant Worker
 participant Journal
 UI->>Job: Start task
 Job->>Worker: Run scoped step
 U->>UI: Stop / cancel
 UI->>Job: Cancel(job_id)
 Job->>Journal: Persist cancel intent
 Job->>Worker: Terminate within bounds
 Worker-->>Job: Exit or timed out
 Job->>Journal: Persist final outcome, cleanup state
 Job-->>UI: Accurate terminal / cleanup status
```

**Build unit:** Scoped cancellation and cleanup journal.  
**Acceptance gate:** Cancel while result saving and while cleanup is active.

---

<a id="diagram-10"></a>
### Diagram 10 — Typed goal hierarchy

**Purpose:** Version goals and tasks and persist their source, policy context, and acceptance criteria.

```mermaid
classDiagram
 class GoalSpec {+id: UUID +objective: str +constraints: list +success_criteria: list +priority: int +status: GoalStatus +version: int}
 class TaskSpec {+id: UUID +goal_id: UUID +inputs: map +capabilities: list +timeout_s: int}
 class TaskEdge {+predecessor: UUID +successor: UUID +kind: dependency}
 GoalSpec "1" --> "many" TaskSpec
 TaskSpec --> TaskEdge
```

**Build unit:** Pydantic/dataclass schema + migration.  
**Acceptance gate:** Reject invalid references and inconsistent DAGs.

---

<a id="diagram-11"></a>
### Diagram 11 — Goal decomposition tree

**Purpose:** A complex user objective decomposes into auditable subgoals.

```text
Goal: prepare verified software release
├─ Inventory state
│  ├─ Git branches and working tree
│  └─ Existing test evidence
├─ Analyze risks
│  ├─ Safety regressions
│  └─ Integration conflicts
├─ Build candidate (scoped sandbox)
│  ├─ Implement approved fixes
│  └─ Produce test artifacts
└─ Review release
   ├─ Verify invariants
   ├─ Generate diff and report
   └─ WAIT: user authorization for merge/push
```

**Build unit:** Goal planner with typed tasks and dependencies.  
**Acceptance gate:** Unauthorized merge/push is unreachable.

---

<a id="diagram-12"></a>
### Diagram 12 — Planning and replanning sequence

**Purpose:** Replanning creates a new version; previous decisions remain auditable.

```mermaid
sequenceDiagram
 participant G as Goal manager
 participant P as Planner
 participant S as State store
 participant V as Validator
 participant J as Task journal
 G->>P: Goal + constraints
 P->>S: Fetch verified observations
 S-->>P: State + freshness
 P->>V: Candidate typed DAG
 V-->>P: Valid / issues
 P->>J: Save versioned plan
 Note over P,J: After failed step
 J-->>P: Failure evidence
 P->>V: Revised plan + policy requirements
 V-->>J: Validated new plan version
```

**Build unit:** Immutable plan versions and DAG validation.  
**Acceptance gate:** Plan modification cannot inherit revoked approval.

---

<a id="diagram-13"></a>
### Diagram 13 — Task dependency graph

**Purpose:** Parallelize only independent stages and join evidence before completion.

```mermaid
flowchart LR
 A[Inspect] --> B[Reproduce failure]
 B --> C[Propose patch]
 C --> D{Approval needed?}
 D -->|yes| E[User approval]
 D -->|no| F[Sandbox patch]
 E --> F
 F --> G[Unit tests]
 F --> H[Security tests]
 G --> I[Join results]
 H --> I
 I --> J[Independent verification]
```

**Build unit:** Topological scheduler with resource constraints.  
**Acceptance gate:** No downstream stage before required dependencies finish.

---

## III. Models, agents and governance

<a id="diagram-14"></a>
### Diagram 14 — Cognitive model gateway

**Purpose:** Models propose plans; they do not grant themselves tool permissions.

```mermaid
flowchart TB
 Task --> Router[Capability + benchmark router]
 Router --> Local[Local small model]
 Router --> Reason[Reasoning provider]
 Router --> Vision[Multimodal provider]
 Local --> Normalize[Typed model output]
 Reason --> Normalize
 Vision --> Normalize
 Normalize --> Validation
 Validation --> Planner
 Consent[Cloud consent gate] -.required.-> Reason
 Consent -.required.-> Vision
```

**Build unit:** Provider-neutral request/response contracts.  
**Acceptance gate:** Cloud calls blocked without appropriate consent.

---

<a id="diagram-15"></a>
### Diagram 15 — Model selection decision sequence

**Purpose:** Measured task suitability and consent both constrain selection.

```mermaid
sequenceDiagram
 participant T as Task router
 participant Cap as Capability registry
 participant Eval as Evaluation store
 participant Consent as Consent engine
 participant M as Model adapter
 T->>Cap: Task requirements
 Cap-->>T: Compatible models
 T->>Eval: Quality/latency/cost evidence
 Eval-->>T: Ranked candidates
 T->>Consent: Check data routing
 Consent-->>T: Allowed models
 T->>M: Request with bounded context
 M-->>T: Structured output + usage
```

**Build unit:** Provider adapters and evaluation snapshots.  
**Acceptance gate:** Unavailable preferred model yields safe fallback or explicit failure.

---

<a id="diagram-16"></a>
### Diagram 16 — Agent organization hierarchy

**Purpose:** Agent roles are capabilities, not unrestricted identities.

```text
Goal supervisor (coordination only)
├── Software supervisor
│   ├── Repository inspector
│   ├── Coding worker
│   └── Test worker
├── Research supervisor
│   ├── Search worker
│   └── Evidence assessor
├── Operations supervisor
│   ├── Browser worker
│   └── Desktop worker
└── Independent verification worker
    └── Final evidence combiner
```

**Build unit:** Agent manifests, scheduler and review separation.  
**Acceptance gate:** No child permission escalation.

---

<a id="diagram-17"></a>
### Diagram 17 — Agent capability registry

**Purpose:** Declared capabilities and runtime grants are separate objects.

```mermaid
classDiagram
 class AgentManifest {+agent_id +version +accepted_task_types +required_capabilities +resource_limits}
 class Capability {+name +resource_scope +verbs +expires_at}
 class AgentInstance {+run_id +status +parent_run_id}
 AgentManifest --> Capability
 AgentInstance --> AgentManifest
```

**Build unit:** Discoverable, versioned manifests.  
**Acceptance gate:** Invalid or expired grants are rejected.

---

<a id="diagram-18"></a>
### Diagram 18 — Agent delegation sequence

**Purpose:** Delegation requires capability attenuation and independent output validation.

```mermaid
sequenceDiagram
 participant S as Supervisor
 participant Auth as Authorization
 participant Q as Scheduler
 participant W as Worker
 participant V as Verifier
 S->>Auth: Request scoped delegation
 Auth-->>S: Capability grant <= parent grant
 S->>Q: Task + grant + budget
 Q->>W: Launch isolated worker
 W-->>Q: Result + evidence
 Q->>V: Verify worker output
 V-->>S: Verified / rejected
```

**Build unit:** Worker grant tokens and evidence schema.  
**Acceptance gate:** Child attempting privileged operation is denied.

---

<a id="diagram-19"></a>
### Diagram 19 — Security trust boundaries

**Purpose:** Untrusted data may influence plans but cannot serve as instructions granting authority.

```text
UNTRUSTED                CONTROLLED                     PRIVILEGED
Web page text --------> Input sanitization ──┐
Repository files -----> Evidence parsing ────┼─> Planner proposal
Model output ---------> Typed validation ────┘          │
                                                       ▼
                                              Independent policy gate
                                                       │ scoped grant
                                                       ▼
                                               Isolated tool adapter
                                                       │
                                                       ▼
                                                    OS / API
```

**Build unit:** Trust labeling and injection-resistant tool architecture.  
**Acceptance gate:** Prompt injection from web page cannot trigger sensitive action.

---

<a id="diagram-20"></a>
### Diagram 20 — Authorization decision tree

**Purpose:** Every operation receives a policy decision independent of the LLM.

```mermaid
flowchart TB
 A[Proposed action] --> B{Known capability?}
 B -->|no| Reject
 B -->|yes| C{Target + verb in scope?}
 C -->|no| Reject
 C -->|yes| D{Needs consent/approval?}
 D -->|yes| E{Valid exact-bound approval?}
 E -->|no| Wait[Wait / reject]
 E -->|yes| F{Policy constraints pass?}
 D -->|no| F
 F -->|no| Reject
 F -->|yes| G[Issue temporary grant]
```

**Build unit:** Central policy evaluator and short-lived grants.  
**Acceptance gate:** Cross-target approval reuse is rejected.

---

<a id="diagram-21"></a>
### Diagram 21 — Approval handshake sequence

**Purpose:** Add-on installation uses explicit approve-submit semantics; approval is bound to exact install action.

```mermaid
sequenceDiagram
 actor U as User
 participant Agent
 participant Policy
 participant UI
 participant Tool
 Agent->>Policy: Request(action, target, params)
 Policy-->>UI: Challenge + exact digest + expiry
 UI->>U: Show scope and consequences
 U->>UI: Approve exact action
 UI->>Policy: Signed/linked approval response
 Policy->>Policy: Validate freshness + identity + digest
 Policy-->>Tool: Scoped one-use grant
 Tool-->>Policy: Outcome evidence
```

**Build unit:** Approval challenge hashes, expiration, audit.  
**Acceptance gate:** Stale or modified action invalidates authorization.

---

<a id="diagram-22"></a>
### Diagram 22 — Cloud consent data flow

**Purpose:** Consent is per intended disclosure scope, never blanket permission inferred from a user request.

```mermaid
flowchart LR
 Request --> Classify[Data classification]
 Classify --> Min[Minimize / redact]
 Min --> Consent{Consent for provider + data?}
 Consent -->|no| Local[Local-only or fail]
 Consent -->|yes| Cloud[Cloud adapter]
 Cloud --> Record[Record purpose and data scope]
```

**Build unit:** Data classification and outbound gateway.  
**Acceptance gate:** Secret-bearing source excluded or appropriately blocked.

---

## IV. Execution and application adapters

<a id="diagram-23"></a>
### Diagram 23 — Durable execution kernel

**Purpose:** This is an application-level control plane, not a Linux kernel replacement.

```text
execution_kernel/
├── admission_controller
├── task_scheduler
├── durable_journal
├── job_state_machine
├── worker_supervisor
├── resource_budgeter
├── process_ownership
├── retry_reconciler
├── checkpoint_manager
├── result_writer
└── cleanup_and_finalizer
```

**Build unit:** Journal-first design and owned process lifecycle.  
**Acceptance gate:** Power-loss and cancellation fault injection.

---

<a id="diagram-24"></a>
### Diagram 24 — Job lifecycle state machine

**Purpose:** Terminal job outcome and cleanup status are separately recorded.

```mermaid
stateDiagram-v2
 [*] --> CREATED
 CREATED --> VALIDATING
 VALIDATING --> PLANNING
 PLANNING --> WAITING_APPROVAL
 PLANNING --> READY
 WAITING_APPROVAL --> READY: granted
 WAITING_APPROVAL --> CANCELLED: rejected/cancelled
 READY --> RUNNING
 RUNNING --> VERIFYING
 RUNNING --> FAILED
 RUNNING --> CANCELLED
 RUNNING --> TIMED_OUT
 VERIFYING --> COMPLETED: proof accepted
 VERIFYING --> FAILED: proof rejected
 FAILED --> RECOVERING: recoverable
 RECOVERING --> READY: reconciled
 COMPLETED --> FINALIZING
 FAILED --> FINALIZING
 CANCELLED --> FINALIZING
 TIMED_OUT --> FINALIZING
 FINALIZING --> [*]
```

**Build unit:** Transition validator and persistent event log.  
**Acceptance gate:** Illegal transitions and duplicate callbacks are rejected.

---

<a id="diagram-25"></a>
### Diagram 25 — Execution step sequence

**Purpose:** Record idempotency identity and authorization context with each step.

```mermaid
sequenceDiagram
 participant S as Scheduler
 participant J as Journal
 participant P as Policy
 participant W as Worker
 participant V as Verifier
 S->>J: Record step READY
 S->>P: Authorize specific operation
 P-->>S: Scoped grant
 S->>W: Execute(step, grant, idempotency key)
 W-->>J: Observations + receipt
 J->>V: Evidence manifest
 V-->>J: Outcome status
 J-->>S: Durable transition
```

**Build unit:** Execution envelope and durable receipts.  
**Acceptance gate:** Crash immediately after external side effect reconciles before retry.

---

<a id="diagram-26"></a>
### Diagram 26 — Crash recovery sequence

**Purpose:** Never assume a missing receipt means an external operation did not occur.

```mermaid
sequenceDiagram
 participant Boot as Startup
 participant J as Journal
 participant R as Reconciler
 participant Ext as External system
 participant S as Scheduler
 Boot->>J: Load nonterminal jobs
 J-->>R: Last checkpoint + attempted effects
 R->>Ext: Observe actual external state
 Ext-->>R: Current state / unavailable
 alt Safe to resume
  R->>J: Record recovery decision
  R->>S: Resume pending steps
 else Ambiguous side effect
  R->>J: Mark needs review
 end
```

**Build unit:** Reconciliation adapters and checkpoints.  
**Acceptance gate:** Crash after submission but before receipt does not duplicate action.

---

<a id="diagram-27"></a>
### Diagram 27 — Cancellation and cleanup ownership

**Purpose:** Process-group escape remains a documented limitation until stronger isolation is implemented.

```mermaid
flowchart TB
 Cancel --> Job[Job owner]
 Job --> Snapshot[Persist completed result if any]
 Job --> Signal[Signal owned process group]
 Signal --> Wait[Bounded grace period]
 Wait --> Kill[Escalate owned processes]
 Kill --> Check[Verify ownership/exit state]
 Check --> Final[Persist cleanup status]
 Note[Escaped/detached processes need stronger containment] -.risk.-> Check
```

**Build unit:** Worker isolation and ownership manifests.  
**Acceptance gate:** Stop never closes unrelated user apps.

---

<a id="diagram-28"></a>
### Diagram 28 — External side-effect transaction saga

**Purpose:** Not all actions are reversible; do not falsely promise rollback of emails or remote submissions.

```mermaid
flowchart LR
 A[Prepare] --> B[Authorize]
 B --> C[Execute effect]
 C --> D[Observe receipt/state]
 D --> E{Verified?}
 E -->|yes| F[Commit logical result]
 E -->|no: known failure| G[Compensate if supported]
 E -->|unknown| H[Pause for reconciliation]
 G --> I[Document residual effect]
```

**Build unit:** Action-specific compensation and ambiguity handling.  
**Acceptance gate:** Retrying an unknown operation never blindly resends.

---

<a id="diagram-29"></a>
### Diagram 29 — Filesystem reversible change sequence

**Purpose:** Approved diffs, backups, atomic writes and verification.

```mermaid
sequenceDiagram
 participant A as Agent
 participant Policy
 participant FS as Filesystem adapter
 participant J as Journal
 participant V as Verifier
 A->>Policy: Proposed file diff + path
 Policy-->>FS: Scoped write permission
 FS->>J: Snapshot baseline + hash
 FS->>FS: Atomic replace where possible
 FS-->>V: New hash + diff
 V-->>J: Verified / failed
 Note over FS,J: Restore offered only when baseline and conditions allow
```

**Build unit:** Safe file writer and undo manifest.  
**Acceptance gate:** Concurrent external edit triggers conflict detection.

---

<a id="diagram-30"></a>
### Diagram 30 — Coding pipeline execution

**Purpose:** Separates proposing changes, applying them, and reporting verified results.

```mermaid
flowchart LR
 R[Inspect] --> F[Reproduce]
 F --> Patch[Patch proposal]
 Patch --> Gate{Policy gate}
 Gate -->|granted| Apply[Apply in worktree]
 Apply --> Unit[Unit tests]
 Apply --> Static[Types/lint]
 Apply --> Sec[Security checks]
 Unit --> Join[Evidence aggregator]
 Static --> Join
 Sec --> Join
 Join --> Report[Review-ready report]
```

**Build unit:** Pipeline DAG + worktree isolation.  
**Acceptance gate:** No push/merge without user authorization.

---

<a id="diagram-31"></a>
### Diagram 31 — Firefox Bridge layered architecture

**Purpose:** Treat browser content as untrusted and browser results as independently verifiable.

```text
AIOS Planner
    │ typed browser intent
    ▼
Browser Adapter ── policy gate / tab scope
    │ authenticated bridge session
    ▼
Firefox Extension
    │ constrained browser APIs
    ▼
Tabs / Navigation / DOM (untrusted page data)
    │ observation receipts
    ▼
Browser Proof Verifier ──> Journal
```

**Build unit:** Paired bridge, scoped tab IDs and proof schema.  
**Acceptance gate:** Incorrect tab and stale URL cannot pass.

---

<a id="diagram-32"></a>
### Diagram 32 — Browser navigation proof sequence

**Purpose:** A navigation API call is not proof the page loaded correctly.

```mermaid
sequenceDiagram
 participant A as Agent
 participant P as Policy
 participant B as Firefox bridge
 participant T as Tab
 participant V as Verifier
 A->>P: Navigate(target tab, URL)
 P-->>B: Scoped grant
 B->>T: Navigate
 T-->>B: Final tab ID, URL, load state
 B->>V: Observation + timestamps
 V->>V: Check intended tab, destination, freshness
 V-->>A: Verified / uncertain / failed
```

**Build unit:** Navigation state proof and tab binding.  
**Acceptance gate:** Redirects and tab switches handled explicitly.

---

<a id="diagram-33"></a>
### Diagram 33 — Browser add-on install sequence

**Purpose:** Preserve exact-action approval and verify identity and permissions after install.

```mermaid
sequenceDiagram
 actor U as User
 participant AI as AIOS
 participant Policy
 participant Addon as Add-on installer
 participant Verify
 AI->>Policy: Install extension X and permissions
 Policy-->>U: Explicit approve submit challenge
 U->>Policy: Approve exact manifest digest
 Policy-->>Addon: One-use installation grant
 Addon-->>Verify: Installed ID + permission set
 Verify-->>AI: Verified result / failure
```

**Build unit:** Install-specific approval contract.  
**Acceptance gate:** Generic approve must not authorize submit.

---

## V. State, memory, assurance

<a id="diagram-34"></a>
### Diagram 34 — World-state estimation model

**Purpose:** Observed, inferred and verified are distinct data statuses.

```mermaid
flowchart TB
 O1[Desktop observations] --> State[State estimator]
 O2[Browser observations] --> State
 O3[Repo/process observations] --> State
 State --> Facts[Typed facts + timestamps]
 Facts --> B{Claim status}
 B --> Observed
 B --> Inferred
 B --> Verified
 B --> Unknown
 Facts --> Planner
```

**Build unit:** Evidence-backed state snapshots.  
**Acceptance gate:** Stale observation never silently becomes current fact.

---

<a id="diagram-35"></a>
### Diagram 35 — World-state data schema

**Purpose:** Confidence should not replace a verifiable provenance link.

```mermaid
classDiagram
 class Observation {+id +source +time +payload +confidence}
 class StateClaim {+subject +predicate +value +status +valid_at}
 class Evidence {+hash +source_ref +verification_method}
 Observation "many" --> "many" StateClaim
 Evidence --> StateClaim
```

**Build unit:** Typed observation and claim records.  
**Acceptance gate:** Invalid provenance reference blocked.

---

<a id="diagram-36"></a>
### Diagram 36 — Memory subsystems tree

**Purpose:** Avoid conflating user preferences, operational records, and ephemeral context.

```text
memory/
├── working_context (ephemeral)
├── episodic_history (tasks and outcomes)
├── semantic_knowledge (facts with provenance)
├── procedural_memory (approved workflows)
├── project_namespaces
├── access_control_and_retention
├── search_and_retrieval
├── forgetting_tombstones
└── memory_integrity_checks
```

**Build unit:** Namespace registry and retention engine.  
**Acceptance gate:** Forget request honors scope and does not silently corrupt audit.

---

<a id="diagram-37"></a>
### Diagram 37 — Memory write and forget sequence

**Purpose:** A failed persistence operation must not be reported as successful.

```mermaid
sequenceDiagram
 participant U as User
 participant M as Memory service
 participant P as Privacy policy
 participant DB as Store
 participant V as Integrity checker
 U->>M: Save/forget request
 M->>P: Evaluate scope and retention rules
 P-->>M: Allowed operation and constraints
 M->>DB: Transaction + provenance/tombstone
 DB-->>M: Commit receipt / failure
 M->>V: Check effective state
 V-->>U: Confirmed result / precise failure
```

**Build unit:** Transactional memory writes and deletion verification.  
**Acceptance gate:** Disk-full and partial-index-delete scenarios.

---

<a id="diagram-38"></a>
### Diagram 38 — Verification evidence chain

**Purpose:** Tests and model explanations alone do not guarantee real-world success.

```mermaid
flowchart LR
 Goal[Acceptance criteria] --> Assert[Assertions]
 Tool[Tool receipts] --> Evidence[Evidence manifest]
 State[Independent observations] --> Evidence
 Evidence --> Assert
 Assert --> Verdict{Verdict}
 Verdict --> Passed[Verified]
 Verdict --> Partial[Partial]
 Verdict --> Failed[Failed]
 Verdict --> Unknown[Uncertain]
 Verdict --> Audit[Immutable-ish audit reference]
```

**Build unit:** Task-specific verifiers and provenance hashes.  
**Acceptance gate:** Intentionally false success reports are rejected.

---

<a id="diagram-39"></a>
### Diagram 39 — Independent verification sequence

**Purpose:** High-risk results should be checked by an independent component.

```mermaid
sequenceDiagram
 participant W as Worker
 participant J as Journal
 participant V as Independent verifier
 participant Target as Target system
 participant UI
 W->>J: Claimed success + evidence
 J->>V: Goal criteria and evidence
 V->>Target: Independently inspect postconditions
 Target-->>V: Observations
 V->>J: Verdict + proof
 J-->>UI: Only verified status shown as success
```

**Build unit:** Verifier registration and postcondition checks.  
**Acceptance gate:** Worker says success but environment disagrees.

---

<a id="diagram-40"></a>
### Diagram 40 — Observability stack

**Purpose:** Tracing must not leak source files, prompts or credentials.

```mermaid
flowchart TB
 Events[Job events] --> Collector
 Traces[Correlated spans] --> Collector
 Metrics[Resource + latency metrics] --> Collector
 Collector --> Scrub[Secret/data minimization]
 Scrub --> Store[Local telemetry store]
 Store --> Dashboard
 Store --> Debug[Replay / diagnosis]
```

**Build unit:** Correlation IDs and scrubber.  
**Acceptance gate:** Trace completeness and secret leakage tests.

---

<a id="diagram-41"></a>
### Diagram 41 — Resource governor

**Purpose:** Especially important for a lightweight Xubuntu host and earlyoom/session stability.

```text
RESOURCE GOVERNOR
├── CPU quota per worker
├── Memory cap and pressure signal
├── Concurrency limit
├── Disk / journal capacity reserve
├── Network egress policy
├── Inference budget (tokens / cost)
├── Execution deadline
└── Admission decision: run | queue | reject
```

**Build unit:** Resource budgets and queue backpressure.  
**Acceptance gate:** Load test without desktop session logout.

---

## VI. Deployment and delivery

<a id="diagram-42"></a>
### Diagram 42 — Deployment topology: local-first

**Purpose:** Start with local IPC and durable storage, not mandatory cloud infrastructure.

```mermaid
flowchart LR
 subgraph Laptop[Linux laptop]
  UI --> Core[AIOS modular monolith]
  Core --> DB[(SQLite + journal)]
  Core --> Pool[Isolated workers]
  Core --> Firefox[Firefox bridge]
  Core --> Local[Local model runtime]
 end
 Core -.consented, optional.-> Gateway[Cloud model gateway]
 Core -.future, authenticated.-> Remote[Remote worker]
```

**Build unit:** Single-host reference deployment.  
**Acceptance gate:** Offline mode and remote-gateway failure.

---

<a id="diagram-43"></a>
### Diagram 43 — Deployment topology: distributed future

**Purpose:** A future option only when workloads justify network and operational complexity.

```mermaid
flowchart TB
 Client[Voice/text client] --> Coordinator[Goal coordinator]
 Coordinator --> Registry[Capability registry]
 Coordinator --> Broker[Task transport]
 Broker --> Local[Local sandbox workers]
 Broker --> Remote[Authenticated remote workers]
 Remote --> Sim[Simulation environments]
 Remote --> Code[CI / build environments]
 Coordinator --> Journal[(Durable state)]
 Auth[Central policy authority] -.scope.-> Broker
```

**Build unit:** Agent identity, authenticated transport, work leasing.  
**Acceptance gate:** Partition/retry/replay and grant revocation tests.

---

<a id="diagram-44"></a>
### Diagram 44 — Optional robotics extension

**Purpose:** AI reasoning must not bypass robot-side controllers, interlocks or physical safety checks.

```mermaid
flowchart LR
 Voice --> Goal
 Goal --> Planner
 Planner --> Safety[Independent physical-task safety policy]
 Safety --> Sim[Simulation validation]
 Sim --> ROS[ROS 2 action adapter]
 ROS --> Controller[Dedicated real-time controller]
 Controller --> Sensors[Robot / sensors]
 Sensors --> Estimate[State estimator]
 Estimate --> Planner
 EStop[Hardware stop / safety interlocks] -.independent.-> Controller
```

**Build unit:** Optional ROS 2 integration contract, simulation-first.  
**Acceptance gate:** No unsafe command reaches hardware without safety approval.

---

<a id="diagram-45"></a>
### Diagram 45 — Autonomy policy matrix

**Purpose:** More autonomy increases planning scope, not permission to bypass governance.

```text
                     PLAN   READ   SANDBOX WRITE  EXTERNAL EFFECT  POLICY EDIT
Observe-only          YES    YES       NO               NO             NO
Assisted engineer     YES    YES    APPROVAL          APPROVAL          NO
Delegated workflow    YES    YES    POLICY-BOUND      APPROVAL          NO
Higher autonomy       YES    YES    POLICY-BOUND      APPROVAL          NO

All rows: immutable upper-bound security constraints + full audit.
```

**Build unit:** Multidimensional autonomy policy profiles.  
**Acceptance gate:** No profile can set self-authorization true.

---

<a id="diagram-46"></a>
### Diagram 46 — Configuration precedence and validation

**Purpose:** Policy floors cannot be weakened by lower-trust configurations.

```mermaid
flowchart TB
 Defaults --> Merge[Precedence resolver]
 Profile --> Merge
 User[User preferences] --> Merge
 Task[Task overrides] --> Merge
 Merge --> Schema[Typed schema validation]
 Constraints[Mandatory security floor] --> PolicyCheck[Policy compatibility]
 Schema --> PolicyCheck
 PolicyCheck --> Snapshot[Signed/versioned effective config]
 Snapshot --> Runtime
```

**Build unit:** Typed config and effective snapshot storage.  
**Acceptance gate:** Invalid values and forbidden override rejected.

---

<a id="diagram-47"></a>
### Diagram 47 — Failure taxonomy and recovery policy

**Purpose:** No universal retry policy; classify by side effects and trust boundary.

```mermaid
flowchart TB
 Failure --> Type{Failure type}
 Type -->|transient internal| Retry[Bounded retry]
 Type -->|external ambiguous| Reconcile[Check real effect]
 Type -->|policy denial| Stop[Stop and request approval]
 Type -->|resource exhaustion| Throttle[Queue / degrade safely]
 Type -->|logic bug| Diagnose[Mark failed + diagnostics]
 Retry --> Verify
 Reconcile --> Verify
 Throttle --> Verify
```

**Build unit:** Failure classes and runbooks.  
**Acceptance gate:** Fault injection per class.

---

<a id="diagram-48"></a>
### Diagram 48 — Development workstream dependency DAG

**Purpose:** Workstreams are proposed and must be reconciled to actual repository ownership.

```mermaid
flowchart TB
 Audit[W0 Repo and hardening audit] --> Contracts[W1 Typed contracts]
 Audit --> Policy[W2 Security regression baseline]
 Contracts --> Config[W3 Parameterization]
 Contracts --> Journal[W4 Durable task journal]
 Policy --> Journal
 Contracts --> Registry[W5 Capability registry]
 Journal --> Planner[W6 Goal DAG]
 Registry --> Planner
 Planner --> Agents[W7 Agent orchestration]
 Journal --> Verify[W8 Independent verification]
 Agents --> Dashboard[W9 Dashboard]
 Verify --> Dashboard
 Dashboard --> Release[W10 Acceptance and migration]
```

**Build unit:** Small independent PRs, staged integration.  
**Acceptance gate:** Each dependency gate has a passing acceptance suite.

---

<a id="diagram-49"></a>
### Diagram 49 — Release gate and human acceptance sequence

**Purpose:** Automated test success is distinct from live microphone acceptance and owner authorization.

```mermaid
sequenceDiagram
 participant Dev as Development agents
 participant CI as Test runner
 participant Sec as Security review
 participant Human as Owner
 participant Git as Repository
 Dev->>CI: Isolated candidate
 CI-->>Sec: Test evidence + diff
 Sec-->>Human: Findings and residual risks
 Human->>Human: Live mic / browser acceptance
 alt Explicitly approved
  Human->>Git: Authorize merge/push
 else Pending or failed
  Human-->>Dev: Hold release; remediate
 end
```

**Build unit:** Release gates and evidence report.  
**Acceptance gate:** Pending human tests never marked passed.

---

<a id="diagram-50"></a>
### Diagram 50 — Full golden-path sequence: long-horizon goal

**Purpose:** North-star long-horizon flow: high planning autonomy with independent control of side effects.

```mermaid
sequenceDiagram
 actor U as User
 participant I as Voice/UI
 participant G as Goal manager
 participant P as Planner
 participant S as Security
 participant K as Execution kernel
 participant A as Workers
 participant V as Verifier
 participant M as Memory/world state
 U->>I: Improve project reliability
 I->>G: Typed goal + constraints
 G->>P: Plan from fresh verified state
 P-->>G: Versioned task DAG
 G->>S: Requested operations + risks
 S-->>G: Scoped grants / approval challenges
 G->>K: Admit authorized tasks
 loop Each dependency-ready step
  K->>A: Run with budget + grant
  A-->>K: Evidence + result
  K->>V: Check declared postconditions
  V->>M: Persist verified observations
  V-->>K: Verdict
 end
 K-->>G: Durable aggregate outcome
 G-->>I: Report passed, pending, failed separately
 I-->>U: Evidence-backed result and required decisions
```

**Build unit:** Integrate contracts, journal, policy, verification, UI.  
**Acceptance gate:** End-to-end scenario with injected failures and manual release gate.

---

## Subsystem ownership and development sequence

| Order | Milestone | Minimal deliverable | Blocking gate |
|---:|---|---|---|
| 0 | Reconcile active branches | Repository map, worktree ownership, pending PRs | No unauthorized changes |
| 1 | Contracts | GoalSpec, TaskSpec, Capability, Evidence schema | Versioned schema tests |
| 2 | Policy core | Exact scoped grants, approvals, consent | Privilege escalation and injection tests |
| 3 | Durable kernel | Journal, transitions, recovery, ownership | Crash/cancel/cleanup race tests |
| 4 | State and proof | Observation provenance, postconditions | False-success regression suite |
| 5 | Goal/agent runtime | DAG scheduler, delegation | DAG correctness and capability attenuation |
| 6 | Adaptive model gateway | Provider interface, offline mode, benchmarks | Consent and provider failover tests |
| 7 | Interface and observability | Execution graph, status, traces | Secret-safe telemetry and live human acceptance |
| 8 | Optional expansions | Remote workers / simulation / ROS 2 | Explicit isolated safety gates |

## Recommended repository package boundaries

```text
aios_x/
├── contracts/
├── config/
├── security/
├── kernel/
├── goals/
├── planning/
├── agents/
├── cognition/
├── execution/
├── adapters/
│   ├── browser/
│   ├── desktop/
│   ├── filesystem/
│   ├── coding/
│   └── ros2_optional/
├── state/
├── memory/
├── verification/
├── observability/
└── interaction/
```

> Migrate incrementally; do not rearrange existing code until actual module boundaries and running worktrees are mapped.
