# Known limits

**Date:** 2026-11-22. **Code described:** `integrate/finish-2026-11-22` at `250b2449` (main `19b68814` plus
chore/finish-2026-11-21, feat/aios-guard, test/ws-gap-coverage and docs/final-aios), version 1.0.0
([CHANGELOG.md](../CHANGELOG.md)). The status of every requirement, with its code and test evidence, is in
[aios/FINAL_REQUIREMENTS_TRACEABILITY.md](aios/FINAL_REQUIREMENTS_TRACEABILITY.md) and its tables under
[aios/requirements/](aios/requirements/) (from branch `docs/requirements-final`, merged into the integration branch
after `250b2449`, at `fef6b137`; on this page's own branch the two links do not resolve). This page is
the short list section 22 of [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) asks for (detailed-b
DEL-10): what is missing, what is limited, what was never tried live, and what needs you. It names each limit and the
requirement row that holds the evidence; it does not copy the tables. Nothing here was run on the desktop.

Status words: **MISSING** (no code), **PARTIAL** (the row names what is missing), **MANUAL-PENDING** (built and tested
on fakes; only you can accept it at the machine).

## Where things stand

- In the six Voice OS requirement documents, 450 of 775 rows are VERIFIED, 201 PARTIAL, 26 implemented but untested,
  8 MISSING and 71 MANUAL-PENDING; 19 are superseded or out of scope by your decisions (FINAL_REQUIREMENTS_TRACEABILITY
  §2, judged against `19b68814` and re-checked at `250b2449`).
- The last whole-suite run on record: `main` `19b68814`, 3571 passed, 0 failed
  ([verification/2026-11-21/AUTOMATED_VERIFICATION.md](verification/2026-11-21/AUTOMATED_VERIFICATION.md)). Later runs
  are in `docs/log.d/*.testlog.md`.
- No live, microphone, browser or human check of this code has a record: see section 3.
- `integrate/finish-2026-11-22` is a local branch. Merging it into `main`, pushing and removing worktrees each need
  your word.
- Six test-first batches run on 2026-11-22 against `250b2449`; rows they close are listed in
  FINAL_REQUIREMENTS_TRACEABILITY §5 once merged. Until then the rows below stand as written. Merged into the
  integration branch after `250b2449` and not re-checked here (as read on 2026-11-23 at 02:40 MST):
  feat/form-review-and-checks (`43ca981b`: review all fields, format checks before submit, the submit record),
  feat/aios-guard's A9 (`2e72f367`), fix/ws-defects (`2bd73294`) and feat/dictation-and-listening-coverage
  (`9f53bcfe`). The integrator updates this page when they land together.

## 1. Missing (no code)

- **Open an add-on's page without installing, or its settings** (base SPEC-2.2.3, SPEC-2.2.6): only the full tier-3
  install exists.
- **Resume tailoring to a job description** (base SPEC-2.5.3): resumes are drafted from `state/profile.json` facts
  only; nothing is reworded for a job.
- **"No, I meant Firefox"** (detailed-a VOI-008): a did-you-mean question takes only yes or no.
- **Source quality in research summaries** (detailed-a WEB-012): a summary carries the page title and text, not the
  publisher, the publication date or the kind of source.
- **Coding-agent edits in a worktree per task** (detailed-a DEV-011): agent jobs are read-only by your decision, so
  there is no conflict detection between edits.
- **Memory retention from last use** (p7-p8 REQ-P8-005.8): retention counts from when an item was written.

Everyday requests of your directive of 2026-11-25 (`DIRECTIVE_4_FINAL_DELIVERY.md`, Phase 5 "file and terminal
workflows") that no capability does, checked at `820742e3` on 2026-11-27 against `docs/CAPABILITIES.md` and the code
(review panel lens A, finding A2; its spoken-phrase results are dry runs on fakes, never tried live):

- **Open a terminal in a folder** ("open a terminal in my project folder", "open a terminal in classroom os"):
  "open a terminal" (`launch_application`) brings forward or starts Voice OS's own terminal window, titled "Voice OS
  terminal", with no folder chosen: it starts in the folder Voice OS itself was started from (`apps.py`, no working
  folder is passed). A folder named after it is read as part of an app's name, so the answer is "I cannot open
  that." (`registry.py` `run_launch`). No capability starts a terminal in a chosen folder.
- **Copy a file** ("copy notes.txt to the desktop" → "I did not catch that."): no capability copies a file or a
  folder (the only copy is `copy_selection`, the selected text to the clipboard), and `run command cp …` is refused
  because `cp` is not on the command allowlist (`commands.py`).
- **Rename one file to a name you say** ("rename notes.txt to old-notes.txt" → "I did not catch that."): renaming is
  only "rename these files consistently", a set of files each given a consistent name by
  `fileplan.consistent_name` (`fileops.py`, tier 2, with undo). Moving is likewise only a set of files into a folder
  "called …", or the newest download (`move_files`, `move_download`); there is no "move notes.txt to …".

## 2. Limits you will meet

### 2.1 The desktop session: X11 only

Voice OS needs an X11 session; it is developed and run on Xubuntu with Xfce under X11 (`docs/ENV.md`). Its window, key and
click helpers are `xdotool`, `wmctrl` and `xprop`, which talk to the X server; under Wayland they cannot see or drive
other applications' windows, so window reads, typing, clicks and verification fail. There is no Wayland layer
(detailed-a DES-010), and at `250b2449` `./voice-os check` does not read the session type (next-steps I-5; a check
line is planned on `feat/startup-check-and-speech-health`). Window resize to halves and moving between screens are not
there (detailed-a DES-002).

### 2.2 Firefox pages and the Bridge

The Bridge add-on reads the top frame only: its content script is declared in
`browser-extension/voice-os-bridge/manifest.json` without `all_frames`, so Firefox runs it in the top-level page and
not inside an iframe. Buttons, links and fields inside an iframe (an embedded form, a sign-in box, a video player's
controls, many comment widgets) are not in the Bridge's list; for them Voice OS falls back to accessibility and to
reading the screen (OCR), where icon buttons cannot be named (next-steps E-3;
`tests/test_release_docs.py::BridgeFrameTests::test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so`).
Real iframe support needs `all_frames` and frame offsets, and a live Firefox to accept it.

- The Bridge server proves it holds the pairing token (p7-p8 NFR-002.3, merged as `b1741c3b`): before the add-on
  sends its token or a page, it posts a fresh nonce to `POST /v1/challenge` on 127.0.0.1:47863 and Voice OS answers
  with an HMAC of it under the token (`src/voice_os/bridge.py`, `proof`), so a program that took the port gets
  neither. What still holds: the token is a file, `state/browser-bridge.token`, kept at mode 600, so it is safe from
  other users but not from another program running as you, which could read it and answer the challenge too; and the
  challenge was never tried with the real add-on in Firefox (HW-1.1a of
  [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md), MANUAL-PENDING).
- The Bridge server serves at most 32 connections at once; one more is closed at once (`MAX_CONNECTIONS`). The add-on
  counts as connected while it has asked for work in the last 45 seconds (`CONNECTED_SECONDS`). When it has gone (the
  add-on removed, Firefox closed), the first request after that waits for it up to its timeout (2 seconds for the
  controls of a page) and is answered "did not answer in time"; Voice OS then reads the screen instead and counts the
  add-on as not connected until it asks for work again (`tests/test_faults.py::SilentBridgeTests`).
- Without a paired Bridge (it is off until you turn it on: [runbooks/bridge-not-paired.md](runbooks/bridge-not-paired.md)),
  Firefox pages are read through OCR and window titles, and two tabs with the same title are told apart less surely
  ([aios/REMAINING_OWNER_ACTIONS.md](aios/REMAINING_OWNER_ACTIONS.md) §2).
- A page is judged reached on a title match when its address cannot be read; that still counts as success (p7-p8
  REQ-P8-006.8: your decision between keeping it and calling it unverified).
- Add-on installs: the tier-3 question says what the listing is (its summary, rating and users, as the store gave
  them; base SPEC-1.5), listings tied for a name are a choice (SPEC-1.6, spec-milestones S17.1-8), and "which add-on
  is the official one for …" says the listing named exactly so and only the store's own mark, never "official"
  because of a name (SPEC-2.2.2). What stays: a look-alike add-on whose publisher is simply named like the real one
  (for example "Bitwarden Inc.") is read out as such. The store's own user count, said after every listing, and the
  store's own mark are what tell them apart, and the install stays bound to the listing you approved (its
  identifier, name and publisher). The "official one" answer was never tried against the live store
  (MANUAL-PENDING, `docs/log.d/2026-11-26-review-fixes-security.testlog.md`).

