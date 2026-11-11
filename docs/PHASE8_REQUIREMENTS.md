# Phase 8 requirements: refined, testable and traced

**Status: proposed engineering requirements. Phase 8 implementation is not authorized until Ahmad approves the
milestone.** This file refines Ahmad's REQ-P8-001..006 and NFR-001..006 (`docs/AIOS_REQUIREMENTS_PHASE7_8.md` §5–§6)
into requirements that a test can decide. It does not replace them.

**Written:** 2026-11-08, on branch `docs/phase8-design`.

**Design:** `docs/PHASE8_ARCHITECTURE.md`. It defines the types named here (`DesktopContext`, `TargetRef`,
`ActionSpec`, `StepResult`, `TaskView`).

**Tasks:** `docs/PHASE8_ROADMAP.md`.

## 1. How to read this file

**Each row has five parts:**
- an ID such as `REQ-P8-001.3`;
- one "shall" statement;
- the test that decides it;
- the code on main it extends (checked at `a4bf428`);
- the audit findings it closes, named as in `state/backups/2026-11-06-phase7/audit/*.json`.

**The test kinds:**

| Kind | Meaning |
|---|---|
| U | A unit test on the existing fakes |
| I | An integration test through `Actor`, `Orchestrator` or `Autopilot`, with a fake desktop, a stand-in Bridge add-on and a temporary state directory |
| F | A fault-injection test on the harness of roadmap task 13 (critic C10) |
| M | A measurement script whose output goes to `docs/TESTLOG.md` |
| L | A live check by Ahmad, MANUAL-PENDING until he reports the result (AGENTS.md §5) |

**What is a fact and what is a proposal:**
- The "Extends" column holds repository facts, checked on main.
- Every "shall" statement is a proposal until Ahmad approves it.
- Thresholds marked *provisional* are set again after the NFR-003 baseline is measured.

## 2. The core invariant, mapped to the spec

Ahmad's §1 says every consequential action must have explicit authority, a validated target, a recorded execution
outcome and an appropriate verification mechanism. In Phase 8 each part is a field or a record:

| Part of the invariant | Where it lives |
|---|---|
| Explicit authority | `ActionSpec.tier` and `approval`, plus the grant digest spent (`StepResult.grant`) |
| A validated target | `ActionSpec.target`, a `TargetRef` bound by `targets.locate` and checked by `targets.changed` just before the step runs |
| A recorded execution outcome | `StepResult` in `tasks.sqlite3` (schema 2), plus the audit record |
| An appropriate verification | `ActionSpec.verify_level`, plus the capability's `verify`, which runs with a time limit |

## 3. REQ-P8-001: Unified desktop context

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 001.1 | One `contracts.observe()` shall return a `DesktopContext`. It holds: the active application and window (`window.app_kind`, window id, pid, plain title, geometry); the focused element; the browser tab and URL; the selected text, only on request; the current task; the current project; the capture time (monotonic); and a source for every field. | U: a fake desktop and a stand-in Bridge give known values, and each field and its source are asserted. | `contracts.py:73-80`, `dictation.py:142-163`, `bridge.py:315`, `a11y.py:469`, `projects.py:144` | `observation-freshness-unused` |
| 001.2 | The current task id shall never be `""`. A single command gets an id per utterance. | U | `ptt.py:377-384` | `no-task-or-project-separation` (task part) |
| 001.3 | A field that cannot be read shall have source `"none"` and the value `None` or `""`. It is never guessed. Focus in snap Firefox is the known case. | U | `a11y.py:469` | `observation-freshness-unused` |
| 001.4 | Freshness. A step shall use a cached context only if it is no older than 3 s at tier 0 or 1.5 s at tier 1. A step at tier 2 or 3 shall always observe again immediately before it runs. The panel's 3 s poll shall store its context with the capture time for reuse. | U with a fake clock | `contracts.py:48-49`, `panel.py:1178-1188` | `observation-freshness-unused`, `context-polling-not-shared` |
| 001.5 | A window's identity is its window id plus its pid. A change of plain title shall count as "the document or page changed". A change of geometry shall invalidate only steps that click at coordinates (precondition `geometry_unchanged`). | U: id kept, title changed: `PAGE_CHANGED`; id kept, window moved: only the click is refused. | `dictation.py:72-77` (`Target`), `desktop.py:32-36` | `close-terminal-wrong-window` |
| 001.6 | Page changes. With the Bridge, the tab id and URL shall be compared with the bound target. Without it, the plain title shall be. A mismatch shall end the step with `PAGE_CHANGED` before it acts. | I: the stand-in Bridge switches tab between "open the result" and "summarize the page", and the summary is refused. | `bridge.py:95-116`, `pagecontrol.py:66-81` | `context-change-not-detected`, `browser-actions-ignore-app-in-use` |
| 001.7 | Every step at tier 1 or higher shall check its bound target again with `targets.changed` (which locates it afresh with `targets.locate` and compares `TargetRef.fingerprint()`, over `TargetRef.identity`) and its preconditions, after any approval and immediately before `Capability.run`. A target that cannot be read refuses the step. `DesktopContext` authorizes nothing. | I: the window is switched between "approve submit" and the run; the step is refused and asked again; no key reaches the new window. | `runtime.py:239-285, 313-369` | `approval-target-not-bound`, `form-submit-approval-bound-to-pid` |
| 001.8 | A grant shall be bound to `ActionSpec.digest()`, which covers the capability, the arguments, the target fingerprint, the tier and the preview. A change in any of them shall void the grant (REQ-P7-003.4). | U on `Broker`, one test per target kind | `approvals.py:49-51, 153-170` | `approval-target-not-bound`, critic C2 |
| 001.9 | Read policy by window kind. A terminal shall be read by title only unless the person asks for its text. A capability marked `private` shall keep only lengths in every audit record, verified or not. | U | `awareness.py:63-94`, `context.py:24-27`, `runtime.py:444-463, 495-506` | `terminal-read-policy-inconsistent`, `unverified-screen-text-logged` |
| 001.10 | Bounded observation. Every X11 helper call shall have a timeout of 3 s or less, and `TimeoutExpired` shall mean "no read-back". `activate` shall poll until a deadline instead of using `--sync`. `Window.cls` shall come from `wm_class` (xprop). | U with a hanging fake process | `desktop.py:67-86, 174-177, 437-439` | `x11-calls-unbounded`, `window-cls-always-empty` |

