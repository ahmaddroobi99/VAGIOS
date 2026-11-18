# AIOS General OS RC1 — human acceptance checklist

**For:** Ahmad, at the machine. **Branch:** `feat/aios-general-os`. Every step below is **MANUAL-PENDING** until you
run it; nothing here was run live by an agent, and a passing automated test is not a live pass. Record each result
as PASS or FAIL with one line of what happened, in a new file `docs/log.d/<date>-rc1-acceptance.testlog.md`.

## 0. Before you start (once)

1. Back up the state Voice OS keeps (schema upgrades are one-way):
   `cp -a ~/Desktop/OS/state/tasks.sqlite3 ~/Desktop/OS/state/context.sqlite3 ~/Desktop/OS/state/settings.json /tmp/rc1-backup/`.
2. Run the RC1 build, one instance only: stop the running Voice OS (its window's Quit, or `kill -TERM <pid>`), then
   from the RC1 worktree `./voice-os` (or, after a merge you approve, from the main checkout). Keep hands-free **off**
   until section 1 says otherwise.
3. Use throwaway windows, files, pages and a scratch folder; never real work. Volume low.
4. Rolling back at any point: [RC1 rollback](RC1_ROLLBACK.md).

## 1. Microphone and hands-free (Ahmad's RC1 point 28)

| # | Do | Pass when |
|---|---|---|
| 1.1 | Sitting 2 of [HARDWARE_ACCEPTANCE_CHECKLIST](../HARDWARE_ACCEPTANCE_CHECKLIST.md) (MIC-06 to MIC-12; `scripts/acceptance_guide.py` walks it) | each check's own pass line |
| 1.2 | I-1's four live checks (PR #63's testlog, [I1_CLOUD_DISCLOSURE](../gios/phase-c/I1_CLOUD_DISCLOSURE.md)) | a cloud send always asks, naming the provider |
| 1.3 | I-5 §5 steps 1–2 ([I5_DICTATION_COMMANDS](../gios/phase-c/I5_DICTATION_COMMANDS.md)): "cancel the task" and "long task …" said while dictating | the words are typed; no task is cancelled or started |
| 1.4 | Only then, hands-free on ("Layla, hands free on"): I-5 §5 step 3 and five ordinary commands without her name | commands below tier 3 act; a tier-3 request still needs her name or the button |
| 1.5 | Hands-free on, Mousepad: "Layla, start writing", then "pause writing"; say "minimize this window" without her name; then "resume writing" | while paused, nothing acts without her name; "resume writing" resumes; "Layla, minimize this window" still acts |

## 2. Firefox Bridge and browsing (point 29)

| # | Do | Pass when |
|---|---|---|
| 2.1 | Sitting 1 of the hardware checklist (pairing, then the browser checks) | each check's pass line; `voice-os bridge status` reports the pairing |
| 2.2 | I-3 §5 step 2: two tabs, "close this tab" | "Say approve to Close this tab."; approve closes it |
| 2.3 | I-3 §5 step 3: a page with a "Close" button under the pointer, "click here" | refused, with "Say click close; I will ask for approve." |

## 3. Desktop settings and the editor, with read-back (point 30)

| # | Do | Pass when |
|---|---|---|
| 3.1 | "what is my keyboard layout", "what is my screen brightness", "is night light on", "what is my default browser" | the answers match the Settings app (expected: us, 100 percent, none, Firefox) |
| 3.2 | "turn on do not disturb", approve; run `notify-send hi`; then "undo the system setting", approve | the preview names old and new value; the notification is held; undo restores it |
| 3.3 | "set the cursor size to thirty two", approve; open a new window; then undo | the pointer is bigger in the new window; undo restores the old size |
| 3.4 | VS Code with a scratch folder: "list my editor extensions", "describe extension python", "show the settings of extension python" | the lists match VS Code's Extensions view |
| 3.5 | "show the page of extension python"; "show the editor settings" | the extension's page opens; the settings editor opens, in the window you were using |
| 3.6 | Copy `~/.config/Code/User/settings.json` aside. "set editor setting <a declared on/off setting> to off", approve; then "undo the editor setting", approve; `cmp` the file with the copy | the preview names key, old and new value; after undo the file is byte-for-byte the copy |