### 2.3 Hearing and speaking

- A spoken "stop" is not heard while she speaks (her own voice must not stop her), nor while a command runs in
  push-to-talk mode or one started by holding Space; the Stop button, Escape in the details window, the orb's Stop
  box and `./voice-os stop` are (base SPEC-4.2.2, spec-milestones M1.5, T14.3). In hands-free mode a stop said while
  a command runs, when she is not speaking, is heard (decision S4 of 2026-11-28; live check MANUAL-PENDING). A reply is not held while you are speaking (SPEC-4.3.3).
- A low-confidence transcript of a risky command is not asked about again; tiers and approvals still apply
  (detailed-a VOI-006, detailed-b AT-I).
- No speech-rate setting; English only; the voice choice is not kept across a restart (base SPEC-4.3.4).
- `./voice-os check` lists microphones but not speakers, and a failed playback is not reported (base SPEC-4.3.1,
  SPEC-6.12).

### 2.4 Forms and resumes

- Before submit, required fields left blank and malformed phone numbers or dates are not named, and "review all
  fields" is not a phrase (base SPEC-2.4.7, SPEC-8.2); the read-back after a fill names fields, not values (SPEC-2.4.8).
- One profile only; a submit record does not say which resume version or destination it used (base SPEC-2.5.4,
  SPEC-2.5.6).

