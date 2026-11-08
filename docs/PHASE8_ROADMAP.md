# Phase 8 roadmap: 15 engineering tasks

**Status: plan only. Phase 8 implementation is not authorized until Ahmad approves the milestone.** Each milestone
below ends at a gate (AGENTS.md §3), and nothing after a gate starts without his "approved".

**Written:** 2026-11-08, on branch `docs/phase8-design`.

**Read with:**
- `docs/PHASE8_ARCHITECTURE.md`: the decision, the confirmed facts F1–F14 and G1–G11, and the types.
- `docs/PHASE8_REQUIREMENTS.md`: the requirement IDs, and finding-to-task traceability in its §10.

## 1. How effort is estimated

All figures were measured on main `a4bf428`:
- **File sizes:** `wc -l`.
- **Function spans:** Python's `ast` (first and last line of each function).

**New code** is estimated from a named existing function of the same kind, and each such figure is labelled an
estimate.

**Test lines** use two ratios measured with git:

| Kind of work | Test lines per code line | Measured from |
|---|---|---|
| Feature work | 0.7 | Phase 7's build added 3,473 test lines for 5,021 source lines (`git diff --shortstat e8fc9a3 7791bac`, `src/` and `tests/`) |
| Defect fixes | 2 | The Phase 7 fixes on main added 1,700 test lines for 787 source lines (`7791bac..a4bf428`) |

**Size classes**, counting code and tests together:

| Size | Lines |
|---|---|
| S | under 400 |
| M | 400 to 1,000 |
| L | over 1,000 |

**Calendar time is not estimated.** Phase 7 was built by parallel agents: 42 commits dated 2026-11-06 and 11-07. That
pace does not predict reviewed work that stops at gates.

**Totals over the 15 tasks** (estimates):
- about 4,300 lines of source added or changed, plus about 330 moved out of `ptt.py` and `autopilot.py`;
- about 6,100 test lines;
- together about 1.2 times Phase 7 (5,021 + 3,473 lines).

For comparison, the proposals estimated:
- A: about 1,700 lines plus 1,800 test lines;
- B: about 3,300 lines;
- C: about 4,800 lines plus 3,600 test lines.

This plan is larger than A because it adds four things:
- B's typed specs;
- every `where=phase8` finding (72);
- the benchmark;
- the certification.

**Phase 7 overlap.** Three unmerged WIP branches touch tasks 5, 6 and 9 (`PHASE8_ARCHITECTURE.md` §3.3):
- `fix/p7-cancel` (`92bfb07`), REQ-P7-001;
- `fix/p7-keys` (`bbbd562`), REQ-P7-003 and REQ-P7-005;
- `fix/p7-send` (`c14b099`), REQ-P7-002.

Their tips say "not reviewed, do not merge as is". If they land under Phase 7 first, those tasks shrink by the code
they contain:
- cancel: +368/−35 lines over 16 files;
- keys: +744/−136 over 11 files;
- send: +278/−20 over 5 files.

## 2. The 15 tasks

### Workstream A: Planning and execution

#### Task 1: Structured action specifications

**Requirements:**
- REQ-P8-006 (006.1);
- REQ-P8-002 (002.1);
- NFR-001.1;
- NFR-004.1;
- NFR-005.1 and NFR-005.2;
- critic C3.

**Objective.** Every step that the orchestrator runs is an `ActionSpec`: capability, validated arguments, a target
identity and the other contract fields. It is built once and run without parsing again. The phrase is kept for
display only.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `contracts.py` (123): `ActionRequest`, `Observation`, `classify` and `result_from_records` | 52-123 |
| `runtime.py` (826): `command` | 155-176 |
| `runtime.py`: `_claimed` | 178-203 |
| `runtime.py`: `_bind` | 205-228 |
| `runtime.py`: `_begin_step` | 313-369 |
| `runtime.py`: `_attempts` and `_once` | 393-442 |
| `approvals.py` (261): `digest`, `ask` and `grant` | 49-51, 105-127, 153-170 |
| `taskstore.py` (223) | all |
| `task.py` (34) | all |

**Files likely to change:**
- `contracts.py`, `runtime.py`, `orchestrator.py`, `ptt.py` (`_check_step` 1385-1405, `_run_one` 1407-1417),
  `taskstore.py`, `approvals.py`, `task.py`;
- the tests `test_orchestrator.py`, `test_autonomy.py`, `test_engine.py` and `test_injection.py`, which hold the
  7 `Hooks(` construction sites.

**Dependencies:**
- the M8.0 entry gate (§3);
- the harness part of task 13 (13a), for the crash tests.

**Implementation plan:**
1. Add these types to `contracts.py`, as defined in `PHASE8_ARCHITECTURE.md` §10:
   - `TargetRef`, `AuditMeta`, `ActionSpec` (with `digest`, `to_json` and `from_json`);
   - `DesktopContext`, with an `observe()` that at first fills only today's fields (window id, kind, title);
   - `Outcome` with the REQ-P7-002 states;
   - `Failure` and `StepResult`.

   Keep `Observation` as an alias, and map `SUCCEEDED`, `FAILED` and `UNKNOWN` to their new names in one table.
2. Add `Runtime.spec_for(text_or_task, ctx) -> list[ActionSpec] | str`. It generalises `_claimed`, `_bind` and the
   checks of `_begin_step`. Add `Runtime.run_spec(spec, token)`, which runs gate, approval, `_attempts` and `_once`
   with no planner call. `command()` becomes `spec_for` followed by `run_spec` for each spec.
3. `orchestrator.Hooks.run` takes an `ActionSpec` and returns a `StepResult`. `Hooks.check` is replaced by specs built
   before `start()`. `StoredTask` gains `specs`, and step numbers count across the whole plan.
4. Move `tasks.sqlite3` to schema 2 in one migration: add `plan_id`, `specs`, `results` and `produced`, and set
   `PRAGMA user_version = 2`. Task 7 fills `results` and `produced`.
5. `Broker.ask` and `grant` take the spec, and `digest_spec(spec) = spec.digest()`. The argument-only `digest` stays
   for leases.

**Unit tests:**
- an `ActionSpec` round-trips through JSON;
- `from_json` refuses a missing field, an unknown capability or a bad tier;
- the digest changes when any one of capability, arguments, target fingerprint, tier or preview changes;
- the migration from a version 1 database fixture keeps every row;
- `run_spec` never calls the planner.

**Integration tests:**
- an orchestrated 3-step sentence runs from specs, and `parse` is called once per phrase, not twice;
- a resumed task runs its stored specs.

**Acceptance criteria:**
- every orchestrated and autopilot step that runs has an `ActionSpec` stored before it runs;
- every audit record carries `action_id`;
- the full suite, `mypy --strict` and Ruff pass;
- every step ends in exactly one terminal `Outcome`, written to `tasks.sqlite3` and the audit log (NFR-001.1);
- a size-budget test keeps `ptt.py` at or under 1,987 lines and `autopilot.py` at or under 1,159 (NFR-005.2), and the
  review checklist finds no new layer, service, process, thread or single-implementation Protocol (NFR-005.1).

**Risks:**
- Steps that only the actor understands (dictation, follow-ups) have no capability. Task 2 turns them into
  capabilities, or plans refuse them.
- The `Hooks` signature change touches 7 test sites.

**Deliverable.** Typed specs end to end, the task store at schema 2, and the tests listed above.