## 4. REQ-P8-002: Autonomous task planning

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 002.1 | Every plan step shall be an `ActionSpec` over a registered capability. Any step that does not resolve shall refuse the whole plan at planning time, with the step number and the reason, and nothing shall run. | U: a plan with one unknown phrase; asserted: no audit record and no `running` mark | `ptt.py:1385-1405`, `orchestrator.py:83-103`, `autopilot.py:177-214` | critic C3 |
| 002.2 | Phrases that only the actor understands (dictation, follow-ups, add-on lookups) shall become capabilities, or be refused in plans. They shall no longer pass as tier 0 "checked when they run". | U: one test per actor phrase kind | `ptt.py:1392-1395` | critic C3 |
| 002.3 | Dependencies shall be explicit: `PlanStep.needs`, and `TargetRef.bound_from` for a target that comes from an earlier step's output. A cycle shall refuse the plan. A failed step shall skip the steps that depend on it and say which. | U | `taskplan.py:206-243` | `context-change-not-detected` |
| 002.4 | Each step shall show its tier and approval phrase, both computed by `tier_for`. A plan approval shall cover only the digests of tier 0–1 steps. Each tier 2–3 step shall ask on its own, naming its bound target. | I: a plan with a tier-3 step asks for "approve submit" at that step, even though the plan was approved | `taskplan.py:107-112`, `autopilot.py:109-128` | critic C2 |
| 002.5 | Each step shall show its verification method and level from the capability contract, not fixed text. | U: `describe()` for each `verify_level` | `taskplan.py:114-127, 152-157` | `self-confirming-verifies` |
| 002.6 | "Show the plan" shall list every step of the active plan, with plan-wide numbers, states and targets. When no plan is active, it shall fall back to the last single task. | I: a 6-step plan paused at step 4 lists all 6 | `ptt.py:68, 474`, `autopilot.py:580-626` | `show-plan-shows-one-step` |
| 002.7 | The plan shall be refused if a step: is tier 4; names an app or site outside the allowlist; uses a privileged argument; has a target that matches more than one window (REQ-P7-003.7, REQ-P7-005.5); or comes from a request that starts with a negation ("do not", "don't", "never", "without"). An agent-job request that starts with "not" or "never" shall be refused. | U: one test per refusal class | `registry.py:165-203`, `planning.py`, `agentjobs.py:886-923` | `speech-04`, `speech-06` |
| 002.8 | Plan limits: at most 30 steps, at most 10 per round, a wall-clock limit for the plan (default 30 min, *provisional*), and a model-call budget (default 8, *provisional*), checked between steps and passed into long steps as their deadline. | U with a fake clock | `orchestrator.py:33-35, 124-126`, `autopilot.py:75-83` | `no-plan-time-budget` |
| 002.9 | Cancelling during planning or at plan approval shall leave no task in the store in an open state, and no plan file. | U | `ptt.py:1201-1224` (Phase 7 fix `6338bcd`) | `missing-supervision-commands` |

