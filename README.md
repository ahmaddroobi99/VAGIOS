# Voice OS

Speech is the input. The system types, or it carries out an action.

The governing spec is [docs/SPEC.md](docs/SPEC.md). The original notes are in [requirements/REQUIREMENTS.md](requirements/REQUIREMENTS.md).

## Run

```bash
./voice-os
```

That opens a small window titled Voice OS. **No button is needed:** Voice OS listens like a voice assistant and acts only on words that start with “AIOS” (or “computer”), such as “AIOS, open Firefox”; after a reply, the next command needs no name for a few seconds. This is the default (Settings → **Listen without holding**); turn it off to talk only while holding the button. The lamp is red while the microphone is on; “AIOS, pause listening” or **Pause** turns it off, and **Resume** turns it back on. After an action the lamp shows Done, Failed, Refused, Stopped, Unconfirmed or Approval for a few seconds. New here? Read [docs/MORNING.md](docs/MORNING.md) first. Saying the name first is optional when you hold the button: “AIOS, open Firefox” and “open Firefox” do the same thing, and “stop AIOS” stops. Only one window runs at a time; starting it again brings the open window forward. Hold **Hold to talk**, or hold Space while the window is focused. Release to send. The lamp is red only while audio is being recorded. Replies are spoken by Ryan, the Piper voice `en_US-ryan-medium`, using the voice file already on this computer. The window is black and orange. SoundCloud does not publish this voice. Say `amy voice` to use Amy again, or `sound cloud voice` to use Ryan. If the voice file or Piper is missing, espeak speaks instead.

```text
open mousepad
open the text editor
open terminal
open firefox
open mozilla firefox
open vscode
open rock
open claude
open chat gee pee tee
open google docs
open co lab
search the web for cats
search git hub for voice os
search git hub code for voice os
search git hub issues for voice os
search git hub users for voice os
focus mousepad
read the screen
show the plan
show the log
download the ublock origin extension
approve
reject
pause listening
resume listening
stop
start writing
write hello period
read that
pause writing
resume writing
scratch that
undo last action
stop writing
review the form
show me the fields that still need information
fill the form my first name is ada
fill the form from my profile
change email to ada at example dot com
submit the form
approve submit
what did you hear
what are you about to do
why do you need approval
what failed
show the current plan
repeat the last result
cancel everything
explain this project
find cancel token
read the file readme dot md
plan a change
edit the file readme
```

`open rock` opens https://grok.com/ in Firefox. The small speech model does not know the word grok, and it hears that name as rock. `open claude` opens Claude. `open chat gee pee tee` opens ChatGPT. `open google docs` opens Google Docs. `open co lab` opens Colab. `open git hub`, `open you tube`, `open gmail`, `open wikipedia`, `open maps`, `open calendar`, and `open google drive` open those pages the same way. Each address comes from that list. `open firefox` focuses the Firefox window you have, or starts Firefox when none is open. `search the web for cats` opens that search on DuckDuckGo. `search git hub for voice os` opens a repository search on https://github.com/search. `search git hub code for`, `search git hub issues for`, and `search git hub users for` choose the code, issue, or people list. The host and the list are chosen in code. A spoken address is refused. GitHub may ask you to sign in before code search shows results. Voice OS does not sign in and does not press Enter. `search claude` and `search google maps` open those pages. After Maps is open, say a place such as `home`, `downtown`, or `beach`, or say `search google maps for beach`. That opens `https://maps.google.com/maps?q=beach`. The place is not taken as an address. After YouTube is open, say a topic such as `cats`. That opens `https://www.youtube.com/results?search_query=cats`. Say `channels` or `playlists` to switch that same topic. Say `watch later`, `my subscriptions`, or `my playlists` to open those lists. Say `play the second video` to play a result; see [Video, sound, and the page](#video-sound-and-the-page). Voice OS cannot see Subscribe, Save, or which of your playlists is which, so it will not click them, and it will not download a video. After Wikipedia, Google Drive, Google Calendar, or Gmail is open, the next words search that site. Gmail search does not send mail. `new email` opens a Gmail compose page. The next words are pasted into the message box. Voice OS clicks that box. It does not press Enter and it does not send. `start a brainstorm` collects spoken ideas, `gather requirements` collects requirements, and `apply the notes` pastes them into ChatGPT, Grok, Claude, Docs, Colab, Mousepad, or that new email. If none of those is open, it reads the notes and types nothing. After GitHub is open, the next words search repositories, and `code`, `issues`, or `users` switches the list. After Grok, Claude, ChatGPT, Docs, or Colab is open, the next words are typed into the text field. Enter is not pressed. A terminal is not typed into. `find cancel token` still searches this project. After a page is open, a left-panel or footer name such as `you tube history`, `gmail inbox`, `calendar week`, or `my drive` opens that part of the same site. Say `left panel` or `footer` to hear the names. A dropdown is not clicked, because the menu cannot be seen, and a footer link that leaves the site is not opened. `what can I say` speaks the list. The window shows the same list, the next step, and a reply when listening is paused.

`start writing` on Grok, Claude, ChatGPT, Google Docs, or Colab clicks that page’s text area and pastes. The chat click stays in the left side of the bottom box, away from Send. Docs is clicked in the page body. Colab is clicked in the cell, away from the run button. It does not press Enter, so it does not send a chat or run a cell. It cannot read the page back, so it cannot prove the words landed. On any other page it still pastes only, and you click the field yourself. `undo last action` will not press Ctrl+Z on a web page.

`open firefox` focuses a Firefox window that is already open, or starts your normal Firefox when none is, and waits up to 30 seconds for its window. Words in front still count, as in “can you open mozilla firefox”. A phrase that is only the name counts too, so a misheard “oh been mozilla firefox” focuses Firefox. `open vscode` focuses Visual Studio Code, or starts it when that window is absent. `focus` never starts a program. Any other program name is refused.

`start writing` inserts the next phrase when Mousepad is the active window. It says “Writing in Mousepad.” `write hello period` inserts “Hello.” into that window. `read that` reads the editor back. `stop writing` ends that mode. `pause writing` pauses inserts and still allows “open mousepad”. A terminal, a tiny placeholder, or a missing window is not typed into. On Grok, Claude, ChatGPT, Docs, or Colab, `start writing` clicks the text field and types into that page. It does not press Enter. Offline typography cleanup is available with `proofread that`; full grammar/professional rewriting still requires an approved model provider.