**Effort (estimate):**
- Code: about 470 lines added or changed.
  - `contracts.py`: +200. Analogy: `pageverify.py`'s four frozen dataclasses with methods (lines 25-84, 60 lines).
  - `runtime.py`: +120, replacing parts of `command`, `_bind` and `_begin_step` (103 lines today).
  - `orchestrator._run` (113-188, 76 lines): about 40 changed.
  - `taskstore.py`: +60.
  - `approvals.py`: +20.
  - `ptt.py`: +30 net.
- Tests: about 400 (feature ratio, plus about 100 migrated).
- Size: M (about 870).

#### Task 2: Deterministic action registry

**Requirements:**
- REQ-P8-006 (006.2);
- REQ-P8-002 (002.7, refusal reasons);
- NFR-002.1;
- critic C3.

**Findings:**
- `idempotent-default-true`;
- `capability-model-split`;
- `unverified-screen-text-logged`;
- `marks-in-folder-path`;
- `download-results-tier1`;
- `install-tier-and-prompt`, whose tier Ahmad decides.

**Objective.** One `Capability` type holds the whole contract. Every one of the 136 capabilities states
`idempotent`, `verify_level`, `method`, `expects` and `target_kind`, with no default. `PackCapability` folds into
`Capability`.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `registry.py` (946): `Capability` | 151-162 |
| `registry.py`: `validate` | 165-203 |
| `registry.py`: `tier_for` | 306-323 |
| `registry.py`: `_spec` | 712-732 |
| `registry.py`: the pack merge | 942-946 |
| `packs.py` (148): `PackCapability` | 30-53 |
| `runtime.py`: `_log` and `_kept` | 444-463, 503-506 |

**Files likely to change:**
- `registry.py` and `packs.py`;
- the 18 pack modules that build the 61 `PackCapability` entries: `agentjobs`, `desktopitems`, `choose`, `context`,
  `folderpick`, `fileagent`, `orb`, `keyactions`, `hints`, `procctl`, `clispeak`, `resultlist`, `remember`,
  `fileops`, `webcatalog`, `termagents`, `webplace`, `appcatalog`;
- `runtime.py`, for privacy on every record.

**Dependencies:** task 1, for the field types.

**Implementation plan:**
1. Add the fields of `PHASE8_ARCHITECTURE.md` §10.3, and remove the defaults (`registry.py:721`, `packs.py:43`).
2. Fill all 75 `_spec` calls and 61 pack entries. Steps that open a tab, close a window, submit, send or delete get
   `idempotent=False`. The audit counted 38 idempotent capabilities at tier 1 or higher, including `close_window`
   (tier 2) and `pick_result`.
3. Fold `PackCapability` into `Capability`. The four lookups by name (`registry._control_arguments_ok` and
   `tier_for`, `runtime._bind` and `_kept`) read the fields directly.
4. Apply `private` to every record of a capability, verified or not.
5. `validate` returns which argument failed and why, so the reply says the reason, not "I cannot do that."
6. `tier_of` for `pick_result` reads the destination's extension through the Bridge. `.deb`, `.AppImage`, `.exe`,
   `.zip` and other installers or archives become tier 3.
7. Turn each actor-only phrase that plans can contain into a capability, or list it as refused in plans.

**Unit tests:**
- a contract test over all 136 capabilities: every field is present, `retry_limit > 0` only when idempotent at
  tier ≤ 1, `target_kind` is in the allowed set, and tier 3 implies `idempotent=False`;
- a private capability writes only lengths, verified or not;
- the refusal reason names the argument;
- a download destination is tier 3.

**Integration tests:**
- a plan step built from a pack capability carries its preview and its bind;
- the catalog regenerates (`scripts/capability_catalog.py`).

**Acceptance criteria:**
- removing any field from any capability fails construction or the contract test;
- `docs/CAPABILITIES.md` is regenerated;
- no capability behaves differently, except the listed tier and idempotence changes, each of which has a test.

**Risks:**
- About 136 entries are reviewed by hand, and a wrong `verify_level` misreports results. The mitigation is that
  task 6 audits each tier 2–3 capability's level with a test.

**Deliverable.** A single capability contract, the regenerated catalog, and the contract test.

**Effort (estimate):**
- Code: about 300 lines.
  - About 180 lines changed over 136 entries, about 1.3 lines each.
  - About 60 for the fold.
  - About 25 for `validate` reasons.
  - About 20 for `tier_of`.
  - About 15 for privacy.
- Tests: about 250.
- Size: M (about 550).

#### Task 3: Plan validation and dependency tracking

**Requirements:** REQ-P8-002: 002.1, 002.3, 002.4, 002.5, 002.7, 002.8 (counts) and 002.9.

**Findings:**
- `context-change-not-detected`;
- `speech-04`;
- `speech-06`.

**Objective.**
- A plan is refused, whole, before anything runs, if any step is unknown, tier 4, invalid, ambiguous or negated.
- Dependencies are explicit, as `needs` and `bound_from`.
- Plan approval covers only tier 0–1 digests.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `orchestrator.py` (272): `validate` and `check_limits` | 83-91, 59-66 |
| `taskplan.py` (500): `PlanStep` | 92-127 |
| `taskplan.py`: `order_steps` and `depends_on` | 206-243 |
| `taskplan.py`: `read_steps` | 246-306 |
| `taskplan.py`: `build_plan` | 335-373 |
| `autopilot.py` (1,159): `check_step` | 177-214 |
| `autopilot.py`: `plan` | 648-672 |
| `planning.py` (182) | all |
| `agentjobs.py`: `bind_start` | 886-923 |

**Files likely to change:**
- `orchestrator.py`, `taskplan.py`, `autopilot.py` (`check_step`, `plan`, the confirm path);
- `planning.py`, `agentjobs.py`, `ptt.py` (`_model_plan` 998-1025).

**Dependencies:** tasks 1 and 2.

**Implementation plan:**
1. `validate(specs)`: for each step, check the capability, `validate`, tier < 4, an unambiguous target, and the
   `bound_from` references. The refusal names the step number and the reason.
2. `PlanStep` gains `spec`. `verification` and `recovery` are read from the capability, not fixed text.
3. Detect cycles in `order_steps`. `depends_on` skips the dependents of a failed step and says which.
4. The plan's approval stores the digests of its tier 0–1 steps. A tier 2–3 step asks again when it is reached.
5. A request that starts with "do not", "don't", "never" or "without" is refused before planning, and so is an
   agent-job request that starts with "not" or "never".

**Unit tests:**
- one test per refusal class;
- a cycle is refused;
- a dependent is skipped with its reason;
- `describe()` shows the contract's verification text;
- a negated request reaches no planner (asserted with a fake model call counter).

**Integration tests:**
- an autopilot goal whose model JSON names one unknown step is refused whole, with 0 audit records;
- an approved plan with a tier-3 step still asks for "approve submit" at that step.

**Acceptance criteria:**
- no plan with an invalid step writes an audit record or a `running` mark;
- every plan step shows its target, approval and verification.

**Risks:**
- Refusing a whole plan for one unresolvable step may annoy the person. The reply names the step and suggests
  saying it alone.

**Deliverable.** Validated, dependency-aware plans, and the refusal tests.

**Effort (estimate):**
- Code: about 200 lines.
  - `validate` (9 lines today): about 40.
  - `taskplan`: +60.
  - The plan-approval digests: +30.
  - Limits: +20.
  - Negation guards: +30.
  - `describe`: +20.