## 5. REQ-P8-003: Task supervision

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 003.1 | While a step runs, push-to-talk and hands-free shall accept the supervision grammar: "stop", "pause the task", "resume the task", "cancel the task", "what are you doing", "show the plan", "explain this step", "why did it fail", "retry the step", "summarize your progress". Each phrase shall be in both grammars and in the small speech model. | U: grammar coverage; I: a phrase spoken during a fake 10 s step acts within that step; L: live microphone | `panel.py:865-867, 1116-1127, 1140-1172`, `ptt.py:1201-1224` | `no-spoken-supervision-while-running`, `missing-supervision-commands`, `speech-01` |
| 003.2 | The supervision path shall never accept "approve", "approve submit" or "yes". Speech that overlaps a run shall not authorise anything (REQ-P7-006.4). | U: "approve" during a run changes nothing; "don't approve" and "don't stop" grant nothing | `ptt.py:66-67, 567`, `approvals.py:41` | `speech-07` |
| 003.3 | Pause shall stop any new action from starting. The step in flight finishes and is verified. The task becomes `paused`, and no step is marked failed. | I | `orchestrator.py:127-134`, `autopilot.py:813-821` | `missing-supervision-commands` |
| 003.4 | Resume shall observe again, check the next step's target and preconditions, and ask again for any tier 2–3 grant. | I: the window is changed while paused; resume asks | `autopilot.py:496-512` | `context-change-not-detected` |
| 003.5 | "Retry the step" shall run the failed step's verification against the current state first. If the effect is present, the step is marked verified and not run again. If the outcome is unknown and the step is not idempotent, or is tier 2 or higher, the person is asked. | I: the effect already happened, so no second run | `autopilot.py:514-552` | `missing-supervision-commands` |
| 003.6 | Cancel and stop shall end the task's own workers and pending approvals. They shall leave running every app the person uses and every app a step launched and verified, and leave all files untouched (REQ-P7-001.3–001.7). A second cancel shall be a no-op. | I and F: Firefox is launched by step 1 and the task cancelled at step 2; the Firefox pid is alive. A step timeout also leaves it alive. | `cancel.py:19-41`, `runtime.py:433`, `apps.py:127`, `sites.py:1959`, `editor.py:53`, `projects.py:259`, `appcatalog.py:528` | `token-kills-launched-apps`, critic C4 |
| 003.7 | "Explain this step" shall say the capability's goal line, the target, the method and the expected outcome. "Why did it fail" shall say the `Failure` class and the evidence of the last failed step. | U from a `TaskView` | `autopilot.py:1104-1136` (`outcome_lines`) | `missing-supervision-commands` |
| 003.8 | Completed and pending steps shall be shown with plan-wide numbers. A restored plan shall keep its start time and the last 5 results, each sanitized and at most 300 characters. | U | `autopilot.py:130-170, 361-389`, `orchestrator.py:113-188` | `restore-loses-results-and-time` |
| 003.9 | A stop that ends an agent job shall name the job. "Stop listening" shall leave agent jobs running and say so; this is a decision for Ahmad, and the recommended choice is listed. | U | `ptt.py:1046-1079`, `agentjobs.py:781-791` | `generic-stop-ends-jobs-silently` |
| 003.10 | Supervision shall answer only from `TaskView`. `supervise.route` receives the view and a small controls object (pause, halt, resume, retry). It never calls `Actor.accept` and never reads `Runtime` fields. | U: `route()` with a hand-built view and fake controls | `autopilot.py:580-641`, `ptt.py:1728-1826` | `show-plan-shows-one-step` |
| 003.11 | The listening indicator shall show "listening for stop and pause" while the supervision grammar is live. Listening shall stay muted while Voice OS speaks. | U on panel state; L: screenshot evidence | `panel.py:1116-1127` | critic C12 |

## 6. REQ-P8-004: Task recovery

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 004.1 | Each step shall be checkpointed twice in `tasks.sqlite3` (schema 2, `PRAGMA user_version = 2`): before it runs, with its spec, and after, with its result and what it produced. Version 1 files shall be migrated in place. A file newer than the code knows shall be refused with its own notice and not set aside. | U: migration from v1 fixtures and the newer-version notice | `taskstore.py:58-100, 209-223` | `restart-loses-navigation-context`, `taskstore-partial-corruption-handling` |
| 004.2 | A locked task store shall fall back to an in-memory store with a notice, as `ContextStore` does. A row that does not parse shall be skipped and reported once. | U | `taskstore.py:66-70, 209-223` | `taskstore-partial-corruption-handling` |
| 004.3 | Completed and pending steps shall be tracked across a plan's rounds. `autopilot.json` (FORMAT 3) shall refer to the rounds' task ids. The specs and outputs shall live only in `tasks.sqlite3`. | U and F: a crash at every step of the papers flow | `autopilot.py:96, 361-433, 468-494` | `restart-loses-navigation-context` |
| 004.4 | After a restart, a step left `running` shall be UNVERIFIED. If it is tier 2 or higher, or not idempotent, it shall run again only after the person approves, and a tier 3 submission never automatically. Before the next step, the saved context shall be re-established: the produced URL is reopened by an idempotent tier 1 step and verified, never by trusting old window ids. | F: crash, restart, resume; asserted: the results page is reopened and "open the second result" acts on it | `autopilot.py:514-552`, `ptt.py:1360-1383` | `restart-loses-navigation-context` |
| 004.5 | A Firefox crash (the window and the pid are gone) shall give `APP_CRASHED`. Firefox shall be relaunched once, if `launch_headroom` allows it, and the produced URL reopened. Otherwise the person is asked. | F: the fake app is killed mid-plan | `apps.py`, `sites.py:1949-1993`, `memwatch.py:68-87` | `browser-crash-network-generic` |
| 004.6 | A network failure (a Bridge or page error, or a "could not connect" page) shall give `NETWORK`. It shall be retried after 2, 4 and 8 s, cancellable at once, and only for idempotent tier 0–1 steps. Otherwise the person is asked. | F: the network is dropped for 5 s, then for 60 s | `autopilot.py:81, 862-869` | `browser-crash-network-generic` |
| 004.7 | A tool failure (a capability that failed with evidence) shall be replanned at most twice, within the model-call budget. Without a model, the plan shall be held with the reason. | U | `autopilot.py:871-905` | `browser-crash-network-generic` |
| 004.8 | A context change (`TARGET_CHANGED`, `PAGE_CHANGED`) shall either reacquire the target from the produced output through a tier 1 step, or ask. It shall never act on the new target. | F: the window is switched before an approval | `autopilot.py:828-860` | `context-change-not-detected` |
| 004.9 | No duplicate submissions. A capability whose method sends, submits, publishes or deletes shall be `idempotent=False` and tier 3. Its UNVERIFIED or TIMED_OUT outcome shall never be retried automatically, and resuming shall say "it may have been sent; check before I try again". | U on the registry; F: a send that times out | `registry.py:938-939`, `dictation.py:844-864` | `send-unreadable-box-counted-sent` |
| 004.10 | A plan that cannot go on shall end `held`, with its reason and the next safe action ("say resume the task once Firefox is open"), whenever any step is still recoverable. | U | `autopilot.py:993-1066` | `browser-crash-network-generic` |

