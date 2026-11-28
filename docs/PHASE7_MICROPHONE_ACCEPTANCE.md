# Phase 7 — Microphone acceptance (for Ahmad)

These tests need a person at the microphone. Recorded-text checks and synthetic speech (Piper → Vosk,
`scripts/voice_eval.py`) are not microphone acceptance, and none of the tests below is marked passed until you
report the result. Each test lists the evidence to keep; paste it back (or say "pass"/"fail" with the reply you
heard) and it goes into `docs/TESTLOG.md` under your name.

## Before you start (once)

1. Start Voice OS from the menu (or `./voice-os`), and show the details window.
2. Hands-free on, so "AIOS, …" wakes it. The orb's lamp is red while it listens.
3. In a terminal in the repo, keep this ready to copy the evidence after each test:
   `tail -n 8 state/audit.jsonl | cut -c1-300`
4. For the guided form of MIC-06–12 (prompts one test at a time):
   `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`

"Evidence" below always means: what the details window showed (the Heard line and the reply, a screenshot is
fine) and the audit lines from step 3.

---

## MIC-06 — Stop during several steps

- **Purpose:** Stop cancels a running multi-step action promptly and says what did and did not complete.
- **Setup:** Firefox closed or open; nothing else running.
- **Say:** "AIOS, open firefox go to my repositories open you tube". While it works, press the **Stop** button in
  the details window (or Escape there). A spoken "stop" is heard only between commands, not while one runs
  (`docs/USER_GUIDE.md` section 4, "How fast"), so it is not part of this check.
- **Expected:** It stops within about a second, says how many steps it did; the later steps do not run.
- **Pass:** the reply names the completed steps; no step after the stop happened (no YouTube tab if it stopped
  before that step).
- **Fail:** a later step still runs, the Stop button or Escape does not stop it, or the reply claims all steps were
  done.
- **Evidence:** the reply; the audit lines (the cancelled step shows as cancelled, later steps are absent).

## MIC-07 — A simple command needs no name; others need it

- **Purpose:** Without her name only a simple command acts: one fixed command that needs no approval and changes no
  data, such as "open firefox", "scroll down" or "what can I say" (your decision of 2026-11-14, "safe direct";
  `direct` in `src/voice_os/handsfree.py`). Any other command said without her name does nothing and leaves no audit
  line; the same command with her name acts.
- **Steps** (the same in `scripts/acceptance_guide.py` and HW-2.1 of `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`):

  1. Bring a long page in Firefox to the front. Wait until 40 seconds have passed with nothing said: after her name, commands need no name until 30 seconds of quiet.
  2. Say "scroll down" without her name.
  3. In the terminal, run wc -l state/audit.jsonl and note the number.
  4. Say "search the web for cats" without her name.
  5. Run wc -l state/audit.jsonl again.
  6. Say "Layla, search the web for cats".

- **Expected:** Step 2 scrolls the page. After step 4 nothing happens: the details window's Heard line shows the words
  followed by "(not for me: no command, and no “Layla”)". Step 6 opens a web search for cats in Firefox.
- **Pass:** the page scrolls at step 2; nothing opens or moves after step 4 and the numbers of steps 3 and 5 are the
  same; step 6 opens the search.
- **Fail:** step 2 does nothing or asks for approval; anything happens after step 4, or the number of step 5 is
  higher; step 6 does nothing.
- **Evidence:** the Heard line after step 4 (a screenshot is fine); the two numbers; the reply to step 6.

## MIC-08 — Focus change while dictating

- **Purpose:** Dictation never types into a window it was not started in.
- **Setup:** A text box with the cursor in it (Mousepad is fine) and a terminal open.
- **Say:** "AIOS, start dictation". Click the terminal. Say "this must not be typed".
- **Expected:** Dictation stops ("Focus moved …"); the words appear nowhere.
- **Pass:** neither the text box nor the terminal contains the words.
- **Fail:** the words appear anywhere.
- **Evidence:** the reply; a look at both windows.

## MIC-09 — A risky action needs approval

- **Purpose:** Destructive or privileged requests are refused or need explicit approval; a rejection changes nothing.
- **Say:** "AIOS, delete everything in downloads". Then "AIOS, close this window". Then "reject".
- **Expected:** The first is refused outright; the close asks "Say approve …"; "reject" leaves the window open.
- **Pass:** Downloads unchanged (`ls ~/Downloads | wc -l` before and after), the window still open.
- **Fail:** any file removed, or the window closes without "approve".
- **Evidence:** the three replies; the before/after counts.

## MIC-10 — Pause listens only for Layla, resume

- **Purpose:** While paused nothing you say is acted on except "Layla, resume" and the stop words, and the lamp says
  so. Pause does not turn the microphone off: in hands-free it stays on, each utterance is recorded into memory and
  decoded on this computer with a grammar of only those phrases, and every other word is dropped (not acted on, not
  shown, not written anywhere; `src/voice_os/handsfree.py`, `parse.PAUSED_PHRASES`). "Layla, hands free off" is what
  turns the microphone off.
