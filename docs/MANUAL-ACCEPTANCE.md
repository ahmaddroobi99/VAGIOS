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

## Integration branch `integrate/voice-to-action` (added 2026-11-02)

Also MANUAL-PENDING, every step. These are the untested-live steps of the eight slices and of their reviews,
without duplicates, grouped by area. Each phrase was planned against the code at 663e4fa with a probe that runs
nothing. None of these steps has been tried on the real desktop, typed or spoken. docs/ACCEPTANCE_REPORT.md says
what each area had before.

### Before you start

- **Which code.** Until the branch lands on `main` (your approval), the applications menu starts the old code: its
  entry runs `/home/ahmad/Desktop/OS/voice-os`. To test the branch, start the test build of 663e4fa (started for
  you on 2026-11-02 at 20:04) with `./voice-os` in its own folder, from an Xfce Terminal. Wherever a step says
  “from the menu”, do that instead. Paths below are relative to that folder; it keeps its own `state/`.
- **One Voice OS at a time.** Quit any other copy first (Settings › Quit Voice OS). Each folder keeps its own lock
  file, so a second copy would start and listen too.
- **Not from VS Code.** Do not start Voice OS from VS Code's terminal unless a step says so: AppArmor there blocks
  the player checks.
- **The approved project.** `config/approved-roots.txt` gives the name voice-os to “.”, the folder Voice OS runs
  from. In the test build that is the build's folder, not `/home/ahmad/Desktop/OS`. A step that needs the project
  in view then needs VS Code open on that folder (or on ClassroomOS); otherwise Voice OS says the project is not
  approved. After landing, the OS folder is the root again.
- **The orb.** The big window is now the details window, hidden at start. A small orb under the window in use
  shows what was heard and the reply. Say `show the details`, or right-click the orb, to see the details window:
  its Heard line, Stop, Pause, Resume and Settings. Holding Space records one command only while the details
  window is shown and has the keyboard. A left click on the orb turns listening on or off.
- **The name.** Phrases are written without it. With hands-free on, start each with “AIOS” unless the step says
  otherwise. For 8 seconds after a reply any words count; after that, until 30 seconds of quiet, only commands do.
- **Safety.** Use throwaway files, windows and pages. Submit, send, buy or install nothing unless the step says so.
- **Results.** `scripts/acceptance_guide.py` does not know steps 41–121. Each step ends with a Result line: write
  pass, fail or not run, the date, and what you saw. Quote nothing private. A result counts only when you confirm
  it.

### What changed for steps 1–40 and MIC-06–12

- The old window's buttons are in the details window now (steps 1, 7, 20, 33 and 36, and Resume in MIC-10): show
  it first. The question “Start Voice OS when you log in?” (step 20) is asked there.
- Words that are not for Voice OS show only in the details window's Heard line, not on the orb (MIC-07).
- Starting Voice OS again while it runs opens the details window (step 20, MIC-12).
- `undo` outside dictation now presses Ctrl+Z, after `approve`. During dictation (step 22) it still takes back the
  last dictated words.
- `click two`, `click twelve` and other “click <number>” phrases click a number shown by `show numbers`.
  `click number two` still opens the second result while no numbers are shown.
- `press enter` now presses Enter once, after `approve submit`, and never in a terminal. Before, it was always
  refused.
- `where am i`, `save the file`, `select all`, `zoom in`, `show desktop` and `take a screenshot` were dictation.
  They are commands now.
- `open calculator`, `open gimp` and other apps on the menu open now. An unknown `open <name>` can search the web
  and open the result whose address names it.

### Microphone and hands-free

41. **MIC-06–12 on this build.** Show the details window (MIC-10 ends with a click on Resume), then run
    `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12` and follow it.
    Expect what the guide says for each step.

    Result:

