# Decisions — task-history — 2026-11-27

Branch `feat/task-history-controls` (worktree `.claude/worktrees/m-task-history`), base 820742e3, mission section
W2-G of `state/verification/mission-2026-11-25/plan/WAVES.md`.

## D1. detailed-b MEM-006 (a): "export my task history" is a tier-1 pack capability

- Decision: a new pack, `src/voice_os/taskexport.py` (capability `export_task_history`, tier 1, effects
  `file_write`, verify level `effect`), registered in `voice_os.packs.MODULES` after `voice_os.remember`. Phrases:
  "export my task history", "export my tasks", "export the task history", "export task history", "save my task
  history" (none had a meaning before: `controls.control_command` returned None for each at the base; every word is
  in the small speech model). It writes one new file, `task-history-<UTC time>.json`, into Documents (the home
  folder when there is none) through `makefiles._write_new` (a guarded `file_write` primitive already: O_EXCL,
  O_NOFOLLOW, mode 600, fsync, removed again when the write fails), and says the path and the number of tasks.
- What is written: per task its id, goal, source, status, created and updated (UTC ISO 8601); per step its words,
  state, tier, capability, verified, outcome and when it ran. Never the planned arguments, the evidence, what a step
  produced or the screen line. A step whose capability is private (`Capability.private`, whose words
  `Runtime._log` does not keep) has its words withheld and so has its task's goal (which holds the same words);
  the task is marked `"withheld": true`.
- How the pack reaches the store: `LongTasks.__init__` (voice_os.longtask, built by the actor with the actor's own
  task store) sets `actor.runtime.task_store`; a pack's `run` is given the runtime. `ptt.py` cannot grow
  (tests/test_size_budget.py) and is not in this batch's files.
- Read-only and dry-run modes: unchanged rules, nothing added. Tier 1 is blocked in read-only mode and previewed in a
  dry run by `policy.gate` (pinned `"abpp"` in tests/test_c1_contracts.py DECISIONS, added in the same commit).
- Alternatives: an actor-level phrase in `LongTasks.handle` (it would not pass through the runtime's step gate, grant
  and audit record as a capability does); a new `file_write` primitive in the pack (needs `authgate.PRIMITIVES` and
  tests/test_effect_guard.py, outside this batch; `makefiles._write_new` already does exactly this write); writing
  the export into `state/` (the person asked for a file of their own, in their own folder).
- No tier is raised and no question or refusal an existing command meets is added: the new phrase had no meaning.
- Hands-free: by `handsfree.direct`'s existing rule (a fixed tier 0-1 phrase that deletes, sends or overwrites
  nothing and declares no deciding effect), the five phrases act without her name. Pinned in
  tests/fixtures/direct-phrases.txt (429 -> 434 phrases, hash 7d0a967dfd13c6cd) and tests/test_c1_contracts.py, in
  the same commit; the capability count in tests/test_capability_contract.py goes 160 -> 161. Making them need her
  name would mean an edit of `handsfree.py`, another batch's file; it is a one-line follow-up there
  (`_CHANGES_DATA`) if Ahmad prefers it.
- Evidence: tests/test_task_history.py::ExportTests (red before the pack was registered: "I did not catch that.";
  green after), the testlog of this batch.
- One file outside the section's list, with the coordinator's yes (state/verification/mission-2026-11-25/task-history/
  coordinator-answer-1.md, 2026-11-27 11:21 MST): `src/voice_os/consent.py`, one line of its own,
  `REPLY_KINDS["export_task_history"] = frozenset({CHOICES})`. The reply names the file written and a count, the
  same kind as `save_report` and `create_file`; tests/test_consent_fixes.py::ReplyKindsTests pins that every pack
  capability is named there (the first gate failed on it, gate1.txt). Pinned in tests/test_task_history.py: the
  reply holds neither a stored goal's words nor a private step's marker word.

## D2. Items 2 to 5 of W2-G are deferred

- Decision: the retention setting (MEM-006 b, F-5), the audit-log rotation (MEM-006 c), the locked-store fallback
  (REQ-P8-004.2) and the three scripts' private writers (MEM-001 a) are not done on this branch.
- Reason: deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10),
  coordinator-answer-1.md section 2.
- Left for a later pass: drafts of the retention change in the notes folder (`taskstore.item2.py`, a whole
  `src/voice_os/taskstore.py` with `Retention` read from settings.json beside the store; `test_task_history.item2.py`
  with `RetentionTests`), neither run. Found while reading for item 3: the readers of the audit log read only the
  tail of `state/audit.jsonl` (`recall.tail_records`), and read-only sessions may write only `policy.AUDIT_SINKS`, so
  a rotation also needs `recall.py` and `policy.py` (outside the section's list).

## D3. Review round 1 of the export (review-r1-full.json): S1, S2, C1, C2, C4 fixed or pinned; C3 left to Ahmad

- S1 (blocking): the file held a spoken password and a URL's token verbatim, which the audit log, the effect log and
  the panel redact. Decision: each stored goal, step's words and outcome passes through `voice_os.audit.redact_text`
  in `taskexport.history`, the same function the audit log uses. Alternative: `audit.redact` over the whole
  document (it would also replace fields whose name looks like a secret; none of the export's field names do, and
  the plain function says what is meant). Evidence: tests/test_task_history.py::SecretTests.
- S2 (blocking): Stop said while the store was read still wrote the file and the person heard "Stopped.".
  Decision: `ctx.cancel.check()` right before the write loop, as `makefiles.run_create_file` and
  `run_save_summary` do. Evidence: ::StopTests (the token is cancelled inside `history`; Documents stays empty).
- C1: a step stored with no spec (schema-1 rows, or a spec that could not be read back) had an unknown capability,
  so its words and its task's goal were written even when the step was private. Decision: fail closed; no spec
  means withheld. Alternative: plan the words again with `Runtime.spec_for` (it can call a capability's `bind` and,
  in read-only mode, the gateway: side effects an export should not have). Evidence: ::SpecLessRowTests.
- C2: a failed write that could not remove its unfinished file was answered "Nothing was kept". Decision: the reply
  is `makefiles._write_failed` (the neighbouring writers' sentence for both cases, which also records
  WRITE_PROBLEM for the check). Evidence: ::WriteFailureTests (removed and not removed).
- C4: read-only, dry-run, a symlinked Documents and the audit record's words were right but unpinned: pinned in
  ::ModeTests (they passed before the fix too).
- C3 (info): the five export phrases are the first hands-free direct phrases whose plan writes a file. Not changed:
  it follows `handsfree.direct`'s existing rule, and making them need her name is Ahmad's decision and an edit of
  `handsfree.py` (W2-E's file). With S1 fixed the file no longer holds a spoken secret.
- No tier, consent wording or check is lowered; the only behaviour the person meets that changes: the failed-write
  sentence names the file and says whether the unfinished file was removed, and Stop before the write leaves no file.
