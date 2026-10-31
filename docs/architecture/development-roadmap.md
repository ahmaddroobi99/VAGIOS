# Development roadmap

Status as of 2026-10-31, 10:00. Phase numbers follow your plan (4.5–10);
the blueprint's P0–P12 are in brackets. The stages of the requirements brief
(`docs/AIOS_NEXT_STEPS_REQUIREMENTS.md`, A–I) are tracked in the first table.

## Requirements brief stages (2026-10-31)

| Stage | Built | Automated evidence | Live or human evidence | Gate |
|---|---|---|---|---|
| A Baseline, device checklist | Baseline reproduced (394 + 98 subtests, mypy 95, ruff absent); MIC-01–12 in `acceptance_guide.py mic`; hands-free is the default | tests/test_handsfree.py DefaultTests | Microphone: **MANUAL-PENDING** | Met for automation; device results pending |
| B Desktop control | Accessibility-first clicks (names, roles, icon buttons, ambiguity named), outcome lamp states, stale-page refusal | tests/test_clicks.py (22), LampTests | Live: GTK icon button by accessible name, menu 4/4, clicks 9/9, VS Code 6/6 (09:50) | Met for Firefox (OCR), VS Code dictation and GTK; keyboard menus not built |
| C Model plans | `planning.py`: phrases only, each checked by the fixed planner, registry risk; offline fallback | tests/test_planning.py (9) | No live model call: qwen3:0.6b (configured) is not installed; qwen3:4b needs ~3.4 GB free, 1.6 GB was free | Met on a stub model; live model pending your model choice |
| D Orchestrator | `orchestrator.py`: states, limits, approval continuation, cancellation, summaries | tests/test_orchestrator.py (8), the brief's 7-step example on fakes | — | Met for bounded read-only tasks; edits still need scoped approval |
| E Screen state | Fresh accessibility/OCR reading per click; title re-checked before the click; task checkpoints record the window | tests/test_clicks.py (stale page) | — | Partial: no structured DOM (snap Firefox is outside the accessibility tree) |
| F Durable tasks | `taskstore.py` (SQLite, 600), interrupted on start, history, resume (asks first, no repeats), cancel, forget | tests/test_orchestrator.py CrashTests (3) | — | Met on a mocked crash/restart |
| G Developer agent | `devtools.py`: declared test commands of approved projects, tier 2, summaries, logs. `patches.py` (12:40): propose (local model, one file) → diff saved → apply after approve (file unchanged check) → tests → undo after approve | tests/test_devtools.py (5), tests/test_patches.py (8), both with real pytest runs | Headless: Voice OS's own suite through `run the tests of voice os` (09:39) | Met on a stub model in a scratch approved project; live model pending your model choice |
| H Writing | `rewrite.py`: model rewrites as previews; secrets never sent; offline grammar fallback | tests/test_revision.py ModelRewriteTests (4) | — | Met on a stub model in Mousepad; browser fields not covered |
| I Hardening | Typing 95 → 84 errors; docs; check lists installed models | full suite | Smoke: `./voice-os check` | Partial: no linter available (ruff not installed) |

## Phases and gates

| Phase | Scope | Status | Exit gate |
|---|---|---|---|
| 4 [P0–P1] Baseline and memory | Test baseline, OOM evidence, memory log, start/stop reasons | Done | Baseline reproduced (283→296 tests); incident bounded: session ended by earlyoom killing D-Bus |
| 4.5 [P2] Real voice | Microphone acceptance 1–33, `./voice-os hear`, duplicate-runtime report, stop and soak tests | Code done; **microphone not tested** | You run `scripts/acceptance_guide.py`; results file shows the core steps passing |
| 5 [P4/P7 desktop] Desktop control | Window maximize/minimize/restore/close; then visible-control click; then copy/paste | Window control built, live 6/6. Click by words (live 7/7), menus by clicks (live 3/3), copy/paste (live 5/5) **built**. Keyboard menus and icons without text **Planned** | Your Phase 5 sentence by microphone, every step verified |
| 6 [P6] Browser agent | Page model from OCR and keys; links by meaning; downloads; history | Partial (reading, find, tabs, GitHub, forms) | Three different sites navigated by voice and verified |
| 7 [P7] Development environment | Read-only repository analysis by voice; then edits, tests, commits by separate approval | Partial: approved-root reading and search; the project in view (VS Code title, GitHub title, last used); open an approved project in VS Code | Read-only investigation of one repository, correct repository proven |
| 8 [P3/P4] World model | One observed state: windows, page, editor focus, mode, task, freshness | Partial (`contracts.Observation`) | No action uses an observation older than its limit |
| 9 [P5/P9] Orchestration | One approval store, task graph, per-agent tool scopes | Partial: registry, gate, runner, and the task orchestrator (stage D). One approval store **Planned** | A multi-step task with one approval, a failure and a clean stop |
| 10 [P8/P10] Persistent intelligence | SQLite tasks, steps, projects; inspect and forget | Partial: SQLite tasks with history, resume, cancel and forget (stage F); “what was i doing” from the audit log. Projects table **Planned** | Resume after restart without repeating a completed step |

