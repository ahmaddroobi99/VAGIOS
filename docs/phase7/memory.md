# Phase 7, Stage 3: persistent contextual memory

Branch `feat/p7-memory` (worktree `.claude/worktrees/p7-memory`), from `feat/phase7-bridge-memory` at 8f66b96.
Goal: "open the second result", "summarize it", "save that summary", "open it again" resolve within a session and
after Voice OS restarts; "what do you remember (about this task)", "forget that", "clear this task context"; nothing
secret is persisted; a damaged store is recovered from.

## Design

Three kinds of memory, kept apart (also `docs/architecture/memory.md`):

1. **Session memory**: `Runtime.notes`, unchanged. Capabilities keep writing there.
2. **Task context**: `src/voice_os/contextstore.py`. An allowlist of notes (ITEMS) is written through to
   `state/context.sqlite3` after every step and restored when the window starts.
3. **Execution history**: `state/audit.jsonl`, read by "what do you remember" (`recall.recent_actions`), never copied.

### The allowlist

| Item | Note keys | Set by | Kept as | Meaning after a restart |
|---|---|---|---|---|
| `place` | `place` | fileagent, folderpick, choose (`options.remember_place`) | `{"folder", "file"}` paths | "it", "that folder", "open it in vs code" |
| `search` | `last_search`, `results` | registry/webcatalog/research search, `pagecontrol.run_list_results` | `[site, query]`, titles | what was searched; the result titles read |
| `page` | `opened_page` (new) | `contextstore.opened_page` after a verified `pick_result`/`open_option` | `{"title", "url"}` | "open it again", "summarize it" |
| `file` | `opened_file` (new) | `fileagent.open_in_editor`, `editor.run_open_file` | path | "open it again" |
| `summaries` | `summary`, `summary_url`, `reports` | `codehelp.run_summarize_page`, `report.add_to_report` | text, address, `[name, text, url]` list | "save that summary", "read the report" |
| `made` | `made`, `made_folder` | `makefiles` | `[kind, path]` (no file text), path | "create a text file inside it" |

Never kept: `web_pick` and every other window id, `moved` (file-move undo; the file-operations stage owns a journal),
`fetched`, options, likes, page pictures, the text written into a made file.

### The sanitizer (one, for everything kept)

- `clean_text`: refused (never cut) when longer than its limit, with control characters, when `llm.scrub` would change
  it, or when `_SECRET_VALUE`/`_SECRET_ENV` match: a named secret with a value (`password: …`, `token is …`,
  `api_key=…`), cookie and bearer headers, `user:password@` in an address, private key blocks, JSON web tokens,
  `AKIA…`, `github_pat_…`, `gh?_…`, `xox?-…`, and secret environment variables (`GITHUB_TOKEN=…`).
- `clean_link`: `pagecontrol.source_link` (http/https only, no user name or password, query and fragment values whose
  names look private dropped), then `clean_text`; "" drops the address.
- `clean_path`: absolute, no `..`, no hidden part, no part `files.is_secret` flags (`.env`, `id_rsa`, `*.pem`,
  `…password…`, `…secret…`, `…credential…`), and clean text.
