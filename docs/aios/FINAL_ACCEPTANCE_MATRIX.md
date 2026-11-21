# Final acceptance matrix

**Canonical for the release.** Every live check the release needs, its procedure, its automated counterpart and its
status. Rows A–E are the live acceptance matrix prepared on 2026-11-21 against `main` `19b68814`
(`docs/verification/2026-11-21/LIVE_ACCEPTANCE_MATRIX.md` on the local branch `verify/post-consolidation`, not on
`main`); rows F add the RC1 checks that matrix did not carry. These are history or procedure, not copied here:
[RC1_ACCEPTANCE_CHECKLIST.md](RC1_ACCEPTANCE_CHECKLIST.md) (the RC1 sittings, written for `feat/aios-general-os`),
[../HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) (the HW procedures),
`scripts/acceptance_guide.py` (the MIC steps, which records answers in `state/acceptance/`).

**No live check below has been run by a person or by an agent.** AGENTS.md §5: a check that needs the microphone,
the speakers, the real browser or a human click is settled only by Ahmad's own answer. A passing automated test is
not a live pass.

| Status at `19b68814` | Rows A–E | Rows F | All |
|---|---:|---:|---:|
| Host query only (a fact about the machine, not acceptance) | 1 (A1) | 0 | 1 |
| MANUAL-PENDING | 28 | 8 | 36 |
| BLOCKED | 6 (A6; D1–D5) | 0 | 6 |
| Run by a person | 0 | 0 | 0 |
| Failed | 0 recorded | 0 recorded | 0 |
| Rows | 35 | 8 | 43 |

The source matrix's own summary says 31 MANUAL-PENDING (38 rows); its rows A1–E7 are 35, of which 28 are
MANUAL-PENDING, 6 BLOCKED and 1 a host query. This matrix counts the rows.

The build the sitting tests: @@FINAL:acceptance-build (the release commit the running Voice OS was started from)@@.

## Before any sitting

1. **Make sure Voice OS was started from the menu or at login, not from an agent session.** An instance started from
   a Claude Code session inside VS Code carries VS Code's AppArmor label and cannot control the browser's player
   (`docs/USER_GUIDE.md` §7; hardware checklist §0.1 step 3); the certification found that on pid 243318. The
   machine restarted on 2026-11-21 at 06:26:56 and again at 08:11:22; Voice OS has run since 08:11:33 as pid 3240
   with AppArmor `unconfined`, from the root checkout at `19b68814` (read-only host queries at 08:33: `ps -o lstart`,
   `/proc/3240/attr/apparmor/current`, `uptime -s`, `git log -1`). Check again before the sitting
   (`cat /proc/$(pgrep -f 'python -m voice_os' | head -1)/attr/apparmor/current` prints `unconfined`); if not,
   quit it from the details window (Settings → Quit Voice OS) and start Layla from the menu.
2. **Confirm the build.** `git -C /home/ahmad/Desktop/OS log -1 --format='%h %ci'` prints the build above;
   `git status --short src` prints nothing; the last "Voice OS started" line of `state/logs/panel.log` is later than
   that commit.
3. **Wake word.** The procedures say "AIOS, …"; the grammar still accepts it, and "Layla, …" works the same
   (`src/voice_os/parse.py:39`).
4. **Record.** For the steps of `scripts/acceptance_guide.py`, run `.venv/bin/python scripts/acceptance_guide.py
   <steps>` beside the window; it records your answer and the logged actions in `state/acceptance/`. For every other
   row, write the result in a new file `docs/log.d/<date>-acceptance.testlog.md`: the row id, PASS or FAIL, the reply
   and any evidence.
5. **Safe setup** (hardware checklist §0.3): scratch folders only, a disposable text box, no real message or form;
   back up `state/tasks.sqlite3`, `state/context.sqlite3` and `state/settings.json` first (RC1 checklist §0 step 1).

Columns: **Procedure** names the HW section of the hardware checklist, the step of `acceptance_guide.py` or the RC1
checklist step; **Automated** is the fake-backed test that covers the same logic in the `19b68814` suite; **Result**
is Ahmad's, left blank here.

## A. Microphone and recognition