`review the form` names the fields in the focused window. `fill the form my first name is ada` previews the values and waits. Say `approve` to write them. That approval fills the named fields and does not press Submit. `yes` does not fill. `change email to ada at example dot com` replaces the preview before you approve. `submit the form` only asks for `approve submit`. That exact phrase is the one that presses the button. A password field stays blank. A field you did not name stays blank. `fill the form from my profile` reads `state/profile.json` when you have written that file. Voice OS does not create it and does not invent a name or an email. The form it can fill is a local window whose fields are exposed to accessibility. It does not fill a Firefox page.

`what did you hear` repeats the last transcript. `what are you about to do` and `why do you need approval` describe a step that is waiting. `what failed` reads the last unverified log line. `cancel everything` stops the current action. `undo last action` removes the last dictated phrase when one exists. An open, a focus, and a file read are left as they are, and the reply is “There is no safe undo.” The window keeps the transcript, the plan, a waiting approval, and the last reply on their own lines.

`./voice-os run "what did you hear"` uses that same actor. Each run is a new process, so a fresh run has not heard an earlier phrase. The window remembers across holds.

`explain this project` reads only the roots in `config/approved-roots.txt`. The default root is this repository, named `voice-os`. It names the entry point, the test directory, and the dependency file, and it cites those paths. `find cancel token` lists matching paths inside that root. `read the file readme dot md` summarizes that one file. `plan a change` speaks a plan and does not edit. `edit the file readme` is refused. A path outside the root, a path in `state/` or `models/`, and a secret-looking file are not read. Text inside a file is quoted. It cannot approve an action or add a command.

`download the ublock origin extension` looks up the exact listing and the publisher. It then waits. Say `approve` on the next hold. `yes` does not install it. The browser that opens is a throwaway profile at `state/firefox-m3-profile`. Voice OS clicks Add to Firefox, then the browser’s own Add button. It does not install into the daily Firefox profile. If that extension is already enabled in the throwaway profile, Voice OS says so and leaves it installed. One sentence does not install an extension. `download the app and open git` is that same add-on install, and after it is verified Voice OS opens GitHub. Say the add-on name in the phrase, as in `download the app called u block origin and open git`. It does not install a desktop program. The install can take a minute or two. `open git` opens GitHub.

Each open is planned, permission-checked, verified against the active window, and appended to `state/audit.jsonl`.

```bash
./voice-os run --dry-run "open mousepad"
./voice-os run --read-only "open mousepad"
./voice-os --read-only
./voice-os check
```

`--dry-run` speaks the plan and does not touch the desktop or the files. `--read-only` allows “read the screen” and approved-file reads, and it refuses opening an app.

`./voice-os run --dry-run "download the ublock origin extension"` names the extension and does not open Firefox.

`./voice-os listen` is the earlier open-microphone mode. Say "computer", then the request. A download in that mode also waits for "approve". The approve has to be heard by the same process. A later `./voice-os run approve` does not continue an install from a process that has already exited.

## Video, sound, and the page

```text
play the second video
read the results
pause
play
next video
skip ahead two minutes
go back thirty seconds
what is playing
volume to thirty percent
volume up
mute everything
sound on
what is the volume
scroll down
scroll to the top
go back
new tab
close this tab
reopen the tab
what is using my memory
how much disk space do i have
```

After a YouTube search, `play the second video` reads the results on screen with Tesseract and clicks that title's own text. It counts from the first to the fifth, or `the last one`. Snap Firefox is not in the accessibility tree, so the page is read as an image. The new window title must match the title that was read; if it does not, Voice OS says which page opened instead. `read the results` speaks the titles it can see. Ads, channels, mixes, and Shorts shelves are not counted. Only results visible on screen count; say `scroll down` for more.

`pause`, `play`, `next video`, `skip ahead two minutes`, and `what is playing` use MPRIS, the D-Bus interface Firefox publishes while it plays a video. No window needs focus and nothing is clicked. Each result is checked against the player's reported state and position. `pause` pauses the video only while one is playing; otherwise it pauses Voice OS listening, as before. `pause listening` always means Voice OS. `resume` likewise resumes a paused video first.

`volume to thirty percent`, `volume up`, `volume down`, `mute everything`, and `sound on` change the default output through PipeWire's `wpctl` and read the level back. Voice OS does not set the volume above 150 percent. The single words "mute" and "un mute" are often misheard by the small model; the longer phrases scored perfectly in the voice evaluation.

`scroll down`, `go back`, `new tab`, `close this tab`, and the other page words act on the Firefox window you used last. Voice OS brings it to the front, checks that it has focus, and then sends the key, or turns the mouse wheel over the page and puts the pointer back. A scroll is checked by comparing a tiny grey picture of the window before and after. Closing the last tab closes that window, as Firefox does; `reopen the tab` brings a closed tab back.

`what is using my memory` and `how much disk space do i have` read `/proc` and the home disk. Nothing is changed or closed. `run sudo apt upgrade`, `delete everything in downloads`, and `shut down the computer` are refused with a spoken reason. Voice OS has no shell.

`.venv/bin/python scripts/slice_demo.py "AIOS, open Firefox."` runs one spoken command through the whole path and prints each stage: Piper audio in place of the microphone, recognition, intent, plan, permission, the real action, its verification, and the reply. Add `--dry-run` to plan without acting.

`.venv/bin/python scripts/voice_eval.py` speaks every command with the local Piper voices, decodes it with the window's own recognizer passes, and prints a score. Nothing is played or recorded. It takes about three minutes.

## Hands-free listening

Under Settings, **Listen without holding** keeps the microphone on, so you do not hold the button. The lamp then says Hands-free and stays red, because the microphone is on. Start each command with the name: “AIOS, open Firefox”, or “computer, open Firefox”. The small speech model hears “AIOS” as several short sounds, so one of them alone, such as “and” or “I” at the start of a sentence, never counts. For 8 seconds after the reply to a named command, the next words need no name (“AIOS, open YouTube” … “search for robotics”). Another command in that time starts the 8 seconds again after its reply; free words, such as a search topic or words typed into a chat page, act once and do not, so talk near the microphone cannot keep the window open. Speech without the name is shown in the window as “not for me” and nothing runs. Without the name, only these act: stop words, “approve” or “reject” while something waits, “yes” or “no” to the VS Code question, and dictation while it is on (your words are typed into the field you proved, as with the button; say “stop dictation” to end it).

Listening pauses while Voice OS speaks and for 0.6 seconds after, and gives the microphone to the button when you hold it. “AIOS, pause listening” or the Pause button turns the microphone off; click Resume, or hold the button and say “resume listening”. Heard words are not written to disk. The setting is kept in `state/settings.json` as `hands_free`.

## What is on the screen

```text
what is on my screen
describe my screen
what windows are open
```