- Rows read at start are cleaned again; a row that no longer passes is deleted.
- A refused item stays in the session only ("what do you remember" says "for this session only: it may hold a
  secret") and its older row is deleted, so an earlier value never lingers.

### The file

`state/context.sqlite3`: made 600 by `paths.open_private` before SQLite opens it, in a 700 folder;
`PRAGMA secure_delete=ON` on every connection; `PRAGMA user_version = 1`; one table
`items(item PRIMARY KEY, task, value JSON, created, updated, expires)`, one row per item (a mirror of the session, not
a history); one short transaction per step; a connection per operation (as `taskstore.py`), rollback journal (the
default DELETE mode). Checked at open with `PRAGMA quick_check` and the schema version.

### Write-through and restore

`Runtime._run` takes `memory.before(notes)` and calls `memory.after(capability, verified, said, notes, before)` in a
`finally`, so a step that fails or is stopped is remembered as it left the notes. `after` derives `opened_page`, then
`sync` compares each item's notes with what it last saw (`repr`), and writes or deletes only what changed. It never
raises; a write failure leaves the session as it is and `failed` says why. The actor builds the store before the
runtime (`Actor(context=…)`, `Runtime(memory=…)`), restores it into `runtime.notes`, and the window passes
`STATE / "context.sqlite3"`. The command line (`__main__.py`) passes nothing: in memory, as tasks are.

### Tasks

An item records the task in progress when it changed: `Orchestrator.running` (new) or `waiting_task`, and for an
autopilot round `<plan>-<n>` the plan id. Single commands record "". "This task" is the task in progress, else the
task of the newest item. Retention is `RETENTION_SECONDS` = 7 days after the item's last change; expired rows are
deleted when the file is opened, before each write-through, and before each memory command; what expired is kept by
name only (`ContextStore.expired`) so "open it again" can say it expired.

### Commands (`src/voice_os/remember.py`, a pack)

| Phrase | Capability | Tier |
|---|---|---|
| what do you remember / what are you remembering / what do you remember so far / what have you remembered | `recall_context {scope: all}` | 0, private |
| what do you remember about this task / … about the task / … for this task / … about this | `recall_context {scope: task}` | 0, private |
| forget that / forget that one / forget the last thing / forget the last thing you remembered | `forget_last` | 0 |
| clear this task context / clear the task context / forget this task context / forget the task context / clear the context of this task / forget what you remember about this task | `clear_task_context` | 0 |
| open it again / open that again / reopen it | `open_again {what: it}` | 1 |
| open the page again / open that page again / open the web page again | `open_again {what: page}` | 1 |
| open the file again / open that file again | `open_again {what: file}` | 1 |
| summarize it / summarize that / summarize that page | `summarize_it` | 0, private |
| save that summary / save the summary / save my summaries [in my <folder> folder] | `save_summary_file` (controls.py) | 1 |
| forget the context (existing) | `forget_context`, now clears the file too | 0 |

Grammar: nine phrases are in `command_phrases` (pack phrases, plus "save that summary" in `controls._GRAMMAR`), in
`tests/test_voice_regression.py` PHRASES (all their words are in the small Vosk model) and in
`tests/fixtures/parse-golden.json` (added with `scripts/parse_golden.py --add`: exactly these nine).

## Decisions

1. **Write-through in `Runtime._run`.** Alternatives: each capability saves what it sets (dozens of call sites, easy
   to miss one); save at exit (lost on a crash or SIGKILL). Every capability's run passes `_run`, so one hook covers
   all, and a crash loses at most the step in progress.
2. **One row per item, mirroring the session.** Alternative: a history of values. The session holds one value per key;
   a history would keep what the session already let go, and "forget that" would have to find every copy.
3. **Items group keys that mean one thing.** `summary`, `summary_url` and `reports` are one item, so "forget that"
   after "summarize it" leaves no copy of the summary in the report; `last_search` with `results`; `made` with
   `made_folder`.
4. **`pick`/`pick_address` are kept as `opened_page`, recorded only after a verified pick.** `pick` is set before the
   click and stays when the click fails; `pick_url` is never cleared, so it can belong to an earlier pick. The address
   is taken from `pick_address` (cleared at the start of every pick) or from `pick_url` only when the fetched result
   with that title has that address. The derivation lives in `contextstore.opened_page` because `pagecontrol.py`
   belongs to the Bridge stage; a one-line `ctx.notes["opened_page"] = …` in each success branch of
   `pagecontrol.run_pick_result` and `_pick_fetched` could replace it later.
5. **`opened_file` is set where a file is opened** (`fileagent.open_in_editor`, `editor.run_open_file`): one line each,
   in files no other stage owns.
6. **Refuse, do not redact, secret-looking text.** Alternative: keep scrubbed text with `[withheld]`. A summary with a
   password in it is not worth keeping without it, and refusing is simpler to check. Addresses are the exception:
   `source_link` rewrites them by design (drops the token, keeps the page).
7. **7 days from the last change.** Long enough for yesterday's task and a weekend; short enough that an old "it" does
   not surprise. A named constant (`RETENTION_SECONDS`, said as `RETENTION_SAID`).
8. **`secure_delete=ON` and the rollback journal, not WAL.** WAL keeps old page images in `-wal` until a checkpoint;
   the rollback journal is deleted at commit. Checked by tests that look for forgotten values in the raw bytes; with
   `secure_delete=OFF` those tests fail (3 of 3, tried once on purpose).
9. **"This task"** is the task of several steps or plan in progress, else the newest item's task. Alternative: a new
   context per window start, which would make "what do you remember about this task" after a restart empty.
10. **Ambiguity.** "open it again" with both a page and a file remembered asks which, unless only one of them belongs
    to this task. Never guessed: opening is tier 1.
11. **Damage.** `PRAGMA quick_check` and the schema version at open; `sqlite3.DatabaseError` (not a database, damaged,
    unknown schema) renames the file `<name>.corrupt-<UTC>` with its journal (`paths.set_aside`, mode 600) and starts
    empty. `sqlite3.OperationalError` (locked, cannot open) is not damage: the file is left alone and the session
    remembers in memory. The notice is printed by the window at start and said once, before the first reply
    (`Actor.accept` wraps `_accept`). `state/tasks.sqlite3` is handled the same way in `TaskStore.__init__`.
12. **Forget commands are tier 0**, like the existing "forget the context": they change only what Voice OS remembers;
    a dry run previews them. The audit log is not rewritten, and every forget reply says "The log of past actions is
    kept."
13. **"summarize it" checks the page in front** by its title (`pagecontrol.same_title` on the page name) or by the
    address the Bridge add-on reports (no key is pressed in the check); otherwise it says which page is in front.
    `pagecontrol.resembles` is too loose here: the results page "kalman filter at DuckDuckGo" resembles
    "Kalman filter - Wikipedia" (found by a failing test).
14. **"open it again" needs Firefox open** (it does not start Firefox) and accepts a window title that did not change
    only when it is the page itself; a changed title may resemble it as an opened result does, or the address shown
    must be the remembered one.
15. **"save that summary"** is a shorter form of the existing `_SAVE_SUMMARY` command (Documents, `summary.txt`, a
    taken name gets the next number). "save the report" keeps its meaning (`state/reports`).

## Commands run (real output)

| Command | Result |
|---|---|
| Baseline before changes: `pytest -q tests/test_fileagent.py tests/test_packs.py tests/test_parse_golden.py tests/test_voice_regression.py tests/test_private_state.py tests/test_orchestrator.py tests/test_recall.py tests/test_bridge_results.py tests/test_sourcelinks.py` | 81 passed, 99 subtests |
| `pytest -q tests/test_contextstore.py tests/test_remember.py tests/test_private_state.py` (at e64ca32) | 48 passed, 38 subtests, 1.7 s |
| Broad targeted batch (19 files incl. engine, choose, codehelp, autonomy, webresults, makefiles, organize) | 305 passed, 262 subtests, 24.9 s |
| Each commit's tree checked out with `git archive` and its tests run there | 73b8078: 81 passed; 2eae0b6: 129 passed |
| `mypy --strict src` | Success: no issues found in 106 source files |
| `ruff check src tests` | All checks passed! |
| Full suite under `flock state/pytest.lock` (at e64ca32) | 1362 passed, 1 warning (GLib deprecation), 3874 subtests, 112.2 s |
| Write-through measurement (`scratchpad/measure_context.py`, 200 runs, median / p95) | below |

Write-through cost, measured on this laptop (ms, median / p95; 200 syncs; the file was 12,288 bytes):

| | tmpfs (`/tmp`, where tests run) | ext4 (`/home`, where `state/` is) |
|---|---|---|
| sync, one item changed | 0.247 / 0.318 | 5.849 / 6.864 |
| sync, nothing changed | 0.016 / 0.021 | 0.073 / 0.104 |
| `after()` hook, nothing changed | 0.012 / 0.014 | 0.042 / 0.062 |
| open + check + restore at start | 0.834 / 0.894 | 0.841 / 2.106 |

The ext4 cost of a change is the rollback journal's fsyncs; a step that changes an item already takes hundreds of
milliseconds (a click, a page load, a model), so `synchronous` was left at its safe default.

## Limitations and what is not done

- **MANUAL-PENDING (live, Ahmad):** with the window and real Firefox: search, "open the second result", "summarize
  it", "save that summary", "what do you remember"; quit Voice OS and start it again; "what do you remember", "open it
  again" (a new tab with the page); "forget that"; then `strings state/context.sqlite3 | grep -i kalman` shows nothing
  for the forgotten item. Not run here (no real desktop or browser in this stage).
- The audit log keeps what was done (outcomes such as "Opened X, at <address>"); forgetting does not rewrite it.
- `secure_delete` overwrites the bytes inside the database file; the deleted rollback journal's disk blocks are
  freed, not overwritten (the file system decides), and an SSD may keep old blocks.
- Not remembered across a restart: `found_folder` ("open that folder" after "where is the file …"), the folder opened
  in the file manager, options read, likes, a pending choice. "open it" (without "again") still needs the options read
  in this session; "open it in vs code" works from the restored place.
- After a restart the result titles are information only: "open the second result" reads the page again, as before.
- A YouTube video picked by a screen click has no address: it is remembered in the session, not kept, and "open it
  again" says the address was not read.
- The command line (`voice-os run`) keeps the context in memory only: each run starts empty.
- `pagecontrol._pick_fetched` accepts any Firefox window whose title resembles the pick, changed or not; with the
  results page in front that can confirm the wrong page (the looseness decision 13 found). Not changed here
  (`pagecontrol.py` belongs to the Bridge stage); reported.
- The help texts (`sites.help_speech`), `docs/USER_GUIDE.md` and `docs/CAPABILITIES.md` do not list the new phrases
  yet.
