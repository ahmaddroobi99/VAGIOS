# Gateway inventory: every acting path outside the runtime (RFC-01, unit 0)

- **Base:** `feat/aios-gateway` from `3651fb2` (code identical to `c58b4c8`; whole suite 3133 passed, 0 failed).
- **Written:** 2026-11-18 by Claude Code (GATE-1 of Phase 3), before any gateway code, for Ahmad's approval of
  RFC-01's implementation (2026-11-18: "every execution path through the same policy-enforcing boundary").
- **Sources:** C1 §2.2 (the 60 paths at `8fbc3bb`) and the test-held table `tests/test_c1_owners.py` `PATHS` (60
  entries, pinned by `test_the_table_holds_the_sixty_paths_with_well_formed_entries`), re-read at the base; then the
  modules added after the table (`git diff --stat 7a667d1 3651fb2 -- src/`: `console`, `studio`, `theater`, `nav`,
  `editorext`, `ossettings`) were read for writes, processes and desktop effects.

## 1. Count at the base: 66, not 60

The 60 of the table are all still there (the table's structural test and its site ratchet pass at the base). One
moved: "task-cancel" is `longtask.LongTasks.cancel_task` now (I-5 moved it out of `ptt.py`; the table still names
module `ptt`, whose `Actor._refuse` it calls). **Six paths came with the AIOS general-OS work and are not in the
table** (the T5 ratchet lists their modules, `console.cli`, `studio.gitcmd`, `theater.source`, but no `PATHS` row
covers what they write):

| # | New path | Entry point | What it does |
|---:|---|---|---|
| 61 | console-open-browser | `console/cli.py:open_in_browser`, `launch_file` | starts `xdg-open` or Firefox (spawn) on a private launch file it writes and removes after a timer (file_write) |
| 62 | studio-cli-analyse | `studio/cli.py:run` | read-only git (spawn), writes snapshots and `report.html` (file_write) |
| 63 | studio-console-analyse | `studio/web.py:Studio.analyze` (console `GET /apps/studio/api/analyze`) | same writes as 62, from the console |
| 64 | theater-cli-generate | `theater/cli.py:run` (`memories.keep`, `write_export`) | writes an episode memory and an exported player (file_write) |
| 65 | theater-cli-delete | `theater/cli.py:run --delete` → `theater/store.py:Memories.delete` | removes a memory file (file_write, not reversible) |
| 66 | theater-console-generate | `theater/web.py:routes.make` (console `GET /apps/theater/api/generate`) | writes an episode memory (file_write) |

**Finding F-1 (not fixed here):** the console is described as read-only ("It only reads", `__main__.py:47`;
PHASE_1_2_COMPLETION §5 item 3), but two of its GET routes (63, 66) write Voice OS's own state (Studio snapshots,
Theater memories). They write nothing of the person's and start only read-only git, so they are not privileged in
RFC-01's sense, but the claim is wider than the code. For Ahmad: keep the claim narrower ("it changes nothing of
yours; it keeps its own analyses"), or move the two writers out of GET.

`nav` (`desktopconf`, `jsonsettings`, `journal`, `manifests`, `spoken`), `editorext` and `ossettings` act only inside
registered capabilities (`set_os_setting`, `undo_os_setting`, `set_editor_setting`, `undo_editor_setting`), so they are
runtime steps (160 registered capabilities at the base, not 146).

## 2. The paths

Columns: **authorisation today** is what decides whether the path may act (the owner table `authz.OWNER_TIERS` with
`policy.question_refusal`, the owner's own mode checks, or none); **approval today** is "question" (a spoken
approve), "runtime" (each step through `Runtime._begin_step`) or "none"; **audit today** is where its effect is
recorded (`audit.jsonl` by `Runtime._log`, or by hand in `Actor._logged` / `FormSession._log` / the schedule rows;
`approvals.jsonl`; or none); **verification** is how its outcome is checked by the code that acts, by reading the
entry point; **unit** is the RFC-01 unit that migrates it, or "exempt" with the reason. Effects, category, tier,
reversibility are the table's (`PATHS`), unchanged. Tiers: the table's, the tier the effect would have as a capability.

