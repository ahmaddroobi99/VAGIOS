# Voice OS: system specification

The one reference for what Voice OS (the assistant is called Layla) must do, what it does, and what is left. It describes commit `c10aa255`. It is generated from evidence by `state/verification/mission-2026-11-25/spec.py` (that folder holds the evidence and is local state on the owner's computer, not part of the repository): the audit of 2026-11-27 (118 requirement rows, each read against the code), the fixes merged since, and the check of those fixes at this commit by 3 independent readers (install, reliability, security). How the system is built is in the [README](../README.md#system-design-and-architecture), section "System design and architecture".

## How to read the status

| Status | Meaning |
|---|---|
| Verified | Tests that fail without the behaviour pass on this commit, and nothing about it needs a person. |
| Implemented | The code is there and its tests pass on fakes; the real desktop or the microphone has not confirmed it. |
| In progress | A defect makes the requirement untrue today; its fix exists on a branch or is being built. |
| Blocked | It cannot be confirmed: a defect with no fix planned, or evidence that is missing. |
| Future | Not implemented. |
| Deprecated | No longer wanted. |

Counts: 31 Verified, 73 Implemented, 13 In progress, 1 Blocked, 0 Future, 0 Deprecated, of 118 requirements.

## 1. Requirements inventory

### 1.1 Functional requirements

#### Microphone input

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S01 | Microphone / push-to-talk (architecture stage) | Implemented | `src/voice_os/listen.py`, `src/voice_os/panel.py` | 4 of 4 cited tests in the head's run | - | live check pending |
| S02 | Audio capture (architecture stage) | Implemented | `src/voice_os/listen.py` | 3 of 3 cited tests in the head's run | - | live check pending |
| R03 | Voice input works | Implemented | `src/voice_os/panel.py`, `src/voice_os/handsfree.py`, `src/voice_os/listen.py` | 3 of 3 cited tests in the head's run | - | live check pending |
| MG1 | Microphone detection | Implemented | `src/voice_os/listen.py`, `src/voice_os/__main__.py` | 4 of 4 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MG2 | Audio capture | Implemented | `src/voice_os/listen.py` | 2 of 2 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MG3 | Push-to-talk | Implemented | `src/voice_os/panel.py`, `src/voice_os/listen.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MG8 | Recovery after disconnection | Implemented | `src/voice_os/listen.py`, `src/voice_os/handsfree.py`, `src/voice_os/panel.py` | none cited | - | microphone: pending, needs the owner's voice |
| L04 | Microphone disconnection recovery | Implemented | `src/voice_os/handsfree.py`, `src/voice_os/listen.py`, `src/voice_os/panel.py` | none cited | - | live check pending |
| I10 | Audio subsystem dependencies | Implemented | `src/voice_os/listen.py`, `src/voice_os/__main__.py` | 4 of 4 cited tests in the head's run | - | live check pending |

#### Speech recognition

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S03 | Speech recognition (architecture stage) | Implemented | `src/voice_os/stt.py`, `src/voice_os/panel.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| R04 | Speech recognition works | Implemented | `src/voice_os/stt.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | - | live check pending |
| MG5 | Speech recognition | Implemented | `src/voice_os/stt.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| T06 | Speech subsystem tests | Verified | - | 3 of 3 cited tests in the head's run | - | automated |

#### Activation: her name, hands-free and push-to-talk

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| MG4 | Hands-free activation | Implemented | `src/voice_os/handsfree.py`, `src/voice_os/panel.py` | 4 of 4 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MIC-07 | MIC-07 No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44) | Implemented | `src/voice_os/handsfree.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MIC-10 | MIC-10 Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72) | Implemented | `src/voice_os/handsfree.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |

#### Command interpretation

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S04 | Command interpretation (architecture stage) | Verified | `src/voice_os/ptt.py`, `src/voice_os/parse.py`, `src/voice_os/agent.py` | 4 of 4 cited tests in the head's run | - | automated |
| S05 | Intent classification (architecture stage) | Verified | `src/voice_os/runtime.py`, `src/voice_os/files.py`, `src/voice_os/planning.py` | 4 of 4 cited tests in the head's run | - | automated |
| R05 | Command interpretation works | Verified | `src/voice_os/ptt.py`, `src/voice_os/parse.py`, `src/voice_os/runtime.py` | 3 of 3 cited tests in the head's run | - | automated |
| MG6 | Command execution from speech | Implemented | `src/voice_os/panel.py`, `src/voice_os/runtime.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| GD4 | Unsupported or ambiguous commands fail safely | Implemented | `src/voice_os/runtime.py`, `src/voice_os/ptt.py`, `src/voice_os/handsfree.py` | 5 of 5 cited tests in the head's run | - | live check pending |

#### Desktop application control

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S09 | Desktop controller | Implemented | `src/voice_os/apps.py`, `src/voice_os/registry.py`, `src/voice_os/desktop.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| R06 | Desktop application control | Implemented | `src/voice_os/apps.py`, `src/voice_os/registry.py`, `src/voice_os/windows.py` | 4 of 4 cited tests in the head's run | - | live check pending |
| W01 | Open Firefox (actual browser opens) | Implemented | `src/voice_os/apps.py`, `src/voice_os/registry.py` | 5 of 5 cited tests in the head's run | - | typed live run on the desktop: worked at c10aa255 (run on main 2b38cbe8, the same content) (2026-11-28 20:45); by voice: pending |
| W03 | Open VS Code (actual editor opens) | Implemented | `src/voice_os/apps.py`, `src/voice_os/registry.py` | 3 of 3 cited tests in the head's run | - | typed live run on the desktop: worked at 699b943f (2026-11-28 10:01); by voice: pending |
| W05 | Open terminal (terminal opens) | Implemented | `src/voice_os/apps.py` | 2 of 2 cited tests in the head's run | - | typed live run on the desktop: worked at 699b943f (2026-11-28 10:02); by voice: pending |
| T05 | Desktop automation tests | Verified | `tests/test_keyactions.py`, `tests/test_windows.py`, `tests/test_dictation.py` | 5 of 5 cited tests in the head's run | - | automated |

#### Browser control

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S08 | Browser controller | Implemented | `src/voice_os/sites.py`, `src/voice_os/registry.py`, `src/voice_os/bridge.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| R07 | Browser navigation | Implemented | `src/voice_os/sites.py`, `src/voice_os/registry.py`, `src/voice_os/webcatalog.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| W02 | Search ROS 2 documentation (relevant page opens) | Implemented | `src/voice_os/webcatalog.py`, `src/voice_os/registry.py`, `src/voice_os/fileagent.py` | 4 of 4 cited tests in the head's run | - | typed live run on the desktop: worked at 699b943f (2026-11-28 10:01); by voice: pending |
| L03 | Browser disconnection recovery | Implemented | `src/voice_os/bridge.py`, `browser-extension/voice-os-bridge/background.js` | 5 of 5 cited tests in the head's run | - | live check pending |
| GC3 | Browser control is verified | Implemented | `src/voice_os/sites.py`, `src/voice_os/bridge.py`, `src/voice_os/clicks.py` | 4 of 4 cited tests in the head's run | - | live check pending |
| T04 | Browser integration tests | Verified | `scripts/test_report.py`, `tests/faults.py`, `tests/test_addon_js.py` | 4 of 4 cited tests in the head's run | - | automated |
| I09 | Browser integration dependencies | Implemented | `src/voice_os/__main__.py`, `browser-extension/voice-os-bridge/README.md` | 2 of 2 cited tests in the head's run | - | live check pending |

