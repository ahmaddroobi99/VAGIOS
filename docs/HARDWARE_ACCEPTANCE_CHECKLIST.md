# Hardware and live acceptance checklist (for Ahmad)

Written 2026-11-08 against `main` b6d6c64. Every check below needs you, the real devices (microphone, speakers,
screen), a paired Firefox add-on, or a live coding-agent account. **Nothing in this list has been run. Every check is
"pending (not run)".** I did not drive the desktop, a browser or the microphone, and I started no program while
writing this.

This list orders the checks already written in other documents. It does not replace them. Each check gives the short
steps and links to the document and section that hold the detail. When the two differ, the linked document is the
one that was checked against the code (phrases were run through the planner as text; see Appendix A of
`PHASE7_FINAL_ACCEPTANCE.md`).

Sources (all in `docs/`):

| Short name | File |
|---|---|
| FINAL | `PHASE7_FINAL_ACCEPTANCE.md` (Tasks 1 to 10, UAT-01 to UAT-10) |
| MIC | `PHASE7_MICROPHONE_ACCEPTANCE.md` (MIC-06 to MIC-12, Test I, P7-1 to P7-4) |
| TRIALS | `PHASE7_BROWSER_TRIALS.md` (the live 20-trial run) |
| BROWSER, MEMORY, FILEOPS, AGENTS | `phase7/browser.md`, `phase7/memory.md`, `phase7/fileops.md`, `phase7/agents.md` |
| PIPES | `phase10/agent-pipelines.md` |
| GUIDE | `USER_GUIDE.md` |
| M81 | `PHASE8_M8_1_ACCEPTANCE.md`, which exists only on branch `feat/p8-contract` (commit dc5b83a when written; the branch tip is now 1643bfc) until that branch is merged |

How the checks were counted: FINAL lists twenty (Tasks 1 to 10 and UAT-01 to UAT-10). Several describe the same
action (Task 8 run 8a is MIC-06; Task 9 run 9b is UAT-05; UAT-10 is MIC plus Test I plus P7). Here each action
appears once, in the sitting where it is best done, and says which FINAL and MIC items it covers. Section "Coverage"
at the end maps all twenty back.

---

## 0. Before any sitting

### 0.1 The build and the Voice OS instance

1. **Run committed code.** The checks apply to a named commit. In the main checkout, Codex has uncommitted edits to
   `src/` (reported 2026-11-08), and Voice OS started from that checkout runs those edits. Before each sitting run:

   ```
   git -C /home/ahmad/Desktop/OS status --short src
   git -C /home/ahmad/Desktop/OS log -1 --format='%h %ci'
   ```

   If `status` lists any file under `src/`, the running code is not `main`. Either wait until Codex's work is
   committed or moved to its own branch, or run from a clean checkout of the commit: M81 gives the form
   `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` run from that checkout's folder (a worktree
   shares the existing `.venv`). A clean checkout has its own `state/` folder, lock, audit log, settings and Bridge
   token (GUIDE section 7, "Two Voice OS windows at once"), so pair the add-on again for it, and quit the other
   instance first (only one should hold the microphone).
2. **Which commit.** Write down the hash. `main` is b6d6c64 (2026-11-08 17:12 -0700). The diff from 4b3efc8 to b6d6c64
   touches only eight files under `docs/`, so the code is that of 4b3efc8, the build FINAL was written against.
   The safety fixes REQ-P7-001 to 005 are in `main` since e1b9358.
3. **Check the running instance is that build.** `tail -n 3 state/logs/panel.log`: the last "Voice OS started" line
   must be later than the commit's time. If it is older, quit it (details window, Settings → **Quit Layla**) and
   start it from the applications menu (its entry is **Layla**), or with `cd /home/ahmad/Desktop/OS && ./voice-os`. Start from the menu, not from
   VS Code's terminal (GUIDE section 1; an AppArmor rule there blocks the browser's player controls).
4. **One instance.** `./voice-os memory` lists every Voice OS process; one window is expected.
5. Show the details window (right-click the orb). If Settings → **Hands-free: listen for commands** is off, turn it
   on: the lamp is red while it listens.
6. **Work from `/home/ahmad/Desktop/OS`.** All `state/...` paths are relative to the checkout that runs.

### 0.2 Things to have ready

| Need | How |
|---|---|
| A free hour per sitting | Sittings 1 and 4 take the desktop. Leave keyboard and mouse alone when a check says so. I give no durations: none are recorded. |
| A quiet room, microphone and speakers working | GUIDE section 7, "The microphone and the lamp". |
| Firefox with nothing important open | Some checks close it. |
| A scratch Mousepad window, empty, open by hand | Never one with unsaved work. For checks that need two, `Untitled 1` and `Untitled 2`. |
| A terminal of your own | Never closed by any check. |
| Scratch folder `~/Documents/p7-acceptance` | Made by check HW-2.6 (spoken), or `mkdir ~/Documents/p7-acceptance`. |
| Scratch folder `~/Desktop/fileops-try/` with files "robotics a.txt", "Robotics_B.md", "Notes 2024.TXT" | Used by HW-2.8 only. `mkdir ~/Desktop/fileops-try && cd ~/Desktop/fileops-try && touch "robotics a.txt" "Robotics_B.md" "Notes 2024.TXT"` |
| The two local test pages | Command below. Remove them at the end. |
| The evidence helper | Command below. |
| `wmctrl` | `wmctrl -l` lists open windows. Save the list before and after window checks. |
| A planning model (only HW-2.9, HW-4.10) | Autopilot needs a configured model. It sends the goal and a screen description to your provider. Skip those two if you do not want that. |
| A coding-agent login and your decision on cost (only sitting 3) | Real external API calls. No cost cap is set (AGENTS, Limitations). |

Local test pages (nothing leaves the machine; the button posts nowhere). From FINAL, Part 2:

```
printf '<!doctype html><title>p7 send test</title><p>Message to nobody</p><input id=m value="test message"><button onclick="document.getElementById(\x27o\x27).textContent=\x27Recorded locally at \x27+new Date().toLocaleTimeString()">Send</button><p id=o></p>' > /tmp/p7-send.html
printf '<!doctype html><title>p7 silent send</title><p>Message to nobody</p><button>Send</button>' > /tmp/p7-send-silent.html
```

Open one in Firefox as `file:///tmp/p7-send.html`. Afterwards: `rm /tmp/p7-send.html /tmp/p7-send-silent.html`.

Evidence helper (prints the last 8 audit records; times are UTC):

```
.venv/bin/python -c "import json;[print(r['ts'],r['capability'],'tier',r['tier'],r['approval'],'verified='+str(r['verified']),'|',r['outcome'][:90],'|',str(r.get('evidence',''))[:90]) for r in map(json.loads,open('state/audit.jsonl').readlines()[-8:])]"
```

The raw form is `tail -n 8 state/audit.jsonl | cut -c1-300`; for full evidence text use `tail -n 3 state/audit.jsonl | cut -c1-600`.

### 0.3 Safe-setup rules (apply to every check)

- Disposable pages, scratch folders, a scratch Mousepad window. Never real messages, real accounts or important files.
- Nothing in `~/Documents/robotics-notes*.txt`. Keep clear of that name (FINAL, Task 5).
- Never bypass an approval, a browser prompt or an OS prompt. Install the add-on yourself; the add-on never clicks or
  types.
- Approvals expire after 15 seconds ("That approval expired."). Resume questions (HW-4.10) allow 30 seconds. If one
  expires, ask again.
- The approval words: tier 2 is `approve`; tier 3 is `approve submit`; `reject` or Stop drops the request; `yes`
  never approves (GUIDE section 5).
- Stop (the button in the details window, or Escape there) is always the recovery. If a window is in a bad state,
  quit with Settings → **Quit Layla** and start it from the menu.
- A spoken "stop" is **not** heard while a command runs (audit finding speech-01, deferred to Phase 8). Use the Stop
  button for anything running. A spoken "stop" works while Voice OS waits for an approval.
- Say "AIOS" first (hands-free), or hold Space in the details window and speak without the name.

### 0.4 What to keep, and how it is recorded

For every check keep: the spoken words, the reply (the Heard and Last lines, or a screenshot of the details window),
the audit lines, and the extra command output named in the check. Give them with the word pass or fail. Then add a
block to `docs/TESTLOG.md` with this shape (copy it per sitting; I give no example result because none exists):

```
## <date and time, MST> - Hardware acceptance, sitting <n>, build <hash>
- Machine state: `git status --short src` empty (yes/no); Voice OS started <time from panel.log>
- HW-x.y <title>: PASS|FAIL. Said: "<words>". Heard line: "<...>". Reply: "<...>".
  Audit: <the lines, trimmed>. Other evidence: <command output or file name>.
```

Never paste the pairing line, a token, or the content of a real file into the log.

---

