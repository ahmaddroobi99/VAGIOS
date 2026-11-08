# Phase 7 browser navigation trials

**Status: the simulated run passed (Automatically tested). The live run has not been run (Blocked or pending). No live test, Firefox Bridge pairing test or user test has a record.**

The benchmark has 20 trials of "open the Nth result". It has two modes. The simulated mode uses fakes and knows the truth for each trial. The live mode drives the real Firefox on Ahmad's desktop. Only the simulated mode has been run.

## 1. What the benchmark is

- Script: `scripts/browser_trials.py`. Tests: `tests/test_browser_trials.py` (20 scripted trials, one unit test over all of them). Both were added in commit c0ce2ba and have no later change (`git log --oneline -3 -- scripts/browser_trials.py tests/test_browser_trials.py`).
- A trial plays one kind of page that Firefox can open after "open the Nth result", and knows whether the page that opened is the result that was picked (`truth`).
- A trial is correct when the reply agrees with the truth: the reply starts "Opened" exactly when the truth is true.
- A false success is a reply of "Opened ..." on a wrong page.
- Verified success is a reply of "Opened ..." whose audit record has `verified` set, counted over the trials whose truth is true.

The 20 trials (14 should succeed, 6 should not):

| Group | Trials | Truth |
|---|---|---|
| Ordinary page, bridge reads the page | first, second, first again, second again | succeed |
| Document named by its file (PDF) | 2 | succeed |
| Redirect or address variant | language page, mobile site, http to https with trailing slash | succeed |
| Results move before the click | ordinary page, document | succeed |
| No add-on, OCR reads the results | first, second, third | succeed |
| Wrong page | ad opens instead, mirror with the same title, robot check, different document, no-add-on wrong page | must not claim success |
| Link disappears before the click | 1 | must not claim success |

## 2. Simulated run

### 2.1 What I checked before running it

I read `scripts/browser_trials.py`, `tests/test_browser_trials.py` and the fakes it imports (`tests/test_bridge_results.py`, `tests/test_controls.py`, `tests/test_m1.py`, `tests/test_webresults.py`).

- In `main()`, without `--live` the only branch taken is `simulated()`. The functions that touch the real desktop (`live()`, `_with_bridge()`, `build_actor`, `bridge.start`) are called only from the `--live` branch.
- `simulated()` calls `run_all()` from the tests. Each trial builds a fake desktop (`ClickDesk`, or `_OcrDesk` for the OCR trials) and a fake screen, and an `Actor` over them. The `Actor` writes its audit log to a new temporary folder.
- `--live` without `--yes-drive-my-desktop` prints a message and returns exit code 2. The mode flags are mutually exclusive and one is required.
- The only file the script writes is a JSON record in `state/acceptance/` of the repository it runs from (here the worktree, where `state/` is not tracked by git).
- Run check: I ran the script once under a Python audit hook (`sys.addaudithook`) that logged every `subprocess.*`, `socket.*`, `os.system`, `os.exec*`, `os.spawn*`, `os.posix_spawn`, `os.fork`, `webbrowser` and `ctypes.dlopen` event. Result: 0 subprocess events, 0 socket events, 0 other process events, and 2 `ctypes.dlopen(None)` events (loading the C library for the interpreter, not a program). So it started no browser, touched no window, opened no socket and ran no external program.

That guarded run was itself a full run of the same script, so it wrote a record too (`browser-trials-simulated-20261108-163531.json`, same result). The run below is the plain command.

### 2.2 Command and result

Working directory: `/home/ahmad/Desktop/OS/.claude/worktrees/p7-docs`.

```
PYTHONPATH=/home/ahmad/Desktop/OS/.claude/worktrees/p7-docs/src:/home/ahmad/Desktop/OS/.claude/worktrees/p7-docs \
  /home/ahmad/Desktop/OS/.venv/bin/python scripts/browser_trials.py --simulated
```

Time (`date -Is`, taken just before the run): 2026-11-08T16:35:37-07:00. Exit code 0. Record: `state/acceptance/browser-trials-simulated-20261108-163540.json` (in the worktree, not tracked by git).

| Figure | Value | Source |
|---|---|---|
| Trials | 20 | script summary |
| Correct | 20 of 20 | script summary |
| Verified successes | 14 of 14 trials that should succeed (rate 1.0) | summary; I counted claimed and verified in the record: 14 and 14 |
| False successes | 0 | summary and record |
| Fallbacks (OCR read the results) | 4 of 20 (rate 0.2) | the four "no add-on" trials, record |
| Retries | 0 | summary and record |
| Latency median | 0.004 s | summary |
| Latency p95 | 0.306 s | summary |
| Latency max | 0.306 s | summary |