- Tests: about 220.
- Size: M (about 420).

### Workstream B: Desktop intelligence

#### Task 4: Improved accessibility-tree interaction

**Requirements:**
- REQ-P8-001: 001.1 (focused element) and 001.3;
- REQ-P8-006: 006.3 (text read-back).

**Findings:**
- `type-text-double-paste`;
- `clipboard-text-only-restore`;
- `web-forms-not-covered`.

**Objective.**
- The focused element (AT-SPI role and name) enters `DesktopContext`, with source and time.
- Typing and selecting become capabilities with read-back.
- Web forms gain a path with approvals: the Bridge reports field labels and types (never values), and a fill is
  bound to an approval. Password and payment fields are refused.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `a11y.py` (697): `focused_in`, `Field`, `focused_field_in` | 114, 290, 469 |
| `screen.py` (558): `accessible_controls/press/focus` | 110-196 |
| `dictation.py` (1,109): `FieldDictation` and its read-backs | 191 onward, 1013-1079 |
| `desktop.py`: `paste_text` and `type_text` | 308-333 |
| `desktop.py`: `save_clipboard` and `restore_clipboard`, which `copying.py` already uses | 350-393 |
| `forms.py` (729): `FormSession` | — |
| `bridge.py`: request kinds | 315-401 |
| `browser-extension/voice-os-bridge/background.js` | — |

**Files likely to change:**
- `a11y.py`, `contracts.py` (`observe` focus), `dictation.py`, `desktop.py`, `forms.py`, `bridge.py`;
- `background.js`, `registry.py`.

**Dependencies:**
- task 1 (the context type);
- task 6 (the `observe()` sources);
- task 2 (the new capabilities).

**Implementation plan:**
1. `observe(focus=True)` reads `focused_field_in` within a 2 s cap. Snap Firefox gives source `none`.
2. Read-backs return a reason, and use `save_clipboard` and `restore_clipboard`.
3. `type_text` returns after one successful paste of the whole text.
4. Text input and selection become capabilities, with the `focus_field` precondition and read-back verification.
5. A Bridge request kind `fields` returns labels, types and required flags. A typed fill capability (tier 2, plus
   tier 3 for submit) is bound to the field digest, and password and payment types are refused.

**Unit tests:**
- `café` is pasted once;
- an image clipboard survives a read-back;
- a focus read gives a source and a time;
- the `fields` reply never carries a value;
- a password field is refused.

**Integration tests:**
- a dictated phrase into a fake field is verified by read-back;
- a stand-in form is filled after approval, and a tab switch before submit voids the grant.

**Acceptance criteria:**
- every text-input step reports a read-back level (`effect` when read back equal, otherwise UNVERIFIED);
- no form value leaves Firefox through the Bridge.

**Risks:**
- AT-SPI hangs, which is why reads are capped at 2–3 s.
- Snap Firefox does not expose fields.
- The add-on's form API needs a live check (L).

**Deliverable.** Focus in the context, text capabilities with read-back, and a typed form fill.

**Effort (estimate):**
- Code: about 320 lines.
  - Context focus: +40.
  - Read-backs: about 50 changed (`_before_cursor` 1046-1079, 34 lines).
  - `type_text`: about 10.
  - Text capabilities: +60.
  - The Bridge: +50 Python and +40 JavaScript.
  - Forms: +70.
- Tests: about 280.
- Size: M (about 600).

#### Task 5: Reliable window and application targeting

**Requirements:**
- REQ-P8-001: 001.5, 001.7, 001.8;
- REQ-P8-002: 002.7 (ambiguity);
- REQ-P7-003 and REQ-P7-005;
- critic C2.

**Findings:**
- `approval-target-not-bound`;
- `close-terminal-wrong-window`;
- `open-file-wrong-window-success`;
- `browser-actions-ignore-app-in-use`;
- `form-submit-approval-bound-to-pid`;
- `window-cls-always-empty`;
- `stale-hardcoded-pids`.

**Objective.**
- Every capability tied to a window, tab, file, project or job binds its target before the tier is computed and the
  approval asked.
- The target is part of the digest, and it is checked again immediately before the step runs.
- An ambiguous target is asked about, never substituted.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| Pack binds (11 today, e.g. `hints.bind_click_hint`) and `Runtime._bind` | `runtime.py:205-228` |
| `windows.target_window` | 25-50 |
| `apps._candidates`, which honours `title_token` | `apps.py:157` |
| `keyactions.run_key_action` | 874-910 |
| `keyactions.run_press_keys` | 920-952 |
| `pagecontrol.target_browser` | 66-81 |
| `editor.run_open_file` | 22-79 |
| `forms._arm_submit` | `forms.py:381` |
| `desktop.wm_class` | 174-177 |
| `projects.current_project` | 144 |

**Files likely to change:**
- `windows.py`, `keyactions.py`, `clicks.py`, `controls.py`, `pagecontrol.py`, `browse.py`;
- `editor.py`, `forms.py`, `extension.py`, `desktop.py`, `runtime.py`, `registry.py`.

**Dependencies:**
- tasks 1 and 2;
- `fix/p7-keys` landing or being superseded.

**Implementation plan:**
1. Write one binder function per target kind, each in its owning module:
   - window: `windows.bind_window`;
   - tab: `pagecontrol.bind_tab`;
   - file: `fileplan`;
   - project: `projects.bind_project`;
   - job: `agentjobs.bind_start`, which exists.

   Each returns a `TargetRef` or a question.
2. Give every capability tied to a window or project a `bind`. A's count is about 25.
3. `target_window` uses `apps._candidates`. Closing a terminal is refused unless it is Voice OS's own terminal or the
   person names its title.
4. `Window.cls` comes from `wm_class` (xprop).
5. Browser actions act only on the window in use, or on a named and bound Firefox window.
6. `open_file` checks the workspace part of the title against the requested root, and compares against the windows
   that existed before the start.
7. A form submit is bound to the title plus a digest of the field labels and values.
8. The PID constants are replaced by checks of the profile path and the command line
   (`extension._under_daily_firefox` and `safe_profile`, `extension.py:435-450`).
9. `Runtime.run_spec` checks `target.matches(ctx)` after approval and before `run`.

**Unit tests:**
- one binding test per target kind;
- a window switched between approve and run is refused, and asked again;
- two terminals: "close the terminal" asks which, and closes nothing;
- two projects that both have README.md: `open_file` verifies the right one;
- a recycled PID does not unblock forms.

**Integration tests:**
- on the fake desktop, a tier-3 "approve submit" for "press enter" never reaches a window opened after the approval;
- "go back" said in VS Code does not act on Firefox.

**Acceptance criteria:**
- REQ-P7-003's acceptance holds: switching windows before approval cannot redirect execution;
- REQ-P7-005's acceptance holds: no test closes an unintended terminal;
- every capability with `target_kind != "none"` has a bind and a test.

**Risks:**
- False "the window changed" stops. The benchmark (task 13) counts them, and they ask rather than fail.
- Overlap with `fix/p7-keys` (+744/−136 lines).

**Deliverable.** Bound, revalidated targets for every capability tied to a window, tab, file, project or job.

**Effort (estimate):**
- Code: about 430 lines.
  - About 25 binds of about 10 lines each, by analogy with the pack binds: 250.
  - `target_window` (26 lines): about 40 changed.
  - The terminal guard: 20.
  - `open_file`: 30.
  - Browser targeting: 25.
  - The form bind: 35.
  - `wm_class`: 8.
  - The PID checks: 20.