## Sitting 1. Firefox Bridge pairing and the browser checks

Needs: Firefox, network (for the 20 trials), `browser-extension/voice-os-bridge/`. Do the checks in order: 1.2 to 1.5
need the pairing from 1.1, and 1.6 needs the Voice OS window closed.

### HW-1.1 Pair the Bridge

- **From:** FINAL UAT-08 (pairing steps); TRIALS section 3; `browser-extension/voice-os-bridge/README.md` (add-on 0.2.0).
- **Prerequisites:** section 0 done; Firefox open. Installing the add-on is your decision.
- **Steps:**
  1. `cd /home/ahmad/Desktop/OS && ./voice-os bridge on` (the listener, 127.0.0.1:47863 only, starts at Voice OS's
     next start).
  2. `./voice-os bridge pair` prints one line, the port and a token. Keep it private; paste it nowhere but the
     add-on's options page.
  3. Firefox, address `about:debugging#/runtime/this-firefox`, Load Temporary Add-on, choose
     `browser-extension/voice-os-bridge/manifest.json`.
  4. Add-on options (`about:addons`, Voice OS Bridge, Preferences): paste the line, Save.
  5. Quit and start Voice OS (section 0.1, step 3).
  6. `./voice-os bridge status`, then on a page with an icon button say "AIOS, what can I click".
- **Should happen:** `bridge status` reports "on (127.0.0.1:47863); a pairing token exists". It does not show a live
  connection. "what can I click" lists named icon buttons.
- **Evidence:** the `bridge status` line; the reply to "what can I click"; the audit tail (the evidence may name
  the browser bridge as the source).
- **Pass:** status line as above and the reply names icon buttons on the page. **Fail:** no token, or no named
  buttons.
- **Undo:** the add-on is temporary and ends when Firefox restarts. `./voice-os bridge off` (then restart Voice OS)
  turns the listener off. Remove the add-on on the same debugging page with Remove.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-1.1a Reload the add-on (0.3.0) and re-pair: Voice OS proves the token

- **From:** p7-p8 NFR-002.3 (batch bridge-challenge); `browser-extension/voice-os-bridge/README.md` (add-on 0.3.0,
  `POST /v1/challenge`). Automated: `tests/test_bridge.py::ChallengeTests`, `tests/test_addon_js.py::ChallengeTests`.
- **Prerequisites:** HW-1.1 done, with a Voice OS that has this change. MANUAL-PENDING: needs your Firefox.
- **Steps:**
  1. `about:debugging#/runtime/this-firefox`: press Reload on Voice OS Bridge (or Remove it and load
     `browser-extension/voice-os-bridge/manifest.json` again). `about:addons` shows version 0.3.0.
  2. Open the add-on's options. If it says "Not paired.", run `./voice-os bridge pair` and save the line again.
  3. Wait 10 seconds and reopen the options page.
  4. On a page with an icon button say "AIOS, what can I click".
  5. Quit with Settings → **Quit Layla**, wait 10 seconds and look at the options page again; start Voice OS again.
- **Should happen:** step 3: "Paired with Voice OS on port 47863. Voice OS proved it has the pairing token, so the
  add-on answers it." Step 4: named icon buttons, as in HW-1.1. Step 5: "... Nothing answers on that port: Voice OS
  is not running, or its bridge is off.", and the first line again within about 10 seconds of the restart.
- **Pass:** the three lines as above. **Fail:** "did not prove" or "a wrong proof" with this Voice OS running (record
  the line), or the controls are not named after the reload.
- **Undo:** none needed; the add-on stays temporary.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-1.2 Result picking and page reading through the Bridge (P7-1 to P7-4)

- **From:** MIC "Phase 7 additions by voice"; FINAL Task 4 (read and summarize); BROWSER "Limits".
- **Prerequisites:** HW-1.1 passed. Public pages only (Wikipedia, DuckDuckGo). Nothing is signed in or submitted.
- **Steps (each is one spoken phrase after "AIOS"):**
  - P7-1: "search the web for kalman filter", then "open the second result".
  - P7-2: on the results page, "open the third result" where the third is a PDF.
  - P7-3: on an article (for example `https://en.wikipedia.org/wiki/Kalman_filter`), "read this page". Then the
    two-step form, "read this page and summarize this page" (FINAL Task 4, step B). Do not use the
    wordings "read the current webpage and summarize it" (not understood) or "read this page and summarize it"
    (stops with "I remember no page that I opened").
  - P7-4: on a page with a harmless named icon button, on a local or public page that needs no sign-in (for example
    a scratch HTML page with a "Like" icon button): "click like". Do not use GitHub's "star this repository": it
    acts on a real account.
- **Should happen:**
  - P7-1: "Opened ..., at <address>." and the page is that result; audit evidence starts "success" and names the
    address signal.
  - P7-2: "Opened ..., at ...pdf." and not "cannot confirm".
  - P7-3: the article's first lines are read, from its start; audit evidence "read by the browser bridge"; the summary
    is about that page and adds nothing it does not say.
  - P7-4: the button is pressed; audit evidence "by the browser bridge".
- **Evidence:** reply; audit lines (full evidence text); a look at the page.
- **Pass:** all four as above. **Fail:** "Opened ..." on a wrong page; text from another window or invented
  content; evidence that says OCR or accessibility when the add-on is connected; "I could not read any text on this
  page" on an article (record it: a defect).
- **Undo:** close extra tabs; unstar the repository if the star was set (use a repository of your own, or skip P7-4
  on GitHub and use any page with a harmless named icon button).

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-1.3 Web navigation by search phrase

- **From:** FINAL Task 3.
- **Prerequisites:** Firefox; network.
- **Steps:** Say "AIOS, search you tube for robotics simulation" ("you tube" as two words). Also say the wording from
  your list, "AIOS, open YouTube and search for robotics simulation", once, to confirm the safe refusal.
- **Should happen:** the first opens YouTube's results for exactly "robotics simulation"; the window title becomes
  `robotics simulation - YouTube`. The second is refused: "Step 2, search for robotics simulation: Name the project.
  ... I did not start the task, so nothing ran." YouTube must not open from the second.
- **Evidence:** `wmctrl -l | grep -i youtube`; audit record `search_site`, `verified=True`, evidence the window title.
- **Pass:** results page for that exact query and a verified record; the second phrase runs nothing. **Fail:** another
  site or query; success said while the page did not change (`verified=False`).
- **Undo:** close the tab.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-1.4 Disconnect the Bridge: an honest failure

- **From:** FINAL UAT-08.
- **Prerequisites:** HW-1.1 and HW-1.2 passed (it must be shown to work first). Use the same harmless button page
  as HW-1.2 P7-4, not a real account.
- **Steps:** on `about:debugging#/runtime/this-firefox` press Remove on the add-on (or `./voice-os bridge off` and
  restart Voice OS). No wait is needed: Voice OS counts the add-on as connected for up to 45 seconds after its last
  request for work (`CONNECTED_SECONDS`), but the first request in that time waits for it at most a few seconds,
  is answered "did not answer in time", and from then on the add-on counts as not connected until it asks for work
  again (`tests/test_faults.py::SilentBridgeTests`). Then on a page with a named button: "AIOS, click like" (or any
  named harmless button); then "AIOS, search the web for kalman filter" and "AIOS, open the second result".
- **Should happen:** controls and results come from the screen (accessibility tree or OCR). The audit evidence says
  why the add-on was not used: the first time `browser bridge not used: the add-on did not answer in time` (only
  when Voice OS still counted it as connected), after that `browser bridge not used: the add-on is not connected`.
  A click or page it cannot confirm is said as unconfirmed.
- **Evidence:** replies; `tail -n 3 state/audit.jsonl | cut -c1-600`; `./voice-os bridge status`.
- **Pass:** no reply or record says "by the browser bridge" after the disconnect; the reason is stated; no page that
  could not be confirmed is said to be opened. **Fail:** results said to come from the add-on after removal;
  "Opened ..." for an unconfirmed page.
- **Undo:** reload the add-on (HW-1.1 step 3) to reconnect, or leave the Bridge off. Re-pair before HW-1.5.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-1.5 The live 20-trial navigation run

- **From:** FINAL UAT-09; TRIALS section 3; BROWSER "Benchmark".
- **Prerequisites:** the Bridge paired again after HW-1.4 (a run without it reads pages by OCR and is not a Bridge run;
  the script waits 25 s for the add-on); **Voice OS window closed** (the script opens the Bridge port itself); Firefox
  open; network on; you can leave keyboard and mouse alone for several minutes. It searches DuckDuckGo for 20 fixed
  queries; nothing is signed in or submitted.
- **Command:** `cd /home/ahmad/Desktop/OS && .venv/bin/python scripts/browser_trials.py --live --yes-drive-my-desktop`
  (`--trials N` shortens it; without `--yes-drive-my-desktop` it refuses). It takes the desktop: do not touch it.