Do not start a phase before the previous gate, except that tests and
documentation move with every phase.

## Phase 5 increments

1. **Window control: built.** `windows.py`; capabilities `window_control`
   (tier 1: maximize, minimize, restore) and `close_window` (tier 2, approve).
   Target “this” = window under Voice OS, or an allowlisted app's front window;
   never Voice OS. Verified by reading `_NET_WM_STATE`; close by the window
   leaving the stacking order. Unit: `tests/test_windows.py`; live:
   `field_check.py windows` 6/6.
2. **Visible control click: built 2026-10-31** (`clicks.py`, `click_control`).
   Accessibility first since 2026-10-31 09:30 (`a11y.controls_in`), then OCR. As planned: “click Save” in the window in use: OCR the
   window, require exactly one match of the spoken label (more than one: ask
   which), refuse labels on a deny list (delete, remove, pay, buy, send,
   submit, publish, install) unless approved at tier 3, click, then verify that
   something changed (title, or a 32×32 thumbnail difference). Accessibility
   (`a11y`) first where the app exposes buttons.
3. **Copy and paste: built 2026-10-31** (`copying.py`, `copy_selection`; “paste it”
   in `ptt.py`). As planned: “copy that” copies the selection in the
   window in use with Ctrl+Insert and keeps it; “paste it” only while field
   dictation is on (a proven field), through the normal insert with read-back.
4. **Menus: partly built 2026-10-31.** “click file” opens a menu and “click save
   as” clicks an item in it: open menus of the same program (override-redirect
   windows, `Desktop.popups`) are read before the window, with the same rules
   (live: GTK menu 3/3). Hands-free only, since holding the button moves focus
   and closes the menu. F10/Alt keyboard navigation is not built.

Each increment: unit tests with fakes, a focus-change test, a permission test,
a cancellation test, an isolated live check, then the microphone step.

## Later phases, by dependency

- **Phase 6** needs Phase 5's click verification. Build a per-tab page model
  (OCR lines, links by their text, the find bar) refreshed after every
  navigation; reuse forms; downloads only to `~/Downloads` with a spoken
  filename, never opened automatically. Structured DOM access needs a browser
  extension or Playwright: an install decision.
- **Phase 7** needs the project registry (Phase 10's `projects` table can start
  as `config/approved-roots.txt`). Start read-only: open a repository in
  VS Code, list its structure, find a symbol, read a file, explain. A
  language-model explanation needs a provider decision; until then the reply
  quotes files and names. Edits, tests and commits each become tier 2–3
  capabilities.
- **Phase 8** turns `contracts.Observation` into one state object refreshed
  per hold (window under Voice OS, its kind, page title, dictation target,
  VS Code focus, pending approval) with `captured_at`; every capability reads
  it and re-observes when it is older than its limit.
- **Phase 9** first moves the three approval holders into one store keyed by
  task and step, then lets `split_steps` output a small graph (steps with
  “needs”), still with no model. Agents are tool scopes over the registry,
  in one process.
- **Phase 10** adds `state/aios.db` with tasks, steps, approvals, projects and
  preferences; “what was I doing” and “forget that”; resume only SUCCEEDED
  checkpoints and never an UNKNOWN step.

## Final scenario readiness

“AIOS, open Firefox, go to my GitHub repositories, find ClassroomOS, open its
README, switch to VS Code, and explain the project architecture.”

| Part | Today |
|---|---|
| Recognize real speech | Not tested by microphone |
| Split into steps | Yes, all six, including “explain the project architecture” (`tests/test_projects.py`; `split_steps` on the sentence) |
| Open Firefox, my repositories, ClassroomOS, README | Built, live (signed out: ClassroomOS is private, so it needs your signed-in Firefox) |
| Switch to VS Code | Built; brings the VS Code window used last. Or “open classroom os in vs code” |
| Explain the architecture | Explains the project in VS Code (or the repository on GitHub); local model live once (75.6 s) when its server runs; Claude after approve, not yet called. **ClassroomOS must be added to `config/approved-roots.txt` by you** (the overnight session was not allowed to widen the allowlist); until then it says ClassroomOS is not approved and reads nothing |

## Test traceability