- Tests: about 600 (defect ratio).
- Size: L (about 1,030).

#### Task 6: Desktop state observation and action verification

**Requirements:**
- REQ-P8-001: 001.1, 001.4, 001.6, 001.9, 001.10;
- REQ-P8-006: 006.3 to 006.12;
- REQ-P7-002 and REQ-P7-004;
- NFR-002.3.

**Findings:**
- `observation-freshness-unused`;
- `context-polling-not-shared`;
- `x11-calls-unbounded`;
- `save-verified-as-key-delivery`;
- `send-unreadable-box-counted-sent`;
- `verify-exception-unlogged`;
- `stop-midstep-record-unnamed`;
- `self-confirming-verifies`;
- `title-only-sibling-success`;
- `terminal-read-policy-inconsistent`;
- `organize-link-unlink-race`;
- `unverified-reply-spoken-as-is`;
- `addon-trusts-any-listener`.

**Objective.**
- One `observe()` gives a complete `DesktopContext`, with sources and freshness.
- `verify` runs separately and within a time limit, and its result is a `StepResult` with a level.
- A tier 2–3 step succeeds only at the effect level.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `contracts.observe` | 73-80 |
| `dictation.window_in_use` | 142-163 |
| `context.read_context` (53 lines) | 1001-1053 |
| `panel._watch_screen` | 1178-1188 |
| `bridge.snapshot` | 315 |
| `pageverify.judge` | 179-233 |
| `keyactions.verify_keys` | 856-871 |
| `dictation.send` and `_before_cursor` | 844-864, 1046-1079 |
| `filejournal.move_noreplace` | — |
| `fileops` (the identity check) | — |
| `runtime._once` | 418-442 |

**Files likely to change:**
- `contracts.py`, `desktop.py`, `panel.py`, `runtime.py`, `keyactions.py`, `dictation.py`, `pageverify.py`;
- `organize.py`, `awareness.py`, `bridge.py`, `background.js`, `registry.py`.

**Dependencies:**
- tasks 1 and 2;
- `fix/p7-send` landing or being superseded.

**Implementation plan:**
1. Write the full `observe()`: window manager fields, the Bridge tab (or the title), the project and the task id, with
   a source for each.
2. The panel's 3 s poll stores the context, and `fresh()` is used by tier (REQ-P8-001.4).
3. X11 calls get a 3 s timeout. `activate` polls instead of using `--sync`.
4. `verify` runs on the worker within a time limit. An exception gives a record and UNVERIFIED. A stop after `run()`
   started is UNVERIFIED and names its step.
5. Classify outcomes by the level reached (`PHASE8_REQUIREMENTS.md` §8.4).
6. Add a `save_file` capability, verified by the dirty mark or the file's modification time.
7. `send_message` read-backs give a reason.
8. A title-only page match is UNCERTAIN.
9. `organize` moves through `filejournal.move_noreplace`.
10. Apply one read policy per window kind.
11. Add Bridge HMAC over a nonce.

**Unit tests:**
- the source of each field;
- the freshness boundaries, with a fake clock;
- a hanging xdotool times out;
- a raising verify writes one UNVERIFIED record;
- Save As gives UNVERIFIED, a cancelled dialog VERIFIED_FAILURE, and a real save VERIFIED_SUCCESS;
- an unreadable send box gives UNVERIFIED;
- a sibling title gives UNCERTAIN;
- an organize move during a save loses nothing;
- the add-on refuses a server that has no token.

**Integration tests:**
- the papers flow with a tab switch between pick and summary gives `PAGE_CHANGED`, and no wrong summary is saved;
- a tier-2 step that is only delivered is said as "I could not confirm it".

**Acceptance criteria:**
- every tier 2–3 capability has a test that shows which level it reaches;
- no tested delivered-only step at tier 2 or higher is reported as success;
- REQ-P7-004's simulated Save As cases are all classified correctly.

**Risks:**
- Stricter levels turn some of today's "Done" into "I could not confirm it". This is honest, but noisier. The
  benchmark measures the change.
- Pairing the HMAC Bridge is a live step (L).

**Deliverable.** `DesktopContext`, verification levels, `StepResult`, and the verify fixes.

**Effort (estimate):**
- Code: about 580 lines.
  - `observe`: +100 (analogy: `read_context`, 53 lines).
  - The cache: +20.
  - X11 timeouts: 40.
  - Bounded verify: +30.
  - Levels: +50.
  - `save_file`: +80 (analogy: `run_key_action`, 37 lines, plus a verify).
  - Send: 40.
  - Page checks: 30.
  - Organize: 60.
  - Read policy: 20.
  - HMAC: +60 Python and +50 JavaScript.
- Tests: about 800 (mostly defect ratio).
- Size: L (about 1,380).

### Workstream C: Autonomous reliability

#### Task 7: Persistent execution checkpoints

**Requirements:**
- REQ-P8-004: 004.1 to 004.4;
- REQ-P8-003: 003.8.

**Findings:**
- `restart-loses-navigation-context`;
- `restore-loses-results-and-time`;
- `taskstore-partial-corruption-handling`.

**Objective.**
- Each step is written before it runs, with its spec, and after it runs, with its result and what it produced.
- A restart re-establishes the saved context from what was produced (URLs), never from old window ids.
- A damaged or locked store degrades instead of stopping the window.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `taskstore.py`: `__init__` | 58-84 |
| `taskstore.py`: `mark_step` | 137-141 |
| `taskstore.py`: `_rows` | 209-223 |
| `autopilot.py`: `save` and `restore` | 361-433 |
| `autopilot.py`: `_reconcile` | 468-494 |
| `autopilot.py`: `continue_plan` | 496-512 |
| `autopilot.py`: `_settle_unknown` | 514-552 |
| `ptt._offer_resume` | 1360-1383 |
| `contextstore`'s set-aside and fallback pattern | 446-514 |

**Files likely to change:** `taskstore.py`, `autopilot.py`, `orchestrator.py`, `ptt.py`.

**Dependencies:**
- task 1 (schema 2);
- task 6 (`StepResult.produced`);
- task 13a (crash injection).

**Implementation plan:**
1. Add `TaskStore.record_result(task, index, result)`. It writes `results` and `produced` (allowlisted keys, sanitized
   URLs) in the same transaction as the step's state.
2. A locked file falls back to memory with a notice. Rows that do not parse are skipped and reported once.
3. `autopilot.json` moves to FORMAT 3: plan state plus the rounds' task ids, the start time and the last 5 results.
   FORMAT 2 files are migrated, or set aside with a notice.
4. `restore` rebuilds `TaskView` from the store. Before the next step, a tier-1 idempotent step reopens the produced
   URL, and it is verified.
5. A step left `running` becomes UNVERIFIED and is asked about. A tier-3 step is never rerun automatically.

**Unit tests:**
- the transaction writes the state and the result together;
- the locked-file fallback;
- a damaged row is skipped;
- the FORMAT 2 to 3 migration;
- the results tail is capped at 5 × 300 characters.

**Integration tests (F):**
- a crash at every step of the papers flow, then a restart and a resume;
- the results page is reopened, and "open the second result" acts on it;
- no step runs twice.

**Acceptance criteria:**
- after a crash at any step, resume reports the correct completed and pending steps with plan-wide numbers;
- no verified step runs again;
- no tier-3 step reruns without approval.

