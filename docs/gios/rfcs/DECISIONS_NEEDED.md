# RFC decisions needed (for Ahmad)

All open questions of RFC-01, RFC-02 and RFC-03 (each RFC's §10) in one place. Each one is mapped to its exact RFC
reference, the code that exists today, a recommended decision, its compatibility impact, its safety implications and
the tests it needs. Each one is then checked against Ahmad's default architectural direction of 2026-11-14.

**Status (2026-11-14, after #46 was merged):** Ahmad confirmed as final the four answers resolved by direction (RFC-01
Q2, Q3, Q6; RFC-03 Q2) and his answers D1 and D2 below. Everything else here is not approved. "Resolved by direction"
means the seven principles, read as written, pick one answer. "Open — needs Ahmad" means the principles do not pick an
answer, and the entry names the choice he must make. RFC-01, RFC-02 and RFC-03 stay **Draft**. ADR-0006, ADR-0007 and
ADR-0008 stay **Proposed** while the open questions remain.

All code references were read on `docs/gios-rfcs` at `0b5687a`, which includes `main`'s PR #49 (F1). The RFCs cite
`6c1265a`, so some of their line numbers have moved. The references below are current.

## Summary

| Question | Status | Reason |
|---|---|---|
| RFC-01 Q1: `authgate` imports `authz`, `approvals` and `paths`, or is the boundary a strict leaf? | Open | The principles require one boundary but say nothing about its module shape. |
| RFC-01 Q2: the listen path gets the gateway, or refuses tier ≥ 1? | Confirmed (Ahmad, 2026-11-14) | P1 and P5: one policy and one audit interface, whatever the entry point. Today the listen path has its own trail-less broker. |
| RFC-01 Q3: BC-1/BC-2, read-only and dry-run for actor questions | Confirmed (Ahmad, 2026-11-14) | P1 and the read-only decision. F1 already does this (`policy.py:52-58`). This is a ratification, with two wording differences. |
| RFC-01 Q4: effect-guard enforcement, keys/pointer/type first or all at once? | Open | P7 fixes the end state (enforce everywhere) but not the order of the steps. |
| RFC-01 Q5: a spoken revocation phrase now, or only Stop and reject? | Open | This is a voice-interface choice that no principle covers. |
| RFC-01 Q6: record blocked/previewed decisions in `approvals.jsonl` (BC-4)? | Confirmed (Ahmad, 2026-11-14) | P5: every decision becomes a structured audit event. Which trail is "the one interface" is a new open question (D1). |
| RFC-02 Q1 (= RFC-03 Q1): pinned leaf → leaf imports, or merge the secret shapes? | Open | This is module structure (ADR-0005). The principles are silent. |
| RFC-02 Q2: approve the prompt-byte changes (BC-1/BC-2), gated on `plan_eval`? | Open | This is about model quality and input quoting, not execution policy. `plan_eval` calls models. |
| RFC-02 Q3: should a plan made from untrusted text lose `autonomy auto` for tier 1? | Open | Tier 1 is not destructive. No principle sets autonomy for tainted plans. |
| RFC-02 Q4: persist provenance in memory rows (schema 3)? | Open | P6 governs how to migrate, not whether to. The read-only decision forbids running the migration in read-only mode. |
| RFC-02 Q5: scrub local-model prompts (BC-4)? | Open | Secret withholding is outside the seven principles. |
| RFC-03 Q2: use the private value on a bad consent value (BC-2)? | Confirmed (Ahmad, 2026-11-14) | P7: an unrecognised consent value leaves the cloud send unpermitted, so deny. |
| RFC-03 Q3: change any of the three `True` cloud-consent defaults? | Open | These are known, explicit defaults, not unknown actions. This is a product choice. |
| RFC-03 Q4: the first real version-2 change (it brings the migration runner)? | Open | It depends on RFC-01 Q5. P6 governs the mechanism only. |
| RFC-03 Q5: symlink and owner checks on the key file (BC-3)? | Open | Key-file hardening is outside the seven principles. |
| RFC-03 Q6: where config copy-asides go | Open | P6 requires a copy-aside but not its location. |

**Counts:** 17 questions (16 distinct, since RFC-02 Q1 and RFC-03 Q1 are one question). **4 resolved by direction and
confirmed by Ahmad on 2026-11-14** (RFC-01 Q2, Q3, Q6; RFC-03 Q2). **13 open** (12 distinct). Two further questions
arose from the direction itself (D1 and D2, below); Ahmad's answers to both are final (2026-11-14).

## The direction applied (Ahmad, 2026-11-14)

The seven principles, cited below as P1–P7:

1. Centralised policy enforcement: read-only and dry-run decisions use one contract.
2. One authoritative action registry and a shared execution contract.
3. Explicit execution contracts.
4. Verified postconditions: no success is reported without postcondition evidence.
5. Structured audit events through one centralised audit interface.
6. Reversible and recoverable operations, with idempotent retries.
7. Default deny for unknown actions.

The direction also sets three further rules:

- Destructive actions require explicit, action-specific approval.
- The lifecycle vocabulary already in `main` is kept (`lifecycle_states.State`, `lifecycle_states.py:30-53`, ADR-0004).
- **Read-only decision:** read-only mode makes no persistent change to protected state (task history, memory
  recording and eviction, schedules, files). Security audit records are the one explicitly documented exception.

What the code already has towards each principle:

| Principle | In the code today | Gap |
|---|---|---|
| P1 | `policy.gate` (`policy.py:37-49`) and `policy.question_refusal` (`policy.py:52-58`) | The rule is also hand-copied at `runtime.py:293`, `forms.py:324`, `380`, `487`, `572`, `writing.py:105`, `118`, `134`, `179`, `181`, `194`, `272`, `longtask.py:351`, `actorschedules.py:280`, `345` and `ptt.py:1356` (RFC-01 E5) |
| P2 | `registry.tier_for` (`registry.py:313`) for capabilities; `policy.ACTOR_QUESTIONS` (`policy.py:20-34`) for actor questions | Two tables. RFC-01's `OWNER_TIERS` would make a third unless it absorbs `ACTOR_QUESTIONS` |
| P3 | `contracts.Capability` (`contracts.py:214-250`): tier, timeout, retries, `idempotent`, `verify`, `verify_level`, `method`, `expects`, `target_kind`, `stores` (`contracts.py:244`) | Actor questions, form fill/submit and draft replacement have no `Capability` entry. Their tier is a literal at the call site (RFC-01 E2) |
| P4 | `lifecycle_states.record_completed` (`lifecycle_states.py:196-199`): `verified is True` and not a dry run | — (not touched by any RFC question) |
| P5 | `audit.AuditLog.append` (`audit.py:74`) writes `state/audit.jsonl`; `approvals.Broker._write` (`approvals.py:249-261`) writes `state/approvals.jsonl` | Two writers, two formats → D1 |
| P6 | `contracts.contract_problem` (`contracts.py:206-209`): tier 3 is never idempotent, and only idempotent steps of tier ≤ 1 retry. Retries run at `runtime.py:684-689` | RFC-01's single-use `Grant` must cover a step's retries (A3) |
| P7 | `tier_for` returns `None` for an unknown capability (`registry.py:313`); `Broker.ask` refuses a tier not in `PHRASES` (`approvals.py:120`); `question_refusal` refuses an unclassed question in both modes (`policy.py:54`) | Effects outside capabilities are not checked (RFC-01 E7) |

### Where the read-only decision reaches today's code (outside the RFC questions)

These are gaps found while mapping RFC-01 Q3. **No RFC question covers them, and none is fixed here.** Each needs its
own unit and Ahmad's go.

| Protected state | Path in read-only mode, by reading | Read-only check on the path |
|---|---|---|
| Memory recording | Every step that runs ends in `Runtime._run` → `self.memory.after(...)` (`runtime.py:682`). Tier-0, non-`stores` steps run in read-only mode (`policy.py:43`) | none in `runtime.py:674-683` and none in `contextstore.py` |
| Memory eviction | `ContextStore.expire`, called from `enter` (`contextstore.py:1064`) and `sync` (`contextstore.py:1089`) | none in `contextstore.py` |
| Task history: create | `orchestrator.py:212` `self.store.create(...)`, then `move(..., "planned")` (`orchestrator.py:215`) | none in `orchestrator.py` |
| Task history: cancel | "cancel the task" → `self.tasks.move(..., "cancelled")` (`ptt.py:1286`, `1305`, `1310`) | none in `ptt.py:1250-1312` |
| Task history: start-up | `self.tasks.interrupt_open()` (`ptt.py:314`) marks open tasks interrupted when the actor starts | none (the actor is built with `read_only` at `ptt.py:205`; this line does not test it) |
| Schedules | `actorschedules.py:280` (create) and `345` (cancel) refuse | yes |
| Stored tasks: forget | `longtask.py:351` refuses before asking (F1) | yes |
| Memory forgets | tier-0 `stores` capabilities are blocked (`policy.py:43`, `contracts.py:244`; F1) | yes |
| Files | file-writing capabilities have tier ≥ 1, blocked by `policy.py:43` | yes (by tier) |
| Audit | `audit.jsonl` (`audit.py:74`) and `approvals.jsonl` (`approvals.py:249`) are still written | the documented exception |

The RFC questions this decision touches are RFC-01 Q3 (directly), RFC-01 Q6 (its new events are written in
read-only mode under the audit exception), RFC-02 Q3 (`derived_from` audit key, exception), RFC-02 Q4 (a memory schema
migration must not run in read-only mode), RFC-03 Q4 and Q6 (a `config migrate` writes files, so it must refuse in
read-only mode).

### Open questions that arise from the direction (not in any RFC)

- **D1. One audit interface (P5).** Today there are two writers: `AuditLog.append` (`audit.py:74`, step records
  through `audit.redact`, `audit.py:132`) and `Broker._write` (`approvals.py:249-261`, approval events, ids and digests
  only). *Choice for Ahmad:* (a) one audit module that both trails write through, with both files kept and their
  formats unchanged (recommended: no reader changes, ADR-0009); (b) one merged file (a persisted-format change under
  ADR-0009, which needs a migration); (c) keep two writers and accept that P5 is not met.
- **D2. Action-specific approval for destructive actions.** Today every tier-3 action is approved by the same words,
  "approve submit" (`approvals.py:41`). The grant is bound to the exact action by capability, digest and tier
  (`approvals.py:164-168`), so a stale or changed action cannot be approved. But the words do not name the action:
  the same phrase deletes stored tasks (`longtask.py:355-356`, tier 3) and submits a form. RFC-01 G5 keeps the
  phrases unchanged. *Choice for Ahmad:* (a) digest binding is "action-specific" enough, and the phrases stay
  (recommended: no new grammar, and hands-free already needs her name for tier 3); (b) tier-3 phrases name the action
  ("approve delete", "approve submit"), which is a new grammar entry and a change to `approvals.PHRASES`.

**Ahmad's answers (2026-11-14), given provisionally and confirmed as final the same day:**

- **D1 → (a).** "Centralize audit writing behind one service or interface while preserving append-only audit
  semantics." One write interface; the approvals trail and the audit log need not share one file. Audit records stay
  append-only and cannot be changed by ordinary application actions.
- **D2 → toward (b).** "Require action-specific approval descriptions for tier-3 operations": an approval must name
  the operation and its target, not rest on the generic phrase "approve submit" alone. Still open within D2, to settle
  with Ahmad before any code:
  whether the *spoken words* must name the action (a grammar change to `approvals.PHRASES`), or whether the *question*
  naming operation and target (as "Say approve submit to delete 1 stored task from state/tasks.sqlite3" already does)
  is enough, plus a check that every tier-3 question names both.

## RFC-01 Unified Authorisation Gateway

### RFC-01 Q1: what `authgate` may import

- **RFC reference:** RFC-01 §4.1 (module table), §5 I-A1, §7 T7, unit A2. ADR-0005, ADR-0006.
- **Code today:** No `authz.py` or `authgate.py` exists. `policy.py` imports nothing from `voice_os` (`policy.py:14`
  is its only import). `approvals.Broker` (`approvals.py:97-98`) is the store of waiting requests. Its trail path is
  passed in, and its default is `None` (`approvals.py:98`).
- **RFC recommendation:** the split as written. `authz` is a leaf contract. `authgate` may import exactly `authz`,
  `approvals` and `paths`.
- **Recommended decision:** the split as written. A strict leaf would have to take the broker as an untyped object,
  or through a `Protocol` with one implementation, which AGENTS.md §4 forbids.
- **Compatibility:** none for callers. The question changes ADR-0006's "a leaf module" wording, so that ADR needs an
  amendment note (it stays Proposed).
- **Safety:** neither option weakens enforcement. The pinned import set (T7) keeps `authgate` out of the 62-module
  runtime component, so the boundary cannot quietly depend on code it governs.
- **Required tests:** T7 (AST: `authgate`'s `voice_os` imports ⊆ {`authz`, `approvals`, `paths`}; `authz` imports
  none). The leaf AST test for `authz` (A1).
- **Direction:** **Open — needs Ahmad.** P1 and P2 require one boundary, and both options give one. *Choice:* allow
  `authgate` to import {`authz`, `approvals`, `paths`} (amending ADR-0006's "leaf" to "contract in a leaf, boundary
  not"), or require a strict-leaf boundary that takes the broker untyped.

### RFC-01 Q2: the prototype `voice-os listen` path

- **RFC reference:** RFC-01 §1 E6, §4.4 (last row), §5 I-A4, §7 T4, §9 BC-5, units A2/A10.
- **Code today:** `Engine` builds two `Runtime`s with no broker (`engine.py:184-190`, `engine.py:222`), so each
  falls back to a private `Broker()` (`runtime.py:210`) with no trail (`approvals.py:98`, `trail=None`), and
  `_write` keeps only in-memory history (`approvals.py:250-252`). The listen path's Stop cancels that broker itself
  (`engine.py:124`). The actor's broker writes `state/approvals.jsonl` (`ptt.py:253`).
- **RFC recommendation:** give it the gateway and the trail.
- **Recommended decision:** the gateway. One `Gateway` is built in `Engine.__init__` with the approvals trail, and
  both runtimes receive it.
- **Compatibility:** the listen path's approvals start appearing in `state/approvals.jsonl` (BC-5). Spoken lines are
  unchanged. Refusing tier ≥ 1 instead would remove `finish_install` / `download_extension` from the listen path
  (`engine.py:195-211`).
- **Safety:** removes a broker that Stop reaches only by a local call and that no trail records (E6). With one
  gateway per process (I-A4), Stop and revocation reach every grant.
- **Required tests:** T4 extended to `Engine` (both runtimes hold the same gateway). The A10 ratchet (no private
  `Broker()` fallbacks). A listen-path approval writes one `approvals.jsonl` line.
- **Direction:** **Resolved by direction; confirmed by Ahmad (2026-11-14).** Under P1, the read-only/dry-run/tier
  decision for a capability cannot depend on the entry point. Under P5, approvals go through the one audit interface.
  Refusing tier ≥ 1 would make a second policy for the same capabilities, and the private, trail-less broker fails P5.

### RFC-01 Q3: BC-1 and BC-2, read-only and dry-run for actor questions

- **RFC reference:** RFC-01 §1 E3–E4, §9 BC-1/BC-2, unit A6.
- **Code today (F1, PR #49):** `ACTOR_QUESTIONS` (`policy.py:20-34`) classes each actor question as `EFFECT` or
  `DELEGATED`. `question_refusal` (`policy.py:52-58`) refuses an `EFFECT` or unclassed question in both modes.
  `Actor._ask_confirm` calls it before asking (`ptt.py:1192-1193`). "Forget my task history" refuses in its own code
  before that (`longtask.py:351-354`). Tests: `tests/test_readonly_confirm_gap.py:53`, `59`, `65`, `83`, `93`,
  `112`. F1 also adds `Capability.stores` (`contracts.py:244`), which makes `gate` block a storing tier-0 step in
  read-only mode (`policy.py:43`; tests `test_readonly_confirm_gap.py:131`, `164`, `185`).
- **Differences from the RFC text:** (1) F1 refuses `resume_task` in both modes (`policy.py:28`, `EFFECT`: `go_on`
  writes task bookkeeping), while BC-1 says resume questions are still asked. F1 is the stricter of the two and
  matches the read-only decision. (2) The words differ. BC-1 says "Read only mode will not …" and BC-2 says "I would …".
  F1 says "I am in read-only mode, so I changed nothing and did not ask." / "This is a dry run, so I changed nothing
  and did not ask." (`policy.py:57-58`). The forget path has its own sentences (`longtask.py:352`, `354`).
  (3) `rewrite_draft` is classed (`policy.py:33`), but RFC-01's `OWNER_TIERS` has no such pair (RFC-01 §4.2).
- **RFC recommendation:** yes.
- **Recommended decision:** ratify F1's behaviour as BC-1/BC-2. When A6 lands, fold `ACTOR_QUESTIONS` and
  `OWNER_TIERS` into one table (P2), with `rewrite_draft` added and F1's `resume_task` classification kept.
- **Compatibility:** already shipped on `main`. Folding the two tables changes no spoken line if F1's sentences are
  kept. `ptt.py` is at its budget (1,943 lines, `tests/test_size_budget.py:16`), so A6 must be net-negative there.
- **Safety:** closes E4 (stored tasks deleted in read-only mode). The read-only decision goes further than this
  question: the gaps in the table above (memory recording, eviction, task-history writes) remain.
- **Required tests:** the F1 tests above, kept. In A6: a test that every `(owner, capability)` in the merged table
  is either `EFFECT` or `DELEGATED`, and that an unlisted pair is refused (P7). For the read-only decision, one test
  per row of the gap table (read-only run, then compare `context.sqlite3`, `tasks.sqlite3` and the schedule file
  before and after).
- **Direction:** **Resolved by direction; confirmed by Ahmad (2026-11-14)** by P1 (one contract, `policy.py`) and the
  read-only decision. *Wording (Ahmad, 2026-11-14):* F1's sentences stand ("I am in read-only mode, so I changed
  nothing and did not ask." / "This is a dry run, so I changed nothing and did not ask."), not the RFC's "Read only
  mode will not …" / "I would …".

### RFC-01 Q4: scope of the effect guard's enforcement (BC-6)

- **RFC reference:** RFC-01 §4.6, §7 T5/T6, §9 BC-6/BC-7, units A8 (observe) and A9 (enforce).
- **Code today:** no guard. The primitives: `Desktop.click` (`desktop.py:110`), `point` (`118`), `click_word`
  (`124`), `press_button` (`139`), `key` (`157`), `paste_text` (`307`), `type_text` (`313`). Spawn:
  `CancelToken.track` (`cancel.py:94`), `agentjobs.Board.start` (`agentjobs.py:867`), `devtools.execute_tests`
  (`devtools.py:181`), `commands.run_command` (`commands.py:576`, `Popen` at `607`). Cloud send: `CloudModel.ask`
  (`llm.py:334`). The exemption is `Desktop.release_modifiers` (`desktop.py:161`). `capability.run` is called only
  at `runtime.py:793`.
- **RFC recommendation:** keys, pointer and type first. Spawn and file writes in a later unit.
- **Recommended decision:** the staged order, with A8's observe-mode measurement first. Enforce each kind once A8
  shows zero unexplained `unauthorised_effect` records for it.
- **Compatibility:** in enforce mode, a path that acts without a grant fails with its usual failure line (BC-6). A
  capability that starts a thread without `copy_context` loses its grant (BC-7). A8 measures both before anything is
  enforced. `MODE = "off"` is a one-line rollback.
- **Safety:** observe mode changes nothing. Each enforced kind turns "every effect passes one boundary" from review
  into a runtime check. `cloud_send` stays record-only in the RFC (consent is RFC-03's).
- **Required tests:** T5 (pinned list of modules that call `Desktop` effects or import `subprocess`). T6 sentinel over
  the suites. A9: each primitive raises outside `executing`, and a grant revoked mid-run fails at the next effect. A
  mutation check (deleting the `executing` wrapper must fail T6).
- **Direction:** **Open — needs Ahmad.** P7 (default deny) fixes the end state: every effect kind is enforced. It does
  not fix the order. *Choice:* (a) keys/pointer/type in A9, then spawn and file_write in a later unit (recommended);
  (b) all kinds in one unit. *Also:* whether `cloud_send` is enforced (gated by a grant) under P7, or stays
  record-only with consent as its gate.

### RFC-01 Q5: a spoken revocation phrase

- **RFC reference:** RFC-01 §2 G7, §4.5, §1 E8. Linked to RFC-03 Q4(b).
- **Code today:** revocation is Stop (`Broker.cancel`, `approvals.py:179-182`, which also ends the lease; the actor
  calls it at `ptt.py:1080`), `reject` of one request (`approvals.py:172-177`), and lease expiry or use-up
  (`approvals.py:196`, `208`). There is no per-capability or per-owner revocation.
- **RFC recommendation:** none now. Stop already revokes everything.
- **Recommended decision:** none now. `Gateway.revoke` exists for `stop()` and tests only.
- **Compatibility:** none if no phrase is added. A phrase would be a new grammar entry, with tests for false
  triggers.
- **Safety:** Stop is a superset of any narrower revocation. A narrower phrase would add convenience, not safety.
- **Required tests:** none now. If a phrase is approved: grammar tests, and a test that a revoked
  `(capability, owner)` is `BLOCK, "revoked"` until `stop()`.
- **Direction:** **Open — needs Ahmad.** No principle covers spoken interface. *Choice:* (a) only Stop and reject
  (recommended); (b) add a phrase now, and name its words ("cancel approvals" / "end the lease").

### RFC-01 Q6: recording blocked and previewed decisions in `approvals.jsonl` (BC-4)

- **RFC reference:** RFC-01 §2 G6, §4.7, §9 BC-4, units A2–A8.
- **Code today:** the approvals trail records asks, grants, refusals, drops and lease events with ids, owner,
  capability, tier and digest only (`approvals.py:236-247`, `228-234`). Blocks and previews are recorded only for
  runtime steps, in `audit.jsonl` (`runtime.py:587-597`). F1's refusals of actor questions (`policy.py:52-58`,
  `longtask.py:351-354`) are recorded in neither trail. The trail is written, never read back
  (`approvals.py:249-261`).
- **RFC recommendation:** yes. Keys only added, no reader changes.
- **Recommended decision:** yes, with event names taken from the lifecycle vocabulary where one exists: `blocked` =
  `State.BLOCKED` (`lifecycle_states.py:46`) and `previewed` = `State.PREVIEWED` (`lifecycle_states.py:51`).
  `revoked` and `unauthorised_effect` are trail events, not task states, so they are not added to `State`.
- **Compatibility:** new `event` values only. Older code never reads the trail, so a revert leaves a readable file.
- **Safety:** every refusal by a non-runtime asker becomes visible (E9). These records are written in read-only mode,
  under the read-only decision's security-audit exception. They hold no arguments or summaries (§4.7), so they add no
  private text.
- **Required tests:** in read-only and dry-run modes, each owner's refusal writes exactly one line with the documented
  keys and no `arguments`/`summary`. The trail parses as JSON lines before and after the change.
- **Direction:** **Resolved by direction; confirmed by Ahmad (2026-11-14)** by P5. The new open question is which writer
  is "the one interface": see D1.

## RFC-02 Trusted and Untrusted Data Types

### RFC-02 Q1 (= RFC-03 Q1): leaf → leaf imports for the secret shapes

- **RFC reference:** RFC-02 §4.1, §7 T7, unit U0. RFC-03 §4.1, §7 S6, unit C0. ADR-0005.
- **Code today:** the secret shapes live in `files.py` (`SECRET_SHAPE` `files.py:121`, `secret_line` `455`,
  `scrub_text` `518`). `files.py` imports `controls` and `sites` (`files.py:19-20`), so a leaf cannot import them from
  there. `secretshape.py`, `untrusted.py` and `parameters.py` do not exist.
- **RFC recommendation:** allow pinned leaf → leaf imports (`untrusted` → `secretshape`, `parameters` →
  `secretshape`), checked by AST closure.
- **Recommended decision:** allow, pinned. Merging the shapes into `untrusted.py` does not remove the need:
  `parameters` would then import `untrusted`, which is still leaf → leaf.
- **Compatibility:** `files` re-exports the moved names (`files.scrub_text is secretshape.scrub_text`), so every
  existing import keeps working. ADR-0005 needs a note on pinned leaf → leaf imports; its status is unchanged.
- **Safety:** none directly. One copy of the secret shapes, instead of copies that drift, keeps withholding
  consistent.
- **Required tests:** leaf AST tests for `secretshape` (imports nothing from `voice_os`), `untrusted` and
  `parameters` (only `secretshape`). An identity test for the re-exports. `test_secret_withholding` unchanged.
- **Direction:** **Open — needs Ahmad.** This is module structure, which the principles do not address. *Choice:* (a)
  amend ADR-0005 to allow a pinned set of leaf → leaf imports (recommended); (b) keep ADR-0005 strict and merge the
  shapes into `untrusted.py`, accepting `parameters` → `untrusted`; (c) keep strict leaves and duplicate the shapes
  (not recommended: they drift).

### RFC-02 Q2: approve the prompt-byte changes (BC-1/BC-2), measured by `plan_eval`

- **RFC reference:** RFC-02 §4.4, §4.7, §9 BC-1/BC-2/BC-5, units U3/U4.
- **Code today:** five quoting rules: `agentjobs._quoted_tests` / `_quoted_answer` (`agentjobs.py:491`, `503`),
  `autopilot._data` (`autopilot.py:164`), `supervise.quoted` (`supervise.py:179`), and others per RFC-02 §1. The
  autopilot's observation is one merged block (`Actor._observe`, `ptt.py:989`).
- **RFC recommendation:** yes, with each of U3 and U4 gated on a before/after `plan_eval` comparison.
- **Recommended decision:** yes, gated. Ahmad sets the pass threshold and permits `plan_eval` runs, which call models.
- **Compatibility:** prompt bytes change, so a model's plan, summary or explanation may change. Tag names and system
  prompts are kept. `autopilot.py` is at its budget (1,092, `tests/test_size_budget.py:16`), so U3 must be
  net-negative.
- **Safety:** one strict rule for every block closes the closing-tag escapes that the weaker rules allow (RFC-02 §7
  T1/T3). One block per source keeps provenance visible to the model.
- **Required tests:** T1 canary per migrated caller, T3 closing-tag fuzz, U1's byte-equality with
  `_quoted_tests`/`_quoted_answer`, and a `plan_eval` before/after record in the unit's testlog.
- **Direction:** **Open — needs Ahmad.** The principles govern execution and policy, not prompt construction. *Choice:*
  approve BC-1/BC-2 conditional on a `plan_eval` comparison (and name the acceptable score drop), or defer them.

### RFC-02 Q3: taint-aware autonomy for tier-1 steps

- **RFC reference:** RFC-02 §4.8, §9 BC-3, unit U9.
- **Code today:** `autonomy` defaults to `auto` (`report.py:51`, read at `report.py:85-87`). In `auto` mode a model's
  plan runs at once, and in `plan` mode it waits for approve (`ptt.py:984-987`). Each step still goes through
  `gate`, so tier ≥ 2 asks (`runtime.py:587`, `633`). No record says which untrusted sources a plan's prompt held.
- **RFC recommendation:** not now. Record `derived_from` (BC-3) first, and decide on measured data.
- **Recommended decision:** not now, as recommended. Approve BC-3 (`derived_from` key) separately.
- **Compatibility:** none now. BC-3 adds an audit key that older readers ignore (`audit.py:117-130` per RFC-02 §6).
- **Safety:** today a model step can do only what the person could ask by voice, tiered and approved. A tainted plan
  can still run tier-0/1 steps unasked, but none of them is destructive (tier 3).
- **Required tests:** U9: a round-trip of `derived_from`, and a record without the key reads the same in `recall` and
  `classify`.
- **Direction:** **Open — needs Ahmad.** P5 supports recording `derived_from` as a structured audit field. It is
  written in read-only mode under the audit exception. No principle decides autonomy for tier-1 steps, which are not
  destructive. *Choice:* keep `autonomy auto` for tier-1 steps of a plan built from untrusted text (recommended for
  now), or require an approve before each one.

### RFC-02 Q4: provenance in memory rows (`context.sqlite3` schema 3)

- **RFC reference:** RFC-02 §4.8, §2 non-goals. ADR-0009.
- **Code today:** `contextstore.SCHEMA = 2` (`contextstore.py:56`), versioned by `PRAGMA user_version`
  (`contextstore.py:556`, `847`, `863`).
- **RFC recommendation:** later, and only if Q3 needs it.
- **Recommended decision:** later, as recommended.
- **Compatibility:** a one-way migration with a copy-aside (ADR-0009). Older builds cannot read schema 3.
- **Safety:** provenance labels would let a later policy treat a remembered page summary as untrusted. Under the
  read-only decision, the migration itself must not run in read-only mode (it rewrites memory).
- **Required tests (when done):** a schema-2 fixture migrated to 3 with a copy-aside, read-only mode leaves a schema-2
  file untouched, and an older reader refuses schema 3 cleanly.
- **Direction:** **Open — needs Ahmad.** P6 governs how a migration is done (reversible, copy-aside), not whether it
  is needed. *Choice:* defer until RFC-02 Q3 needs it (recommended), or schedule it now.

### RFC-02 Q5: scrub local-model prompts (BC-4)

- **RFC reference:** RFC-02 §9 BC-4, unit U4.
- **Code today:** cloud prompts are scrubbed: `llm.scrub` (`llm.py:166`), applied at `llm.py:343-344`, and the
  Anthropic client at `assistant.py:127-128`. The local model sends `prompt` and `system` unscrubbed
  (`assistant.py:247`, in `LocalModel.ask`, `assistant.py:233`).
- **RFC recommendation:** yes. It costs about a millisecond per kilobyte, by RFC-02 §10's reading of the `files.py`
  comment.
- **Recommended decision:** yes.
- **Compatibility:** a local explanation of a file shows `[withheld]` where a key-shaped string was.
- **Safety:** closes the "prompt echoed into a log or output" path for local models. A local model does not send
  data off the machine, so this narrows exposure without changing what leaves the machine.
- **Required tests:** a recording fake local model receives no planted `sk-…`/`ghp_…`/`password: …`, as T1(c) does
  for cloud. `test_secret_withholding` unchanged.
- **Direction:** **Open — needs Ahmad.** Secret withholding is not among the seven principles. *Choice:* approve BC-4
  (scrub local prompts) or keep local prompts verbatim.

## RFC-03 Typed and Versioned Configuration

### RFC-03 Q1

The same question as RFC-02 Q1 (`parameters` → `secretshape`); see that entry. **Open — needs Ahmad.**

### RFC-03 Q2: the private value on a bad consent value (BC-2)

- **RFC reference:** RFC-03 §1.2, §4.4, §9 BC-2, unit C8.
- **Code today:** `load_settings`'s `flag` returns the default for any value outside yes/no/true/false/on/off
  (`report.py:81-83`). Three consent defaults are `True`: `cloud_page_text` (`report.py:52`),
  `cloud_command_output` (`53`) and `cloud_files` (`58`). So `cloud_files nope` means "send".
- **RFC recommendation:** yes.
- **Recommended decision:** yes. An unrecognised consent value means the private value (`False`), and it is reported.
- **Compatibility:** only a misspelt consent line changes meaning, and it moves toward sending less. Valid values and
  missing lines read as today.
- **Safety:** a typo can no longer send more than the person meant.
- **Required tests:** C8 (`cloud_page_text nope` → `False`, reported as `bad_value`, value not echoed). The C1/C2
  property tests still pass for valid inputs.
- **Direction:** **Resolved by direction; confirmed by Ahmad (2026-11-14)** by P7. A consent value is the permission for
  an action (a cloud send). An unrecognised value leaves that permission unknown, so default deny. *Caveat:* this
  extends P7 from unknown actions to an unknown permission value; Ahmad's confirming this answer as final
  (2026-11-14) settles it.

### RFC-03 Q3: the three `True` cloud-consent defaults

- **RFC reference:** RFC-03 §1.2, §10 Q3. PARAMETER_SCHEMA §3.
- **Code today:** `cloud_page_text=True`, `cloud_command_output=True`, `cloud_files=True` (`report.py:52`, `53`,
  `58`). `cloud_screen_text` and `cloud_choice_text` are `False` (`report.py:54`, `56`).
- **RFC recommendation:** decide separately. RFC-03 keeps them.
- **Recommended decision:** keep them for now, and decide per switch with a note of what a fresh install would lose
  (cloud summaries of pages, command output and project files).
- **Compatibility:** changing a default changes what cloud models see on a fresh install, and on any install whose
  `config/agent.txt` does not set the line.
- **Safety:** `False` sends less. `True` keeps today's cloud features working without configuration.
- **Required tests:** if changed: `AgentSettings()` defaults pinned, and the routing tests (`test_cloud_route`,
  `test_routes`) updated to the new defaults.
- **Direction:** **Open — needs Ahmad.** These are known actions with explicit defaults, so P7 does not apply.
  *Choice:* for each of `cloud_page_text`, `cloud_command_output` and `cloud_files`, keep `True` or change it to
  `False`.

### RFC-03 Q4: the first real version-2 change

- **RFC reference:** RFC-03 §4.5 (M1–M5), §9 BC-4, unit C9. Linked to RFC-01 Q5.
- **Code today:** nothing writes `config/` (RFC-03 M2. The constants are `report.py:39`, `motion.py:28`,
  `files.py:22`, `llm.py:61`, `assistant.py:166`, `paths.py:26` and `browse.py:33`. The only settings writer is
  `lifecycle.py:139`, which writes `state/settings.json`, not `config/`). No version markers exist.
- **RFC recommendation:** (b), a narrowing-only `deny <capability>` line, if RFC-01 wants persistent revocation;
  otherwise none yet.
- **Recommended decision:** none yet, unless RFC-01 Q5 or a separate decision wants persistent revocation.
- **Compatibility:** C9 adds `config migrate` / `config rollback` (BC-4), which can write `config/` files only when
  asked, with a copy-aside.
- **Safety:** candidate (b) only narrows. Under the read-only decision, `config migrate` and `rollback` must refuse in
  read-only mode (files are protected state).
- **Required tests (when done):** M4 round-trip (`backward(forward(x)) == x`), semantic equality, the copy-aside made
  before the write, a crash between the temp write and the rename leaves the old file, and the commands refuse in
  read-only mode.
- **Direction:** **Open — needs Ahmad.** P6 fixes the mechanism (reversible, copy-aside, tested backward step) but not
  which change comes first. *Choice:* (a) none yet (recommended); (b) `deny <capability>`; (c) a boolean rule for
  `animate` and the consent switches; (d) lower-only limits.

### RFC-03 Q5: symlink and owner checks on the key file (BC-3)

- **RFC reference:** RFC-03 §1.3, §4.7, §9 BC-3, unit C7.
- **Code today:** `key_from_file` uses `path.stat()` (`assistant.py:69`), which follows symlinks, and refuses only on
  `mode & 0o077` (`assistant.py:72-73`). It does not check the owner. It is used by `CloudModel._key`
  (`llm.py:310-312`) and `Assistant._key` (`assistant.py:93`).
- **RFC recommendation:** yes.
- **Recommended decision:** yes. Refuse a symlink (`os.lstat`) or a file not owned by the current user, with a
  sentence shaped like today's.
- **Compatibility:** a person who symlinks `~/.config/voice-os/.env` to another location loses cloud keys until they
  replace the link with the file. Environment variables are unaffected (they are checked first, `llm.py:311`).
- **Safety:** closes the "symlink to a 600 file elsewhere" and "600 file owned by another account" cases.
- **Required tests:** C7 (a fake `stat` or `lstat` for a symlink and for a foreign owner → refused). C6's equality
  with `key_from_file` for the existing cases.
- **Direction:** **Open — needs Ahmad.** Key-file handling is not among the seven principles. *Choice:* approve BC-3
  or keep today's mode-only check.

### RFC-03 Q6: where config copy-asides go

- **RFC reference:** RFC-03 §4.5 M3, unit C9.
- **Code today:** no copy-aside exists for `config/`. The private-directory helpers are `paths.private_dir`
  (`paths.py:29`) and `paths.write_private` (`paths.py:61`). `state/` is gitignored (`.gitignore:12`).
- **RFC recommendation:** `state/backups/config/`.
- **Recommended decision:** `state/backups/config/` (mode 600), so a copy of a person's settings is never committed.
- **Compatibility:** none until C9. A copy next to the file would show up in `git status` (the `config/` files are
  tracked).
- **Safety:** a gitignored, private location keeps the copy out of commits. Under the read-only decision, no
  copy-aside is made in read-only mode, because the migration itself refuses.
- **Required tests:** the copy-aside path is under `state/backups/config/` with mode 600, and it is written before
  the migrated file.
- **Direction:** **Open — needs Ahmad.** P6 requires a recoverable copy but not its location. *Choice:*
  `state/backups/config/` (recommended) or next to the file.

## Changed since the RFCs were written

- **F1 (PR #49, 2026-11-13)** implements RFC-01 BC-1 and BC-2 in a smaller form: `policy.ACTOR_QUESTIONS`
  (`policy.py:20-34`) and `question_refusal` (`policy.py:52-58`). F1 also adds `Capability.stores`
  (`contracts.py:244`). RFC-01's `EffectKind` should take it over rather than add a second flag. See RFC-01 Q3 for the
  differences.
- PR #45 (Phase B) is merged into `main`, and so is this document's PR, #46 (2026-11-14).

## Suggested order of answering

1. Done (Ahmad, 2026-11-14): the four resolved-by-direction items (RFC-01 Q2, Q3, Q6; RFC-03 Q2) are confirmed.
2. Done (Ahmad, 2026-11-14): D1 and D2, apart from D2's open question about the spoken words.
3. RFC-02 Q1 / RFC-03 Q1 (one answer), RFC-01 Q1, then Q4: these unblock the first Phase C units.
4. RFC-03 Q5, Q6; RFC-02 Q5: small and independent.
5. RFC-01 Q5; RFC-02 Q2–Q4; RFC-03 Q3, Q4: later, with measurements.