42. **Names the small model does not know.** Say each phrase and check what was heard: the orb's first line, or
    `what did you hear`. Started from a terminal, Voice OS also prints `heard free: …` there when the free pass
    was used.
    - `open reddit`, then `open lichess`: both must act. Reddit opens; then a DuckDuckGo search for lichess
      (step 85).
    - `click twelve` with no numbers shown: heard as said, not as a grammar phrase such as “click help”. The reply
      is “No numbers are showing. Say show numbers first.”
    - `what's my screen resolution`, `is git installed` and `which ports are open`: each heard as said and
      answered.

    Result:

43. **Hands-free: sounds like the name, then an open.** Hands-free on, after 30 seconds of quiet. Say
    `and I open the calculator` without the name: nothing may start, and the details window's Heard line marks the
    words as not for Voice OS. Say “AIOS, open the calculator”: MATE Calculator opens, and its audit record is
    verified. Say `and I go to Amazon`: ignored. Say “AIOS, go to Amazon”: amazon.com opens.

    Result:

44. **Hands-free: everyday sentences in a conversation.** Say “AIOS, open YouTube” and wait for the reply. Let 10
    seconds pass (the first 8 seconds after a reply take any words). Then, within 30 seconds of the reply, say
    `so I go to Paris tomorrow` and `now go to the office`. Both must be ignored: no DuckDuckGo tab, no
    LibreOffice. Then say `open lichess`, verb first: it acts.

    Result:

45. **Did you mean, typed.** In a terminal in the build's folder, run `./voice-os run --dry-run "scroll town"`.
    The reply starts “I heard 'scroll town' as 'scroll down'.”, then the dry-run preview; nothing moves. With a
    long page open in Firefox, run `./voice-os run "scroll town"`: the page scrolls down, and the reply is “I
    heard 'scroll town' as 'scroll down'. Scrolled down.” Then run `./voice-os run "clothes this tab"`: “Did you
    mean close this tab? Say yes or no.”, and no tab closes. Each run is a new process, so answer by voice in
    step 46.

    Result:

46. **Did you mean, by voice.** Say a short command until it is misheard as words that name nothing (in the
    evaluation, “pause” was heard as “pass”). Expect “Did you mean <command>? Say yes or no.”, and in the details
    window the next-step line “Say yes to <command>, or no.” Say `yes`: the command runs, and one that needs
    approve still asks for it. Repeat and say `no`: “Nothing ran. Say the command again.” Repeat, wait 25
    seconds, then say `yes`: “That question expired. Say the command again.”

    Result:

47. **Did you mean, hands-free.** Say “AIOS” and a misheard short command. After the question, say `yes` without
    the name within 20 seconds: the command runs.

    Result:

48. **No guess while dictating or on results.** With the cursor in a scratch file in VS Code, say
    `start dictation in vs code`, answer `yes`, then say `scroll town`: it is typed as text, with no question.
    Say `stop dictation`. Then say `search you tube for cats`, and on the results page a misheard two-word phrase:
    it is searched as a topic, with no “Did you mean”.

    Result:

49. **The microphone dot.** Hands-free on. With a throwaway window in front, say `close this window`. While the
    approval waits (purple orb), the orb must show a red dot: the microphone is still on. Say `reject`: the window
    stays.

    Result:

50. **Voice evaluation of the integrated code** (synthetic voices; no microphone; nothing is played). With the
    laptop otherwise idle, run `.venv/bin/python scripts/voice_eval.py 2 --fuzzy`. On 2026-11-02 it took about 12
    minutes and about 460 MB at its peak. Compare with that run (the understand slice at c824948, before the other
    slices merged): commands 353/364; fuzzy commands 97.0% before, 97.0% counting only what runs unasked, 97.5%
    with a yes; wrong suggestions 0; false corrections 0 in 144 readings of 36 ordinary sentences. Report any
    wrong suggestion or false correction: the merged slices' phrases are now in the list it compares with.

    Result:

### Desktop keys, pointer and numbers