The window's **Screen** line says which program and page are in front, from window titles every 3 seconds. `what is on my screen` names the program in front and its page, reads its first words with OCR, and lists the other open windows; it took 0.38 seconds on a test window. `describe my screen` gives the words OCR read on the front window to the local model for a short description; it runs on this computer and can take a minute. Only the window in front of Voice OS is read. Its screenshot is deleted as soon as it is read, lines that look like keys or passwords are replaced, and the log keeps only how many characters were read.

## Windows

```text
maximize it
minimize vs code
restore firefox
close this window
approve
```

`maximize`, `minimize` and `restore` act on the window you were using (the one under Voice OS) when you say `it`, `this window` or nothing, or on the front window of an app Voice OS can open, such as `firefox`, `vs code` or `mousepad`. The Voice OS window itself is never touched. Each change is read back from the window manager. `close this window` or `close firefox` waits for `approve`; the window is then asked to close as its title-bar button would. When the program asks about unsaved work, the window stays open and Voice OS says so; it does not answer that question for you. The speech model does not know “unmaximize”; say `restore`.

## Clicking, copying and pasting

```text
click save
click the second next
press the sign in button
click send
approve submit
copy that
paste it
```

`click save` first looks in the accessibility tree of the window you were using (GTK programs such as Mousepad, Thunar and file dialogs; VS Code only when started with `--force-renderer-accessibility`; snap Firefox is not in it) for a showing, enabled button, menu item, link or tab whose name holds your words — icon buttons count by their accessible name — and otherwise reads the window with OCR, finds the words you said, and clicks their middle. An open menu's readable matches take priority over controls behind the menu, and only the one window whose title matches is searched (two windows with the same title, or none, means no accessible targets). Two accessible matches are named with their roles (“a menu item and a button”), and nothing is clicked until you say which. `what can i click` reads the named controls of the window in use, grouped (“menus: File, Edit, View; buttons: Open Parent, Home, Search for Files…” in Thunar), when its program is in the accessibility tree. The screenshot is deleted as soon as it is read. The words must appear in exactly one place; when they appear more than once, Voice OS says how many and you say `click the first save` or `click the second save` (top to bottom, up to the fifth, or `the last`). A click counts only when something visible changed afterwards: the title, the window in front, or a small picture of the window taken with the pointer already resting on the control, so a hover colour alone does not count. When nothing changed, Voice OS says so and does not click again. Buttons whose words send, buy, pay, order, delete, remove, install, publish, share, confirm, accept or apply wait for `approve submit`; `reject` cancels. Keys are never "clicked": `press enter` is refused, and terminals are never clicked. Outside the accessibility tree, labels have to be readable text: an icon without words or an accessible name cannot be clicked by name. Menus work by clicking too: `click file`, then `click save as`. An open menu is a separate window, so Voice OS reads the open menus of the program you were using before the window itself, and clicks the item where it is; while a menu is open only its items are matched, because a click outside a menu just closes it. A click never presses more than you said: when your words are part of a longer label with send, delete, buy or the like (“click save” on a “Save and Send” button), Voice OS says the whole label and clicks nothing; saying the whole label then waits for `approve submit`. `click the first video` and `click on the second link` still pick a search result by its place, as before. Use this hands-free: holding the button moves the focus to Voice OS, which closes the menu. Buttons are read from a doubled grey picture as scattered text, which reads bordered buttons that ordinary page reading missed.

Before pointing and again before clicking, Voice OS checks the target window's title, size, position and visibility. A selected menu must still be open. An accessible control must still have the same name, role and bounds immediately before the click. If these checks fail, nothing is clicked and no alternative is tried. Stop is checked during recognition and click verification; an unreadable window observation is not proof of success. These checks cannot detect every page change that keeps the same title and geometry. (Click-safety guards contributed by Codex, reviewed and integrated 2026-10-31.)

`copy that` presses Ctrl+Insert in the window you were using and keeps what it copied on the clipboard; Voice OS says how many characters, never the text, and the log keeps only the count. When nothing is selected, the clipboard you had is put back. Terminals get no keys.

`paste it` works only while dictation is on (`start dictation`, Mousepad writing, or a chat page): the clipboard text goes in through the same insert as a spoken phrase, so in a proven field it is read back. Up to 2,000 characters. Outside dictation Ctrl+V is never pressed, because in a file manager it would paste files.