| # | Path | Entry point | Category | Tier | Effects | Authorisation today | Approval | Reversible | Audit today | Verification | Unit |
|---:|---|---|---|---:|---|---|---|---|---|---|---|
| 1 | draft-insert-button | `panel.py:Panel._insert_draft` | text-entry-dictation | 1 | clipboard keys pointer type | own mode check | none | partial | `Actor._logged` | writer read-back | A7+ (GATE-2): types through the writer's `("writer", "type_text")`, one decision per phrase |
| 2 | field-dictation-edit | `dictation.py:FieldDictation.clear_field` and the edit words | text-entry-dictation | 1 | clipboard keys type | own mode check (`field.read_only`) | none | partial | `Actor._logged` | field read-back | A7 (GATE-2): `("field", "dictate_text")`, one decision per phrase |
| 3 | field-dictation-start | `dictation.py:FieldDictation.start` | text-entry-dictation | 1 | clipboard keys pointer type | own mode check | none | yes | `Actor._logged` | focus check | A7 (GATE-2), as 2 |
| 4 | field-dictation-type | `dictation.py:FieldDictation.insert` | text-entry-dictation | 1 | clipboard keys type | own mode check | none | partial | `Actor._logged` | field read-back | **A7** (GATE-2): `("field", "dictate_text")`: 1, typed only under its grant |
| 5 | field-read | `dictation.py:FieldDictation.read_field` | text-entry-dictation | 0 | clipboard keys | none (tier 0) | none | yes | `Actor._logged` | clipboard sentinel | exempt: tier 0 read (SPEC §9); its keys are a copy, A8 measures them |
| 6 | prototype-dictator | `dictate.py:Dictator.write`, `stop`, `_refusal` | text-entry-dictation | 1 | keys pointer type | own mode check | none | partial | none | none | Q2 (GATE-2, BC-5): `("engine", "dictate_text")` on the listen path's one gateway |
| 7 | second-launch-raise | `lifecycle.py:raise_window` | desktop-app-control | 1 | pointer | none | none | yes | none | none | exempt: brings Voice OS's own window forward on its own second launch; no voice reaches it |
| 8 | terminal-agent-dictation | `dictation.py:FieldDictation._start_terminal`, `_insert_terminal` | text-entry-dictation | 1 | clipboard keys pointer type | own mode check | none | partial | `Actor._logged` | terminal screen text | A7 (GATE-2), as 2 |
| 9 | vscode-agent-dictation | `dictation.py:FieldDictation.start_agent` (from `ptt.py:Actor._accept`) | text-entry-dictation | 1 | clipboard keys pointer type | own mode check | none | partial | `Actor._logged` | page address / focus | A7 (GATE-2), as 2 |
| 10 | writer-read-back | `writing.py:Writer.read_back` | text-entry-dictation | 0 | clipboard keys pointer | own mode check (dry run) | none | yes | `Actor._logged` | accessibility or clipboard read | exempt: tier 0 read |
| 11 | writer-revision-apply | `writing.py:Writer.approve_revision` → `_replace_revision` | text-entry-dictation | 2 | clipboard keys pointer type | owner table, own mode checks | question | yes | `Actor._logged` | exact editor read-back | **A5** |
| 12 | writer-revision-undo | `writing.py:Writer.undo_revision` → `_replace_revision` | text-entry-dictation | 2 | clipboard keys pointer type | own mode check | none (I-3) | partial | `Actor._logged` | exact editor read-back | E7 (GATE-2, BC-9): unasked only under a grant derived from the approved revision it restores (its decision kept on the `Revision`, fix round 1), spent once the draft starts to change and given back when nothing changed; else refused |
| 13 | writer-scratch-ctrl-z | `writing.py:Writer.scratch` | text-entry-dictation | 1 | keys pointer | own mode checks | none | yes | `Actor._logged` | none (Ctrl+Z sent) | A7+ (GATE-2): `("writer", "undo_typing")` |
| 14 | writer-type-mousepad | `writing.py:Writer.insert` | text-entry-dictation | 1 | clipboard keys pointer type | own mode checks | none | yes | `Actor._logged` | editor read-back | A7+ (GATE-2): `("writer", "type_text")` |
| 15 | brainstorm-apply-notes | `ptt.py:Actor._apply_notes` | text-entry-dictation | 1 | clipboard keys type | own mode checks | none | partial | `Actor._logged` | writer read-back | A7+ (GATE-2): through the writer's or the page's typing pair |
| 16 | form-fill-apply | `forms.py:FormSession.approve_fill` | browser-interaction | 2 | type | owner table, own mode checks | question | partial | `FormSession._log` | field values read again | **A4** |
| 17 | form-submit-forms-path | `forms.py:FormSession._arm_submit`, `confirm_submit` | browser-interaction | 3 | network pointer | owner table, own mode checks | question | no | `FormSession._log` | form read again after the press | **A4** |
| 18 | page-aim-click | `sites.py:PageDraft._aim` | browser-interaction | 1 | keys pointer | none of its own (kept out of restricted modes by `ptt.py` before it) | none | yes | `Actor._logged` | none | A7+ (GATE-2): `("page", "aim_field")` |
| 19 | page-type | `sites.py:PageDraft.insert` | text-entry-dictation | 1 | clipboard keys type | as 18 | none | partial | `Actor._logged` | none | A7+ (GATE-2): `("page", "type_text")` (F-2: refused in restricted modes now) |
| 20 | addon-lookup-at-plan | `amo.py:search` (from `installcap.py` planning) | search-information | 1 | network | none | none | partial | none | none | E1 (GATE-2, BC-8): `("runtime", "addon_lookup")`: 1, a decision before any network request |
| 21 | autopilot-goal | `autopilot.py` planning; `ptt.py:Actor._plan_confirm` | agent-orchestration | 2 | cloud_send | owner table (`run_plan`), `question_refusal` | none under `autonomy auto` (I-2) | partial | none | none | A6 (question) and step 4 (GATE-2): each round's request on the configured consent, `autopilot_round` |
| 22 | compose-into-mousepad | `ptt.py:Actor._compose` | text-entry-dictation | 2 | clipboard cloud_send keys pointer type | none | none (I-2) | partial | `Actor._logged` | writer read-back | step 4 (GATE-2): `compose_text` on the configured consent; typing A7+ (writer) |
| 23 | free-question-answer | `ptt.py:Actor._answer` | search-information | 2 | cloud_send | none | none (I-2) | partial | `Actor._answer` row | none | step 4 (GATE-2): `answer_question` on the configured consent |
| 24 | model-plan-local | `ptt.py:Actor._model_plan` | agent-orchestration | 2 | cloud_send | owner table (`run_plan`) | question (after the model request) | partial | `Runtime._log` (its steps) | each step's verify | A6 (question) and step 4 (GATE-2): the plan request, `plan_request`, on the configured consent |
| 25 | write-into-field-model | `ptt.py:Actor._write_into` | text-entry-dictation | 2 | clipboard cloud_send keys type | none | none (I-2) | partial | `Actor._logged` | field read-back | step 4 (GATE-2): `write_text` on the configured consent; typing A7 (field) |
| 26 | writer-rewrite-model | `rewrite.py:offer` (from `ptt.py:Actor._accept`) | text-entry-dictation | 2 | cloud_send | owner table (`rewrite_draft`), `question_refusal` | question | partial | `Actor._logged` | none | A6 (GATE-2): `rewrite_draft` through the gateway |
| 27 | bridge-start-listener-token | `bridge.py:ensure_token`, `start` (and its listener on 127.0.0.1:47863, opened by the person's `voice-os bridge on`) | system-configuration | 1 | file_write | none | none | yes | none | none | exempt: app plumbing at window start (policy.py's named writes) |
| 28 | cli-install-autostart | `lifecycle.py:set_autostart`, `set_launcher` (from `__main__`) | system-configuration | 2 | file_write | none | none | yes | none | file written | exempt: the person's typed command (named exception) |
| 29 | fileops-bind-plan-and-recovery | `fileops.py:_offer` (from `bind_organize`, `bind_move`, `bind_rename`) | filesystem | 2 | file_write | runtime gate after the bind | runtime | partial | none | none | A8 measures the plan list written before approval; the step itself: A3 |
| 30 | gui-autostart-launcher | `panel.py:Panel._answer_autostart`, `_toggle_autostart` | system-configuration | 2 | file_write settings | none | none | yes | none | file written | exempt: the person's click in the window (named exception) |
| 31 | memory-watch | `panel.py:Panel._watch_memory` | system-configuration | 1 | file_write | none | none | yes | none | none | exempt: app plumbing (its own log) |
| 32 | resume-draft-save | `resume.py:ResumeDraft.save` (from `ptt.py:Actor._accept`) | filesystem | 1 | file_write | own mode check (`persist`) | none | yes | `Actor._accept` row | path returned | A8 measures (`file_write`); an owner pair later |
| 33 | window-start-lock-and-log | `lifecycle.py` lock, `quiet_output` | system-configuration | 1 | file_write | none | none | yes | none | none | exempt: app plumbing (policy.py's named writes) |
| 34 | context-expiry-after-steps | `contextstore.py:ContextStore.after` (in `Runtime._run`'s `finally`) | persistent-memory | 0 | memory | `persists` (session-only in restricted modes) | none | no | none | none | exempt: retention after each step, no action of its own (C1 §2.2) |
| 35 | autopilot-continue-plan | `autopilot.py:Autopilot.continue_plan` (`ptt.py:Actor.__init__` hook) | agent-orchestration | 2 | memory | owner table (`resume_plan`) | question | partial | `Runtime._log` (its steps) | each step's verify | A6 (GATE-2): `resume_plan` through the gateway |
| 36 | multi-step-orchestration | `orchestrator.py:Orchestrator.start` | agent-orchestration | 1 | memory | runtime gate per step | runtime | partial | `Runtime._log` | each step's verify | A3 (its steps); the task store: exempt (Voice OS's own record) |
| 37 | startup-store-maintenance | `taskstore.py:TaskStore.interrupt_open` (from `Actor.__init__`) | persistent-memory | 1 | file_write memory | `persists` | none | partial | none | none | exempt: start-up maintenance of Voice OS's own store |
| 38 | task-cancel | `longtask.py:LongTasks.cancel_task` → `ptt.py:Actor._refuse` | approval-cancellation | 1 | memory | none (narrows only) | none | no | none | none | A6 (GATE-2): its refusal through `Gateway.reject` |
| 39 | task-forget | `longtask.py:LongTasks.offer_forget` | persistent-memory | 3 | memory | owner table (`forget_tasks`), `question_refusal` | question | no | approvals trail | none | **A6** (GATE-2): `forget_tasks`; E4 tested |
| 40 | task-pause | `supervise.py:Supervisor.pause` | approval-cancellation | 1 | memory | none (narrows only) | none | yes | none | none | exempt: narrows (holds a task); never widens |
| 41 | task-resume-or-retry | `longtask.py:LongTasks.ask_go_on` | agent-orchestration | 2 | memory | owner table (`resume_task`) | question | partial | `Runtime._log` (its steps) | each step's verify | A6 (GATE-2): `resume_task` through the gateway |
| 42 | schedule-cancel | `actorschedules.py:ActorSchedules._cancel` | task-scheduling | 2 | schedule | own mode checks | none (I-3) | no | schedule row | none | E8 (GATE-2, BC-10): cancel all asks (`cancel_schedules`); one named schedule `cancel_schedule`: 1, unasked |
| 43 | schedule-create | `actorschedules.py:ActorSchedules._offer` | task-scheduling | 2 | schedule | owner table (`create_schedule`), own mode checks | question | yes | schedule row | file written | A6 (GATE-2): `create_schedule` through the gateway |
| 44 | schedule-fire | `actorschedules.py:ActorSchedules._fire` | task-scheduling | 1 | schedule | runtime gate (unattended: never a lease) | runtime | partial | schedule row, `Runtime._log` | the step's verify | A3 (its step) |
| 45 | timers-in-memory | `everyday.py:_thread_timer` | task-scheduling | 1 | schedule | none | none | yes | none | none | exempt: in memory only, said aloud |
| 46 | cli-bridge-settings-pair | `__main__.py:main` (`bridge`) | system-configuration | 1 | file_write settings | none | none | yes | none | none | exempt: the person's typed command |
| 47 | gui-hands-free-switch | `panel.py:Panel._toggle_hands_free` | system-configuration | 1 | settings | none | none | yes | none | none | exempt: Voice OS's own switch, the person's click |
| 48 | gui-start-window-setting | `panel.py:Panel._toggle_start_window` | system-configuration | 1 | settings | none | none | yes | none | none | exempt: as 47 |
| 49 | listening-pause-resume | `ptt.py` (`_PAUSE` words) | system-configuration | 1 | settings | none | none | yes | none | none | exempt: Voice OS's own listening state, undone by "resume" |
| 50 | spoken-hands-free-switch | `layla.py:spoken_setting` | system-configuration | 1 | settings | none | none | yes | none | none | exempt: Voice OS's own switch, undone by the opposite words |
| 51 | spoken-voice-choice | `layla.py:spoken_setting` | system-configuration | 1 | settings | none | none | yes | none | none | exempt: as 50 |
| 52 | agent-jobs-watch-adopt-prune | `agentjobs.py:Board._watch`, `_watch_adopted`, `prune` | agent-orchestration | 1 | signal | none | runtime (the job's start) | partial | none | none | exempt: maintenance of jobs a granted step started (Stop's signals are exempt by name, RFC-01 §4.6) |
| 53 | agent-pipeline-later-steps | `agentpipes.py` (steps 2..n on a background thread) | agent-orchestration | 3 | cloud_send spawn | the pipeline's one tier-3 approval | runtime (first step) | partial | none | none | A8 measures (BC-7: a thread without `copy_context`) |
| 54 | quit-ends-agent-jobs | `panel.py:Panel._quit` → `ptt.py:Actor.quit` | approval-cancellation | 1 | signal | none | none | no | none | none | exempt: Quit (RFC-01 §4.6) |
| 55 | stop-halt | `ptt.py:Actor.halt`, `forms.py:FormSession.clear` | approval-cancellation | 1 | memory signal | none (never refused) | none | no | none | none | **A2** (`gateway.stop`); Stop is never refused |
| 56 | approval-deadline-heard | `panel.py:Panel._speak`, `actorschedules.py:ActorSchedules._fire` (`Broker.heard`) | approval-cancellation | 0 | (none) | none | none | yes | approvals trail | none | A6 (GATE-2): `Gateway.heard` (pass-through) |
| 57 | fix-loop-lease | `ptt.py:Actor._offer_fix_loop` (`job`) | approval-cancellation | 2 | (none) | owner table (`lease`), own mode check | question | yes | approvals trail | none | A6 (GATE-2): `Gateway.open_lease` only inside the lease question's grant |
| 58 | form-fill-preview | `forms.py:FormSession._propose`, `_change`, `_ask_fill`, `_drop_expired` | browser-interaction | 2 | (none) | owner table, own mode checks | question | yes | `FormSession._log` | none | **A4** |
| 59 | prototype-private-runtime | `engine.py:Engine.__init__`, `_dispatch` | desktop-app-control | 1 | pointer spawn | runtime gate with a private broker | runtime | partial | `Runtime._log` (in memory) | each step's verify | Q2 (GATE-2, BC-5): its runtimes on the engine's one gateway, Stop through it |
| 60 | writer-revision-preview | `writing.py:Writer.propose_revision`, `reject_revision` | text-entry-dictation | 2 | clipboard keys pointer | owner table, own mode checks | question | yes | `Actor._logged` | none | **A5** |
| 61 | console-open-browser | `console/cli.py:open_in_browser` | system-configuration | 1 | spawn file_write | none | none | yes | none | process started | exempt: the person's typed command (`voice-os console`) |
| 62 | studio-cli-analyse | `studio/cli.py:run` | filesystem | 1 | spawn file_write | none | none | yes | none | none | exempt: typed command; writes Voice OS's own analysis files, read-only git |
| 63 | studio-console-analyse | `studio/web.py:Studio.analyze` | filesystem | 1 | spawn file_write | the console's token | none | yes | none | none | exempt as 62; F-1 |
| 64 | theater-cli-generate | `theater/cli.py:run` | filesystem | 1 | file_write | none | none | yes | none | none | exempt: typed command, Voice OS's own files |
| 65 | theater-cli-delete | `theater/store.py:Memories.delete` (from `theater/cli.py:run`) | filesystem | 1 | file_write | none | none | no | none | returns whether it existed | exempt: typed command, Voice OS's own file |
| 66 | theater-console-generate | `theater/web.py:routes.make` | filesystem | 1 | file_write | the console's token | none | yes | none | none | exempt as 64; F-1 |

"A7+" marks a typing path RFC-01 does not name: A7 makes field dictation `("field", "dictate_text")`; the others type
too and need a pair each (the writer's Mousepad typing, the page draft, the brainstorm notes, the panel's insert
button). A8's observe mode measures them first (`unauthorised_effect` by `where`), as the RFC says for every path
that is neither migrated nor exempt.

## 3. Counts by unit

| Unit | Paths | Which |
|---|---:|---|
| A2 (Stop through the gateway) | 1 | 55 |
| A3 (runtime steps; these paths hand their steps to it) | 3 | 29, 36, 44 |
| A4 (forms) | 3 | 16, 17, 58 |
| A5 (writer revision) | 2 | 11, 60 |
| A6 (actor questions and their refusals, second agent) | 12 | 21, 24, 26, 35, 38, 39, 41, 42, 43, 56, 57; and 55's question side |
| A7 (field dictation, second agent) | 5 | 2, 3, 4, 8, 9 |
| A7+ (typing paths that need a pair of their own; A8 measures first) | 7 | 1, 13, 14, 15, 18, 19, 22 (typing) |
| A8 measures (no pair yet: a file write before approval, a background thread, the I-3 undo, a draft save) | 4 | 12, 29 (plan list), 32, 53 |
| I-2 fix (the model chain asked unasked; A8 records the sends) | 4 | 22, 23, 25, and 21 under `autonomy auto` |
| Q2 listen path (second agent, BC-5) | 2 | 6, 59 |
| not covered by RFC-01 (`network` has no primitive) | 1 | 20 |
| exempt (reason in the row) | 26 | 5, 7, 10, 27, 28, 30, 31, 33, 34, 37, 40, 45, 46, 47, 48, 49, 50, 51, 52, 54, 61, 62, 63, 64, 65, 66 (and 36's task store, whose primary unit is A3) |

A path can appear twice (its question and its send, its step and its store), so the column does not sum to 66. Each
path has one **primary** unit, the first named in the table's last column: A2 1 (55), A3 2 (36, 44), A4 3, A5 2,
A6 11, A7 5, A7+ 6 (1, 13, 14, 15, 18, 19), A8 4 (12, 29, 32, 53), I-2 3 (22, 23, 25), Q2 2, not covered 1, exempt 26:
1 + 2 + 3 + 2 + 11 + 5 + 6 + 4 + 3 + 2 + 1 + 26 = 66.

## 4. What this branch (GATE-1) migrates, and what it records

- **A2:** one `authgate.Gateway` per `Actor`, handed to the runtime, the forms and the writer; Stop through
  `Gateway.stop` (row 55).
- **A3:** every runtime step (so rows 29, 36, 44 and every registered capability) authorised, confirmed and run
  inside `Gateway.executing`.
- **A4, A5:** rows 16, 17, 58 and 11, 60.
- **C2 events** (`state/effects.jsonl`, schema `aios.effect-event/2`, `voice_os.authz` and `voice_os.authgate`):
  written for every decision the gateway makes and every effect it runs. Rows not yet migrated write none; their
  existing records (the audit row, the approvals trail) are unchanged.

### The effect log (C2): events, outcomes and policies

Schema `aios.effect-event/2`; the contract and its reader are `voice_os.authz` (`effect_event`, `outcomes`,
`unfinished`), the writer `voice_os.authgate.EffectLog`; both module docstrings hold the full text.

- **One action, one `correlation_id`** (the gateway's decision id), the same on every event of it; each try of it
  (a step tried again after "did not open.") is one `attempt`, numbered from 1, on the try's `attempted`, its end,
  its verify and an undo's rollback event; the decision's events carry 0. The lifecycle is
  conditional: `requested` → `authorized` | `denied` → `attempted` → `completed` | `failed` | `cancelled` →
  `verified` | `verification_failed` → `rolled_back` | `rollback_failed` (the last two on the undo's own chain, naming
  the original in `recovers`, and only for an undo whose caller names that action by its correlation id
  (`undoes_action`) and which that action declared as its rollback: never inferred from capability names; no caller
  in src names one yet, GATE-2's writer undo is the first); `recovered_unknown` is written by the next start for an
  `attempted` that has no end.
- **File.** `state/effects.jsonl`, given by every production composition root: the window, `voice-os run` and
  `voice-os listen`, which share it. A log made with no file fails every durable write, so no effect can start (a
  forgotten file fails closed); only `EffectLog.memory()`, the parts' test-only defaults, runs effects with events in
  memory, and a test pins that no production composition root relies on it.
- **Fields** (every event has all of them, "" where they do not apply): `schema`, `ts` (UTC, ms), `seq`, `pid` and
  `run` (the writer: boot, process start, a nonce of the log), `attempt`,
  `event`, `event_id`, `correlation_id`, `task_id`, `step_id`, `action_id`, `owner`, `capability`, `tier`, `effects`,
  `category`, `reversible`, `rollback`, `verdict`, `authorization` (granted, refused), `approval` (the approvals
  request id, the lease id, or "auto"), `reason` (a closed set), `execution` (started, returned, raised, cancelled,
  unknown, not started), `verification` (proved, not proved), `verify_level`, `grant_id`, `recovers`. Never
  arguments, summaries, dictated or page text, tokens, or a verify's evidence string, and no digest of the arguments
  (an unkeyed digest lets a guess at a search or a file name be confirmed; `grant_id` and `approval` link to the
  approvals trail); the gateway's own lines in the approvals trail leave their digest empty too.
- **Outcomes a reader tells apart** (`authz.outcomes`), read from an action's last try: not attempted, attempted,
  unknown, completed, failed, cancelled, verification failed, verified, rolled back. "Attempted" is an effect that started with no end recorded
  (still running, or its end was not written: it may have happened); "unknown" is the same after a later start
  recorded it. A failed acknowledgement is never read as "the effect did not happen".
- **Persistence failure.** `attempted` is written and fsync'd before the effect; if it cannot be, the effect does not
  start and the step fails closed with "I cannot keep a record of actions right now, so I will not act." Any other
  failed write marks the log unhealthy, and the gateway refuses every authorisation of tier 1 or more, or of tier 0
  with declared effects, with the same sentence, before anything is asked, until a synced write succeeds again (an
  un-synced append that succeeds proves nothing: while the log is unhealthy every request's own `requested` is
  written synced, and is that write). An attempt whose synced record failed gets a `failed` end (not started), as
  best it can, since its line may still reach the disk. Tier-0 reads with no declared effect are allowed.
- **No wait on another writer.** A write waits for the log's locks at most 0.2 s (`authgate.LOCK_WAIT`), however long
  another writer holds them (a process stopped part way through a write, a hung disk); then it fails closed: an
  `attempted` starts nothing, and an event is kept back (at most 256) and written, in its order, before the next one
  that gets the locks, while the log reads unhealthy; past 256 the oldest are dropped and the next event written
  carries how many (`lost`), and kept events are written when the log is closed and when its process ends normally.
  Stop writes no file before its safety actions: its first part (`Gateway.stop_now`: the Stop count, the grants, what
  waits) is in memory, and its records and the approvals-trail lines of the drop come after
  (`Gateway.write_stopped`); the trail, too, is written only into a regular file of this user, never waited on.
- **Durability.** Only `attempted` is fsync'd, and the folder is fsync'd when the file is made and after the rename
  at a rotation; a power cut can lose later events, never the `attempted` of an effect that started. The fsyncs come
  after the locks are let go (on the descriptor the line went through), so no writer waits for another's disk.
- **Concurrency.** One `os.write` of whole lines, through O_APPEND, under the log's lock and an inter-process
  `flock` on `effects.jsonl.lock` (mode 600) held across the size check, the rotation and the append, and only
  those: two processes never interleave lines or lose each other's rotation; `seq` follows the file for one log.
- **Ordering.** (pid, seq) orders one process's events exactly; `ts` orders processes.
- **Duplicates.** Each event has a random `event_id`; a reader reads a repeated one once. A second end of one try
  is never written over (append only) and is listed by the reader as a conflict; ends of two tries are none.
- **Crash recovery.** A gateway with a file reads it at start; for each `attempted` with no end whose writer is gone
  (its pid no longer runs the process its `run` names: another start time or boot; in this process, a closed log) it
  appends one `recovered_unknown` carrying that action's ids and contract. An attempt whose writer still runs (the
  window, while `voice-os run` starts) is left alone. Nothing is retried or undone.
- **Retention.** Past 2,000,000 bytes the file is renamed to `effects.jsonl.1` (replacing an older one): at most
  about 4 MB, the newest kept; the attempts with no end that only the replaced file held start the new one, which is
  then synced, so a long action keeps its `attempted` through any number of rotations; recovery reads both. Mode 600 (a wider one is made
  600), folders 700; written and read only when a regular file of this user, never through a link and never waiting
  on a FIFO put in its place; with its lock file, an audit sink a restricted session may write (`policy.AUDIT_SINKS`).
- **Redaction.** Every field is a name or an id of its own shape (a value of another shape, a sentence say, is left
  out whole, never kept as words), a number or a closed-set value; the composition roots also pass
  `voice_os.audit.redact` (the audit log's secret predicate), applied to every value (never to the keys, one of which,
  `authorization`, is a secret's name to it) before the event is written, and an event whose closed fields it would
  change is not written.

## 5. What GATE-2 migrated (2026-11-18)

Every row above whose unit names GATE-2 is gateway-protected: a `Gateway.authorise` decision made and recorded in C2,
its effect only inside `Gateway.executing` with that decision's grant, and Stop and revoke refusing what comes next.
That includes bringing a typing part's window forward: until fix round 1 a refused phrase still did (the auth review's
M-1, the C2 review's L2); now it is refused like the part's other effects, with the same words.
The actor's questions and the lease (A6, `voice_os.questions`), the typing parts (A7, A7+, `voice_os.phrases`), the
listen path (Q2), the model requests on the configured consent (step 4, `voice_os.consent`), the writer's undo and the
schedule cancels (E7, E8), and the add-on lookup (E1). The dormant E9 and E10 are removed. Corrected here: rows 35, 63
and 65 name `Autopilot.continue_plan`, `Studio.analyze` and `Memories.delete`; row 27 names the bridge listener.
