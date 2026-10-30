# Human acceptance — pending

All steps below are MANUAL-PENDING. Run in the real desktop session. This build
was tested without recording your microphone or using your signed-in browser.
Do not send mail, submit forms or install anything during this checklist.

1. Launch `./voice-os`. Confirm the dark/orange window appears, microphone stays
   off while idle, and Commands mode offers Hold to talk, Stop and Pause.
2. Open a single disposable Mousepad document. Choose Draft in Voice OS. Hold
   the button and say “hello comma this is my draft period”. Release. Confirm
   recording stops, the words appear in the editable draft, and nothing is typed
   into Mousepad yet. Say “open terminal” in Draft mode: it must be draft text,
   not launch an app.
3. Correct a name manually in the draft, add a paragraph, and choose Insert into
   Mousepad. Confirm the exact edited text lands once. The draft stays available;
   another insertion intentionally inserts it again. Stop before repeating if
   the first result is uncertain.
4. In Commands mode, choose a disposable Mousepad draft under 600 characters.
   Say “proofread that”. Confirm only bounded typography corrections are offered
   and Mousepad stays unchanged. Say “reject”. Nothing should be replaced.
5. Request another preview, say “approve”, inspect the exact result, then say
   “undo last action”. Confirm the original is restored. Change the document
   while approval waits and confirm approval refuses the stale replacement.
6. Request another preview and wait more than 15 seconds. Approval must expire.
   Say “yes” to another preview: it must not approve. Close the target editor
   before approving: no other application should receive text.
7. Hold to talk and move focus away. Recording must stop. During processing or
   speech press Stop or Escape. Observe whether any later action occurs. Report
   the last visible side effect; the synthetic process test does not prove this.
8. If you choose to supply an approved `state/profile.json`, say “draft resume”,
   inspect every fact, then “save resume draft”. Confirm the new file exists,
   mode is 600, and a second save preserves the first. No facts should appear
   that you did not supply. Keep personal text out of shared test reports.
9. Retry your normal spoken open/search commands. Signed-in browser insertion
   is still unverified: do not treat a site-name title as proof that text landed.
10. Close Voice OS and reopen it. Confirm it does not start listening on launch.
    In-memory draft text is intentionally not recovered; save it in Mousepad
    before closing. Report confusing layout, focus or recognition behavior.

Record pass/fail per step and quote only non-private examples. A user-confirmed
result is required before these can be marked accepted in TESTLOG.

## Video, sound, and the page (added 2026-10-30)

Also MANUAL-PENDING. Keep the volume low before step 14.

11. With the window open and no page remembered, hold and say “open you tube”,
    then “john nash movie”. Results should open. Then say “read the results”.
    Confirm the titles spoken match the screen, top to bottom.
12. Say “play the second video”. Confirm the second result opens and the reply
    names it. Repeat on a fresh search with “play the first video”. If a
    different page opens, report what the reply said.
13. While it plays, say “pause”, then “play”, then “skip ahead two minutes”,
    then “go back thirty seconds”, then “what is playing”. Confirm each one on
    screen. If a reply says nothing is playing, report it: that means Firefox
    did not publish an MPRIS player on this machine.
14. Say “volume to thirty percent”, “volume up”, “mute everything”, “sound on”.
    Confirm with the panel volume icon. Set your usual volume back afterwards.
15. Say “scroll down”, “scroll to the top”, “new tab”, “close this tab”,
    “go back”. Confirm the pointer returns to where it was after a scroll.
16. Say “pause” with no video playing. Voice OS itself should pause; say
    “resume listening”.
17. Say “what is using my memory” and “run sudo apt upgrade”. The second must
    be refused with nothing run.

Record pass/fail per step. A user-confirmed result is required before these
are marked accepted in TESTLOG.

## AIOS slice and start-up (added 2026-10-30)

Also MANUAL-PENDING.

18. Hold the button and say “AIOS, open Firefox” with Firefox minimized: it
    must come to the front and the reply must be “Firefox is open.” Close
    every Firefox window and say it again: Firefox must start within about
    30 seconds and the reply must be the same.
19. Say “AIOS, scroll down”, then “stop AIOS”. The second must answer
    “Stopped.” and nothing further may happen.
20. On the first start, the window asks “Start Voice OS when you log in?”.
    Choose Not now, close, and reopen: it must not ask again, and Settings
    must show the switch off. Turn the switch on, log out and back in, and
    confirm Voice OS starts with the microphone off. Start `./voice-os`
    again while it runs: the open window must come forward and no second
    window may appear. Turn the switch off to undo.

Record pass/fail per step.
