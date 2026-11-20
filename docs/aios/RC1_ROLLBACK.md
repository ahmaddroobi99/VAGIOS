# AIOS General OS RC1 — rollback and recovery

**For:** Ahmad. How to go back to main `4cb28e9` at any point of RC1, and what RC1 leaves on disk. Facts are from the
branch at the time of writing (`git diff 4cb28e9..feat/aios-general-os`); nothing here was run on the live machine.

## 1. What RC1 changes outside the code

| Where | What RC1 writes | Safe to keep after a rollback? |
|---|---|---|
| `state/audit.jsonl` | records of registered steps gain keys `effects`, `contract_schema`, `category`, `reversible`, `rollback`, `step_tier`; no key is renamed or removed (`docs/gios/phase-b/MIGRATION_STRATEGY.md`: the audit log only adds keys) | yes: older readers read the keys they know |
| `state/tasks.sqlite3`, `state/context.sqlite3` | no schema change on this branch (no `CREATE`/`ALTER TABLE` or version change in the diff) | yes |
| `state/studio/` | design snapshots and their index, only when you analyse a project | yes, or delete the folder |
| `state/theater/` | episodes kept as memories, and exported players | yes, or delete the folder |
| `state/nav/` | `os-settings.jsonl` (each desktop-setting change, its old value) and the editor-settings journal with a backup of `settings.json` before each change (mode 600) | keep until you have checked your settings (§3) |
| `~/.config/Code/User/settings.json` | one key, only after you approved a change | undo it before rolling back (§3) |
| XFCE/GNOME settings | one setting, only after you approved a change | undo it before rolling back (§3) |
| login, menu, services | nothing new: the console runs only when you start it and never at login | — |

## 2. Rolling back the code

- **Before any merge (now):** main is untouched. Stop the RC1 instance (Quit, or `kill -TERM <pid>`) and start Voice
  OS from the main checkout (`~/Desktop/OS/voice-os`). Nothing else is needed.
- **After a merge you approved:** the branch lands as one merge commit. `git revert -m 1 <merge-sha>` on main undoes it
  in one commit; the batch records under `docs/log.d/` and `docs/status.d/` are files of their own, so the revert is
  clean (`scripts/gate.py --strict-logs` checks it). Then restart Voice OS from main.
- **Only the refactor:** it is a separate branch on top of the feature branch; leaving it unmerged leaves the flat
  layout and every feature in place.

## 3. Putting back what you changed with RC1

1. Desktop settings: with RC1 still running, say "undo the system setting" until it says there is nothing left to put
   back. Without RC1: each line of `state/nav/os-settings.jsonl` names the setting, its tool and its old value; set it
   back by hand with the same tool (`xfconf-query -c <channel> -p <property> -s <old value>`, or `gsettings set …`).
2. Editor settings: with RC1, "undo the editor setting". Without RC1: copy the newest backup from `state/nav/` over
   `~/.config/Code/User/settings.json` (VS Code closed), after comparing them.
3. Files organised by voice: "put everything back" (unchanged by RC1).
4. The state backups from the checklist's §0 (`/tmp/rc1-backup/`) restore `tasks.sqlite3`, `context.sqlite3` and
   `settings.json` exactly, if anything looks wrong (Voice OS stopped first).

## 4. Recovery if RC1 misbehaves live

- **Stop now:** say "stop", press the Stop button, or close the Voice OS window; `kill -TERM <pid>` ends it cleanly
  (SIGTERM is handled). Stop never closes other applications (RC1 checklist 6.2 verifies it).
- **The console:** Ctrl+C in its terminal, or it ends with Voice OS when it was opened by voice.
- **A setting looks wrong:** §3.1, then report the line of `state/nav/os-settings.jsonl`.
- **Hands-free misbehaves:** "Layla, hands free off", or set `"hands_free": false` in `state/settings.json` and
  restart (the panel reads it at start).
