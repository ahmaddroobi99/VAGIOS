# System overview

Voice OS is the working start of AIOS: a voice layer that runs as one ordinary
user process on a Linux X11 desktop. It turns a held-button utterance into
either typed text or one allowlisted, permission-checked, verified desktop
action. It does not replace any part of Linux. The target design is in
[`docs/history/AIOS_FULL_SYSTEM_DESIGN.md`](../history/AIOS_FULL_SYSTEM_DESIGN.md); these pages
describe what the code in `src/voice_os/` does today and where it falls short.

Status words used on every page:

| Word | Meaning |
|---|---|
| **Built, live** | In the code, unit-tested, and run on the real desktop with phrases sent to the engine (no microphone) |
| **Built** | In the code and unit-tested with fakes |
| **Partial** | Some of the requirement is built; the gap is named |
| **Planned** | Not in the code |
| **Mic: not tested** | No real-microphone acceptance yet; `scripts/acceptance_guide.py` records it |

Baseline checked 2026-10-30 on commit `90ec3d5`: 277 tests passed, as
reported. With this work: `pytest` 296 passed (74 subtests); `mypy --strict
src/` 210 errors in 24 files (44 checked), none in the newer modules. Microphone acceptance: only “Open Firefox” and
“Open YouTube” were heard from the real microphone (audit log, 12:03 PDT).
Everything else is **Mic: not tested**.

## The loop as built

```mermaid
flowchart LR
  MIC[Hold to talk\npanel.py] --> ASR[Vosk small model\nstt.py, decode_hold]
  ASR --> ACT[Actor.accept\nptt.py]
  ACT -->|dictating| DICT[FieldDictation / Writer\nproof + read-back]
  ACT -->|several commands| AGENT[split_steps\nagent.py]
  AGENT --> ACT
  ACT -->|one command| PLAN[plan\nruntime.py + parse/controls]
  PLAN --> GATE[policy.gate\ntier from registry]
  GATE -->|allow| RUN[Capability.run\nregistry.py]
  GATE -->|confirm| WAIT[pending approval\n15 s]
  WAIT -->|approve / approve submit| RUN
  RUN --> VER[Capability.verify]
  VER --> AUD[(state/audit.jsonl)]
  DICT --> AUD
  VER --> SAY[Spoken reply\nspeech.py, Piper]
```

`OBSERVE → UNDERSTAND → PLAN → AUTHORIZE → ACT → VERIFY → RECORD → RESPOND`
maps onto this as: observe (`window_in_use`, OCR, titles, MPRIS), understand
(`parse`, `controls`, `agent.split_steps`), plan (`runtime.plan` → `Task`),
authorize (`policy.gate`), act (`Capability.run`), verify (`Capability.verify`),
record (`AuditLog`), respond (`speech.speak`, the window).

## Layer map

| Layer | What exists | Modules | Status |
|---|---|---|---|
| L00 Hardware | i3-N305, 7.4 GiB RAM, 3.7 GiB swap, DMIC | — | Measured in docs/ENV.md |
| L01 Linux integration | X11 via xdotool, xprop, wmctrl, xclip; MPRIS and wpctl; AT-SPI | `desktop.py`, `media.py`, `a11y.py`, `lifecycle.py` | Built, live (X11 only) |
| L02 Input | Push-to-talk capture, Vosk grammar + free passes, punctuation words | `listen.py`, `stt.py`, `panel.decode_hold`, `text.py` | Built; Mic: not tested beyond two commands |
| L03 Perception | Window under Voice OS, titles, Tesseract OCR, find-bar strip, VS Code focus (when exposed), Screen line and screen report | `dictation.window_in_use`, `screen.py`, `browse.py`, `pagecontrol.py`, `a11y.focused_in`, `contracts.observe` | Partial: no DOM; OCR sees only the visible window |
| L04 Intelligence | Deterministic parsing and a rule-based step splitter; a local Qwen3 0.6B (or Claude when named) only for read-only project explanations | `parse.py`, `controls.py`, `agent.py`, `files.py`, `assistant.py` | Partial: no model planner; the model never chooses actions |
| L05 Orchestration | One task per command, sequential steps, stop on first bad outcome | `runtime.py`, `task.py`, `ptt._run_steps`, `contracts.py` | Partial: nothing durable across restart |
| L06 Security | Allowlisted registry, tiers in code, approval with echo phrase, refusals | `registry.py`, `policy.py`, `runtime.py` | Built; approvals live in three places |
| L07 Execution | 36 registered capabilities; window control; field dictation; Mousepad writer | `registry.py`, `windows.py`, `browse.py`, `pagecontrol.py`, `apps.py`, `dictation.py`, `writing.py` | Built, live |
| L08 Verification | Per-capability `verify`; marker and read-back proofs; outcomes | `registry.py`, `dictation.py`, `contracts.py` | Built, live |
| L09 Observability | Audit log, start/stop reasons, memory log, other runtimes, `./voice-os hear` | `audit.py`, `panel._life`, `memwatch.py`, `listen.hearing_report` | Built |
| L10 Context | Site mode, last field, approved roots, GitHub owner | `ptt.Actor`, `config/*.txt`, `session.py` | Partial: in memory; no project registry |
| L11 Experience | GTK window: lamp, heard, plan, approval, last, mode; spoken replies; Stop | `panel.py`, `speech.py` | Built; no dashboard of tasks or resources |