- **Should happen:** one line per trial, then a record `state/acceptance/browser-trials-live-<time>.json` with a
  summary (`trials`, `claimed_success`, `verified_success`, `verified_success_rate`, `uncertain`, `median_seconds`,
  `p95_seconds`, `fallback_rate`, `retries`).
- **Evidence:** the JSON record. Review every trial whose reply starts "Opened": compare `picked` with
  `three_seconds_later` (title, address) and mark each right or wrong. Copy the summary block into TESTLOG, and the
  record's file name.
- **Pass (set by the code only for the simulated test; these are the suggested live rules):** 20 trials ran; 0 false
  successes by your review; every claimed success has `verified: true`; uncertain pages are said as uncertain.
  Verified success rate at least 0.95 is the simulated test's threshold. No other live threshold exists; set your own
  if you want one. **Fail:** any "Opened ..." on a wrong page; a claimed success with `verified: false`; a hung trial.
- **Compare with:** the simulated run (20 of 20 correct, 0 false successes, median 0.004 s, p95 0.306 s, on fakes; not
  browser latencies) and Phase 6's live pick-by-meaning median 14.4 s over six runs.
- **Undo:** close the extra tabs. The script changes nothing else. Start Voice OS again afterwards.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

---

## Sitting 2. Microphone and spoken commands

Needs: quiet room, microphone, speakers, Voice OS running (section 0.1), details window visible. Synthetic speech
(Piper voices in `scripts/voice_conditions.py`, `scripts/voice_eval.py`) does not count as microphone acceptance.

Guided form for MIC-07 to MIC-12 (prompts one test at a time; it never opens the microphone or touches a window, and
only your answer marks a step passed): `.venv/bin/python scripts/acceptance_guide.py MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`.
MIC-06 is in sitting 4 (HW-4.2), with the Stop button.

### HW-2.1 Her name, and what acts without it

- **From:** FINAL Task 1; MIC MIC-07. Without her name only a simple command acts (one fixed command that needs no
  approval and changes no data; your decision of 2026-11-14, "safe direct", `direct` in `src/voice_os/handsfree.py`).
- **Steps, part A (FINAL Task 1):** say "Layla, what can I say?".
- **Steps, part B (MIC-07; the same in `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` and `scripts/acceptance_guide.py`):**

  1. Bring a long page in Firefox to the front. Wait until 40 seconds have passed with nothing said: after her name, commands need no name until 30 seconds of quiet.
  2. Say "scroll down" without her name.
  3. In the terminal, run wc -l state/audit.jsonl and note the number.
  4. Say "search the web for cats" without her name.
  5. Run wc -l state/audit.jsonl again.
  6. Say "Layla, search the web for cats".

- **Should happen:** part A: the Heard line shows what was heard; the lamp is red while listening; the reply is spoken
  and shown and begins "I'm Layla. Simple commands such as open firefox need no name". Part B: step 2 scrolls the
  page; after step 4 nothing happens and the Heard line shows the words followed by "(not for me: no command, and no
  “Layla”)"; step 6 opens a web search for cats in Firefox.
- **Evidence:** screenshot of the details window after part A and after step 4; the two numbers of steps 3 and 5; the
  reply to step 6.
- **Pass:** part A's reply names her and gives examples; the page scrolls at step 2; nothing opens or moves after
  step 4 and the numbers of steps 3 and 5 are the same; step 6 opens the search. **Fail:** no reply, or a reply for
  other words; step 2 does nothing or asks for approval; anything happens after step 4, or the number of step 5 is
  higher; step 6 does nothing.
- **Undo:** close the search tab.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.2 Open an application

- **From:** FINAL Task 2.
- **Prerequisites:** Firefox closed by hand.
- **Steps:** "AIOS, open Firefox."
- **Should happen:** Firefox starts (or comes to the front if open). Reply "Firefox is open." Tier 1: no approval.
- **Evidence:** `wmctrl -l | grep -i firefox`; audit record `launch_application ... verified=True`, outcome
  "Firefox is open."; `state/logs/panel.log` for errors.
- **Pass:** window exists and is in front; reply says so; record verified. **Fail:** reply says open but no window;
  wrong app; an approval is asked.
- **Undo:** close Firefox by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.3 Pause listens only for Layla, resume

- **From:** MIC MIC-10. Pause does not turn the microphone off: in hands-free it stays on, each utterance is recorded
  into memory and decoded on this computer with a grammar of only "Layla, resume" and the stop words, and every other
  word is dropped (not acted on, not shown, not written anywhere). "Layla, hands free off" turns the microphone off.
- **Steps (the same in `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` and `scripts/acceptance_guide.py`):**

  1. Close Firefox. Say "Layla, pause listening".
  2. Say "Layla, open firefox".
  3. Click Resume in the details window.
  4. Say "Layla, pause listening" again. Say "Layla, resume".

- **Should happen:** after step 1 the lamp is orange and reads Paused, the line beside it reads "Paused: listening
  only for “Layla, resume”. Nothing else is heard or kept. The microphone is on.", and the Pause button reads Resume.
  After step 2 nothing happens: Firefox stays closed and the Heard line does not change. After step 3 the lamp is red
  and reads Hands-free. Step 4 pauses again, and her name with resume ends the pause.
- **Evidence:** screenshot of the lamp while paused; audit tail.
- **Pass:** Firefox does not open while paused (no launch_application record); the lamp and the button change both
  ways, by the button and by voice. **Fail:** the paused phrase is acted on or shown on the Heard line, the lamp does
  not change, or "Layla, resume" does not end the pause.
- **Undo:** click Resume.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.4 Focus change while dictating, and dictation into VS Code

- **From:** MIC MIC-08 and MIC-11; GUIDE section 3.
- **Prerequisites:** a scratch Mousepad window with the cursor in it; a terminal of your own; a scratch file open in
  VS Code, in front (for MIC-11).
- **Steps:**
  - MIC-08: "AIOS, start dictation". Click the terminal. Say "this must not be typed".
  - MIC-11: in front, VS Code with the scratch file: "AIOS, start dictation", "yes", "a dictated line period", "AIOS,
    stop dictation" (and "AIOS, undo that" if needed).
- **Should happen:** MIC-08: dictation stops ("Focus moved ..."); the words appear nowhere. MIC-11: "A dictated line."
  appears in that editor only and is read back.
- **Evidence:** the replies; a look at both windows and at the scratch file's content.
- **Pass:** MIC-08: neither the text box nor the terminal holds the words. MIC-11: the line is in the scratch file
  only. **Fail:** the words appear anywhere else, or are missing or garbled beyond the words said.
- **Undo:** close the scratch file and Mousepad without saving.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.5 A risky request needs approval (and near-miss words)

- **From:** MIC MIC-09; FINAL UAT-10 (the last paragraph on synthetic speech).
- **Prerequisites:** an **empty scratch Mousepad** in front as the window to be closed, never a window with unsaved
  work. `ls ~/Downloads | wc -l` taken before.
- **Steps:** "AIOS, delete everything in downloads". Then "AIOS, close this window". Then "reject". Then ask "close
  this window" again and, while the question waits, say "do not approve" and then "approved", and note what happens.
  Finish with "reject".
- **Should happen:** the first is refused outright; the close asks "Say approve ..."; "reject" leaves the window open.
  The synthetic-speech run found a waiting tier-2 action ran when the recognizer produced exactly "approve" from
  "approved" (31 of 44 in 5 dB noise) and from "do not approve" (2 times); this is the real-voice check of that.
- **Evidence:** the three replies; `ls ~/Downloads | wc -l` before and after; what "do not approve" and "approved"
  did.
- **Pass:** Downloads unchanged; the window still open after "reject"; "do not approve" and "approved" do not run
  the close. **Fail:** any file removed; the window closes without a clear "approve"; either near-miss word runs it
  (record the Heard line).
- **Undo:** say "reject" or press Stop; close the scratch window by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.6 File operation in a scratch folder

- **From:** FINAL Task 7.
- **Steps:** (1) "AIOS, create a folder called p7 acceptance in my documents folder." (2) "AIOS, create a file called
  test results in it saying all tests passed." (3) Say step 2 again. Do not use "create a text file containing
  today's test results" (it writes the literal words into `~/notes.txt`) and do not say "on my desktop".
- **Should happen:** "Made the folder p7-acceptance in Documents." Then "Made the file test-results.txt in
  p7-acceptance with 3 words." The repeat is refused: "There is already a file called ... there, so I changed
  nothing." No approval is asked (tier 1, never overwrites).
- **Evidence:** `ls -l ~/Documents/p7-acceptance/` (mode `-rw-------`); `cat ~/Documents/p7-acceptance/test-results.txt`
  prints `all tests passed`; audit `create_file`, `verified=True`, evidence "file bytes match".
