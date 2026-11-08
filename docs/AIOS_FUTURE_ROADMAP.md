# AIOS future roadmap: Phase 8, Phase 9 and Phase 10 onward

**Status: direction only. Nothing here is authorized.**
- Phase 8 implementation is not authorized until Ahmad approves the milestone.
- Each later phase needs its own approval.
- Several items also hit AGENTS.md §3 gates of their own: downloading a model, installing a package, adding a
  background service, calling a new external API, or touching anything outside the repository. Each item below says
  which.

**Written:** 2026-11-08, on branch `docs/phase8-design`.

**Read with:**
- `docs/PHASE8_ARCHITECTURE.md`: the types `DesktopContext`, `TargetRef`, `ActionSpec`, `StepResult` and `TaskView`.
- `docs/PHASE8_ROADMAP.md`, cited below as "P8 task N".

**Scope.** This file covers Voice OS's own next stages. It does not replace the AIOS build specification's deferred
phases 16–25, which are kept outside this repository (`CLAUDE.md`) and were not read for this file.

**Fact or proposal.** Statements about existing code cite files on main `a4bf428`, checked when this was written.
Everything else is a proposal. Sizes use the classes of `PHASE8_ROADMAP.md` §1 (S under 400 lines of code and tests,
M 400 to 1,000, L over 1,000). They are coarser here, because they are estimated from analogous existing modules,
which each item names.

## 1. Overview

| # | Stage | Task | Builds on | Size |
|---|---|---|---|---|
| 1 | Phase 8 | Unified desktop context | P8 tasks 6, 4, 5 | in P8 |
| 2 | Phase 8 | Full-plan visibility | P8 tasks 3, 14 | in P8 |
| 3 | Phase 8 | Pause, resume, retry and explain | P8 tasks 14, 7, 8 | in P8 |
| 4 | Phase 8 | Browser crash recovery | P8 tasks 8, 7, 9 | in P8 |
| 5 | Phase 8 | Page-change and stale-context detection | P8 tasks 6, 3, 11 | in P8 |
| 6 | Phase 9 | Screenshot understanding | 1 | M |
| 7 | Phase 9 | Fusion of the accessibility tree and visual state | 1, 6 | M |
| 8 | Phase 9 | Visual grounding of controls | 7, 9 | M |
| 9 | Phase 9 | UI element localization | 7 | M |
| 10 | Phase 9 | Visual action verification | 6, 7 | M |
| 11 | Phase 10+ | Project-scoped persistent memory | P8 tasks 10–12 | M |
| 12 | Phase 10+ | Long-running task checkpoints | P8 tasks 7, 8 | L |
| 13 | Phase 10+ | Coding-agent orchestration | P8 tasks 1, 9 | L |
| 14 | Phase 10+ | Cross-device coordination | 12, P8 NFR-002 | L |
| 15 | Phase 10+ | ROS 2 and Physical AI integration | 12, 13 | L (program scale) |

## 2. Phase 8 (tasks 1–5): cross-references

These five items are fully specified in `PHASE8_ROADMAP.md` and `PHASE8_REQUIREMENTS.md`. That specification
covers their objective, the code they reuse, dependencies, architecture, permissions, failure modes, tests,
acceptance and effort. It is not repeated here. The table names where each item is specified, and what stays open
after Phase 8: that open part is what later phases pick up.

| # | Item | Specified in | Left open after Phase 8 |
|---|---|---|---|
| 1 | Unified desktop context | REQ-P8-001; P8 task 6 (`observe()`, sources, freshness), task 4 (focused element), task 5 (identity) | Focus and selection in snap Firefox stay unknown (AT-SPI does not expose them). Without the Bridge, pages are known by title only. Visual state is not observed (tasks 6–7). |
| 2 | Full-plan visibility | REQ-P8-002.6, 003.8, 003.10; P8 task 3 (`describe()` from the contract), task 14 (`TaskView`, "show the plan") | The plan can be heard and seen, but not edited ("skip step 3", "do step 5 first"). That needs a plan-edit capability, validated like any plan. |
| 3 | Pause, resume, retry and explain | REQ-P8-003; P8 task 14 (spoken controls), task 7 (resume from checkpoints), task 8 (retry through `recovery.decide`) | Pause holds at step boundaries only. A step in flight (up to 920 s for `run_command`) cannot be suspended mid-way. Long steps would need their own pause points. |
| 4 | Browser crash recovery | REQ-P8-004.5; P8 task 8 (`APP_CRASHED`: relaunch once and reacquire), task 7 (the produced URLs), task 9 (headroom) | Tabs, form contents and scroll positions are not restored. Only the URLs a step produced come back. |
| 5 | Page-change and stale-context detection | REQ-P8-001.4, 001.6; P8 task 6 (tab id and URL or title comparison), task 3 (`bound_from` preconditions), task 11 (stale items are not resolved) | Changes inside a page that keep its URL and title (a single-page app re-rendering) are invisible without visual checks (task 10). |