**Risks:**
- Reopening a URL can land on a changed page. Task 6's page checks catch it.
- Two stores stay: `tasks.sqlite3` holds step-level data, and `autopilot.json` refers to it.

**Deliverable.** Checkpoints with outputs, recovery-safe restore, and the crash suite.

**Effort (estimate):**
- Code: about 260 lines.
  - The store: +80.
  - `save` and `restore` (72 lines): about 80 changed.
  - Re-establishing: +60.
  - The tail and time: +20.
  - `_offer_resume`: 20.
- Tests: about 400.
- Size: M (about 660).

#### Task 8: Bounded recovery and replanning

**Requirements:**
- REQ-P8-004: 004.5 to 004.10;
- NFR-001.2.

**Finding:** `browser-crash-network-generic`.

**Objective.** Typed failures, each with a bounded and tested recovery, all in one place (`recovery.decide`). The
policy table is in `PHASE8_REQUIREMENTS.md` §8.5.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `autopilot.py`: `_PASSING` | 90-91 |
| `autopilot.py`: `_recover` | 828-860 |
| `autopilot.py`: `_wait` | 862-869 |
| `autopilot.py`: `_replan` | 871-905 |
| `autopilot.py`: `_retryable` | 1055-1066 |
| `autopilot.py`: `MAX_REPLANS` and `RETRY_WAIT_SECONDS` | 77-81 |
| `memwatch.launch_headroom` | 68-87 |
| `apps.focus_or_launch` | — |
| `sites.open_https` | 1949-1993 |

**Files likely to change:**
- `recovery.py` (new, mostly moved code);
- `autopilot.py`, which shrinks;
- `contracts.py` (failure classification);
- `pagecontrol.py`, `browse.py` (error evidence).

**Dependencies:**
- task 6 (failures and levels);
- task 7 (the produced URLs);
- task 9 (the budget).

**Implementation plan:**
1. Move the five functions above into `recovery.py` (about 160 lines).
2. Classify `Failure` from the evidence and the context. App crashed means the window and the pid are gone. Network
   means a Bridge error or a "could not connect" page. Auth wall means a login form appeared in place of the target.
3. `decide()` follows the table. The backoff of 2, 4 and 8 s is cancellable within 100 ms.
4. Relaunch once per plan, if headroom allows it, then reacquire.
5. Replan at most twice, within the model-call budget. Without a model, hold with the reason and the next safe
   action.

**Unit tests:**
- every row of the policy table;
- the backoff is cancelled mid-wait;
- no retry of a non-idempotent step, or of one at tier 2 or higher;
- the replan budget is exhausted.

**Integration tests (F):**
- the fake app is killed mid-plan: relaunch and reacquire;
- the network drops for 5 s: the plan recovers;
- the network drops for 60 s: the plan holds;
- the auth wall: ask;
- no model: hold.

**Acceptance criteria:**
- each failure class has at least one injected test;
- no injected scenario produces a duplicate submission or an action on a changed target;
- a grep test finds no retry loop outside `runtime._attempts` and `recovery.py` (NFR-001.2);
- `autopilot.py` shrinks.

**Risks:**
- Misclassification, for example a slow page taken as a network failure. Every class is conservative (ask) unless
  the step is idempotent and tier ≤ 1.

**Deliverable.** `recovery.py`, and failure-class tests.

**Effort (estimate):**
- Code: about 200 new lines (`decide` and classification about 140, relaunch and reacquire about 60), plus about
  160 moved.
- Tests: about 300.
- Size: M (about 500, without the moved code).

#### Task 9: Resource-aware execution scheduling

**Requirements:**
- REQ-P8-002: 002.8 (time and model budget);
- REQ-P8-003: 003.6;
- NFR-003.3;
- REQ-P7-001;
- critic C4 (ownership) and C6.

**Findings:**
- `token-kills-launched-apps`;
- `no-plan-time-budget`;
- `memory-guard-coverage`;
- `no-memory-headroom-check`;
- `job-output-unbounded`.

**Objective:**
- Each step owns a child cancel token.
- Launched apps are released once their window is verified.
- A plan has a wall-clock deadline, a model-call budget and a retry budget.
- Every launch, tab and agent job passes a memory headroom precondition.
- Agent-job output is capped.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `cancel.py` (50): `cancel`, `track`, `untrack` | 19-41 |
| `runtime._once` | 418-442 (the timeout at 433) |
| `panel.py`: the token per utterance | 876-883, 1140-1147 |
| Launch sites: `apps.py` | 120-130 |
| Launch sites: `sites.py` | 1956-1959 |
| Launch sites: `editor.py` | 51-53 |
| Launch sites: `projects.py` | 256-259 |
| Launch sites: `appcatalog.py` | 526-528 |
| `memwatch.py` (197): `launch_headroom` | 68-87 |
| `agentjobs.py`: `bind_start` and `run_start` | 886-961 |
| `orchestrator.MAX_SECONDS` and `autopilot` limits | — |

**Files likely to change:**
- `cancel.py`, `runtime.py`, `panel.py`, the five launch modules, `memwatch.py`, `agentjobs.py`;
- `orchestrator.py`, `autopilot.py`.

**Dependencies:**
- `fix/p7-cancel` landing or being superseded;
- for the budget part, task 3.

**Implementation plan:**
1. Add `CancelToken.child()`. `run_spec` passes a child token, and a step timeout cancels only the child.
2. Each launch site calls `untrack` once its window is verified. A test asserts it for each site.
3. The plan `Budget` is created at the start of a plan, checked between steps, and passed into long steps as a
   deadline.
4. `headroom` becomes a precondition, with `cost_mib` taken from measured RSS. The warning threshold moves above
   earlyoom's action point. The proposed 700 MiB is to be confirmed by measurement.
5. Agent jobs run with `RLIMIT_FSIZE`, and old job folders are pruned.
6. Steps stay serial. The supervision path never actuates, so no actuation lock is needed.

**Unit tests:**
- a child token is cancelled with its parent; cancelling the child leaves the parent;
- a timeout after `launch_application` leaves the process alive;
- the budget expires;
- headroom refuses a start;
- the output cap.

**Integration tests (F):**
- Firefox is cold-started by step 1, step 2 times out, then Stop: the Firefox pid stays alive;
- an agent job refused for low memory says why.

**Acceptance criteria:**
- REQ-P7-001's tests pass (stop and timeout never end a user-facing app; a repeated cancel is safe);
- a plan stops at its deadline with a held state.

**Risks:**
- A launched app is untracked only after its window is verified. A launch whose window never appears stays tracked,
  and is ended on timeout. That is intended.

**Deliverable.** Child tokens, plan budgets, and headroom preconditions.

**Effort (estimate):**
- Code: about 240 lines.
  - `cancel`: +25.
  - `_once`: 10.
  - Five sites: 30.
  - The panel: 10.
  - The budget: 60.
  - Headroom: 40.
  - Thresholds: 15.
  - Job caps: 50.
- Tests: about 450.
- Size: M (about 690).

### Workstream D: Memory and context

#### Task 10: Task-aware persistent memory

**Requirements:**
- REQ-P8-005: 005.1, 005.2, 005.5, 005.8, 005.9;
- REQ-P8-001: 001.2.

**Findings:**
- `no-task-or-project-separation`;
- `retention-from-change-not-use`;
- `schema-no-migration`.