#### Filesystem operations

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S10 | File operations | Verified | `src/voice_os/makefiles.py`, `src/voice_os/fileops.py`, `src/voice_os/organize.py` | 5 of 5 cited tests in the head's run | - | automated |
| R08 | File operations | Verified | `src/voice_os/makefiles.py`, `src/voice_os/fileops.py`, `src/voice_os/organize.py` | 5 of 5 cited tests in the head's run | - | automated |
| W04 | Open project folder (correct authorized folder opens) | Implemented | `src/voice_os/projects.py`, `src/voice_os/files.py`, `src/voice_os/folders.py` | 4 of 4 cited tests in the head's run | - | typed live run on the desktop: worked at 699b943f (2026-11-28 10:01); by voice: pending |
| W07 | Create text document (file created in a safe test directory) | Implemented | `src/voice_os/controls.py`, `src/voice_os/makefiles.py` | 3 of 3 cited tests in the head's run | - | typed live run on the desktop: worked at 699b943f (2026-11-28 10:02); by voice: pending |
| GC5 | File operations are reversible where required | Verified | `src/voice_os/fileops.py`, `src/voice_os/organize.py`, `src/voice_os/makefiles.py` | 5 of 5 cited tests in the head's run | - | automated |
| L12 | Reversible operations | Verified | `src/voice_os/fileops.py`, `src/voice_os/filejournal.py`, `src/voice_os/contracts.py` | 5 of 5 cited tests in the head's run | - | automated |
| X02 | File-system access | Verified | `src/voice_os/fileplan.py`, `src/voice_os/commands.py`, `src/voice_os/paths.py` | 5 of 5 cited tests in the head's run | - | automated |

#### Voice-driven writing

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| W08 | Dictate paragraph (recognized text entered) | Implemented | `src/voice_os/writing.py`, `src/voice_os/dictate.py`, `src/voice_os/engine.py` | 5 of 5 cited tests in the head's run | - | typed live run on the desktop: not run at 699b943f (2026-11-28); by voice: pending |
| W09 | Save document (saved content verified) | Implemented | `src/voice_os/keyactions.py` | 4 of 4 cited tests in the head's run | - | typed live run on the desktop: not run at 699b943f (2026-11-28); by voice: pending |
| MIC-08 | MIC-08 Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54) | Implemented | `src/voice_os/dictation.py`, `src/voice_os/ptt.py` | 1 of 1 cited tests in the head's run | - | microphone: pending, needs the owner's voice |

#### Task execution and the terminal

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S06 | Task orchestrator | In progress | `src/voice_os/orchestrator.py`, `src/voice_os/ptt.py`, `src/voice_os/autopilot.py` | 5 of 5 cited tests in the head's run | B1, N-run-3 | not accepted |
| S11 | Terminal / CLI operations | Verified | `src/voice_os/commands.py`, `src/voice_os/clispeak.py`, `src/voice_os/codehelp.py` | 5 of 5 cited tests in the head's run | - | automated |
| R09 | Task management | Implemented | `src/voice_os/ptt.py`, `src/voice_os/longtask.py`, `src/voice_os/orchestrator.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| T09 | Task lifecycle tests | Verified | `src/voice_os/lifecycle_states.py`, `src/voice_os/taskstore.py` | 4 of 4 cited tests in the head's run | - | automated |
| MIC-11 | MIC-11 A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83) | Implemented | `src/voice_os/dictation.py`, `src/voice_os/ptt.py` | none cited | - | microphone: pending, needs the owner's voice |
| MIC-12 | MIC-12 Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93) | Implemented | `src/voice_os/panel.py`, `src/voice_os/ptt.py`, `src/voice_os/controls.py` | 1 of 1 cited tests in the head's run | - | microphone: pending, needs the owner's voice |

#### Stop and cancellation

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| R10 | Safe cancellation | Implemented | `src/voice_os/ptt.py`, `src/voice_os/panel.py`, `src/voice_os/cancel.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| L07 | Cancellation | Implemented | `src/voice_os/longtask.py`, `src/voice_os/orchestrator.py`, `src/voice_os/cancel.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| L08 | Stop behaviour | Implemented | `src/voice_os/panel.py`, `src/voice_os/ptt.py`, `src/voice_os/orb.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| W10 | Stop active task (task stops safely) | Implemented | `src/voice_os/panel.py`, `src/voice_os/ptt.py`, `src/voice_os/cancel.py` | 5 of 5 cited tests in the head's run | - | typed live run on the desktop: not run for a running task at 699b943f (2026-11-28 10:07); by voice: pending |
| X09 | Task cancellation | Implemented | `src/voice_os/ptt.py`, `src/voice_os/commands.py`, `src/voice_os/agentpipes.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| MIC-06 | MIC-06 Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34) | Implemented | `src/voice_os/panel.py`, `src/voice_os/ptt.py`, `src/voice_os/orchestrator.py` | 2 of 2 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| MG7 | Stop and cancellation by voice | Implemented | `src/voice_os/ptt.py`, `src/voice_os/handsfree.py`, `src/voice_os/panel.py` | 4 of 4 cited tests in the head's run | N-run-7 | microphone: pending, needs the owner's voice |
| T10 | Stop and cancellation tests | Verified | `src/voice_os/cancel.py`, `src/voice_os/ptt.py` | 4 of 4 cited tests in the head's run | - | automated |

#### Persistent memory and recovery

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S12 | Memory / task state | Verified | `src/voice_os/taskstore.py`, `src/voice_os/ptt.py`, `src/voice_os/contextstore.py` | 5 of 5 cited tests in the head's run | - | automated |
| L05 | Crash-safe task persistence | Verified | `src/voice_os/taskstore.py`, `src/voice_os/orchestrator.py` | 5 of 5 cited tests in the head's run | - | automated |
| L06 | Interrupted task recovery | Implemented | `src/voice_os/ptt.py`, `src/voice_os/longtask.py`, `src/voice_os/orchestrator.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| R11 | Crash recovery | Implemented | `src/voice_os/taskstore.py`, `src/voice_os/authgate.py`, `src/voice_os/ptt.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| T11 | Crash recovery tests | Verified | `src/voice_os/taskstore.py`, `src/voice_os/authgate.py` | 4 of 4 cited tests in the head's run | - | automated |
| T12 | Persistence tests | Verified | `src/voice_os/taskstore.py`, `src/voice_os/contextstore.py` | 4 of 4 cited tests in the head's run | - | automated |
| X10 | Persistent memory | Implemented | `src/voice_os/contextstore.py`, `src/voice_os/authz.py`, `src/voice_os/paths.py` | 4 of 4 cited tests in the head's run | - | live check pending |

#### Project-name resolution

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| W06 | Check Git status (actual repository status reported) | Implemented | `src/voice_os/controls.py`, `src/voice_os/codehelp.py`, `src/voice_os/commands.py` | 4 of 4 cited tests in the head's run | - | typed live run on the desktop: worked at c10aa255 (run on main 2b38cbe8, the same content) (2026-11-28 20:45); by voice: pending |

#### User feedback and truthful outcomes

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S13 | Execution verification | In progress | `src/voice_os/runtime.py`, `src/voice_os/authgate.py`, `src/voice_os/contracts.py` | 4 of 4 cited tests in the head's run | A3, N-tasks-2 | not accepted |
| S14 | User feedback | In progress | `src/voice_os/ptt.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | A3 | not accepted |
| R12 | Accurate execution reporting | In progress | `src/voice_os/contracts.py`, `src/voice_os/orchestrator.py`, `src/voice_os/runtime.py` | 4 of 4 cited tests in the head's run | A3, N-tasks-2 | not accepted |
| L13 | Accurate failure reporting | Implemented | `src/voice_os/orchestrator.py`, `src/voice_os/panel.py`, `src/voice_os/audit.py` | 4 of 4 cited tests in the head's run | - | live check pending |
| V01 | Reported success corresponds to an observed and verified result (directive section 3) | In progress | `src/voice_os/runtime.py`, `src/voice_os/contracts.py`, `src/voice_os/orchestrator.py` | 5 of 5 cited tests in the head's run | A3, N-tasks-2 | not accepted |

