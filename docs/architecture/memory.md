# Memory and context

What Voice OS remembers, where, and for how long. (Machine memory, RAM and
swap, is in [reliability.md](reliability.md).) Updated for Phase 7 Stage 3
(persistent context, `docs/phase7/memory.md`).

## Three kinds, kept apart

| Kind | What | Where | Lifetime |
|---|---|---|---|
| Session memory | Everything a capability leaves for later in this run: options read, likes, the move to undo, window ids, page pictures, the remembered items below | `Runtime.notes` (in memory) | Until the window closes |
| Task context | An allowlist of notes that still mean something after a restart: the folder and file in use, the last search and its result titles, the page and the file last opened, the page summaries, the file or folder last made | `state/context.sqlite3` (`contextstore.py`), window only; the command line keeps it in memory | 7 days after its last change; "forget that", "clear this task context", "forget the context" |
| Execution history | Every action step, redacted | `state/audit.jsonl` (`audit.py`, read by `recall.py` and by "what do you remember") | Kept on disk; never copied into the task context |

Other state that survives a restart:

| Class | Today | Where | Lifetime |
|---|---|---|---|
| Durable tasks | Tasks of several steps: goal, steps as said, state of each step | `state/tasks.sqlite3` (`taskstore.py`) | 200 newest; "forget my tasks" |
| Autopilot plan | One unfinished plan, for "continue the plan" | `state/autopilot.json` | Until it ends or Stop |
| Writing session | Mousepad writing session: fields, sheets, an add-on install in progress | `state/session.json` (`session.py`) | Across restarts, for that writer only |
| Project registry | Readable roots for "explain this project" and file search; the GitHub account "my" means | `config/approved-roots.txt`, `config/github-owner.txt` | Until edited by you |
| Preferences | Start-at-login answer, hands-free listening | `state/settings.json` | Across restarts |
| Preferences | Chosen voice (Ryan unless you say "amy voice") | `speech._ACTIVE` | Until the window closes |
| Knowledge | — | — | **Not planned** until a measured retrieval need appears |

Nothing is remembered from page text, selections, dictated text or heard
speech beyond the working state above. A page summary is the model's
summary, not the page.

## The task context (`contextstore.py`)

- **Written through** after every step the runtime runs (`Runtime._run`):
  each allowlisted item whose notes changed is cleaned and written in one
  short transaction, with the task of several steps in progress
  (`Orchestrator.running`, an autopilot plan for all its rounds) and an
  expiry. Measured: about 6 ms on this laptop's ext4 when an item changed,
  under 0.1 ms when none did.
- **Restored** when the window starts (`Actor(context=…)` in `panel.py`).
  Expired rows are deleted when the file is opened and whenever a step ends.
- **One sanitizer** for everything kept: text that `llm.scrub` would change,
  or that names a password, token, cookie, secret environment variable,
  private key or bearer header, is refused; a web address is kept only as
  `pagecontrol.source_link` rewrites it (no user name or password, no private
  query values); a path is refused when any part is hidden or
  `files.is_secret` flags it. A refused item stays in the session only, and
  any older value of it is deleted from the file.
- **Never kept**: window ids, the undo of a file move (the file operations
  keep their own journal), page text, the text written into a made file.
- **The file**: mode 600 in a 700 folder, `PRAGMA secure_delete=ON` so a
  forgotten value is overwritten with zeros, `PRAGMA user_version = 1`,
  rollback journal (no WAL, which would keep old pages in a side file). A file
  SQLite cannot read, or of another schema, is renamed
  `context.sqlite3.corrupt-<UTC time>` (`paths.set_aside`) and an empty one
  started; the first reply says so once. A damaged `state/tasks.sqlite3` is
  handled the same way.

Voice commands (`remember.py`): "what do you remember", "what do you
remember about this task" (tier 0), "forget that", "clear this task context"
(tier 0), "open it again" / "open the page again" / "open the file again"
(tier 1), "summarize it" (tier 0), "save that summary" (tier 1, `makefiles`).
"forget the context" (`fileagent.py`) forgets everything, the file included.

## Rules any store must keep

1. **Observations go stale.** `contracts.Observation` carries `captured_at`
   and `fresh(now, max_age)`. A remembered page or file never authorizes an
   action by itself: "open it again" opens it through the same checked path,
   and "summarize it" reads only while that page is in front.
2. **No secrets.** Names, titles, addresses and paths only, through the one
   sanitizer.
3. **Inspectable and deletable.** "what do you remember" says what is kept;
   the three forget commands delete it from the session and the file.
4. **Sources and times.** Each remembered item records its task, when it was
   remembered and when it expires.
5. **Resume only verified checkpoints.** A step whose outcome was UNKNOWN is
   never resumed automatically; a page is remembered as opened only after its
   pick was verified.

## "Continue working on ClassroomOS"

"resume the task" and "continue the plan" resume a stored task or plan after
a restart, asking first about a step that may have happened. The task
context brings back what "it" meant (the project folder in use, the page and
the summary). A project registry beyond the two config files does not exist.