**Objective:**
- Memory items are keyed by `(scope, item)`.
- Single commands get task ids.
- Items are written only from verified results.
- Retention counts from use.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `contextstore.py` (804): `_open` and `_read` | 469-514 |
| `contextstore.py`: `_take` and `_apply` | 526-558 |
| `contextstore.py`: `stored` and `restore` | 560-587 |
| `contextstore.py`: `after` | 593-602 |
| `contextstore.py`: `sync` | 604-636 |
| `contextstore.py`: `expire` | 638-645 |
| `ptt._context_task` | 377-384 |
| `projects.py`: approved roots | — |
| `autopilot.plan_prompt` | 247-254 |

**Files likely to change:** `contextstore.py`, `ptt.py`, `autopilot.py`, `runtime.py` (`_run` 383-391).

**Dependencies:**
- task 1 (`action_id`, task ids);
- task 6 (verified results with `produced`).

**Implementation plan:**
1. Move to schema 2 with the new table and a migration (`PHASE8_REQUIREMENTS.md` 005.1). A newer file gets its own
   notice and is not set aside.
2. Resolve the scope from the item's path or the current project.
3. Give each utterance a task id.
4. `after()` writes only from a verified `StepResult.produced`.
5. Reading an item for an action renews it.
6. The planner prompt includes only the current scope.

**Unit tests:**
- the migration fixtures;
- the scope resolution;
- no cross-scope reads;
- renewal on use;
- an unverified step writes nothing.

**Integration tests:**
- two approved roots with alternating commands: no item from project P is offered in project Q;
- a restart keeps the scopes.

**Acceptance criteria:**
- 0 cross-project items in the integration test;
- version 1 data survives the migration.

**Risks:**
- Items written before the migration may land in the wrong scope. Paths decide when they exist; everything else goes
  to `session:legacy`.

**Deliverable.** Scoped memory, schema 2, and the migration.

**Effort (estimate):**
- Code: about 255 lines.
  - The schema and migration: 120 (analogy: `_open` and `_read`, 45 lines).
  - Scope: 40.
  - Ids: 15.
  - Renewal: 30.
  - Produced-only writes: 30.
  - The prompt: 20.
- Tests: about 250.
- Size: M (about 505).

#### Task 11: Context retrieval and relevance ranking

**Requirements:**
- REQ-P8-005: 005.2;
- NFR-002.2.

**Finding:** `unescaped-quoted-data-delimiters`.

**Objective:**
- A deterministic ranker picks which context reaches the planner and which item "it", "that" or "the file" refers to.
- Everything quoted passes through one escaping helper.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `autopilot._data` | 239-245 |
| `autopilot.plan_prompt` | 247-254 |
| `autopilot.MAX_OBSERVATION` (3,500 characters) | 86 |
| `context.read_context` | 1001-1053 |
| `contextstore.stored` | 560-578 |
| `remember._history` | 129-137 |
| `codehelp.py` (`<page_text>`) | 242 |
| `assistant.py` | 289-291 |
| `fixes.py:199`, `testgen.py:84` | — |

**Files likely to change:**
- `autopilot.py`, `contextstore.py`, `remember.py`;
- `codehelp.py`, `assistant.py`, `fixes.py`, `testgen.py`.

**Dependency:** task 10.

**Implementation plan:**
1. Write `rank(items, ctx, capability)`. The current scope is a filter, not a score. Then sort by:
   1. the target kind matching the capability's `target_kind`;
   2. the same task;
   3. the verification level, `effect` first;
   4. recency.

   Fixed tie-breaks keep the order deterministic.
2. Resolving "it" uses the top-ranked item only if it is fresh, or if it is on screen when the precondition needs
   that. Otherwise the person is asked.
3. The planner's observation is assembled from the ranked items within the 3,500-character limit.
4. Write one `quote(tag, text)` helper that escapes its closing tag, and replace the 5 call sites.

**Unit tests:**
- the ranking order on fixed fixtures;
- the tie-breaks;
- a stale item is not resolved;
- every quoting site escapes `</tag>`.

**Integration tests:**
- after a restart, "summarize it" with a restored page that is not on screen asks instead of acting;
- an injection page tries to close the tag and the escape holds.

**Acceptance criteria:**
- the same inputs always give the same ranking;
- no quoted block can be closed by its own content.

**Risks:**
- A ranking that is too strict asks more often. The benchmark counts the questions asked.

**Deliverable.** The ranker, and the quoting helper.

**Effort (estimate):**
- Code: about 200 lines (the ranker 110, quoting 50, assembly 40).
- Tests: about 200.
- Size: M (about 400).

#### Task 12: Memory provenance, correction and deletion

**Requirements:** REQ-P8-005: 005.3, 005.4, 005.6, 005.7.

**Findings:**
- `no-explicit-correction`;
- `no-provenance-or-age`;
- `secret-scrub-misses-common-token-shapes`.

**Objective:**
- Every item says where it came from and how old it is.
- The person can correct it ("no, the folder is X") and delete a project's memory.
- One secret detector protects every store and every cloud-bound text.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `remember.py` (470): `match` | 73-86 |
| `remember.py`: `run_recall_context` | 139-174 |
| `remember.py`: `run_forget_last` and `run_clear_task` | 190-243 |
| `folderpick.py` (preview) | — |
| `contextstore.py`: `forget` | 716-726 |
| `contextstore.py`: `secure_delete` | 450, 455 |
| `contextstore.py`: `_SECRET_VALUE` and `_SECRET_ENV` | 65-91 |
| `llm.scrub` (127-129) and the `_KEY_SHAPE` pattern it applies | 63-66 |
| `files.py` | 317 |
| `commands._shown` | 67-70 |

**Files likely to change:**
- `contextstore.py`, `remember.py`, `folderpick.py`;
- `llm.py`, which holds the shared detector, so no new module shadows the standard library's `secrets`;
- `files.py`, `commands.py`, `autopilot.py`.

**Dependency:** task 10.

**Implementation plan:**
1. Add a `source` column (JSON with the capability, `action_id`, the audit task id and the level). Recall says the
   age when it is over a day.
2. Correction phrases resolve through `folderpick` with a preview, then overwrite `place`. "That is wrong" forgets the
   newest item and asks what was meant.
3. "Forget this project" deletes the scope's items. `secure_delete` is already on.
4. Write one detector in `llm.py`: today's patterns, plus GitHub fine-grained and OAuth tokens, AWS keys, Slack
   tokens, JWTs, PEM headers and credential URLs. Every store and filter uses it.
5. Every new phrase joins the grammar and the small speech model's vocabulary, and the voice regression test checks
   them.

**Unit tests:**
- one test per secret shape, including `git remote -v` output;
- the correction preview, then the overwrite;
- forget this project leaves the other scopes;
- the age phrases.

**Integration tests:**
- spoken "no, the folder is Documents" through the actor changes the place after approve;
- a restart keeps provenance.

**Acceptance criteria:**
- every item recalled names its source capability, and its age when that is over a day;
- no tested secret shape reaches a store or a cloud prompt.

**Risks:**
- Detector false positives redact harmless text. The tests include near-misses.

**Deliverable.** Provenance, correction, deletion, and the shared detector.

**Effort (estimate):**
- Code: about 290 lines (source 40, age 30, correction 120, project forget 30, detector 70).
- Tests: about 300.
- Size: M (about 590).