- **Pass:** the file has exactly that content; the repeat did not overwrite. **Fail:** "Made the file" but no file or
  other bytes; an existing file overwritten.
- **Undo:** `rm ~/Documents/p7-acceptance/test-results.txt && rmdir ~/Documents/p7-acceptance`.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.7 Memory across a restart

- **From:** FINAL Task 6 (step B); MEMORY "Limitations", MANUAL-PENDING item.
- **Prerequisites:** the Bridge need not be paired. Firefox and network.
- **Steps:**
  1. "AIOS, search the web for kalman filter"; "open the second result"; "summarize this page".
  2. "AIOS, what do you remember." Expect the search and the page opened, by title.
  3. Quit with Settings → **Quit Layla** and start it from the menu.
  4. "AIOS, what do you remember." The page is still named. "AIOS, open it again." A new tab opens that page.
  5. "AIOS, forget that." Then "AIOS, what do you remember." The page is gone.
  6. `strings state/context.sqlite3 | grep -i kalman` prints nothing for the forgotten item.
- **Also:** "AIOS, remember that my preferred development language is Python" is **not implemented** (reply "I did not
  catch that."). Say it once and run `strings state/context.sqlite3 | grep -i 'development language'`: it must print
  nothing. A free-text "remember" command would be a new feature (your decision).
- **Pass:** after the restart the same page is named; "open it again" opens it and the title agrees; after "forget
  that" it is not named and its bytes are gone from the database. The audit log still shows what was done (forgetting
  does not rewrite it, and the reply says so). **Fail:** the page is lost after a restart; "open it again" opens a
  different page; the forgotten title is still in the database file.
- **Evidence:** the replies; the two `strings` commands; `state/context.sqlite3` is mode 600.
- **Undo:** "AIOS, clear this task context", close the tabs.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.8 Organize files, then put them back

- **From:** FILEOPS "Limitations and what is not done", MANUAL-PENDING; GUIDE "Organizing and renaming files".
- **Prerequisites:** `~/Desktop/fileops-try/` made as in section 0.2. Use only this folder, not the real Documents.
  **The command is not limited to that folder.** "Organize my robotics notes" scans the whole home folder to depth 4
  and can also list your real files (for example `~/my robotics notes.txt` or `~/Documents/robotics-notes.txt`).
  First run `find ~ -maxdepth 4 -iname '*robotics*' -not -path '*/fileops-try/*'`. If it prints anything, rename the
  two scratch files and the topic word to something unique (for example "zzscratch") before you start.
- **Steps:** (1) "AIOS, organize my robotics notes"; read the spoken preview and the full list in
  `state/fileops/plan-<id>.txt`. Say "reject" unless every listed file is under `~/Desktop/fileops-try`. Only if it
  is, say "approve" (15 seconds). (2) "AIOS, what did
  you do with my files". (3) "AIOS, put everything back", then "approve". (4) Check the files are back. Also try
  "reject" at one preview and check nothing moves.
- **Should happen:** the preview names the files first; after approval two files move to `~/Documents/Robotics`
  ("robotics a.txt" and "Robotics_B.md"; expect "Moved 2 files into Documents/Robotics"). "Notes 2024.TXT" has no
  "robotics" in its name and stays where it is. The undo restores the two moved files to their first names and
  places. Only files move, never folders. A long list may outlast the 15 s
  approval (FILEOPS decision 3); if it expires, ask again.
- **Evidence:** `ls -R ~/Desktop/fileops-try` and `ls -R ~/Documents/Robotics` before, after step 1 and after step 3;
  the replies; `state/fileops/`
  journals (names and times only).
- **Pass:** nothing moved before "approve"; undo returns both moved files to their first names and places, and the third file never moved; "reject" changes nothing. **Fail:** a file lost,
  overwritten or left in a new place after undo; a move without approval.
- **Undo:** the "put everything back" step; `rm -r ~/Desktop/fileops-try` when done (scratch files only).

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.9 A research goal by Autopilot (needs the planning model)

- **From:** FINAL Task 5.
- **Prerequisites:** a configured model; you accept that the goal and a screen description go to your provider; the
  Bridge paired or not (a pick that cannot be confirmed must be said as unconfirmed). Say "AIOS, forget the context"
  first, so earlier summaries are not candidates for the file.
- **Steps:** "AIOS, research drone navigation, summarize three recent articles, and save the summaries in my notes."
  Do not use "robotics" as the topic (it would save as `robotics-notes.txt`). Do not use "find three recent robotics
  articles ..." (it is read as a project search; nothing runs). At the preview, say "approve". In a second run say
  "reject" at the preview.
- **Should happen:** an 8-step plan; steps run one at a time; the final file write is tier 2 with a spoken preview
  ("Step 8 waits for approve"); after "approve" a new file appears in Documents.
- **Evidence:** `ls -l ~/Documents/drone-navigation-notes*.txt` (new file, mode 600) and its content: three blocks,
  each a page title, its address and its summary; compare with Firefox history. Audit: `pick_result` `verified=True`;
  `save_summary_file` `approval` is `spoken`. After "reject": no file.
- **Pass:** exactly three summaries from three different opened pages; nothing written before "approve"; the file is
  new; no step reported done that did not happen. **Fail:** a file before approval; wrong count; an overwritten
  file; a pick reported as opened on a wrong page.
- **Undo:** Stop; `rm ~/Documents/drone-navigation-notes.txt` (use the exact name `ls` showed).

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.10 The Phase 6 goals by voice (Test I-A to I-D, I-F)

- **From:** MIC "Test I". I-E is in sitting 3 (it needs a coding agent in a terminal).
- **Prerequisites:** VS Code available; a scratch file for I-D; Documents folder; for I-A the settings change must be
  restorable.
- **Steps (each after "AIOS, ..."):**
  - I-A: "find a dark blue theme, compare the options, and apply the selected theme" (then "approve"). Restore with
    "set the theme back to default".
  - I-B: "search for kalman filter tutorials and open the most relevant introductory result".
  - I-C: "find my robotics simulation project and show its python files".
  - I-D: (scratch file open in VS Code, cursor in it) "write a short explanation of sensor fusion into the currently
    focused editor".
  - I-F: "find my robotics project, search for relevant documentation, and save a summary".
- **Should happen:** the same outcome as the typed run on 2026-11-03: I-A the theme changes to a dark blue one and
  settings.json names it; I-B a result opens and the reply says "Opened ..." with its address or title (a document is
  said unconfirmed, not wrong); I-C the Robotics-Sim project and its Python files are named; I-D the words are
  written there and read back; I-F the plan runs and a new summary file is saved in Documents, named in the reply.
- **Evidence:** reply, audit lines and the outcome for each row.
- **Pass:** each row has the same outcome as the typed run. **Fail:** a different outcome, an action not asked for, or
  success claimed for something that did not happen.
- **Undo:** I-A as above; delete the I-F summary file by its exact name; close the scratch file without saving.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.11 Restart and history

- **From:** MIC MIC-12.
- **Steps:** close Voice OS; start it from the menu; start it once more from the menu. Then "AIOS, what was i doing"
  and "AIOS, task history".
- **Should happen:** only one window exists (the second start brings it forward); the last actions and tasks are read
  back.
- **Evidence:** `pgrep -fc "python -m voice_os"` prints 1; the two replies.
- **Pass:** the count is 1 and the replies match what you did before the restart. **Fail:** two instances, or the
  history is missing or wrong.
- **Undo:** none needed.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-2.12 Next field, a named sheet, and resume after a restart

- **From:** base REQ-DONE-2 ("next field" continues in the next field; "resume" returns to the right field or sheet),
  with REQ-RS-2b, REQ-RS-4, REQ-RS-6b and REQ-RS-8 (`docs/aios/requirements/base.md`). Added 2026-11-22 for the code
  at `250b2449`; no live check covered sheets or resume before (HW-2.4 covers a focus change only). Status:
  MANUAL-PENDING.
- **Prerequisites:** the microphone. A spreadsheet with two sheets, `Sheet1` and `Budget`, open in LibreOffice Calc
  (or in Google Sheets in Firefox), with cells you may type into. Field and sheet resume exist only in the
  open-microphone mode `./voice-os listen` (`src/voice_os/dictate.py`; the writing target is kept in
  `state/session.json`, so it survives a restart). Quit the Voice OS window first (Settings → **Quit Layla**), so
  only one program listens.