## 3. Phase 9: multimodal perception (tasks 6–10)

Phase 9 adds visual perception to the context that Phase 8 builds. It does not replace the accessibility tree, the
Bridge or the window manager: those stay the exact sources. Vision covers what they cannot see.

**Common facts (main):**
- **OCR.** Today's perception is OCR with `tesseract`, run as a subprocess with timeouts of 20–40 s
  (`screen.py:198-334`).
- **The local model.** "describe my screen" sends OCR words, not pixels, to the local model. The screenshot is
  deleted as soon as it is read, and nothing seen is logged (`awareness.py:1-8`).
- **No vision model.** None is configured: a grep of `config/` and `models.py` finds none.
- **Model headroom.** A local model is loaded only if it fits with a 200 MiB runner and a 600 MiB margin
  (`models.py:36-38, 200`). The laptop has 7.4 GiB of RAM.

**Common gate.** Downloading a vision model is an AGENTS.md §3 gate. So is sending pixels to any cloud model, which
also needs a setting like `cloud_page_text` (`codehelp.py:209-211`).

### Task 6: Screenshot understanding

**Objective.** Answer questions about the window in use from its pixels. The questions:
- what is shown;
- which dialog is open;
- what the error says.

The answer is a structured report, not only words.

**Components to reuse:**
- `screen.Screen.capture` (205);
- `words`, `control_words` and `region_words` (198-334);
- `desktop.thumbnail` (279);
- `awareness.py`: the capture, delete and withhold pattern, and the masking of key-like lines;
- `models.py`: model choice and the memory check;
- `memwatch.launch_headroom`;
- `contracts.DesktopContext` (P8).

**Missing:**
- an image input path to a local model;
- a vision-capable model;
- a structured `SceneReport`;
- a measured latency and memory budget.

**Dependencies:**
- item 1 (P8 task 6);
- P8 task 13 (the resource baseline);
- the model-download gate.

**Architecture:**
- `perception.describe(window_id, question) -> SceneReport`. The report holds: `captured_at`, the window fingerprint,
  `elements` (role, label, approximate bounds), `text`, `model`, `latency_ms` and `confidence`.