### Workstream E: Evaluation and user experience

#### Task 13: Comprehensive autonomous-task benchmark

**Requirements:** NFR-001.3, NFR-003.1, NFR-003.2, NFR-006.1, NFR-006.2.

**Findings:**
- critic C10 and C6;
- `T1`, `T5`, `T6`, `T7`;
- `action-interface-test-gaps`;
- `write-through-blocks-reply` (measured only).

**Objective.**
- **13a, first:** a fault-injection fake desktop (critic C10) that can do each of these:
  - kill an app;
  - drop the network;
  - switch the window before an approval;
  - restart Voice OS at every step;
  - silence the Bridge;
  - make a folder read-only;
  - make X11 calls hang.
- **13b, later:** a scripted suite of autonomous tasks with fixed metrics, plus the resource baseline that NFR-003
  requires.

**Existing code to reuse:**

| Code | Notes |
|---|---|
| `KeyDesk` | `tests/test_keyactions.py:69` |
| The Bridge stand-in | `tests/test_bridge.py`, 237 lines |
| Fake agent CLIs | `tests/test_agentjobs.py` |
| `scripts/browser_trials.py` | the simulated 20-trial benchmark |
| `scripts/soak.py` | |
| `scripts/perf_probe.py` | |
| `scripts/voice_conditions.py` | 1,888 lines |
| `scripts/test_report.py` | |
| `memwatch.sample` | 110-125 |

**Files likely to change:**
- new test modules under `tests/`;
- extensions of `scripts/browser_trials.py`, `scripts/perf_probe.py` and `scripts/test_report.py`;
- a fixture that fails any write under the repository's `state/`.

**Dependencies:**
- 13a needs only main;
- 13b needs tasks 3 and 5–9.

**Implementation plan:**
1. **13a:** a `FaultDesk` built on the existing fakes, with switchable faults and a clock. Start with the cases in
   critic C10.
2. A temp-state guard fixture for every test.
3. **13b:** at least 30 scripted tasks across browser, desktop, files, memory and agent jobs. Each is run clean and
   under each relevant fault.
4. The metrics:
   - false successes;
   - duplicate submissions;
   - actions on an unintended target;
   - recoveries and questions asked;
   - the per-step overhead;
   - the time from Stop to the last effect.
5. A baseline script: idle CPU with the supervision grammar live; window RSS; `observe()` p50 and p95; and the worst
   combined load on 7.4 GiB. Results go to TESTLOG.

**Unit tests:** each fault switch works and resets; the metrics are computed from the audit records and the task
store only.

**Integration tests:**
- the benchmark itself;
- the Phase 7 flow variants: a failed first pick, a cancel before approve, a crash after the first summary then a
  resume, no Bridge;
- the stand-in add-on goes silent mid-pick;
- a real `chmod 0o500` folder.

**Acceptance criteria:**
- 13a is merged before tasks 7–9 start;
- 13b reports every metric for every scenario;
- the NFR-003 baseline is in TESTLOG before any NFR-003.2 ceiling is confirmed.

**Risks:**
- Fakes drift from real desktop behaviour. Task 15's live runs check the same scenarios.

**Deliverable.** The fault harness, the benchmark, the baseline numbers, and the temp-state guard.