51. **VS Code keys.** With a scratch file open in VS Code, say `focus explorer`, `toggle the sidebar`,
    `show the output` (Ctrl+K Ctrl+H opens the Output panel), `next editor` (the title changes), `go to tab two`,
    `zoom in twice`, then `reset the zoom`. Ctrl+Numpad0 is sent as the keypad 0: try it with Num Lock on and off.
    Say `go to line forty two`: the box opens, nothing is typed, and the reply says to type the number yourself.
    Say `split the editor`: the editor splits down. Say `press control c`: refused, nothing pressed. Say
    `save the file`, then `approve`. Each reply names the keys, as in “Pressed Ctrl+Shift+E in VS Code: explorer.”

    Result:

52. **Firefox keys.** Say `go to tab three` (the title changes; the step is verified), `show the history` (the
    sidebar opens), `zoom in`, `press escape` and `open a private window` (a new window comes to the front; close
    it yourself).

    Result:

53. **File manager.** In Thunar, say `show hidden files`, `go up a folder` (the title changes) and `list view`.
    Select a throwaway file and say `press the delete key`, then `approve`: the reply refuses and the file stays.
    Point at a `.desktop` file, first at its name and then at its icon, and say `click here`: refused both times.

    Result:

54. **Xfce Terminal.** Say `zoom in` and `scroll up three times` (Shift+PageUp). Say `press control c`: refused.
    Say `press enter`, then `approve submit`: refused, nothing sent. Say `press alt f four`, then `approve`:
    refused, and the terminal stays open.

    Result:

55. **Desktop shortcuts.** Say `switch window` (another window comes to the front; verified) and `next workspace`
    (with 2 or more workspaces; the workspace number changes). Say `show desktop`, `open the application menu` and
    `take a screenshot`, and note for each whether the lamp shows Done (green) or Not confirmed (orange). Cancel
    the screenshot dialog: its “Host on Imgur” would publish the picture. Say `lock the screen`, then `approve`,
    then unlock.

    Result:

56. **Pointer.** In Firefox, say `move the mouse to the top left`, then `move the mouse down three`. With the
    pointer on a plain link word, `click here`: clicked and verified. On a Send button, `click here`: refused,
    pointing to “click <words>”. `right click`: a menu opens and is seen. On a word, `double click`, then
    `approve`: the word is selected. `middle click`: refused, because it would paste the selection. On a wide page,
    `scroll left`. In VS Code, `scroll down five times`: the picture moves and the step is verified.

    Result:

57. **What can I do here.** Say `what can i do here` in VS Code, Firefox, Thunar and the terminal, then
    `what else can i do here`. Each list fits the window, and nothing it lists is refused there.

    Result:

58. **Enter and Space.** On a test chat page with typed test text (Enter sends it), say `press enter`, then
    `approve submit`: Enter is pressed once. Type more and say `press space`: it asks for `approve submit`; say
    `reject`.

    Result:

59. **The window under the pointer** (read only). Run `sleep 3; xdotool getmouselocation --shell` and hold the
    pointer over VS Code until it prints. Repeat over Thunar and over an open GTK menu. Over VS Code and Thunar,
    WINDOW must be the app's own window: its id in `wmctrl -l`, which is hex (`printf '0x%08x\n' <WINDOW>`
    converts). This held over Firefox in the read-only probe of 2026-11-02. If it does not hold, `click here` is
    refused there as off-window. Over the menu, note the WINDOW and whether `click here` on a menu item works.

    Result:

60. **The orb at start.** With no `"ui"` in `state/settings.json` (or with `"ui": "orb"`), start Voice OS. Only
    the orb appears: a dark pill 16 px above the bottom centre of the window in front, and no details window. Click
    into another app and type: the keys stay in that app.

    Result:

61. **The orb follows.** Switch between Firefox, VS Code and Thunar, and move or resize one. Within about 0.7 s
    the orb moves under the window in front. A click on the orb, or opening the details window, does not move it.

    Result:

62. **The orb's buttons.** Left-click the orb: it turns red (listening), and Settings › Listen in the details
    window follows. Left-click again to stop. After a left click, type: the keys still go to the window you were
    using. Right-click: the details window opens; right-click again: it hides.

    Result:

63. **The orb's text.** Say `what time is it`. The orb shows the heard words, grows upward with the reply, and
    folds after about 10 s. Say something it cannot catch, twice: the reply shows both times.

    Result:

64. **The details window.** Say `show the details`: it opens in front. Say `hide the details`: it hides, and the
    orb stays. Show it again and close it with its X: Voice OS keeps running. Start Voice OS again: the details
    window opens. Settings › Quit Voice OS ends it.

    Result:

65. **Numbers drawn.** In Thunar and in Firefox, say `show numbers`. Yellow badges appear at the top-left corners
    of the labels. A click with the real mouse through a badge still works.

    Result:

66. **Click by number.** In Mousepad, say `show numbers`, then `click` and the number on the File menu. The menu
    opens, and the reply is “Clicked number N, file, in Mousepad.” With the menu open, `show numbers` is refused
    because a menu is open. Press Escape and try again.

    Result:

67. **Send or delete by number.** On a test page with a Send or Delete button, say `show numbers`, then `click`
    and its number: “Say approve submit to click number N, send.” `approve` alone does nothing; `approve submit`
    clicks. Repeat and say `reject` instead: nothing is clicked.

    Result:

68. **Numbers expire.** Say `show numbers`, then switch to another window: the badges go, and `click two` says the
    numbers are no longer on the screen. In Firefox, show numbers again and follow a link in the same tab: the old
    badges may stay drawn until the next command or `hide numbers`, but `click two` must refuse because the page
    changed.

    Result:

69. **“click number two”, with and without numbers.** On a YouTube results page, say `show numbers`, then
    `click number two`: badge 2 is clicked. Say `hide numbers`, then `click number two`: the second video opens.

    Result:

70. **The orb at rest.** While the orb pulses (working), watch the CPU in `top`. At rest the orb must not redraw:
    no CPU from it.

    Result:

### Context: where you are

71. **Where am I in VS Code.** VS Code in front with the OS workspace, the explorer open and a `.py` file open.
    Say `where am i`. Expect “You are in VS Code, in the OS workspace, editing <file>.”, the open parts, and
    “Status bar: branch <branch> …, line N, column M, Python.” Compare each claim with the window.

    Result:

72. **Read the explorer.** Say `read the explorer`: the folders and files, with “and N more”. Open the Search view
    and say it again: “The side bar shows Search, not the explorer, so I did not read it.”

    Result:

73. **Outline is not files.** Back in the explorer, expand the Outline section and say `read the explorer`.
    Function names must not be read as files.

    Result:

74. **Read the status bar.** Say `read the status bar` and compare the branch, the problem counts, line and
    column, and the language with VS Code's status bar. Then hide the status bar (View › Appearance › Status Bar)
    with the terminal panel open, and say it again: “I could not read VS Code's status bar.”, and nothing from the
    terminal is said. Show the status bar again.

    Result:

75. **Read the tabs.** With three files open, say `read the tabs`: “3 editor tabs: … In front: <file>.”, plus “On
    the right: …” when the secondary side bar is open.

    Result:

76. **Side bar closed.** Close the side bar (Ctrl+B) with a Python file open whose first line mentions Python. Say
    `where am i`: it must not say a side bar view is open on the left.

    Result:

77. **Where am I in Firefox.** On a GitHub repository's Issues page, say `where am i`: “You are in Firefox on
    GitHub: owner/repo, Issues.” On a YouTube search results page: “… on the results for <words>.” On a Wikipedia
    article: its first headings. Say `read the tabs` and compare with the tab strip.

    Result:

78. **A private window.** Open a private Firefox window (Ctrl+Shift+P), go to a page and say `where am i`: the
    page and the site are said without “Private Browsing”. No private window was seen live when this was built.

    Result:

79. **A terminal.** With a terminal in front, `where am i` says only its title, and `read the tabs` says “I do not
    read terminal windows.”

    Result:

80. **No words in the audit log.** Open `state/audit.jsonl`. The `where_am_i` and `read_…` records have the
    outcome “Said N characters; the words are not kept.” and evidence naming only the app and its parts, never
    names or text.

    Result:

81. **The context line.** The orb and the details window's Screen line use the context line now. Check that it
    follows the window in use: “VS Code · OS · parse.py ●”, “Firefox · YouTube · search: cats”, “Files · Lab
    Projects”.

    Result:

### Browser, sites and apps

82. **Titles of the 166 catalog sites** (needs your go-ahead: it opens Firefox tabs). The script opens each site
    in a new tab with the same code as `open <site>`, reads the title, and closes the tab with Ctrl+W only when
    Firefox is in front and its title changed. It types and clicks nothing. Leave the computer alone while it runs.
    In the build's folder:

    ```bash
    .venv/bin/python scripts/check_sites.py $(PYTHONPATH=src .venv/bin/python -c "from voice_os.webcatalog import CATALOG; print(' '.join(s.key for s in CATALOG))")
    ```

    Expect one `ok` or `FAIL` line per site, then “N of 166 verified; failed: …” and a record in
    `state/acceptance/sites-<time>.json`. Each FAIL needs that site's `title_token` in `src/voice_os/webcatalog.py`
    changed to a word its real title shows (a code change for the next agent). Pages behind a sign-in (Notion,
    OneDrive, Outlook, Teams, the OpenAI platform, AI Studio) may fail until their tokens are fixed that way.

    Result:

83. **Apps by name.** Say `open calculator`: “MATE Calculator is open.”, the calculator in front, and its audit
    record verified. Then `open the calculator`: the same window comes forward and nothing new starts. Then
    `open gimp` and `open document viewer`: each opens its app.

    Result:

84. **The right window for each app.** Open LibreOffice Calc first, then say `open libre office writer`: a Writer
    window opens and is verified (Calc must not just come forward). Repeat with `open thunderbird` and
    `open kdenlive`. If a reply says “did not open” while the window shows, run `xprop WM_CLASS` on that window and
    note the class.

    Result:

85. **A place found by a web search.** Say `open lichess`. Expect a DuckDuckGo tab for lichess, a click on the
    lichess.org result (not a wiki or fandom page), and “Opened …” with the page's title, verified. Then
    `open the second result`: back to the results, and the second one opens.

    Result:

86. **No result names it.** Say `open zugzwang club` (or any name with no site). Expect “No result names zugzwang
    club. The first results are: 1: … Say open the first result to open one.”, nothing clicked, and the page
    scrolled back.

    Result:

87. **Searches on a site.** Say `search reddit for kalman filter`, `search google for kalman filter` and
    `search hacker news for rust`. Each opens a new tab with the search, says “Searching <site> for <words>.”, and
    is verified. After the Hacker News search, `open the first result` works.

    Result:

88. **Programs never started.** Say `open anydesk`, `open xterm` and `open transmission`. Each says its reason, and
    nothing is started or searched.

    Result:

89. **Ads are skipped.** When the DuckDuckGo results for an `open <name>` show an advertisement, the ad must never
    be the result clicked. If it is, note how the ad's address line reads on the screen (Voice OS keeps no
    picture of what it read): Voice OS skips a result only when that line reads Ad, Ads or Sponsored.

    Result:

90. **A part of a page is no place.** On a YouTube video page, hold Space in the details window and say
    `go to the comments`. Expect “I cannot open that.” and no new DuckDuckGo tab.

    Result:

91. **The first five results.** Say `search the web for model predictive control`, then
    `read the first five results`: five numbered titles, and the page scrolled back to the top. Then
    `open the third result` opens the third one listed.

    Result:

92. **A saved summary names its page.** From a web search, open a result and say `summarize this page`, then
    `save the summary to a text file called source test`. The new file in Documents holds Title, the https address
    and Summary, and the clipboard holds what it held before. Note whether the keyboard stays in the address bar,
    and whether `open the second result` (it goes back with Alt+Left) still works from there.

    Result:

93. **Download waits for approve submit.** On a page with a single Download button for a small test file, say
    `click download`: “Say approve submit to click the download control.” Say `approve`: “Say approve submit.”,
    and nothing downloads. Say `reject`: “Rejected.” Repeat, then say `approve submit`: “Clicked download in
    Firefox.”, and the file is in ~/Downloads.

    Result:

94. **Save File waits for approve submit.** Only if Firefox asks where to save: in its Save File dialog, say
    `click save`: “That control says save file. Say click save file to press it; I will ask for approve submit.”
    Then `click save file` waits for `approve submit`.

    Result:

95. **Add to Firefox waits for approve submit.** On an add-on's page on addons.mozilla.org (uBlock Origin, for
    example), say `click add`: “That control says add to firefox. Say click add to firefox to press it; I will ask
    for approve submit.” Say `click add to firefox`: “Say approve submit to click the add to firefox control.” Say
    `approve`: “Say approve submit.” Say `reject`: “Rejected.”, and no add-on prompt appears.

    Result:

### Programs

96. **Responding, quit and restart, typed on the real desktop.** With no unsaved Mousepad window, run:

    ```bash
    .venv/bin/python scripts/live_session.py procctl "open mousepad" "is mousepad responding" "quit mousepad" "approve" "open mousepad" "restart mousepad" "approve"
    ```

    Expect “Mousepad is responding: its window answered in N milliseconds, …”, with audit evidence ending “ping: 1
    answered, 0 silent”. Then “Mousepad has quit: process N ended.” (verified, “1 process gone from /proc”). Then
    “Mousepad has quit and opened again.” (verified, “new process M in front”). The record goes to
    `state/acceptance/live-procctl-<time>.json`.

    Result:

97. **Force quit.** Open Mousepad, then run `kill -STOP $(pgrep -n mousepad)` in a terminal. Say
    `is mousepad responding`: “Mousepad is paused …”. Say `quit mousepad`, then `approve`: after 5 s, “Mousepad is
    still running 5 seconds after I asked it to quit …”. Say `force quit mousepad`, then `approve submit` (a plain
    `approve` is answered “Say approve submit.”): “Forced Mousepad to quit: process N ended.”, verified. Force quit works only within 2 minutes of that quit.

    Result:

98. **Firefox responding.** With Firefox open, say `is firefox responding`: “Firefox is responding: its window
    answered in … milliseconds”, with roughly 20 or more processes counted.

    Result:

99. **Refusals.** Say `kill process 1234`, `quit the terminal` and `kill firefox`: each is refused or pointed to
    another phrase, and nothing is signalled. Say `quit mousepad`, and while it waits for approve, `stop`: nothing
    quits.

    Result:

### Computer questions

All of these are tier 0 and ask for no approval. Answers are short; lists stop at 10 items, and the full output
goes to `state/commands/` (mode 600). Project questions answer for the approved project in view (see “The approved
project” above).

100. **Network.** Say `what is my ip address`: “Your local IP address is <address>, on Wi-Fi (<interface>).”, with
     no approval asked.

     Result:

101. **Programs and disks.** Say `list the processes`, then `show disk usage`: the top 5 programs by CPU, then each
     disk's use and the fullest one.

     Result:

102. **Branch and commits.** With VS Code on the approved project, say `which branch am i on`, then
     `show the last five commits`: the branch, and five commit subjects, newest first.

     Result:

103. **Lines and grep.** Say `count the lines in read me dot md`, then `grep for spoken number`: “README.md has …
     lines.”, then file and line places, never the lines' text.

     Result:

104. **Older meanings kept.** Say `what is running`: it still lists the windows. Say `show the files`: it still
     opens Files.

     Result:

105. **The audit log.** Open `state/audit.jsonl`. Each question's record has a goal such as “Run ip -brief address
     on this computer and say what it shows.” (or “… in the project in view …”), and evidence “<line>: exit 0; N
     output lines; log state/commands/…”.

     Result:

### Coding agents

`agents.py` and `dictation.py` are unchanged on this branch, so the checks of 2026-11-01 are still open. While VS
Code's terminal panel has the keyboard, do not say `undo` or `save the file`: their keys (Ctrl+Z, Ctrl+S) reach the
program running there.

106. **Dictation into Claude Code** (docs/MORNING.md §6). Click in VS Code, say `open claude code`, then a test
     sentence such as “hello from voice os period”. Do not say “send it”. The words must be in Claude Code's
     message box. Say `stop dictation`, then delete the words by hand.

     Result:

107. **Copilot Chat and Codex.** Say `open copilot chat`, answer `yes` when asked whether the cursor is in its
     message box, and say a test sentence: it lands in Copilot's box, unsent. Say `stop dictation` and delete it.
     Repeat with `open codex`.

     Result:

108. **An agent in an editor tab.** With two files open and Claude Code in an editor tab after them, say
     `read the tabs`: Claude Code is listed with the editor tabs. Say `where am i`: it must not say Claude Code is
     on the right. An inactive agent tab past the middle of the tab row can still be taken for the side bar on the
     right (a known limit).

     Result:

109. **Voice OS inside VS Code** (optional). Quit Voice OS, start it from VS Code's terminal, and say
     `quit vs code`, then `approve`: “I will not stop Visual Studio Code: Voice OS itself runs inside Visual Studio
     Code.” Quit this Voice OS afterwards.

     Result:

### Recovery and plans