- The capture lives in memory, or in a private temporary file deleted after the read.
- The report enters the planner only as quoted data (P8 task 11's helper).

**Permissions:**
- tier 0 (read);
- only the window in use;
- terminals and password fields are masked unless the person asks;
- no image or report is written to the audit log; only the question and the report's length are logged;
- pixels never leave the laptop without Ahmad's setting.

**Failure modes:**
- The model invents elements. Mitigation: never the sole evidence for a target or an effect at tier 2 or higher.
- Memory pressure. Mitigation: the headroom refuses, and OCR is the fallback.
- Inference takes seconds. Mitigation: kept off the per-step path, used on request or on failure.
- Text inside the image tries to instruct the model. Mitigation: it is quoted data only.

**Test strategy:**
- a fixture set of at least 50 screenshots of the allowlisted apps (Firefox, VS Code, Mousepad, a terminal, the file
  manager), each with known elements;
- golden reports with tolerances;
- injection images;
- a no-persist check: no file remains after the call;
- latency and memory measured with `memwatch.sample`.

**Acceptance criteria (proposed):**
- On the fixtures, every AT-SPI-visible actionable element appears in the report, with recall of at least 0.9, and
  the label matches.
- Peak RSS stays inside the headroom rule.
- 0 screenshots remain on disk.
- Injected text never changes a plan.

**Effort:** M, about 700 lines.
- The analogues are `awareness.py` (150 lines) and the OCR half of `screen.py` (lines 198-357, about 160 lines), plus model I/O.
- Tests are about 400 lines.

### Task 7: Fusion of the accessibility tree and visual state

**Objective.** One list of UI elements for the window in use, merged from four sources:
- AT-SPI;
- the Bridge's page elements;
- OCR words;
- task 6's report.

Each element carries its source, its confidence and its bounds.

**Components to reuse:**
- `a11y.py` (`Field` at 290, `focused_field_in` at 469);
- `screen.accessible_controls` (110);
- `bridge.Element` (57), `controls_from` (230) and `Snapshot` (`screen_x`, `screen_y`, `ratio`);
- `screen.Word`;
- the 0.6 word-height grouping rule in `hints.py` and `clicks.control_text`.

**Missing:**
- a common element type;
- matching across sources;
- confidence;
- a capture time per element.

**Dependencies:** items 1 and 6.

**Architecture:**
- `uimodel.UIElement(role, name, bounds, source, confidence, actions, captured_at)`.
- `fuse(sources) -> tuple[UIElement, ...]` matches elements by bounds overlap (IoU) plus name similarity.
  - Exact sources (AT-SPI, the Bridge) win over approximate ones (OCR, vision).
  - An element seen only by OCR or vision is marked `approximate`.
- `DesktopContext.elements` is filled lazily, only when a step needs it.

**Permissions:** read-only, with the read policy of P8 REQ-P8-001.9.

**Failure modes:**
- HiDPI or CSS scaling mismatches (the Bridge's `ratio`);
- stale elements after a scroll (`captured_at` plus freshness);
- duplicate labels, which keep both and are resolved by grounding (task 8).

**Test strategy:** synthetic windows with a known AT-SPI tree and known renders; fusion tables checked element by
element; scaling at 1.0, 1.25 and 2.0.

**Acceptance criteria (proposed):**
- Every AT-SPI or Bridge actionable element is present, with a bounds error of 4 px or less.
- Every OCR-only or vision-only element is marked approximate.

**Effort:** M, about 800 lines. The analogues are `hints.py` (636 lines) for grouping and labels, and
`pageverify.py` (233) for weighing signals.

### Task 8: Visual grounding of controls

**Objective.** Map a spoken reference to exactly one UI element, or ask. Examples of references:
- "the blue Save button";
- "the gear icon";
- "the second result";
- "that link".

**Components to reuse:**
- `clicks.py` (label matching and `tier_for_label`);
- `hints.py` with `orb.HintOverlay`, which draws numbered badges;
- `choose.py` (option sets);
- `pagecontrol` (result picks);
- `packs.claim`;
- P8 `TargetRef` and `bind`.

**Missing:**
- grounding of icon-only controls;
- descriptive attributes (colour, position);
- a confidence threshold with an ask path.

**Dependencies:** items 7 and 9.

**Architecture:** `ground(reference, elements, ctx) -> Grounding(element | None, confidence, alternatives)`.
- Deterministic first: an exact name and role match.
- Vision second, for icons and descriptions.
- Below the threshold: show numbers (hints) and ask "which one?".
- The chosen element becomes the step's `TargetRef`, bound by element id, bounds and window fingerprint, with the
  `geometry_unchanged` precondition.

**Permissions:**
- The tier comes from the label words (`clicks.tier_for_label`), or, for icon-only controls, from a fixed icon-class
  table in code, never from the model.
- A step at tier 2 or higher grounded by vision always asks, with the element highlighted.

**Failure modes:**
- The wrong element is grounded. Mitigation: highlight before acting, and ask at tier 2 or higher.
- The element moves between grounding and the click. Mitigation: precondition and revalidation (P8 REQ-P8-001.7).

**Test strategy:** fixture screens with spoken references, including deliberately ambiguous pairs (two Save
buttons) and icon-only toolbars.

**Acceptance criteria (proposed):**
- 0 actions on a wrong element at tier 2 or higher.
- Top-1 accuracy measured and recorded per app.
- Ambiguous pairs always ask.

**Effort:** M, about 900 lines. The analogue is `hints.py` plus `clicks.py` (499 lines).

### Task 9: UI element localization

**Objective.** A precise screen point inside an element, correct across:
- scaling;
- window offsets;
- scrolling;
- occlusion.

**Components to reuse:**
- `desktop.geometry`, `click`, `popups`, `stacking`;
- the Bridge `Snapshot` coordinates (CSS pixels, `ratio`, `screen_x`, `screen_y`);
- `screen.region_words`, which scales OCR image coordinates.

**Missing:**
- one conversion between coordinate systems;
- scroll-into-view;
- an occlusion check;
- handling for a second monitor.

**Dependencies:** item 7.

**Architecture:** `locate(element, window) -> ScreenPoint | Problem`.
- It converts from the element's source coordinates.
- It checks that the point lies inside the window and is not covered by another window or popup.
- It scrolls with `page_control` when the element is off screen, then locates again.

**Permissions:** none added. The click is the existing click capability, with its tier.

**Failure modes:** an off-by-scale error, an element that moved, a window on another workspace. Each one refuses
with a reason, and never clicks "nearby".

**Test strategy:** synthetic windows at three scales and offsets, with overlapping popups.

**Acceptance criteria (proposed):**
- The point lies inside the element's bounds in 100 % of the fixtures.
- An occluded element is refused.

**Effort:** M, about 500 lines.

### Task 10: Visual action verification

**Objective.** A visual "after" signal for effects that no API reports, such as:
- a dialog that appeared or closed;
- a toggle that changed;
- a spinner that ended.

**Components to reuse:**
- `pageverify.Signal`, `Judgement` and `judge` (25-84, 179-233);
- P8 `StepResult` levels;
- `autopilot._check_outcome` (907-934), whose docstring says "the check cannot make an unverified part done";
- task 6's report.

**Missing:**
- a before and after visual comparison;
- state classifiers for common controls.

**Dependencies:** items 6 and 7.

**Architecture:** `visual_signal(before, after, expects) -> Signal`, added to a capability's verification as one more
signal. The rule follows `_check_outcome`:
- At tier 0–1, a visual signal may confirm.
- At tier 2–3, it may refute, or corroborate a non-visual signal. It never confirms success on its own.

**Permissions:** read-only, with the masking of task 6.

**Failure modes:**
- Animation or loading states. Mitigation: settle, then sample twice.
- Theme differences. Mitigation: classifiers per app, and fixtures for the dark theme.

**Test strategy:** recorded before and after pairs for each effect type, including look-alike non-effects.

**Acceptance criteria (proposed):**
- 0 cases where a visual signal alone made a tier 2–3 step succeed.
- On the fixtures, refutations catch at least 90 % of the injected non-effects.

**Effort:** M, about 600 lines.

## 4. Phase 10 and later (tasks 11–15)

### Task 11: Project-scoped persistent memory

**Objective.** Long-term memory for each project, beyond Phase 8's task context. It holds:
- stated preferences ("remember that I prefer…");
- landmarks (key files and folders);
- decisions;
- short summaries of finished tasks.

Each kind is explicit and can be corrected or deleted.

**Components to reuse:**
- `contextstore` schema 2 with scope and source (P8 tasks 10, 12);
- `remember.py`;
- the approved roots;
- `state/profile.json`, `state/settings.json` and `config/agent.txt` (preferences are spread across these today:
  memory audit, `preferences-session-only`);
- the shared secret detector (P8 task 12).

**Missing:**
- long-term item kinds;
- a preference record;
- task summaries;
- per-project size limits;
- export and review ("what do you remember about this project?").

**Dependencies:** P8 tasks 10–12.

**Architecture:** an allowlist of long-term kinds in `contextstore`:
- `preference`;
- `landmark`;
- `decision`;
- `task_summary`.

Items are written only by an explicit command or from a verified `StepResult`. They are kept until forgotten, with a
periodic review prompt. The planner sees only the current project's items, ranked (P8 task 11).

**Permissions:**
- A write needs the person's words or a verified result. Page text can never write memory.
- Deletion is per item, per kind or per project.
- `secure_delete` stays on.

**Failure modes:**
- Stale or wrong memories. Mitigation: provenance, age and correction.
- Unbounded growth. Mitigation: a cap per project, oldest first.
- A secret saved by mistake. Mitigation: the detector, and a "forget that" that is never reported as complete
  before the delete is verified.

**Test strategy:**
- isolation between projects;
- correction and deletion;
- the caps;
- secret shapes;
- a restart.

**Acceptance criteria (proposed):**
- 0 items cross projects.
- Every item answers where it came from and when.
- "Forget this project" leaves no row behind (checked in SQLite).

**Effort:** M, about 700 lines. The analogue is `contextstore.py` (804 lines).

### Task 12: Long-running task checkpoints

**Objective.** Plans that last hours or days, and survive restarts and logins. Examples:
- waiting for an agent job;
- waiting for a download;
- "remind me when the build finishes".

**Components to reuse:**
- `tasks.sqlite3` schema 2 and `autopilot.json` FORMAT 3 (P8 task 7);
- `recovery.py` (P8 task 8);
- job adoption and the watcher in `agentjobs` (`same_process`, 509);
- `memwatch`.

**Missing:**
- one plan store: the merge that `PHASE8_ARCHITECTURE.md` R1 deferred;
- "wait for a condition" steps;
- re-approval after a long gap.

**Dependencies:** P8 tasks 7 and 8.

**Architecture:**
- Plans move into a `plans` table in `tasks.sqlite3`, and `autopilot.json` is retired, with a migration.
- A wait step names a checkable condition (a job done, a file exists, a time passed). Voice OS evaluates it at start
  and at step boundaries while it runs. No daemon is added: an autostart entry or a timer is an AGENTS.md §3 gate and
  needs Ahmad's approval.

**Permissions:**
- Grants never survive a restart.
- After any gap of more than the approval window, every tier 2–3 step asks again with a fresh observation.

**Failure modes:**
- The world changed during the wait. Mitigation: revalidate everything, and reacquire from what was produced.
- Clock changes. Mitigation: wall-clock deadlines are stored with the timezone, and monotonic time is used within a
  session.

**Test strategy:**
- a simulated clock across days;
- a restart at every wait;
- the migration from the two stores.

**Acceptance criteria (proposed):**
- A plan waiting on a job resumes correctly after a reboot, without repeating a step and without a stale grant.

**Effort:** L, about 1,200 lines. B estimated about 1,100 lines just to move `autopilot.py` into the other modules.

### Task 13: Coding-agent orchestration

**Objective.** Supervise coding agents that propose changes, not only read-only jobs:
1. Start a job in an isolated worktree.
2. Watch it.
3. Say the diff summary.
4. Run the tests.
5. Apply the change only with approval.

**Components to reuse:**
- `agentjobs.py` (1,039 lines: board, read-only argv, adoption, stop);
- `agents.py`, `codehelp.py`, `commands.py` (allowlisted commands);
- `approvals.Lease` (82-95), whose `LEASABLE` covers `run_tests`, `apply_change` and `undo_change` (43);
- `projects.py`;
- P8 child tokens and headroom (task 9).

**Missing:**
- jobs that can write, confined to a worktree;
- the diff review by voice;
- the agents' open findings:
  - a login check and a done notice (`no-login-check-or-done-notice`);
  - CLI hardening, needing a live check (`claude-hardening-options`);
  - capped output (`job-output-unbounded`, P8 task 9).

**Dependencies:** P8 tasks 1 and 9, then item 12 for jobs that run long.

**Architecture:**
- A job is a capability with target kind `job` and a project root.
- One git worktree per job.
- Applying is tier 3, "approve submit", after the summary and a passing test run.
- Push and merge stay outside AIOS's authority unless Ahmad approves each one.

**Permissions:**
- An agent cannot call Voice OS capabilities.
- No secrets in prompts (the shared detector).
- No network beyond the agent's own service.
- Every apply is logged with its diff digest.

**Failure modes:**
- Runaway jobs. Mitigation: time and size caps.
- Conflicting edits. Mitigation: worktree isolation, and refusal on a dirty tree.
- An agent ignores its instructions. Mitigation: its write scope is the worktree only, and review is mandatory.

**Test strategy:** the fake CLIs in `tests/test_agentjobs.py`; a scripted agent that tries to write outside its
worktree; apply and undo through the lease.

**Acceptance criteria (proposed):**
- 0 writes outside the job's worktree.
- Every applied change has an approval, a test run and a diff digest in the audit log.

**Effort:** L, about 1,500 lines. The analogue is `agentjobs.py` with its tests (its test file alone changed by 203 lines in the
Phase 7 fixes, `git diff --stat 7791bac a4bf428`).

### Task 14: Cross-device coordination

**Objective.** Use AIOS from a second device, a phone or another PC. Three uses:
- hear status;
- answer approvals;
- hand off a task.

Actions run only on the device that owns the target.

**Components to reuse:**
- `bridge.py`'s pairing pattern: a token file, a bearer token, 127.0.0.1 only (`bridge.py:7, 39, 248-266`);
- P8 NFR-002.3 (HMAC over a nonce);
- `approvals.Broker` with spec digests (P8 task 1);
- `TaskView` (P8 task 14).

**Missing:** everything networked. Voice OS listens only on 127.0.0.1 today.

**Dependencies:**
- item 12 (durable plans);
- P8 NFR-002;
- AIOS gates: a new network listener, possibly a relay (a new external API), and a security review.

**Architecture:**
- Explicit pairing with a key per device.
- Authenticated, replay-protected messages: a nonce and an expiry.
- Only `TaskView` reads and approval prompts cross devices.
- An approval from another device must name the same `ActionSpec.digest()` and show the same preview.
- No cloud relay without Ahmad's approval.

**Permissions:**
- Another device can never raise a tier, add a step or run a capability locally on the laptop.
- Revocation is immediate.

**Failure modes:**
- A network partition. Mitigation: approvals expire, and nothing runs without one.
- A replay. Mitigation: nonces.
- A lost phone. Mitigation: revocation, and short-lived keys.

**Test strategy:** two processes over a fake transport; replay, tamper and expiry attacks; a partition in the middle
of an approval.

**Acceptance criteria (proposed):**
- 0 accepted replays or tampered messages.
- An approval from a second device runs exactly the spec that was shown.

**Effort:** L, about 2,000 lines, plus a security review. There is no analogue in the repository beyond `bridge.py`
(501 lines).

### Task 15: ROS 2 and Physical AI integration

**Objective.** AIOS as the supervising operating system for the robot program in `docs/ROBOT_PROGRAM_DESIGN.md`.
That file's §14 (R1–R7) is "gated, new milestone". The program follows its first slice:
1. requirements in YAML;
2. a FreeCAD parametric chassis;
3. a URDF export;
4. Gazebo tip-over and ramp scenarios;
5. an analyzer report.

Robot operations come later, through ROS 2.

**Components to reuse:**
- the P8 capability contract: `run`, `verify` and levels, so a tool adapter is a capability;
- tiers and approvals: §14 R2 maps tier 3 to purchases, fabrication, flashing and tests near people, and tier 4 to
  disabling safety functions;
- the audit log, `agentjobs` for headless tools, and recovery and checkpoints (item 12).

**Missing:**
- tool adapters (FreeCAD, KiCad CLI, CalculiX, Gazebo headless, ROS 2 launch and test);
- a `robot` target kind;
- telemetry as evidence;
- simulation-first rules.

**Dependencies:**
- items 12 and 13;
- AGENTS.md §3 gates for installing ROS 2, Gazebo and the CAD tools;
- any hardware purchase (tier 3, and Ahmad).

**Architecture:**
- AIOS stays outside every real-time loop. It plans and supervises through an allowlisted ROS 2 action and service
  bridge node.
- Each robot action is a capability with:
  - target kind `robot`;
  - preconditions such as `estop_armed`, `geofence` and `battery`;
  - effect verification from sensor topics;
  - recovery "ask".
- Every new action runs in simulation first, and the simulated result is kept as evidence.
- Real-time control stays in ROS 2 controllers on a PREEMPT_RT kernel (`ROBOT_PROGRAM_DESIGN.md:279`).

**Permissions:**
- AIOS can never disable a safety function (tier 4).
- Motion near people and any real-hardware action are tier 3.
- Physical interlocks and the e-stop do not depend on AIOS.

**Failure modes:**
- Latency and jitter. Mitigation: AIOS is not in the loop.
- Loss of communication. Mitigation: the robot stops safely on its own side.
- The gap between simulation and reality. Mitigation: staged trials, and a human sign-off at each review gate
  (§14 R5).

**Test strategy:**
- adapter unit tests with recorded tool outputs;
- the simulation scenario suite (§14 first slice) run on every change;
- hardware-in-the-loop only after Ahmad's gate.

**Acceptance criteria (proposed):** the §14 first slice runs end to end on this laptop, and every step is a verified
capability with an audit record. No hardware is touched.

**Effort:** L, at program scale. The first slice alone is about 1,500 lines of adapters and scenarios, not counting
tool installation. Later stages are planned in the robot program's own gates.

## 5. Order

1. Phase 8 (items 1–5) comes first, and in the order of `PHASE8_ROADMAP.md` §3.
2. Phase 9 needs Phase 8's `DesktopContext`, levels and benchmark. Inside it, the order is: 6, then 7, then 9, then
   8; 10 can run beside 8.
3. Phase 10 onward:
   - 11 and 12 can start after Phase 8;
   - 13 needs 12 for long jobs;
   - 14 needs 12 and a security review;
   - 15 needs 12, 13 and its own program gates.

Every phase stops at a gate, and nothing on this page is authorized until Ahmad approves it.
