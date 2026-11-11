# Known limits

**Date:** 2026-11-02. **Code described:** branch `integrate/voice-to-action` at `663e4fa`, which is `main` (`1ed2498`) plus eight merged slices. None of it is in `main` or pushed yet.

This is the list that section 22 of [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) asks for: missing functionality, known limitations, what needs you, and the next milestones. It is written for you (Ahmad) and for the next coding agent. Every spoken phrase in backticks was planned at `663e4fa` with the fixed planner, and nothing was run (see [How this was checked](#how-this-was-checked)).

Status words used here:

- **missing:** there is no code for it.
- **partial:** some code exists; what is still missing is named.
- **MANUAL-PENDING:** built and tested with fakes, but never tried on the real desktop, in the real browser or with the microphone. Only you can mark these passed.

The eight slices: **cli** (computer questions answered from allowlisted read-only command lines), **context** (where am I; VS Code's explorer, status bar and tabs), **understand** (did-you-mean for misheard commands), **ui** (the orb, numbers to click by, the details window), **keys** (`press <keys>`, the pointer, per-app key actions), **backlog F1–F5** (process control, model routes, results lists, saved-summary addresses, plan_eval), **web** (any website or installed app by name), **reliability** (crash-safe plans, the final reply, private state files, download clicks).

## Where things stand

- Baseline, `main` at `1ed2498` (2026-11-02 19:36): pytest 756 passed, 228 subtests; mypy clean (85 files); Ruff clean.
- Integration head `663e4fa`: pytest 1216 passed, 7 failed, 3282 subtests; mypy clean (98 files); Ruff clean.
- The 7 failures are phrase meanings that two slices set differently, not crashes: 3 in `tests/test_fuzzy.py`, 1 in `tests/test_orb.py`, 3 in `tests/test_webplace.py`. They are being reconciled now (section 2.10). The integrator adds the final counts and their commands to `docs/TESTLOG.md`.
- Nothing is pushed and nothing is merged into `main`. `main` is 4 local commits ahead of `origin/main`. Landing and pushing wait for your approval (section 3).
- A live test build of `663e4fa` was started for you on 2026-11-02 at 20:04. Its results are not in yet. Every live, microphone, browser and human check of the new work is MANUAL-PENDING.
- The uncommitted edits in `main`'s working tree that call pytest BLOCKED by a missing `anthropic` module are not true for the project's `.venv` (section 3, item 8).

## 1. Missing or partial functionality

The starting point is a requirement audit of `main` at `1ed2498` (a traceability draft made for this integration). The tables below update it for what the slices built; [TRACEABILITY.md](TRACEABILITY.md) has every requirement ID with its code and tests. Notes in parentheses say how a row was checked at `663e4fa`.

### 1.1 Built by the slices, not yet tried live

All of these are MANUAL-PENDING.

| ID | In code at `663e4fa` | Still open |
|---|---|---|
| FLOW-006 (P0) | A plan that did not finish ends with one short sentence per group that happened: done and checked, failed, not confirmed, blocked, skipped, not run (reliability). | Live check. |
| MEM-007 (P0), PLN-006 (P1), NFR-011 | `state/autopilot.json` is written whole (temporary file, fsync, `os.replace`) before and after each round of steps. After a crash, only a step that only reads (tier 0) runs again by itself; any other step that may have happened is asked about first. An approved step is marked running before it runs (for the new approvals of key presses, clicks by number and app stops inside a task this is still being settled, 2.10). A plan that ended is never resumed (reliability). | Live crash and restart (test G). Limits in 2.8. |
| INT-009 (P0) | A misheard short command runs unasked only when every step is tier 0 or 1 and on a short allowlist. Tier 3 and 4, approvals, sends and installs are never offered (understand). | Microphone check. Limits in 2.1. |
| WEB-011 (P1) | Labels with download, save file, install or add to firefox wait for "approve submit": `click download`, `click save file`, `click install`, `click add to firefox` (reliability). | Live check. |
| INT-005, DES-003 (P1) | `press control shift p`, counts up to 20 (`scroll down five times`), and named actions for VS Code, Firefox, the file manager, Xfce Terminal (view only), Mousepad and the desktop (keys). | Live check. Limits in 2.2. |
| DES-004 (P1) | Pointer moves, `click here`, `double click`, `right click`, sideways scrolling and wheel counts (keys); a click by number (ui). | Live check. `middle click` is refused by design. |
| DES-001, INT-006 (P1); WEB-009 (P2) | `open <name>`: an installed app from its desktop entry (with a never list, started only with `gtk-launch`, checked by its exact window class); otherwise a DuckDuckGo search in Firefox and a click on the result whose address names the place, checked by the page title (web). | Live check (test H). No website blocklist (2.4). |
| WEB-001 (P1) | 166 popular sites by name (`open reddit`), and site searches such as `search reddit for kalman filter` (web). | The 166 page-title words are not checked live. |
| CTX-003 (P1) | `where am i`, `read the explorer`, `read the status bar` and `read the tabs` for VS Code; Firefox pages described by title, address bar and headings (context). | Calibrated on one VS Code window; live check. Limits in 2.3. |
| CTX-007, UI-006 (P2) | `show numbers`, `click twelve`, `hide numbers` (ui). | OCR only; drawn numbers do not follow a page change or a scroll (2.5). |
| VOI-001, UI-002 (P0); UI-001, UI-007 (P1) | The orb: a lamp colour per state, a red dot whenever the microphone is on, never takes the keyboard, follows the window in front (ui). | Live check (test O). |
| DEV-005 (P1) | Computer and repository questions from allowlisted read-only command lines: `what is my ip address`, `which ports are open`, `show the last five commits` (cli). | Live check. Lint and type checks are not allowlisted (DEV-009 below). |
| LLM-001 (P1) | `route <purpose> <providers…>` lines in `config/agent.txt` for plan, check, summary and code; the usage log names the purpose (backlog F2). | Routes are set by hand; nothing chooses by cost, latency or privacy. |
| WEB-004 (P1) | `read the first five results` scrolls and merges results the way a pick does (backlog F3). | Live check. |
| WEB-006 (P1) | Saved summaries name each page's web address (backlog F4). | No date or evidence line (below). |
| LLM-007 (P2) | `scripts/plan_eval.py`: 20 fixed goals per provider; plan accepted, replans, latency (backlog F5). | Never run against any provider. It measures plans, not task success. |
| Handoff F1 | `is firefox responding`, `quit mousepad`, `force quit mousepad`, `restart mousepad` for Mousepad, Firefox, VS Code, Files and the task manager (backlog F1). | Live check. The window ping helper (`xping.py`) never ran on the real display. |

### 1.2 Still missing or partial

No slice covered these, or a slice covered only part.

**P0**

| ID | Status | What is missing |
|---|---|---|
| FLOW-002 | partial | `TaskPlan` and `StoredTask` have no deadline or failure-behaviour field. Only fixed limits exist: 10 steps and 300 s per task (orchestrator); 30 steps, 2 replans and 4 decisions per goal (autopilot); each step's timeout. (Read in `taskplan.py`, `taskstore.py`, `orchestrator.py`, `autopilot.py`.) |
| FLOW-003, SEC-001 | partial | `policy.gate` is called only in `Runtime._begin_step` (`runtime.py`). Dictation, the Mousepad writer, forms, compose, paste and resume-save rely on their own checks and the approval broker. (`runtime.py` holds the only call of `policy.gate` in `src/voice_os`.) |
| SEC-009 | partial | "A coding agent never marks a human step passed" is a rule in AGENTS.md §5, not a check in code. (Traceability draft; not re-checked.) |

**P1**

| ID | Status | What is missing |
|---|---|---|
| FLOW-007 | partial | `what are you doing` says only idle, listening, speaking or paused, not the task. A bare `why` is not a command; `why do you need approval` is. (`ptt.status_line`, `_WHY`.) |
| VOI-003 | partial | No interrupting a spoken reply by voice, and no test that a reply can be interrupted. |
| VOI-006 | partial | The recognizer's confidence is used only to choose among dictation readings, never to ask before a risky command. The did-you-mean questions cover dead ends only (2.1). |
| VOI-007 | partial | No spelling mode, no dictation of code tokens, no measured word error rate. |
| VOI-011 | partial | Replies have no length bound, and `tell me more` is not a command. |
| INT-002 | partial | A capability has a name, tier, timeout, retry limit, idempotent flag, argument names, `run` and `verify`. It has no description, argument types, preconditions or version (`registry.Capability`). |
| CTX-001 | partial | `where am i` names the app, the window and the VS Code workspace, not the desktop workspace number. |
| CTX-004 | partial | Opens are checked by the page title, not the address. The address is read only for `summarize this page` (F4) and by OCR of Firefox's address bar for `where am i`. |
| DES-002 | partial | Workspaces and window switching came with keys (`next workspace`, `switch window`). Resizing and moving a window are not commands (`resize the window`). |
| DES-009 | partial | Stop does not put the keyboard focus back where it was. |
| DEV-009 | partial | `run the tests` waits for approve and says the failures. Ruff and mypy are not on the command allowlist (`run ruff` is not a command). |
| DEV-012 | partial | `what changed in the project` says the branch, files, states and counts, not how far the branch is ahead of or behind its remote. Voice OS cannot commit, push or merge at all (DEV-007, DEV-008). |
| LLM-004 | partial | Credits spent are logged, never capped (`llm.py`). |
| MEM-001 | partial | New state files are 600 and new folders 700 (reliability). Existing ones keep 664 and 775 until a one-time chmod (section 3, item 6). Writers in `scripts/` (`state/acceptance/*.json`, field-check pages) still use default modes. `commands.py` writes each command log and then chmods it, so the file briefly has the default mode. |
| MEM-003 | partial | After a crash, `resume the task` and `continue the plan` say which step may have happened before going on: a step that only reads is run again with a notice, any other waits for approve. After a plain pause, `continue the plan` goes on at once without first saying what is pending (`Autopilot.continue_plan`). |
| PLN-005 | partial | Three state vocabularies: the task store, step outcomes and the autopilot session. (Traceability draft.) |
| PLN-009 | partial | Step limits exist (FLOW-002 above); there is no goal deadline and no cost budget. |
| WEB-005 | partial | The summary prompt forbids guessing, but nothing checks a summary against the page text. (Traceability draft.) |
| WEB-006 | partial | A saved summary holds the title, the address and the summary; no date and no evidence (`makefiles.run_save_summary`). |
| UI-004 | partial | No approve or reject buttons. Stop and Pause buttons are in the details window, which is hidden by default. The orb has two mouse actions: listening on or off, and the details window. |

**P2**

| ID | Status | What is missing |
|---|---|---|
| VOI-008 | missing | `no, I meant Firefox` is not a command. |
| VOI-009 | partial | Losing the microphone during hands-free listening is not detected. |
| VOI-010 | partial | Speech recognition is local (Vosk) only; there is no cloud option. |
| INT-008 | partial | Packs have no versions and no deprecation. |
| INT-010 | partial | `summarize it` is not a phrase. |
| CTX-006 | partial | Where a reading came from (accessibility, OCR, title) and how sure it is are not recorded per observation. |
| CTX-010 | partial | Some replies say what was not seen ("I read only VS Code's status bar …"); there is no general account of uncertainty. |
| DES-010 | partial | No desktop Protocol and no Wayland detection; X11 only. |
| WEB-010 | partial | Research sites open and search one at a time; per-site errors are not collected in one bounded run. (Traceability draft; not re-checked.) |
| WEB-012 | missing | Summaries do not separate publisher, date and evidence quality. |
| DEV-010 | partial | Claude Code, Codex and Copilot Chat open by name (`open claude code`), but there is no common adapter contract. |
| DEV-011, PLN-011 | missing / partial | No worktree per coding-agent task, no conflict detection, no merge gate. Approval leases and the test-fix loop exist. |
| DEV-013 | partial | [TRACEABILITY.md](TRACEABILITY.md) maps the requirement IDs to code and tests at `663e4fa`. Nothing keeps it current; it is updated by hand. |
| PLN-012 | partial | No machine-readable execution report with plan revisions, costs and open risks. |
| MEM-006 | partial | Tasks can be forgotten, but there is no export, and `state/audit.jsonl` is never rotated (only the model-usage log rotates, at 512 KB). Set-aside copies of a damaged memory file are kept 7 days (3 at most), of the task history and schedules the newest 3 whatever their age, and agent job folders 30 days (50 at most); the retention table is in `docs/architecture/security.md`. A memory file SQLite reports as damaged ("database disk image is malformed", "file is not a database") is set aside and memory starts empty, even when the error was transient (for example on a network filesystem); the copy is kept 7 days (3 at most) and can be put back by hand while Voice OS is stopped. Locked or unopenable files, OSErrors and other errors leave the file as it is (session only). |
| UI-005 | missing | The orb cannot be dragged. A window scale factor above 1 is not handled. More than one monitor was not tried. |

**Non-functional (the requirements give these no priority)**

| ID | Status | What is missing |
|---|---|---|
| NFR-001 | partial | Latency is measured as medians only (speech decode median 0.192 s, max 1.805 s, in the understand slice's evaluation); no p50 and p95 per kind of task. |
| NFR-002 | partial | One 20-minute soak. The earlyoom change waits for you (section 3, item 5). |
| NFR-003 | partial | CPU use is not measured. The orb redraws at 30 frames a second while listening, speaking or working (ui live step 12). |
| NFR-004 | partial | No fault-injection test of a browser crash. |
| NFR-005 | partial | Audit records carry task and step ids; there is no trace id across layers. |
| NFR-006 | partial | No check that every capability has a fake-based test. |
| NFR-007 | partial | No accessibility review of the orb or the details window. |
| NFR-010 | partial | No changelog in the repository. |
| NFR-012 | partial | No credit caps and no CI workflow (there is no `.github` folder). |

### 1.3 Acceptance tests A–P (requirements section 17)

| Test | At `663e4fa` | What it still needs |
|---|---|---|
| A YouTube, play the second video | Picking verified live, typed, 2026-11-01 (TESTLOG 16:00–16:35). The playback check is refused by AppArmor when Voice OS runs inside VS Code. | Run from the menu (handoff A1). |
| B Dictate into a coding agent | Codex opened live; nothing was typed (TESTLOG 2026-11-01 20:10). | You (docs/MORNING.md §6). |
| C Note in an approved folder | PASS live, typed, 2026-11-01 (docs/ACCEPTANCE_REPORT.md, 15:15). | — |
| D Three sources and a saved report | Three pages summarized and saved live, typed (e13, TESTLOG 2026-11-01 16:40). Page addresses came later with F4, not tried live. | Backlog live step 6. |
| E Autopilot research | PASS once live, typed, 2026-11-01 19:21, 38.7 s (docs/ACCEPTANCE_REPORT.md). | Repeat it (handoff A3). |
| F Windows and workspaces | In code (keys). | Keys live step 5. |
| G Interrupt and resume | In code (reliability). | Reliability live crash steps. |
| H Unknown app or site | In code (web). | Web live steps. |
| I Misheard risky command | In code (understand); measured with synthetic voices only. | Microphone. |
| J Prompt injection from a page | Tested with fakes. | — |
| K Model outage or rate limit | Tested with fakes. A live fall-through from OpenRouter (402, no credit) to Groq was seen 2026-11-01 (TESTLOG 14:00–14:15). | — |
| L MIC-06–12 | MIC-01–05 confirmed by you 2026-10-31. MIC-06–12 MANUAL-PENDING. | You. |
| M Command regression | The golden file holds 604 phrases. 7 tests outside it fail at `663e4fa`. No CI. | Reconcile; CI. |
| N Git workflow | Voice OS cannot commit, push or merge, by design. | A new, separately approved scope. |
| O Orb focus | Tests check that the orb never asks for focus. | Ui live steps 1–3 and its review's focus step. |
| P Memory pressure | 20-minute soak. | The earlyoom change (section 3, item 5). |

## 2. Known limitations

From each slice's finish report and review, one or two sentences each. Every phrase was planned at `663e4fa`, and the claims the code could settle were read there; the rest come from the reports.

### 2.1 Hearing, hands-free and did-you-mean (understand, web)

- Only two dead-end replies lead to a correction: "I did not catch that." and "I cannot open that." A misreading that is itself a command runs as heard: `click say` (for "click save") is a click on a control labelled "say", tier 1.
- With no site page in front, phrases of four words or more go to the planner first. So `play the turd video` is not offered as "play the third video" unless a model plans it.
- A word boundary heard in the wrong place together with a sound change is not corrected (`open m video blog` for "open nvidia blog"). These make up most of the remaining command misses in the voice evaluation.
- An inserted word is not corrected either. Since the web slice, `open m nvidia blog` is an open of an unknown name: it becomes a web search for "m nvidia blog", with no did-you-mean question.
- "approve" heard as `the view` stays a miss by design: approvals are never guessed.
- Some ordinary three-word sentences are asked about, because sound keys one edit apart count as alike. At `663e4fa`: `go to work` is asked as "go to rock", `open the tab` as "reopen the tab", `skip the video` as "stop the video". Nothing runs without a yes.
- An open of an unknown name that sounds like a known command is asked first, and "no" runs it as heard: `open fire fogs` is asked as "Did you mean open firefox?", and "no" searches the web for "fire fogs". This is deliberate: otherwise a new site whose name sounds like a known one could never be opened by voice.
- The web slice's own replies ("There is no app called X on this computer.", "No result names X …") and its never-list refusals are not dead ends, and only the web search for a name (`open_web_place`) is asked about first. A misheard installed-app name therefore gets no offer (`ptt._DEAD_ENDS`, `ptt._GUESSES`).
- A capability runs unasked after a correction only when it is on `fuzzy._UNASKED`. None of the eight slices' capabilities is on it, so a misheard `where am i` is always asked.
- The phrases fuzzy compares against are built once per process; a pack added while Voice OS runs needs a restart. Fuzzy also reads `scripts/voice_eval.py` at run time; without it, `open claude code` (not a grammar phrase) is missing from what it knows.
- Two recognizer readings that fuzzy does not cause: "see you later" heard as `search you later`, a search of the approved project (tier 0); "please send me the report by friday" heard as `click send me the repeat ai for i to`, a click on a send label that waits for "approve submit" (tier 3).
- The measured numbers (commands 97.0% before, 97.5% with a yes; 0 false corrections in 144 readings of 36 ordinary sentences) come from one run of two samples per synthetic Piper voice, which vary between runs. No microphone was used. The evaluation was not re-run after the review's two fixes, and no run on the merged code is recorded.
- Hands-free: in a conversation (30 seconds of quiet after a named command, renewed by each command), an open by name said verb first acts without the name. Nearby speech such as `open fire truck` would search the web and could open a page (tier 1). With words before the verb (`so I go to Paris tomorrow`, `now go to the office`) or after sounds the model hears for "AIOS", it does not count (web review).
- Hands-free: in the 8 seconds right after a reply, any words reach Voice OS, as before. So an everyday sentence said then can still act: `so I go to Paris tomorrow` plans as an open of "paris tomorrow". (Read from `handsfree.Gate.admit`; not tried live.)
- Nothing in this section was tried live (understand live steps 1–6; web review steps 1–3).

### 2.2 Keys, pointer and per-app actions (keys)

- VS Code's terminal panel: Voice OS cannot tell when it has the keyboard (VS Code runs without accessibility here). `undo` (Ctrl+Z, which suspends a program running there) and `save the file` (Ctrl+S, which pauses its output) still reach that program; both wait for "approve" (tier 2).
- In VS Code, `press` refuses Ctrl+C, Ctrl+D and Ctrl+Backslash (signals), Ctrl+O, Alt+A and Alt+Shift+A (they run the typed line in the panel's zsh), F5, Ctrl+F5, Ctrl+Shift+F5 and Ctrl+Shift+B (they run the project's code), and Enter with any modifier and Space, before any approval: they run or press whatever has the keyboard (a quick pick's command, a commit, a notebook cell, the terminal's line, a focused Commit button), which nothing here shows, so no approval could name it. Firefox still gets Ctrl+O, and Enter after "approve submit".
- `split the editor` splits down (Ctrl+K Ctrl+Backslash); it never sends Ctrl+Backslash alone.
- `middle click` is refused: it pastes the selection into whatever field or terminal is under the pointer.
- `press tab` (tier 1) inserts a tab in an editor. `press backspace` (tier 2) erases text. `press the delete key` and Alt with a letter (`press alt s`) wait for "approve submit" (tier 3): in a list Delete deletes the selected files or messages, and Alt with a letter presses a dialog's button by its underlined letter. A key above tier 1 is pressed once per approval. These are keys, not typed text.
- A pointer click's label comes from OCR. A misread send word ("Sond" for "Send") is clicked at tier 1. A button with no readable text needs `click anyway` (tier 3, approve submit: it may be an icon-only Send or Delete); one whose accessible name sends, pays or deletes is refused.
- In the file manager, a click needs a readable name under the pointer, and a launcher or script is never clicked. The guard reads the name from one OCR line, so a name wrapped across two lines in icon view can slip past it.
- `take a screenshot` opens xfce4-screenshooter's dialog at tier 1. The dialog offers "Host on Imgur", which publishes the picture; none of its words is in `clicks.CONSEQUENTIAL`, so clicking it is tier 1.
- `press the delete key` (any modifier) is refused at once, before any approval, in a file manager or a mail program named by its window class (Thunar, Nautilus, Caja, Nemo, PCManFM, Dolphin; Thunderbird, Evolution, Geary and a few others). Another program whose Delete deletes is not known by name: there Delete waits for "approve submit".
- `go to the last tab` still means a switch to a tab named "last" (an older parse). Firefox's last-tab key is not offered, and `go to tab nine` is refused.
- Desktop actions (`switch window`, `next workspace`, `show desktop`, `open the application menu`, `lock the screen`) need xfconf and a running xfwm4. If the shortcut list cannot be read, nothing is pressed. Whether the Whisker menu and show desktop change the active window is unverified; if they do not, the reply says unconfirmed.
- Only Xfce Terminal gets keys, and only its own view keys (zoom, tabs, scrolling, copy, full screen). Other terminal emulators get no keys and are not scrolled.
- Named VS Code actions use the Linux defaults read from VS Code 1.143.1 and refuse any key a `keybindings.json` changes; so does `press <keys>` in VS Code. Keys an extension binds (its package.json contributes) are not read, so `press <keys>` in VS Code may still run an extension's command.
- The comment above `clicks.KEY_LABELS` still says Enter is never pressed by voice. `press enter` now presses it once, after "approve submit" (tier 3), and never in VS Code.
- Nothing was tried live (keys live steps 1–9).

### 2.3 Where am I (context)

- The OCR part finders are calibrated on one VS Code window (1.143, 1920x1032, light theme) and one Firefox capture. Other themes, zoom levels, layouts and versions were not tried.
- The side bar's right edge is taken from the first empty column under its header. Under a view of short lines it can sit too far left, so other header-row words could be read as editor tabs.
- The panel is found only when it shows two tab names, or one in capitals. Which panel tab is active is not said.
- With the side bar closed and the active tab's name not read, a lone editor line that is exactly a view name ("Python") can pass as a side bar header.
- An inactive agent tab (no close button shown) past the middle of the tab row can still be described as the secondary side bar.
- A VS Code file whose own name contains " - " confuses the split of the title into file and workspace.
- The private-window title ending comes from Firefox's own strings; no private window was seen live.
- OCR dropped the dot of `.ruff_cache` (25 of 26 explorer names were right). Long names are cut by VS Code ("Laye…") and are said that way.
- Apps other than VS Code, Firefox, Files, Mousepad and the terminal are named by their window class word ("telegramdesktop").
- Tier-0 git reads ("what changed in the project", the project summary, `run command git status|diff|log|show|blame|...`) are refused, with the reason said, when the project's git config cannot be read in 10 s or sets a `core.worktree` other than the project folder. They ignore the repository's default log format (`format.pretty`) and signature programs, and do not report submodule changes.
- `run command git fetch` runs only when every setting in the project's own config (`.git/config`, `config.worktree`, and anything they include) is on a short list: what `git init`, `git clone`, `git remote add`, `git submodule add` and branch tracking write (`core.repositoryformatversion`, `filemode`, `bare`, `logallrefupdates`, `ignorecase`, `precomposeunicode`, `symlinks`, `worktree` inside the project; `extensions.objectformat`, `worktreeconfig`, `refstorage`; `remote.<name>.url`, `fetch`, `tagopt`, `prune`, `prunetags`, `mirror`; `branch.<name>.remote`, `merge`, `rebase`; `submodule.<name>.url`, `active`), plus `user.name`, `user.email`, `pull.rebase`, `pull.ff`, `fetch.prune`, `fetch.pruneTags` and `init.defaultBranch`. Any other key refuses the fetch and is named, harmless ones too (`include.path`, `pack.threads`, `core.autocrlf`, `lfs.*`, `http.*`). Settings in your own `~/.gitconfig` still apply. To fetch such a project, run `git fetch` yourself in a terminal, or move the setting to your own config. A remote whose address goes through a transport helper (`fd::`, `ext::`, any `<transport>::`) is refused before git starts, naming the transport. Every fetch runs with no hooks, no fsmonitor, no alternate refs command, no fd or ext transport, no cookie saved, no submodule fetch and no automatic maintenance.
- The git branch is said only for main, master, develop, dev or trunk, or when the workspace is an approved project whose HEAD names it.
- Terminal windows and dialogs are never read by OCR; a terminal gives its title only. VS Code's panel contents and side bar views other than Explorer are never said.
- Headings are said only for ordinary, research and arXiv pages. GitHub, YouTube and DuckDuckGo pages are described from the title.
- If VS Code's title changes while it is read, the reply is still said but recorded as unverified.
- The window title and names read are kept in memory (`ctx.notes["context.place"]`). Nothing saves notes today; any later saving of notes must skip the `context.*` keys.
- Nothing was tried live (context live steps 1–11).

### 2.4 Websites and installed apps (web)

- The page-title words of the 166 catalog sites are not checked live. Several are common brand words (Google, Medium, Notion, Slack, PyTorch, npm, CNN and others) that can appear in another page's title. Opening a site reuses a Firefox window whose title shows the word, so `open pytorch` can focus a Stack Overflow tab titled "… PyTorch …" and report success.
- Signed-in or redirected pages may not show the brand (Notion workspaces, OneDrive, Outlook and Teams sign-in, platform.openai.com, aistudio.google.com). They report "did not open" until their title word is fixed.
- Site searches are checked by the query in the title only for Google, Google Scholar, Amazon and DuckDuckGo. Others are checked by the brand, which shows that the site is in front, not that its results page is.
- The ad mark on DuckDuckGo results is assumed to be read on the address line; it was not seen live. An address line that OCR misreads drops that result.
- The web search for a name clicks a result title at tier 1, after its own check that Firefox is in front. It does not go through `clicks.tier_for_label`.
- There is no website blocklist: the search opens whatever site is named. Only programs on the never list are refused before the search.
- The window class of apps started by `gtk-launch` is not checked live (GIMP 3.2, the Thunderbird and Kdenlive snaps, flatpaks). A wrong class gives a false "did not open", never a false success.
- An open of an unknown name never splits a sentence: `open lichess and scroll down` is refused as one phrase. Say the two commands separately.
- `open code` finds the launcher named Code in your home folder (`stage-code.desktop`), which is refused as a home-folder program. Say `open vs code`.
- `search reddit` alone searches the approved project in view; it does not open Reddit (the web finish report's line saying it does is out of date). `search pandas for dataframes` searches the pandas site; if you later approve a project with a catalog site's name, that phrase would still search the site.
- A catalog site needs a verb: `slack` alone stays a word, and `open slack` opens it.
- The grammar gained `open calculator` and `open the calculator`. Their pull on similar speech is not measured.
- The older engine (`./voice-os listen`) has no screen reader, so its web search for a name refuses. Installed apps still open there.
- The app catalog's start memory and start time (30 s) are estimates, not measured on this laptop.
- Nothing was tried live (web finish live steps 1–9, review steps 1–7).

### 2.5 The orb and numbers (ui)

- Numbers come from OCR of the window in use. Buttons with no readable text get no number, and the accessibility tree is not merged in.
- Open menus and lists are not numbered. You are asked to close them, or to say "click" and the words on them.
- `click twelve` is not in the small command grammar; it depends on the large model's free pass. The small grammar could hear a near phrase such as "click help" instead.
- After a page change or a scroll in the same window, the old numbers stay drawn until the next command or `hide numbers`. A click by number is then refused, because the title or the label's place changed.
- If the numbered window moves while a Voice OS window is in front, its numbers can be drawn in the wrong place. Clicks are still refused by the size and place check.
- While Voice OS is idle, the orb takes your own mouse clicks on the strip of the window it covers (bottom centre). It also shows over full-screen windows.
- Only OK, Okay and Yes take their window's risky words, and only single words (send, delete, …). "Don't Save", "No" and "Continue" keep their own tier ("Don't Save" is tier 1), and an OK in a window whose risky words are "save file" or "add to firefox" stays tier 1.
- `click number two` means number two only while numbers show on the window in use; otherwise it is still the second search result.
- Holding Space to talk needs the details window shown and focused. In orb mode, a left click on the orb turns listening on or off.
- The first-run question "Start Voice OS when you log in?" is in the details window, which is hidden by default.
- If the GTK thread does not answer within 2 s, the numbers are spoken as if there were no overlay, and they may still be drawn later. While it does not answer, `click number two` refuses ("I could not check that, so I did nothing.") instead of picking a search result.
- A window scale factor above 1 is not handled (it is 1 on this laptop).
- Nothing was tried live (ui live steps 1–12, plus two from its review).

### 2.6 Computer questions (cli)

- `list the files in src` names a project called src, which is refused unless approved; it does not list the `src` folder.
- Searches by name and by text skip hidden folders (`.git`, `.venv`), `node_modules` and `__pycache__`.
- `list the processes` shows each process's CPU share averaged since it started (`ps`), not its current use.
- `which ports are open` (`ss -tuln`) counts UDP client sockets as open.
- Computer questions run in the approved project in view, so `which python am i using` can answer with that project's `.venv` Python.
- Searches for the words token, secret or password are refused: `grep for cancel token` is refused, while the older `find cancel token` still searches the project.
- Answers are short and lists stop at 10. The full output goes to `state/commands/` (mode 600); secret-looking lines are withheld, and a text search says file and line, not the text.
- Nothing was tried live (cli live steps 1–8).

### 2.7 Process control, model routes, results lists, saved summaries (backlog F1–F5)

- Nothing in F1–F5 was tried live; the slice's limits forbade signals, pings and keys on the real desktop. `xping.py` was checked against `Xlib.h` and run only without a display.
- Without a display, or for a window that does not list `_NET_WM_PING`, the status comes from `/proc` only. That cannot tell a frozen idle window from a healthy idle one, and the answer says so.
- A process in uninterruptible disk wait cannot be killed until its I/O ends; the force-quit reply says so.
- A force quit takes two more phrases (`force quit mousepad`, then "approve submit": SIGKILL is tier 3 since 2026-11-11) after the first quit's report, and is allowed only within 2 minutes of that quit in the same session.
- `quit files` ends the file manager's one process: every file manager window closes, and a copy or move in progress stops. The approve question says so.
- Only five apps: Mousepad, Firefox, VS Code, Files and the task manager. `kill process 1234` and `quit the terminal` are refused; `kill firefox` answers with `quit firefox`.
- Before a quit, restart or force quit is approved, the terminals the app holds and the agent sessions below it are counted aloud ("Ending Visual Studio Code also ends its 2 terminals and what runs in them, and a Claude Code session."). A terminal is the controlling terminal of a process below the app; a program the app started without one (Thunar starting Firefox) keeps running and is not counted. Agent sessions (Claude Code, Codex, Aider, Gemini, OpenCode, by their program name) count with or without a terminal. Each program in a terminal is not named, so a build or an agent at work does not void the approval; a terminal or session that starts or ends while the approve waits does. Unsaved editor state inside the app cannot be seen and is only said as "unsaved work". An agent whose program has another name is not recognised as a session.
- The quit approval can still be voided by short-lived processes in two narrow cases: a program below the app that briefly runs under an agent's name (an extension polling `claude --version` every few seconds counts as a Claude Code session while it runs), and a short-lived program that opens its own terminal (`script`, pexpect, `ssh -t`), which counts as one more terminal. Then "approve" may answer "That approval is no longer valid"; say the quit again. It fails closed: nothing is signalled. Not seen live (review round 2, 2026-11-11).
- `scripts/plan_eval.py` was never run against a provider. Its dry run does not simulate failing steps, so replans come only from decide steps and the final check, judged against an unknown screen. It leaves out the local model. Free tiers limit requests per minute and per day (`--pause`, `--goals`). Paid providers need `--paid` and your approval.
- After `summarize this page` reads the address, the keyboard focus stays in Firefox's address bar. A page that takes Ctrl+L for itself gives no address; the reply says so, and the saved file says "(web address not read)".
- A model route that names only providers missing from the `providers` line is ignored, and the whole providers order applies.

### 2.8 Plans, restarts, the final reply, download clicks, state files (reliability)

- After a crash, only a step that only reads (tier 0) runs again by itself. Every other step that may have happened is asked about first, even when the registry calls it idempotent.
- The command-line actor (`./voice-os run`, `scripts/live_session.py`) keeps tasks in memory. After a crash there, every step of the cut-off round counts as "may have happened", and you are asked.
- The window and the command line share `state/autopilot.json`. A plan started from the command line replaces a plan the window kept, and after a restart the window asks first about each step of it.
- A failed plan is no longer continued by `continue the plan` (a deliberate change). `resume the task` offers the failed round from the task store, unless a later round of the same plan ran after it.
- If a new plan waits for plan approval (autonomy "plan") and you reject it, the older kept plan is already gone.
- The registry marks closing a window idempotent although it is tier 2. The restart rule asks for every step above tier 0 anyway.
- The autopilot counts a "skipped" orchestrator step as done (older code). Outside dry runs only refusals produce "skipped", and they end the plan first.
- Stop gives no account of the plan, by design ("Stopped.", "Stopped. Autopilot ended.").
- `click save` and `click downloads` stay tier 1. A label holding download or save file that was only partly said is refused until the whole label is said.
- State files: see MEM-001 in 1.2.
- Nothing was tried live (reliability finish live steps 1–6, review steps 1–7).

### 2.9 Older limits that still stand

- Large modules: `sites.py` 2257 lines, `ptt.py` 1642, `context.py` 1550, `keyactions.py` 1529, `controls.py` 1330, `panel.py` 1285. Split them only with full test cover, one concern per commit.
- Reading results pages by OCR depends on their layout. DuckDuckGo's order changes between searches, and long titles are cut with "…".
- Planning quality varies by model. Code checks catch the bad plans seen live, but a weak model costs replans.
- Snap Firefox refuses MPRIS calls from processes labelled `vscode` by AppArmor. When Voice OS runs inside VS Code, media commands report that the player is blocked, so Test A must run from the menu.
- About 1.5–2 GB of memory is free. No local language model fits next to Firefox and VS Code, so the local model is a last resort.
- `summarize_page` and `list_results` read only what is visible. There is no page DOM access unless the bridge add-on is installed (handoff F6, your decision).
- A password field is not detected by its type during dictation (docs/architecture/security.md).
- No window picture is kept on disk (2026-11-11): every OCR read deletes its screenshot as soon as it is read. OCR-read words can still reach `state/audit.jsonl`, scrubbed of secrets: a capability not marked private logs what it said, and `play the second result` says the result's title ("Opened …", "… did not open."), and picking a repository on GitHub its name. Page reads, summaries and screen descriptions are private and log only lengths. Pictures from before this change (`state/debug/*.png`) stay until you delete them.
- By default, page text, scrubbed command output and project files may be sent to the cloud model (`cloud_page_text`, `cloud_command_output` and `cloud_files` are `yes` in `config/agent.txt`); screen text is not.

### 2.10 The integration

- 7 tests fail at `663e4fa`, all phrase meanings set differently by two slices. One of them (in `tests/test_fuzzy.py`) lets the app catalog read this laptop's real desktop entries during the test, because its actor has no `application_dirs`. Nothing starts: the spawn is fake.
- Being settled now on the integration branch, and not described here (a final docs check will record them): which "open …" and "go to …" phrases the keys pack takes before the web search for a name sees them; the meaning of one details-window phrase; one ordinary sentence the did-you-mean matcher now offers; how `where am i` names a site when a page title holds a common brand word; and how approvals of key presses, clicks by number and app stops inside a task are marked in the task store.
- `docs/CAPABILITIES.md` is out of date at `663e4fa` (`scripts/capability_catalog.py --check`). It is regenerated by that script, never by hand.
- Two lines of the web finish report are out of date; do not copy them: `search reddit` alone does not open Reddit, and hands-free does not admit every open (2.1, 2.4).
- Coupling to keep: the web search for a name writes `ctx.notes` keys `last_search`, `pick` and `web_pick`, the same keys `open the second result` reads. `tests/test_webplace.py` covers it.

## 3. What needs your approval or action

1. **Land the integration on `main`, then push.** `integrate/voice-to-action` (`663e4fa`, plus the reconciling commits being made now) is not merged into `main`. `main` (`1ed2498`) is 4 commits ahead of `origin/main` (`27a6346`), and nothing is pushed. Both steps wait for you. `main`'s working tree holds another agent's uncommitted edits to `docs/DECISIONS.md`, `docs/STATUS.md` and `docs/TESTLOG.md` (item 8), the same files the integration's docs change, plus untracked `.claude/`, `.vscode/`, `docs/AIOS_DETAILED_REQUIREMENTS.md` and `docs/system-design/`. Decide about those edits first. `.vscode/settings.json` is never committed.
2. **The live checks.** All MANUAL-PENDING; only you can mark them.
   - Your live test of `663e4fa` (started 2026-11-02 20:04): results not in.
   - From before this integration: the human steps 1–40 in [MANUAL-ACCEPTANCE.md](MANUAL-ACCEPTANCE.md), MIC-06–12 (`.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`), Test A from the menu (handoff A1) and Test E five times (handoff A3).
   - The new work, by slice. The exact steps are in the slice reports (see [Sources](#sources)) until they are copied into MANUAL-ACCEPTANCE.md:

   | Slice | Steps | What they cover |
   |---|---|---|
   | cli | 8 | The questions, that `what is running` and `show the files` keep their meaning, the audit records. |
   | context | 11 | `where am i` in VS Code, Firefox, a private window and a terminal; the explorer, status bar and tabs; audit records; the orb's context line. |
   | understand | 6 | A misheard phrase in a dry run and for real; yes, no and expiry; hands-free; no offer while dictating or on a search page. |
   | ui | 12 + 2 | The orb (start, follow, mouse, text, CPU); the details window; numbers; tier 3 by number; expiry; the red microphone dot on the approval lamp; typing stays in the window in use after a click on the orb. |
   | keys | 9 | VS Code, Firefox, the file manager, Xfce Terminal, the desktop, the pointer, `what can i do here`, `press enter`, the window under the pointer. |
   | backlog | 8 | Stop and restart Mousepad, force quit, Firefox's ping, refusals, plan_eval (only with your approval), F4 addresses, F3 lists, F2 routes. |
   | web | 9 + 7 | The 166 site titles (`scripts/check_sites.py`), installed apps and window classes, the web search for a name, no match, site searches, refusals, voice, ads, hands-free sentences. |
   | reliability | 6 + 7 | Download and Add to Firefox labels, Save File, a crash mid-plan and during an approved step, an ended plan, the final reply, state modes. |

3. **Delete merged branches and old worktrees (handoff H1).** The commands are in [SYSTEM_DESIGN_HANDOFF.md](SYSTEM_DESIGN_HANDOFF.md) §11 H1; copy the review diff out of `state/worktrees/codex-click-safety` first. On 2026-11-02 every branch H1 names is still there and merged into `main`, as are the two worktrees under `state/worktrees/`. After landing, the slice branches (`pack/cli`, `pack/context`, `pack/understand`, `pack/ui`, `pack/keys`, `feat/backlog-f1-f5`, `pack/web`, `fix/reliability-p0`), the integration branches (`integrate/voice-to-action`, `integ/*`), the `worktree-*` branches and their worktrees under `.claude/worktrees/` can go the same way. Keep `.claude/worktrees/live-test` until your live test is done.
4. **Rotate the API keys (handoff H2)** that were pasted in chat (OpenRouter, Groq, Gemini, Developers Digest), then put the new ones in `~/.config/voice-os/.env` (Ahmad's key file, mode 600).
5. **The earlyoom avoid list** ([SECURITY_REVIEW.md](SECURITY_REVIEW.md) §4). It adds the session bus, xfconfd, xfsettingsd, PipeWire and WirePlumber to earlyoom's avoid list, so memory pressure ends a browser tab before it ends your session. It needs sudo, so only you can run it; the commands and the undo are in §4.
6. **A one-time chmod of `state/` (MEM-001).** Files and folders Voice OS creates are now 600 and 700, but existing ones keep their modes. Checked read-only on 2026-11-02: `state/` and `state/logs/` are 775; `state/audit.jsonl`, `state/form-drafts.jsonl` and `state/logs/memory.log` are 664. Either run, once:

   ```bash
   chmod 700 /home/ahmad/Desktop/OS/state
   # optional: also make existing files private
   find /home/ahmad/Desktop/OS/state -path '*/worktrees' -prune -o -type f -perm /077 -exec chmod go-rwx {} +
   ```

   or approve a code change that tightens Voice OS's own existing state files when they are next written.
7. **`feat/copilot-handoff-completion`** (`1f68652`, pushed to `origin`, not merged). Another agent's docs-only commit, "docs: record AIOS handoff verification". Its report says the repository already contains the backlog (process control, model routing, results, saved summaries); on that branch none of F1–F5 exists (no `procctl.py`, `resultlist.py` or `scripts/plan_eval.py`). F1–F5 were built on `feat/backlog-f1-f5` and are in the integration branch. Merging it would bring those false claims into `main`; you decide whether to delete it (locally and on `origin`) or keep it as a record.
8. **The other agent's "BLOCKED" doc edits in `main`'s working tree** (uncommitted, in `docs/DECISIONS.md`, `docs/STATUS.md`, `docs/TESTLOG.md`). They say pytest is BLOCKED by a missing `anthropic` module (`PYTHONPATH=. pytest -q`: 12 errors). That run used the system Python, which has no `anthropic` module. The project's `.venv` has `anthropic` 1.15.0, and the baseline run with it passed (756 passed, 228 subtests, `1ed2498`). The TESTLOG part is also inserted at the top and in the middle of an append-only log. You decide whether to keep or discard them before landing; if you discard them, save a copy first, for example `git -C /home/ahmad/Desktop/OS diff > ~/other-agent-doc-edits.diff`.

## 4. Next milestones

```mermaid
flowchart TD
  I["integrate/voice-to-action at 663e4fa<br/>7 cross-slice test failures"] --> R["Reconcile the phrase meanings<br/>and the approval marks"]
  R --> A{"You approve landing<br/>and pushing"}
  A --> M["main holds the eight slices"]
  T["Your live test of 663e4fa<br/>and the MANUAL-PENDING steps"] --> P2
  M --> P2["Phase 2 exit: microphone acceptance<br/>and daily desktop flows"]
  P2 --> P3["Phase 3 exit: tests A–H live"]
  P3 --> P45["Phases 4 and 5"]
  G["M6, Phase 6, phases 16–25"] -.->|each only after your approval| P45
```

- **Phase 0, baseline.** Recorded at `1ed2498` (756 passed, 228 subtests; mypy and Ruff clean). The commands and outputs go into `docs/TESTLOG.md` with the landing.
- **Phase 1, integrate the workstreams.** This integration. Its exit is a full regression that passes, no lost command meanings and no unapproved side effects. At `663e4fa` 7 tests fail, so it is not met yet; then landing waits for you (section 3, item 1).
- **Phase 2, reliable voice-to-action (P1).** Exit: microphone acceptance and daily desktop flows pass. Still needs: the live checks of the new work and MIC-06–12 (section 3, item 2); the policy gate for dictation, forms and the other text paths (FLOW-003, SEC-001); asking before a risky command heard with low confidence (VOI-006); `what are you doing` that names the task, and a bare `why` (FLOW-007); approve, reject, stop and pause reachable without the hidden details window (UI-004); interrupting a spoken reply (VOI-003).
- **Phase 3, planning and browser automation (P1).** Exit: tests A–H pass live, with their limits written down. Still needs: A from the menu, B, D with addresses, F, G and H live (1.3); the 166 site titles checked with `scripts/check_sites.py`; plan deadlines and failure behaviour (FLOW-002); one state vocabulary (PLN-005); a goal deadline and budget (PLN-009); summaries checked against the page (WEB-005), with date and evidence (WEB-006) and source quality (WEB-012); Test E repeated.
- **Phase 4, development-agent orchestration (P2).** Exit: a bounded repository task done end to end without a silent merge or a destructive action. Still needs: lint and type checks on the allowlist with stored evidence (DEV-009); one adapter for coding agents (DEV-010); a worktree per agent task, conflict detection and merge gates (DEV-011, PLN-011); ahead and behind in `what changed in the project` (DEV-012); an execution report (PLN-012). Voice OS cannot commit, push or merge today (DEV-007, DEV-008, by design); any Git write would be a new scope for you to approve. SPEC milestone M6 (approved files and project intelligence) overlaps this phase.
- **Phase 5, context and long-running work (P2).** Exit: representative workflows recover after an app or model restart and explain what they are unsure of. Still needs: the source and confidence of what was read (CTX-006, CTX-010); context calibrated beyond one VS Code window and one Firefox capture; browser-crash fault injection (NFR-004); trace ids (NFR-005); credit caps and CI (LLM-004, NFR-012); a plan_eval run, with your approval before any paid provider (LLM-007); export and audit-log rotation (MEM-006); detecting a lost microphone (VOI-009).
- **Phase 6, engineering-program integration (P3).** Not started, and it needs its own approval. `docs/ROBOT_PROGRAM_DESIGN.md` is a design only. The robotics extension (requirements section 19) is optional and separately gated.
- **M6 waits for you.** CLAUDE.md: milestone M5 is built and stopped at its gate; do not start M6 until you approve.
- **Deferred phases 16–25.** The AIOS build specification and phases 16–25 live in `/home/ahmad/Desktop/OS-req-Claudi/inbox/`. They must not start from this tree unless you say so.

## How this was checked

- Every spoken phrase in backticks was planned at `663e4fa` in the `integ/docs` worktree with the fixed planner. Nothing was run, nothing on the desktop was touched, and no model or network was used:

  ```bash
  # from the root of the repository or of a worktree
  PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -c "
  import sys
  from voice_os.parse import strip_aios
  from voice_os.ptt import _words
  from voice_os.runtime import plan
  task = plan(strip_aios(_words(sys.argv[1])), library=None)
  print(task if task is None or isinstance(task, str) else [(s.capability, s.arguments) for s in task.steps])
  " "where am i"
  ```

  Phrases that the actor answers before the planner (`continue the plan`, `resume the task`, `what are you doing`, `why do you need approval`) were checked in `ptt.py`'s phrase sets instead. Did-you-mean offers were checked with `fuzzy.suggest`, hands-free admission with `handsfree.addressed` and `handsfree._sounds_then_a_name`, and click tiers with `clicks.tier_for_label`, all pure functions.
- Code facts were read at `663e4fa`: `policy.gate` call sites, `TaskPlan` and `StoredTask` fields, `registry.Capability`, `ptt._DEAD_ENDS` and `_GUESSES`, `fuzzy._UNASKED`, `hints._binding`, `orb.Front`, `commands.py` log writes, `config/agent.txt`. `scripts/capability_catalog.py --check` was run (it writes nothing).
- Git facts are from read-only commands on 2026-11-02 (`git branch -a`, `git worktree list`, `git rev-list --count origin/main..main`, `git -C /home/ahmad/Desktop/OS status` and `diff`). The `anthropic` module was checked by importing it with `.venv/bin/python` and `/usr/bin/python3`.

## Sources

- The code and tests at `663e4fa` (above).
- The slice reports, session files outside the repository: `/tmp/claude-1000/-home-ahmad-Desktop-OS/bfc05b2d-b82e-4d2c-acf5-d86b84ed8541/scratchpad/streams.md` (every finish report and the first reviews), `reviews2.md` (the finished web and reliability reviews), `integration-notes.md` (merge order, known cross-slice problems, the 7 failures), `slice-notes.md` (cli), `traceability-main.md` (the requirement audit of `1ed2498`) and `baseline-1ed2498.txt` (the baseline run), all in that scratchpad folder. The integrator copies the evidence into `docs/TESTLOG.md` and `docs/DECISIONS.md`.
- [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) sections 17, 18 and 22; [SYSTEM_DESIGN_HANDOFF.md](SYSTEM_DESIGN_HANDOFF.md) §10 and §11; [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §4 and §5; [ACCEPTANCE_REPORT.md](ACCEPTANCE_REPORT.md); [MANUAL-ACCEPTANCE.md](MANUAL-ACCEPTANCE.md); [STATUS.md](STATUS.md); [TESTLOG.md](TESTLOG.md); `CLAUDE.md`.