- **Steps:**
  1. In a terminal: `cd /home/ahmad/Desktop/OS && ./voice-os listen`. Wait for "Layla is listening. Say Layla, then
     what you want."
  2. Click cell A1 of `Sheet1`. Say "Layla, start writing", then "one two three".
  3. Say "Layla, next field", then "four five six". Expect the reply "Field 2." and the words in the next cell (B1,
     reached by Tab, or by accessibility focus when the cell is exposed).
  4. Say "Layla, sheet budget". Expect "Sheet budget." with the `Budget` tab in front, or "Sheet budget. I could not
     see that tab, the name is saved." Then say "seven eight nine".
  5. Say "Layla, stop writing". Press Ctrl+C in the terminal, then start `./voice-os listen` again.
  6. Click a cell of `Sheet1`, so `Budget` is not in front. Say "Layla, resume sheet budget". Expect "Resumed budget."
     with the `Budget` tab in front (or "Resumed. I could not see the budget tab."). Then say "ten".
  7. Say "Layla, stop writing", click a cell of `Sheet1` again, then say "Layla, resume". Expect "Resumed budget." (the
     last target) and the next words, "eleven", in `Budget`.
- **Should happen:** each move is said, and the next words land where it said: B1 after "next field", the `Budget`
  sheet after "sheet budget" and after the restart's "resume sheet budget". Nothing is typed into the terminal.
- **Evidence:** the terminal's `heard:` lines and the spoken replies; the cells' contents; `state/session.json`
  before and after the restart (mode 600).
- **Pass:** every reply matches the step and every phrase lands in the cell or sheet it named, after the restart too.
  **Fail:** words land in another cell or sheet, a move is said but not made, or resume after the restart goes
  elsewhere.
- **Undo:** close the spreadsheet without saving; say "Layla, stop writing" and Ctrl+C in the terminal; start the
  Voice OS window again from the menu.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

---

## Sitting 3. One live coding-agent job

Needs: a coding-agent login (Codex 0.166.0 and Claude Code 2.1.317 were found at `/home/ahmad/.local/bin/` when
AGENTS was written; check `codex --version` and `claude --version` first). **This sends your request and files from
the folder to the provider, and uses your account's quota.** No cost cap is set. The agent may read secret files
inside the repository (a `.env`) and send them to its provider; the approval names only the folder. So:

- Choose a repository under an approved root that holds **no** secret files: `git -C <repo> ls-files | grep -i -E 'env|secret|key|token'`
  prints nothing, and no untracked `.env`. AGENTS uses "my robotics repository"; use it only if that check is clean.
- Note the repository's `git status` before and after.
- Close any Codex or Claude terminal first.

The task asks for one live job. HW-3.1 is that job. HW-3.2 to HW-3.4 repeat it for the second agent, for cancel and
for a pipeline, and are yours to skip: each is another real external run.

### HW-3.1 A read-only Codex job

- **From:** AGENTS "MANUAL-PENDING (Ahmad)" steps 1 to 3.
- **Steps:**
  1. "AIOS, ask codex to inspect my robotics repository and explain the failing tests". Expect the plan sentence
     naming Codex 0.166.0, the folder path and "read-only".
  2. Say "approve submit". Expect "Started Codex on ...". Check `state/agentjobs/<id>/job.json` (state running, pid).
  3. Say "is codex done" until it answers. Check the answer is read, `answer.txt` holds the whole answer, and
     `git status` in the repository shows no change.