| Requirement | Unit / integration | Live (synthetic) | Microphone step |
|---|---|---|---|
| FR-001/002 speech | `test_controls` RecognitionTests, `test_browse` HearingTests, `test_memwatch` HearingTests | `voice_eval.py`, `slice_demo.py` | 18, 30 |
| FR-003 modes | `test_dictation` (commands typed while dictating) | field_check firefox | 21 |
| FR-004 target | `test_dictation`, `test_contracts` ObservationTests | field_check firefox, focus | 23 |
| FR-005 desktop actions | `test_controls` PageTests, `test_windows` | field_check windows | 15, 31 |
| FR-006 verified editing | `test_dictation` | field_check firefox, mousepad, code; vscode probe | 21, 22, 24 |
| FR-007 page structure | `test_browse` Read/Find/Tab | field_check browse | 25 |
| FR-008 multi-step | `test_browse` StepTests, `test_windows` PhaseFiveTests, `test_contracts` | field_check browse, github | 26, 27, 32 |
| FR-009 approvals | `test_dictation` sending/forms, `test_windows` close, `test_reliability` | field_check form, windows | 28, 31 |
| FR-010 stop | `test_reliability` StopTests, `test_browse` stop test | — | 19, 27, 33 |
| FR-012 evidence | `test_contracts` ClassifyTests | audit files under `state/field-check/` | guide results |
| FR-014 GitHub owner | `test_browse` OwnRepositoryTests | field_check github | 26 |
| FR-015 forms | `test_dictation` FormTests | field_check form | 28 |
| NFR memory | `test_memwatch`, `test_reliability` LongSessionTests | memory.log | 29 |

## Architecture decisions

Full entries are in docs/DECISIONS.md.

| ADR | Decision | Status |
|---|---|---|
| 001 Monolith or services | One process, modules; helpers only where a library needs its own interpreter (Piper) | Decided |
| 002 X11 or Wayland | X11 only; Wayland detection planned | Decided for now |
| 003 Speech backend | Vosk small; no new model until real-voice results justify one | Decided (no installs) |
| 004 Language model | Local Qwen3 0.6B by default, Claude Opus 5.5 by name; read-only explanations only; commands stay deterministic | Decided for now |
| 005 Browser control | Keys + OCR + titles; DOM needs an extension or Playwright | Open (install) |
| 006 Task persistence | SQLite when Phase 10 starts | Planned |
| 007 Memory search | Structured tables first; vectors only on measured need | Planned |
| 008 Permissions | Registry + tiers in code + spoken approval; one approval store next | Decided; partial |
| 009 VS Code | Accessibility when VS Code exposes it; spoken yes/no otherwise; `argv.json` turns it on from the next VS Code start | Decided |
| 010 Resources | Memory log, one model instance, no restart loop | Decided |
| 011 Auditing | JSONL with redaction; content spoken, not logged | Decided |
| 012 Stop | One `halt()` for speech, button and Escape; timeouts reported as UNKNOWN | Decided |

## Remote branch checkpoint (aios/focus-safety-2026-10-31, merged 13:30; kept as written)

**Source of truth for local development:** `/home/ahmad/Desktop/OS/AIOS_NEXT_STEPS_REQUIREMENTS.md`. This GitHub branch may lag the local working tree; reconcile first. Stages below are NOT marked complete without full acceptance evidence.

| Phase | Remote inspection | Gate |
|---|---|---|
| A — baseline / automated tests | Read remote README, docs/STATUS.md, docs/TESTLOG.md, code tree and tests; no local suite available | BLOCKED: run actual local suite and device checks |
| B — desktop & browser | One safety slice implemented: AT-SPI password and ambiguity guards; 10 isolated headless mock tests PASS | PARTIAL: integrate with latest laptop source; real XFCE/Firefox/VS Code acceptance pending |
| C — model reasoning | No model runtime verified | NOT VERIFIED |
| D — orchestration | Existing capability runtime in remote tree; no validated open-ended agent workflow | NOT VERIFIED |
| E — screen understanding | Existing OCR module present; no fresh dynamic browser test | NOT VERIFIED |
| F — memory and resume | Existing session/task modules present, no interruption acceptance | NOT VERIFIED |
| G — developer workflows | Remote allowlisted repo reads present; no write/test-run agent gate verified | NOT VERIFIED |
| H — intelligent dictation | Remote dictation modules present; no fresh actual editor acceptance | NOT VERIFIED |
| I — packaging/performance | No full lint/type/performance results this session | NOT VERIFIED |

## Next safe actions on laptop

1. Reconcile `git status`, branch and unstaged source in `/home/ahmad/Desktop/OS` with this remote branch BEFORE applying the patch.
2. Run the local test suite and full checks; do not claim the remote tests represent local acceptance.
3. Evaluate focus/target guards with a real non-secret editor and the microphone acceptance guide if available. A passing UI test requires a recorded real-device outcome.
4. Continue after Stage B gate; preserve policy approvals, fail-closed behavior and offline control.

**No microphone or live GUI tests passed in this remote-only session.**