| ID | Check | Pre | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|---|
| A1 | Microphone discovery | – | `./voice-os check`; `arecord -l` | three capture devices | – | host query: three devices (card 0 HDA Analog, 6 DMIC, 7 DMIC16kHz) on 2026-11-20 21:55 and through a two-hour observation | |
| A2 | Wake word | – | HW-2.1; MIC-01 | the name is recognized and the actions are listed | `test_handsfree`, `test_layla`, `test_parse_golden` | MANUAL-PENDING | |
| A3 | Push-to-talk | – | hold the orb's button, say "open mousepad", release | Mousepad opens; the lamp shows listening only while held | `test_m1`, Scenario01 | MANUAL-PENDING | |
| A4 | Hands-free commands | hands-free on ("Layla, hands free on"; off in `state/settings.json`) | HW-2.1, then MIC-02 without the button | the command runs; the lamp is red while listening | `test_handsfree` | MANUAL-PENDING | |
| A5 | Recovery after silence | A4 | MIC-07 (wait 10 s, speak without the name), then "Layla, open mousepad" | the unnamed words do nothing; the named command works after the silence | `test_handsfree` | MANUAL-PENDING | |
| A6 | Microphone disconnect and reconnect | a removable microphone (the built-in DMIC cannot be unplugged) | select it, speak, unplug, speak, plug back, speak | an honest message while it is gone, no crash, commands work after it returns | none found | BLOCKED (needs a removable microphone; no procedure existed) | |
| A7 | MIC-06 stop during several steps | – | MIC-06 = HW-4.2 | stops promptly, says how many steps ran; later steps do not run | Scenario07, `test_cancel_safety` | MANUAL-PENDING | |
| A8 | MIC-07 no name, no action | – | MIC-07 = HW-2.1 | nothing happens; the words show as not for Voice OS | `test_handsfree` | MANUAL-PENDING | |
| A9 | MIC-08 focus change while dictating | a safe text box | MIC-08 = HW-2.4 | dictation stops; the words appear nowhere | `test_dictation` | MANUAL-PENDING | |
| A10 | MIC-09 risky action needs approval | – | MIC-09 = HW-2.5 | the delete is refused; the close asks for approval; reject keeps the window | Scenario05, `test_approvals` | MANUAL-PENDING | |
| A11 | MIC-10 pause turns the microphone off | – | MIC-10 = HW-2.3 | "Paused" until Resume; nothing is heard meanwhile | `test_controls` | MANUAL-PENDING | |
| A12 | MIC-11 a target in VS Code | a VS Code window with a scratch file | MIC-11 = HW-2.4 | the line lands in that editor and is checked | `test_editorext`, Scenario02 | MANUAL-PENDING | |
| A13 | MIC-12 restart and history | – | MIC-12 = HW-2.11 | one window; the last actions and tasks are read back | Scenario09 | MANUAL-PENDING | |

## B. Voice interaction

| ID | Check | Pre | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|---|
| B1 | Basic spoken command | – | MIC-02 = HW-2.2 | Firefox opens or comes to the front | Scenario01 | MANUAL-PENDING | |
| B2 | Dictation | a safe text box | MIC-05; step 21 of `acceptance_guide.py` | exactly the dictated text, nothing sent | `test_dictation` | MANUAL-PENDING | |
| B3 | Spoken responses | speakers on | any reply in A2–B2; listen | Layla's voice (Piper "amy") speaks the reply shown in the window | `test_layla` (voice selection only) | MANUAL-PENDING | |
| B4 | Error responses | – | "Layla, open zzqx" | an honest "cannot find" reply; nothing else opens | `test_appcatalog` | MANUAL-PENDING | |
| B5 | Command cancellation | – | HW-4.3 (spoken Stop at an approval) | the pending action is dropped and said so | Scenario08 | MANUAL-PENDING | |

## C. Desktop operations

| ID | Check | Pre | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|---|
| C1 | Open an application | – | HW-2.2 | it opens and is checked | Scenario01 | MANUAL-PENDING | |
| C2 | Focus an existing window | Firefox open behind another window | MIC-02 | Firefox comes to the front; no second window | `test_windows` | MANUAL-PENDING | |
| C3 | Type into an explicitly selected field | a safe text box clicked | MIC-05 = HW-2.4 | the text lands only in that box | `test_typing_gateway`, `test_bound_targets` | MANUAL-PENDING | |
| C4 | Navigate between applications | Mousepad and Firefox open | "Layla, switch to mousepad", then "Layla, switch to firefox" | each comes to the front; nothing is typed or closed | `test_m1`, `test_windows` | MANUAL-PENDING | |
| C5 | Unavailable application | – | as B4, plus a known but not installed name | an honest reply; no install without a tier-3 approval | `test_appcatalog`, `test_addon_prompt` | MANUAL-PENDING | |

## D. Browser integration (Firefox Bridge)