## 7. REQ-P8-005: Project-scoped memory

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 005.1 | Context items shall be keyed by `(scope, item)`. The scope is the approved project root that contains the item's path, or the current project; otherwise `session:<id>`. The file moves to `contextstore` schema 2. Version 1 rows are migrated: an item with a path inside an approved root gets that root, and any other item gets `session:legacy`. | U: migration fixtures | `contextstore.py:50, 418-419, 469-514` | `no-task-or-project-separation`, `schema-no-migration` |
| 005.2 | The planner shall see only the current scope's items, as quoted data, each with its age. | U | `autopilot.py:239-254` (`_data`, `plan_prompt`) | `no-task-or-project-separation` |
| 005.3 | Corrections: "no, the folder is X" and "use the X folder" shall resolve through `folderpick` with a preview, then overwrite `place`. "That is wrong" shall forget the newest item and ask what was meant. | I | `remember.py:73-86`, `folderpick.py` | `no-explicit-correction` |
| 005.4 | "Forget this project" shall delete every item in the current scope. The file stays on `PRAGMA secure_delete=ON` (already set). | U: items of another scope remain | `contextstore.py:450, 455, 716-726` | `no-task-or-project-separation` |
| 005.5 | No contamination across projects. An item written while project P is in use shall never be offered while project Q is in use. | I: two approved roots, alternating commands | `contextstore.py:604-636` | `no-task-or-project-separation` |
| 005.6 | Provenance. Each item shall keep its capability, `action_id`, audit task id, verification level and time. A recall shall say the age when it is over a day ("from Tuesday"). | U | `contextstore.py:593-602`, `remember.py:139-174` | `no-provenance-or-age` |
| 005.7 | No unnecessary secrets. One shared secret detector shall run on every memory write, on `llm.scrub` and on command output. It covers: GitHub fine-grained and OAuth tokens, AWS keys, Slack tokens, JWTs, PEM headers, `scheme://user:pass@` URLs, and today's patterns. | U: one test per shape, including `git remote -v` output | `contextstore.py:65-91`, `files.py:317`, `llm.py:63-66, 127-129`, `commands.py:67-70` | `secret-scrub-misses-common-token-shapes` |
| 005.8 | Retention shall count from last use: reading an item for an action renews it. Expiry shall not remove an item from the running session while a task uses it. | U with a fake clock | `contextstore.py:604-645` | `retention-from-change-not-use` |
| 005.9 | Memory shall be written only from the `produced` field of a verified `StepResult`. A restored item shall fail any precondition that needs it on screen. | U | `runtime.py:383-391`, `contextstore.py:593-602` | critic C1 (stale "it") |

## 8. REQ-P8-006: Action verification and the typed action specification