**Menus by keyboard.** `open the file menu` (also edit, view, help and each program's other menus) presses that menu's Alt key in the window you were using, from a table for VS Code, Firefox, Mousepad and Thunar; another program or an unknown menu is refused rather than guessed. The window must be in front first, and the menu must be seen to open (a new menu window, or for VS Code's menus drawn inside its window a changed picture). `next menu`, `previous menu` and `close the menu` act only while a menu is open. Choosing an item is still `click <words>`, with its tiers; Enter is never pressed. `stop` releases every modifier key, so no Alt or Ctrl stays held.

**Firefox pages (optional add-on).** Snap Firefox is outside the accessibility tree, so on web pages clicks rely on the words on screen. The Voice OS Bridge add-on in `browser-extension/voice-os-bridge/` (not installed; see its README) reports the active tab's buttons, links and fields — role, name and box, never field values or password fields — to Voice OS on 127.0.0.1 after you pair it. Then `click star this repository` finds an icon button by its name, the control is re-read just before the click, and `what can i click` lists the page's controls. Off by default: `./voice-os bridge on`, `./voice-os bridge pair`, `./voice-os bridge status`, `./voice-os bridge off`.

An empty clipboard no longer stops dictation: before 2026-10-31 a paste was refused whenever nothing had been copied, which is how “That did not land in ChatGPT” happened. A copied picture is put back as a picture.

## Dictation into the field you were using

```text
start dictation
start dictation in firefox
start dictation in vs code
yes
new paragraph
delete the last sentence
replace the last word with there
select everything
undo
pause dictation
resume dictation
next field
send it
stop dictation
what mode are you in
```

`start dictation` writes into the window you were using when you pressed Hold to talk: a text field on a Firefox page, Mousepad, Gedit, Text Editor, Xed, Pluma, Kate, KWrite, or VS Code. `start dictation in firefox` names the window instead. A terminal is refused, and so is any other program. Mousepad keeps its own writer, which reads the text back through accessibility.

Snap Firefox and VS Code show no text fields to accessibility here, so each field is proven with keys. Before the first word, Voice OS pastes the marker `[voice-os]`, selects it back with Shift+Left, and copies it with Ctrl+Insert, which never interrupts a terminal program. Only when the copy is the marker is the field taken, and the marker is removed. Every phrase is then pasted and read back the same way. If the copy is wrong, dictation stops and says so. Enter is never pressed; say `new line` or `new paragraph`.

In VS Code, Voice OS first asks accessibility where the cursor is. VS Code answers only when it was started with `--force-renderer-accessibility`: then the editor is a text entry named after the open file, and the terminal is “Terminal 1, …”. With that, dictation starts in the editor without a question, refuses the terminal, the search box and the command palette, and stops before typing if the cursor moves to the terminal. Started normally, as it is now, VS Code shows nothing to accessibility, so `start dictation` asks “Is your cursor inside the file editor in VS Code? Say yes or no.” Say `yes` only when the cursor is in a file. Anything else, or 30 seconds of silence, cancels and nothing is typed. Voice OS does not change how VS Code starts. `scripts/vscode_a11y_probe.py` repeats the check in a separate VS Code with a throwaway profile.

The first phrase follows what is already in the field: after “Dear Ada”, saying `thank you` writes “ thank you”, in lower case and with a space. A phrase starts with a capital only at the start of the field or after a full stop, question mark, exclamation mark or new line.

Before each phrase, Voice OS checks that the same window is still in front with the same title. If you switched windows or the page changed, it says “Focus moved to …” or “The page or file changed …”, stops dictation, and types nothing. `delete the last sentence`, `replace the last word with there`, and `undo` change only text Voice OS wrote, after checking that it is still just before the cursor. `select everything` selects the whole field; the next phrase replaces it, and `undo` then asks the program for its own undo. `next field` moves with Tab on a Firefox page and proves the new field before typing. `send it` works only on ChatGPT, Claude, and Grok, and only after you say `approve submit`. It is checked by the box emptying.

### Web forms

```text
read this field
change this field to london
clear this field
next field
previous field
submit the form
approve submit
```

On a Firefox page, `read this field` copies the whole field with Ctrl+A and Ctrl+Insert, speaks it, and puts the cursor at its end; the log keeps only its length. `change this field to london` selects the field, writes the words, and reads the whole field back. `clear this field` empties it; `undo` asks the page to bring the text back. `next field` presses Tab and then Ctrl+End before proving the field, because Tab selects a filled field's text and the proof would replace it. `submit the form` waits for `approve submit`, then presses Enter once in the proven field. It says “Submitted.” only when the page title changes. In a box that takes several lines, Enter only adds a line: Voice OS removes it and says to use the page's button. When the page does not change, it says it cannot confirm the form was sent. These commands refuse text editors and VS Code, where Ctrl+A selects the whole file.

## Browsing by voice

```text
read this page
read the selection
find installation on the page
scroll to the installation section
switch to the git hub tab
return to you tube
find my classroom os repository
open my classroom os repository
my repositories
find the classroom os repository
open the second result
open its read me
```

`read this page` reads the visible part of the Firefox window you used last with Tesseract and speaks it, without the tab strip and toolbar. `read the selection` copies the text you selected in Firefox with Ctrl+Insert, speaks it, and puts your clipboard back. What these two read is spoken, not logged: the log keeps only how many characters were read.

`find installation on the page` opens Firefox's find bar with Ctrl+F, types only after OCR of the window's bottom edge shows the bar is open, and reads Firefox's own count, such as “1 of 1 match”, before closing the bar. Firefox scrolls to the first match and keeps it selected. `scroll to the installation section` does the same.

`switch to the git hub tab` and `return to you tube` press Ctrl+Page Down until the window title names that site, and stop after one full turn of the tabs.

“My” means the GitHub account named in `config/github-owner.txt`, `ahmaddroobi99`. `open my classroom os repository` (or `find my …`) goes straight to `https://github.com/ahmaddroobi99/classroomos`. When that address is not a repository, it searches only that account (`classroom os user:ahmaddroobi99`) and clicks a result from that account. When neither finds it, it says so and adds that a private repository needs this Firefox to be signed in to GitHub. A private repository opens only through your signed-in Firefox; Voice OS never handles a password or token. `my repositories` opens the account's repository list. `find the classroom os repository`, without “my”, opens `https://github.com/search?q=classroom+os&type=repositories`, reads the results with OCR, clicks the repository whose name matches, and checks the new window title. It searches all of GitHub, so it says the owner it opened. On a GitHub results page, `open the second result` opens the second repository. On a repository page, `open its read me` opens that repository's README. Every address is built in code from names checked against GitHub's rules.

## Autopilot: one goal, many steps

Say `autopilot <goal>` (or `agent <goal>`). Voice OS looks at the screen, plans a few known commands,
runs them, looks at what happened, and plans again: up to 30 steps. Reading, opening, searching,
scrolling and ordinary clicks run without asking. Builds, tests and closing windows wait for
`approve`, sending or submitting waits for `approve submit`, and `stop` ends it. It plans with a free
cloud model you add a key for (Groq, Gemini, OpenRouter or Cerebras), or the local model. It can also
run allowlisted developer commands (`run command git status`, `colcon build`, `pytest`) without a
shell. Other additions: `play the seventh video` (up to 10 results), `summarize this page` /
`read the report` / `save the report`, and a pointer that glides to where it clicks. Setup,
privacy switches and manual checks: [docs/AUTONOMY.md](docs/AUTONOMY.md).

## Several steps at once

```text
open firefox navigate to git hub find my classroom os repository and open its read me
open you tube search for robotics open the second result pause the video return to git hub
```

One hold can carry several commands. The speech model gives no commas, so a split happens only before a command word, and only where the words before it already form a command. A search keeps all its words unless “and” or “then” follows the topic, so “search you tube for how to pause the video” stays one search. Clicks and copies are steps too: “open you tube and click subscribe”, “search you tube for cats and click the first video”; a label with “and” in it stays one click (“click save and close”). When any piece is not a command, nothing is split. Each step then runs the normal way, with its own permission check and verification. The run stops at the first step that fails, cannot be checked, waits for approval, or starts dictation, and Voice OS says which steps it did not run. `stop` ends the run. `what mode are you in` answers Command, Navigation, Dictation, or Agent mode.

When the command grammar hears no whole listed phrase, a second, free pass decides. Its words are used when they read as a command with a name in it, or as a list of commands. Common control words are listed phrases (`click send`, `click save as`, `click file`, `click next`, `click sign in` and two dozen more), because the free pass bent them (“click sam”, “click save us”, “play fire”) on synthetic speech. A spoken project name that matches no approved project may still match one by sound (“classroom or was”, “close resume o s” for classroomos): only approved projects, at most one letter off in a rough sound spelling, and only when one project is that near; Voice OS then says the project's real name. A few fixed slips are corrected where the heard words mean nothing else: “search to vs code” is “switch to vs code”, “fine … on the page” is “find … on the page”, “open classroom os and vs code” is “… in vs code” (not when the name is an app), a click label ending in “and” ends in “in” (“sign and” is “sign in”), and “find the installation on the page” searches for “installation”. `scripts/voice_eval.py [samples]` speaks every listed command with the two Piper voices and scores what the panel's decoding makes of it.

## Tasks: plans, approval, history and resume

A sentence with several commands is one **task**. It runs step by step through the normal permission checks, stops at the first step that fails or cannot be confirmed, and waits when a step needs approval; after you approve that step, the task goes on by itself. At most 10 steps, 5 minutes, and no command more than three times per task. Tasks are kept in `state/tasks.sqlite3` (only your commands and each step's state; no replies, page text or dictated words). If Voice OS closes or crashes mid-task, the task is marked interrupted at the next start.

```text
task history                 the last three tasks and how far each got
resume the task              says what is done and what is next (and whether a step may already have happened), then waits for approve
cancel the task
forget my task history       waits for approve; the audit log is kept
```

When a request is not one of the fixed commands and has four words or more, the local model (if it is ready) may propose a **plan made only of commands Voice OS already knows** (“open git hub”, “find my classroom os repository”, “run the tests” …). Every phrase is checked by the same fixed planner as speech; one unknown or forbidden step refuses the whole plan.
A sentence of several commands is checked the same way before its first step runs: “open git hub and run apt upgrade” is refused whole, and nothing opens. Voice OS reads the plan out and runs nothing until you say `approve`; steps that change something still ask on their own. The model sees your request and the kind and title of the window in front, never page text, files or screenshots. Without a ready model you hear “Complex task planning is unavailable: …” and every fixed command still works.

**Which local model.** `config/local-model.txt` names the preferred Ollama model. Before each request Voice OS reads what is installed and loaded and what memory is free, and uses the preferred model when it fits, else a chat model that is already loaded (never a second copy), else the largest installed one that fits, else none — and says why. A model's need is its file, plus its attention cache for the request's window (read from the model's own shape: about 432 MiB for Qwen3 4B at 3,072 tokens), plus 200 MiB for the runner and 600 MiB left free so earlyoom does not close your programs. Qwen3 4B therefore needs about 3.5 GB free. `model status` (or `./voice-os check`) says which model would answer now. Nothing is downloaded or installed. Timings and token counts go to `state/logs/models.jsonl` (mode 600); prompts and answers never do.

## Developer tasks

`run the tests` (or `run its tests`, `run the tests of voice os`) runs the approved project's own declared test command — pytest, `npm test`, `cargo test` or `go test ./...` — and nothing else: never a command from a model, a page or a README. It waits for `approve` (tests run the project's code), runs without a shell in its own process group (Stop ends it), for at most 10 minutes, without secret-looking environment variables, and saves the full output in `state/test-runs/` (mode 600). Voice OS says the counts and the failing tests; `which tests failed` or `explain the test results` says them again with the log's path. `examine its architecture` explains the project in view; `open the project in vs code` opens it. The whole brief example works as one task: “AIOS, open Firefox, go to GitHub, find my ClassroomOS repository, examine its architecture, open the project in VS Code, run its tests, and explain the results” (seven steps; the tests wait for approve). 

**Code changes.** With a file open in VS Code (in an approved project), say `propose a change to add a docstring to the main function`, or name the file: `propose a change in app dot py to rename count to total`. The local model returns the file's new text; Voice OS makes the diff itself, checks it (that one file, inside the project, not a secret file or a file with password-like lines, at most 80 changed lines, not a wholesale deletion) and saves it in `state/patches/` (mode 600). Nothing changes yet. `show the change` reads the changed lines; `apply the change` waits for `approve`, writes the file only if it is still exactly as it was, then runs the project's declared tests and says the result; `undo the change` (approve) puts the original back if the file is still exactly as the change left it; `discard the change` drops a proposal. No git command runs: nothing is staged, committed or pushed. Files over 160 lines are refused (the local model's window is small).

**A fix across several files.** After `run the tests` fails, `propose a fix for the failing tests` gathers the files the failures name: the failing test files (shown to the model, never changed) and the project's own source files from the tracebacks and the tests' imports (at most three). The local model answers with search-and-replace edits; each must match exactly once in a file that was offered, or the whole proposal is refused — an edit to a test, to any other path, or one that matches nothing. `show the change` reads it file by file. `apply the change` (approve) writes all the files or none: every file must still be as proposed before the first is written, and if one cannot be written, or you say stop part way, the files already written are put back. The tests run again. `undo the change` restores every file, or none when one was edited since. Each step is listed, by file name and line counts only, in `state/patches/history.jsonl`. Test runs no longer write `.pyc` files into the project (a same-size change made within a second of the last run could otherwise be tested against stale bytecode). Apply and undo also refuse changed file/directory identities and symlink targets. Backups retain exact bytes privately; undo restores original permissions and CRLF line endings; Stop discards late model replies and prevents a staged patch from replacing source. These checks do not lock out unrelated programs that write concurrently.

## Coding assistant

```text
fix the failing tests                  one approve for a bounded job: test, fix, apply, test again
propose tests for the add function     a new tests/test_<name>.py, written only after approve
explain this file                      the file open in VS Code, by the local model
why did the tests fail                 the last failing run explained (or its failure lines without a model)
what changed in the project            git status of the approved project, read only
open the file ops dot py at line twelve
```

**Fix the failing tests.** Voice OS names the approved project in view, the job and its bounds (at most 3 rounds or 10 minutes; a round that does not reduce the failing tests is undone; no commit, push, install or change outside the project) and waits for `approve`. That one grant opens a **lease**: for this job only, the project's tests may run and its own reviewed changes may be applied or undone without asking again — never anything of tier 3, never another project, at most 7 steps, ended by the job's end, its deadline or `stop`. Each step still goes through the normal checks and is logged with the lease's id. It works as the last step of a sentence too: “AIOS, open GitHub, find my ClassroomOS repository, open the project in VS Code, and fix the failing tests” runs the first steps, asks once, then works alone. Every change it kept stays undoable: `undo the change` goes newest first.

**Tests for code.** `propose tests for the add function` (or `propose tests for ops dot py`) sends the source file to the local model as data and proposes `tests/test_<name>.py`; an existing test file is never replaced. `apply the change` (approve) creates the file without replacing anything and runs the tests; `undo the change` deletes it while it is exactly as created.

**Questions.** A request that starts like a question and matches no command (“how does a kalman filter work”) is answered by the local model in words only; it cannot act and names a Voice OS command when you ask for an action. The audit log keeps the answer's length, never the question.

## Everyday

`what time is it`, `what is the date`, `set a timer for ten minutes`, `remind me in an hour to call home`, `what reminders are set`, `cancel the timers`. Reminders live only in the window's memory (not on disk, not in the audit log) and are lost if Voice OS closes; at most 10, at most a day ahead; `stop` does not drop them. `open my downloads folder` (home, documents, downloads, desktop, pictures, music, videos) opens it in the file manager; `open files` and `open task manager` start those programs. `what did i download` says your three newest finished downloads and how many are still arriving. `where is the file resume dot pdf` looks for that name (any letter case) in Desktop, Documents, Downloads, Pictures, Music and Videos, never in hidden folders and never for a secret-looking name, and says which folder it is in; `open that folder` then opens it in the file manager. Both only read folder listings, and the names they find are spoken, not logged.

`write a summary of my current project` (or `open a text editor and write a summary of my current project`) writes a new file in `state/reports/` with facts read from the approved project: the README's opening and section names, the kinds of files, the top folders, the test files and read-only git facts. No model is used. The file is opened in Mousepad and checked by its saved bytes and the window title; secret-looking README lines are left out. `summarize this page` without a local model reads out the page's own key sentences (Luhn's method), and says so. `summarize its read me` after `find my <name> repository` opens the README, then summarizes it.

`move my newest download to my documents folder` (or desktop, pictures, music, videos) waits for `approve`. The question names the file, and the approval covers only that file. The file is never moved over another file or to another disk. `move it back` undoes the last move, after the same approval, and only while the file there is still the one that was moved.

Project and repository names you say often go in `config/spoken-names.txt`, one per line in plain words (`classroom os`). Each name adds "find my <name> repository" and "open <name> in vs code" to the speech grammar, so the small model hears the name inside a long sentence. The file grants no access. In dictation, spoken punctuation ("comma", "period", "question mark") is preferred when the recognizer finds it about as likely as another reading.

**Search results by rank** (2026-11-01). After `search you tube for …`, `play the second video` and `list the results` use the order YouTube itself returns, not what OCR reads on the screen; the video opens in a new tab and is checked by its title. To turn that off, set `page_fetch no` in `config/agent.txt`. After `search the web for …`, `open the second result` reads the DuckDuckGo page Firefox shows and clicks that title, like a person would. Voice OS sends no requests of its own to DuckDuckGo, because those met its robot check. It waits until the page stops moving, scrolls down when a result is below the first screen, and checks the page that opens by its title. `open the third result` after that goes Back to the results first. A page that asks for a robot check is left alone: Voice OS says so, never answers it, and never summarizes it. `summarize this page` reads up to three screens when the first holds little text, then scrolls back. It summarizes only what it read. An unfinished autopilot plan is kept in `state/autopilot.json`; after a restart, `continue the plan` resumes from the first step not done.

**Research sites** (2026-11-01). Say `open nvidia blog`, `open nvidia developer blog`, `open nvidia research`, `open deep mind`, `open google research`, `open apple machine learning`, `open amazon science`, `open meta ai`, `open microsoft research`, `open open ai`, `open anthropic`, `open hugging face`, `open archive` (arXiv), `open m i t news`, `open m i t computer science lab`, `open stanford ai`, `open berkeley ai research`, `open carnegie mellon robotics`, `open harvard engineering` or `open nature machine intelligence`. Each address is fixed in `src/voice_os/research.py`. `search deep mind for robot learning` (or, after `open deep mind`, just `robot learning`) runs a DuckDuckGo search limited to that site. After it, `open the first result`, `summarize this page` and `save the summary to a text file called <name>` work as after any web search, and an autopilot goal can use them: `autopilot search nvidia blog for isaac sim, summarize two findings, and save the summary to a text file`.

**Folders on your desktop.** `what is on my desktop` names the folders there. `open the lab projects folder on my desktop` opens that folder in the file manager. A name said as letters also counts: `open the o s folder on my desktop`. When several folders match, Voice OS says their names and opens nothing. Launchers and other files on the desktop are never opened by name, because a launcher runs whatever command it holds.

**Coding agents in VS Code.** `open claude code` opens Claude Code in VS Code through the extension's own address, `vscode://anthropic.claude-code/open`. Voice OS then starts dictation into its message box: your next words are typed there, and each phrase is read back. `open codex` and `open copilot chat` (Ctrl+Alt+I) open their side panels; Voice OS first asks whether the cursor is in the message box, because the window title cannot show it. Enter is never pressed while dictating. `send it` waits for `approve submit`. Nothing is typed into VS Code to open an agent, so a key can never land in your file. `open claude` still opens the Claude website.

**Conversation mode** (2026-11-01, Ahmad's choice). The big button turns listening on and off; there is no more holding. Say "AIOS" and a command once. After that, more commands, a sentence of several, or an `autopilot …` goal act without the name until 30 seconds of quiet, and "that's all" ends the conversation. Speech that is not a command (a video, someone talking) is ignored, even during a conversation. Holding Space still records one phrase.

**Files and writing by voice** (2026-11-01). `create a folder called aios test in my home directory and create a text file inside it` makes `~/aios-test/notes.txt`; `… called plan dot txt inside it saying first draft` writes the words. New things only: an existing folder or file is never touched. `write a short explanation of kalman filtering` has the model write a short text into Mousepad, which is checked by reading it back. `save the summary to a text file` saves this session's page summaries in Documents. While a plan runs, the window's Pause holds it before the next step, and `continue the plan` goes on. For typed live tests of whole workflows: `.venv/bin/python scripts/live_session.py <name> "<phrase>" "approve" …`.

**Autopilot plans, checks and recovers** (2026-11-01). `autopilot <goal>` (or a request no fixed command covers) gets one complete plan from the model: the parts of your request in your own words, and steps with dependencies. Code checks that no part or word of the request was dropped, and that every step is a known command at a computed tier. The steps then run one by one; each counts only when its own check of the screen passed. A failed step is retried once if that is safe, otherwise the remaining parts are replanned. A step that may have happened is never repeated. At the end the model checks the outcome against what is on the screen, and you hear what was done and what was not, and why. Steps that change something still wait for `approve`. `autonomy plan` in `config/agent.txt` makes the whole plan wait for `approve` first.

**Which model answers** is set in `config/agent.txt` (`providers`, in order) and `config/cloud-models.txt` (the model for each provider). Since 2026-11-01 the order is OpenRouter `openai/gpt-4o` (needs account credit), then Groq and Gemini (`GROQ_API_KEY`, `GEMINI_API_KEY`, both free), then Developers Digest (`DEVDIGEST_API_KEY`, 1–3 credits a request; `model status` says how many are left), then Cerebras (`CEREBRAS_API_KEY`; GitHub Models was retired by GitHub on 2026-07-30), then OpenRouter's free models with the same OpenRouter key (no credit, slow), then the local model. A model that answered "no credit" is skipped for 10 minutes. The key is `OPENROUTER_API_KEY` in `~/.config/voice-os/.env`, mode 600. The local Ollama model is always last, and `providers local` keeps everything on this computer. Whatever a model is given then leaves this computer: requests, window titles, page text (`cloud_page_text`), command output (`cloud_command_output`), screen text (`cloud_screen_text`, off) and project files (`cloud_files`). Secret-looking lines are withheld first. If one provider fails, the next answers. Approvals and tiers are the same whichever model answers. Each cloud request adds one line to `state/logs/model-usage.jsonl` with the provider, model, seconds, tokens and reported cost; prompts and answers are never written there. `model status` and `./voice-os check` say which model answers and what today's requests cost.

`what can i say` gives a short overview. `help with sites`, `video`, `writing`, `windows`, `code`, `files` or `everyday` reads that topic, and `list every command` reads them all.

Opening Firefox or VS Code (or a page while Firefox is closed) is refused when the start would leave less than 15% of memory free while swap is also under 25% free. The reply says why. This is where earlyoom starts ending programs on this machine; on 2026-10-30 it ended the desktop session. To check the dry-run path without touching the desktop: `./voice-os --dry-run run "open firefox and go to github"`. `scripts/acceptance_auto.py` runs the five acceptance workflows with synthetic voices and a fake desktop. This is not microphone acceptance. `summarize this page` has the local model summarize the words on the page in front.

## Explaining a project

```text
open classroom os in vs code
explain the project architecture
explain the architecture of voice os
ask claude to explain the architecture
approve
```

“The project” means the folder in the VS Code window you were using, read from its title (“README.md - ClassroomOS - Visual Studio Code”); else the GitHub repository open in Firefox; else the last project you used; else the only approved project. It is always one listed in `config/approved-roots.txt`. A folder that is not listed is named back (“AIOS-main is not an approved project, so I will not read it”) and nothing is read. `find`, `read the file` and `explain this project` without a project name use the same rule. `open classroom os in vs code` opens an approved project's folder with `code`, or brings its window forward when it is already open; a new window needs 1,200 MiB free, because one took about 700 MiB here. It is checked by the VS Code title naming the folder. Within five minutes of opening a repository on GitHub, `switch to vs code` brings the VS Code window of that repository's folder when one is open, so “… open its read me, switch to vs code and explain the project architecture” lands on the right project. In that same sentence, when no VS Code window shows the repository yet, `switch to vs code` opens its folder (approved projects only, same memory rule); a repository that is not approved stops the sentence there with the line to add, so Voice OS never explains whichever project VS Code showed last. Every explanation starts with the project's name (“About classroomos.”), so a wrong guess is heard at once.

To approve ClassroomOS, add this line to `config/approved-roots.txt` (a tab between the name and the path):

```text
classroomos	/home/ahmad/Projects/ClassroomOS
```

Its `.env` and other secret-looking files are never listed or read.

A model never chooses actions here. `explain the project architecture` uses an open model on this computer, served by the Ollama server at `127.0.0.1:11434`, chosen as described under “Which local model” (the configured Qwen3 0.6B was removed; Qwen3 4B is installed and needs about 3.5 GB free). Nothing leaves the computer, so it needs no approval. An address that is not this computer is refused. Before asking, Voice OS checks that the server answers and that an installed model fits in free memory; otherwise it says which is missing. The model gets a small bundle (about 8,000 characters: the start of the README, the dependency file, 60 paths, the first 3 lines of each source file), in a 3,072-token window, and Ollama unloads it a minute later. With Qwen3 0.6B (measured 2026-10-30) one answer took about 75 seconds and the model used about 950 MB while loaded; its answers were short and general.

`ask claude to explain the architecture` uses Claude Opus 5.5 through the Anthropic API instead. It needs `ANTHROPIC_API_KEY`: either in the environment of the Voice OS process (`ANTHROPIC_API_KEY=... ./voice-os`), or on a line `ANTHROPIC_API_KEY=...` in `~/.config/voice-os/.env`, which a window started from the menu or at login also reads. That file is used only when no one else can read it (`chmod 600 ~/.config/voice-os/.env`); otherwise Voice OS says so and sends nothing. `./voice-os check` says whether a key is found, never the key. Voice OS never stores or logs the key. Nothing is sent until you say `approve`: the request names the files that leave the computer, the README, the architecture overview, the dependency files, the file list, and the first 40 lines of each source file, up to about 90,000 characters.

For both, files that look like secrets are never read, every line that looks like it holds a key or password is replaced, and the request says how many lines were replaced and what was left out. Claude gets no tools: its answer is only spoken and shown, and cannot act on the computer. The log keeps the answer's length and the token counts, not the answer. A refusal, a missing key, a rate limit or a network problem is said plainly. Requests opt into Anthropic's server-side fallback, which re-runs a declined request on the model Anthropic picks for that kind of refusal.

## Memory, restarts, and acceptance

The window writes one line a minute to `state/logs/memory.log`: Voice OS, the processes it started (the Piper voice, OCR), and the memory and swap left on the machine. `./voice-os memory` summarizes it, and lists any other Voice OS copy and other assistant runtimes it finds, such as a local `llama-server` or another project's `runtime.launch`, with their memory; it never stops them. When less than 400 MiB is available, the window's hint starts with “Memory is low”. Voice OS kills nothing and changes no system setting. On 2026-10-30, earlyoom ended the whole desktop session by killing its D-Bus daemon. Voice OS was not a target, but it closed with the session.

`state/logs/panel.log` records each start and stop with the reason: “window closed”, “signal SIGTERM” (earlyoom or a logout), “signal SIGHUP” (the session ended), or the error. A start without a stop means the process was killed outright.

`./voice-os hear` checks the microphone itself: press Enter, say a command, and it shows the input level, clipping, and what the command pass and the free pass heard, with their times. Nothing is saved.

`what was i doing` says the last three finished actions, newest first, with their times, from `state/audit.jsonl`, so it works after a restart. Only the goals are spoken (“At 10:11 PM, open ChatGPT”); the log never holds page text or dictated words. Commands run with `./voice-os run` (other programs and the checks use it) are marked “command line” in the log and left out; records from before 2026-10-31 08:30 carry no mark and still count.

The Stop button and a spoken `stop` do the same thing: dictation ends, every waiting approval is dropped — a step's, a form's, a revision's, and the questions to run a model's plan, resume a task or forget task history — a task waiting on a step ends as cancelled, and the running step is cancelled. All approvals go through one broker: one request waits at a time, `approve` grants tier 2 and only `approve submit` grants tier 3, a grant is used once and only for the exact action it was asked for (a step whose arguments or tier changed meanwhile does not run), and requests expire. `state/approvals.jsonl` (mode 600) keeps request ids, tiers and digests, never what was typed.

`scripts/soak.py [minutes]` drives one Voice OS actor through tasks, approvals, Stop, real test runs and code changes on the test suite's fake desktop and stand-in model, sampling memory, threads, descriptors and child processes.

`.venv/bin/python scripts/acceptance_guide.py` walks through docs/MANUAL-ACCEPTANCE.md steps 21–33 with your microphone. For each step it shows what to say, then what Voice OS logged, and records your pass or fail in `state/acceptance/`. It never opens the microphone or touches a window.

`scripts/field_check.py` runs the same features on the real desktop with phrases sent straight to the engine, in windows it opens and closes itself: `firefox`, `mousepad`, `focus`, `code`, `browse`, `github`, `form`, and `windows`. It refuses to start when less than 1.5 GB is free, or when swap is under 10% and less than 2 GB is free.

## Architecture

The design as built is in [docs/architecture/](docs/architecture/system-overview.md): overview and layer map, components, data flow, security, task orchestration, memory, reliability, deployment, and the roadmap.

## Layout

- `src/voice_os/` — the system
- `docs/SPEC.md` — the governing spec
- `requirements/REQUIREMENTS.md` — the original notes
- `state/session.json` — writing session, so resume survives a restart
- `state/audit.jsonl` — action log, without secrets
- `models/` — offline speech models


## Reviewed dictation and revision

The window now has **Commands** and **Draft** modes. Commands runs the existing
allowlisted actions. Draft collects speech as text, even if the words sound like
commands. Edit recognition errors in the draft box, then choose **Insert into
Mousepad**. Exactly one Mousepad window must be open. The button inserts the
reviewed text without reinterpreting spoken punctuation. The draft stays in
memory for review and is retained after insertion; inserting twice duplicates
it. Clear draft explicitly when finished. Closing the window discards this
in-memory draft, so save important text in your editor first.

Hold the button to record; Space also works when the draft editor is not focused.
Escape stops. Leaving the window releases recording. Stop stays available during
processing. No recording starts on launch, and no new speech model downloads
automatically. Existing Vosk recognition accuracy still needs human scoring.

In Commands mode, with Mousepad available:

```text
proofread that
approve
undo last action
replace work with live
reject
```

`proofread that` is bounded offline cleanup: spacing, sentence initials and the
pronoun I. It preserves other word case and does not claim grammar correction.
`replace X with Y` previews literal whole-phrase replacements. Both preserve the
original and wait up to 15 seconds for **approve**. `yes` is not approval. A
changed draft or lost focus blocks replacement. Undo restores the original only
when the current document still matches the applied revision. While a revision
waits, ordinary words are not inserted. Revisions pause ongoing dictation; say
`resume writing` when ready. Revision drafts must fit a complete preview of at most 600 characters;
longer drafts are refused rather than approving hidden changes. Professional rewriting is unavailable
until a language model/provider is approved.

### Model rewrites

`rewrite professionally`, `make it shorter`, `make it more formal`, `make it friendlier` and `fix the grammar` work on your Mousepad draft (up to 600 characters) with the local model: the result is a preview, the editor changes only after `approve`, and `reject` keeps the original. The draft goes only to the model on this computer, and not at all if it looks like it holds a password or key. Without a model, `fix the grammar` is the offline cleanup (`proofread that`).

## Resume drafts from supplied facts

Provide only facts you approve in `state/profile.json`. Supported keys are
`first_name`, `last_name`, `email`, `phone`, `summary`, and lists of strings named
`experience`, `education`, `skills`. Unknown keys are ignored. Do not put secrets
in this file. Keep it private (`chmod 600 state/profile.json`). No personal facts
are generated or inferred.

Say `draft resume`, `read resume draft`, then `save resume draft`. Each save
creates and verifies a new `state/resume-drafts/resume-NNNN.txt`, mode 600, without
overwriting old versions or submitting anything. This is a factual template;
job-specific tailoring and browser resume upload are not implemented.

## Configure, disable, update, and uninstall

- Configuration: approved file roots are in `config/approved-roots.txt`; speech
  model paths are in `src/voice_os/paths.py`. Use `./voice-os --read-only` to
  prohibit writes and launches. Runtime keys belong in environment variables;
  no provider is enabled by this build.
- Start at login and the menu entry: the first time the window opens it asks
  “Start Voice OS when you log in?”. Yes writes `~/.config/autostart/voice-os.desktop`
  and `~/.local/share/applications/voice-os.desktop`; Not now writes nothing.
  Settings → “Start Voice OS when I log in” turns it on or off later. From a
  terminal: `./voice-os install [--autostart]`, `./voice-os autostart on|off|status`,
  `./voice-os uninstall` (or `scripts/install.sh`, `scripts/uninstall.sh`,
  `scripts/diagnose.sh`). An entry that Voice OS did not write is left alone.
  When started without a terminal, errors go to `state/logs/panel.log`; what you
  said is not written there.
- Disable/shutdown: release Hold to talk, press Stop, then close Voice OS. There
  is no background service. Closing cancels its worker.
- Update: close Voice OS, review and commit/back up your local changes, then
  review upstream changes before pulling and rerun `.venv/bin/python -m pytest -q`.
  Install changed dependencies only after approval. The checked-in configuration
  pins the observed Vosk version. GTK and desktop tools come from the OS.
- Uninstall: close Voice OS, run `./voice-os uninstall` to remove the menu and
  start-at-login entries, and remove its repository/virtual environment only
  after backing up `state/` drafts/profile and anything else you need. No system
  package removal is required. An add-on installed in a throwaway Firefox
  profile remains confined to that profile; remove it using Firefox's own UI.

Do not install dependencies or models automatically. If you approve a fresh
Python environment setup, the commands are:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
```

Engineering checks:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m mypy --strict src/
.venv/bin/python -m ruff check src/ tests/
./voice-os check
```

Strict typing currently fails and Ruff is unavailable in the inspected environment.
See `docs/STATUS.md` and `docs/TESTLOG.md` for actual evidence and remaining
manual acceptance. Passing unit tests does not certify live dictation or browser
insertion. Full-spec readiness is not yet claimed.