## Requirements as they stand

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| FR-001 | Microphone with visible state | Built; Mic: not tested | Hold to talk, or hands-free (lamp red while the microphone is open); MANUAL-ACCEPTANCE 18, 34 |
| FR-002 | Transcription good enough for commands | Partial | `scripts/voice_eval.py`: synthetic voices 197/204 commands; no real-voice corpus |
| FR-003 | Command / navigation / dictation / agent modes | Built | `Actor.mode_line`; dictated words are typed, never run (test_dictation) |
| FR-004 | Find the app and focused target | Partial | Window and app class: built, live. Focused field: proven by marker, not observed. VS Code focus only with accessibility on |
| FR-005 | Deterministic desktop actions | Partial | Open/focus apps, tabs, scroll, media, volume, maximize/minimize/restore/close: built, live. Clicking a visible control, copy/paste, menus: planned |
| FR-006 | Edit only verified targets | Built, live | Marker proof, per-phrase window/title check, terminals refused |
| FR-007 | Page structure by safest interface | Partial | OCR and keys only; snap Firefox has no accessibility here; no DOM |
| FR-008 | Multi-step with per-step verification | Built, live | `agent.split_steps`, `ptt._run_steps`, outcomes from `contracts` |
| FR-009 | Approval before consequential changes | Built | Tier 3 needs “approve submit”; 15 s expiry; one use |
| FR-010 | Reliable stop | Built | Stop word, Stop button and Escape share `Actor.halt()`; cancel token kills the worker group |
| FR-011 | Persist safe task state | Planned | Only the Mousepad writing session persists (`state/session.json`) |
| FR-012 | Explain results with evidence | Partial | Spoken reply + audit evidence; partial runs name unrun steps |
| FR-013 | Transparent UI | Partial | Mode, plan, approval, last reply; no resource or task-history view |
| FR-014 | Configured GitHub owner | Built, live | `config/github-owner.txt`; github check 6/6 signed out |
| FR-015 | Controlled form completion | Built, live | Field read/change/clear; submit by approval; form check 10/10 |

Non-functional status is in [reliability.md](reliability.md) and
[security.md](security.md).

## The other pages

- [component-design.md](component-design.md): modules, interfaces, and the typed contracts.
- [data-flow.md](data-flow.md): what moves where for each workflow, and what is stored.
- [security.md](security.md): trust boundaries, tiers, approvals, the typing guard.
- [task-orchestration.md](task-orchestration.md): tasks, steps, outcomes, retries, stop.
- [memory.md](memory.md): what the system remembers, where, and for how long.
- [reliability.md](reliability.md): the memory incident, resource use, failure modes.
- [deployment.md](deployment.md): running, start at login, dependencies, upgrades.
- [development-roadmap.md](development-roadmap.md): phases, exit gates, traceability, ADRs.
