# Changelog

Voice OS, the voice layer for this Linux desktop (its assistant is called Layla). One version has a number so far:
**1.0.0**, the number `voice_os.__version__` reports (`src/voice_os/__init__.py`) and `pyproject.toml` declares. It is
not tagged, published or pushed. Before it, work landed as pull requests and local merges, listed below by the day they
were merged, newest first, each with its merge commit. The detail of each is in `docs/log.d/` (from 2026-11-11),
`docs/DECISIONS.md` and `docs/TESTLOG.md`.

Written 2026-11-22 from `git log --first-parent` of `250b2449` and its merge messages. Nothing here is a live result:
what needs the microphone, the screen, a paired Bridge or Ahmad is MANUAL-PENDING
([docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](docs/HARDWARE_ACCEPTANCE_CHECKLIST.md)).

## 1.0.0 — 2026-11-22 (integration base `integrate/finish-2026-11-22` at `250b2449`)

`main` `19b68814` plus four merges, then this batch's documents:

- `chore/finish-2026-11-21` (merge `8f868b0b`): `scripts/test_all.sh` runs every automated check; the post-consolidation
  verification of `19b68814` (`docs/verification/2026-11-21/`); fix F1, a decision that is never asked ends as denied
  (authgate, writing, runtime).
- `feat/aios-guard` (merge `ff150957`, draft PR #69): GATE-3, the effect guard at every primitive (A8) and step 2 of
  A9. **It ships off**: `authgate.LIMIT = "off"`, and only an `effect_guard observe|enforce` line in
  `config/agent.txt` turns it on (Ahmad's decision of 2026-11-21). The tests run it at the code's own table
  (`tests/conftest.py`).
- `test/ws-gap-coverage` (merge `c0a9aeaa`): tests for the WS03–WS09 gaps (recognition retries and the microphone's
  honesty, page buttons named with approval words, crash points and the replan bound, forget and retention, provider
  time-outs, file links and journals, Studio limits); no product change.
- `docs/final-aios` (merge `250b2449`): `docs/aios/FINAL_*.md` (architecture, capability inventory, security review,
  test report, acceptance matrix, release readiness) and `docs/aios/REMAINING_OWNER_ACTIONS.md`.
- `feat/docs-and-release-hygiene` (this batch): `pyproject.toml` version 0.1.0 → 1.0.0, so the two version strings
  agree; this changelog; README "Prerequisites" and "Supported desktop"; `docs/runbooks/`; `docs/KNOWN_LIMITS.md`
  refreshed at `250b2449`; `docs/PHASE8_RISK_REGISTER.md`; checklist item HW-2.12; `tests/test_release_docs.py` and
  `tests/test_traceability_refs.py`.

The batches of 2026-11-22 merged into `integrate/finish-2026-11-22` after `250b2449` (docs/requirements-final
`fef6b137`, feat/form-review-and-checks `43ca981b`, feat/aios-guard's A9 `2e72f367`, fix/ws-defects `2bd73294`,
feat/dictation-and-listening-coverage `9f53bcfe`, as read on 2026-11-23 at 02:40 MST) belong in this section too; the
integrator adds them when it lands this branch.

## Upgrading

From any earlier checkout to 1.0.0. No dependency changed (`vosk==0.3.45`, `anthropic==1.15.0`; the build requirement
`setuptools==84.1.0`), and nothing is installed or downloaded by Voice OS. Close Voice OS first (Settings → **Quit Voice
OS**), and copy `state/` aside: the migrations below run when Voice OS opens each file and do not copy it first.

The `.venv`'s editable install still carries the old number in its metadata (`voice_os-0.1.0.dist-info`) until the
package is installed again (`.venv/bin/python -m pip install -e .`, which needs Ahmad's word). Nothing in `src/` or
`scripts/` reads that metadata; the code's own number is `voice_os.__version__`.

The persisted formats ADR-0009 names
([docs/gios/phase-b/adr/0009-persisted-formats-change-only-by-migration.md](docs/gios/phase-b/adr/0009-persisted-formats-change-only-by-migration.md)),
at the numbers the code has at 1.0.0:

- `state/tasks.sqlite3`, schema 4 (`PRAGMA user_version`; `taskstore.SCHEMA`): a file of schema 1, 2 or 3 is migrated
  in place when it opens. Schema 2 added each step's planned action (`specs`), schema 3 its checkpoint (`results`),
  both empty for older rows; schema 4 added the `budgets` and `confirmations` tables, made empty. Every task row is
  kept, and a file a newer Voice OS marked keeps its own number. Tests:
  `tests/test_action_specs.py::StoreTests::test_a_version_1_file_is_migrated_in_place_and_keeps_every_row`,
  `tests/test_observed.py::CheckpointTests::test_a_version_2_file_is_migrated_to_the_current_version_and_keeps_its_rows`,
  `tests/test_longtask.py::LongTaskTests::test_a_schema_3_file_gains_the_budget_and_confirmation_tables_and_keeps_its_rows`,
  `tests/test_action_specs.py::StoreTests::test_a_file_a_newer_voice_os_marked_keeps_its_schema_number`.
- `state/context.sqlite3`, schema 2 (`contextstore.SCHEMA`): a schema 1 file is migrated in place, in one transaction:
  each remembered item gets the scope of the approved project its path is in (`config/approved-roots.txt`). A
  migration cut short leaves the old file, and the next start migrates it; a file of any other schema is set aside and
  a new one started. Tests: `tests/test_contextstore.py::StoreTests::test_schema_one_rows_migrate_to_scope_keys`,
  `tests/test_ws_persistence.py::MigrationTests::test_a_migration_cut_short_leaves_the_old_file_and_the_next_start_migrates_it`,
  `tests/test_contextstore.py::DamageTests::test_a_file_of_another_schema_is_set_aside_and_a_bad_row_dropped`.
- The stored action specs inside `state/tasks.sqlite3`, format 4 (`contracts.SPEC_FORMAT`): **not migrated**. A step
  stored by an older Voice OS is refused with "it was stored by an older Voice OS", and that task is planned again
  when you resume it. Test: `tests/test_action_specs.py::SpecTests::test_a_row_an_older_voice_os_wrote_is_refused_with_that_reason`.
- `state/autopilot.json`, format 2 (`autopilot.FORMAT`): **not migrated**. A plan file of another format, or of a plan
  that ended, is removed at start and nothing of it runs; say the goal again. Test:
  `tests/test_engine.py::RestartTests::test_a_stale_file_of_an_ended_or_older_plan_is_removed_not_continued`.
- `state/schedules.json`, format 1 (`schedules.FORMAT`): unchanged since schedules were added (#19).

The logs need no migration:

- `state/audit.jsonl` is only appended to (`audit.AuditLog.append`).
- `state/approvals.jsonl` is appended to until it is larger than 256,000 bytes (`approvals.TRAIL_LIMIT`). The next
  write then moves it to `state/approvals.old.jsonl`, replacing the one old copy, and starts a new file. Its lock file
  is `state/approvals.jsonl.lock`.
- `state/effect_guard.jsonl` is new: the effect guard's `unauthorised_effect` lines, written only while the guard is
  set to `observe` or `enforce` (`effect_guard` in `config/agent.txt`). It is kept the same way as the approvals file
  (`effect_guard.old.jsonl`, `effect_guard.jsonl.lock`, mode 600; `approvals.GuardFile`, `authgate.OBSERVED`).
- `state/effects.jsonl` (new with #65) is renamed to `effects.jsonl.1` when a write would take it past 2,000,000 bytes
  (`authgate.EFFECTS_LIMIT`).
- `state/form-drafts.jsonl` now also holds one `"action": "submit"` line for each press of a form's submit button: the
  time, the destination, the page, the draft and resume versions, the result, and whether the form was seen to be
  submitted. "Show my applications" reads these lines (`forms._keep_submit`).

## 2026-11-20 — Consolidation into main

- One reviewed local merge (`11dd422c`) of the 14 branch tips not yet in main: PRs #33–#42, #66, #68, GATE-3 step 0
  (#69 at `2289571d`, the guard's mode left off) and `docs/system-design-current`. Main's later replacements were kept
  where an old PR had an earlier version; feat/aios-guard's observe mode (A8) and #41's tier-2 installer were left out
  (the installer stays tier 3). Evidence: `docs/log.d/2026-11-20-consolidate-main.*`.
- #32 `fix/p7-agents` (`4336587c`): the plan says Codex may run commands, and where an agent's answer goes.
- #67 `fix/test-step-tokens-slack` (`72c4baae`): the late-step refusal test outlasts a loaded machine.
- #31 `fix/p7-bridge` (`5d13dd0e`) and #30 `backup/sec-s2-addon-install-hardening-r1` (`cba46f3a`).

## 2026-11-19 — The authorization gateway on every acting path

- #65 `feat/aios-gateway` (`9b53e232`): AIOS general-OS phases 1–2, GATE-1 and GATE-2: the RFC-01 gateway on every
  acting path, the effect log `state/effects.jsonl`, the Console, Studio and Theater.
- #64 `fix/choice-reply-truth` (`884469c6`): the choice reply says what the request did.
- #63 `docs/main-baseline-4cb28e9` (`c38275bc`): main baseline after I-1; live checks pending.
- #29 `fix/p7-save` (`9096ede6`).

## 2026-11-16 — Asking before words go to a cloud model

- #61 `fix/i1-cloud-disclosure` (`be0c6ca5`) and #62 `fix/i1-cloud-disclosure-fix` (`4cb28e9d`): I-1, ask before
  sending words or page text to cloud models.
- #59 `docs/c1-action-registry` (`0d2366b7`) and #60 `docs/c1-a3-wording` (`63730717`): the C1 action-registry design
  and its wording.

## 2026-11-15 — Commands without the wake word

- #58 `feat/direct-commands` (`8fbc3bb5`): simple commands need no wake word; tier 3 still needs her name or the button.
- #57 `docs/readonly-exceptions` (`f50bf1a2`): the writes restricted sessions keep outside voice commands (D-4).
- #56 `fix/test-fileops-isolation` (`0062d10e`): the test actor's file journal stays out of the live `state/fileops`.
- #55 `docs/rfc-answers-final` (`e5053bd6`): the six RFC answers recorded as final.

## 2026-11-14 — Read-only made strict; the C0 policy tables

- #50 `feat/readonly-strict` (`c40d1a1c`): read-only and dry-run make no persistent change to protected state.
- #51 `fix/latecancel-sync` (`d57e031c`): deterministic LateCancel synchronization in the agent-pipeline tests.
- #53 `docs/c0-baseline` (`cd9a9c64`) and #54 `test/c0-ratchets` (`d6539e87`): the C0 baseline and its policy tables
  and ratchets (no behaviour change).
- #46 `docs/gios-rfcs` (`70c5423d`): GIOS RFC-01 to RFC-03, design only.
- #52 `fix/test-temp-cleanup` (`c9aed30c`): one temp folder per pytest run, removed when the run ends.

## 2026-11-13 — The development gate; lifecycle transitions enforced

- #47 `feat/ps2-dev-gate` (`95c0a43a`): `scripts/gate.py` and the per-batch log entry files (AGENTS.md).
- #48 `feat/lifecycle-enforce` (`aad3658b`): GIOS Phase C unit 2, lifecycle transitions enforced in the task store.
- #49 `test/f1-readonly-forget` (`8a553288`): read-only and dry-run change nothing Voice OS keeps (F1).
- #45 `docs/gios-phase-b` (`d8569b42`): GIOS Phase B spec and Phase C unit 1, one lifecycle vocabulary.

## 2026-11-11 — Security sweeps S2 and S3; Phase 8 supervision

- #26 `integrate/s2` (`99666f59`) and #44 `integrate/s3` (`6f73f305`): the 12 S2 and 3 S3 security batches.
- #25 `integrate/overnight-2` (`74a2890a`): Phase 8 M8.3 supervision, M8.5 benchmark, no screenshots kept.
- #28 `integrate/aios-20h` (`eefa1f00`): the Phase 7 acceptance documents.
- #27 `docs/gios` (`1b1eecc4`) and #43 `docs/gios-phase-a` (`5f3afbf1`): the AIOS-X 2031 directive and the Phase A
  reconnaissance.

## 2026-11-10 — All reviewed work in one branch

- #23 `integrate/aios-all` (`f50a5fd6`): M8.1 part 2 (capability contracts, approvals bound to observed targets and
  prepared steps), eight reviewed security and memory workstreams, the release report.

## 2026-11-08 — Phase 7 closed; Phases 8, 9, 10 and 12 begin

- #16 `integrate/phase7-closure` (`e1b9358c`): wave-2 safety fixes (REQ-P7-001..005), the remaining reviewed fixes,
  the Phase 8 design and the 8–12 program.
- #20 `feat/p8-bound-steps` (`4b3efc81`): Phase 8 M8.1 part 1, typed action specs per step, child cancel tokens, a
  fault harness.
- #17 `feat/p9-perception` (`0c33ce4e`), #18 `feat/p10-agent-pipelines` (`91760126`), #19 `feat/p12-proactive`
  (`17d59962`): first slices of perception, coding-agent pipelines, and authorized schedules and download triggers.
- #21 `docs/p7-acceptance` (`b6d6c641`): the Phase 7 acceptance matrix and procedures.
- #15 `fix/main-report-merge` (`a4bf4288`): main imported again after the fix/p7-save merge.

## 2026-11-07 — Phase 7: the Firefox Bridge, memory, file operations, agent jobs

- #6 `feat/phase7-bridge-memory` (`b190ffed`): the Firefox Bridge, verified web picks, memory, reversible file
  operations, agent jobs.
- Its fixes: #7 `fix/p7-memory` (`43e36172`), #8 `fix/p7-save` (`73667046`), #9 `fix/p7-safety` (`3a7532f7`), #10
  `integrate/fixes-2026-11-03` (`c3df00b1`), #11 `fix/p7-orch` (`20518f42`), #12 `feat/p7-speech` (`9a48a19d`), #13
  `fix/p7-agents` (`de94a989`), #14 `fix/p7-bridge` (`9fa7dc8a`).

## 2026-11-03 — Phase 6 and the reasoning layers (local merges)

- `feat/phase6-orchestration` (`e8fc9a34`): goals understood, planned and carried out across applications.
- `feat/reasoning-layer` (`834054e8`) and `feat/reasoning-layer-2` (`542dd224`): choose in apps, folders by meaning,
  dictation into any text box, results by meaning, terminal agents.
- `integrate/voice-to-action` (`7fcda9c5`): the eight slices of 2026-11-02 (computer questions, where am I, did you
  mean, the orb and numbers, keys and the pointer, process control and model routes, sites and apps by name,
  crash-safe plans).

## 2026-10-28 to 2026-11-01 — From M0 to the agent engine (commits on main)

250 commits on `main` (first parent) before the first merge of 2026-11-03: the spec and the agent rules
(2026-10-28), the push-to-talk window, dictation and the fixed grammar, the add-on install in a throwaway Firefox
profile, checked model plans and a durable task store, code changes by voice behind approval, the model providers
(`config/agent.txt`), hands-free listening, and the capability catalog (`1ed2498b`). Six merges among them: the
focus-safety branch (`bf4f0c9f`) and Codex's two fix branches, recorded after their content was integrated
(`1551e987`, `c128180c`), on 2026-10-31; Dependabot PR #3, pytest 9.0.2 → 9.0.3 (`18ac0224`), and PR #2,
setuptools 78.1.1 → 84.1.0 (`7ba427dd`), the same day; PR #4, the autopilot, cloud providers and command allowlist
(`db53164b`, 2026-11-01). `docs/STATUS.md` and `docs/TESTLOG.md` hold that history.