### 2.5 Plans, recovery and the audit trail

- 24 acting capabilities are reported as successful without an effect check (p7-p8 REQ-P8-006.4; pinned by
  `tests/test_c0_ratchets.py::RatchetTests::test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`).
- A key press whose effect Voice OS cannot see (a named key action with no title, window, workspace or save check,
  and every "press <keys>") still counts as done: Layla says only what she pressed ("Pressed Ctrl+Shift+E in VS
  Code: explorer."), but the lamp says Done, the audit row is verified with the evidence "<window> is still in
  front; the effect of the keys is not visible to Voice OS", and the effect log writes "proved" with level
  "delivered": only the delivery of the keys was checked (A3 of the 2026-11-27 certification).
- A Stop that comes after a step's run began is recorded on that step as "may have acted" (unconfirmed, not
  cancelled). A single command says "Stopped. It may have taken effect." (a file batch says what it left done
  instead); a task says "Stopped during step N of M. It may have taken effect.", or, for a step that ran on your
  approve, "Stopped. It may have taken effect. That was step N of M, <step>." and the steps it did not run. The step
  is left as started and the task cancelled, which "resume the task" does not offer, so check the step and ask
  again (p7-p8 REQ-P8-006.10; `tests/test_honest_outcomes.py::StopTests`).
- After a restart a resumed plan does not reopen the page an earlier step produced (p7-p8 REQ-P8-004.4); a Firefox
  that closed mid-plan is started again only by a step that starts it, with no crash class, headroom check or page
  reopen (REQ-P8-004.5). Nothing re-runs on its own: interrupted tasks wait for you.
- Audit records lack the plan id, the failure class and a before/after summary of the window, title and address (p7-p8
  REQ-P8-006.9).
- To the autopilot's step check a terminal's window title is your own words, as VS Code's and an editor's are: a
  program running in the terminal can set that title, and a command a model then writes from it runs without the
  page-text question a Firefox tab's title gets (W5-I E3; review r1 S1). A tab's title said back by "switch to the
  ... tab" is page text (E8).
- With `cloud_page_text no`, the planner of a single request (not the autopilot) still sends the front window's title
  to a cloud planner, a Firefox tab's title included; the plan it makes is said to you whole before anything runs
  (W5-I review r1 S1).

- Quitting waits up to 0.6 seconds for the helpers Voice OS started and then kills what is left, but it watches
  only each helper's first process: a helper whose first process ends on the signal while a child of it ignores
  the signal leaves that child running after Quit. Stop has the same limit (W5-D review r1 F1, open). A helper a
  worker starts in the very moment of quitting may also be left to a timer that ends with Voice OS (F3, from
  reading the code, not shown live).
- After a crash that left the audit log's last line half-written, the next start still finds the last whole record,
  but the first record written afterwards is glued onto the torn line and no reader can read it (W5-D review r1
  F2; it was so before, too).
- `./voice-os listen` now refuses to run beside the window (and the window beside it), but `./voice-os run <phrase>`
  still acts on the desktop beside a running window. While `listen` runs, `./voice-os stop` answers "Voice OS is not
  running, so nothing was stopped.": it talks to the window only (W5-D review r1, notes).

### 2.6 Models, cost and privacy

- No daily spend cap per provider; spend is logged and said in "model status" (detailed-b LLM-004, NFR-012; the
  amounts are yours).
- Task history keeps the newest 200 tasks and has no retention setting; "export my task history" writes them to a
  file (USER_GUIDE "Resume"). The audit log is not rotated and has no export (detailed-b MEM-006, next-steps F-5).