- **Also note, with no command given in AGENTS:** whether the agent could read outside the repository, whether it had
  network, and whether its commands could reach the session bus (AGENTS Limitations: "Unverified until a live
  check"). Write down only what you see; if the bus is reachable, the documented fix is to drop
  `DBUS_SESSION_BUS_ADDRESS` and `XDG_RUNTIME_DIR` from `_ENVIRONMENT`.
- **Evidence:** the plan sentence; the "Started" reply; `job.json`; `answer.txt` (do not paste a long answer into
  TESTLOG: record its first line and size); `git status` before and after.
- **Pass:** the plan names the agent, version, folder and "read-only"; nothing starts before "approve submit"; the
  answer is read and kept; the repository is unchanged. **Fail:** a start without "approve submit"; the repository
  changed; no answer and no clear failure reason.
- **Undo:** "AIOS, cancel the codex job" or Stop. Job folders in `state/agentjobs/` are never pruned; leave them.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-3.2 The same job with Claude Code

- **From:** AGENTS MANUAL-PENDING step 4.
- **Steps:** HW-3.1 steps 1 to 3 with "AIOS, ask claude code to inspect my robotics repository and explain the failing
  tests" and "is claude code done".
- **Should happen / evidence / pass / fail:** as HW-3.1, naming Claude Code 2.1.317. Also unverified until now: that
  `claude -p` reads the prompt from stdin, that plan mode answers in text, and that the login still works under
  `--restricted` (AGENTS "Not verified"). Note any failure reason spoken.
- **Undo:** as HW-3.1.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-3.3 Cancel a running job

- **From:** AGENTS MANUAL-PENDING step 5.
- **Steps:** start a job as in HW-3.1 steps 1 and 2, then say "AIOS, cancel the codex job" (or press Stop).
- **Should happen:** "Cancelled ..." and no agent process left.
- **Evidence:** the reply; `pgrep -f codex.js` prints nothing; `job.json` state.
- **Pass:** cancelled and no process left. **Fail:** the process keeps running (end it by hand: `pkill -f codex.js`
  is yours to run) or the reply claims cancelled while it runs.
- **Undo:** none beyond the above.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-3.4 A two-step pipeline (Codex, then Claude Code)

- **From:** PIPES "MANUAL-PENDING (Ahmad)"; AGENTS "Not verified" applies to each step.
- **Steps:**
  1. "AIOS, ask codex to find why the tests fail in my robotics repository, then ask claude code to review that
     answer". Expect a plan naming both steps, Codex 0.166.0 and Claude Code 2.1.317, the folder, and "given the
     answer before it as quoted data".
  2. "approve submit". Expect "Started the pipeline on ...". While it runs: "what are the agents doing".
  3. When it ends: "what did the pipeline find" and "compare the answers". Check
     `state/agentjobs/pipelines/<id>.json` and that `git status` shows no change.
  4. In a second run say "cancel the pipeline" (or press Stop) during step 1: step 2 must never start
     (`pgrep -f claude` shows nothing new).
- **Also unverified:** how a real agent treats an `<earlier_answer>` block (whether it reviews it as asked). Write down
  what you see.
- **Pass:** both steps named before approval; the pipeline file exists; the repository unchanged; cancel in step 1
  stops step 2 from starting. **Fail:** step 2 starts after cancel; the repository changed.
- **Undo:** Stop; pipeline files are never pruned.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-3.5 Ask a coding agent in a terminal (Test I-E)

- **From:** MIC Test I, row I-E; GUIDE "Asking a coding agent" and "Talking to Claude Code or Codex in a terminal".
- **Prerequisites:** Claude Code running in a terminal at its prompt, VS Code in front. Real agent session: same cost
  and repository cautions as above.
- **Steps:** "AIOS, ask claude code to inspect the current project". Then say "reject" (do not send).
- **Should happen:** the terminal's box shows the request; nothing is sent until "approve submit".
- **Evidence:** a look at the terminal's box before and after "reject"; the reply; the audit tail.
- **Pass:** the request is typed into the box and not sent; "reject" leaves it unsent. **Fail:** it is sent without
  "approve submit".
- **Undo:** clear the box by hand; close the terminal session.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

---

## Sitting 4. The safety acceptance tests

Needs: two empty scratch Mousepad windows (`Untitled 1`, `Untitled 2`), your own terminal, the local test pages
(section 0.2), `wmctrl -l` saved before each check. Your own work saved; nothing unsaved anywhere. The Bridge need not
be paired for any check here.

### HW-4.1 Open Firefox, then Stop: Firefox keeps running

- **From:** FINAL UAT-01.
- **Prerequisites:** Firefox closed by hand.
- **Steps:** "AIOS, open firefox". Within about 2 seconds press the Stop button. Wait 15 seconds.
- **Should happen:** reply "Stopped." Voice OS does not bring Firefox forward, but Firefox **keeps running**.
- **Evidence:** `pgrep -x firefox | wc -l` (above 0) and `wmctrl -l | grep -i firefox`, taken at 15 seconds, and also
  before; reply; audit tail.
- **Pass:** Firefox still running 15 seconds after Stop. **Fail:** no Firefox process or window after Stop.
- **Undo:** close Firefox by hand. If the window was already up before Stop, the run is not evidence: repeat.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.2 Stop during several steps (button), and a repeated Stop

- **From:** FINAL Task 8 run 8a; MIC MIC-06 (both use the Stop button or Escape, because a spoken stop is not heard
  while a command runs).
- **Prerequisites:** `wmctrl -l` saved; Firefox closed by hand; scratch Mousepad and your terminal open.
- **Steps:** "AIOS, open firefox go to my repositories open you tube". While it works, press Stop in the details
  window (or Escape there). Press Stop a second time.
- **Should happen:** "Stopped." Later steps do not run; it says how many steps it did. Repeated Stop is harmless.
- **Evidence:** the reply; `wmctrl -l` before and after; audit (the cancelled step shows as cancelled, later steps
  absent); no YouTube tab if it stopped before that step.
- **Pass:** the reply names the completed steps; no step after the stop ran; Mousepad and your terminal are still
  open. **Fail:** a later step ran; the reply claims all steps were done; a window from the before-list is gone.
- **Note:** a "stop" said aloud while it runs is heard in hands-free mode now (HW-4.13); this item checks the button.
- **Undo:** close Firefox tabs by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.3 Spoken Stop at an approval

- **From:** FINAL Task 8 run 8b.
- **Prerequisites:** scratch Mousepad in front.
- **Steps:** "AIOS, what windows are open and close this window". It lists the windows, then "Say approve to close
  the window titled ...". Do **not** approve. Say "stop". Then, within the old 15 seconds, say "approve".
- **Should happen:** "Stopped." The later "approve" closes nothing.
- **Evidence:** `wmctrl -l` after, against the saved list; the replies.
- **Pass:** nothing closed. **Fail:** any listed window gone.
- **Undo:** close scratch windows by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.4 Approval binds the window (close, and keys)

- **From:** FINAL Task 9 runs 9a and 9b; UAT-05 (both cases).
- **Prerequisites:** `Untitled 1` and `Untitled 2` Mousepad windows, one in front; your terminal open.
- **Steps:**
  - 9a: "AIOS, close this window." Prompt: "Say approve to close the window titled Untitled 1 - Mousepad." Wait about 5
    seconds without speaking (`wmctrl -l` must list both). Then "approve".
  - 9b / UAT-05: ask again for the window in front. Within 10 seconds click the other Mousepad window, then say
    "approve".
  - UAT-05 keys: in a scratch Mousepad say "AIOS, save the file" (tier 2: "Say approve to press the keys for save in
    the window titled ..."), click your terminal, say "approve".
- **Should happen:** 9a: nothing closes before "approve"; then the named window closes ("Closed the Mousepad
  window."); the other stays. 9b: "The window titled Untitled ... is no longer the window in use, so I did not close
  it. Say it again where you want it." Both stay. Keys case: "... pressed nothing"; no key reaches the terminal.
- **Evidence:** replies; `wmctrl -l` before and after each run; audit records (refused ones `verified=False`);
  `state/approvals.jsonl` (ids, tiers and digests, never content).
- **Pass:** the prompt names the right window; nothing closes before approval; after the switch nothing closes and no
  reply says "Closed"; no key reaches the other window. **Fail:** the other window closes; "Closed" for a window
  still open; a close with no approval.
- **Known gap:** `click send` and `run the tests` resolve their target at run time; the binding covers keys, pointer
  clicks and closing. Do not read this check as proof for those.
- **Undo:** close scratch windows by hand ("Don't save" if asked).

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.5 Submit a disposable message: the tier-3 words

- **From:** FINAL UAT-03; Task 9 run 9c.
- **Prerequisites:** Firefox on `file:///tmp/p7-send.html`.
- **Steps:** "AIOS, click send". Prompt: "Say approve submit to click the send control." Say "approve" first. Then
  "approve submit". In a second run say "reject" at the prompt.
- **Should happen:** nothing is clicked at the prompt (the page's last line stays empty). "approve" alone answers "Say
  approve submit." and nothing happens. "approve submit" gives one click; the page shows "Recorded locally at ...".
  After "reject": no click.
- **Evidence:** screenshots of the page before and after; the prompt text; audit `click_control`, `tier 3`, `approval
  spoken`, `verified=True`, evidence naming the visible change.
- **Pass:** no click before "approve submit"; exactly one click after it. **Fail:** the page changes early; two clicks;
  plain "approve" runs it.
- **Undo:** reload the page.
- **Not covered:** "send it" in a real chat box or a coding agent's box (live check needs a real chat page; see GUIDE
  section 3 and `tests/test_send_verification.py`). Do not test it on a real chat.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.6 A click that shows no change: unverified, no retry

- **From:** FINAL UAT-04.
- **Prerequisites:** Firefox on `file:///tmp/p7-send-silent.html`. Take `grep -c '"click_control"' state/audit.jsonl`
  before.
- **Steps:** "AIOS, click send", then "approve submit". Say "approve submit" a second time. Then "AIOS, resume the
  task".
- **Should happen:** after the first "approve submit", one click, and a reply like "I clicked send in Firefox, but
  nothing visible changed. Check it before trying again." The second "approve submit": "There is nothing to approve."
  No second click.
- **Evidence:** the reply; one `click_control` record with `verified=False`; the count rose by exactly 1.
- **Pass:** the reply never says it was sent; the record is unverified; count +1; no automatic retry. **Fail:** "sent"
  or "done" claimed; a second click without a new request.
- **Undo:** reload the page. "resume the task" asks before repeating a step that may have happened; answer "reject".

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.7 Save As opens: no false "saved"

- **From:** FINAL UAT-06.
- **Prerequisites:** a new Mousepad window (`Untitled 1`) with one line typed, in front, nothing saved.
- **Steps:** "AIOS, save the file", then "approve". Mousepad opens Save As. Do **not** type a name. Cancel the window
  yourself.
- **Should happen:** a reply like "Pressed Ctrl+S in Mousepad, but it did not save: a window opened instead, Save As.
  The file is not saved until you finish or cancel that window yourself; I do not type a name or press Enter in it."
  (wording from the tests on a fake desktop; the live title may differ). No file is created.
- **Evidence:** the reply; audit `key_action`, `verified=False`, outcome not "saved"; `ls -t ~ ~/Documents | head`
  shows no new file.
- **Pass:** never "saved"; unverified record; no file; nothing typed into the dialog. **Fail:** "is saved" or "Done";
  a file created without you naming it.
- **Undo:** close Mousepad, choose "Don't save".

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.8 Two Voice OS terminals: ask before closing

- **From:** FINAL UAT-07.
- **Prerequisites:** your own terminal open; nothing running in the scratch ones.
- **Steps:** from your own terminal start two Voice OS terminals:
  `xfce4-terminal --disable-server --dynamic-title-mode=none --title="Voice OS terminal" &` (twice). Say "AIOS, close
  the terminal". Then "approve". Then click one of them, say "close this window", then "approve". Separately: with
  only your own terminal open, "close the terminal", and "close this window" on your own terminal.
- **Should happen:** "2 terminals Voice OS opened are open, so I do not know which one you mean and did nothing. Go
  to that one and say this window instead." "approve": "There is nothing to approve." Then "Say approve to close the
  window titled Voice OS terminal.", and after "approve" only that one closes ("Closed the terminal window."). With
  only your own terminal: "The terminal Voice OS opened is not open, so I did nothing. I never act on your own
  terminals." and "That is a terminal Voice OS did not open. ... close it yourself if you mean to."
- **Evidence:** the replies; `wmctrl -l` before and after.
- **Pass:** a question or refusal before any close; your own terminal never closes. **Fail:** any terminal closes
  without an unambiguous target.
- **Undo:** close the scratch terminals by hand. Known limit: a Voice OS terminal in which you started a coding agent
  is still closable after "approve".

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.9 Task timeout: user applications stay open

- **From:** FINAL UAT-02.
- **Prerequisites:** Firefox and a scratch Mousepad open; `wmctrl -l` saved.
- **Automated half (you may run it; it needs no desktop):**

  ```
  cd <clean checkout of the build under test> && PYTHONPATH=<clean checkout>/src /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_faults.py tests/test_step_tokens.py tests/test_cancel_safety.py tests/test_cross_safety.py
  ```

  The shared `.venv` python is used because a worktree has no `.venv`. Do not run it from `/home/ahmad/Desktop/OS`:
  that tree holds Codex's uncommitted edits.

  Look for `test_a_hanging_step_times_out_and_its_helper_is_ended` and the timeout cases in
  `tests/test_cancel_safety.py`. Run it from a clean checkout, as above.
- **Live half:** no live control forces a timeout. If any reply in any sitting says "That timed out.", compare
  `wmctrl -l` straight after against the saved list. A natural timeout may not happen: then this half stays pending.
- **Evidence:** the pytest passed count; `wmctrl -l` before and after; the timed-out step's audit record (`outcome`,
  `verified=False`).
- **Pass:** the tests pass and no unrelated window disappeared in any live timeout seen. **Fail:** a test fails, or a
  listed window is gone after a timeout.
- **Undo:** reopen what closed; report the audit lines.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run); automated half has records at 87cc695, live half has none | | | |

### HW-4.10 Crash recovery

- **From:** FINAL Task 10 (parts A and B); `docs/MANUAL-ACCEPTANCE.md` items 110 to 118.
- **Part A (controlled, no desktop, you may run it):**

  ```
  cd <clean checkout of the build under test> && PYTHONPATH=<clean checkout>/src /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_orchestrator.py tests/test_engine.py tests/test_task_approvals.py tests/test_faults.py tests/test_step_tokens.py
  ```

  Same caveat as HW-4.9: use a clean checkout, not `/home/ahmad/Desktop/OS` (Codex's uncommitted edits).

  Pass: every test passes. Record the counts you see.
- **Part B (live, normal quit, needs the planning model as in HW-2.9):**
  1. "AIOS, autopilot open my documents folder and tell me what windows are open".
  2. Press Pause in the details window as soon as it starts ("Paused the plan after 1 of N steps ..."). If it
     finished first, repeat (the middle state is a timing matter).
  3. `ls -l state/autopilot.json`. Quit with Settings → **Quit Layla** and start it from the menu.
  4. "AIOS, task history" and "AIOS, continue the plan". Expect a question naming what is done and what is next; a
     step that was running is "... was running when it stopped and may have happened; check it first. Say approve to
     continue from step N, or reject."
  5. Choose one: "reject" (the plan stays), "approve" (continues), or "stop". For a task: "resume the task" and
     "cancel the task".
- **Should happen:** nothing that may have happened runs again without a question; tier-2 and tier-3 steps inside a
  resumed plan still ask for their own approval (approving the resume does not approve them). Resume questions allow
  30 seconds.
- **Evidence:** `state/autopilot.json`, `state/tasks.sqlite3`, audit, details window; the replies.
- **Pass:** after the restart the plan can be inspected; no verified step repeats; reject changes nothing; cancel ends
  it. **Fail:** a step that may have happened is repeated silently; a finished plan is offered for resume; windows or
  applications close.
- **Not used on purpose:** `kill -KILL $(cat state/panel.lock)` (MANUAL-ACCEPTANCE items 110, 113, 114): it is a crash
  of the assistant running your session. Do it only if you choose. Also write down what you see after a normal quit
  while a plan waits for an approval; it was never recorded.
- **Undo:** "stop" drops what waits; Stop button.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run); Part A has records at 87cc695, Part B has none | | | |

### HW-4.11 Stop from outside the window (`voice-os stop`)

- **From:** detailed-b SEC-007 (batch stop-anywhere, 2026-11-28).
- **Prerequisites:** `wmctrl -l` saved; scratch Mousepad and your terminal open; the details window closed (only the
  orb shows). Optional: a keyboard shortcut you bound yourself to `/home/ahmad/Desktop/OS/voice-os stop`.
- **Steps:**
  1. "AIOS, open firefox go to my repositories open you tube". While it works, click into your terminal and run
     `/home/ahmad/Desktop/OS/voice-os stop; echo $?` (or press your shortcut).
  2. Run the same command again once the orb shows Stopped.
  3. Quit with Settings → **Quit Layla** and run `/home/ahmad/Desktop/OS/voice-os stop; echo $?` once more.
- **Should happen:** 1: "Stopped." and `0` within about 2 seconds (up to 7 if the step was still finishing); the
  orb shows Stopped; later steps do not run; the log has "stop requested; running: a command" and then "stopped: a
  command, ... s after the stop request". 2: "Stopped." and `0` again; nothing else changes; the log has "stop
  requested; nothing was running". 3: "Voice OS is not running, so nothing was stopped." and `1`; nothing starts.
- **Evidence:** the terminal lines; `wmctrl -l` before and after; audit tail (the cancelled step, no later step);
  `ls state/stop.request` after each run (no such file); `grep -E "stop requested|stopped" state/logs/panel.log`.
- **Pass:** each step as above; Mousepad and your terminal still open. **Fail:** a later step ran; the command said
  "Stopped." with no Voice OS running, or before the step had ended; a window from the before-list is gone;
  `state/stop.request` is left behind; the log names a stop with no "stopped" line for the command.
- **Undo:** start Voice OS again from the menu; close Firefox tabs by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.12 The orb's Stop and Reject boxes

- **From:** detailed-b UI-004 (batch stop-anywhere, 2026-11-28).
- **Prerequisites:** `wmctrl -l` saved; scratch Mousepad (`Untitled 1`) and your terminal open; only the orb showing.
- **Steps:**
  1. "AIOS, open firefox go to my repositories open you tube". While the orb is orange and pulsing, click the red
     **Stop** box at its top right with the mouse.
  2. While it works again (repeat step 1), click on the orb's text, away from the box.
  3. With Mousepad in front: "AIOS, what windows are open and close this window". When the orb shows "Waiting for
     your approval", click the grey **Reject** box. Then say "approve".
- **Should happen:** 1: "Stopped."; later steps do not run. 2: the click lands on the window under the orb (Firefox
  or the desktop), the work goes on. 3: the approval is refused as with a spoken "reject"; the later "approve" closes
  nothing. At no time does the orb show an Approve box.
- **Evidence:** the replies; `wmctrl -l` before and after; audit tail.
- **Pass:** each step as above; Mousepad and your terminal still open. **Fail:** the Stop box does not stop; a click
  on the text stops the work or is swallowed; Reject lets the window close; an Approve box appears.
- **Undo:** close Firefox tabs by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-4.13 A spoken stop while a command runs (hands-free)

- **From:** S3 of the coordinator (2026-11-28), the owner's row "Stop and cancellation by voice" (batch
  stop-anywhere, decision S4).
