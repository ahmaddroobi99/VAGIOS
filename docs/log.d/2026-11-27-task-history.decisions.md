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