**Effort (estimate):**
- About 600 lines for the harness (C's estimate for its fault-injection fake desktop).
- About 450 for the scenarios.
- About 250 for metrics and baseline.
- All of it is test-side code.
- Size: L (about 1,300).

#### Task 14: Voice-first execution monitoring and controls

**Requirements:**
- REQ-P8-003: 003.1 to 003.11;
- REQ-P8-002: 002.6.

**Findings:**
- `no-spoken-supervision-while-running`;
- `missing-supervision-commands`;
- `show-plan-shows-one-step`;
- `generic-stop-ends-jobs-silently`;
- `speech-01`, `speech-02`, `speech-07`;
- critic C4 (the spoken channel) and C8.

**Objective:**
- While a step runs, the person can say stop, pause, resume, cancel, status, show the plan, explain, why it failed,
  retry, and summarize.
- Each answer comes from one read model (`TaskView`).
- Nothing said during a run can approve.

**Existing code to reuse:**

| Code | Lines |
|---|---|
| `panel.py` (1,299): `_begin` | 865-867 |
| `panel.py`: `_hands_free_ready` | 1116-1127 |
| `panel.py`: `_hands_free_act` | 1140-1172 |
| `panel.py`: `stop_now` | 837-848 |
| `handsfree.py` (255) | all |
| `listen.py` (303), the grammar | all |
| `ptt.py`: `_task_command` | 1201-1224 |
| `ptt.py`: `_offer_resume` | 1360-1383 |
| `ptt.py`: `next_step` | 1728-1814 |
| `ptt.py`: `status_line` | 1816-1826 |
| `autopilot.py`: `progress`, `board`, `spoken_status` | 580-641 |
| `autopilot.py`: `outcome_lines` | 1104-1136 |
| `orchestrator.Hooks.paused` and `marked` | — |

**Files likely to change:**
- `supervise.py` (new; about 173 lines moved from `ptt.py`, A's figure);
- `panel.py`, `ptt.py`, which shrinks;
- `autopilot.py` (`view`, `pause_task`, `resume_task`, `retry_step`), `listen.py`, `parse.py`.

**Dependencies:**
- tasks 3 and 7 (the plan state for `TaskView`);
- task 9 (child tokens, so a stop is safe);
- the `speech-02` measurement from 13a.

**Implementation plan:**
1. `_hands_free_act` starts the same per-utterance worker as push-to-talk, instead of running `accept()` in the
   listening thread.
2. While a worker runs, push-to-talk and hands-free decode with the supervision grammar only, and `supervise.route`
   handles the words:
   - stop and cancel call `Actor.halt()`;
   - pause sets the flag that `orchestrator.Hooks.paused` reads;
   - the other phrases read `TaskView`.
3. `TaskView` is published under a lock at `Session.note` and `Orchestrator._mark`.
4. The indicator shows "listening for stop and pause", and listening stays muted while Voice OS speaks.
5. A stop that ends an agent job names it.
6. The status line shows the Bridge connected or disconnected (critic C8).
7. Measure the time from a spoken stop to the last effect with synthetic audio (`scripts/voice_conditions.py`).
   Shorten endpointing for the stop grammar only if the measurement asks for it.

**Unit tests:**
- `route()` for each phrase, on a hand-built `TaskView`;
- "approve", "don't approve" and "don't stop" during a run do nothing;
- retry after an effect that already happened does not run again;
- the grammar words are in the small model.

**Integration tests:**
- a fake 10 s step plus each phrase: pause holds before the next step, cancel ends with the launched app alive, and
  "show the plan" lists all steps;
- hands-free stays ready while the worker runs.

**Live checks (L, MANUAL-PENDING):** spoken stop, pause and status during a real plan, with the microphone and the
indicator visible.

**Acceptance criteria:**
- every supervision phrase works mid-step in the integration tests;
- 0 approvals are granted from the supervision path;
- the spoken-stop latency is measured and recorded;
- `ptt.py` and `autopilot.py` do not grow.

**Risks:**
- The microphone hears Voice OS's own prompt. Listening stays muted while it speaks.
- CPU cost of decoding during runs; measured in 13.
- The live microphone is still unproven (critic C1).

**Deliverable.** Spoken supervision, `TaskView`, `supervise.py`, and the stop measurement.

**Effort (estimate):**
- Code: about 340 net new lines (A's estimate for supervision is +330), plus 173 moved.
  - `panel.py`: 60.
  - `autopilot` view and controls: 90.
  - The grammar: 30.
- Tests: about 380.
- Size: M (about 720).

#### Task 15: End-to-end acceptance and reliability certification

**Requirements:**
- all of REQ-P8-001..006 and NFR-001..006;
- critic C1.

**Objective.**
- Decide whether Phase 8 is accepted, from automated results plus live checks that Ahmad runs.
- Produce the Phase 8 deliverables named in `AIOS_REQUIREMENTS_PHASE7_8.md` §9:
  - `PHASE8_IMPLEMENTATION_PLAN.md`;
  - `PHASE8_TEST_STRATEGY.md`;
  - `PHASE8_ACCEPTANCE_CRITERIA.md`;
  - `PHASE8_RISK_REGISTER.md`;
  - `STATUS.md`, `DECISIONS.md`, `TESTLOG.md`.

**Existing code to reuse:**
- `scripts/test_report.py` (results by subsystem, JUnit);
- `scripts/live_session.py`, `scripts/acceptance_auto.py`, `scripts/acceptance_guide.py`;
- `docs/MANUAL-ACCEPTANCE.md`, `docs/PHASE7_MICROPHONE_ACCEPTANCE.md`.

**Files likely to change:**
- `scripts/test_report.py`, which maps requirement IDs to test IDs;
- `scripts/acceptance_guide.py`;
- `docs/`.

**Dependency:** tasks 1–14.

**Implementation plan:**
1. Generate an acceptance matrix: each refined requirement, its tests, the last result, and whether it is automated,
   simulated or live.
2. Run the benchmark (13b) clean and under faults.
3. Write numbered live steps, MANUAL-PENDING until Ahmad reports:
   - the Bridge paired, and 20 live browser trials;
   - microphone supervision;
   - one real agent job;
   - a live crash and restart during a plan;
   - the indicator in every mode.
4. Write a reliability report with every metric, the resource figures against the baseline, and any remaining
   failures, each with its disposition.

**Unit tests:** the matrix generator finds every requirement ID and flags any requirement without a test.

**Integration tests:** the full suite, `mypy --strict` and Ruff; the benchmark.

**Acceptance criteria:**
- every requirement has a passing automated test, or an explicit disposition from Ahmad;
- the benchmark shows 0 false successes, 0 duplicate submissions and 0 wrong-target actions;
- the live checks are reported by Ahmad, never marked passed by the agent (AGENTS.md §5);
- the docs distinguish implemented, automatically tested, live tested, accepted and blocked.

**Risks:**
- The live checks depend on Ahmad's time and on the Bridge pairing.
- A live failure reopens a task.

**Deliverable.** The acceptance matrix, the reliability report, the §9 documents, and the gate output.

**Effort (estimate):**
- About 250 lines of script changes (`test_report.py` today plus the mapping).
- About 400 lines of documents.
- Live sessions of about 2 hours with Ahmad. The 20-trial live run alone takes about 6 minutes of desktop time
  (`docs/STATUS.md`).
- Size: S in code.

## 3. Dependency order and milestones

```mermaid
flowchart LR
  G0["M8.0 entry: Ahmad approves; Phase 7 WIP fixes landed or superseded"] --> T13a["13a fault harness"]
  G0 --> T1["1 action specs"]
  G0 --> T9a["9 child tokens"]
  T1 --> T2["2 registry contract"]
  T2 --> T5["5 targeting"]
  T13a --> T5
  T1 --> T6["6 observation and verification"]
  T2 --> T6
  T2 --> T3["3 plan validation"]
  T6 --> T4["4 accessibility"]
  T6 --> T7["7 checkpoints"]
  T13a --> T7
  T3 --> T9b["9 budgets and headroom"]
  T7 --> T8["8 recovery"]
  T9b --> T8
  T3 --> T14["14 supervision"]
  T7 --> T14
  T9a --> T14
  T6 --> T10["10 scoped memory"]
  T10 --> T11["11 retrieval"]
  T10 --> T12["12 provenance"]
  T8 --> T13b["13b benchmark"]
  T14 --> T13b
  T12 --> T13b
  T13b --> T15["15 certification"]
```

| Milestone | Tasks | Ends at |
|---|---|---|
| M8.0 entry | — | Ahmad approves Phase 8. Phase 7 Gate A: `fix/p7-cancel`, `fix/p7-keys` and `fix/p7-send` reviewed and landed, or folded into M8.1 by his choice. |
| **M8.1 Bound steps and safe stop** | 13a, 1, 2, 5, and 9 (child tokens and launched-app ownership) | Gate: the root causes C2, C3 (contract part) and C4 (ownership part) closed |
| M8.2 Observed effects and checkpoints | 6, 3, 7, 4 | Gate |
| M8.3 Recovery and supervision | 9 (budgets and headroom), 8, 14 | Gate, plus live microphone checks |
| M8.4 Project memory | 10, 11, 12 | Gate |
| M8.5 Certification | 13b, 15 | Gate C-style release decision by Ahmad |

M8.4 depends only on tasks 1 and 6. It may run beside M8.3 if Ahmad wants two streams. Everything else is serial,
because `runtime.py`, `ptt.py` and `autopilot.py` are shared.

## 4. Recommended first milestone: M8.1, bound steps and safe stop

**Why these tasks first.** The critic found three root causes behind many separate findings (`critic.json` C2, C3,
C4). Every later task builds on them:
- typed specs (task 1) and a complete capability contract (task 2) are the step contract (C3);
- target binding with revalidation (task 5) is approval binding (C2);
- child tokens with launched-app release (task 9, first part) are the ownership half of stop semantics (C4).

The spoken stop channel (C4's other half) needs live microphone acceptance, so it waits for M8.3. The fault harness
(13a) comes first, because the critic says to build it "before Phase 8 features" (C10).

**Order inside M8.1:**
1. 13a.
2. Task 1.
3. Task 2.
4. Task 9 (tokens), in parallel with task 2.
5. Task 5.

**Exit criteria:**
1. Every orchestrated and autopilot step runs from a stored `ActionSpec`. `parse` runs once per phrase.
2. All 136 capabilities state `idempotent`, `verify_level`, `method`, `expects` and `target_kind`, with no defaults.
   Tier 3 implies `idempotent=False`.
3. On the fault harness, a window switched between approval and run never redirects any capability tied to a window,
   tab, file, project or job. There is one test per target kind, satisfying REQ-P7-003's acceptance.
4. Stop, cancel and a step timeout after a launch leave the launched app running, and a repeated cancel is a no-op
   (REQ-P7-001 acceptance).
5. The full suite, `mypy --strict` and Ruff pass. `ptt.py` and `autopilot.py` do not grow. TESTLOG holds the
   commands and their real output.

**Size.** About 2,200 lines of code and tests together:
- task 13a about 600;
- task 1 about 870;
- task 2 about 550;
- the token part of task 9 about 200.

Task 5 adds about 1,030, so the milestone totals about 3,200 with task 5 included. Less applies if the Phase 7 WIP
branches land first.

**At the gate:**
- the diff summary;
- the evidence;
- the proposal for M8.2;
- multiple-choice questions for Ahmad (AGENTS.md §3).

**Phase 8 implementation, M8.1 included, is not authorized until Ahmad approves it.**