| ID | Requirement | Test | Extends | Closes |
|---|---|---|---|---|
| 006.1 | Every autonomous action shall be an `ActionSpec` with every field in §8.1. Constructing one with a missing or invalid field shall fail, and so shall `from_json` on such a row. | U | `contracts.py:52-58` | critic C3 |
| 006.2 | Every capability shall state `idempotent`, `verify_level`, `method`, `expects` and `target_kind` with no default. A capability that opens a tab, closes a window, submits, sends or deletes shall be `idempotent=False`. | U over all 136 capabilities (75 registry, 61 pack) | `registry.py:151-162, 712-732, 942-946`, `packs.py:30-53` | `idempotent-default-true`, `capability-model-split` |
| 006.3 | Execution and verification shall be separate calls. `verify` shall run within a time limit (its own, default 5 s). An exception or timeout in `verify` shall write a record with evidence `verify error: <type>` and give UNVERIFIED. | U: a raising verify writes one record | `runtime.py:418-442` | `verify-exception-unlogged` |
| 006.4 | Outcomes (§8.4): a step at tier 2 or higher shall be VERIFIED_SUCCESS only at level `effect`. A step that was only delivered shall be UNVERIFIED and reported as "I could not confirm it". | U: tier × level table | `contracts.py:18-25, 91-123` | `self-confirming-verifies`, REQ-P7-002.2 |
| 006.5 | Saving shall be verified by the unsaved mark leaving the same window's title, or by the file's modification time changing. A new dialog shall give UNVERIFIED ("a dialog asks where to save"), and a cancelled dialog VERIFIED_FAILURE (REQ-P7-004.1, 004.5). | U: untitled document, cancelled dialog, read-only folder | `keyactions.py:856-871` | `save-verified-as-key-delivery` |
| 006.6 | `send_message` shall be VERIFIED_SUCCESS only when the box was read back empty with focus held. "Could not read" shall give UNVERIFIED. | U | `dictation.py:844-864, 1046-1079` | `send-unreadable-box-counted-sent` |
| 006.7 | `open_file` shall compare the workspace part of the title with the requested root, and compare against the windows that existed before the start. | U: two projects that each have a README.md | `editor.py:22-79`, `fileagent.py:546-585` | `open-file-wrong-window-success` |
| 006.8 | When an exact address is cheap to read (the Bridge, or the results page's address line), page success shall require it. A title-only match shall be UNCERTAIN, which gives UNVERIFIED. | U on `pageverify.judge` | `pageverify.py:155-233` | `title-only-sibling-success` |
| 006.9 | Each audit record shall add these fields to today's: `action_id`, `plan_id`, `grant` digest, `verify_level` reached, `failure`, target fingerprint, and a before and after summary (window id, plain title, sanitized URL). Private capabilities keep lengths only. | U | `runtime.py:444-463`, `audit.py:38-51` | NFR-004 |
| 006.10 | A step stopped after `run()` started shall be logged with its capability, arguments and step id, and classified UNVERIFIED, not CANCELLED. | U | `runtime.py:230-237, 418-442` | `stop-midstep-record-unnamed` |
| 006.11 | A single command whose verification fails shall add "I could not confirm it" and the evidence to its reply. | U | `runtime.py:393-416` | `unverified-reply-spoken-as-is` |
| 006.12 | File moves (organize, move it back) shall use `filejournal.move_noreplace`, with an identity check before and after, as `fileops` does. | U: a source replaced mid-move loses nothing | `organize.py:50-121` | `organize-link-unlink-race` |

### 8.1 The typed action specification: fields

`ActionSpec` is defined in `PHASE8_ARCHITECTURE.md` §10.2. The field names follow Ahmad's list in REQ-P8-006.

| Ahmad's attribute | Field | Type | Set by | Rule (where it is enforced) |
|---|---|---|---|---|
| Action identifier | `action_id` | `str` | the orchestrator | `"<task_id>:<index>"`. Unique in `tasks.sqlite3`, and stable across a restart. |
| (capability) | `capability` | `str` | the registry, through the parser or `check_step` | A key of `registry.CAPABILITIES`. A model's name for a capability is accepted only after `check_step` maps it to a key. |
| Target | `target` | `TargetRef` | `Capability.bind(arguments, runtime, ctx)` | `kind` equals `Capability.target_kind`. Window targets carry an id and a pid. A `path` resolves inside an approved root. An ambiguous match is refused with a question (REQ-P7-003.7). |
| Arguments | `arguments` | `Mapping[str, str]` | the parser, then `bind` | `registry.validate()` returns `None` after binding: exact keys, no privileged keys, no `\n ; \| & $` or backquote, and allowlisted apps and sites. |
| Permission class | `tier`, `approval` | `int`, `str` | `registry.tier_for`, `policy.gate` | Computed again at bind, at approve and before the run, and the three values must agree (§8.3). A model or a page never sets it. |
| Preconditions | `preconditions` | `tuple[str, ...]` | the capability, plus the dependencies | Only names from the closed set in §8.2. Each is checked against a fresh `DesktopContext` immediately before the run. |
| Execution method | `method` | `str` | the capability | One of `keys`, `click`, `atspi`, `bridge`, `subprocess`, `file`, `model`, `speech`, `read`. The path actually used is recorded in the evidence. |
| Expected outcome | `expects` | `str` | the capability, with the arguments filled in | A sentence that can be checked; it is shown in the plan and used by "explain this step". |
| Verification method | `verify_level` (and the capability's `verify`) | `str` | the capability | `effect`, `delivered` or `self_reported` is the best level that `verify` can reach. The level actually reached goes in `StepResult.level`. |
| Timeout | `timeout_s` | `float` | the capability | Between 1 and 920 s (today's range, `registry.py`). A long step also gets the plan's remaining time as its deadline. |
| Idempotence | `idempotent`, `retry_limit` | `bool`, `int` | the capability; no default | `retry_limit > 0` only if `idempotent` and tier ≤ 1. |
| Recovery policy | `recovery` | `str` | the capability | `none`, `retry`, `reacquire`, `relaunch` or `ask`. `recovery.decide` enforces it (§8.5). |
| Audit metadata | `audit` | `AuditMeta` | the orchestrator | `plan_id`, `task_id`, `step_id`, `source`, `phrase` (display only), `created_at` |
| (approval text) | `preview` | `str` | `Capability.preview` and `goal`, plus `target.spoken()` | It must name the target, and it is part of the digest. |

**Example 1: "save the file" with an untitled Mousepad document in use.** The ids, pid and times below are
illustrations, not recorded data. `save_file` is the capability that roadmap task 6 adds in place of `key_action`'s
"save". The step is `idempotent: false` because each press on an untitled document opens Save As again.

```json
{
  "action_id": "7c1e9a40b2d3-1:2",
  "capability": "save_file",
  "arguments": {"window": "this"},
  "target": {"kind": "window", "window_id": 52428803, "pid": 48211, "title": "Untitled 1 - Mousepad",
             "app_kind": "editor", "geometry": [0, 27, 1366, 714]},
  "tier": 2, "approval": "approve",
  "preconditions": ["target_exists", "target_in_front", "no_dialog"],
  "method": "keys",
  "expects": "the unsaved mark leaves 'Untitled 1 - Mousepad', or the file's modification time changes",
  "verify_level": "effect",
  "timeout_s": 8.0, "idempotent": false, "retry_limit": 0, "recovery": "ask",
  "preview": "Save the document in the Mousepad window 'Untitled 1'.",
  "audit": {"plan_id": "7c1e9a40b2d3", "task_id": "7c1e9a40b2d3-1", "step_id": "s3", "source": "autopilot",
            "phrase": "save the file", "created_at": 1794186000.0}
}
```

In this example Ctrl+S opens a Save As dialog. The result is UNVERIFIED with `failure: "unverified"` and the evidence
"a dialog asks where to save". The plan holds, and nothing is retried.

**Example 2: "open the second result", whose target comes from an earlier step.** `pick_result` is a real
capability (tier 1, idempotent today, 30 s). Its tab is bound when the step starts, from the URL that the search step
produced.

```json
{
  "action_id": "7c1e9a40b2d3-1:1",
  "capability": "pick_result",
  "arguments": {"index": "2"},
  "target": {"kind": "tab", "bound_from": "7c1e9a40b2d3-1:0"},
  "tier": 1, "approval": "none",
  "preconditions": ["produced:url", "target_exists", "bridge_paired"],
  "method": "click",
  "expects": "a tab shows the second result's address",
  "verify_level": "effect",
  "timeout_s": 30.0, "idempotent": false, "retry_limit": 0, "recovery": "reacquire",
  "preview": "Open the second result on the results page.",
  "audit": {"plan_id": "7c1e9a40b2d3", "task_id": "7c1e9a40b2d3-1", "step_id": "s2", "source": "autopilot",
            "phrase": "open the second result", "created_at": 1794186000.0}
}
```

Phase 8 changes `pick_result` to `idempotent: false`, because every pick opens a page (`idempotent-default-true`).
Without the Bridge, `bridge_paired` fails. The step then runs on the title-only path, and a title-only match is
UNVERIFIED (006.8).

### 8.2 Preconditions: the closed set

| Name | Holds when | Read from |
|---|---|---|
| `target_exists` | The bound window, tab, file or job still exists. | `desktop.stacking()`, the Bridge tab list, `os.stat`, `agentjobs` |
| `target_in_front` | The bound window is the window in use. Needed by keys, clicks and typing. | `dictation.window_in_use` |
| `geometry_unchanged` | The window has not moved or been resized since binding. Needed only by coordinate clicks. | `desktop.geometry` |
| `no_dialog` | No new modal window sits over the target. | `desktop.popups` |
| `bridge_paired` | The Bridge add-on answered within 2 s. | `bridge.BrowserBridge.connected`, `snapshot` |
| `produced:<key>` | An earlier step produced `<key>` (url, title, path, window_id, job_id). | `tasks.sqlite3` `produced` |
| `project_approved` | The path or project lies inside `config/approved-roots.txt`. | `projects.py` |
| `headroom` | `memwatch.launch_headroom` does not object to `Capability.cost_mib`. | `memwatch.py:68-87` |
| `focus_field` | AT-SPI reports a focused editable field in the target. | `a11y.focused_field_in` |
| `selection` | The person asked for the selection. This is the only case in which it is read. | `browse.run_read_selection` path |

### 8.3 Permission classes

| Tier | Class | Approval | Examples on main | Notes |
|---|---|---|---|---|
| 0 | read | none | `read_page`, `list_results`, `summarize_page` | Allowed in read-only mode |
| 1 | reversible act | none | `pick_result`, `page_control`, `launch_application` | Blocked in read-only mode (`policy.py:12-13`) |
| 2 | consequential | "approve" | `close_window`, `save_summary_file`, `run_tests`, `move_files` | A lease may cover `run_tests`, `apply_change` and `undo_change` (`approvals.py:43`) |
| 3 | submit, send, delete, publish, install | "approve submit" | `send_message`, `submit_form`, `start_agent_job`; clicks whose labels publish or push (`clicks.py:40-50`) | Never leased and never retried (AGENTS.md §6) |
| 4 | never | none exists | privileged arguments, refused labels | `policy.gate` blocks (`policy.py:8-9`) |

### 8.4 Outcome rules

| Tier | Level reached | Verified | Outcome |
|---|---|---|---|
| any | any | not run (refused) | BLOCKED |
| any | any | waiting for approval | WAITING |
| 0 | `self_reported` or better | yes | VERIFIED_SUCCESS |
| 1 | `delivered` or `effect` | yes | VERIFIED_SUCCESS |
| 1 | `self_reported` | yes | UNVERIFIED |
| 2–3 | `effect` | yes | VERIFIED_SUCCESS |
| 2–3 | `delivered` or `self_reported` | yes | UNVERIFIED ("I could not confirm it") |
| any | any | `verify` said no, with evidence of no effect | VERIFIED_FAILURE |
| any | any | `verify` raised or timed out, or there is no read-back | UNVERIFIED |
| any | any | the step's own timeout | TIMED_OUT (treated as UNVERIFIED for retries) |
| any | any | stopped before `run()` started | CANCELLED |
| any | any | stopped after `run()` started | UNVERIFIED (006.10) |

### 8.5 Recovery policy

`recovery.decide` is the only place these rules live (NFR-001).

| Failure | Condition | Decision |
|---|---|---|
| `target_changed`, `precondition` | any | Ask. Bind again and ask for approval again. Never act on the new target. |
| `page_changed` | `recovery == "reacquire"` and a produced URL exists | Reopen the URL with an idempotent tier 1 step, verify it, then check the preconditions again. Otherwise ask. |
| `app_missing` | any | Ask ("Firefox is not open; open it?"). |
| `app_crashed` | the first time in this plan, and headroom allows it | Relaunch once and reacquire. Otherwise ask. |
| `network` | idempotent and tier ≤ 1 | Retry after 2, 4 and 8 s, cancellable. Otherwise ask. |
| `auth_wall` | any | Ask. Credentials are never typed. |
| `timeout`, `unverified` | idempotent, tier 0, and retries left | One retry. Otherwise ask. A submission is never retried. |
| `tool` | a model is ready and the budget is left | Replan (at most 2), and validate the new steps again. Otherwise hold with the reason. |

## 9. Nonfunctional requirements, refined

| ID | Requirement | Test | Extends |
|---|---|---|---|
| NFR-001.1 | Every step shall end in exactly one terminal outcome (§8.4), written to `tasks.sqlite3` and the audit log. | U, F | `contracts.py`, `orchestrator.py:113-188` |
| NFR-001.2 | Failure handling shall go through `recovery.decide` only. No capability or loop decides retries on its own. | U: a grep test finds no retry loop outside `runtime._attempts` and `recovery.py` | `runtime.py:393-416`, `autopilot.py:828-860` |
| NFR-001.3 | The benchmark (roadmap task 13) shall show 0 false successes, 0 duplicate submissions and 0 actions on an unintended target. | F, M | `scripts/browser_trials.py` |
| NFR-002.1 | Least privilege. Tiers come from code. The supervision path cannot approve. Plan approval covers only tier 0–1 steps. Each capability gets only its declared arguments. | U | `registry.py`, `policy.py`, `approvals.py` |
| NFR-002.2 | Page, file and model text shall reach any model only through one quoting helper that escapes its closing tag. Produced values may fill a `TargetRef` but can never add a step or raise a tier. | U: injection pages and files that try to close the tag | `autopilot.py:239-246`, `codehelp.py:242`, `assistant.py:289-291` |
| NFR-002.3 | The Bridge server shall prove it holds the token before the add-on answers: HMAC over a nonce. | U, L | `bridge.py:342-350`, `browser-extension/voice-os-bridge/background.js` |
| NFR-003.1 | A baseline shall be measured before any target is set: idle CPU with the supervision grammar live; the window's RSS; `observe()` latency (p50, p95); per-step overhead; checkpoint writes; spoken stop to last effect; and the worst combined load (speech-to-text, a local model, Firefox with the add-on, one agent job) on this 7.4 GiB laptop. | M, recorded in TESTLOG | `memwatch.py:110-125`, `scripts/soak.py` |
| NFR-003.2 | *Provisional* ceilings, to be confirmed against the baseline: per-step overhead at most 100 ms p95, not counting Bridge and AT-SPI waits; window RSS up by at most 10 MiB; idle CPU up by at most 5 % of one core with the grammar live. The Stop button keeps its target of under 500 ms from stop to last effect (AGENTS.md §4; 3.4 ms measured, `TESTLOG.md:43`). The spoken-stop target is set after measuring. | M | — |
| NFR-003.3 | Every launch, tab-opening step and agent job shall pass the `headroom` precondition. Agent-job output files shall be capped. | U | `memwatch.py:68-87`, `agentjobs.py:39, 692, 886-923` |
| NFR-004.1 | For every step, the audit log and the task store together shall answer: what was requested (phrase, goal); what was authorized (grant digest, phrase, tier); what was attempted (spec, method); what was observed (before and after); what was verified (level, evidence); and why it succeeded, failed or stopped (outcome, failure). | U: a checker runs over every benchmark run | `runtime.py:444-463` |
| NFR-005.1 | No new orchestration layer, background service, process or long-lived thread. No Protocol without two implementations in the repository (AGENTS.md §4). | Review checklist | — |
| NFR-005.2 | `ptt.py` (1,987 lines) and `autopilot.py` (1,159 lines) shall not grow. | U: a size-budget test reads both files' line counts | — |
| NFR-006.1 | Each confirmed defect closed by Phase 8 shall have a regression test whose name or docstring carries the finding id. | Review checklist, grep | `tests/` |
| NFR-006.2 | Tests shall write only to temporary state directories. Live and synthetic results shall be reported separately, with synthetic speech labelled. | U: a guard fixture fails any write under the repository's `state/` | `tests/test_autonomy.py` (orchestration low finding) |

## 10. Traceability: Phase 8 audit findings

Every `where=phase8` finding is listed with the requirement that closes it and the roadmap task that builds the fix.
"Future" points to `docs/AIOS_FUTURE_ROADMAP.md`. "Closed on main" means a Phase 7 commit on main already fixed it.

| Audit | Finding | Requirement | Task |
|---|---|---|---|
| desktop | `approval-target-not-bound` | 001.7, 001.8 | 5 |
| desktop | `token-kills-launched-apps` | 003.6 | 9 |
| desktop | `save-verified-as-key-delivery` | 006.5 | 6 |
| desktop | `close-terminal-wrong-window` | 001.5, 002.7 | 5 |
| desktop | `send-unreadable-box-counted-sent` | 006.6, 004.9 | 6 |
| desktop | `observation-freshness-unused` | 001.1, 001.3, 001.4 | 6 |
| desktop | `capability-model-split` | 006.1, 006.2 | 1, 2 |
| desktop | `open-file-wrong-window-success` | 006.7 | 5 |
| desktop | `type-text-double-paste` | 006.3 (text read-back) | 4 |
| desktop | `verify-exception-unlogged` | 006.3 | 6 |
| desktop | `stop-midstep-record-unnamed` | 006.10 | 6 |
| desktop | `x11-calls-unbounded` | 001.10 | 6 |
| desktop | `window-cls-always-empty` | 001.10 | 5 |
| desktop | `unverified-screen-text-logged` | 001.9 | 2 |
| desktop | `memory-guard-coverage` | NFR-003.3 | 9 |
| desktop | `browser-actions-ignore-app-in-use` | 001.6, 001.7 | 5 |
| desktop | `self-confirming-verifies` | 006.4, 002.5 | 6 |
| desktop | `idempotent-default-true` | 006.2 | 2 |
| desktop | `clipboard-text-only-restore` | 001.9 (read policy) | 4 |
| desktop | `terminal-read-policy-inconsistent` | 001.9 | 6 |
| desktop | `context-polling-not-shared` | 001.4 | 6 |
| desktop | `action-interface-test-gaps` | NFR-006.1 | 13 |
| orchestration | `restart-loses-navigation-context` | 004.1, 004.3, 004.4 | 7 |
| orchestration | `no-spoken-supervision-while-running` | 003.1 | 14 |
| orchestration | `missing-supervision-commands` | 003.1, 003.3, 003.5, 003.7 | 14 |
| orchestration | `show-plan-shows-one-step` | 002.6, 003.10 | 14 |
| orchestration | `context-change-not-detected` | 001.6, 002.3, 004.8 | 3 |
| orchestration | `browser-crash-network-generic` | 004.5, 004.6, 004.7, 004.10 | 8 |
| orchestration | `restore-loses-results-and-time` | 003.8 | 7 |
| orchestration | `no-plan-time-budget` | 002.8 | 9 |
| memory | `no-task-or-project-separation` | 001.2, 005.1, 005.2, 005.4, 005.5 | 10 |
| memory | `no-explicit-correction` | 005.3 | 12 |
| memory | `taskstore-partial-corruption-handling` | 004.1, 004.2 | 7 |
| memory | `retention-from-change-not-use` | 005.8 | 10 |
| memory | `no-provenance-or-age` | 005.6 | 12 |
| memory | `preferences-session-only` | outside REQ-P8-005 ("if Phase 8 needs it") | Future 11 |
| memory | `schema-no-migration` | 005.1, 004.1 | 10 |
| memory | `write-through-blocks-reply` | NFR-003.1 (measure; the audit judged it acceptable as is) | 13 |
| agents | `no-memory-headroom-check` | NFR-003.3 | 9 |
| agents | `generic-stop-ends-jobs-silently` | 003.9 | 14 |
| agents | `marks-in-folder-path` | 002.7 (the refusal says which argument) | 2 |
| agents | `claude-hardening-options` | outside the six requirements (needs a live check) | Future 13 |
| agents | `no-login-check-or-done-notice` | outside the six requirements | Future 13 |
| agents | `job-output-unbounded` | NFR-003.3 | 9 |
| safety | `click-labels-miss-git-and-publish-words` | closed on main by `7d439f3` (`clicks.py:40-50`); its tests are kept | — |
| safety | `secret-scrub-misses-common-token-shapes` | 005.7 | 12 |
| safety | `organize-link-unlink-race` | 006.12 | 6 |
| safety | `file-approval-on-counts-only` | 006.9; the preview names up to three files (§8.1 `preview`) | 1 |
| safety | `form-submit-approval-bound-to-pid` | 001.7, 001.8 | 5 |
| safety | `unescaped-quoted-data-delimiters` | NFR-002.2 | 11 |
| safety | `unverified-reply-spoken-as-is` | 006.11 | 6 |
| safety | `install-tier-and-prompt` | a decision for Ahmad (critic C9); task 2 records the tier he chooses | 2 |
| safety | `stale-hardcoded-pids` | 001.5 (identity by profile path and command line, not old pids) | 5 |
| bridge | `addon-trusts-any-listener` | NFR-002.3 | 6 |
| bridge | `web-forms-not-covered` | 001.7 (a typed fill bound to an approval; password and payment fields refused) | 4 |
| bridge | `download-results-tier1` | 8.3 (`tier_of` reads the destination's extension) | 2 |
| bridge | `title-only-sibling-success` | 006.8 | 6 |
| speech | `speech-01` | 003.1 | 14 |
| speech | `speech-02` | NFR-003.1, NFR-003.2 | 14 |
| speech | `speech-04` | 002.7 | 3 |
| speech | `speech-06` | 002.7 | 3 |
| speech | `speech-07` | 003.2 | 14 |
| tests | `T1` | NFR-006.1 (flow variants: failed pick, cancel before approve, crash and resume, no Bridge) | 13 |
| tests | `T5` | NFR-006.1 (the stand-in add-on goes silent during a pick) | 13 |
| tests | `T6` | NFR-006.1 (a real read-only folder) | 13 |
| tests | `T7` | NFR-006.1 (stronger assertions) | 13 |
| critic | `C2` | 001.7, 001.8, 002.4 | 1, 5 |
| critic | `C3` | 002.1, 006.1, 006.2 | 1, 2, 6 |
| critic | `C4` | 003.1, 003.6 | 9, 14 |
| critic | `C6` | NFR-003.1, NFR-003.3 | 9, 13 |
| critic | `C8` | 003.11 (the status line shows the Bridge connected or not) | 14 |
| critic | `C10` | NFR-006 (the harness comes before features) | 13 |

## 11. Out of scope for Phase 8

These are listed in `AIOS_FUTURE_ROADMAP.md`:
- screenshot and visual understanding;
- visual grounding;
- preferences that last across sessions;
- coding-agent orchestration beyond today's read-only jobs;
- cross-device coordination;
- ROS 2.

The audit findings marked `phase7-fix`, `docs` and `user-gate` belong to Phase 7 and its gates, not to Phase 8.