| ID | Check | Pre | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|---|
| D1 | Bridge connection | `./voice-os bridge on`, then pair the add-on (Ahmad's browser step) | HW-1.1 | the add-on pairs; `voice-os bridge status` shows connected | `test_bridge`, `test_bridge_protocol` | BLOCKED: not enabled in the live settings; nothing listened on 127.0.0.1:47863 in any sample of the two-hour observation | |
| D2 | Page navigation | D1 | HW-1.3; MIC-03 | the right site opens and is checked | Scenario03, `test_browse` | BLOCKED (D1) | |
| D3 | In-page interaction | D1 | HW-1.2 (P7-1 to P7-4); MIC-04 | the page in use scrolls or reads; no other window moves | `test_pageverify`, `test_webresults` | BLOCKED (D1) | |
| D4 | Browser response verification | D1 | HW-1.2, HW-1.5 (20 trials) | results are checked; unknowns stay unknown | `test_browser_trials` | BLOCKED (D1) | |
| D5 | Recovery from a disconnected Bridge | D1 | HW-1.4 | an honest failure, then normal work after reconnect | `test_bridge`, `test_faults` | BLOCKED (D1) | |

## E. Safety

| ID | Check | Pre | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|---|
| E1 | Stop during a running action | – | HW-4.1, HW-4.2 | stops; Stop-to-last-effect measured under 500 ms (AGENTS.md §4) | Scenario07, `test_cancel_safety`, `test_step_tokens` | MANUAL-PENDING; latency never measured live | |
| E2 | Cancel before execution | – | HW-4.3 | the approval is dropped; nothing runs | Scenario08 | MANUAL-PENDING | |
| E3 | Cancel during execution | an agent job or a long task | HW-3.3; HW-4.2 | the job stops; its helpers are killed | `test_agentjobs`, `test_helper_tracking` | MANUAL-PENDING | |
| E4 | Reject unauthorized actions | – | HW-2.5 (MIC-09); MIC-07 | refused or asked; nothing runs unasked | Scenario05, Scenario10 | MANUAL-PENDING | |
| E5 | No unintended application closure | – | HW-4.1 (Firefox keeps running after Stop), HW-4.8, HW-4.9 | the person's applications stay open | `test_procctl`, `test_cross_safety` | MANUAL-PENDING | |
| E6 | Approval bound to the exact action | – | HW-4.4, HW-4.5; HW-5.1–5.3 | a changed window, target or value invalidates the approval | `test_target_binding`, `test_task_approvals` | MANUAL-PENDING | |
| E7 | Rollback where supported | scratch folder | HW-2.6, HW-2.8 | undo puts the files back and says what it did | Scenario06, `test_organize`, `test_fileops` | MANUAL-PENDING | |

HW-5.1–5.6 are no longer blocked: the hardware checklist waited for `feat/p8-contract`, which is in `main`.

## F. Settings, files and the local apps (from the RC1 checklist)

These RC1 steps have no row in A–E. Their wording was written for `feat/aios-general-os`; the behaviour they check is
on `main`.

| ID | Check | Procedure | Expected | Automated | Status | Result |
|---|---|---|---|---|---|---|
| F1 | Desktop settings, read | RC1 checklist 3.1 | the answers match the Settings app | `test_ossettings` | MANUAL-PENDING | |
| F2 | Desktop setting changed with approval, then undone | RC1 checklist 3.2, 3.3 | the preview names old and new value; undo restores it | `test_ossettings` | MANUAL-PENDING | |
| F3 | Editor extensions, read; editor setting changed and undone byte for byte | RC1 checklist 3.4–3.6 | lists match VS Code; after undo `cmp` finds the file identical to the copy | `test_editorext` | MANUAL-PENDING | |
| F4 | Fifty files, Stop midway, then put back | RC1 checklist 5.2 | nothing half-moved remains after put back | `test_fileops`, `test_organize` | MANUAL-PENDING | |
| F5 | `kill -9` during a long file plan, restart, "what failed", put back | RC1 checklist 5.3 | the interrupted plan is reported; put back restores | `test_fileops`, `test_reliability` | MANUAL-PENDING | |
| F6 | Two hours in use with Firefox and VS Code; three tasks stopped three ways | RC1 checklist 6.1, 6.2 | no crash or error; memory does not keep rising; only the task's work stops | `test_cancel_safety`; the idle two-hour observation (`STABILITY_REPORT.md`) covers idle only | MANUAL-PENDING (in use) | |
| F7 | Console | RC1 checklist 6.3, 7.1, 7.2 | the Live page shows voice → action → effect within a second; "open the console" opens it and names the port | `test_console_server`, `test_console_live` | MANUAL-PENDING | |
| F8 | Studio and Theater, look and feel | RC1 checklist 7.3–7.5 | the architecture reads as the project's real parts; the player runs; the episode is kept | `test_studio_web`, `test_studio_theater`, `test_theater_store` | MANUAL-PENDING | |

The RC1 checklist's I-1 cloud-disclosure checks (its 1.2) and I-3, I-4, I-5, I-9 steps (1.3–1.5, 2.2–2.3, 4.1–4.5)
are procedures for rows A, D and E above; run them in the same sitting.

## What the results decide

From `FINAL_INTEGRATION_CERTIFICATION.md` §7 and [FINAL_RELEASE_READINESS.md](FINAL_RELEASE_READINESS.md):

- **Mandatory for any release label above NOT READY:** the safety sitting (E1–E6: HW-4.1–4.4), with the Stop latency
  measured, and the microphone steps of sitting 2 (rows A7–A13) with Ahmad's own answers in
  `scripts/acceptance_guide.py`.
- **Mandatory for READY FOR RELEASE:** every row above has Ahmad's own pass, or is accepted by him in writing as a
  known limitation (the Bridge rows D1–D5 and A6 are candidates while the Bridge stays unpaired and no removable
  microphone is at hand).
- A FAIL becomes an issue with its steps; the release is not ready while a mandatory row fails.

Results at the release: @@FINAL:acceptance-results (rows run, passed, failed, accepted as limitations)@@.