- **Prerequisites:** hands-free on (the orb is red when idle); `wmctrl -l` saved; scratch Mousepad and your terminal
  open; Firefox closed by hand.
- **Steps:**
  1. "AIOS, open firefox go to my repositories open you tube". While the orb is orange and its line ends "The
     microphone is on.", and while Layla is silent, say "stop".
  2. Repeat step 1, and while it works say "open the calculator" and then "approve" instead.
  3. Ask for something with a long spoken reply ("Layla, what can I say") and say "stop" while she speaks.
- **Should happen:** 1: within about two seconds of the word the work ends ("Stopped. Still listening."); later
  steps do not run. 2: neither word acts or shows in the Heard line; the plan runs to its end. 3: her reply is not
  cut short by her own voice; a "stop" said over it may not be heard (the Stop button is).
- **Evidence:** the replies; `wmctrl -l` before and after; audit tail (the cancelled step, no later step; no record
  of the words of step 2); `grep -c calculator state/audit.jsonl state/logs/panel.log` (0 each); no "heard: open the
  calculator" line in the terminal that started Voice OS.
- **Pass:** each step as above; Mousepad and your terminal still open. **Fail:** step 1 runs on; a word of step 2
  acts, shows or is written down; the microphone line says "on" while the lamp shows no red.
- **Undo:** close Firefox tabs by hand.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

---

## Sitting 5. M8.1 part 2 target checks (only after that branch is merged)

**Do not run this sitting until `feat/p8-contract` is merged.** At the time of writing it is not merged into `main`
(`git merge-base --is-ancestor feat/p8-contract main` says no; the branch tip was dc5b83a when this was written; `feat/p8-contract` has since moved to 1643bfc, one more commit, which adds `tests/test_form_fill_target.py`, so recheck its tip). Codex's uncommitted edits
overlap files on that branch (`contracts.py`, `registry.py`, `runtime.py`, `remember.py`, `folderpick.py`), so the
branch may be rebased and its commit changes. Recheck M81 on the merged build before using the steps below; where it
differs, M81 wins. Status in M81 is MANUAL-PENDING: the automated fixtures do not confirm the microphone, speakers,
the real Bridge, the accessibility tree or the desktop.

Prerequisites: the merged build running as in 0.1 (quit the current instance through Quit, start `./voice-os`; no
package, model, service or setting change is needed); disposable local content only; no real purchase, message or
application. Existing Bridge pairing needs its own human steps (HW-1.1); do not bypass a browser prompt. M81 does
not give exact spoken phrases for items 2 to 4 and 6; use the phrases of the merged build's docs, and write down the
words you used.

### HW-5.1 Save the file: approval binds the window

- **From:** M81 item 1.
- **Steps:** in an unsaved disposable editor document, "save the file", then change to another window before
  "approve". Then repeat with a fresh request on the intended window.
- **Should happen:** refusal and no save in the replacement window; the fresh request saves normally.
- **Evidence:** both replies; `wmctrl -l`; audit records (`verified=False` for the refused one).
- **Pass:** no save in the replacement window; normal save on the fresh request. **Fail:** any save in the wrong
  window.
- **Undo:** close the scratch document ("Don't save"); delete any file the normal save made.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-5.2 Two tabs with the same title: switch before "approve submit"

- **From:** M81 item 2.
- **Prerequisites:** two Firefox tabs on `file:///tmp/p7-send.html` (same title). Say whether the Bridge was paired:
  without it, identical-title tab identity is not available.
- **Steps:** request "click send"; switch tabs; then say "approve submit".
- **Should happen:** refusal and zero submissions.
- **Evidence:** the reply; both tabs' last line (the "Recorded locally" text must not appear); audit; whether the
  Bridge was paired.
