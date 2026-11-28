# Voice OS

Speech is the input. The system types, or it carries out an action.

Start here: [docs/AIOS_MASTER.md](docs/AIOS_MASTER.md) — the whole project in one document.

The governing spec is [docs/SPEC.md](docs/SPEC.md). The original notes are in [requirements/REQUIREMENTS.md](requirements/REQUIREMENTS.md).

More to read:

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): start, speak, dictate, stop, approve, resume, and what to do when something goes wrong.
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md): every capability, its tier, and phrases that reach it. `scripts/capability_catalog.py` writes it from the code; do not edit it by hand.
- [docs/TRACEABILITY.md](docs/TRACEABILITY.md): each requirement, the code that meets it, and its test, as of 2026-11-03.
  It is superseded by `docs/aios/FINAL_REQUIREMENTS_TRACEABILITY.md` and its tables under `docs/aios/requirements/`
  (from branch `docs/requirements-final`, merged into `integrate/finish-2026-11-22` after `250b2449`).
- [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md): what is missing, what is limited, and what was never tried live.
- [CHANGELOG.md](CHANGELOG.md): version 1.0.0, what each merge brought, and what an upgrade changes in `state/`.
- [docs/runbooks/](docs/runbooks/README.md): what to do when `./voice-os check` reports a failure.

**Where this work stands (2026-11-22).** Version 1.0.0 ([CHANGELOG.md](CHANGELOG.md)). The code this README
describes is the integration branch `integrate/finish-2026-11-22` at `250b2449`, a local branch: merging it into
`main` and pushing wait for Ahmad's word. Automated tests run on fakes; results are in [docs/TESTLOG.md](docs/TESTLOG.md)
and the entries not yet collected into it, `docs/log.d/*.testlog.md`. Live browser, microphone and desktop acceptance
remains MANUAL-PENDING ([docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](docs/HARDWARE_ACCEPTANCE_CHECKLIST.md)); what is
missing or limited is in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md).

An approval now covers the prepared command, its target and its preview. If the window, tab, process, file,
repository or proposed summary content changes, ask for the command again to review a fresh approval.
Installer and archive result links require `approve submit`. Multi-step plans refuse actor-only commands
(such as form fill/submit and the fix loop) before any step runs; these remain available as separate spoken
commands. Older stored action-spec formats are refused and require a fresh plan.

## Run

### Prerequisites

What Voice OS needs. `./voice-os check` (`src/voice_os/__main__.py`, `_check`) checks the speech models, the tools,
the microphone and GTK of this list:

- An X11 desktop session (see [Supported desktop](#supported-desktop)).
- Python 3.14 (`pyproject.toml`: `requires-python = ">=3.14"`) in this repository's `.venv`, made with
  `--system-site-packages` so it sees GTK and accessibility from the system, holding `vosk==0.3.45` and
  `anthropic==1.15.0` (`requirements.txt`). Run Voice OS with `./voice-os`, which uses that `.venv`.
- The programs `check` looks up on `PATH`: `arecord` (package `alsa-utils`), `xdotool`, `tesseract`
  (`tesseract-ocr`), `xclip`, `espeak`, `firefox` and `import` (`imagemagick`). Window reads also use `wmctrl`
  (package `wmctrl`) and `xprop` (`x11-utils`), which `check` does not look up.
- GTK 3 for Python (`python3-gi`, `gir1.2-gtk-3.0`): `check` exits 1 without it. Accessibility (`pyatspi`, package
  `python3-pyatspi`) is optional: without it, field resume uses the keyboard.
- The offline speech models in `models/`, which are not in git: `models/vosk-model-small-en-us-0.15` for commands
  (required) and `models/vosk-model-en-us-0.22-lgraph` for dictation (optional; the small one is used without it).
- A microphone that `arecord -l` lists.
- Optional: the Piper voice Amy (espeak speaks when Piper or the voice file is missing), a model for open requests (an
  Ollama server on this computer, or provider keys in `~/.config/voice-os/.env`, mode 600; see `config/agent.txt`),
  and the Firefox Bridge add-on (`browser-extension/voice-os-bridge`).

`./voice-os check` prints a line for each speech model, each tool it looks up, the voice, the microphone, the
speaker, the desktop session, the host (CPU, memory, graphics and a tier), accessibility and GTK, and exits 1 when a
speech model, a tool, the microphone or GTK is missing, or when the CPU model or the memory total cannot be read
(`Tier: none (…)`). Its other lines (no speaker, the desktop session, accessibility, the approved projects, the model
chain, what may go to a cloud model, the Claude key, hands-free listening and start at login) never change the exit
code. [docs/runbooks/](docs/runbooks/README.md) has the fix for each failure. Installing
a package or downloading a model is Ahmad's decision: Voice OS does neither (AGENTS.md section 3).

### Supported desktop

Voice OS supports an **X11** session; it is developed and run on Ubuntu 26.04 with the **Xfce** desktop (Xubuntu)
under X11 (`docs/ENV.md`: `XDG_SESSION_TYPE=x11`, `XDG_CURRENT_DESKTOP=XFCE`). **Wayland is not supported.** Voice OS
reads windows and acts on them with `xdotool` (keys, typing, clicks, the window in front), `wmctrl` (listing and
activating windows) and `xprop` (window properties), and its orb is an X11 override-redirect window. These talk to the
X server: under Wayland they cannot see or drive other applications' windows, so window reads, typing, clicks and
their checks fail. There is no Wayland layer (`docs/ARCHITECTURE.md` section 14; detailed-a DES-010).
`./voice-os check` prints a `Desktop session:` line from `XDG_SESSION_TYPE` (`sysinfo.desktop_session_line`), which
warns on Wayland or when the type is not set; it is a warning and does not change the exit code. On a Wayland login,
choose an X11 (Xfce) session at the login screen instead.

### From a clean checkout to a running Layla

One procedure, in order. It was written on 2026-11-27 from the code at `820742e3` (each step names the file that
runs it) and from this laptop, where everything was already installed. **It has never been tried on a clean machine
(MANUAL-PENDING).** Steps 1 to 4 install or download things: each is Ahmad's decision (AGENTS.md section 3), and
Voice OS never does any of them itself.

1. **System packages** (Ubuntu 26.04 names; each is installed on this laptop, `dpkg-query -W`, 2026-11-27). Needs
   Ahmad's word:

   ```bash
   sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 python3-pyatspi \
     alsa-utils xdotool wmctrl x11-utils tesseract-ocr xclip espeak imagemagick firefox
   ```

   Python itself is the system `python3` (3.14 on Ubuntu 26.04, `docs/ENV.md`). What each package is for is under
   [Prerequisites](#prerequisites) and in [docs/runbooks/tool-missing.md](docs/runbooks/tool-missing.md).
2. **The `.venv`**, with the command the launcher itself prints when it is missing (`voice-os`, the shell script at
   the top of the checkout). Run in the checkout; `pip` downloads `vosk` and `anthropic`, so it needs Ahmad's word:

   ```bash
   python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
   ```

   Without `.venv/bin/python`, every `./voice-os` command prints `Missing <checkout>/.venv. Create it with: …` and
   exits 1. Without `--system-site-packages` the venv cannot see GTK, and `check` prints `GTK: MISSING`.
3. **The speech models** go in `models/` in the checkout (not in git: `.gitignore` lists `/models`), one folder per
   model, unpacked so that its `conf` folder is directly inside (`src/voice_os/paths.py`):
   - `models/vosk-model-small-en-us-0.15/` — required: every command is heard with it.
   - `models/vosk-model-en-us-0.22-lgraph/` — optional: dictation uses it when it is there, the small one otherwise.

   Downloading them is Ahmad's step; Voice OS never downloads a model (`stt.ensure_model`). Where they come from and
   the commands are in [docs/runbooks/speech-model-missing.md](docs/runbooks/speech-model-missing.md). In a worktree,
   link the main checkout's `models/` instead.
4. **Optional:** a model for open requests (an Ollama server on this computer, or your provider keys in
   `~/.config/voice-os/.env`, mode 600; `config/agent.txt` says which); without one, the fixed commands still work.
   The Firefox Bridge add-on (`browser-extension/voice-os-bridge`, see its README). The Piper voice: its paths are
   fixed in `src/voice_os/speech.py` to a folder of this laptop (`/home/ahmad/Projects/ClassroomOS/…`), so on any
   other machine espeak speaks.
5. **Check:**

   ```bash
   ./voice-os check
   ```

   It must exit 0. A failing line (`MISSING`, `missing at`, `Microphone: none listed`, `Tier: none (…)`) has its fix
   in [docs/runbooks/](docs/runbooks/README.md); the `Desktop session:` line must say `X11`. To hear what the
   microphone gives, `./voice-os hear` records about 4 seconds after Enter and prints what it heard; nothing is saved.
6. **Menu entry (optional):**

   ```bash
   ./voice-os install               # or: ./voice-os install --autostart
   ```

   It writes `~/.local/share/applications/voice-os.desktop`, shown in the applications menu as **Layla**, which starts
   this checkout's `./voice-os`; `--autostart` also writes `~/.config/autostart/voice-os.desktop`
   (`src/voice_os/lifecycle.py`). It prints `Layla is in the applications menu.`, and leaves alone (exit 1) an entry
   there that Voice OS did not write. `./voice-os uninstall` removes both.
7. **First start**, from a terminal in an X11 session (or from the menu entry **Layla**):

   ```bash
   ./voice-os
   ```

   The orb appears at the bottom of the window in front; the details window stays hidden (right-click the orb to show
   it). Listening is on from the first start (`lifecycle.hands_free_wanted`), so the orb's lamp is red: the microphone
   is on. Without a display it prints `The status window needs a graphical session.`; when one Voice OS already runs it
   prints `Voice OS is already running.` and shows that one's details window. The first time the details window
   shows, it asks **Start Layla when you log in?** (**Yes** or **Not now**).
8. **First spoken command:** say `what can I say`. It is a simple command, so it needs no name: Layla speaks a short
   overview, who she is, what she can do, and then “Say help with, then a topic: sites, video, writing, windows, code,
   files, or everyday.” `help with sites` speaks one topic's commands, `Layla, list every command` (it needs her
   name) speaks them all, and the details window lists every phrase. Then try one with her name:
   `Layla, search the web for cats`. When nothing happens, see [docs/USER_GUIDE.md](docs/USER_GUIDE.md) section 7, "Nothing happens".
9. **Quit:** right-click the orb, then Settings → **Quit Layla** in the details window. Started from a terminal,
   Ctrl+C there quits too (`panel.py` handles SIGINT, SIGTERM and SIGHUP). Closing the details window only hides it.

### Start

```bash
./voice-os
```

What shows is the **orb**: a small dark pill 16 pixels above the bottom centre of the window you are using. It follows that window as it moves or as another one comes to the front. It shows what Voice OS heard (only words meant for it), what it answered, where you are (“VS Code · OS · parse.py ●”), the plan step (“Step 2 of 5: …”), and any approval or question that waits. It grows upward while a reply, a question or an approval shows; a reply folds away after about 10 seconds. The orb never takes the keyboard, so the window you are in keeps it. **Left click** the orb to turn listening on or off. **Right click** it to show or hide the details window. While Voice OS works, your clicks pass through the orb.

The orb's circle has the colour of the lamp: grey while the microphone is off, red while it is on, orange while Voice OS works or is paused, blue while it speaks, purple while an approval waits, and for a few seconds after an action green (Done), dark red (Failed, Refused) or orange (Stopped, Unconfirmed). It pulses only while Voice OS listens, speaks or works. When the microphone is on while the circle has another colour, a red dot on the circle says so.

The **details window** is the big window from before: the transcript, the plan, a waiting approval, the Pause and Stop buttons, the phrase list and Settings. It is hidden at start. A right click on the orb, `show the details`, or starting `./voice-os` again shows it; only one Voice OS runs at a time. `hide the details`, another right click, or the window's close button hides it, and Voice OS keeps running. To end Voice OS, use Settings → **Quit Layla** in the details window. Settings → **Open this window when Layla starts** opens it together with the orb; it is kept as `"ui": "window"` in `state/settings.json`.

The assistant is called **Layla** (2026-11-10; the program and its folder keep the name Voice OS). Listening is on unless you turned it off: Settings → **Hands-free: listen for commands** is the same switch as the orb's left click, and “hands free on” or “off” turns it by voice. Simple commands need no name (Ahmad, 2026-11-14): one fixed command that needs no approval and changes no data, such as “open Firefox”, “scroll down” or “what can I say”, acts as you say it, while other talk around you is ignored. Anything else starts with her name (“Layla”, “hey Layla”, “hi Layla”, “hello Layla”, “ok Layla”; the older “AIOS” and “computer” still work): a command with your own words (“Layla, search for robotics”), several at once, anything that asks for approval, writing, autopilot and a question for the model; and “Layla, approve submit” (or the button) for tier 3. After a named command, more commands need no name until 30 seconds of quiet, and “that's all” ends the conversation; see [Hands-free listening](#hands-free-listening). “Layla, pause listening” or **Pause** pauses her: in hands-free she then listens only for “Layla, resume” (the orb says so) and drops every other word; **Resume** or that phrase goes on. “Layla, hands free off” turns the microphone off. Holding Space while the details window has the keyboard still records one phrase; then the name is optional, and “stop AIOS” stops. New here? Read [docs/USER_GUIDE.md](docs/USER_GUIDE.md) or [docs/MORNING.md](docs/MORNING.md) first. Layla speaks with Amy, the female Piper voice `en_US-amy-medium`, using the voice file already on this computer. Say `ryan voice` (or `sound cloud voice`) to use Ryan, and `female voice` or `amy voice` for Layla's voice again. If the voice file or Piper is missing, espeak speaks instead, with its female variant for Layla.

The orb, its colours and the details window are covered by tests with fakes (`tests/test_orb.py`); none of them has been seen on the screen yet (MANUAL-PENDING).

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

`open rock` opens https://grok.com/ in Firefox. The small speech model does not know the word grok, and it hears that name as rock. `open claude` opens Claude. `open chat gee pee tee` opens ChatGPT. `open google docs` opens Google Docs. `open co lab` opens Colab. `open git hub`, `open you tube`, `open gmail`, `open wikipedia`, `open maps`, `open calendar`, and `open google drive` open those pages the same way. Each address comes from that list. `open firefox` focuses the Firefox window you have, or starts Firefox when none is open. `search the web for cats` opens that search on DuckDuckGo. `search git hub for voice os` opens a repository search on https://github.com/search. `search git hub code for`, `search git hub issues for`, and `search git hub users for` choose the code, issue, or people list. The host and the list are chosen in code. A spoken address is refused. GitHub may ask you to sign in before code search shows results. Voice OS does not sign in and does not press Enter. `search claude` and `search google maps` open those pages. After Maps is open, say a place such as `home`, `downtown`, or `beach`, or say `search google maps for beach`. That opens `https://maps.google.com/maps?q=beach`. The place is not taken as an address. After YouTube is open, say a topic such as `cats`. That opens `https://www.youtube.com/results?search_query=cats`. Say `channels` or `playlists` to switch that same topic. Say `watch later`, `my subscriptions`, or `my playlists` to open those lists. Say `play the second video` to play a result; see [Video, sound, and the page](#video-sound-and-the-page). Voice OS cannot see Subscribe, Save, or which of your playlists is which, so it will not click them, and it will not download a video. After Wikipedia, Google Drive, Google Calendar, or Gmail is open, the next words search that site. Gmail search does not send mail. `new email` opens a Gmail compose page. The next words are pasted into the message box. Voice OS clicks that box. It does not press Enter and it does not send. `start a brainstorm` collects spoken ideas, `gather requirements` collects requirements, and `apply the notes` pastes them into ChatGPT, Grok, Claude, Docs, Colab, Mousepad, or that new email. If none of those is open, it reads the notes and types nothing. After GitHub is open, the next words search repositories, and `code`, `issues`, or `users` switches the list. After Grok, Claude, ChatGPT, Docs, or Colab is open, the next words are typed into the text field. Enter is not pressed. A terminal is not typed into. `find cancel token` still searches this project. After a page is open, a left-panel or footer name such as `you tube history`, `gmail inbox`, `calendar week`, or `my drive` opens that part of the same site. Say `left panel` or `footer` to hear the names. A dropdown is not clicked, because the menu cannot be seen, and a footer link that leaves the site is not opened. `what can I say` speaks the list. The details window shows the same list, the next step, and a reply when listening is paused.

`start writing` on Grok, Claude, ChatGPT, Google Docs, or Colab clicks that page’s text area and pastes. The chat click stays in the left side of the bottom box, away from Send. Docs is clicked in the page body. Colab is clicked in the cell, away from the run button. It does not press Enter, so it does not send a chat or run a cell. It cannot read the page back, so it cannot prove the words landed. On any other page it still pastes only, and you click the field yourself. `undo last action` will not press Ctrl+Z on a web page.

`open firefox` focuses a Firefox window that is already open, or starts your normal Firefox when none is, and waits up to 30 seconds for its window. Words in front still count, as in “can you open mozilla firefox”. A phrase that is only the name counts too, so a misheard “oh been mozilla firefox” focuses Firefox. `open vscode` focuses Visual Studio Code, or starts it when that window is absent. `focus` never starts a program, and it knows only these programs. Any other name after `open` is looked up as an installed app, then on the web; see [Sites and apps by name](#sites-and-apps-by-name).

`start writing` inserts the next phrase when Mousepad is the active window. It says “Writing in Mousepad.” `write hello period` inserts “Hello.” into that window. `read that` reads the editor back. `stop writing` ends that mode. `pause writing` pauses inserts and still allows “open mousepad”. A terminal, a tiny placeholder, or a missing window is not typed into. On Grok, Claude, ChatGPT, Docs, or Colab, `start writing` clicks the text field and types into that page. It does not press Enter. Offline typography cleanup is available with `proofread that`; full grammar/professional rewriting still requires an approved model provider.

`review the form` names the fields in the focused window. `fill the form my first name is ada` previews the values and waits. Say `approve` to write them. That approval fills the named fields and does not press Submit. `yes` does not fill. `change email to ada at example dot com` replaces the preview before you approve. `submit the form` only asks for `approve submit`. That exact phrase is the one that presses the button. A password field stays blank. A field you did not name stays blank. `fill the form from my profile` reads `state/profile.json` when you have written that file. Voice OS does not create it and does not invent a name or an email. The form it can fill is a local window whose fields are exposed to accessibility. It does not fill a Firefox page.

`what did you hear` repeats the last transcript. `what are you about to do` and `why do you need approval` describe a step that is waiting. `what failed` reads the last unverified log line. `cancel everything` stops the current action. `undo last action` removes the last dictated phrase when one exists. An open, a focus, and a file read are left as they are, and the reply is “There is no safe undo.” The details window keeps the transcript, the plan, a waiting approval, and the last reply on their own lines.

`./voice-os run "what did you hear"` uses that same actor. Each run is a new process, so a fresh run has not heard an earlier phrase. The running Voice OS remembers across commands.

`explain this project` reads only the roots in `config/approved-roots.txt`. The default root is this repository, named `voice-os`. It names the entry point, the test directory, and the dependency file, and it cites those paths. `find cancel token` lists matching paths inside that root. `read the file readme dot md` summarizes that one file. `plan a change` speaks a plan and does not edit. `edit the file readme` is refused. A path outside the root, a path in `state/` or `models/`, and a secret-looking file are not read. Text inside a file is quoted. It cannot approve an action or add a command.

`download the ublock origin extension` looks up the exact listing and the publisher. It then waits. Say `approve submit` on the next hold (since 2026-11-11 an add-on install is tier 3, as installing a VS Code extension is); `yes` or a plain `approve` does not install it. The browser that opens is a throwaway profile at `state/firefox-m3-profile`; `--profile` takes only a folder named `state/firefox-<name>`, any other folder is refused. Only `https://addons.mozilla.org` pages are opened: an address with a backslash, a space or line break, a user name or a port is refused, and before Add to Firefox is pressed the page's address is read from the address bar (your clipboard is put back); if the page left addons.mozilla.org, or its address cannot be read, nothing is pressed and Voice OS says so. Voice OS clicks Add to Firefox, then the browser’s own Add button: only in Firefox's install prompt whose heading reads “Add <that add-on>?”, and only on the Add word it read there beside Cancel. If the prompt names another add-on, or its Add cannot be read, nothing is clicked and Voice OS says the add-on was not installed. It does not install into the daily Firefox profile. If that extension is already enabled in the throwaway profile, Voice OS says so and leaves it installed. One sentence does not install an extension. `download the app and open git` is that same add-on install, and after it is verified Voice OS opens GitHub. Say the add-on name in the phrase, as in `download the app called u block origin and open git`. It does not install a desktop program. The install can take a minute or two. `open git` opens GitHub.

Each open is planned, permission-checked, verified against the active window, and appended to `state/audit.jsonl`.

```bash
./voice-os run --dry-run "open mousepad"
./voice-os run --read-only "open mousepad"
./voice-os --read-only
./voice-os check
```

`--dry-run` speaks the plan and does not touch the desktop or the files. `--read-only` allows “read the screen” and approved-file reads, and it refuses opening an app.

`./voice-os run --dry-run "download the ublock origin extension"` names the extension and does not open Firefox.

`./voice-os listen` is the earlier open-microphone mode. Say "computer", then the request. A download in that mode also waits for "approve". The approve has to be heard by the same process. A later `./voice-os run approve` does not continue an install from a process that has already exited. Its writing (“start writing”) has no approval step, so it never presses Enter, which can send or submit: “new line”, “new paragraph”, and words that contain them are refused, and nothing is typed. For line breaks, use dictation in the Voice OS window, which checks the field first; sending there waits for “approve submit”. It does not write into a terminal, and `./voice-os --read-only listen` types nothing.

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

Listening (Settings → **Hands-free: listen for commands**, or a left click on the orb) keeps the microphone on, so you hold nothing. The lamp then says Hands-free and stays red, because the microphone is on. A simple command needs no name (2026-11-14): one whole fixed command that needs no approval and is no click, writing or change to data (forget, discard, cancel, copy, summarize and close a tab need the name), such as “open Firefox”, “scroll down”, “pause the video” or “what can I say”. While an approval waits, and for anything else, start with the name: “Layla, search for robotics”, “AIOS, open Firefox”, or “computer, open Firefox”. The small speech model hears “AIOS” as several short sounds, so one of them alone, such as “and” or “I” at the start of a sentence, never counts. For 8 seconds after the reply to a named command, the next words need no name (“AIOS, open YouTube” … “search for robotics”). Another command in that time starts the 8 seconds again after its reply; free words, such as a search topic or words typed into a chat page, act once and do not, so talk near the microphone cannot keep the window open. Other speech without the name is shown in the details window as “not for me” and nothing runs. While anything waits for approval (a form preview included), only its answers, stop words and speech with the name act, so a correction such as “change email to …” then starts with “Layla”. Without the name, only simple commands and these act: stop words, “approve” or “reject” while something waits (“approve submit”, tier 3, always needs her name: “Layla, approve submit”, or “Layla” and then the words, or the button; “AIOS” and “computer” do not count, and without the name she answers “Say Layla, approve submit. Nothing has been sent.”), “yes” or “no” to the VS Code question, and dictation while it is on (your words are typed into the field you proved, as with the button; say “stop dictation” to end it).

Listening pauses while Voice OS speaks and for 0.6 seconds after, and gives the microphone to Space while you hold it in the details window. “AIOS, pause listening” or the Pause button turns the microphone off; click Resume, or say “resume listening”. Heard words are not written to disk. The setting is kept in `state/settings.json` as `hands_free`.

Names that only the web fallback knows ([Sites and apps by name](#sites-and-apps-by-name)) need more care, because everyday sentences start the same way. In the 30-second conversation, such an open counts only when it starts with its verb: “open lichess” acts, while “so I go to Paris” or “now go to the office” is talk and runs nothing. After the short sounds the model hears for “AIOS”, an open of such a name, or of a popular site only the catalog knows, never counts as the name: “and I go to Amazon” and “and I open the calculator” run nothing, while “and I open YouTube” still opens YouTube. These rules have tests (`tests/test_handsfree.py`) and have not been tried by voice (MANUAL-PENDING).

## What is on the screen

```text
what is on my screen
describe my screen
what windows are open
```

The details window's **Screen** line, and the orb's second line, say where you are, from window titles every 3 seconds: “VS Code · OS · parse.py ●”, “Firefox · YouTube · search: cats”, “Files · Lab Projects”. `what is on my screen` names the program in front and its page, reads its first words with OCR, and lists the other open windows; it took 0.38 seconds on a test window. `describe my screen` gives the words OCR read on the front window to the local model for a short description; it runs on this computer and can take a minute. Only the window in front of Voice OS is read. Its screenshot is deleted as soon as it is read, lines that look like keys or passwords are replaced, and the log keeps only how many characters were read.

## Where you are

```text
where am i
what is this
describe this window
read the explorer
read the status bar
read the tabs
what tabs are open
```

`where am i` says which app is in front and what its title names: the file and workspace in VS Code, the site and kind of page in Firefox (a YouTube video or search, a GitHub repository and its issues, DuckDuckGo results, an arXiv paper), the folder in the file manager, the file in Mousepad. In VS Code and Firefox it also reads the window with OCR and names the parts that are open: “You are in VS Code, in the OS workspace, editing parse.py, not saved.” then, for example, “The explorer is open on the left; Chat, Claude Code and Codex are on the right. Status bar: branch main with changes not committed, no errors or warnings, line 1, column 1, Plain Text.” `read the explorer` reads the names in VS Code's side bar, but only while it shows the Explorer: at most 12 folders and 12 files, then “and N more”. With another view open it says which one and reads nothing. `read the status bar` reads VS Code's status bar. `read the tabs` reads VS Code's editor tabs or Firefox's tab strip.

Nothing in front changes: no click, key or focus. A terminal is never read, only its title, and what VS Code's panel shows is never said. Lines that look like keys or passwords are left out, each screenshot is deleted as soon as it is read, and the audit log keeps only how many characters were said. The reading was calibrated on one VS Code window (1.143, 1920×1032, light theme) and one Firefox capture; other themes and layouts were not tried. Every reply on the real desktop is MANUAL-PENDING.

## Computer and project questions

```text
what is my ip address
which ports are open
list the processes
how long has the computer been on
how many cores do i have
show disk usage
which wifi am i on
is git installed
which branch am i on
show the last five commits
list the files named readme
grep for kalman
count the lines in parse dot py
```

Each question becomes exactly one command line from a fixed table (`ip -brief address`, `ss -tuln`, `uptime -p`, `git log --oneline -5` …), with no model involved. The line runs the way `run command …` runs one: through the allowlist in `src/voice_os/commands.py`, as an argument list with no shell, in its own process group, with a time limit and without secret-looking environment variables. Only reading lines are made (tier 0). The answer is short: a list stops at 10 and says how many more, a secret-looking line is withheld, and `grep for …` (or `which lines mention …`) says files and line numbers, never the text. The full output goes to `state/commands/` (mode 600).

Questions about this computer need no project. Questions about git and files run in the approved project in view, or the one you name (`show the branches of classroom os`). Name a file with its extension (`parse dot py`). Search words such as token, secret and password are refused. Phrases that already meant something keep their meaning: `what is running` lists the open windows, `show the files` opens the file manager, `show the git status` and `what changed in the project` give the read-only git summary, `what is using my memory` and `how much disk space do i have` read `/proc` and the home disk, and `find files named …` and `search the code for …` search the approved files. Asking these by voice is MANUAL-PENDING.

## Windows

```text
maximize it
minimize vs code
restore firefox
close this window
approve
```

`maximize`, `minimize` and `restore` act on the window you were using (the one under Voice OS) when you say `it`, `this window` or nothing, or on the front window of an app Voice OS can open, such as `firefox`, `vs code` or `mousepad`. The Voice OS window itself is never touched. Each change is read back from the window manager. `close this window` or `close firefox` waits for `approve`; the window is then asked to close as its title-bar button would. When the program asks about unsaved work, the window stays open and Voice OS says so; it does not answer that question for you. The speech model does not know “unmaximize”; say `restore`.

## Programs: responding, quit and restart

```text
is firefox responding
quit mousepad
approve
force quit mousepad
approve
restart mousepad
approve
```

These work for the programs Voice OS opens itself: Mousepad, Firefox, VS Code, Files and the task manager. The terminal is left out, because the programs running in it would end with it. `is firefox responding` (also `… frozen`, `… stuck`) asks the program's windows the window manager's own question (`_NET_WM_PING`) and reads the state and CPU use of its processes from `/proc`. A window that does not answer within 2 seconds is not responding. Where a window cannot be asked, the answer comes from `/proc` alone and says that a frozen window can look idle. This only reads (tier 0).

`quit mousepad` (also `exit …`, `end the … process`) asks first: “Say approve to quit Mousepad; unsaved work in it may be lost.” For Files the question says that every file manager window closes and a copy or move in progress stops. After `approve`, the program's own processes get SIGTERM, and for 5 seconds Voice OS checks in `/proc` that they ended. `force quit mousepad` sends SIGKILL. It needs its own `approve`, and it works only within 2 minutes of a quit in this session that left the same processes running; otherwise it says “Say quit mousepad first.” `restart mousepad` quits after `approve`, then opens the program again with the same memory check as `open mousepad`.

A process is never named by its number: `kill process 1234` is refused, and `kill firefox` answers “Say quit firefox. If it does not quit, say force quit firefox.” PID 1, kernel threads, other users' processes, the desktop session's programs, Voice OS itself, and the program Voice OS runs inside (VS Code, when Voice OS was started from its terminal) are never signalled. `close firefox` still closes its window, after `approve`, as before. Nothing here was tried on the real desktop: the ping helper (`src/voice_os/xping.py`) has never run against the real display, and the check that stops and restarts Mousepad is MANUAL-PENDING.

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

`click save` first looks in the accessibility tree of the window you were using (GTK programs such as Mousepad, Thunar and file dialogs; VS Code only when started with `--force-renderer-accessibility`; snap Firefox is not in it) for a showing, enabled button, menu item, link or tab whose name holds your words — icon buttons count by their accessible name — and otherwise reads the window with OCR, finds the words you said, and clicks their middle. An open menu's readable matches take priority over controls behind the menu, and only the one window whose title matches is searched (two windows with the same title, or none, means no accessible targets). Two accessible matches are named with their roles (“a menu item and a button”), and nothing is clicked until you say which. `what can i click` reads the named controls of the window in use, grouped (“menus: File, Edit, View; buttons: Open Parent, Home, Search for Files…” in Thunar), when its program is in the accessibility tree; with the Firefox add-on it lists the page's controls (its text fields and options by their labels too) and the browser's own, saying which came from the browser bridge and which from the accessibility tree; a window that names no controls gets the short phrases read on it with OCR (“I read these on the screen: File, Edit, Save”), never a terminal's, and never a row that looks like a password or key. `where is the save button` (or link, tab, box, menu, icon; or `where is save on the screen`) says where that control is in the window, which source saw it (the browser bridge, the accessibility tree, or OCR with its confidence) and whether clicking it waits for `approve submit`, or that it is not visible; it only reads, and nothing is pointed at or clicked. A name is said after “labelled” or “that reads” (“There is a push button labelled Save in the middle of Mousepad…”), so you hear where the page's own words begin; a name that holds more than your words is described, never spoken back as a command to say. When the window's title or size changed while it was being read, or the reading took too long, Voice OS says so and asks you to ask again; a page that only scrolled meanwhile is not noticed, so the position can be out of date (a click reads the window again first). `stop` ends these readings at once, OCR included, and also the screen reads of `click`, `show numbers` and `click here`. Where two sources report the same place, the more exact one names it: the browser bridge, then the accessibility tree, then OCR. The screenshot is deleted as soon as it is read. The words must appear in exactly one place; when they appear more than once, Voice OS says how many and you say `click the first save` or `click the second save` (top to bottom, up to the fifth, or `the last`). A click counts only when something visible changed afterwards: the title, the window in front, or a small picture of the window taken with the pointer already resting on the control, so a hover colour alone does not count. When nothing changed, or the window was no longer shown afterwards (which proves nothing about what the click did), Voice OS says so, counts the click as unconfirmed and does not click again; `click <number>`, `click here` and the menu keys judge their own effect the same way. Buttons whose words send, buy, pay, order, delete, remove, install, download, publish, share, confirm, accept or apply wait for `approve submit`; `reject` cancels. So do Firefox's **Save File** and an add-on page's **Add to Firefox**, which save or install software: `click save` on a Save File button answers “That control says save file. Say click save file to press it; I will ask for approve submit.” A plain `approve` to any of these answers “Say approve submit.” and clicks nothing. Keys are pressed, never "clicked": `click enter` answers “Keys are pressed, not clicked: say press and the key, such as press escape.” (see [Keys and the pointer](#keys-and-the-pointer)), and terminals are never clicked. Outside the accessibility tree, labels have to be readable text: an icon without words or an accessible name cannot be clicked by name. Menus work by clicking too: `click file`, then `click save as`. An open menu is a separate window, so Voice OS reads the open menus of the program you were using before the window itself, and clicks the item where it is; while a menu is open only its items are matched, because a click outside a menu just closes it. A click never presses more than you said: when your words are part of a longer label with send, delete, buy or the like (“click save” on a “Save and Send” button), Voice OS says the whole label and clicks nothing; saying the whole label then waits for `approve submit`. `click the first video` and `click on the second link` still pick a search result by its place, as before. Use this hands-free: holding the button moves the focus to Voice OS, which closes the menu. Buttons are read from a doubled grey picture as scattered text, which reads bordered buttons that ordinary page reading missed.

Before pointing and again before clicking, Voice OS checks the target window's title, size, position and visibility. A selected menu must still be open. An accessible control must still have the same name, role and bounds immediately before the click. If these checks fail, nothing is clicked and no alternative is tried. Stop is checked during recognition and click verification; an unreadable window observation is not proof of success. These checks cannot detect every page change that keeps the same title and geometry. (Click-safety guards contributed by Codex, reviewed and integrated 2026-10-31.)

`copy that` presses Ctrl+Insert in the window you were using and keeps what it copied on the clipboard; Voice OS says how many characters, never the text, and the log keeps only the count. When nothing is selected, the clipboard you had is put back. Terminals get no keys.

`paste it` works only while dictation is on (`start dictation`, Mousepad writing, or a chat page): the clipboard text goes in through the same insert as a spoken phrase, so in a proven field it is read back. Up to 2,000 characters. Outside dictation Ctrl+V is never pressed, because in a file manager it would paste files.

**Menus by keyboard.** `open the file menu` (also edit, view, help and each program's other menus) presses that menu's Alt key in the window you were using, from a table for VS Code, Firefox, Mousepad and Thunar; another program or an unknown menu is refused rather than guessed. The window must be in front first, and the menu must be seen to open (a new menu window, or for VS Code's menus drawn inside its window a changed picture). `next menu`, `previous menu` and `close the menu` act only while a menu is open. Choosing an item is still `click <words>`, with its tiers; Enter is never pressed. `stop` releases every modifier key, so no Alt or Ctrl stays held.

**Firefox pages (optional add-on).** Snap Firefox is outside the accessibility tree, so on web pages clicks rely on the words on screen. The Voice OS Bridge add-on in `browser-extension/voice-os-bridge/` (not installed; see its README) reports the active tab's buttons, links and fields — role, name and box, never field values or password fields — to Voice OS on 127.0.0.1 after you pair it. Then `click star this repository` finds an icon button by its name, the control is re-read just before the click, and `what can i click` lists the page's controls. Off by default: `./voice-os bridge on`, `./voice-os bridge pair`, `./voice-os bridge status`, `./voice-os bridge off`.

An empty clipboard no longer stops dictation: before 2026-10-31 a paste was refused whenever nothing had been copied, which is how “That did not land in ChatGPT” happened. A copied picture is put back as a picture.

## Numbers on what can be clicked

```text
show numbers
click twelve
click number two
hide numbers
```

`show numbers` reads the window you are using with OCR and puts a yellow number on each label it can read: at most 60, short labels such as menus, buttons, tabs and links first, top to bottom and then left to right. `click twelve` (also `click 12`, `tap twenty one`, from 1 to 60) clicks the middle of label twelve, as `click save` would. The label's own words set the tier, so a Send, Delete, Pay or Install label waits for `approve submit`, and so does an OK or Yes in a window that says such words. The approval covers that label, in that window, at that place, and nothing else. Before the click, the window must still be in front with the same title and size, no menu may be open, and the label must still be where it was. A click counts only when something visible changed, and the numbers go away after it. While numbers show on the window in use, `click number two` means number two; otherwise it is still the second search result.

No numbers in a terminal, on a robot check (a picture puzzle included), or while a menu is open; a row that may hold a secret gets no number. When another window comes to the front, or the window moves or changes size, the numbers go away. After a page change in the same window the old numbers stay drawn until the next command, but a click by number is refused. Without the badges (in the command line) the numbers are said with their labels. In read-only mode numbers show, and clicks by number are blocked. `click <number>` is not in the small speech grammar, so it is heard by the second, free pass. On the screen: MANUAL-PENDING.

## Keys and the pointer

```text
press control shift p
press escape
press tab three times
press enter
focus explorer
toggle the sidebar
zoom in twice
next editor
save the file
switch window
next workspace
take a screenshot
what can i do here
move the mouse to the center
move the mouse down three
click here
right click
double click
scroll down five times
scroll left
```

`press <keys>` (or `hit <keys>`) presses one key combination in the window you were using, after bringing it to the front and checking that it is there; `three times` repeats it, up to 20. Enter and Space wait for `approve submit` and are pressed once. Delete, Backspace, Ctrl+W, Ctrl+Q, Alt+F4, Ctrl+S, Ctrl+X, Ctrl+Z, Ctrl+Y, the screen-lock keys, and Alt with a letter (a dialog's button) wait for `approve`. Other keys are pressed at once. Never pressed: a letter, digit or punctuation key on its own (say `start dictation` to write), paste keys outside dictation, Ctrl+Alt+Delete, Ctrl+Alt+Escape, Ctrl+Alt with F1–F12 or Backspace, any key the desktop binds to logging out, xkill, power, settings, a run dialog or the task manager, and any key on a robot-check page. A terminal gets only view keys (zoom, its tabs, scrolling, Ctrl+Shift+C); never Enter, Ctrl+C, Ctrl+D or typing, and it is never closed by a key. VS Code's terminal panel may have the keyboard without Voice OS seeing it, so `press` never sends VS Code Ctrl+C, Ctrl+D, Ctrl+Backslash, Ctrl+O or Alt+A, nor F5 or Ctrl+Shift+B, which run the project's code.

Named actions use each place's own keys: VS Code (its Linux defaults), Firefox, the file manager, Xfce Terminal (view keys only), Mousepad, and the desktop, whose shortcuts are read from xfconf when the action runs (`switch window`, `next workspace`, `show desktop`, `take a screenshot`, `lock the screen`). `save the file`, `undo`, `redo`, `comment the line`, `format the document`, `delete the line` and `lock the screen` wait for `approve`. `select all` (or `select everything`) presses Ctrl+A, never in a terminal. During dictation into a field, `undo` and `select everything` keep their dictation meaning. `split the editor` splits VS Code's editor downward (Ctrl+K Ctrl+Backslash). `what can i do here` says up to 12 phrases for the window in front, and `what else can i do here` the rest. A reply names the keys (“Pressed Ctrl+Shift+E in VS Code: explorer.”). An action with no keys in that program presses nothing (“Firefox has no explorer. Say what can I do here.”). A tab or editor switch counts only when the title changes, a window switch only when another window comes to the front, and a workspace switch only when the workspace number changes. Other keys are reported as pressed, without a claim about what they did.

The pointer: `move the mouse to the center` (also top, bottom, left, right and the corners, of the window or `of the screen`) and `move the mouse down three` (50 pixels a step, up to 20). `click here` clicks the readable word under the pointer. A word that sends, pays or deletes is refused (say `click <words>`), and so is a spot with nothing readable (say `click anyway`, which waits for `approve`). `double click` waits for `approve`; `right click` opens a menu at once. There is no middle click: on this desktop it pastes the selection into whatever is under the pointer. There is no click in a terminal, on a robot check, or on a launcher or script in the file manager, which opens items on one click here. `scroll left` and `scroll right` use the wheel's sideways buttons. `scroll down five times` turns the wheel over the window in use and counts only when the window's picture moved; `scroll down` alone is still the page scroll.

None of this was tried on the real desktop (MANUAL-PENDING). A known gap: VS Code's terminal panel, when it has the keyboard, still receives Ctrl+Z from `undo` and Ctrl+S from `save the file`, both after `approve`. More in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md).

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

Before each phrase, Voice OS checks that the same window is still in front with the same title. If you switched windows or the page changed, it says “Focus moved to …” or “The page or file changed …”, stops dictation, and types nothing. `delete the last sentence`, `replace the last word with there`, and `undo` change only text Voice OS wrote, after checking that it is still just before the cursor. `select everything` selects the whole field; the next phrase replaces it, and `undo` then asks the program for its own undo. `next field` moves with Tab on a Firefox page and proves the new field before typing. `send it` works only on ChatGPT, Claude, and Grok, known by the address the browser add-on reports (never by the page title), and only after you say `approve submit`. The ask says the words and the site; words changed while it waits make the approval void, and right before Enter the words must read back before the cursor. It is checked by the box emptying.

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

## Sites and apps by name

```text
open reddit
go to stack overflow
search stack overflow for kalman filter
search hacker news for rust
open calculator
open the calculator
open gimp
open lichess
open the second result
```

166 popular sites open by name with `open`, `go to` or `navigate to`: search engines, AI tools, developer sites and documentation, learning, research, news, video and music, shopping, social sites, productivity, maps and weather; no banks, no government sites, nothing for adults. Each address is fixed in `src/voice_os/webcatalog.py`, and a spoken name only picks one. These sites need the verb: `open slack` opens Slack, while `slack` alone stays a word. The older sites (`you tube`) still open by name alone. `search <site> for <words>` takes up to 10 plain words and opens the site's own search page, or a DuckDuckGo search limited to that site, in a new tab; after a DuckDuckGo-based one, `open the first result` works. A site where a search would be a message answers, for example, “I cannot search Facebook by voice. Say open facebook.” `search reddit for` with no words asks for the words. `search reddit` alone still searches the approved project in view for “reddit”, as it did before the catalog; it does not open Reddit.

The ROS 2 documentation (workflow 02, “search ROS 2 documentation”): `Layla, search the ros docs for launch files` opens a DuckDuckGo search limited to docs.ros.org in a new tab, and `Layla, open ros docs` opens https://docs.ros.org/en/rolling/. Both need her name, since they carry your words or a site name. Say “docs”, not “documentation”: “search ros documentation for nodes” is not taken as this search. The words after “for” are your own, up to 10 plain words. These phrases are planned by tests (`tests/test_acceptance_procedures.py::WorkflowTests`) and have not been tried by voice (MANUAL-PENDING).

Any other name of one to four plain words goes through these, in order. A program that is never started is refused with its reason. An app installed on this computer opens: `open calculator` opens MATE Calculator, and `open gimp`, `open document viewer` and `open libre office writer` open those apps. Otherwise Firefox opens a DuckDuckGo search for the name, Voice OS reads the results Firefox shows, skips advertisements, and clicks the result whose own address names the place (`open lichess` clicks lichess.org), or else the first title that names it. The new page's title must name the place. When no result names it, Voice OS says the first three titles and opens nothing (“Say open the first result to open one.”); `open the second result` then works on that search. A robot check is never answered. `open the calculator` and `open calculator app` look only for an installed app, never on the web.

An app starts as `gtk-launch <desktop id>` and nothing else, and counts as open only when its own window class is in front; a window of it that is already open is brought forward instead. A new start is refused while memory and swap are both nearly used up. Never started by voice, each with its reason: remote access (AnyDesk, VNC, Remmina), peer-to-peer file sharing (`open transmission`), system and settings tools, the session (log out, shut down), disc burning, terminals other than `open terminal`, entries that run in a terminal or ask for administrator rights, shells, interpreters and scripts, and programs in your home folder. Sentences keep their older meaning: `open your mind to new ideas` and `open the door for me please` are still refused, and a spoken file name (`open parse dot py`) or a part of a page (`go to the comments`) is never searched for. A name Voice OS does not know never splits a sentence: say `open lichess`, then `scroll down`.

Nothing here was tried live (MANUAL-PENDING): the title words of the 166 sites, the window classes of the apps, and the click on a DuckDuckGo result. `.venv/bin/python scripts/check_sites.py <site keys>` opens each site in Firefox, checks its title and closes the tab; it acts on the real desktop, so run it when you choose. `open code` finds a launcher named Code in your home folder (refused) rather than VS Code; say `open vs code`.

## Results lists

```text
read the first five results
list the top three videos
read the results
```

After a web or YouTube search, `read the first five results` (two to ten; `results`, `videos` or `titles`) reads that many titles. On a results page it reads the page Firefox shows, a screen further down at a time while it knows fewer than you asked for, then scrolls back to where the results start, so the numbers you hear are the numbers `open the third result` uses. Plain `read the results` lists at least three the same way. It only reads (tier 0). Live: MANUAL-PENDING.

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

When the command grammar hears no whole listed phrase, a second, free pass decides. Its words are used when they read as a command with a name in it, or as a list of commands. Common control words are listed phrases (`click send`, `click save as`, `click file`, `click next`, `click sign in` and two dozen more), because the free pass bent them (“click sam”, “click save us”, “play fire”) on synthetic speech. A spoken project name that matches no approved project may still match one by sound (“classroom or was”, “close resume o s” for classroomos): only approved projects, at most one letter off in a rough sound spelling, never a part of a name (“classroom” alone is not classroomos), and only when one project is that near; Voice OS then says the project's real name. A few fixed slips are corrected where the heard words mean nothing else: “search to vs code” is “switch to vs code”, “fine … on the page” is “find … on the page”, “open classroom os and vs code” is “… in vs code” (not when the name is an app), a click label ending in “and” ends in “in” (“sign and” is “sign in”), and “find the installation on the page” searches for “installation”. `scripts/voice_eval.py [samples]` speaks every listed command with the two Piper voices and scores what the panel's decoding makes of it.

## Did you mean

```text
heard "scroll town"        I heard 'scroll town' as 'scroll down'. Scrolled down.
heard "clothes this tab"   Did you mean close this tab? Say yes or no.
yes                        closes the tab the normal way
no                         Nothing ran. Say the command again.
```

When the recognizer gives words that name no command (“I did not catch that.” or “I cannot open that.”), Voice OS compares them with every phrase it knows, by sound (a compact Metaphone key per word) and by letters, and may offer the closest one (`src/voice_os/fuzzy.py`). A sure guess, one word off by sound, runs without asking only when it is harmless: scrolling, moving between tabs, the video and the sound, the size of the window in use, moving between open menus, and answers read from this computer. The reply then says what it understood; `what did you hear` still gives the words actually heard. Everything else is asked first, and the question waits 20 seconds. `yes` (or `yeah`, `yep`, `correct`) runs it the normal way, so a step that needs `approve` still asks for it. `no` runs nothing. Other words drop the question and are heard as usual, and after 20 seconds the reply is “That question expired. Say the command again.” A name Voice OS would look up on the web is asked about first when it sounds like a known command (“open fire fogs”: “Did you mean open firefox? Say yes or no.”); there `no` opens the name as heard.

Nothing is offered during dictation, during a task's steps, in a brainstorm, while an approval or a question waits, on a page where your words are a search topic, or for words with a negation (“do not open firefox”). Approvals, answers, stop words, installs, sends, submits and tier 3 or 4 commands are never offered. Requests of four words or more still go to the planner first. Measured with the two synthetic voices (`.venv/bin/python scripts/voice_eval.py 2 --fuzzy`, 2026-11-02, on the slice's branch before its review fixes and before the merge): 353 of 364 command readings right before correction, 355 with a yes, no wrong suggestion, and none of 144 readings of 36 ordinary sentences corrected. It was not run again on the merged code, and it has not been tried by voice (MANUAL-PENDING).

## Tasks: plans, approval, history and resume

A sentence with several commands is one **task**. It runs step by step through the normal permission checks, stops at the first step that fails or cannot be confirmed, and waits when a step needs approval; after you approve that step, the task goes on by itself. At most 10 steps, 5 minutes, and no command more than three times per task. Tasks are kept in `state/tasks.sqlite3` (only your commands and each step's state; no replies, page text or dictated words). If Voice OS closes or crashes mid-task, the task is marked interrupted at the next start.

```text
task history                 the last three tasks and how far each got
resume the task              says what is done and what is next (and whether a step may already have happened), then waits for approve
cancel the task
forget my task history       waits for approve submit; deletes only the tasks it counted; the audit log is kept
```

When a request is not one of the fixed commands and has four words or more, the local model (if it is ready) may propose a **plan made only of commands Voice OS already knows** (“open git hub”, “find my classroom os repository”, “run the tests” …). Every phrase is checked by the same fixed planner as speech; one unknown or forbidden step refuses the whole plan.
A sentence of several commands is checked the same way before its first step runs: “open git hub and run apt upgrade” is refused whole, and nothing opens. Voice OS reads the plan out and runs nothing until you say `approve`; steps that change something still ask on their own. The model sees your request and the kind and title of the window in front, never page text, files or screenshots. Without a ready model you hear “Complex task planning is unavailable: …” and every fixed command still works.

**Which local model.** `config/local-model.txt` names the preferred Ollama model. Before each request Voice OS reads what is installed and loaded and what memory is free, and uses the preferred model when it fits, else a chat model that is already loaded (never a second copy), else the largest installed one that fits, else none — and says why. A model's need is its file, plus its attention cache for the request's window (read from the model's own shape: about 432 MiB for Qwen3 4B at 3,072 tokens), plus 200 MiB for the runner and 600 MiB left free so earlyoom does not close your programs. Qwen3 4B therefore needs about 3.5 GB free. `model status` (or `./voice-os check`) says which model would answer now. Nothing is downloaded or installed. Timings and token counts go to `state/logs/models.jsonl` (mode 600); prompts and answers never do.

### After a crash, and the final reply

```text
continue the plan            after a restart: goes on, and asks first about a step that may have happened
approve                      continue from that step
reject                       the plan is kept; asking again gives the same question
resume the task              a task, or a plan's failed round, from the task store
```

An autopilot plan that can go on is kept in `state/autopilot.json` (mode 600). The file is written whole: a new file is written and synced, then renamed over the old one, so a crash never leaves half a file. It is written before each round of steps runs, with those steps marked as started, and again after their outcome. The task store (`state/tasks.sqlite3`) records each step before and after it runs. After a crash or a kill, `continue the plan` looks each started step up. A step that was checked counts as done. A step that failed stays failed, and the steps that need it are skipped. A step that never started runs. A step that started with no recorded outcome may have happened: it runs again by itself only when it only reads (tier 0), and Voice OS says so first. Any other such step stops the plan with a question, for example: “Plan: … 1 of 3 steps are done. Step 2, open my documents folder, was running when it stopped and may have happened; check it first. Say approve to continue from step 2, or reject.”

A plan that ended (done, failed, stopped, or a dry run) is removed and never continued: `continue the plan` then answers “There is no paused plan.” When a plan's last round ended at a failed step, its reply ends with “Say resume the task to try again.”, and `resume the task` offers that round. A new plan with steps replaces the old one; a goal that cannot be planned leaves it alone. `continue the plan` while a step waits for `approve` answers “Say approve or reject the current action first.” The command line (`./voice-os run`, `scripts/live_session.py`) keeps tasks and plans in memory only, for as long as it runs. It never runs, rewrites or removes the plan the window keeps in `state/autopilot.json`: while there is one, `continue the plan` on the command line answers “The unfinished plan belongs to the Voice OS window. Say continue the plan there; the command line does not run or change it.”

When a plan does not finish, the final reply names the parts not done and why, then only the groups that happened, in this order: “Done and checked: 1 of 3 steps.” “Failed: …” “Not confirmed, so it may have happened: …” “Blocked, not approved: …” “Blocked, no command can do part 2.” “Skipped, because it needs a step that failed: …” “Not run: …”. Each group names at most three steps, then “and N more”. A plan that is all done says only “Every part of the request was carried out and checked: 2 parts, 2 steps.” after what its steps reported; a remark from the checking model comes after that line, labelled “The checking model's own words, not a record of what ran: …”, only when every part is done; its reason for a part not done is said as “(the checking model says: …)”, and its sentences that copy the record's wording are left out. A skipped step is never counted done, and a run whose record is missing is unknown: nothing of it is counted done or repeated. Rejecting a plan step's approval ends the plan with the same account, for example “Rejected. Autopilot ended. Done and checked: 1 of 2 steps. Blocked, not approved: close this window.” `stop` keeps it short (“Stopped. Autopilot ended.”). An approved click that changed nothing visible is reported as not confirmed, never as failed, and is never repeated by itself. All of this has tests with a fake desktop (`tests/test_engine.py`, `tests/test_orchestrator.py`); the crash and restart on the real desktop is MANUAL-PENDING.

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
what changed in voice os               the same for the approved project named, found on this computer
open the file ops dot py at line twelve
```

**Fix the failing tests.** Voice OS names the approved project in view, the job and its bounds (at most 3 rounds or 10 minutes; a round that does not reduce the failing tests is undone; no commit, push, install or change outside the project) and waits for `approve`. That one grant opens a **lease**: for this job only, the project's tests may run and its own reviewed changes may be applied or undone without asking again — never anything of tier 3, never another project, at most 7 steps, ended by the job's end, its deadline or `stop`. Each step still goes through the normal checks and is logged with the lease's id. It works as the last step of a sentence too: “AIOS, open GitHub, find my ClassroomOS repository, open the project in VS Code, and fix the failing tests” runs the first steps, asks once, then works alone. Every change it kept stays undoable: `undo the change` goes newest first.

**Tests for code.** `propose tests for the add function` (or `propose tests for ops dot py`) sends the source file to the local model as data and proposes `tests/test_<name>.py`; an existing test file is never replaced. `apply the change` (approve) creates the file without replacing anything and runs the tests; `undo the change` deletes it while it is exactly as created.

**Questions.** A request that starts like a question and matches no command (“how does a kalman filter work”) is answered by the local model in words only; it cannot act and names a Voice OS command when you ask for an action. The audit log keeps the answer's length, never the question.

## Everyday

`what time is it`, `what is the date`, `set a timer for ten minutes`, `what timers are set`, `cancel the timers`. Timers live only in the window's memory (not on disk, not in the audit log) and are lost if Voice OS closes; at most 10, at most a day ahead; `stop` does not drop them. In the window a reminder (`remind me in an hour to call home`) is a schedule (below); typed with `voice-os run`, which ends after one phrase, it stays an in-memory reminder as before. `open my downloads folder` (home, documents, downloads, desktop, pictures, music, videos) opens it in the file manager; `open files` and `open task manager` start those programs. `what did i download` says your three newest finished downloads and how many are still arriving. `where is the file resume dot pdf` looks for that name (any letter case) in Desktop, Documents, Downloads, Pictures, Music and Videos, never in hidden folders and never for a secret-looking name, and says which folder it is in; `open that folder` then opens it in the file manager. Both only read folder listings, and the names they find are spoken, not logged.

`write a summary of my current project` (or `open a text editor and write a summary of my current project`) writes a new file in `state/reports/` with facts read from the approved project: the README's opening and section names, the kinds of files, the top folders, the test files and read-only git facts. No model is used. The file is opened in Mousepad and checked by its saved bytes and the window title; secret-looking README lines are left out. `summarize this page` without a local model reads out the page's own key sentences (Luhn's method), and says so. `summarize its read me` after `find my <name> repository` opens the README, then summarizes it.

`move my newest download to my documents folder` (or desktop, pictures, music, videos) waits for `approve`. The question names the file, and the approval covers only that file. The file is never moved over another file or to another disk. `move it back` undoes the last move, after the same approval, and only while the file there is still the one that was moved.

Project and repository names you say often go in `config/spoken-names.txt`, one per line in plain words (`classroom os`). Each name adds "find my <name> repository" and "open <name> in vs code" to the speech grammar, so the small model hears the name inside a long sentence. The file grants no access. In dictation, spoken punctuation ("comma", "period", "question mark") is preferred when the recognizer finds it about as likely as another reading.

**Search results by rank** (2026-11-01). After `search you tube for …`, `play the second video` and `list the results` use the order YouTube itself returns, not what OCR reads on the screen; the video opens in a new tab and is checked by its title. To turn that off, set `page_fetch no` in `config/agent.txt`. After `search the web for …`, `open the second result` reads the DuckDuckGo page Firefox shows and clicks that title, like a person would. Voice OS sends no requests of its own to DuckDuckGo, because those met its robot check. It waits until the page stops moving, scrolls down when a result is below the first screen, and checks the page that opens by its title. `open the third result` after that goes Back to the results first. A page that asks for a robot check is left alone: Voice OS says so, never answers it, and never summarizes it. `summarize this page` reads up to three screens when the first holds little text, then scrolls back. It summarizes only what it read. An unfinished autopilot plan is kept in `state/autopilot.json`; after a restart, `continue the plan` goes on from the first step not done, and asks first about a step that may already have happened (see [After a crash, and the final reply](#after-a-crash-and-the-final-reply)).

**Research sites** (2026-11-01). Say `open nvidia blog`, `open nvidia developer blog`, `open nvidia research`, `open deep mind`, `open google research`, `open apple machine learning`, `open amazon science`, `open meta ai`, `open microsoft research`, `open open ai`, `open anthropic`, `open hugging face`, `open archive` (arXiv), `open m i t news`, `open m i t computer science lab`, `open stanford ai`, `open berkeley ai research`, `open carnegie mellon robotics`, `open harvard engineering` or `open nature machine intelligence`. Each address is fixed in `src/voice_os/research.py`. `search deep mind for robot learning` (or, after `open deep mind`, just `robot learning`) runs a DuckDuckGo search limited to that site. After it, `open the first result`, `summarize this page` and `save the summary to a text file called <name>` work as after any web search, and an autopilot goal can use them: `autopilot search nvidia blog for isaac sim, summarize two findings, and save the summary to a text file`.

**Folders on your desktop.** `what is on my desktop` names the folders there. `open the lab projects folder on my desktop` opens that folder in the file manager. A name said as letters also counts: `open the o s folder on my desktop`. When several folders match, Voice OS says their names and opens nothing. Launchers and other files on the desktop are never opened by name, because a launcher runs whatever command it holds.

**Coding agents in VS Code.** `open claude code` opens Claude Code in VS Code through the extension's own address, `vscode://anthropic.claude-code/open`. Voice OS then starts dictation into its message box: your next words are typed there, and each phrase is read back. `open codex` and `open copilot chat` (Ctrl+Alt+I) open their side panels; Voice OS first asks whether the cursor is in the message box, because the window title cannot show it. Enter is never pressed while dictating. `send it` waits for `approve submit`. Nothing is typed into VS Code to open an agent, so a key can never land in your file. `open claude` still opens the Claude website.

**Conversation mode** (2026-11-01, Ahmad's choice). The orb's left click (or the big button in the details window) turns listening on and off; there is no more holding. Say "AIOS" and a command once. After that, more commands, a sentence of several, or an `autopilot …` goal act without the name until 30 seconds of quiet, and "that's all" ends the conversation. Speech that is not a command (a video, someone talking) is ignored, even during a conversation. Holding Space still records one phrase. Since 2026-11-14 a simple command needs no name even outside a conversation; anything else still starts one with the name.

**Files and writing by voice** (2026-11-01). `create a folder called aios test in my home directory and create a text file inside it` makes `~/aios-test/notes.txt`; `… called plan dot txt inside it saying first draft` writes the words. New things only: an existing folder or file is never touched. `write a short explanation of kalman filtering` has the model write a short text into Mousepad, which is checked by reading it back. `save the summary to a text file` saves this session's page summaries in Documents, one block per page: its title, its web address, and its summary. `summarize this page` reads the address from the Voice OS Bridge add-on when it is on; otherwise it presses Ctrl+L and then Ctrl+Insert in Firefox, only while that Firefox window is in front, and puts your clipboard back. The keyboard then stays in Firefox's address bar. An address that could not be read is written as “(web address not read)” and said; none is made up. This address reading has tests (`tests/test_sourcelinks.py`) and has not been tried live (MANUAL-PENDING). While a plan runs, the details window's Pause holds it before the next step, and `continue the plan` goes on. For typed live tests of whole workflows: `.venv/bin/python scripts/live_session.py <name> "<phrase>" "approve" …`.

**Autopilot plans, checks and recovers** (2026-11-01). `autopilot <goal>` (or a request no fixed command covers) gets one complete plan from the model: the parts of your request in your own words, and steps with dependencies. Code checks that no part or word of the request was dropped, and that every step is a known command at a computed tier. The steps then run one by one; each counts only when its own check of the screen passed. A failed step is retried once if that is safe, otherwise the remaining parts are replanned. A step that may have happened is never repeated. At the end the model checks the outcome against what is on the screen, and you hear what was done and what was not, and why, with done, failed, not confirmed, blocked, skipped and not run kept apart (see [After a crash, and the final reply](#after-a-crash-and-the-final-reply)). Steps that change something still wait for `approve`. `autonomy plan` in `config/agent.txt` makes the whole plan wait for `approve` first.

**Which model answers** is set in `config/agent.txt` (`providers`, in order) and `config/cloud-models.txt` (the model for each provider). Since 2026-11-10 the order is OpenRouter `deepseek/deepseek-v4.1-flash`, then `openai/gpt-4o` (both need account credit; same key, there is no separate DeepSeek key), then Groq and Gemini (`GROQ_API_KEY`, `GEMINI_API_KEY`, both free), then Developers Digest (`DEVDIGEST_API_KEY`, 1–3 credits a request; `model status` says how many are left), then Cerebras (`CEREBRAS_API_KEY`; GitHub Models was retired by GitHub on 2026-07-30), then OpenRouter's free models with the same OpenRouter key (no credit, slow), then OpenRouter `deepseek/deepseek-v4-pro` (`openrouter-pro`, a slower reasoning model, first only for code changes), then the local model. A model that answered "no credit" is skipped for 10 minutes while the provider's next model answers. OpenRouter passes each DeepSeek request to an upstream host that serves the model (DeepSeek or another host), so that host also receives the request. The key is `OPENROUTER_API_KEY` in `~/.config/voice-os/.env`, mode 600. The local Ollama model is always last, and `providers local` keeps everything on this computer. Whatever a model is given then leaves this computer: requests, window titles, page text (`cloud_page_text`), command output (`cloud_command_output`), screen text (`cloud_screen_text`, off), the options "choose for me" picks from (`cloud_choice_text`, off) and project files (`cloud_files`). Secret-looking lines are withheld first. If one provider fails, the next answers. Approvals and tiers are the same whichever model answers. Each cloud request adds one line to `state/logs/model-usage.jsonl` with the provider, model, seconds, tokens and reported cost; prompts and answers are never written there. `model status` and `./voice-os check` say which model answers and what today's requests cost.

**Routes per kind of request.** `route <purpose> <providers…>` lines in `config/agent.txt` reorder or narrow the `providers` line for one kind of request: `plan` (autopilot plans, replans and decisions), `check` (which parts of a goal were done), `summary` (`summarize this page`), `code` (explanations of files and test failures) and `change` (code changes, fixes, new tests; without a `change` line they use the `code` line). Since 2026-11-10, plans, checks, summaries and code ask DeepSeek v4.1 flash first, and the older providers follow. Code changes ask DeepSeek v4 pro first, a reasoning model given 8,000 tokens and 120 s (see docs/AUTONOMY.md). A route never adds a provider that the `providers` line lacks, and the local model is still last. Each usage-log line also names its purpose, as one fixed word, never the request. `model status` adds a “Routes:” sentence. Tested with scripted models (`tests/test_routes.py`); not yet seen in a running Voice OS (MANUAL-PENDING).

`what can i say` gives a short overview. `help with sites`, `video`, `writing`, `windows`, `code`, `files` or `everyday` reads that topic, and `list every command` reads them all.

Opening Firefox or VS Code (or a page while Firefox is closed) is refused when the start would leave less than 15% of memory free while swap is also under 25% free. The reply says why. This is where earlyoom starts ending programs on this machine; on 2026-10-30 it ended the desktop session. To check the dry-run path without touching the desktop: `./voice-os --dry-run run "open firefox and go to github"`. `scripts/acceptance_auto.py` runs the five acceptance workflows with synthetic voices and a fake desktop. This is not microphone acceptance. `summarize this page` has the local model summarize the words on the page in front.

### Schedules

`remind me in twenty minutes to stretch`, `remind me tomorrow at nine to call home`, `every weekday at nine read my notes`, `at nine pm maximize firefox`, `when my download finishes tell me`. Voice OS first says exactly what would run and when (“At 2:52 PM today, in 20 minutes, I would remind you: stretch.”, “… I would run: close vs code. It will ask you to say approve each time, before it runs.”) and keeps nothing until you say `approve`. A clock time without am or pm is read as 7–11 in the morning, 12 noon, 1–6 in the afternoon or evening (say `nine pm` to be exact); the preview always says AM or PM. At most 20 schedules; a delay is at most 7 days.

- `what is scheduled` (or `what reminders are set`) names each with its next run; `cancel schedule two`, `cancel the nine o clock reminder`, `cancel the stretch reminder`, `cancel all reminders`. When the words fit several, Voice OS names them and cancels nothing until you say one by its number.
- Schedules run only while Voice OS runs: the window checks them every 5 seconds on a thread of its own. There is no cron job, timer unit, autostart entry or service. A reminder is said; a command runs through the normal runtime as if you said it then, so anything of tier 2 or more asks for your approve at that moment (an open fix-loop lease is never spent by a schedule), and a schedule never approves anything itself. It runs only as the command and tier its preview named: when its words mean another command by then, it is refused and Voice OS says so. Nothing runs while another command runs, a question or approval waits, you are dictating, or Voice OS is paused; held back more than 10 minutes, it is reported missed instead of run late. A command you say while a schedule's run is under way waits until it ends (the two never share a question). `stop` ends a schedule's run like any command, but not the schedule; other schedules due at that moment are not run either: Voice OS says “Stopped, so these did not run: …” and a repeating one moves on to its next time. Quitting ends a schedule's run too; what else was due then is left for the next start, which reports it missed. While a schedule's question waits, other words hear which one (“Schedule 1 is waiting for your answer: close vs code. …”).
- What fell due while Voice OS was closed is said at the next start and not run late; a repeating schedule moves on to its next time.
- Words Voice OS does not know as a command (`read my notes`) are kept as a reminder and only said; the preview tells you so. A refused or never-allowed phrase (`run sudo …`, `format the disk`), `approve`, `reject`, `yes`, `no`, `stop`, and a schedule inside a schedule are never kept. Nor is a click, a key press or a pick on the screen (`click ok`, `press enter`, `click the third button`, `switch to the next tab`): it would act on whatever is in front then, with nobody there.
- `when my download finishes tell me` watches `~/Downloads` while it waits: a new file counts once its size stopped changing and no `.part` or `.crdownload` file of it is left; its name is said once. If Voice OS was closed while it waited, a download that finished meanwhile (changed after the trigger was made) is named at the next start (“While Voice OS was off, your download finished: …”, at most three names, then how many more) and the trigger is done; a file changed in the last 10 seconds is left to the watch, which names it once its size holds; otherwise it keeps waiting.
- Kept in `state/schedules.json` (mode 600, replaced whole on each change); a file that cannot be read is set aside as `schedules.json.corrupt-<time>` and Voice OS says so once. The audit log records that a schedule was made or cancelled (its number, tier 1, verified from the file), and each run of a command (`run_schedule`: its number, capability, tier and outcome: ran, failed, refused, asked, then approved, rejected, expired or dropped), never its words; the file keeps the last outcome too. A question a run asked that expires or is dropped is said ("Nobody said approve in time, so it did not run."). A command schedule from a file older than this is refused when it falls due: schedule it again. A schedule's number is never given again after it is cancelled, so `cancel schedule two` and the audit rows mean one schedule only. Words such as `in the second tab click save` are a command, not a schedule; `in a few minutes …` is asked for (“Say when …”).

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

## The console: dashboard and live log

`./voice-os console` starts a local, read-only web page and opens it in your browser: what Voice OS did, as it does
it. Ctrl+C in the terminal stops it; nothing starts at login and nothing keeps running afterwards. `--no-open` only
prints the address, `--port N` picks the port (default: any free one), `--state DIR` reads another state folder (a
copy, say). Saying `open the console` (or `show the console`) does the same inside the running Voice OS, on a thread
that ends with it; the reply names the port.

- **Live**: every step as it is written to `state/audit.jsonl`: the words, the capability and its arguments, the tier,
  the approval, the outcome, whether it was verified and the evidence (and, once capabilities declare them, their
  effects, category, reversibility and undo), newest first, with the window's own log lines between them. Filters by
  words, capability, tier and outcome; Pause holds new steps until Resume. A private step shows only the lengths the
  log keeps.
- **Dashboard**: steps per day and per hour, the verified rate, outcomes, tiers, approvals asked and granted, top
  capabilities, recent failures, tasks from the task store, Voice OS memory over the last day, and model calls.
- **Capabilities**: every capability with its tier, how it acts and how it checks itself.

The console only reads: it cannot run a capability, approve, type or click. It listens on 127.0.0.1 only; the address
it prints carries a token for that run, and every request without it, from another site, or naming another host is
refused. Its page loads nothing from the network. Studio and Theater appear in its navigation when they are installed.

## Memory, restarts, and acceptance

The window writes one line a minute to `state/logs/memory.log`: Voice OS, the processes it started (the Piper voice, OCR), and the memory and swap left on the machine. `./voice-os memory` summarizes it, and lists any other Voice OS copy and other assistant runtimes it finds, such as a local `llama-server` or another project's `runtime.launch`, with their memory; it never stops them. When less than 400 MiB is available, the window's hint starts with “Memory is low”. Voice OS kills nothing and changes no system setting. On 2026-10-30, earlyoom ended the whole desktop session by killing its D-Bus daemon. Voice OS was not a target, but it closed with the session.

`state/logs/panel.log` records each start and stop with the reason: “Quit in the details window”, “signal SIGTERM” (earlyoom or a logout), “signal SIGHUP” (the session ended), or the error. A start without a stop means the process was killed outright.

`./voice-os hear` checks the microphone itself: press Enter, say a command, and it shows the input level, clipping, and what the command pass and the free pass heard, with their times. Nothing is saved.

`what was i doing` says the last three finished actions, newest first, with their times, from `state/audit.jsonl`, so it works after a restart. Only the goals are spoken (“At 10:11 PM, open ChatGPT”); the log never holds page text or dictated words. Commands run with `./voice-os run` (other programs and the checks use it) are marked “command line” in the log and left out; records from before 2026-10-31 08:30 carry no mark and still count.

The Stop button and a spoken `stop` do the same thing: dictation ends, every waiting approval is dropped — a step's, a form's, a revision's, and the questions to run a model's plan, resume a task or forget task history — a task waiting on a step ends as cancelled, and the running step is cancelled. All approvals go through one broker: one request waits at a time, `approve` grants tier 2 and only `approve submit` grants tier 3, a grant is used once and only for the exact action it was asked for (a step whose arguments or tier changed meanwhile does not run), and requests expire. `state/approvals.jsonl` (mode 600) keeps request ids, tiers and digests, never what was typed.

`scripts/soak.py [minutes]` drives one Voice OS actor through tasks, approvals, Stop, real test runs and code changes on the test suite's fake desktop and stand-in model, sampling memory, threads, descriptors and child processes.

`.venv/bin/python scripts/acceptance_guide.py` walks through docs/MANUAL-ACCEPTANCE.md steps 21–33 with your microphone. For each step it shows what to say, then what Voice OS logged, and records your pass or fail in `state/acceptance/`. It never opens the microphone or touches a window.

`scripts/field_check.py` runs the same features on the real desktop with phrases sent straight to the engine, in windows it opens and closes itself: `firefox`, `mousepad`, `focus`, `code`, `browse`, `github`, `form`, and `windows`. It refuses to start when less than 1.5 GB is free, or when swap is under 10% and less than 2 GB is free.

`.venv/bin/python scripts/plan_eval.py --providers groq gemini` measures plan quality: 20 fixed goals, each planned by one named provider alone and then run dry, with whether the plan was accepted at the first try, the replans, and the planning time. Results go to `state/evals/plan-eval-<time>.json` (mode 600) and a printed table. Every request is real and goes to the usage log; nothing from this computer is sent. Providers that spend money or credits (`openrouter`, `devdigest`) also need `--paid`, and need your approval. It has not been run against any provider yet.

## Architecture

The design as built is in [docs/architecture/](docs/architecture/system-overview.md): overview and layer map, components, data flow, security, task orchestration, memory, reliability, deployment, and the roadmap. [docs/SYSTEM_DESIGN_HANDOFF.md](docs/SYSTEM_DESIGN_HANDOFF.md) is the short version for a coding agent: the module map, the capability packs in the order they match, the contracts, the state on disk, and the backlog.

## Layout

- `src/voice_os/` — the system
- `src/voice_os/packs.py` — capability packs, added as a group. Their modules, in the order their phrases are tried: `desktopitems.py` (desktop folders), `context.py` (where you are), `orb.py` (the orb, the number badges, the details window by voice), `hints.py` (numbers), `resultlist.py` (results by count), `procctl.py` (programs, with `xping.py`), `clispeak.py` (computer and project questions, with `clireadings.py`), `keyactions.py` (keys and the pointer), `webcatalog.py` (popular sites), `webplace.py` (any other name), `appcatalog.py` (installed apps)
- `src/voice_os/fuzzy.py` — did you mean
- `src/voice_os/panel.py` — the details window, and the wiring of the orb
- `scripts/` — live checks and measurements: `live_session.py`, `voice_eval.py`, `plan_eval.py`, `check_sites.py`, `capability_catalog.py`, `parse_golden.py` and others
- `tests/fixtures/parse-golden.json` — what 604 recorded phrases mean, so a new command cannot quietly take an older one's words
- `docs/SPEC.md` — the governing spec
- `docs/CAPABILITIES.md` — every capability, written by `scripts/capability_catalog.py`
- `docs/USER_GUIDE.md`, `docs/TRACEABILITY.md`, `docs/KNOWN_LIMITS.md` — the user guide, requirement traceability, known limits
- `requirements/REQUIREMENTS.md` — the original notes
- `config/` — approved roots, spoken names, GitHub owner, agent settings and model routes (`config/agent.txt`), cloud models
- `state/settings.json` — listening (`hands_free`) and how Voice OS starts (`ui`)
- `state/session.json` — writing session, so resume survives a restart
- `state/audit.jsonl` — action log, without secrets: fields named like one are replaced, and every value is scrubbed of key-shaped text, labelled values, passwords in addresses, private query values and the word after a spoken secret's name
- `state/autopilot.json` — an autopilot plan, only while it can go on
- `state/tasks.sqlite3` — tasks and the state of each step
- `state/commands/` — the full output of each command line (mode 600)
- `models/` — offline speech models


## Reviewed dictation and revision

The details window has **Commands** and **Draft** modes. Commands runs the existing
allowlisted actions. Draft collects speech as text, even if the words sound like
commands. Edit recognition errors in the draft box, then choose **Insert into
Mousepad**. Exactly one Mousepad window must be open. The button inserts the
reviewed text without reinterpreting spoken punctuation. The draft stays in
memory for review and is retained after insertion; inserting twice duplicates
it. Clear draft explicitly when finished. Closing the window discards this
in-memory draft, so save important text in your editor first.

Hold Space to record one phrase when the draft editor is not focused; the big
button turns listening on and off. Escape stops. Leaving the window releases
recording. Stop stays available during processing. Listening starts at launch
only when it is on in Settings (the default), and no new speech model downloads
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

- Setup: what Voice OS needs is under [Prerequisites](#prerequisites); 1.0.0 adds no package, model, service or
  setting ([CHANGELOG.md](CHANGELOG.md), "Upgrading"). Run from this checkout with `./voice-os`, only after the
  existing instance has been closed by its owner. A worktree has no `.venv` of its own and uses the main checkout's:
  `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`, with `models/` linked from the main checkout.
- Configuration: approved file roots are in `config/approved-roots.txt`; speech
  model paths are in `src/voice_os/paths.py`. Use `./voice-os --read-only` to
  prohibit writes and launches. The model providers, their order and the routes
  per kind of request are in `config/agent.txt`; provider keys are your keys in
  `~/.config/voice-os/.env` (mode 600), never in the repository.
- Settings: `state/settings.json` holds what you chose. `hands_free` is
  listening (on unless you turned it off; Settings → **Hands-free: listen for commands** and the orb's
  left click are the same switch). `ui` is how Voice OS starts: `"orb"`, the
  default, shows only the orb; `"window"` also opens the details window
  (Settings → **Open this window when Layla starts**). `browser_bridge` is
  the optional Firefox add-on (`./voice-os bridge on` or `off`), and
  `asked_autostart` records that the start-at-login question was answered. The
  file is replaced whole on each save, mode 600.
- Private state: files that Voice OS creates under `state/` are mode 600, and
  folders it creates are 700. Files and folders that already exist keep their
  mode (on 2026-11-02 `state/` was 775 and `state/audit.jsonl` 664). Making
  those private is your choice; one way is to run `chmod 700 state` once in the
  repository folder. Files written by `scripts/` keep the default modes.
- Start at login and the menu entry: the first time the details window is shown
  (it is hidden at start) it asks
  “Start Layla when you log in?”. **Yes** writes `~/.config/autostart/voice-os.desktop`
  and `~/.local/share/applications/voice-os.desktop` (the menu entry **Layla**); **Not now** writes nothing.
  Settings → **Start Layla when I log in** turns it on or off later. From a
  terminal: `./voice-os install [--autostart]`, `./voice-os autostart on|off|status`,
  `./voice-os uninstall` (or `scripts/install.sh`, `scripts/uninstall.sh`,
  `scripts/diagnose.sh`). An entry that Voice OS did not write is left alone.
  When started without a terminal, errors go to `state/logs/panel.log`; what you
  said is not written there.
- Disable/shutdown: say `stop` or press Stop, then use Settings → **Quit Layla**
  in the details window. Closing the details window only hides it: the orb
  stays, and so does the microphone when listening is on. There is no background
  service. Quitting cancels its worker. Schedules stop with Voice OS; `cancel all
  reminders` removes them, and so does deleting `state/schedules.json` while
  Voice OS is closed.
- Update: close Voice OS, review and commit/back up your local changes, then
  review upstream changes before pulling. A developer then reruns the tests
  (`.venv/bin/python -m pytest -q`, which needs the developer tools below).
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

Engineering checks (developer-only: running Voice OS does not need them). They need pytest, mypy and ruff, which
`requirements.txt`, and so the setup above, does not install: they are the `dev` extra of `pyproject.toml`
(`pytest==9.0.3`, `mypy==1.19.1`, `ruff==0.16.10`; the main checkout's `.venv` has exactly these, `pip list`,
2026-11-27). Adding them to a `.venv` downloads them, so it needs Ahmad's word:

```bash
.venv/bin/pip install pytest==9.0.3 mypy==1.19.1 ruff==0.16.10   # needs Ahmad's word
```

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/python -m mypy
.venv/bin/ruff check .
./voice-os check
```

Run them with the project's `.venv`, as written; the first three need the developer tools, `./voice-os check` does
not. mypy reads its strict settings and the `src` folder from `pyproject.toml`. `scripts/test_all.sh` runs every
automated check in one go, and `scripts/gate.py` is the development gate run before each commit; both run pytest,
mypy and ruff, so they are developer-only too. This README keeps no test counts, because they go stale: the
results of each run, with its command and commit, are in `docs/TESTLOG.md` and,
until the integrator collects them there, in `docs/log.d/*.testlog.md` (the
newest file is the latest run). Passing unit tests does not certify live
dictation, browser insertion, the orb on the screen or anything said by voice.
Full-spec readiness is not claimed.
