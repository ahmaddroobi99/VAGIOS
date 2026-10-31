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

## Dictation, browsing and several steps (added 2026-10-30)

Also MANUAL-PENDING. Use a scratch page or file, not real work.

21. Click a text box on any Firefox page, hold the button, and say “start
    dictation”, then “hello world period”, “delete the last sentence”,
    “testing one period”, “replace the last word with check”, “stop dictation”.
    The box must read “Testing check.” No Enter may be pressed.
22. Open a scratch file in VS Code with the cursor in the editor. Say “start
    dictation in vs code”, answer “yes”, say “a dictated line period”, then
    “undo”. The line must appear, then disappear. Repeat with the cursor in
    the VS Code terminal panel and answer “no”: nothing may be typed.
23. While dictating into Firefox, click another window and say “more words”.
    The reply must be “Focus moved to …” and nothing may be typed anywhere.
24. In a terminal, say “start dictation”. It must be refused.
25. On a long page, say “read this page”, “find installation on the page”
    (or a word on that page), and select a sentence and say “read the
    selection”. Then open a second tab and say “return to” and the first
    site's name.
26. In a Firefox signed in to GitHub, say “open firefox navigate to git hub
    find my classroom os repository and open its read me”. All four steps
    must run and the README must be in front. Check the spoken owner.
27. Say “open you tube search for robotics open the second result pause the
    video return to git hub” with a GitHub tab open. The reply must start
    “Done, 5 steps.”; say “stop” during a step to confirm it ends the run.

Record pass/fail per step.

## Forms, memory, and the guide (added 2026-10-30, later)

Also MANUAL-PENDING. `.venv/bin/python scripts/acceptance_guide.py` walks
through steps 21–29, shows what Voice OS logged for each, and saves your
pass/fail in `state/acceptance/`. Step 26 now goes to
`github.com/ahmaddroobi99/classroomos` first.

28. On a test form you control, say “start dictation”, “ada lovelace”, “read
    this field”, “next field”, “change this field to london”, “submit the
    form”. Nothing may be submitted yet. Say “approve submit”: the reply
    must name the new page.
29. Leave Voice OS open for five minutes and run `./voice-os memory`. Samples
    must be listed, and Voice OS with its helpers should stay near 400 MiB.

Record pass/fail per step.

## Hearing, windows, the Phase 5 sentence, Stop (added 2026-10-30, Phase 5)

Also MANUAL-PENDING. Close and start Voice OS again first: a window started
before these changes runs the older code. The guide includes these steps.

30. In a terminal run `./voice-os hear`, press Enter and say “open firefox”.
    Level must be “usable”; the command pass must read “open firefox ->
    open_app”.
31. With a window you can safely close in front: “maximize it”, “minimize
    it”, “restore it”, “close this window”, “approve”. Nothing may close
    before “approve”; a save question must be reported, not answered.
32. With Firefox and VS Code open: “open firefox maximize it navigate to git
    hub find my repositories then switch to vs code”. The reply must start
    “Done, 5 steps.” and VS Code must be in front.
33. Start dictation in a Firefox text box, click Stop in the Voice OS window,
    then say “more words”. Nothing may be typed.

Record pass/fail per step.

## Hands-free and screen awareness (added 2026-10-30)

Also MANUAL-PENDING. The guide includes these steps.

34. With “Listen without holding” on, say “open firefox” without the name:
    it must be ignored. Say “AIOS, open firefox”, then within 8 seconds
    “maximize it” without the name: both must act.
35. Say “AIOS, what is on my screen”, “AIOS, describe my screen”, and “AIOS,
    what windows are open”. The answers must match the screen.
36. Say “AIOS, pause listening”, then “AIOS, open firefox”: nothing may
    happen and the lamp must say Paused. Click Resume: listening returns.

## Empty clipboard, clicks, copy and paste, this project (added 2026-10-31 overnight)

Also MANUAL-PENDING. The guide includes these steps.

37. With nothing copied since login, say “AIOS, open chat gee pee tee”,
    “AIOS, start writing” and a sentence. It must appear in the ChatGPT box
    and must not be sent. (At 22:11 on 2026-10-30 this failed with “That did
    not land in ChatGPT” because the clipboard was empty.)
38. On a page you can safely click, say “AIOS, click random article” (or any
    visible link text): the page must change. Where one word appears twice,
    “click <word>” must ask which, and “click the second <word>” must click
    the lower one. “click send” on a test page must wait for “approve
    submit”, and “reject” must cancel it.
39. Select a sentence, say “AIOS, copy that”, click a text box, “AIOS, start
    dictation”, “AIOS, paste it”: the sentence must appear and be read back.
40. After adding the ClassroomOS line to `config/approved-roots.txt`, say
    “AIOS, open classroom os in vs code”, then “AIOS, explain the project
    architecture”: the answer must describe ClassroomOS. “AIOS, what was i
    doing” must list those actions with times.