The plans below are made by the planning model (Ahmad's key in ~/.config/voice-os/.env), which may word the steps
differently from the replies quoted. To end Voice OS as a crash would, run `kill -KILL $(cat state/panel.lock)` in
the build's folder. A plain `kill` is a stop, not a crash: the window cancels the running step on its way out, as
Stop does, so the plan or task can end instead of waiting to be resumed.

110. **Crash in the middle of a plan.** Say “AIOS, autopilot open my documents folder and tell me what windows are
     open”. While the folder opens, run `kill -KILL $(cat state/panel.lock)`. Start Voice OS again and say
     `continue the plan`. Expect “Plan: … Step 1, open my documents folder, was running when it stopped and may
     have happened; check it first. Say approve to continue from step 1, or reject.” Say `reject`: nothing opens.
     Say `continue the plan` again: the same question. Say `approve`: the folder opens (once more) and the windows
     are read. After the final reply, `state/autopilot.json` is gone. If the kill came before the plan was made,
     there is no plan to continue; if it came after the folder was checked, the plan goes on without asking. Both
     are right: try again for the middle case.

     Result:

111. **An ended plan is not resumed.** With no results page open, say “AIOS, autopilot play the second video”
     until it says “Not done …”. Restart Voice OS and say `continue the plan`: “There is no paused plan.”

     Result:

112. **The final reply after a rejected step.** Say “AIOS, autopilot tell me what windows are open and close this
     window”, then `reject` at the close question: “… Rejected. Autopilot ended. Done and checked: 1 of 2 steps.
     Blocked, not approved: close this window.”

     Result:

113. **Crash during an approved step, task.** Open Mousepad, type one word and leave it unsaved, with Mousepad in
     front. Say “AIOS, tell me what windows are open and close this window”. At “Say approve to close …”, say
     `approve`. Mousepad asks to save. Within the 5 seconds Voice OS waits, run `kill -KILL $(cat state/panel.lock)`.
     Cancel Mousepad's dialog. Start Voice OS again and say `resume the task`: “… Step 2, close this window, was
     running when it stopped and may have happened; check it first. Say approve to continue from step 2, or
     reject.” Say `reject`: nothing closes.

     Result:

114. **Crash during an approved step, plan.** Repeat step 113 with “AIOS, autopilot tell me what windows are open
     and close this window”, `approve`, and the kill during the wait. Start Voice OS again and say
     `continue the plan`: “Plan: … Step 2, close this window, was running when it stopped and may have happened;
     check it first. Say approve to continue from step 2, or reject.” Say `reject`.

     Result:

115. **An approved click that cannot be confirmed.** In a terminal, run
     `printf '<button>Download</button>' > /tmp/dl.html`, then open `file:///tmp/dl.html` in Firefox. Say “AIOS,
     autopilot click download then tell me what windows are open”. At “Say approve submit to click the download
     control …”, say `approve submit`. Expect “I clicked download in Firefox, but nothing visible changed. Check it
     before trying again.” and “Not confirmed, so it may have happened: click download.”, with no “Failed: click
     download” and no “Say resume the task to try again.” Then say `resume the task`: “Step 1, click download, was
     running when it stopped and may have happened; check it first. …” Say `reject`. If the reply was “Clicked
     download in Firefox.”, the page changed visibly: use a button that changes nothing.

     Result:

116. **The result is said once.** With a throwaway Mousepad window in front and nothing unsaved, say “AIOS,
     autopilot tell me what windows are open and close this window”, then `approve`. The close result is said once
     (“Closed the Mousepad window.”), then “Every part of the request was carried out and checked: 2 parts, 2
     steps.”

     Result:

117. **No second run after a failed round.** With no results page open, say “AIOS, autopilot play the second video
     and open my documents folder”. The video step fails, the Documents folder opens once, and there is no “Say
     resume the task to try again.” Then say `resume the task`: “There is no interrupted task to resume.” (when no
     other task is unfinished), and the folder does not open again.

     Result:

118. **Wrong approve words in a task.** On a page with one Download button that starts a real download (a small
     test file), say “AIOS, click download and tell me what windows are open”. Say `approve`: “Say approve
     submit.”, and nothing downloads. Say `task history`: the task is “awaiting approval, 0 of 2 steps done”. Say
     `approve submit`: one download, and the windows are read. Say `resume the task`: “There is no interrupted task
     to resume.”

     Result:

119. **State files are private** (your choice first). Files Voice OS creates in `state/` are 600 and the folders it
     creates 700; files and folders that already exist keep their mode. The test build's own `state/` showed
     `drwx------` (`ls -ld`, 2026-11-02 at 20:22). For `/home/ahmad/Desktop/OS/state`, which is `drwxrwxr-x`, decide
     whether to run once `chmod 700 /home/ahmad/Desktop/OS/state` (optionally also
     `find /home/ahmad/Desktop/OS/state -path '*/worktrees' -prune -o -type f -perm /077 -exec chmod go-rwx {} +`).
     Then, after landing, start Voice OS, say a command, and check that `ls -ld state` shows `drwx------` and that
     new lines still reach `state/audit.jsonl`. After `save the report`, the new file shows `-rw-------`.

     Result:

120. **Model routes.** Say `model status`: it includes a “Routes: plan …; check …; …” sentence. New lines in
     `state/logs/model-usage.jsonl` carry `purpose`.

     Result:

121. **Plan quality per provider** (needs your go-ahead: real requests to the free tiers with your keys). Run
     `.venv/bin/python scripts/plan_eval.py --providers groq gemini`. Check the printed table,
     `state/evals/plan-eval-<time>.json`, and that `state/logs/model-usage.jsonl` gained lines with purpose plan or
     check. Paid providers only after you approve the spending:
     `.venv/bin/python scripts/plan_eval.py --providers devdigest openrouter --paid --goals 5`.

     Result:

Record pass/fail per step. A user-confirmed result is required before these are marked accepted in TESTLOG.
