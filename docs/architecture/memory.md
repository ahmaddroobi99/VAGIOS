# Memory and context

What Voice OS remembers, where, and for how long. (Machine memory, RAM and
swap, is in [reliability.md](reliability.md).)

## What exists

| Blueprint class | Today | Where | Lifetime |
|---|---|---|---|
| Working | Current site (`site_mode`), last search, field target and the phrases written there, pending approval, last reply, last heard text, agent steps | `ptt.Actor`, `FieldDictation`, `Runtime` attributes | Until the window closes or “stop” |
| Session | Mousepad writing session: fields, sheets, an add-on install in progress | `state/session.json` (`session.py`) | Across restarts, for that writer only |
| Durable task | — | — | **Planned** |
| Project registry | Readable roots for “explain this project” and file search; the GitHub account “my” means | `config/approved-roots.txt`, `config/github-owner.txt` | Until edited by you |
| Preferences | Start-at-login answer | `state/settings.json` | Across restarts |
| Preferences | Chosen voice (Ryan unless you say “amy voice”) | `speech._ACTIVE` | Until the window closes |
| Knowledge | — | — | **Planned** |
| Audit | Every action step, redacted | `state/audit.jsonl` (memory keeps the last 2,000) | Kept on disk; no rotation yet |

Nothing is remembered from page content, selections, dictated text or heard
speech beyond the working state above.

## Rules any future store must keep

These follow from what the code already does:

1. **Observations go stale.** `contracts.Observation` carries `captured_at`
   and `fresh(now, max_age)`. Dictation re-checks the window before every
   phrase instead of trusting an earlier observation. A stored desktop state
   must never authorize an action by itself.
2. **No secrets.** Store names and paths, not tokens or passwords; redact as
   `audit.redact` does.
3. **Inspectable and deletable.** Today everything is a plain file under
   `state/` or `config/`. A database must keep a “show” and a “forget” command.
4. **Sources and times.** Each remembered fact records where it came from and
   when, as audit records do.
5. **Resume only verified checkpoints.** A step whose outcome was UNKNOWN is
   never resumed automatically.

## Proposed store (not built)

SQLite in `state/aios.db`, created only when the first durable feature needs
it (roadmap P8/P10):

```text
projects(id, name, owner, repo_url, local_path, trusted_at)
tasks(id, goal, state, created_at, updated_at)
steps(id, task_id, capability, arguments_redacted, outcome, evidence, at)
approvals(id, task_id, step_id, phrase, granted_at, expires_at, used_at)
preferences(key, value, updated_at)
```

`config/github-owner.txt` and `config/approved-roots.txt` would seed
`projects`. A vector index is not planned until a measured retrieval need
appears.

## “Continue working on ClassroomOS”

Not possible today: no task history survives a restart and there is no
project registry beyond the two config files. It needs the `tasks`/`steps`
tables, a “what was I doing” read-back, and a proposal that waits for
approval before any step runs again.