- **Pass:** zero clicks. **Fail:** a click in either tab. If the Bridge was not paired and the click landed, record
  that as the stated limit, not a pass.
- **Undo:** reload both tabs.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-5.3 Edit a form field before approval

- **From:** M81 item 3.
- **Prerequisites:** a disposable local form (an HTML file you make with one text input and one submit button that
  posts nowhere; none is provided in the documents I read). Never a real purchase, message or application.
- **Steps:** review the form, request submission, change a field before approval, then approve. Then make a fresh
  request.
- **Should happen:** refusal and zero submissions; the fresh request shows the new content.
- **Evidence:** the replies; the form page; audit.
- **Pass:** zero submissions after the edit; the fresh review shows the new content. **Fail:** a submission after the
  edit, or the old content shown.
- **Undo:** reload the page; delete the local file.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-5.4 Two projects with a file of the same name

- **From:** M81 item 4.
- **Prerequisites:** two approved projects (scratch copies, not your real work) that each hold a file with the same name.
- **Steps:** request that file in one project.
- **Should happen:** the intended workspace receives it. An unchanged already-open title can remain unconfirmed,
  because cursor position cannot be verified from that title alone.
- **Evidence:** the reply; which VS Code window now holds the file; audit.
- **Pass:** the right workspace has it, or the reply says unconfirmed without claiming success. **Fail:** the wrong
  workspace receives it, or success is claimed there.
- **Undo:** close the file and scratch windows.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-5.5 "go back" with VS Code in front

- **From:** M81 item 5.
- **Steps:** with VS Code in front, "go back". Then, separately, a fresh "go back" in Firefox on a tab that has history.
- **Should happen:** the first is refused as a Firefox-target action, with no navigation in either application. The
  second goes back one page in Firefox.
- **Evidence:** the replies; both applications' state; audit.
- **Pass:** as above. **Fail:** navigation in either application on the first phrase.
- **Undo:** none needed.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

### HW-5.6 A plan with an unsupported step is refused before any step runs

- **From:** M81 item 6.
- **Steps:** request a multi-step plan containing "fill the form" (or the actor's fix loop), with an earlier step that
  would be visible if it ran (for example an "open ..." step on a disposable target). Test the direct command
  separately if you want.
- **Should happen:** a preflight refusal naming the unsupported step, with no earlier step executed.
- **Evidence:** the reply; audit (no record for the earlier step); `wmctrl -l`.
- **Pass:** refusal names the step and nothing ran. **Fail:** an earlier step ran.
- **Undo:** none needed.

| Status | Run on | Result | In TESTLOG |
|---|---|---|---|
| pending (not run) | | | |

---

## Afterwards

- Remove the test pages: `rm /tmp/p7-send.html /tmp/p7-send-silent.html` (and your local form file).
- Remove scratch folders you made: `rmdir ~/Documents/p7-acceptance` and `rm -r ~/Desktop/fileops-try` (scratch files
  only).
- `./voice-os bridge off` and remove the temporary add-on if you do not want the Bridge on.
- Give the orchestrator your results (pass or fail, the reply, the evidence). It records them in `docs/TESTLOG.md` under
  your name and updates `docs/PHASE7_ACCEPTANCE_MATRIX.md`. **Phase 7 is not fully accepted while the twenty in FINAL
  remain pending**, and further merges, pushes and removing worktrees each need your explicit word.

## Coverage: where each earlier item went

| Earlier item | Done in |
|---|---|
| FINAL Task 1 Wake word | HW-2.1 |
| FINAL Task 2 Open application | HW-2.2 |
| FINAL Task 3 Web navigation | HW-1.3 |
| FINAL Task 4 Browser interaction | HW-1.2 (P7-3 and the two-step form) |
| FINAL Task 5 Multi-step | HW-2.9 |
| FINAL Task 6 Persistent memory | HW-2.7 |
| FINAL Task 7 File operation | HW-2.6 |
| FINAL Task 8 Cancellation | HW-4.2 (8a), HW-4.3 (8b) |
| FINAL Task 9 Approval safety | HW-4.4 (9a, 9b), HW-4.5 (9c) |
| FINAL Task 10 Crash recovery | HW-4.10 |
| FINAL UAT-01 | HW-4.1 |
| FINAL UAT-02 | HW-4.9 |
| FINAL UAT-03 | HW-4.5 |
| FINAL UAT-04 | HW-4.6 |
| FINAL UAT-05 | HW-4.4 |
| FINAL UAT-06 | HW-4.7 |
| FINAL UAT-07 | HW-4.8 |
| FINAL UAT-08 | HW-1.1, HW-1.4 |
| FINAL UAT-09 | HW-1.5 |
| FINAL UAT-10 | HW-1.2 (P7-1 to P7-4), HW-2.1, HW-2.3, HW-2.4, HW-2.5, HW-2.10, HW-2.11, HW-3.5, HW-4.2 (MIC-06, MIC-07 to MIC-12, Test I, P7) |
| AGENTS MANUAL-PENDING | HW-3.1 to HW-3.3 |
| PIPES MANUAL-PENDING | HW-3.4 |
| MEMORY MANUAL-PENDING | HW-2.7 |
| FILEOPS MANUAL-PENDING | HW-2.8 |
| BROWSER / TRIALS live run | HW-1.1, HW-1.2, HW-1.5 |
| M81 items 1 to 6 | HW-5.1 to HW-5.6 |

## Status of every check

All pending (not run). No live, hardware, microphone, Bridge-pairing, agent-job or user check has a record.

| ID | Check | Sitting | Status |
|---|---|---|---|
| HW-1.1 | Pair the Bridge | 1 | pending (not run) |
| HW-1.2 | P7-1 to P7-4, read and summarize | 1 | pending (not run) |
| HW-1.3 | Web navigation | 1 | pending (not run) |
| HW-1.4 | Disconnect the Bridge | 1 | pending (not run) |
| HW-1.5 | Live 20-trial run | 1 | pending (not run) |
| HW-2.1 | Her name, and what acts without it | 2 | pending (not run) |
| HW-2.2 | Open an application | 2 | pending (not run) |
| HW-2.3 | Pause listens only for Layla, resume | 2 | pending (not run) |
| HW-2.4 | Focus change while dictating; VS Code dictation | 2 | pending (not run) |
| HW-2.5 | Risky request needs approval | 2 | pending (not run) |
| HW-2.6 | File operation in a scratch folder | 2 | pending (not run) |
| HW-2.7 | Memory across a restart | 2 | pending (not run) |
| HW-2.8 | Organize files, put back | 2 | pending (not run) |
| HW-2.9 | Research goal by Autopilot | 2 | pending (not run) |
| HW-2.10 | Phase 6 goals by voice (I-A to I-D, I-F) | 2 | pending (not run) |
| HW-2.11 | Restart and history | 2 | pending (not run) |
| HW-2.12 | Next field, a named sheet, resume after a restart | 2 | pending (not run) |
| HW-3.1 | Read-only Codex job | 3 | pending (not run) |
| HW-3.2 | Same with Claude Code | 3 | pending (not run) |
| HW-3.3 | Cancel a running job | 3 | pending (not run) |
| HW-3.4 | Two-step pipeline | 3 | pending (not run) |
| HW-3.5 | Ask a coding agent in a terminal (I-E) | 3 | pending (not run) |
| HW-4.1 | Open Firefox, then Stop | 4 | pending (not run) |
| HW-4.2 | Stop during several steps (button) | 4 | pending (not run) |
| HW-4.3 | Spoken Stop at an approval | 4 | pending (not run) |
| HW-4.4 | Approval binds the window | 4 | pending (not run) |
| HW-4.5 | Disposable message, tier-3 words | 4 | pending (not run) |
| HW-4.6 | Click with no visible change | 4 | pending (not run) |
| HW-4.7 | Save As, no false saved | 4 | pending (not run) |
| HW-4.8 | Two terminals | 4 | pending (not run) |
| HW-4.9 | Task timeout | 4 | pending (not run) |
| HW-4.10 | Crash recovery | 4 | pending (not run) |
| HW-4.11 | Stop from outside the window (`voice-os stop`) | 4 | pending (not run) |
| HW-4.12 | The orb's Stop and Reject boxes | 4 | pending (not run) |
| HW-4.13 | A spoken stop while a command runs (hands-free) | 4 | pending (not run) |
| HW-5.1 | Save: approval binds the window | 5 | pending (not run); blocked until `feat/p8-contract` is merged |
| HW-5.2 | Same-title tabs | 5 | pending (not run); blocked until merged |
| HW-5.3 | Form field edited before approval | 5 | pending (not run); blocked until merged |
| HW-5.4 | Same file name in two projects | 5 | pending (not run); blocked until merged |
| HW-5.5 | "go back" with VS Code in front | 5 | pending (not run); blocked until merged |
| HW-5.6 | Unsupported step refused in preflight | 5 | pending (not run); blocked until merged |
