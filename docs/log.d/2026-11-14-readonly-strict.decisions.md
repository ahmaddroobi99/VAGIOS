# Decisions: strict read-only and dry-run (branch feat/readonly-strict, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Builds on F1 (PR #49: `policy.ACTOR_QUESTIONS`,
`Capability.stores`).

## 2026-11-14 — The owner's rule, and where it is enforced

- **Rule (Ahmad, 2026-11-14):** read-only mode makes no persistent change to protected state; a dry run makes no
  external state change (it may build a proposed trace in memory). Reads of memory are allowed in both. What is seen
  or done stays available in memory for the session. Unknown actions fail closed. Ordinary mode is unchanged.
- **Decision:** one switch, `policy.persists(read_only=, dry_run=)` (False in both modes; `policy.keeps(ctx)` for a
  capability's context), and the stores themselves take it at construction, so no caller can get round it:
  - `TaskStore(path, persist=False)` and `ContextStore(path, persist=False)` read their file once through a
    read-only SQLite connection (`mode=ro`) into an in-memory database (`voice_os.sessiononly.session_copy`), then
    use only that. Nothing is written, made, set aside or pruned. A damaged file is left as it is (said once).
    The context store also reads a waiting `context-forgets.json`, so a forgotten item is not shown again, and leaves
    the file.
  - `voice_os.restricted.SessionOnlyPilot`: the autopilot reads a kept plan but never writes or removes
    `state/autopilot.json`.
  - `ScheduleBook(persist=False)`: the file is read, never saved, set aside or pruned. `ActorSchedules.tick` runs no
    schedule in either mode (a due one is left for an ordinary session to report as missed).
  - `voice_os.restricted.quiet`: the actor's models write no telemetry (`CloudModel.usage`, `ModelManager.metrics`).
  - `agentjobs.Board(persist=False)`: no job left running is settled (that writes `answer.txt` and `job.json`), no old
    job folder is pruned, no record is saved; `agentpipes.Pipelines.save` follows the board.
  - `commands.run_command`: a tier-0 command in read-only mode keeps no log file (`CommandRun.log` is
    `commands.NOT_KEPT`; `clispeak.verify_cli_answer` accepts that, since the output is in memory).
  - `layla.saved_switch(persist=False)` and `panel._spoken_hands_free`: "hands free on/off" saves no setting.
  - `panel._watch_memory`: no `state/logs/memory.log` line in read-only mode.
  - `dictate.Dictator.stop` (the older voice engine): no `state/session.json` save in read-only mode.
  - `fileops._looking_only` now calls `policy.keeps` (same behaviour).
- **Audit sinks (the one exception, named):** `policy.AUDIT_SINKS = ("audit.jsonl", "approvals.jsonl")`, under
  state/: `voice_os.audit.AuditLog` (one row per step, blocked and previewed ones included) and the approvals trail of
  `voice_os.approvals.Broker`. Both modes still write them, as a separately authorised security audit sink.
- **User-visible differences, restricted modes only:** "what do you remember" ends "This session changes no files, so
  the memory file is left as it is."; "hands free on" says the setting was not saved; schedules do not fire.
  Ordinary-mode replies are unchanged (the controls in `tests/test_readonly_strict.py` and the existing suites).
- **Alternatives:** per-caller checks in the orchestrator, `ptt` and each helper (rejected: the brief asks for central
  enforcement, and a new caller would bypass them); a process-wide "no writes" flag in `voice_os.paths` (rejected:
  global state, and tests run read-only and ordinary actors in one process); blocking multi-step runs outright in
  read-only mode (rejected: reads of several steps are allowed; only their record is not kept).
- **ptt.py stays at 1,943 lines:** two `parse` imports joined, `desktop`/`cancel` set on one line.

## 2026-11-14 — Inventory of persistent writes under src/voice_os (by `grep` for open-for-write, sqlite, os.replace,
rename, unlink, mkdir, json dump, write_private/append_private/open_private, set_aside/prune, rmtree, chmod)

Protected state, now session-only or not written in either mode (this batch):

| Writer | File(s) | Was reached in restricted mode by |
|---|---|---|
| `taskstore.TaskStore` | state/tasks.sqlite3 | every multi-step run (`orchestrator` create/move/mark_step/checkpoint), `longtask` budgets and confirmations, `interrupt_open` at start, trim, set aside |
| `contextstore.ContextStore` | state/context.sqlite3, context-forgets.json | `after`/`sync` after each step ("read the results"), expired rows deleted when the file is read, set aside, prune |
| `autopilot.Autopilot.save/_forget` | state/autopilot.json | a paused or held plan |
| `schedules.ScheduleBook` | state/schedules.json (+ `.corrupt-*`) | missed runs moved on at start, a due schedule moved on by `tick`, an unreadable file set aside, old copies pruned |
| `llm.record_usage` | state/logs/model-usage.jsonl | any cloud request (plans, summaries) |
| `models.ModelManager` metrics | state/logs/models.jsonl | any local model request |
| `commands.run_command` | state/commands/*.log | tier-0 "run command ls", `cli_answer` |
| `agentjobs.Board` (recover, prune, save, `judge`) and `agentpipes.Pipelines.save` | state/agent-jobs/*, pipelines | the board made on first use (listing jobs) and by the window at start |
| `layla.saved_switch`, `panel._spoken_hands_free` | state/settings.json | "hands free on/off" |
| `memwatch.record` (from `panel._watch_memory`) | state/logs/memory.log | the window's minute timer |
| `session.Session.save` (from `dictate.Dictator.stop`) | state/session.json | "stop" in the older voice engine |

Protected state already refused or previewed before this batch (checked by reading): `fileops` plan listing and
`filejournal` (journal, recover) via `_looking_only`; `forms._save` (state/form-drafts.jsonl) after the
`read_only`/`dry_run` returns; `resume.ResumeDraft` (ptt `save resume draft` checks); the actor questions of F1
(forget tasks, create/cancel schedule, lease, resume task, cloud rewrite); the memory forgets (`Capability.stores`);
`makefiles`, `patchfiles`, `patches` (including history.jsonl), `report.run_save_report` (tier 1),
`projectreport` (tier 1), `devtools` test runs (tier 2), `agentjobs.launch` (tier 3): all above tier 0, so the gate
blocks or previews them. `patches.discard_change` is tier 0 but a restricted session has no proposal to discard
(proposals are tier 1).

Audit sinks (allowed): `audit.AuditLog` → state/audit.jsonl; `approvals.Broker` trail → state/approvals.jsonl.

Transient, not persistent: `screen.Screen` screenshots, written and removed in the same call (`finally: unlink`).

Not reached by a command in these modes (process start, setup or developer tools), left unchanged, **for Ahmad's
decision**:
- `lifecycle`: the single-instance pid/lock file at window start; autostart and launcher entries and
  `save_settings` from the window's Settings clicks (`_answer_autostart`, `_toggle_start_window`,
  `_toggle_hands_free`): a person's direct configuration in the window, not a voice operation.
- `bridge`: the pairing token written at window start when the bridge is on (the add-on needs it to read pages).
- `extension`: state/debug/firefox.log and install.log when Firefox or the add-on is started (tier 1 and above by
  voice; the window may start the browser itself).
- `stt` model archive download, `devlogs` (the gate), `__main__` `bridge on|off` (an admin command with no mode).
