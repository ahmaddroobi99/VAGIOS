# Acceptance report

This report keeps three kinds of evidence apart. Only the first counts as acceptance:

1. **Human acceptance:** you spoke into the microphone and confirmed the result.
2. **Live, typed:** a phrase typed with `voice-os run` or `scripts/live_session.py` acted on the real desktop. No
   microphone was involved.
3. **Automated:** synthetic Piper voices decoded by Vosk, and a fake desktop, with nothing touched.

A read-only probe of the real desktop (a window title, `xprop`, the applications menu, a command line that only
reads) is none of these. It shows that a reading works, not that an action does.

## Integration branch `integrate/voice-to-action` (2026-11-02)

### Where it stands

- **Branch.** `integrate/voice-to-action` at 663e4fa, on this laptop only. It merges eight slices onto `main`
  1ed2498: computer questions (cli), where am I (context), did you mean (understand), the orb and numbers (ui), keys
  and the pointer (keys), backlog F1–F5, any site or app by name (web), and crash-safe plans (reliability). Nothing
  is pushed and nothing is merged into `main`; `main` is 4 local commits ahead of `origin/main`. Landing and pushing
  wait for your approval.
- **Automated checks** (the integrator's runs; their commands and outputs go into docs/TESTLOG.md):
  - baseline, `main` 1ed2498, 2026-11-02 19:36: pytest 756 passed, 228 subtests; mypy clean (85 files); Ruff clean;
  - 663e4fa: pytest 1216 passed, **7 failed**, 3282 subtests; mypy clean (98 files); Ruff clean. The 7 failures are
    phrases whose meaning two slices disagree on. They are being reconciled now; the final counts come with that.
- **Live.** A test build of 663e4fa was started for you on 2026-11-02 at 20:04. Its results are not in. No live,
  microphone, browser or human check of the new work has a result yet: all of it is **MANUAL-PENDING**, as steps
  41–121 of docs/MANUAL-ACCEPTANCE.md.
- **Read-only probes.** The slices read this laptop's desktop without acting on it (listed per area below). Those
  readings are not acceptance.

### 1. Microphone

**Before this branch**

- Human: MIC-01–05 PASS, confirmed by you on 2026-10-31 (TESTLOG “2026-10-31 13:14 PDT — Human microphone
  checkpoint”; `state/acceptance/results-20261031-100311.jsonl`, saved at 12:31, and
  `state/acceptance/confirmation-20261031-codex.jsonl`). MIC-01 was the long help; the short overview is newer and
  unconfirmed.
- The guide saved its steps 21 (dictation in a Firefox text box) and 22 (VS Code with the spoken question) as PASS,
  note “y”, nothing logged, on 2026-10-30 at 14:53 (`state/acceptance/results-20261030-145310.jsonl`). TESTLOG
  2026-10-31 09:00 notes that these rows do not establish the current-build gate.
- Spoken holds on the laptop microphone, 2026-10-28 (TESTLOG “Spoken holds with the command grammar”): “open vs
  code” was heard and acted on.
- Automated: `scripts/acceptance_auto.py 3` on 2026-11-01 at 10:19 (`state/acceptance/auto-20261101-101921.json`):
  W1 6/6, W2 5/6, W3 command 5/6, W4 6/6, W5 6/6. `scripts/voice_eval.py 3` after a6e4f03: commands 433/444 (§3 of
  the 2026-11-01 report below).
- Hands-free was started live but not spoken to: the lamp and its labels were read by accessibility (TESTLOG
  2026-10-30 “Hands-free listening and screen awareness”, 2026-10-31 08:54 and 10:04). Conversation mode
  (2026-11-01 15:40): a screenshot of the window only.

**New on this branch**

- **Did you mean** (understand). A misheard short command that names nothing gets the nearest known command. A sure
  and harmless one runs and says so: “I heard 'scroll town' as 'scroll down'. Scrolled down.” Anything else is
  asked: “Did you mean close this tab? Say yes or no.” The question lasts 20 seconds. Approvals, stop words,
  installs, sends and tier 3 or 4 commands are never offered.
- Voice evaluation of that matcher on the understand branch (c824948), 2026-11-02, 2 samples per voice: commands
  353/364 before correction and 353/364 counting only what runs unasked, 355/364 with a yes; 0 wrong suggestions;
  0 false corrections in 144 readings of 36 ordinary sentences. Synthetic voices, not your microphone. The phrase
  list is larger than on 2026-11-01, so these numbers do not compare with 433/444. Not re-run on 663e4fa.
- **Hands-free** (web review). More names are commands now, so the gate is stricter. In the 30-second
  conversation, an open by name counts only when it starts with its verb, and never after sounds the model hears for
  “AIOS”: “and I open the calculator” and “so I go to Paris tomorrow” are talk (877f74d, 187be35, 7e34c48).
- **The orb** (ui). It shows a red dot whenever the microphone is on, whatever the lamp colour (ui review,
  7c4bf20). Words that are not for Voice OS show only in the details window.
- **The free pass.** “open lichess”, “click twelve” and most computer questions are not in the small grammar. They
  depend on the free pass with the large model.

**MANUAL-PENDING now:** MIC-06–12 on this build (step 41) and steps 42–50, among them the voice evaluation of the
integrated code (step 50).

### 2. Desktop

**Before this branch**

- Throwaway windows with real OCR and xdotool (TESTLOG 2026-10-31 00:10 and 07:20–07:45): clicks 7/7, menu 3/3,
  windows 6/6, copy 5/5, empty clipboard 3/3, mousepad 3/3, focus 3/3. The re-run at 10:23 on the integrated click
  code: menu 4/4, clicks 9/9.
- Typed live: Test C PASS on 2026-11-01 at 15:05 (`state/acceptance/live-test-c-20261101-150526.json`); Test D
  PASS after a fix at 15:06 (`live-test-d-20261101-150629.json`); research-1 at 20:34
  (`live-research-1-20261101-203452.json`): “what is on my desktop” and “open the lab projects folder on my
  desktop”, both verified.
- Human: MIC-02 (open an app) and MIC-04 (scroll the page in use), confirmed by you on 2026-10-31.

**New on this branch**

- **Keys** (keys): `press <keys>` with tiers. Enter and Space wait for approve submit; Delete, Ctrl+W, Alt+F4,
  Ctrl+S and similar wait for approve; letters, digits, paste keys and Ctrl+Alt with F-keys are never pressed. Named
  actions for VS Code, Firefox, Thunar, Xfce Terminal (view keys only), Mousepad and the XFCE desktop (shortcuts
  read from xfconf). Pointer moves, clicks and the wheel. “what can I do here”. The never list is checked again on
  the keys about to be pressed, and a key goes only while its window stays in front.
- **The orb and numbers** (ui): the orb under the window in use replaces the big window, which becomes the details
  window. `show numbers` and `click <number>`, with the tier taken from the label: a send or delete waits for approve
  submit. No numbers under an open menu or on a robot check.
- **Where am I** (context): `where am i`, `read the explorer`, `read the status bar` and `read the tabs` for VS
  Code, Firefox, Files, Mousepad and terminals (title only), all tier 0. The audit log keeps only the reply's
  length. The orb's context line.
- **Programs** (backlog F1): `is <app> responding` (the window manager's ping plus /proc, tier 0); quit, restart and
  force quit an allowlisted app (tier 2, with approve; force quit only after a quit left the app running).
- **Computer questions** (cli): about 140 phrasings, each one allowlisted read-only command line, tier 0.
- Apps by name are under Browser (the web slice).

**Read-only probes by the slices** (not acceptance): the window in front and its title, read in 0.05 s (context);
the window under the pointer over Firefox, and the xfconf shortcut list (keys); `_NET_WM_PING` listed by the
Firefox, VS Code and Thunar windows, and Firefox's 23 processes (backlog); the work area and the window frames that
place the badges (ui); each computer question's command line, run read-only (cli).

**Limits to know:** VS Code's terminal panel cannot be seen, so `undo` (Ctrl+Z) and `save the file` (Ctrl+S) still
reach a program running there. Click labels come from OCR, so an icon-only button needs `click anyway`. After a
page change in the same window the old badges stay drawn until the next command, while clicks by number are
refused. The orb blocks your own clicks on the strip it covers and shows over full-screen windows. The context
readers are calibrated on one VS Code window (1.143, 1920×1032, light theme).

**MANUAL-PENDING now:** steps 51–70 (keys, pointer, numbers, the orb), 71–81 (context), 96–99 (programs) and
100–105 (computer questions).

### 3. Browser

**Before this branch**

- Typed live by mistake, 2026-11-01 at 16:02 and 16:05 UTC: “open firefox and go to github”, then GitHub, the
  ClassroomOS repository, its README and a summary, every step verified (§4 of the 2026-11-01 report below).
- A throwaway Firefox profile (TESTLOG 2026-10-31 00:10): browse 7/7, github 6/6, firefox 10/10, form 10/10.
- Test A FAIL (verification) on 2026-11-01 at 15:08 (`state/acceptance/live-test-a-20261101-150817.json`). The pick
  was verified later that day (TESTLOG 2026-11-01 16:00–16:35: “play the third video”, 8.9 s). The playback check
  is refused by AppArmor when Voice OS runs inside VS Code.
- Test E PASS on 2026-11-01 at 19:21 (`live-test-e13-20261101-192108.json`): 9 steps verified, three pages
  summarized, one file, 38.7 s.
- Sites, 2026-11-01 20:32–20:34 (`live-sites-1-…`, `live-sites-2-…`, `live-sites-3-…`): 22 sites opened and 20
  verified by their titles; one token was fixed and verified in sites-2, one site removed. research-1: “search deep
  mind for robot learning”, “open the first result”, “summarize this page”, all verified.
- Your own session, 2026-11-01 13:48–13:55: YouTube opened and three searches, all verified (TESTLOG 2026-11-01
  14:10).
- Human: MIC-03 (open a site), confirmed by you on 2026-10-31.

**New on this branch**

- **Any site or app by name** (web): 166 popular sites (`open`, `go to` or `navigate to` and the name; the verb is
  needed) and `search <site> for <words>` (up to 10 plain words). Any other `open <name>` of 1 to 4 plain words
  opens an installed app first (its desktop entry, a never list, `gtk-launch`, checked by its window class). Else it
  searches DuckDuckGo in Firefox, reads the results from the page, clicks the one whose address names the place
  (ads skipped) and checks the page title. When no result names it, it says three titles and opens nothing. Robot
  checks are never answered.
- **Results and summaries** (backlog F3, F4): `read the first five results`; a saved summary names each page's web
  address.
- **Downloads** (reliability, WEB-011): download, download now, save file, install and Add to Firefox wait for
  approve submit.
- **Numbers on any page** (ui). Robot-check puzzles are never numbered.

**Not seen live yet:** the title words of the 166 sites (the web slice had no browser), DuckDuckGo's ad mark, and the
window classes of apps started by `gtk-launch`. A read-only look at the applications menu found 106 entries, 29 of
them startable (web reports).

**Limits to know:** a site whose title word is common can be found in another tab: `open pytorch` could bring
forward a Stack Overflow tab whose title holds “PyTorch” and report success. Pages behind a sign-in may not show the
brand. The web fallback opens whatever site is named; there is no site blocklist. An unknown open never splits a
sentence: “open lichess and scroll down” is one phrase, so say the two separately.

**MANUAL-PENDING now:** steps 82–95. The title check of the 166 sites comes first (step 82) and needs your
go-ahead, because it opens Firefox tabs.

### 4. Coding agents

**Before this branch**

- Test B PASS on 2026-11-01 at 15:07 (`state/acceptance/live-test-b-20261101-150752.json`): “open voice os in vs
  code”, “run the tests” after approve (718 passed, 68 s), and the results explained.
- agent-codex, 2026-11-01 at 20:35 (`live-agent-codex-20261101-203530.json`): “open codex” opened the Codex panel,
  verified; the cursor question was answered no, so nothing was typed.
- A separate VS Code with a throwaway profile, 2026-10-31 at 07:32 (TESTLOG 2026-10-31 07:20–07:45): code 5/6
  (dictation, read-back, undo; the failed step was the harness).
- The guide's step 22 row (VS Code with the spoken question), 2026-10-30 at 14:53, as in §1.
- Your session, 2026-11-01 at 14:01: “open VS Code” verified (TESTLOG 2026-11-01 14:10).
- Still MANUAL-PENDING from 2026-11-01: dictation into Claude Code, Codex or Copilot Chat, and Claude Code's address
  handler (TESTLOG 2026-11-01 20:10; docs/MORNING.md §6). `agents.py` and `dictation.py` are unchanged on this
  branch.

**New on this branch**

- **VS Code read aloud** (context): the workspace, the file, the open parts, the branch, the status bar and the
  tabs, agent tabs included. Claude Code in an editor tab is not taken for the side bar on the right (context
  review, e9db210).
- **VS Code keys** (keys): actions by name (explorer, panels, editors; `go to line` opens the box only). `press`
  never sends Ctrl+C, Ctrl+D, Ctrl+Backslash, Ctrl+O, Alt+A, F5 or Ctrl+Shift+B to VS Code, whose terminal panel may
  run Claude Code. `split the editor` splits down with a Ctrl+K chord.
- **VS Code as a program** (backlog F1): `is vs code responding`. Quitting VS Code is refused when Voice OS runs
  inside it.
- **Git questions** (cli): the branch, the last commits, `grep for` and `count the lines in`, for the project in
  view.
- **Per-task model routes** (backlog F2): plans, checks, summaries and code each have a provider order in
  `config/agent.txt`; the usage log names the purpose.

**Limit to know:** `undo` (Ctrl+Z, which suspends a program) and `save the file` (Ctrl+S, which pauses its output)
still reach VS Code's terminal panel when it has the keyboard (keys review).

**MANUAL-PENDING now:** steps 106–109, and the VS Code steps 51, 71–76, 102 and 103.

### 5. Recovery

**Before this branch**

- Typed live: Test A replanned twice (2026-11-01 15:08). Test E runs e3–e12 (2026-11-01 16:47–19:18) failed, and
  each failure led to a fix; e13 completed. Run 2 of Test E (15:12, `live-test-e2-20261101-151222.json`) reported
  every part not done instead of claiming success.
- App restart: TESTLOG 2026-10-31 10:04 (SIGTERM, a new process, one window).
- A plan across a restart: automated only (TESTLOG 2026-11-01 16:00–16:35, RestartTests).
- Human: MIC-06 (stop during several steps) and MIC-12 (restart and history) are pending.

**New on this branch** (reliability)

- `state/autopilot.json` is written whole (a temporary file, fsync, rename) before each round of steps and again
  after it, and it exists only while a plan can go on (MEM-007, PLN-006, NFR-011).
- After a crash, `continue the plan` and `resume the task` never repeat a step blind. Checked steps count as done.
  Only a step that only reads runs again by itself. Any other step that may have happened is asked about first: “…
  may have happened; check it first. Say approve to continue from step N, or reject.”
- An approved step is marked running before it runs (f15a72e). One that ran but could not be confirmed is said as
  “Not confirmed, so it may have happened” (0fdc9d9).
- The final reply of an unfinished plan keeps done, failed, not confirmed, blocked, skipped and not run apart
  (FLOW-006). After the approve that ends a plan, its result is said once (bd3630f).
- A failed or ended plan is not resumed by `continue the plan`. Resuming a failed round never runs again what the
  plan ran after it (05b15db).
- Files Voice OS creates in `state/` are 600, and the folders it creates 700 (MEM-001).
- `scripts/plan_eval.py` (backlog F5) measures plan quality per provider over 20 fixed goals. It was not run against
  any provider.

**Gaps to know**

- Existing `state/` files and folders keep their 664 and 775 modes until a one-time `chmod`: your choice (step 119).
- A command log in `state/commands/` is written and then made 600, so it is 664 for a moment (integration notes).
- `voice-os run` keeps tasks in memory, so after a crash there every step of the cut-off round counts as may have
  happened. The window and `voice-os run` share `state/autopilot.json`: a plan started from the command line
  replaces one the window kept.
- A plain `kill` (SIGTERM, which is also earlyoom's first signal) is a stop, not a crash: the window cancels the
  running step on its way out, and a cancelled plan or task is not kept. This is read from the code (the panel's
  `_on_destroy` and the autopilot's cancel path), not tried. The crash steps in docs/MANUAL-ACCEPTANCE.md use
  SIGKILL.

**MANUAL-PENDING now:** steps 110–121.

### Acceptance matrix (requirements §17)

| Test | Before this branch | This branch adds | Now |
|---|---|---|---|
| A YouTube, play a video | the pick verified, typed live, 2026-11-01; playback unreadable inside VS Code | — | MANUAL-PENDING, with Voice OS started outside VS Code |
| B Coding-agent chat, dictation | the Codex panel opened live; nothing typed | agent tabs named by `where am i` | MANUAL-PENDING (106–108) |
| C A note in an approved folder | Test C PASS, typed live | new state files are 600 | typed live only; not by voice |
| D Three sources, a report | Test E e13 PASS, typed live | saved summaries name the page address (F4) | F4 MANUAL-PENDING (92) |
| E Autopilot research | e13 PASS, typed live | the separated final reply | MANUAL-PENDING (112, 115) |
| F Windows and workspaces | windows 6/6 in throwaway windows | switch window, workspaces and show desktop by key | MANUAL-PENDING (55) |
| G Interrupt and resume | automated only | crash-safe plans; “may have happened” | MANUAL-PENDING (110–118) |
| H Unknown app or site | — | apps by name, the web fallback, the never list | MANUAL-PENDING (82–90) |
| I Low-confidence risky command | — | did you mean: tier 3 and 4 never offered; 0 wrong suggestions in the synthetic run | MANUAL-PENDING (45–48, 50) |
| J Browser prompt injection | not touched by this branch | — | — |
| K Model outage | OpenRouter's 402 skipped live to the free models (TESTLOG 2026-11-01 13:20–13:50) | `plan_eval.py` counts failed requests | step 121, with your go-ahead |
| L MIC-06–12 | MIC-01–05 confirmed by you | — | MANUAL-PENDING (41) |
| M Command regression | the golden file of 509 phrases (9e15985) | 604 phrases; the golden test is not among the 7 failures | the 7 failures, being reconciled |
| N Git workflow | not touched by this branch | — | — |
| O Orb focus | — | the orb never takes focus (tests with a recording fake) | MANUAL-PENDING (60–62) |
| P Memory pressure | 279 MiB, flat for 6 hours hands-free (TESTLOG 2026-10-31) | a new app start is refused when memory is nearly used up | not measured on this build |

### What blocks acceptance of the integration branch

1. The 7 failing tests at 663e4fa (phrase meanings two slices disagree on), being reconciled now.
2. Your approval to land the branch on `main` and to push. Until then the applications menu starts the old code.
3. The live test build of 663e4fa (started 2026-11-02 at 20:04): no results yet.
4. Every live, microphone, browser and human check of the new work: MANUAL-PENDING (docs/MANUAL-ACCEPTANCE.md
   41–121), MIC-06–12 included.
5. Your go-ahead for the title check of the 166 sites (step 82), and for `scripts/plan_eval.py` against the free
   providers (step 121). Paid providers only after you approve the spending.
6. Your choice on the one-time `chmod 700` of `state/` (step 119).

## Report of 2026-11-01 (`feat/aios-roadmap-2026-11-01`)

**Date:** 2026-11-01. **Branch:** `feat/aios-roadmap-2026-11-01`. Kept as written then; the kinds of evidence are
those at the top of this report.

### 1. The acceptance framework

- `scripts/acceptance_guide.py` is entirely human-driven. It prints what to say, you speak to the Voice OS window, it shows what was logged, and **your answer** marks a step. It never opens the microphone, presses a key or touches a window, so none of its steps can be run automatically.
- New: `scripts/acceptance_auto.py` covers what can be automated for the five workflows below: speech recognition (synthetic), the wake check, step splitting, parsing, dictation punctuation, and a dry run of the whole actor path. Its JSON records are in `state/acceptance/auto-*.json`.

### 2. Human acceptance status (unchanged today)

| Step | Status |
|---|---|
| MIC-01 What can I say | **PASS, confirmed by Ahmad** 2026-10-31 (the long help then; the short overview is new and unconfirmed) |
| MIC-02 Open an app, MIC-03 Open a site, MIC-04 Scroll, MIC-05 Dictate | **PASS, confirmed by Ahmad** 2026-10-31 |
| MIC-06 Stop during several steps … MIC-12 Restart and history | **MANUAL-PENDING** |
| Guide steps 21–40 (dictation in Firefox and VS Code, focus change, forms, GitHub signed in, YouTube and Stop, …) | **MANUAL-PENDING** |

To run them: `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`.

### 3. The five workflows

Automated run: `.venv/bin/python scripts/acceptance_auto.py 3`, 2026-11-01 09:37 (both Piper voices, 3 samples each, so 6 per workflow). Record: `state/acceptance/auto-20261101-093721.json`.

| Workflow | Voice → plan (synthetic) | Dry run through the actor (fake desktop) | Live, typed | Human |
|---|---|---|---|---|
| **W1** "AIOS, what can I say?" | 5/6: wake, help. Miss: "is what can i say" (one name-like sound never wakes, by design) | short overview; nothing started | not run (it would speak aloud) | MIC-01 confirmed for the old long help |
| **W2** "AIOS, open Firefox and go to GitHub." | 6/6 → `open_app`, `open_site` | `launch_application`, `open_site`; all records `dry_run`; 0 programs started | **ran for real 16:02 UTC** (see §4): Firefox open, GitHub open, both verified | MIC-02/03 confirmed separately |
| **W3** "AIOS, start dictation." + dictated words | command 6/6 (was 0/4 before today's grammar fix). Punctuation: "Hello world period" → "Hello world." 2/2; "… comma …" heard as "come up" / "karma" 0/2 | `start_writing` planned | not run (needs a text field you choose) | MIC-05 confirmed |
| **W4** "AIOS, open GitHub, find my classroom os repository, and summarize its read me." | 1/6. The steps split correctly in 6/6 (`open_site`, `open_own_repository`, `open_readme`, `summarize_page`), but "classroom" is not in the small model's grammar and was heard as "[unk]" or "make last resume" | 4 steps planned, all `dry_run` | **ran for real 16:05 UTC** (see §4): all four steps verified | MANUAL-PENDING (step 26) |
| **W5** "AIOS, open a text editor and write a summary of my current project." | 5/6 → `open_app`, `project_summary`. Miss: one name-like sound ("s") | `launch_application`, `project_summary`, all `dry_run` | not run live; on a fake desktop with real git: file saved (mode 600), opened, verified by bytes and title (`tests/test_projectreport.py`) | MANUAL-PENDING |

#### Later the same day: after the voice fixes

`.venv/bin/python scripts/acceptance_auto.py 3`, 10:19, record `state/acceptance/auto-20261101-101921.json`. These fixes were made in between: spoken names in the grammar (c45450f), a lone "ios" before a command wakes (c45450f), "which to vs code" → "switch to vs code" (a6e4f03), and spoken punctuation preferred in free speech (588a2cd).

| Workflow | Voice → plan | Remaining misses |
|---|---|---|
| W1 | **6/6** | — |
| W2 | **5/6** | "s open firefox …": one common sound, never a wake (by design) |
| W3 command | **5/6** | "videos start dictation": same reason |
| W3 dictation punctuation | **10/12** (6 sentences × 2 voices) | "comma" read as "camo" or "karma" with no "comma" among the near readings |
| W4 | **6/6** (was 1/6) | — |
| W5 | **6/6** | — |

Full `scripts/voice_eval.py 3` after a6e4f03: commands 433/444, page 433/444, searches 24/24, sentences 6/6 (was 2/6), topics 60/60.

### 4. The live runs that happened by mistake

At 16:02 and 16:05 UTC two commands that were meant as dry runs ran for real in your Firefox (the `--dry-run` flag bug, fixed in c53feb7). From `state/audit.jsonl`:

- `open firefox and go to github`: `launch_application` verified (Firefox already open), `open_site` verified (title "GitHub — Original profile — Mozilla Firefox").
- `start dictation`: refused, "I could not find a text cursor in Firefox" (nothing typed).
- `open github, find my classroom os repository, and summarize its readme`: `open_site` → `open_own_repository` (ahmaddroobi99/ClassroomOS) → `open_readme` → `summarize_page`, **all four verified**. The summary came from key sentences because no model fits in memory. Its quality was poor: the OCR text of a README has broken sentence ends, so the "sentences" were fragments ("narrated video, and a laboratory. Classroom (the board, …").

These are typed live runs, not voice acceptance. Your Firefox tab was left on the ClassroomOS README. Nothing was clicked, typed or submitted.

### 5. What blocks full acceptance

1. **Microphone steps MIC-06–12 and guide steps 21–40.** Only you can run them.
2. **Repository names in long sentences.** Fixed for names listed in `config/spoken-names.txt` (W4 by voice 6/6). A name that is not listed is still lost.
3. **"comma" in dictation:** now 10/12 synthetic. The rest are readings with no "comma" anywhere among the near alternatives.
4. **A model for real summaries.** Key-sentence summaries of OCR text are weak. A model that fits (or a Claude key) is needed for good page summaries.
5. **Live W3 and W5** need a text field you choose and a Mousepad window. Steps are in `docs/history/NEXT_DEVELOPMENT_STEPS.md`.


### 2026-11-01 15:15 — Brief tests A–E, typed live on the real desktop

`scripts/live_session.py`, one real actor, no microphone. Records: `state/acceptance/live-test-*.json`.

| Test | Result | Steps | Time | Evidence / cause |
|---|---|---|---|---|
| A YouTube, second video, play | **FAIL** (not verified) | open, search verified; result picking not verified; 2 replans | 20 s | A video did play (screenshot). Picking saw no result list, and MPRIS is refused by AppArmor inside VS Code. |
| B VS Code, tests, summary | **PASS** | 4 phrases, approve given | 68 s | 718 passed, explained |
| C folder + text file | **PASS** | 2 | 0.1 s | ~/aios-test/notes.txt on disk |
| D Mousepad explanation | **PASS** after a fix | 2 | 2.4 s | accessibility read-back matched; screenshot |
| E research → summary → file | **FAIL** | search verified; no result opened | 21 s | web results cannot be picked yet; the outcome check reported all three parts not done |

Microphone acceptance (MIC-06–12) is still pending.

### 2026-11-01 19:21 — Test E again, after web results moved to the page Firefox shows

| Test | Result | Steps | Time | Evidence |
|---|---|---|---|---|
| E research → summary → file (autopilot sentence) | **PASS** | 9, all verified; autopilot completed | 38.7 s | Three different results opened and summarized from their page text; `~/Documents/robotics-simulation-summary.txt` holds the three summaries. Record: `state/acceptance/live-test-e13-20261101-192108.json` |

This was a typed live run, not voice acceptance. Runs e3–e12 before it failed, and those failures led to the fixes
listed in TESTLOG.md. Result order on DuckDuckGo changes between searches, and some results open robot checks,
which are never answered. A run can therefore take a replan or end "not done", and when it does it says so.