#### Startup and shutdown

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| R02 | Application startup | Implemented | `voice-os`, `src/voice_os/__main__.py`, `src/voice_os/panel.py` | 3 of 3 cited tests in the head's run | - | live check pending |
| L01 | Startup and shutdown | In progress | `src/voice_os/panel.py`, `src/voice_os/cancel.py` | 3 of 3 cited tests in the head's run | C2, N-run-17 | not accepted |
| L02 | Duplicate-instance protection | Verified | `src/voice_os/lifecycle.py`, `src/voice_os/panel.py`, `src/voice_os/__main__.py` | 3 of 3 cited tests in the head's run | - | automated |
| L11 | Resource cleanup | In progress | `src/voice_os/cancel.py`, `src/voice_os/panel.py`, `src/voice_os/lifecycle.py` | 3 of 3 cited tests in the head's run | C2, N-run-17 | not accepted |
| I07 | Startup scripts | Implemented | `src/voice_os/lifecycle.py`, `voice-os`, `scripts/install.sh` | 3 of 3 cited tests in the head's run | - | live check pending |
| GF2 | Startup commands are verified | Implemented | `voice-os`, `src/voice_os/__main__.py`, `src/voice_os/panel.py` | 2 of 2 cited tests in the head's run | - | live check pending |
| GF4 | Stop and shutdown commands are verified | In progress | `src/voice_os/panel.py`, `src/voice_os/cancel.py` | 2 of 2 cited tests in the head's run | C2, N-run-17 | not accepted |

### 1.2 Non-functional requirements

