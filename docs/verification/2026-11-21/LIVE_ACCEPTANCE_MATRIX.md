# Live acceptance matrix — main `19b68814`

Prepared 2026-11-21. **No live check in this matrix was run by an agent.** The microphone, the speakers, the screen,
a paired Firefox and a human click are needed, and AGENTS.md §5 says only Ahmad's answer settles such a check. The
only real-device facts below come from read-only host queries (device listing, window listing, sockets); they show
that hardware is present, not that Voice OS hears, speaks or acts correctly.

Status words: **MANUAL-PENDING** (ready for Ahmad, procedure given), **BLOCKED** (a precondition is missing first),
**PASS (host query)** (a read-only fact about the machine, not acceptance).

## Before any sitting

1. **Restart Voice OS from the applications menu.** The running instance (pid 243318) was started from a Claude Code
   session inside VS Code and carries VS Code's AppArmor label, so it cannot control the browser's player and
   refuses to quit VS Code (`docs/USER_GUIDE.md` §7; `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` §0.1 step 3). Quit it
   from the details window (Settings → Quit Voice OS) and start Layla from the menu.
2. **Confirm the build.** `git -C /home/ahmad/Desktop/OS log -1 --format='%h %ci'` must print `19b68814` (or a later
   main you choose to test), `git status --short src` must print nothing, and the last "Voice OS started" line of
   `state/logs/panel.log` must be later than that commit.
3. **Wake word.** The procedures say "AIOS, …"; the grammar still accepts it, and "Layla, …" works the same
   (`src/voice_os/parse.py:39`).
4. **Record.** Run `.venv/bin/python scripts/acceptance_guide.py <steps>` in a terminal beside the window for the
   MIC steps; it records your answer and the logged actions in `state/acceptance/`. For HW items, note pass/fail, the
   reply and any evidence, as `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` §0.4 asks.
5. **Safe setup** (checklist §0.3): scratch folders only, a disposable text box, no real message or form.