## 4. Approvals, denials and cancellation (point 31)

| # | Do | Pass when |
|---|---|---|
| 4.1 | I-3 §5 step 1: Mousepad with a changed file, "click save"; say "reject"; again, say "approve" | reject: nothing saved; approve: saved |
| 4.2 | I-4 §5 steps 1–2 ([I4_PROJECT_BINDING](../gios/phase-c/I4_PROJECT_BINDING.md)) | "propose a fix" with the other project in view proposes nothing and asks nothing |
| 4.3 | I-9 §5 steps 1–3 ([I9_PLANNED_STEPS](../gios/phase-c/I9_PLANNED_STEPS.md)) | planned steps run as their own capability; nothing is typed into a box during the fix job |
| 4.4 | Sitting 4 of the hardware checklist (the safety acceptance tests, with Stop) | each pass line; spoken Stop ends the last side effect within about half a second |
| 4.5 | I-3 §5 step 4: dictating in a text box, "undo" | nothing is undone; the reply says to stop dictation first |

## 5. Files: undo and recovery (point 32)

| # | Do | Pass when |
|---|---|---|
| 5.1 | Five scratch notes on one topic in an approved folder: "organize my <topic> notes", approve; "what did you do with my files"; then "put everything back", approve | the preview lists each move; every file returns to its place; `ls -la` before and after match |
| 5.2 | The same with fifty scratch files, "stop" midway; then "put everything back" | nothing half-moved remains after put back |
| 5.3 | Kill Voice OS during a long file plan (`kill -9`), start it again, "what failed" | the interrupted plan is reported; put back restores |

## 6. Two-hour stability, and Stop never closes your apps (points 33, 34)

| # | Do | Pass when |
|---|---|---|
| 6.1 | Leave the RC1 build running two hours with Firefox and VS Code open, using it now and then; note `voice-os memory` at start, 1 h, 2 h | no crash, no error in `state/logs/panel.log`; resident memory does not keep rising |
| 6.2 | During 6.1, start three tasks and stop each ("stop", the Stop button, "cancel the task") | only the task's own work stops; Firefox, VS Code, terminals and other apps stay open |
| 6.3 | `voice-os console` during 6.1 | the Live page shows each command as voice → action → effect within a second; Ctrl+C prints "The console stopped." |

## 7. The new surfaces: console, Studio, Theater (how they look and feel)

| # | Do | Pass when |
|---|---|---|
| 7.1 | `./voice-os console` | your browser opens the Live page; Pause, then Resume shows the "new while paused" banner; Dashboard and Capabilities read well |
| 7.2 | Say "open the console" (RC1 build running) | the page opens, the reply names the port, the step is verified |
| 7.3 | Console → System Design Studio: analyse `~/Desktop/OS` with 8 versions; move the timeline; open each diagram tab; diff two versions | the architecture reads as the project's real parts; diagrams pan and zoom; the diff shows what changed |
| 7.4 | "Watch this version" on two versions; watch 10 minutes at 1×, then the rest at 60× | the room, the desk and the movie-OS screen play smoothly; files and code are the project's own at that version; the episode appears under Memories |
| 7.5 | `./voice-os studio ~/Desktop/OS --history 8` and `./voice-os theater --project-slug <slug> --persona staff` | the HTML report and the player open from `state/` and work offline |

## 8. After the sittings

- Every FAIL becomes an issue with its steps; RC1 is not ready while a mandatory step (sections 1–6) fails.
- Restore your own settings if any step changed them (sections 3 and 6 undo their own changes).
- Hands-free back to the way you want it.