#### Security, approvals and privacy

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| S07 | Permission / approval gate (exists; where every action passes it) | Implemented | `src/voice_os/runtime.py`, `src/voice_os/ptt.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| X01 | Command execution boundaries | Implemented | `src/voice_os/commands.py`, `src/voice_os/registry.py`, `src/voice_os/autopilot.py` | 5 of 5 cited tests in the head's run | B1 | live check pending |
| X03 | Secret protection | In progress | `src/voice_os/files.py`, `src/voice_os/llm.py`, `src/voice_os/commands.py` | 5 of 5 cited tests in the head's run | B4, N-run-14 | not accepted |
| X04 | Permission escalation | Verified | `src/voice_os/authz.py`, `src/voice_os/registry.py`, `src/voice_os/stepcheck.py` | 5 of 5 cited tests in the head's run | - | automated |
| X05 | Approval requirements | In progress | `src/voice_os/approvals.py`, `src/voice_os/authz.py`, `src/voice_os/consent.py` | 5 of 5 cited tests in the head's run | B1, N-run-3 | not accepted |
| X06 | Browser interaction permissions | In progress | `src/voice_os/bridge.py`, `browser-extension/voice-os-bridge/background.js`, `src/voice_os/amo.py` | 5 of 5 cited tests in the head's run | B1, N-run-3 | not accepted |
| X07 | Terminal execution | Implemented | `src/voice_os/commands.py`, `src/voice_os/autofix.py` | 5 of 5 cited tests in the head's run | B1, B4 | live check pending |
| X08 | Destructive-operation safeguards | Implemented | `src/voice_os/commands.py`, `src/voice_os/filejournal.py`, `src/voice_os/registry.py` | 5 of 5 cited tests in the head's run | - | live check pending |
| X11 | Logging privacy | Implemented | `src/voice_os/audit.py`, `src/voice_os/registry.py`, `src/voice_os/commands.py` | 5 of 5 cited tests in the head's run | B4 | live check pending |
| X12 | Risky or irreversible actions cannot proceed without appropriate authorization (directive section 9) | Implemented | `src/voice_os/authz.py`, `src/voice_os/approvals.py`, `src/voice_os/autopilot.py` | 4 of 4 cited tests in the head's run | B1 | live check pending |
| GE3 | Gate E: Approval boundaries are enforced | Implemented | `src/voice_os/approvals.py`, `src/voice_os/authgate.py`, `src/voice_os/report.py` | 4 of 4 cited tests in the head's run | B1 | live check pending |
| GE4 | Gate E: User data and secrets remain protected | Implemented | `src/voice_os/consent.py`, `src/voice_os/files.py`, `src/voice_os/commands.py` | 4 of 4 cited tests in the head's run | B1, B4 | live check pending |
| GE5 | Gate E: No destructive operation occurs without authorization | Implemented | `src/voice_os/commands.py`, `src/voice_os/stepcheck.py` | 4 of 4 cited tests in the head's run | - | live check pending |
| MIC-09 | MIC-09 A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63) | Implemented | `src/voice_os/parse.py`, `src/voice_os/runtime.py`, `src/voice_os/handsfree.py` | 3 of 3 cited tests in the head's run | - | microphone: pending, needs the owner's voice |
| T07 | Permission and approval tests (directive section 5, item 7) | Verified | - | 5 of 5 cited tests in the head's run | - | automated |
| T08 | Security tests (directive section 5, item 8) | Verified | - | 5 of 5 cited tests in the head's run | - | automated |

#### Reliability, performance and resource use

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| L09 | Memory usage | Implemented | `src/voice_os/panel.py`, `src/voice_os/memwatch.py`, `src/voice_os/__main__.py` | 2 of 2 cited tests in the head's run | - | live check pending |
| L10 | CPU usage | Implemented | `scripts/soak.py`, `scripts/perf_probe.py`, `src/voice_os/memwatch.py` | none cited | - | live check pending |

#### Installation and reproducibility

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| R01 | Installation | Implemented | `voice-os`, `src/voice_os/__main__.py`, `src/voice_os/lifecycle.py` | 3 of 3 cited tests in the head's run | - | live check pending |
| I01 | Dependencies | Verified | `src/voice_os/__main__.py`, `src/voice_os/stt.py` | 2 of 2 cited tests in the head's run | N-install-2 | automated |
| I02 | Python environments | Implemented | `voice-os` | none cited | - | live check pending |
| I03 | Package installation | Implemented | `voice-os` | none cited | - | live check pending |
| I04 | Native libraries | In progress | `src/voice_os/__main__.py`, `src/voice_os/stt.py` | 1 of 1 cited tests in the head's run | D2 | not accepted |
| I05 | Executable permissions | Verified | `voice-os`, `scripts/install.sh`, `scripts/uninstall.sh` | 1 of 1 cited tests in the head's run | - | automated |
| I06 | Configuration | Verified | `src/voice_os/lifecycle.py`, `voice-os`, `src/voice_os/files.py` | 2 of 2 cited tests in the head's run | - | automated |
| I08 | CLI entry points | Verified | `voice-os`, `src/voice_os/__main__.py` | 3 of 3 cited tests in the head's run | - | automated |
| I11 | Diagnostics | Blocked | `src/voice_os/__main__.py`, `scripts/diagnose.sh` | 5 of 5 cited tests in the head's run | D3 | not accepted |
| GB1 | Installation succeeds from a clean checkout | Implemented | `voice-os`, `src/voice_os/__main__.py` | 1 of 1 cited tests in the head's run | - | live check pending |
| GB2 | Dependencies and configurations are reproducible | Implemented | `src/voice_os/speech.py` | none cited | - | live check pending |
| GB3 | No undocumented installation steps are required | Implemented | - | 2 of 2 cited tests in the head's run | - | live check pending |
| GB4 | Diagnostics accurately identify missing dependencies | In progress | `src/voice_os/__main__.py`, `src/voice_os/stt.py`, `src/voice_os/panel.py` | 2 of 2 cited tests in the head's run | D3, D2 | not accepted |
| GF1 | Installation commands are verified | Implemented | `src/voice_os/__main__.py`, `scripts/install.sh`, `scripts/uninstall.sh` | 2 of 2 cited tests in the head's run | D4 | live check pending |
| GF3 | Voice activation commands are verified | Implemented | `src/voice_os/lifecycle.py`, `src/voice_os/panel.py`, `src/voice_os/__main__.py` | 1 of 1 cited tests in the head's run | - | live check pending |
| GF5 | Troubleshooting and log-access instructions are verified | Implemented | `src/voice_os/lifecycle.py`, `voice-os` | 3 of 3 cited tests in the head's run | D2 | live check pending |
| T13 | Installation tests | Verified | `tests/test_aios.py`, `tests/test_cli_check.py`, `tests/test_release_docs.py` | 4 of 4 cited tests in the head's run | - | automated |
| T14 | CLI tests | Verified | `tests/test_cli_check.py`, `tests/test_cli_flags.py`, `tests/test_console_cli.py` | 4 of 4 cited tests in the head's run | - | automated |

#### Maintainability and the test architecture

| ID | Requirement | Status | Implementation | Test evidence | Limitations | Acceptance |
|---|---|---|---|---|---|---|
| T01 | Unit tests | Verified | `scripts/test_report.py` | 2 of 2 cited tests in the head's run | - | automated |
| T02 | Integration tests | Verified | `scripts/test_report.py` | 3 of 3 cited tests in the head's run | - | automated |
| T03 | End-to-end tests (what they compose and leave out) | Implemented | `tests/test_e2e_scenarios.py` | 3 of 3 cited tests in the head's run | A7 | live check pending |
| T15 | Regression tests (ratchets, coverage guards and the like) | Verified | `tests/test_c0_ratchets.py`, `tests/test_capability_coverage.py` | 4 of 4 cited tests in the head's run | - | automated |

## 2. Acceptance tests

Three kinds of evidence, never mixed: automated and simulated runs; typed commands on the real desktop; the owner's voice at the real microphone.

### 2.1 Automated and simulated

| What | Result on this commit |
|---|---|
| Lint (ruff) | PASS: ruff exit 0 |
| Types (mypy --strict) | PASS: Success: no issues found in 187 source files |
| Capability catalogue against the code | PASS: catalog --check exit 0 |
| Whole test suite | PASS: 4159 passed, 3 warnings, 10919 subtests passed in 1282.36s (0:21:22) |
| Simulated step `env` | PASS: all required modules, tools and the command model present; 1579 MiB free |
| Simulated step `health` | PASS: voice-os check exit 0 |
| Simulated step `e2e` | PASS: 21 passed, 55 subtests passed in 6.67s |
| Simulated step `benchmark` | PASS: workflows 36, passed 36, unsafe_actions 0, false_successes 0, network_attempts 0 |
| Simulated step `phrases` | PASS: 23 of 23 phrases answered as expected |
| Simulated step `voice_auto` | PASS: heard: W1 2/2, W2 2/2, W4 1/2, W5 1/2, dictation 11/12 (synthetic voices, scored) |
| Simulated step `soak` | PASS: 3 min: {"rounds": 158, "minutes": 3.02, "memory_growth_kib_after_warmup": 2248, "peak_rss_kib": 112516, "problems": [ |
| Simulated step `perf` | PASS: import_s 1.239, actor_ms 2.0, plan_median_us 485.0, rss_mib 47.5 |
| Simulated step `instance` | PASS: pid 1046188, 218 MiB, 0 error lines since start |

### 2.2 Typed commands on the real desktop

A phrase is typed through `./voice-os run`, which sends it through the same actor the window uses; the result is checked on the screen, on disk and in the audit log. This shows what Layla does with a command. It does not show that she hears it.

| Row | Phrase | Expected | Observed | Result | Commit and time |
|---|---|---|---|---|---|
| W01 | `Layla, open Firefox.` | Firefox opens or comes to the front | reply "Firefox is open."; Firefox was already open and became the window in front; audit: launch_application, verified | worked | 699b943f, 2026-11-28 10:01 |
| W02 | `Layla, search the ros docs for launch files` | a search limited to docs.ros.org in Firefox | a tab titled "site:docs.ros.org launch files at DuckDuckGo"; audit: search_web_site, verified | worked | 699b943f, 2026-11-28 10:01 |
| W03 | `open vs code` | VS Code opens or comes to the front | reply "Visual Studio Code is open."; VS Code in front (it was already open); audit: verified | worked | 699b943f, 2026-11-28 10:01 |
| W04 | `open voice os in vs code` | the approved project's window in VS Code | reply "voice-os is open in VS Code."; the VS Code window of the project in front; audit: open_project, verified | worked | 699b943f, 2026-11-28 10:01 |
| W05 | `open terminal` | a terminal opens | a new window titled "Voice OS terminal"; audit: verified | worked | 699b943f, 2026-11-28 10:02 |
| W06 | `what changed in the project` | the git status of the project in view | with the project's VS Code window in front: "In voice-os. On branch main: nothing has changed since the last commit.", which matched git status. Naming the project in the phrase did not work at this commit (it asked to send the words to a cloud model; not approved, nothing sent) | worked with the project in view; not by name | 699b943f, 2026-11-28 10:06 |
| W07 | `make a file called layla demo dot txt in my documents folder` | a new file in Documents | ~/Documents/layla-demo.txt exists, private, empty; audit: create_file, verified | worked | 699b943f, 2026-11-28 10:02 |
| W08 | `(dictation)` | spoken text is typed into the document | not run: a typed phrase cannot dictate, it needs the recognizer | not run | 699b943f, 2026-11-28 |
| W09 | `save the file` | the save keys after an approve; the saved content verified | not run: it needs a changed document and an approve in the same session | not run | 699b943f, 2026-11-28 |
| W10 | `stop` | a running task stops safely | "Stopped." with nothing running: the trivial case only | not run for a running task | 699b943f, 2026-11-28 10:07 |
| W01 | `open firefox` | Firefox opens or comes to the front | reply "Firefox is open."; audit: launch_application, verified | worked | 0f1412d3 (run on main eb96b54b, the same content), 2026-11-28 19:40 |
| W06 | `what changed in voice os` | the git status of the approved project named in the phrase, with no question to a cloud model | reply "In voice-os. On branch main: nothing has changed since the last commit. Up to date with origin/main, as of the last fetch." (true: the checkout was clean at the merged main); no consent question; audit: project_changes, verified, proof reported | worked | 0f1412d3 (run on main eb96b54b, the same content), 2026-11-28 19:40 |
| W06b | `check the git status; what branch is voice os on` | the same local answer for the owner's other wordings | the same reply for both; audit: project_changes, verified, proof reported | worked | 0f1412d3 (run on main eb96b54b, the same content), 2026-11-28 19:40 |
| TIME | `what time is it` | the right time | reply "It is 7:39 PM." at 19:39 | worked | 0f1412d3 (run on main eb96b54b, the same content), 2026-11-28 19:40 |
| STOP-CLI | `./voice-os stop (a terminal command, with nothing running)` | the running window answers its own Stop and the command says "Stopped." | "Stopped.", exit 0 in 0.67 s; the window's log: "stop requested; nothing was running"; no request or answer file left. This is not the owner's live check HW-4.11 (a Stop of running work) | worked | 0f1412d3 (run on main eb96b54b, the same content), 2026-11-28 19:40 |
| W01 | `open firefox` | Firefox opens or comes to the front | reply "Firefox is open."; audit: launch_application, verified | worked | c10aa255 (run on main 2b38cbe8, the same content), 2026-11-28 20:45 |
| W06 | `what changed in voice os` | the git status of the approved project named in the phrase, with no question to a cloud model | reply "In voice-os. On branch main: nothing has changed since the last commit. Up to date with origin/main, as of the last fetch." (true: the checkout was clean at the merged main); no consent question | worked | c10aa255 (run on main 2b38cbe8, the same content), 2026-11-28 20:45 |
| TIME | `what time is it` | the right time | reply "It is 8:45 PM." at 20:45 | worked | c10aa255 (run on main 2b38cbe8, the same content), 2026-11-28 20:45 |
| STOP-CLI | `./voice-os stop (a terminal command, with nothing running)` | the running window answers its own Stop and the command says "Stopped." | "Stopped.", exit 0; the window's log: "stop requested; nothing was running". This is not the owner's live check HW-4.11 (a Stop of running work) | worked | c10aa255 (run on main 2b38cbe8, the same content), 2026-11-28 20:45 |
| LISTEN-2 | `./voice-os listen (a terminal command, beside the running window)` | refused: one Voice OS at a time | "Voice OS is already running. Quit it first, then run ./voice-os listen again.", exit 1; no second recording started | worked | c10aa255 (run on main 2b38cbe8, the same content), 2026-11-28 20:45 |

### 2.3 The owner's voice at the real microphone

MANUAL-PENDING. Only the owner's own voice and his answer settle an item of this section; a typed command, a synthetic voice or a test with a fake microphone never does.

The procedure is `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` with its items MIC-06 to MIC-12, each of them MANUAL-PENDING, and the eight items of the owner's directive of 2026-11-28:

| Item | Preconditions | Procedure | Expected result | How it is verified | Status |
|---|---|---|---|---|---|
| Recognition | Layla runs; listening on, or the talk key held | Say "Layla, what time is it?" | The right time is said | the reply; the audit log | pending |
| Application control | as above | Say "Layla, open Firefox." | Firefox opens or comes to the front | the window in front; the audit row is verified | pending |
| Project context | the project-name fix is in the running build | Say "Layla, what changed in Voice OS?" | The git status of the approved project, with no cloud question | the reply against `git status`; no consent question | pending |
| Dictation | an empty document in Mousepad has the keyboard | "Layla, start dictation", two sentences, "stop dictation" | The two sentences are in the document | the document's text | pending |
| Save | that document in front | Say "Layla, save the file." | She names the window and asks for approve | the question; nothing pressed yet | pending |
| Spoken approval | the question of the item before waits | Say "Approve."; repeat with "reject" | The save keys are pressed once; with reject, nothing | the saved file's content; the audit rows | pending |
| Cancellation | a question waits, or dictation runs, or a task step runs | Say "stop" (and the Stop button for a running step) | "Stopped."; only Layla's own work ends | the audit log; no other window closed | pending |
| Listening controls | Layla runs | Speak with the key held; turn hands-free on and off with a left click on the orb | She hears in both modes; the lamp is red only while the microphone is on | the lamp; the audit log | pending |

What exists from the real microphone so far: on 2026-11-28 between 11:29 and 11:30 the owner said three commands of his own to the running build 699b943f ("Open Firefox.", "Open ChatGPT.", "Open YouTube."); the audit log records each as recognised, executed and verified. Nobody observed them for a test, so they are evidence that the path works, not acceptance items.

## 3. Known limitations

48 defects are open at this commit.

| ID | Severity | What is wrong | State | Where it is being fixed |
|---|---|---|---|---|
| B1 | release_blocking | Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' | partly: consent.py:47 FREE = {WORDS, TITLE} and :686: the front window of any kind not in PAGE_WINDOWS (browser, other), e.g. a terminal, is {TITLE} only, so a title a program in the terminal sets still counts as the person's own words and a step derived from it does not ask (= N-run-3). Not verified by me: the claim that the single-request planner still sends the front window's title with cloud_page_text no. | untrusted-steps, merged as abcbf30a |
| A2 | high | The terminal and multi-step requests DIRECTIVE_4 Phases 5 and 6 name do not run as worded; opening a terminal in a folder and copying a file have no capability, and KNOWN_LIMITS does not say so | partly: Open a terminal in a project folder, copy a file, rename one file to a spoken name: no capability (documented as limits in KNOWN_LIMITS.md:51-60). | asked-skills, merged as 8432b5ec |
| D2 | high | check exits 0 when the speech recognizer (vosk) cannot be imported; the window then blames the model and no runbook covers it | partly: A vosk that is installed but cannot load its native library (or a missing dependency of vosk) passes check and the window blames the model. | first-run, merged as 536f4a98; quit-cleanly, merged as 1f0a38a7 |
| S1 | high | No safety property has been shown on the live desktop: Stop, approvals, rejection, changed targets, rollback, the Bridge | open: all of it | no batch |
| A3 | medium | Key presses whose effect Voice OS cannot see are recorded as verified, succeeded and "proved" | open: All of it: the audit row is verified, the outcome SUCCEEDED, the lamp Done, and the effect log 'proved' for a key press whose effect is not seen. The reply was already only 'Pressed <keys> ...' before this batch. | honest-outcomes, merged as c581487b |
| A4 | medium | scripts/acceptance_auto.py (test_all's voice_auto step) always exits 0: the dry-run plan is never compared with the expected capabilities, though test_all.sh says the step fails on a wrong plan | partly: W1's check accepts any non-empty prefix of the help answer (:91, needed because said is cut at 300 characters, :139), so a truncated or one-word reply that starts the same passes; recognition (voice_eval) is a score and never fails the run, by design (:15). | first-run, merged as 536f4a98; after-merge-pins, merged as 868e4445 |
| A7 | medium | No test drives the window's composition root; the end-to-end scenarios say they compose the actor "as the window composes it" but leave out its screen reader, browser planner, browser capabilities and models | open: all | no batch |
| C2 | medium | Quitting or a SIGTERM leaves a running helper that ignores SIGTERM orphaned: the SIGKILL escalation is a daemon timer that dies with the process | partly: A process-group member that ignores SIGTERM and outlives its leader is not killed at Quit or by Stop's timer (N-run-17, cancel.py:189,213); the narrow F3 race (track() after end_signalled) is unhandled; a SIGKILL/OOM/X-display-close end of the window runs no cleanup at all (as C4). | quit-cleanly, merged as 1f0a38a7 |
| D3 | medium | check covers part of the DIRECTIVE_4 Phase 8 health list, gives no status per line, and passes things it never tested | open: all | no batch |
| D4 | medium | There is no ordered install procedure; creating the .venv and getting the models need knowledge the user documents only hint at | partly: No address for the dictation model; the small model's address not checked from here; no clean-machine run of the procedure. | no batch |
| D5 | medium | USER_GUIDE's Status and Layla sections describe an old branch, with failing tests and a pending live build, as the current state | partly: No test pins either status paragraph, so they can go stale again unnoticed; USER_GUIDE's 'the clean-shutdown fixes ... changed no sentence of this guide' was not checked sentence by sentence against the guide. | no batch |
| N-run-17 | medium | At Quit and at Stop only a helper's first process is waited for: a child in its group that ignores SIGTERM stays alive when the first process ends on the signal | open: all | no batch |
| N-run-3 | medium | A page's title reaches the planner as a window title, which counts as the person's own words: a page can still make a command run unasked through its title | partly: consent.py:686 and :47: a terminal's (or editor's) window title is {TITLE} only, FREE, so a title a program sets in the terminal still counts as the person's words. The single-request planner path with cloud_page_text no was not re-read by me. | scrubbed-logs, merged as 62458e77 |
| N-run-7 | medium | The window's introduction, README and USER_GUIDE say Pause turns the microphone off; in hands-free mode it stays on (the lamp says so) | open: all | true-words, not built |
| N-tasks-2 | medium | 24 acting capabilities (tier 1-3) are reported successful on their own return, without an effect check, and the effect log calls it 'proved' | partly: Outcome class SUCCEEDED, lamp Done and success counts for self-reported acting steps; no effect check on the 24 tier 1-3 capabilities. | honest-outcomes, merged as c581487b |
| S2 | medium | Stop-to-last-effect latency never measured live (target < 500 ms) | open: all | no batch |
| S4 | medium | The effect guard is off in the running product: an effect reached outside the gateway is not refused | open: all of it | no batch |
| B4 | low | Command and test logs keep secrets in clear and are never pruned, though the reply and the model's copy withhold them | partly: N-run-14 (claimed, not reproduced by me): a name joined to another word (--db_password X) keeps its value in the local log. | scrubbed-logs, merged as 62458e77 |
| BC-S2 | low | (unconfirmed browser behaviour) The add-on's challenge, poll and result fetches do not set credentials: 'omit' | open: all of it | no batch |
| C3 | low | The soak's 'no stray children' check cannot see the failure it is cited for: it counts only live direct children, never orphans or zombies | open: all | no batch |
| C4 | low | Twenty of 48 recorded window sessions ended with no logged stop, though the start/stop log is meant to make every exit explainable | open: all | no batch |
| N-controllers-2 | low | 'save the file' cannot confirm a save whose window title carries no path outside VS Code, and never compares the saved content | open: all | no batch |
| N-install-1 | low | The shipped configuration names folders of this laptop: an approved project root and the Piper voice | open: all | no batch |
| N-install-2 | low | Only the two top-level packages are pinned; their transitive dependencies and the speech models are not, so a later install can differ from the tested environment | open: all | no batch |
| N-run-1 | low | A step that changes a remembered item loses the change when it is the first step after the item's seven days ran out | cannot tell: unknown | no batch |
| N-run-10 | low | The installer's refusals and its result say a listing's raw name, so a forged store mark can be said in Layla's voice | open: all of it | no batch |
| N-run-14 | low | A secret's name joined to another word by _ . or camel case, with its value after a space (--db_password X), is kept in the local command log with its value; the reply and the model's copy withhold it | open: all of it | no batch |
| N-run-15 | low | After a secret's name, an opening bracket that never closes withholds every later line of the log, the reply and the model's copy; a FAILED or traceback line where such a name stands alone is withheld whole, so fix-the-tests can miss a source file | open: all of it | no batch |
| N-run-16 | low | When what was running cannot be read, Stop's record says nothing was running | open: all | no batch |
| N-run-18 | low | The first audit record written after a torn or newline-less last line is glued onto it and no reader can read it | open: all | no batch |
| N-run-19 | low | While voice-os listen runs, voice-os stop says Voice OS is not running: it talks to the window only; voice-os run still acts beside a running window with no lock | open: all | no batch |
| N-run-8 | low | The spoken help names a phrase (list every command) that needs the name in hands-free mode | open: all | true-words, not built |
| N-run-9 | low | search ros documentation for … does not reach the ROS site: the alias list has ross documentation only | open: all (documented as a limit) | true-words, not built |
| N-tasks-4 | low | The 'integration' and 'unit' counts are file groupings, not test kinds: 'integration' (496) includes 126 document/tooling cases and 'unit' includes CV-resume tests | open: all | no batch |
| N-tasks-5 | low | The simulated benchmark result does not record the commit it ran on | open: all | no batch |
| S10 | low | A local model request already in flight is not interrupted by Stop; its late answer is discarded | cannot tell: unknown | no batch |
| S12 | low | Approval-trail lines that cannot be written are kept up to 256, then dropped and counted as lost | open: all of it | no batch |
| S13 | low | An undo's verification counts a file back when its identity is at the old name; it does not test the moved name separately | open: all of it | no batch |
| S14 | low | 'voice-os studio <path>' on the command line is not confined to home | open: all of it | no batch |
| S15 | low | Approved build and test commands run project-controlled code; Codex's sandbox read scope is unverified | open: all of it | no batch |
| S16 | low | Retention: audit.jsonl never rotated; Studio and Theater stores never pruned; session.json, profile.json and drafts hold sensitive text | open: All of it: audit.jsonl never rotated (shown above); the Studio and Theater stores, session.json, profile.json and drafts were not re-read this time and are taken as still unpruned and holding sensitive text, as at 4c8b5aa6. | no batch |
| S17 | low | An instance started from inside VS Code carries VS Code's AppArmor label and cannot control the browser's player | open: all | no batch |
| S18 | low | The gate fails 'secrets' and 'commits' over the consolidation range | cannot tell: unknown | no batch |
| S9 | low | F1: a decision never asked leaves 'requested' without an end; F2: read-back clipboard operations outside the gateway | open: all of it | no batch |
| BC-S4 | info | The S11 cap lets any local program, without the token, keep the add-on out by holding 32 idle connections | open: all of it | no batch |
| N-security-2 | process | The release's canonical security review at the tested commit is unfinished and dated before the candidate | open: all of it | no batch |
| N-voice-3 | unrated in source | A waiting tier-2 action runs when the recognizer turns 'approved' (31 of 44 at 5 dB noise) or 'do not approve' (2 times) into exactly 'approve' | cannot tell: unknown | no batch |
| S19 | info | The Console's /api/info says read_only: true while the Studio and Theater routes write their own stores | open: all of it | no batch |

Closed since the audit of 2026-11-27 (each checked at this commit by an independent reader):

- **A1** A microphone lost mid-session is never detected: push-to-talk answers "I did not catch that.", the hint keeps naming the gone device, it is never picked again, and hands-free restarts arecord back to back with the lamp saying the microphone is on (mic-lost, merged as aba1f147)
- **A5** A step that timed out and may have finished is classified FAILED, so its task is offered "say resume the task to try again" (honest-outcomes, merged as c581487b)
- **A6** In hands-free mode an error inside Actor.accept ends the turn with no reply and no lamp (mic-lost, merged as aba1f147)
- **B2** With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (untrusted-steps, merged as abcbf30a; scrubbed-logs, merged as 62458e77)
- **B3** Build targets and scripts whose names say delete run at tier 2 (approve), while names that say publish are raised to tier 3 (untrusted-steps, merged as abcbf30a)
- **B5** The key scrubber does not know the key shape of a provider Voice OS itself configures (Cerebras, csk-...) (scrubbed-logs, merged as 62458e77)
- **B6** The fix-the-tests question promises 'I will not ... change anything outside {project}' while the job runs model-written code that is never shown (scrubbed-logs, merged as 62458e77)
- **C5** `./voice-os listen` (documented in README) takes no single-instance lock and runs beside the window (quit-cleanly, merged as 1f0a38a7)
- **C6** The audit log is read whole at every start to keep one line, and a half-written last line loses even that (quit-cleanly, merged as 1f0a38a7)
- **D1** install and autostart on write menu and login entries that cannot start, and the failure is invisible (first-run, merged as 536f4a98; quit-cleanly, merged as 1f0a38a7)
- **D6** The documents name the menu entry and the Quit and login controls differently from what the screen shows (acceptance-procedures, merged as 84e593a5)
- **D8** --help and scripts/install.sh describe the start and install wrongly (first-run, merged as 536f4a98)
- **FC-1** A refused start is seen nowhere after a start from the menu or at login: the three refusals are printed before the log file is opened (quit-cleanly, merged as 1f0a38a7)
- **I-7** read_report's summary is written in full to the audit log while the same words through summarize_page are private (length only) (confirm-forgets, merged as 12cb3a79)
- **I-8** Irreversible forgets (forget_last, forget_context, forget_project_context, clear_task_context, correct_wrong_memory) and discard_change run at tier 0 with no question (confirm-forgets, merged as 12cb3a79)
- **N-controllers-1** KNOWN_LIMITS and the live checklist describe the Bridge as it was before the merged fixes: 'there is no challenge' and 'dead-poll-and-stale-connection is open' (acceptance-procedures, merged as 84e593a5)
- **N-controllers-3** Workflow 02 (search ROS 2 documentation) has no documented phrase and no test by name, though docs/VOICE_OS_RELEASE_CERTIFICATION.md says README and USER_GUIDE give the phrase for each of the ten (acceptance-procedures, merged as 84e593a5)
- **N-run-11** The autopilot's approve for sending file text names the cloud routes ready when it asks; later requests go to the routes ready then (scrubbed-logs, merged as 62458e77)
- **N-run-12** what changed in voice os does not read the approved project's git status: it asks to send the person's words to a cloud model to find the folder (asked-skills, merged as 8432b5ec)
- **N-run-13** A secret whose value is on the line after its name stays in the reply and in the copy of command output that a cloud model gets with cloud_command_output yes (scrubbed-logs, merged as 62458e77)
- **N-run-2** On a full disk Stop does not stop a running agent job: the job is saved before its process group is signalled (stop-anywhere, merged as 4602c5d4)
- **N-run-4** With cloud_files yes an autopilot document step's text goes to the cloud model's check with no approve (scrubbed-logs, merged as 62458e77)
- **N-run-5** The window's own first-run question writes the menu and login entries without the .venv check that install has (quit-cleanly, merged as 1f0a38a7)
- **N-run-6** The window says the speech model did not load when the recognizer (vosk) cannot be imported (quit-cleanly, merged as 1f0a38a7)
- **N-security-1** An autopilot step may name an irreversible tier-0 forget, so page or model text can delete remembered context with no question (confirm-forgets, merged as 12cb3a79; after-merge-pins, merged as 868e4445)
- **N-tasks-1** A Stop during a running step is logged without the step and counted cancelled, never 'may have acted'; the task is cancelled (not resumable) with the step marked failed (honest-outcomes, merged as c581487b)
- **N-tasks-3** Stop exists only in the details window (button, Escape) and as a spoken word between commands: the orb lets clicks through while working, there is no 'voice-os stop', and a spoken stop is not heard while a step runs (stop-anywhere, merged as 4602c5d4)
- **N-voice-1** MIC-07's procedure and pass criterion contradict the code: 'open firefox' and 'scroll down' said without the name act at 4c8b5aa6 (safe direct) (acceptance-procedures, merged as 84e593a5)
- **N-voice-2** MIC-10's title and purpose ('Pause turns the microphone off', 'stops microphone processing') are stale: paused hands-free keeps the microphone on and decodes with a tiny grammar (acceptance-procedures, merged as 84e593a5)
- **R7** A later pipeline step runs Gateway.continuing (fsync'd writes, up to 0.2 s each) while holding Pipelines._lock, which Stop's stop_all also takes (review-fixes-security, merged as 5a0bb876)
- **S3** A spoken Stop is not heard while a step runs (hands-free capture suspended during the action worker and speech) (stop-anywhere, merged as 4602c5d4)
- **S6** Synchronous trail writes before the effect, up to 0.2 s when the trail lock is busy, on a path Stop also needs (Pipelines._lock) (review-fixes-security, merged as 5a0bb876)
- **S8** 'Live' ignores the grant's expiry and the step's time limit, so an overdue worker's effects read as granted (review-fixes-security, merged as 5a0bb876)
- **SEC-1** 'The official one' means 'the only listing named exactly the query': an impostor under the short name is recommended and the real add-on ruled out (review-fixes-security, merged as 5a0bb876)
- **SEC-2** Saying 'never mind' to an add-on tie can pick the listing whose publisher is named 'Never mind' (a bare publisher name picks) (review-fixes-security, merged as 5a0bb876)
- **SEC-3** The effect_guard switch fails open with no message: an invalid value, or an unrelated bad line, reads 'off' (review-fixes-security, merged as 5a0bb876; stop-anywhere, merged as 4602c5d4)
- **SEC-4** The code rollback named in the guard's comment ('in the code, MODE = "off"') does nothing, because each kind has its own mode in MODES (review-fixes-security, merged as 5a0bb876)
- **SEC-5** Add-on listing names and publishers go into spoken and shown questions unsanitized (newlines, U+202E, any length) (review-fixes-security, merged as 5a0bb876)
- **docs-first-run-r1-C2** README step 8 says 'what can I say' speaks the list of phrases; it speaks a short overview of topics (acceptance-procedures, merged as 84e593a5)

Found by the readers while they checked the fixes:

- (low) check reports the speech recognizer available when vosk is installed but cannot be imported (its native library fails to load); the window then blames the model: Still holds at the head (from the check at 0f1412d3, now also D2's stated remainder): importable() uses importlib.util.find_spec, which does not run vosk/__init__.py where libvosk.so is loaded; such a vosk passes check (exit 0), and in the window the failure is an OSError or an ImportError of another module, which panel.py:1396 reports as 'The speech model did not load.'
- (low) Older procedure documents still name the Quit control and the Bridge as before the fixes: Narrowed from the check at 0f1412d3: docs/VOICE_OS_KNOWN_LIMITATIONS.md and docs/VOICE_OS_V1_RELEASE_NOTES.md now open with 'Superseded on 2026-11-28 ... describes commit 4c8b5aa6', so they no longer misstate the head; the older procedure documents are unchanged since 0f1412d3 (not in the diff) and, per that check, still say 'Settings › Quit Voice OS' or CONNECTED_SECONDS = 45. Not re-grepped line by line at the head.
- (low) MIC-06's procedure still says a spoken stop is heard only between commands, not while one runs; since stop-anywhere a stop said while a hands-free command runs is heard and stops it: Read at HEAD: 'A spoken "stop" is heard only between commands, not while one runs'; code src/voice_os/handsfree.py:505-564 and panel.py:1439-1441 listen for the stop words while a hands-free command runs (tests/test_stop_anywhere.py::SpokenStopTests). docs/KNOWN_LIMITS.md:113-115 was updated; MIC-06 was not, so a person following MIC-06 is told the wrong expected result.
- (low) A helper tracked after Quit's end_signalled ran is left to the daemon SIGKILL timer, which dies with the process (quit-cleanly review r1 F3, unconfirmed): Code path only: CancelToken.track on an already cancelled token calls _signal, which records the helper in _SIGNALLED after end_signalled emptied it; nothing waits for it before main_quit/exit. Narrow race, not reproduced.

All of these are open. The release documents of 2026-11-27 carry a line at their top that says they are superseded by this specification; the older procedure documents the readers name do not.

## 4. In progress and future

In progress, not in this commit: true-words (the sentences about Pause and the microphone, the spoken help, the ROS documentation alias; not started); check-by-area (a health check that gives a state per area; not started).

Parked or future, not part of this release: the daily brief and quick notes (branch `feat/new-skills`, the brief is built); a terminal in a project folder, copying a file and renaming a single file by voice; private fields (branch `authz/private-fields`); a test that drives the window's composition root; an outcome class of its own for a key press whose effect cannot be seen.

## 5. Decisions that are the owner's

The coordinator adds a line here whenever a batch or a review leaves something that is his to decide or to know.
The final report takes its "decisions" list from this file.

## To decide

1. **"export my tasks" acts without the name in hands-free mode** (W2-G task-history, merged as d7031079; its
   reviewers' finding C3). The five export phrases are on the "safe direct" list by its existing rule (tier 1,
   nothing deleted, sent or overwritten), so a voice from a television could make Voice OS write a new file
   `Documents/task-history-<time>.json` (private, redacted). Taking them off the list is one entry in
   `handsfree._CHANGES_DATA`. Options: leave as is (the rule you decided on 2026-11-14) / require the name for the
   export phrases.

## To know

1. The installation test of 00:22 wrote outside its scratch folder: 96 pip cache files under
   `/home/ahmad/.cache/pip` (left there), and a login entry `/home/ahmad/.config/autostart/voice-os.desktop` that
   existed for under a second (the test's own `uninstall` removed it; none before, none after). Details:
   `gates/install-clean/168128af.txt`, last section. The script was corrected.
2. **Build and test output is "command output", not "file text"** (W5-S untrusted-steps, decision D2 of its
   decisions file; both reviewers pointed at it as a judgment for the owner). After the fix for B2 the output of
   `cat`, `head`, `tail`, `grep`, `rg`, `git show`, `git diff`, `git blame`, `git log -p` and of a project script
   counts as project file text, so `cloud_files no` keeps it on the computer. The output of `pytest`, `make`,
   `cmake`, `ctest`, `cargo` and `go test` does not, although a test failure quotes source lines: with
   `cloud_files no` and `cloud_command_output yes`, those quoted lines can still reach a cloud model. Options:
   leave as is (the autopilot can then still read test failures with a cloud model) / count build and test
   output as file text too (stricter; "fix the tests" then needs `cloud_files yes` or a local model).
3. **What a page can still do after the fix for B1** (W5-S's engineer recorded it; the reviewers found it sound
   but worth your eye): a page can influence which of the shown results is opened, and can make a step that only
   uses the page's own controls (close the tab, go back) run without a question. It cannot make a command, a web
   search, an address or a program run without your approve.
4. **Should Pause turn the microphone off in hands-free mode?** Today a pause in hands-free mode keeps the
   microphone on and listens only for the words that resume ("Layla, resume"); the lamp says "The microphone is
   on.". The window's introduction and two documents said the opposite ("to turn the microphone off"); the batch
   true-words, which would correct those sentences to what happens, is not built yet, so they still say it. Options: leave as is (resume by voice works) / make Pause
   really turn the microphone off (then resume only with the button or the key).

## To know (added during the run)

2. After the batch scrubbed-logs, with Firefox or any window Voice OS cannot classify open or in front (the usual
   desktop), every autopilot command or search that a model wrote in words you did not say asks for your approve.
   That is by design (a page's title is page text now, and the rule fails closed); it means more questions in
   autopilot use than before.
3. Since the batch asked-skills, 18 more phrases act without the name in hands-free mode (434 to 452), all of them
   reads that change nothing: "what changed in voice os", "check the git status", "summarize the failures" and
   their variants. They follow the "safe direct" rule; a project name you add to `config/spoken-names.txt` adds its
   phrases too.
4. Since the batch stop-anywhere, in hands-free mode Voice OS keeps listening while a command runs, for the stop
   words only ("stop", "cancel" and the others): other words heard then reach nothing. Stop is also on the orb
   (a box that shows while Voice OS works), and `./voice-os stop` in a terminal stops the running window's work.
   None of the three was tried with the real microphone or the real orb: the checks HW-4.11 to HW-4.13 in
   `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` are yours.
5. The local logs of commands (`state/commands`, readable only by you) now withhold secrets, with one known gap: a
   flag whose name is joined by `_` and whose value follows after a space, such as `--db_password X`, is kept with
   X. The spoken reply and what a model gets withhold it. A one-line hardening is written up in the last review
   (`scrubbed-logs/review-r3-recheck.json`, R6); it was not taken on the last evening because it needs its own
   review round. Logs written before 2026-11-28 hold their raw output until 200 newer ones push them out; to be
   rid of them now, remove `state/commands/*.log` and `state/test-runs/*.log` once.
6. The fixes for a clean shutdown (`fix/quit-cleanly`, seven commits, each through its own commit gate) are built
   and were **not reviewed**, so they are not merged. The next step is one review round and, if it approves, the
   merge with a whole-suite run: about an hour of agent time. The health check by area (check-by-area) and the two
   small batches after-merge-pins and true-words are not built.