- The logs of commands and test runs (`state/commands`, `state/test-runs`) keep the newest 200 in each folder (a log
  changed in the last 16 minutes is never removed). A line that holds a key or a password with its value (after
  ":" or "=", or after its name and a space, as in `--password X`), a value on the lines after its name, and a
  private key block are `[withheld]` in them. The name may be joined to another word by `_`, `.` or `-` or in camel
  case, or have a short ending: `--db_password X`, `MY_API_KEY X`, `--accessToken X`, `SECRET_KEY X` are withheld
  too. Such a word inside a longer word (`tokenizer`, `test_token_refresh`), a file name (`secret.txt`), a path or a
  test id (a test file called `test_tokens.py`) is kept, because the fix loop reads the failing files from it, though
  the reply withholds it. A pytest `FAILED` line or a traceback line with such a name after its path keeps the path
  and has the rest withheld (`FAILED <test id> [withheld]`, `<path>:<line>: [withheld]`), so "fix the tests" finds the
  file; one whose message holds a name with ":" or "=" (`token: X`) is still withheld whole. Lines nested under a
  secret's name (`tokens:` then `  max_input: 6144`) are withheld in the log, the reply and the model's copy alike.
  After an opening bracket that never closes, the lines indented under the name are withheld, as for an empty value,
  and the lines after them are kept; a line of such a value that is not indented is kept too, since where the value
  ends cannot be told. A quote that never closes still withholds every later line.
  There is no retention setting (W5-I B4, E7, E12, E13; review r3 R6 to R8; N-run-14 and N-run-15, 2026-12-19).
- Logs written before that change hold their raw output, secrets included: up to 200 in each of those two folders stay
  until 200 newer logs push them out (about two months of use). To be rid of them now, remove
  `state/commands/*.log` and `state/test-runs/*.log` once (W5-I review r1 S5).
- Files and folders in `state/` that existed before Voice OS made its own private keep their old modes until you
  `chmod` them (README "Private state"; detailed-b MEM-001).

### 2.7 Developer answers

- "What changed" does not say how many commits are not pushed or whether the branch is merged (detailed-a DEV-012,
  detailed-b AT-N); "explain this project" does not name the test command (base SPEC-10.4); there is no dependency
  diagram (SPEC-10.5); the apply reply does not list remaining risks (SPEC-10.9).
- Your directive's own developer examples run as worded since the batch asked-skills (2026-11-28; dry runs on fakes,
  `tests/test_asked_skills.py::WordingTests`; never tried live): "check the git status", "show the git status of my
  current repository" and "git status of classroom os" are the read-only git summary (`project_changes`; "show the
  git status of …" no longer opens a GitHub page, while "open the voice os repository" still does); "summarize the
  failures" and "summarize the result" say the last test results (`test_results`); "run the existing test suite"
  runs the tests after approve (`run_tests`, tier 2); and "open my project in vs code, check the git status, run the
  tests, and summarize the failures" is planned as those four steps.

### 2.8 Measurements

- Latency per task area, idle CPU and active memory have no measured baseline or ceilings beyond Stop under 500 ms on
  fakes (detailed-b NFR-001, NFR-002; p7-p8 NFR-003.1, NFR-003.2). The earlyoom avoid-list change that would protect
  the desktop session is yours (needs sudo).

## 3. Never tried live (MANUAL-PENDING)

71 rows in the Voice OS documents wait for you at the machine: the orb and its colours on the screen, hands-free and
wake-word listening, dictation into real fields, Stop timing, the Bridge pairing and the twenty live browser trials,
crash recovery, coding-agent jobs. Each points at a step of
[HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) (sittings 1–5 and HW-2.12, the sheet-resume
procedure added on 2026-11-22) or of [aios/FINAL_ACCEPTANCE_MATRIX.md](aios/FINAL_ACCEPTANCE_MATRIX.md). An agent
never marks them passed.

## 4. What needs you

[aios/REMAINING_OWNER_ACTIONS.md](aios/REMAINING_OWNER_ACTIONS.md) lists them in order. In short: the live sitting;
pairing the Bridge or accepting its rows as a known limit; whether the effect guard stays off (it ships off,
`authgate.LIMIT = "off"`), observes or enforces; the title-only page decision above; spend caps; the earlyoom change;
and your word for each merge into `main`, each push and each worktree removal.

Fixes for the failures `./voice-os check` reports are in [runbooks/](runbooks/README.md).

## 5. Next milestones

In this order, none started by an agent on its own: (1) the live sitting above, which turns MANUAL-PENDING rows into
results; (2) your decisions of section 4; (3) the feasible gaps left for the next round, listed by table in
FINAL_REQUIREMENTS_TRACEABILITY §6 ("Feasible, next round"), mostly Phase 8 runtime and audit depth (the p7-p8 rows of
sections 2.5 and 2.8 here). The AIOS build specification and its deferred phases 16–25 start only when you say so
(`CLAUDE.md`), and the GIOS documents are the 2031 vision, not a release requirement.

## The earlier list

The list of 2026-11-02 (branch `integrate/voice-to-action` at `663e4fa`, last edited 2026-11-11) is replaced by this
page; it is in git: `git show 250b2449:docs/KNOWN_LIMITS.md`. Its rows were not re-checked one by one; those that
still hold are among the PARTIAL and MISSING rows the traceability tables list.