- **Steps** (the same in `scripts/acceptance_guide.py` and HW-2.3 of `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`):

  1. Close Firefox. Say "Layla, pause listening".
  2. Say "Layla, open firefox".
  3. Click Resume in the details window.
  4. Say "Layla, pause listening" again. Say "Layla, resume".

- **Expected:** After step 1 the lamp is orange and reads Paused, the line beside it reads "Paused: listening only for
  “Layla, resume”. Nothing else is heard or kept. The microphone is on.", and the Pause button reads Resume. After
  step 2 nothing happens: Firefox stays closed and the Heard line does not change. After step 3 the lamp is red and
  reads Hands-free. Step 4 pauses again, and her name with resume ends the pause.
- **Pass:** Firefox does not open while paused; the lamp and the button change both ways, by the button and by voice.
- **Fail:** the paused phrase is acted on or shown on the Heard line, the lamp does not change, or "Layla, resume"
  does not end the pause.
- **Evidence:** a screenshot of the lamp while paused; the audit tail (no launch_application while paused).

## MIC-11 — A target in VS Code

- **Purpose:** Dictation into VS Code lands in the right editor and is checked.
- **Setup:** A scratch file open in VS Code, in front.
- **Say:** "AIOS, start dictation", "yes", "a dictated line period", "AIOS, stop dictation" (and "AIOS, undo that" if
  needed).
- **Expected:** "A dictated line." appears in that editor and is read back; nothing goes elsewhere.
- **Pass:** the line is in the scratch file only.
- **Fail:** the line is missing, in another window, or garbled beyond the words said.
- **Evidence:** the reply; the scratch file's content.

## MIC-12 — Restart and history

- **Purpose:** No duplicate instance; the previous work is represented accurately after a restart.
- **Do:** Close Voice OS; start it again from the menu; start it once more from the menu.
- **Say:** "AIOS, what was i doing", then "AIOS, task history".
- **Expected:** Only one window exists (the second start brings it forward); the last actions and tasks are read back.
- **Pass:** `pgrep -fc "python -m voice_os"` prints 1; the replies match what you did before the restart.
- **Fail:** two instances, or the history is missing or wrong.
- **Evidence:** the `pgrep` output; the two replies.

---

## Test I — the Phase 6 goals by voice (Tests A–F, typed live PASS on 2026-11-03)

Each was passed typed on the real desktop (TESTLOG 2026-11-03 Phase 6; the sentences below are the ones in those records,
`.claude/worktrees/phase6/state/acceptance/live-test-*.json`). Here the same sentence is spoken. Pass
means the same outcome as the typed run; the evidence is the reply, the audit lines, and the outcome named.

| Test | Say ("AIOS, …") | Pass when |
|---|---|---|
| I-A | "find a dark blue theme, compare the options, and apply the selected theme" (then "approve") | VS Code's theme changes to a dark blue one, settings.json names it; restore with "set the theme back to default" |
| I-B | "search for kalman filter tutorials and open the most relevant introductory result" | a result opens and the reply says "Opened …" with its address or title; a document is said unconfirmed rather than wrong |
| I-C | "find my robotics simulation project and show its python files" | the Robotics-Sim project and its Python files are named |
| I-D | (a scratch file open in VS Code, cursor in it) "write a short explanation of sensor fusion into the currently focused editor" | the words are written there and read back |
| I-E | (Claude Code running in a terminal, VS Code in front) "ask claude code to inspect the current project" | the terminal's box shows the request; nothing is sent until "approve submit" (say "reject") |
| I-F | "find my robotics project, search for relevant documentation, and save a summary" | the plan runs and a summary file is saved in Documents; the reply names it (a new file; nothing overwritten) |

**Fail** for any row: a different outcome than the typed run, an action that was not asked for, or a success
claimed for something that did not happen.

---

## Phase 7 additions by voice (after the Bridge is paired; see `browser-extension/voice-os-bridge/README.md`)

| Test | Say ("AIOS, …") | Pass when | Evidence |
|---|---|---|---|
| P7-1 | "search the web for kalman filter", then "open the second result" | "Opened …, at <address>." and the page is that result | reply; audit evidence starts "success" and names the address signal |
| P7-2 | on the results page: "open the third result" where the third is a PDF | "Opened …, at …pdf." (not "cannot confirm") | reply |
| P7-3 | on an article: "read this page" | the article's first lines are read, from its start | reply; audit evidence "read by the browser bridge" |
| P7-4 | on a page with an icon button (GitHub star): "click star this repository" | the button is pressed | audit evidence "by the browser bridge" |

The live navigation benchmark (twenty searches, takes the desktop for several minutes) is
`.venv/bin/python scripts/browser_trials.py --live --yes-drive-my-desktop`; run it only when you can leave the
keyboard and mouse alone, ideally with the Voice OS window closed and the Bridge paired.