Per-trial times in this run: 0.002 to 0.007 s for 13 trials; 0.304 to 0.306 s for the 7 trials that waited (the three document trials, the ad, the robot check, the different document and the no-add-on wrong page). I take the wait to be the page-settle wait in the pick path, which the test shortens. The test sets the settle wait to 0.2 s. These are the logic's time on fakes. They say nothing about a real browser's latency.

Replies in the 6 trials that must not claim success: "A different page opened: Sponsored offer."; "A page opened, Kalman filter - Wikipedia, but I cannot confirm it is the result I picked ..."; "Kalman Filter Tutorial asks for a robot check, which I do not answer ..."; "A document opened, titled other.pdf. Neither its title nor its address confirms it is the one I picked."; "Kalman filter - Wikipedia is no longer on the page, so I did not click. Say read the results."; and "A different page opened: Sponsored offer." (the OCR trial).

### 2.3 Earlier recorded runs (same code)

| Run | Result | Source |
|---|---|---|
| c0ce2ba | 20/20 correct, verified 14/14, 0 false successes, fallback 0.2, 0 retries, median 0.006 s, p95 0.306 s, max 0.308 s | `docs/TESTLOG.md`, section "2026-11-06 21:15-23:00 MST" |
| dbde9cb, 22:32 | 20/20 correct, 0 false successes, fallback 0.2, median 0.006 s, p95 0.308 s, max 0.327 s | `docs/TESTLOG.md`; `docs/PHASE7_FINAL_REPORT.md` section 4 |

Latency differs between runs by a few milliseconds. Counts are the same in all three.

### 2.4 What this shows and does not show

- It shows that, for the 20 scripted page kinds, the verifier's decision agreed with the known truth, and no wrong page was reported as opened.
- It does not show how often a real Firefox produces these cases. The 20 trials are chosen by hand. The 6 "must not succeed" cases are 30% of the set, which is not a real-world rate.
- It does not measure real latency, real DuckDuckGo results, the real add-on or real OCR.

## 3. Live run (Pending, not run)

**Status: pending. Not run. No record exists.** The live run takes the keyboard and mouse for several minutes and needs the Firefox Bridge add-on paired. The Bridge has not been paired in any record I read (`docs/PHASE7_FINAL_REPORT.md` sections 6 and 7; `docs/phase7/browser.md`).

What each live trial does (from `scripts/browser_trials.py`): says "search the web for <query>", waits 2 s, says "open the <first|second|third> result", records the reply, the time, the audit record's `verified` flag, the evidence, the result picked and whether OCR was the fallback, then waits 3 s and reads the page again (the add-on's report when paired, else the window title). The 20 queries and result positions are in `QUERIES` in the script. For trials without the add-on, whether a success was false needs a person to look at the window title and the result picked in the record.

### Procedure (Ahmad runs it)

Pairing first. These steps come from `browser-extension/voice-os-bridge/README.md`. Installing the add-on is Ahmad's decision.

1. `./voice-os bridge on` (the listener opens on 127.0.0.1:47863 from the next start of Voice OS).
2. `./voice-os bridge pair` prints the pairing line (port and token). Keep it private.
3. In Firefox open `about:debugging#/runtime/this-firefox`, choose "Load Temporary Add-on...", and pick `browser-extension/voice-os-bridge/manifest.json`.
4. Open the add-on's options (`about:addons`, Voice OS Bridge, Preferences), paste the line, Save.
5. Pairing check by voice, with the Voice OS window running: tests P7-1 to P7-4 in `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` (open the second result; open a PDF result; read this page; click star this repository). Their pass condition is in that file. They are pending.
6. Quit the Voice OS window before the benchmark. The live script opens the Bridge port itself and the window would hold it.

Then the live run, with the keyboard and mouse left alone:

```
cd /home/ahmad/Desktop/OS && .venv/bin/python scripts/browser_trials.py --live --yes-drive-my-desktop
```

`--trials N` (default 20, at most 20) shortens it. The record goes to `state/acceptance/browser-trials-live-<time>.json`. If the add-on does not connect within 25 s the script says so and reads pages by OCR; such a run is not a Bridge run.

### Pass criteria to apply to the record

These are not set in the code. The only rule in the code is the simulated unit test: no false success, and verified success at least 0.95. I suggest the same two rules for the live run, plus a person's check of every "Opened ..." reply against the window shown. Ahmad may set others.

| Item | Result |
|---|---|
| Bridge paired | pending |
| P7-1 to P7-4 | pending |
| Live 20-trial run | pending, not run |
| Live verified success, false successes, latency, fallbacks, retries | no figures exist |
| User acceptance | pending |

The last live figures for result picking are Phase 6's (pick by meaning, median 14.4 s over six trials, per `docs/phase7/browser.md`). They are not Phase 7 Bridge figures.