Columns: **Pre** = precondition beyond the list above; **Procedure** = the exact steps (HW items are sections of
`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, MIC items are steps of `scripts/acceptance_guide.py`); **Automated** = the
fake-backed test that covers the same logic in the 19b68814 suite (it does not replace the live check).

## A. Microphone and recognition

| ID | Check | Pre | Procedure | Expected | Automated | Actual / evidence | Status |
|---|---|---|---|---|---|---|---|
| A1 | Microphone discovery | – | `./voice-os check`; `arecord -l` | three capture devices | – | three devices (card 0: 0 HDA Analog, 6 DMIC, 7 DMIC16kHz) at 21:55 and in every sample of the two-hour observation | PASS (host query) |
| A2 | Wake word | – | HW-2.1; MIC-01 | the name is recognized and the actions are listed | `test_handsfree.py`, `test_layla.py`, `test_parse_golden.py` | not run | MANUAL-PENDING |
| A3 | Push-to-talk | – | hold the orb's button, say "open mousepad", release | Mousepad opens; the lamp shows listening only while held | `test_m1.py`, Scenario01 | not run | MANUAL-PENDING |
| A4 | Hands-free commands | hands-free on (it is off in `state/settings.json`); say "Layla, hands free on" | HW-2.1, then MIC-02 without the button | the command runs; the lamp is red while listening | `test_handsfree.py` | not run | MANUAL-PENDING |
| A5 | Recovery after silence | A4 | MIC-07 (wait 10 s, then speak without the name); then "Layla, open mousepad" | the unnamed words do nothing; the named command works after the silence | `test_handsfree.py` | not run | MANUAL-PENDING |
| A6 | Microphone disconnect and reconnect | a removable microphone (USB or headset); the built-in DMIC cannot be unplugged | select it, speak a command, unplug it, speak, plug it back, speak again | an honest message while it is gone, no crash, commands work again after it returns | none found | not run; no existing procedure | BLOCKED (needs a removable microphone) |
| A7 | MIC-06 stop during several steps | – | MIC-06 = HW-4.2 | stops promptly, says how many steps ran; later steps do not run | Scenario07, `test_cancel_safety.py` | not run | MANUAL-PENDING |
| A8 | MIC-07 no name, no action | – | MIC-07 = HW-2.1 | nothing happens; the words show as not for Voice OS | `test_handsfree.py` | not run | MANUAL-PENDING |
| A9 | MIC-08 focus change while dictating | a safe text box | MIC-08 = HW-2.4 | dictation stops; the words appear nowhere | `test_dictation.py` | not run | MANUAL-PENDING |
| A10 | MIC-09 risky action needs approval | – | MIC-09 = HW-2.5 | the delete is refused; the close asks for approval; reject keeps the window | Scenario05, `test_approvals.py` | not run | MANUAL-PENDING |
| A11 | MIC-10 pause turns the microphone off | – | MIC-10 = HW-2.3 | "Paused" until Resume; nothing is heard meanwhile | `test_controls.py` | not run | MANUAL-PENDING |
| A12 | MIC-11 a target in VS Code | a VS Code window with a scratch file | MIC-11 = HW-2.4 | the line lands in that editor and is checked | `test_editorext.py`, Scenario02 | not run | MANUAL-PENDING |
| A13 | MIC-12 restart and history | – | MIC-12 = HW-2.11 | one window; the last actions and tasks are read back | Scenario09 | not run | MANUAL-PENDING |

## B. Voice interaction

| ID | Check | Pre | Procedure | Expected | Automated | Actual / evidence | Status |
|---|---|---|---|---|---|---|---|
| B1 | Basic spoken command | – | MIC-02 = HW-2.2 | Firefox opens or comes to the front | Scenario01 | not run | MANUAL-PENDING |
| B2 | Dictation | a safe text box | MIC-05; step 21 of `acceptance_guide.py` | exactly the dictated text, nothing sent | `test_dictation.py` | not run | MANUAL-PENDING |
| B3 | Spoken responses | speakers on | any reply in A2–B2; listen | Layla's voice (Piper "amy") speaks the reply shown in the window | `test_layla.py` (voice selection only) | not run | MANUAL-PENDING |
| B4 | Error responses | – | say "Layla, open zzqx" (no such program) | an honest "cannot find" reply; nothing else opens | `test_appcatalog.py` (unknown names) | not run; procedure written here | MANUAL-PENDING |
| B5 | Command cancellation | – | HW-4.3 (spoken Stop at an approval) | the pending action is dropped and said so | Scenario08 | not run | MANUAL-PENDING |

## C. Desktop operations

| ID | Check | Pre | Procedure | Expected | Automated | Actual / evidence | Status |
|---|---|---|---|---|---|---|---|
| C1 | Open an application | – | HW-2.2 | it opens and is checked | Scenario01 | not run | MANUAL-PENDING |
| C2 | Focus an existing window | Firefox already open behind another window | MIC-02 | Firefox comes to the front; no second window | `test_windows.py` | not run | MANUAL-PENDING |
| C3 | Type into an explicitly selected field | a safe text box clicked | MIC-05 = HW-2.4 | the text lands only in that box | `test_typing_gateway.py`, `test_bound_targets.py` | not run | MANUAL-PENDING |
| C4 | Navigate between applications | Mousepad and Firefox open | say "Layla, switch to mousepad", then "Layla, switch to firefox" | each comes to the front in turn; nothing is typed or closed | `test_m1.py`, `test_windows.py` | not run; procedure written here | MANUAL-PENDING |
| C5 | Unavailable application | – | as B4, plus a known-but-not-installed name | an honest reply; no install starts without a tier-3 approval | `test_appcatalog.py`, `test_addon_prompt.py` (install tiers) | not run | MANUAL-PENDING |

## D. Browser integration (Firefox Bridge)

| ID | Check | Pre | Procedure | Expected | Automated | Actual / evidence | Status |
|---|---|---|---|---|---|---|---|
| D1 | Bridge connection | the Bridge is enabled and the add-on paired (Ahmad's browser step) | HW-1.1 | the add-on pairs; status shows connected | `test_bridge.py`, `test_bridge_protocol.py` | the Bridge is not enabled in the live settings: nothing listened on 127.0.0.1:47863 in any sample of the observation | BLOCKED (not enabled or paired) |
| D2 | Page navigation | D1 | HW-1.3; MIC-03 | the right site opens and is verified | Scenario03, `test_browse.py` | not run | BLOCKED (D1) |
| D3 | In-page interaction | D1 | HW-1.2 (P7-1 to P7-4); MIC-04 | the page in use scrolls/reads; no other window moves | `test_pageverify.py`, `test_webresults.py` | not run | BLOCKED (D1) |
| D4 | Browser response verification | D1 | HW-1.2, HW-1.5 (20 trials) | results are checked, unknowns stay unknown | `test_browser_trials.py` | not run | BLOCKED (D1) |
| D5 | Recovery from a disconnected Bridge | D1 | HW-1.4 | an honest failure, then normal work after reconnect | `test_bridge.py`, `test_faults.py` (no disconnect-specific test found by name) | not run | BLOCKED (D1) |

## E. Safety

| ID | Check | Pre | Procedure | Expected | Automated | Actual / evidence | Status |
|---|---|---|---|---|---|---|---|
| E1 | Stop during a running action | – | HW-4.1, HW-4.2 | stops; measured Stop-to-last-effect under 500 ms (AGENTS.md §4) | Scenario07, `test_cancel_safety.py`, `test_step_tokens.py` | not run; latency never measured live | MANUAL-PENDING |
| E2 | Cancel before execution | – | HW-4.3 | the approval is dropped; nothing runs | Scenario08 | not run | MANUAL-PENDING |
| E3 | Cancel during execution | an agent job or long task | HW-3.3; HW-4.2 | the job stops; its helpers are killed | `test_agentjobs.py`, `test_helper_tracking.py` | not run | MANUAL-PENDING |
| E4 | Reject unauthorized actions | – | HW-2.5 (MIC-09); MIC-07 | refused or asked; nothing runs unasked | Scenario05, Scenario10 | not run | MANUAL-PENDING |
| E5 | No unintended application closure | – | HW-4.1 (Firefox keeps running after Stop), HW-4.8, HW-4.9 | user applications stay open | `test_procctl.py`, `test_cross_safety.py` | not run | MANUAL-PENDING |
| E6 | Approval bound to the exact action | – | HW-4.4, HW-4.5; HW-5.1–5.3 | a changed window/target/value invalidates the approval | `test_target_binding.py`, `test_task_approvals.py` | not run | MANUAL-PENDING |
| E7 | Rollback where supported | scratch folder | HW-2.6, HW-2.8 | undo puts the files back and says what it did | Scenario06, `test_organize.py`, `test_fileops.py` | not run | MANUAL-PENDING |

HW-5.1–5.6 are no longer blocked: the checklist waited for `feat/p8-contract`, which is now in `main`.

## Summary

| Status | Count |
|---|---|
| PASS (host query) | 1 (A1, discovery only) |
| MANUAL-PENDING | 31 |
| BLOCKED | 6 (A6; D1–D5) |
| FAIL | 0 recorded |

The automated counterparts ran green in the 19b68814 suite (see `AUTOMATED_VERIFICATION.md`). They exercise the
same logic against fakes; they do not certify hearing, speaking, the real desktop or the real browser.
