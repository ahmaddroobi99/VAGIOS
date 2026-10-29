# Voice OS

Speech is the input. The system types, or it carries out an action.

The governing spec is [docs/SPEC.md](docs/SPEC.md). The original notes are in [requirements/REQUIREMENTS.md](requirements/REQUIREMENTS.md).

## Run

```bash
./voice-os
```

That opens a small window titled Voice OS and leaves the microphone off. Hold **Hold to talk**, or hold Space while the window is focused. Release to send. The lamp is red only while audio is being recorded. Replies are spoken by Ryan, the Piper voice `en_US-ryan-medium`, using the voice file already on this computer. The window is black and orange. SoundCloud does not publish this voice. Say `amy voice` to use Amy again, or `sound cloud voice` to use Ryan. If the voice file or Piper is missing, espeak speaks instead.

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

`open rock` opens https://grok.com/ in Firefox. The small speech model does not know the word grok, and it hears that name as rock. `open claude` opens Claude. `open chat gee pee tee` opens ChatGPT. `open google docs` opens Google Docs. `open co lab` opens Colab. `open git hub`, `open you tube`, `open gmail`, `open wikipedia`, `open maps`, `open calendar`, and `open google drive` open those pages the same way. Each address comes from that list. `open firefox` still only focuses a Firefox window that is already open. It does not start a new one. `search the web for cats` opens that search on DuckDuckGo. `search git hub for voice os` opens a repository search on https://github.com/search. `search git hub code for`, `search git hub issues for`, and `search git hub users for` choose the code, issue, or people list. The host and the list are chosen in code. A spoken address is refused. GitHub may ask you to sign in before code search shows results. Voice OS does not sign in and does not press Enter. `search claude` and `search google maps` open those pages. After Maps is open, say a place such as `home`, `downtown`, or `beach`, or say `search google maps for beach`. That opens `https://maps.google.com/maps?q=beach`. The place is not taken as an address. After YouTube is open, say a topic such as `cats`. That opens `https://www.youtube.com/results?search_query=cats`. Say `channels` or `playlists` to switch that same topic. Say `watch later`, `my subscriptions`, or `my playlists` to open those lists. Voice OS cannot see the suggestions, Subscribe, Save, or which of your playlists is which, so it will not click them and it will not download a video. After Wikipedia, Google Drive, Google Calendar, or Gmail is open, the next words search that site. Gmail search does not send mail. `new email` opens a Gmail compose page. The next words are pasted into the message box. Voice OS clicks that box. It does not press Enter and it does not send. `start a brainstorm` collects spoken ideas, `gather requirements` collects requirements, and `apply the notes` pastes them into ChatGPT, Grok, Claude, Docs, Colab, Mousepad, or that new email. If none of those is open, it reads the notes and types nothing. After GitHub is open, the next words search repositories, and `code`, `issues`, or `users` switches the list. After Grok, Claude, ChatGPT, Docs, or Colab is open, the next words are typed into the text field. Enter is not pressed. A terminal is not typed into. `find cancel token` still searches this project. After a page is open, a left-panel or footer name such as `you tube history`, `gmail inbox`, `calendar week`, or `my drive` opens that part of the same site. Say `left panel` or `footer` to hear the names. A dropdown is not clicked, because the menu cannot be seen, and a footer link that leaves the site is not opened. `what can I say` speaks the list. The window shows the same list, the next step, and a reply when listening is paused.

`start writing` on Grok, Claude, ChatGPT, Google Docs, or Colab clicks that page’s text area and pastes. The chat click stays in the left side of the bottom box, away from Send. Docs is clicked in the page body. Colab is clicked in the cell, away from the run button. It does not press Enter, so it does not send a chat or run a cell. It cannot read the page back, so it cannot prove the words landed. On any other page it still pastes only, and you click the field yourself. `undo last action` will not press Ctrl+Z on a web page.

`open firefox` focuses a Firefox window that is already open. It does not start a new one. Words in front still count, as in “can you open mozilla firefox”. A phrase that is only the name counts too, so a misheard “oh been mozilla firefox” focuses Firefox. `open vscode` focuses Visual Studio Code, or starts it when that window is absent. `focus` never starts a program. Any other program name is refused.

`start writing` inserts the next phrase when Mousepad is the active window. It says “Writing in Mousepad.” `write hello period` inserts “Hello.” into that window. `read that` reads the editor back. `stop writing` ends that mode. `pause writing` pauses inserts and still allows “open mousepad”. A terminal, a tiny placeholder, or a missing window is not typed into. On Grok, Claude, ChatGPT, Docs, or Colab, `start writing` clicks the text field and types into that page. It does not press Enter. Proofreading is not included.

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

## Layout

- `src/voice_os/` — the system
- `docs/SPEC.md` — the governing spec
- `requirements/REQUIREMENTS.md` — the original notes
- `state/session.json` — writing session, so resume survives a restart
- `state/audit.jsonl` — action log, without secrets
- `models/` — offline speech models
