# Autonomous development log — 2026-10-31

Ahmad's 10-hour autonomous mission (pasted in chat at 13:46 PDT). This file
records what was selected, changed and measured, in order. Status words:
COMPLETE (code + tests + evidence), PARTIALLY COMPLETE, BLOCKED, NOT STARTED.

## Starting state (13:46 PDT)

| Item | Observed | Command |
|---|---|---|
| Branch / HEAD | `main` at `bf6597e`, up to date with `origin/main` | `git status`, `git log` |
| Uncommitted | only untracked `.vscode/` (Ahmad's; left alone) | `git status --short` |
| Work branch | `feat/autonomous-2026-10-31` created from `bf6597e` | `git switch -c` |
| Other agents | Codex app-server running (VS Code extension), no Codex task process; its worktrees `state/worktrees/codex-*` untouched | `ps aux`, `git worktree list` |
| Running app | PID 70040 (`python -m voice_os`, since 10:02) — not restarted | `ps aux` |
| Memory | 7.4 GiB total, **1.0 GiB available**, swap 5.8 GiB used (Firefox ≈ 3 GiB, VS Code ≈ 0.7 GiB) | `free -h` |
| Local models | Ollama up; only `qwen3:4b` (2.5 GB Q4_K_M, 36 layers, 8 KV heads); nothing loaded; `config/local-model.txt` names `qwen3:0.6b`, which is **not installed** | `ollama list`, `/api/tags`, `/api/ps`, `/api/show` |
| Approved roots | `voice-os` only (ClassroomOS not approved) | `config/approved-roots.txt` |
| Tests | **483 passed, 113 subtests, 1 warning, 37.96 s**, peak RSS 171 MiB | `.venv/bin/python -m pytest -q` |
| Strict mypy | **84 errors in 13 files (58 checked)**: engine 16, panel 15, forms 14, installcap 11, writing 7, listen 7, extension 5, `__main__` 5, screen 2, amo 2, stt/ptt/parse 1 each | `.venv/bin/python -m mypy` |
| Ruff | not installed | — |

Memory is the binding constraint for this session: no test or check may load
a 2.5 GB model while ≈ 1 GiB is available. Everything below is measured with
that in mind.

## Plan (highest value first, each one a commit)

1. Adaptive local model manager (discovery, memory fit, selection, release, status, metrics).
2. One approval broker shared by the runtime, forms, the actor's questions and revisions.
3. Multi-file code changes with per-file diffs, all-or-nothing apply, rollback, history.
4. Orchestrator: validate every step before running; tests for the full failure matrix.
5. Keyboard menu navigation with modifier release.
6. Voice regression phrases; type errors; Ruff in the venv.
7. ClassroomOS-shaped end-to-end fixture; bounded resource run; docs.

## Progress

### 1. Adaptive local model manager — COMPLETE (508143d)

- New `src/voice_os/models.py`: `ModelManager` reads `/api/tags`, `/api/ps`, `/api/show`;
  need = weights + KV cache (2 × layers × KV heads × head width × 2 B × 3,072 tokens, from
  the model's own metadata; 15% of the file without it) + 200 MiB runner + 600 MiB kept free.
  Order: configured model if it fits → an already-loaded chat model (never loads a second) →
  largest installed chat model that fits → none, with the reason. Embedding models excluded.
- `LocalModel` (assistant.py) chooses per request, can `release()` (keep_alive 0), writes
  metrics to `state/logs/models.jsonl` (600) without prompts or answers.
- "model status" / "which model are you using" (grammar + actor) and `./voice-os check`.
- Tests: `tests/test_models.py` 12, `test_assistant.py` +3, `test_planning.py` +2 (a real
  `LocalModel` against a stand-in Ollama: memory short → fixed commands work, planning says
  why; memory free → the installed 4B plans). Full suite 500 passed / 113 subtests.
- **Real server, read-only (13:58):** discovery against the live Ollama returned
  `qwen3:4b` needing **3,613 MiB** with **912 MiB** free → refused; `/api/ps` empty
  afterwards. **Real-model acceptance: BLOCKED** (no installed model fits in free memory;
  installing a smaller one or closing Firefox tabs is Ahmad's decision).

### 2. One approval broker — COMPLETE (a9ab124)

- New `src/voice_os/approvals.py`: one waiting request; words from tier only; grant bound to
  request id + capability + argument digest + tier; single use; expiry; supersede; Stop
  cancels; trail `state/approvals.jsonl` (600) with ids/digests only.
- Wired into `runtime.py` (steps), `forms.py` (fill tier 2, submit tier 3), `writing.py`
  (revision), `ptt.py` (plan/resume/forget questions, Stop, about/why lines), `handsfree.py`.
- **Bug fixed, reproduced first:** on 508143d, "stop" left a model-plan question alive and a
  later "approve" ran it (`after stop, approve -> Done, 1 steps. GitHub is open.`).
- Tests: `tests/test_approvals.py` 16 (+7 subtests): tier words, single use, no transfer to
  other arguments/capability/tier, expiry, supersede, Stop, reject scope, trail privacy,
  runtime binding when a step changes or its tier rises, tier 4 never asked, Stop drops a
  plan question. Full suite **516 passed / 120 subtests**; mypy still 84.

### 3. Multi-file code changes — COMPLETE with stub model (e54d3d9)

- New `src/voice_os/fixes.py`: "propose a fix for the failing tests" after a failing run;
  editable = project sources from tracebacks and the tests' imports (≤ 3), context = failing
  test files (never edited); SEARCH/REPLACE edit blocks, each matching exactly once in an
  offered file; 6,144-token window, 1,024 answer tokens.
- `patches.py`: `ChangeSet` — per-file checks, one diff with a section per file, file-by-file
  "show the change", all-or-none apply (pre-check every file; a write failure or Stop part
  way puts back what was written), all-or-none undo, per-file private backups, history ledger
  `state/patches/history.jsonl` (names/counts only). Single-file behaviour and messages kept;
  the 21 existing patch/safety tests pass unchanged.
- **Bug found and fixed:** tests run right after a same-size change used a stale `.pyc`
  (`return a - b` → `return a + b` still failed); test runs now set `PYTHONDONTWRITEBYTECODE=1`.
- Tests: `tests/test_fixes.py` 11 (+5 subtests) with a disposable two-module project and real
  pytest runs: full flow (2 failed → propose → per-file show → approve → 2 passed → repeat
  refused → undo), refusals (edit a test, unoffered path, `../../etc/hosts`, no match, empty
  search, prose), conflict after proposal, write failure part way, Stop part way, tests still
  failing after change, undo none-or-all, no failing run / passing run. Suite **527 / 125**.
- Real-model check: BLOCKED (memory, see 1).

### 4. Orchestrator validation and failure matrix — COMPLETE (45ec276, a1ee5d5)

- Every step is checked with the side-effect-free fixed planner before the first runs
  (`Hooks.check` → `Actor._check_step`): a refusal, unknown capability, invalid arguments or
  tier 4 anywhere refuses the whole task; stored tasks now hold each step's real tier (they
  held 0s); "resume the task" re-checks the remaining steps.
- A last step that recorded no audit evidence is reported as unchecked, not done.
- **Reproduced on 508143d first:** "open git hub and run apt upgrade" → opened GitHub, then
  answered `Done, 2 steps. GitHub is open. I will not run system commands…`, tiers `[0, 0]`.
  Now: `Step 2, run apt upgrade: … I did not start the task, so nothing ran.`, no records.
- Tests (+6 in `test_orchestrator.py`): forbidden step refuses all, tiers stored `[1, 2]`,
  check-hook refusal, unconfirmed (timeout) step ends the task and stays resumable as "may
  have happened", resumed task re-checked, last step without evidence. Existing tests already
  covered success, Stop, failure, limits, approve/reject continuation, dry run, crash →
  interrupted → resume without repeating verified steps, history/forget.
  Suite **533 passed / 125 subtests**.

### 5. Keyboard menus — COMPLETE in fakes, live check PENDING (e82a331)

- New `src/voice_os/menus.py` + `menu_key` capability (tier 1): "open the <name> menu" presses
  the program's own Alt mnemonic from a table (VS Code, Firefox, Mousepad, Thunar), only with
  the window in front; the menu must be seen to open (new menu window, or a changed picture for
  VS Code's in-window menus); "next/previous menu", "close the menu" only while a menu is open
  (for VS Code: one opened by voice in the last 60 s). Never Enter; items are chosen with the
  existing "click <words>" path and its label tiers. Stop calls `Desktop.release_modifiers()`
  (`xdotool keyup` of every modifier).
- Tests: `tests/test_menus.py` 6. **Live desktop check not run**: Ahmad's Firefox was the
  active window on workspace 3, and the check would take focus. Procedure in
  `docs/NEXT_DEVELOPMENT_STEPS.md`.

### 6. Voice regressions — COMPLETE for synthetic voices (4907563)

- Synthetic run (Piper ryan+amy through the panel's `decode_hold`, 2 samples): the page pass
  missed **"approve submit" 4/4** (page grammar lacked it — the phrase that approves a form
  submit on a page) and heard **"go to git hub" as "go to get hub" 4/4**. Fixed (page grammar;
  whole-phrase slip; "go to git hub" in the command grammar). Re-run: both 4/4 in both passes.
  Near-miss approvals ("approved submit", "a submit") are deliberately never rewritten.
- Full synthetic eval after the change (1 sample × 2 voices): commands **117/120**, page
  **118/120**, searches 7/8, sentences 1/2, topics 19/20; decode median 0.173 s. Remaining
  misses: "click save" → "click say" (amy), "mute" → "is", "press the sign in button".
- `tests/test_voice_regression.py` 6 (+24 subtests): mission phrases are whole grammar phrases
  (with/without "AIOS"), parse correctly, gate answers known, approvals are page phrases, and
  **every grammar word is in the small Vosk model's vocabulary** (273 words, 0 missing).
- Real microphone: NOT RUN (MIC-06–12 remain Ahmad's).

### 7. Type checking and lint — COMPLETE (5d2cfc4, 606b92c)

- Strict mypy **84 → 0 errors** (62 files). No `# type: ignore` added; one removed. Untyped
  third-party modules (gi, pyatspi, vosk) declared in `[[tool.mypy.overrides]]`.
- Ruff **0.16.10 installed in `.venv` only** (pinned in the dev extra; authorized by the
  mission for trusted dev dependencies). Rule set E4/E7/E9/F/B/PLE: 19 findings → 0 (10 unused
  imports, an unused variable, raise-from, zip strict, test lambdas binding loop variables).
  The default 0.16 rule set reports 406 mostly stylistic findings (120 blind-except, which is
  deliberate around desktop probing); not adopted.

### 8. Developer scenario end to end — COMPLETE on fakes (df9a7da)

- `tests/test_scenario.py` 3: "AIOS, open GitHub, find my ClassroomOS repository, open the
  project in VS Code, run its tests, explain the results, and propose a fix for the failing
  tests" on the fake desktop, with a disposable approved ClassroomOS and a stand-in model.
  Four steps run, the test run waits for approve (tiers stored `[1, 1, 1, 2, 0, 1]`), the real
  pytest run fails, the results are explained, a one-file fix is proposed from edit blocks,
  shown, applied after approve, and the real tests pass. Rejecting the test run runs nothing
  after it.
- **Bug found and fixed:** Stop while a task's step waited for approval left the orchestrator
  holding the task; a later "approve" answered `There is nothing to approve. I did not run: …`
  and moved it to failed. Stop now ends that task as cancelled (orchestrator + ptt, 9 lines).
- Live desktop and real model: NOT RUN (focus, memory).

### 9. Firefox page bridge — PARTIALLY COMPLETE (ebf1056)

- New `src/voice_os/bridge.py`: an opt-in long poll on 127.0.0.1 for a paired add-on
  (`browser-extension/voice-os-bridge/`, MV2, read-only). The add-on reports role, name and box
  of the visible controls, never field values or password fields. Requests need the pairing
  token (`state/browser-bridge.token`, 600), a loopback Host and no web-page Origin; reports
  are size-limited and checked field by field. `BridgedScreen` gives the existing click path
  these controls for the Firefox window whose page title matches, so label tiers, the re-read
  before the click and "what can I click" work unchanged. `./voice-os bridge on|off|status|pair`.
- Tests: `tests/test_bridge.py` 12: paired answer, refusals (no token, web Origin, other Host),
  stale answers, silent add-on timeout, loopback only, private token, malformed/oversized
  reports refused whole, icon button clicked at its box, moved control not clicked, page names
  are data only (consequential words still need "approve submit"), another page's report falls
  back to the accessibility tree, "what can I click".
- Not done: the add-on was never loaded in Firefox. Loading it is Ahmad's decision.

### 10. Memory release; a menu opened over another — COMPLETE (4a26af7)

- The window's minute memory sample now unloads the local model Voice OS used last (off the
  GTK thread) when less than 400 MiB is available, instead of waiting for Ollama's one-minute
  keep-alive; `LocalModel.release` forgets the model once unloaded (`test_assistant.py`).
- "open the help menu" while the File menu is open counts the moved menu window as evidence
  (`test_menus.py`, now 7).

## Close (19:33–19:50 PDT)

The session was interrupted at about 15:10 (a 20-minute soak and a `./voice-os check` were in
flight; the machine rebooted at 19:21). Another Claude session (os-33) resumed after the reboot,
re-ran the checks, wrote sections 8–10 and STATUS, started a second soak, and handed the docs
commit back to this session. Active development time: about 1 h 25 min (13:46–15:10) plus
this close; not the 10 hours budgeted.

### Final acceptance matrix

| Category | Result | Evidence |
|---|---|---|
| Startup | PARTIALLY COMPLETE | `./voice-os check` runs (19:28); the login start after the reboot ran the branch's code 19:21–19:24 ("window closed"); no live use of the new features |
| Existing functionality | COMPLETE (automated) | 483 → 561 tests, 113 → 159 subtests, all passing; no existing test weakened |
| Voice pipeline | COMPLETE (automated) / MANUAL-PENDING (mic) | voice regression tests; synthetic eval 117/120, 118/120; MIC-06–12 open |
| Local AI | COMPLETE (selection) / BLOCKED (real model) | test_models, live discovery: 3,613 MiB needed, ≤ 1,982 MiB free |
| Orchestration | COMPLETE | test_orchestrator (+7), test_scenario |
| Permissions | COMPLETE | test_approvals; two approval/Stop bugs fixed; tiers unchanged |
| Browser | PARTIALLY COMPLETE | bridge protocol and click integration on fakes; add-on not installed |
| Desktop | PARTIALLY COMPLETE | keyboard menus on fakes; no live keystroke check |
| Developer tools | COMPLETE with stub model | multi-file fixes with real pytest runs; rollback, conflict, Stop |
| Task memory | COMPLETE | crash/resume tests; Stop ends a waiting task; resume re-checks steps |
| Type checking | COMPLETE | mypy strict 84 → 0; Ruff correctness set clean |
| Memory | PARTIALLY COMPLETE | soaks below; no hours-long run with Firefox, VS Code and a model |
| Documentation | COMPLETE | README, STATUS, TESTLOG, DECISIONS, COLLABORATION, NEXT_DEVELOPMENT_STEPS |
| Git | COMPLETE | 13 local commits on `feat/autonomous-2026-10-31`; not pushed |

### Stability

- Soak #1 (14:48, this session) was cut off by the session end at about 635 s: RSS 93,992 →
  94,056 KiB between rounds 635 and 755, fds 4, no child processes.
- Soak #2 (19:29–19:49, run by os-33): 1,374 rounds, no problems; RSS +452 KiB from warm-up to
  the last sample before a swap-out drop (94,596 → 65,288 KiB, not a release of memory).
  `scripts/soak.py` now samples VmSwap too and judges growth on RSS + swap.
- Not run: hours-long soak with Firefox, VS Code and a loaded model.

## Evening build (19:50–20:20 PDT) — Ahmad: "Build other features. We can test them later."

All COMPLETE in automated tests only (fakes, stand-in model, disposable projects with real pytest
and git); none was run live or with a real model.

| Feature | Commit | What it does |
|---|---|---|
| Fix the failing tests (task-scoped lease) | 6ec11f7 | One approve for a stated bounded job; lease covers only tier-2 run/apply/undo in that project, ≤ 7 uses, 10 min, ended by Stop; rounds undo themselves when they do not help |
| Applied changes stack | 6ec11f7 | "undo the change" goes newest first and names the earlier change |
| What changed / why the tests failed / summarize this page | eb243a0 | Read-only git status (GIT_OPTIONAL_LOCKS=0); model explanation with a no-model fallback; page summary from OCR words as data |
| Time, date, timers, reminders | eb243a0 | Memory only, never logged; ≤ 10, ≤ 1 day; Stop keeps them |
| Sentence ending in the fix job | 475a999 | The orchestrator treats the actor's own questions as waiting steps |
| Open a file at a line; questions answered in words | 2b7ef48 | `code -g file:line`; local-model answers that cannot act, not logged |
| Propose tests (new files) | 71a71fa | patchfiles create/remove with O_EXCL and identity checks; new file only in tests/, never replacing one |
| Folders, file/task managers, explain this file, help | 6571f8f | Home folders in Thunar; allowlist grows by two (calculator stays off); help names the new commands |

Safety notes: the lease is the only approval that covers more than one step; it is created only from
a granted request of its own kind, covers no tier-3 capability, one project, a fixed number of uses
and a deadline, and Stop ends it (`tests/test_autofix.py::LeaseTests`). Model text is still never
executed; questions, summaries and explanations are spoken and logged by length only.

## Your own files (22:41–22:55 PDT) — Ahmad: "continue"

COMPLETE in automated tests only (scratch home folders, stand-in Thunar); not run live.

| Feature | Commit | What it does |
|---|---|---|
| What did I download | 2d6da26 | Three newest finished files in ~/Downloads with ages; counts `.part`/`.crdownload` as arriving; secret-looking names said as "a private file" |
| Where is the file … | 2d6da26 | Name search (any case) in the six home folders, breadth first, no hidden folders or links, ≤ 200,000 entries / 16 levels / 4 s, says when cut short; secret names refused |
| Open that folder | 2d6da26 | Opens the single match's folder in Thunar after re-checking it is a visible folder inside home; verified by the window title; folder name kept out of the log |

Not built, on purpose: "open my latest download" (opening a downloaded file can run it).
