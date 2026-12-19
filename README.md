# Voice OS

Speech is the input. The system types, or it carries out an action.

## Quick start

Start Layla: `/home/ahmad/Desktop/OS/voice-os` (or **Voice OS** in the applications menu). She loads her voice and
the speech models, finds the microphone, greets you for the time of day and listens hands-free. Quit her with
`/home/ahmad/Desktop/OS/voice-os quit` or **Quit Layla** in her window.

Say her name first, then what you want, in one breath:

| Say | What happens |
|---|---|
| "Hey Layla, open Firefox" · "Layla, search the web for Kalman filters" · "Layla, open the first result" | apps, the web, results |
| "Layla, what time is it" · "Layla, read this page" · "Layla, summarize this page" | answers, read aloud |
| "scroll down" · "volume up" · "next tab" | simple commands work without her name |
| "stop" · "cancel" · "stop everything" | ends what she is doing, also while she is speaking |
| "approve" · "approve submit" · "reject" | changes that matter wait for approve; sending, submitting and buying for approve submit |
| "Layla, go to sleep" · "goodbye Layla" · "good night Layla" | she sleeps: she listens only for "Hey Layla" |
| "Hey Layla" · "Layla, wake up" | she wakes and says she is listening |
| "Layla, shut down the computer" · "restart the computer" · "log out of this computer" | she says what will close and waits for approve |
| "Layla, what can I say" | the commands, spoken |

Install on a fresh copy (Xubuntu or Ubuntu with Xfce on X11): `python3 -m venv --system-site-packages .venv &&
.venv/bin/pip install -r requirements.txt`, put the two speech models in `models/` (see [Prerequisites](#prerequisites)),
put one API key in `~/.config/voice-os/.env` (mode 600) for open-ended requests, then `./voice-os check`.
What each part is built on, and the alternatives: [docs/TECHNOLOGY_CHOICES.md](docs/TECHNOLOGY_CHOICES.md). What was
tested and what was not: [docs/RELEASE_2026-12-19.md](docs/RELEASE_2026-12-19.md).

Start here:

- [docs/VOICE_OS_SYSTEM_SPECIFICATION.md](docs/VOICE_OS_SYSTEM_SPECIFICATION.md): one document with every requirement and
  its state (implemented, in progress, future), the evidence for it, the known limits, the microphone acceptance
  procedure and the decisions that are the owner's.
- [docs/VOICE_OS_RELEASE_REPORT.md](docs/VOICE_OS_RELEASE_REPORT.md): the release status and the evidence behind each gate.
- [System design and architecture](#system-design-and-architecture) in this file: every component, flow and state
  machine from the microphone to the verified action, with diagrams.

[docs/AIOS_MASTER.md](docs/AIOS_MASTER.md) is the older overview of the whole project in one document.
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

**Where this work stands (2026-12-19).** The branch `release/aios-v1`, merged into the local `main` (not pushed yet),
adds the greeting, sleep and wake, goodbye, a
confirmed shutdown, interrupting her while she speaks, `voice-os quit`, and spoken answers to questions with the
autopilot on. What was tried on this laptop and what was not: [docs/RELEASE_2026-12-19.md](docs/RELEASE_2026-12-19.md).
Automated tests run on fakes; every run is in [docs/TESTLOG.md](docs/TESTLOG.md) and the entries not yet collected into
it, `docs/log.d/*.testlog.md`. A typed command is not a microphone test: acceptance with your own voice remains
MANUAL-PENDING ([docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](docs/HARDWARE_ACCEPTANCE_CHECKLIST.md)); what is missing or
limited is in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md). The status of 2026-11-28 (BLOCKED: 14 of 118 requirement
rows failing) and its gates are in [docs/VOICE_OS_RELEASE_REPORT.md](docs/VOICE_OS_RELEASE_REPORT.md).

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

`open rock` opens https://grok.com/ in Firefox. The small speech model does not know the word grok, and it hears that name as rock. `open claude` opens Claude. `open chat gee pee tee` opens ChatGPT. `open google docs` opens Google Docs. `open co lab` opens Colab. `open git hub`, `open you tube`, `open gmail`, `open wikipedia`, `open maps`, `open calendar`, and `open google drive` open those pages the same way. Each address comes from that list. `open firefox` focuses the Firefox window you have, or starts Firefox when none is open. `search the web for cats` opens that search on DuckDuckGo. `search git hub for voice os` opens a repository search on https://github.com/search. `search git hub code for`, `search git hub issues for`, and `search git hub users for` choose the code, issue, or people list. The host and the list are chosen in code. A spoken address is refused. GitHub may ask you to sign in before code search shows results. Voice OS does not sign in and does not press Enter. `search claude` and `search google maps` open those pages. After Maps is open, say a place such as `home`, `downtown`, or `beach`, or say `search google maps for beach`. That opens `https://maps.google.com/maps?q=beach`. The place is not taken as an address. After YouTube is open, say a topic such as `cats`. That opens `https://www.youtube.com/results?search_query=cats`. Say `channels` or `playlists` to switch that same topic. Say `watch later`, `my subscriptions`, or `my playlists` to open those lists. Say `play the second video` to play a result; see [Video, sound, and the page](#video-sound-and-the-page). Voice OS cannot see Subscribe, Save, or which of your playlists is which, so it will not click them, and it will not download a video. After Wikipedia, Google Drive, Google Calendar, or Gmail is open, the next words search that site. Gmail search does not send mail. `new email` opens a Gmail compose page. The next words are pasted into the message box. Voice OS clicks that box. It does not press Enter and it does not send. `start a brainstorm` collects spoken ideas, `gather requirements` collects requirements, and `apply the notes` pastes them into ChatGPT, Grok, Claude, Docs, Colab, Mousepad, or that new email. If none of those is open, it reads the notes and types nothing. After GitHub is open, the next words search repositories, and `code`, `issues`, or `users` switches the list. After Grok, Claude, ChatGPT, Docs, or Colab is open, the next words are typed into the text field. Enter is not pressed. A terminal is not typed into. `find cancel token` still searches this project. After a page is open, a left-panel or footer name such as `you tube history`, `gmail inbox`, `calendar week`, or `my drive` opens that part of the same site. Say `left panel` or `footer` to hear the names. A dropdown is not clicked, because the menu cannot be seen, and a footer link that leaves the site is not opened. `what can I say` speaks a short overview and the help topics (`help with sites`, `list every command` for all of them; in hands-free mode `list every command` needs the name). The details window shows the whole list, the next step, and a reply when listening is paused.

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
export my task history       writes them to a new private file task-history-<UTC time>.json in Documents; changes nothing else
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

The Stop button, Escape, the Stop box on the orb (shown while Voice OS works), `./voice-os stop` in a terminal and a spoken `stop` do the same thing (in hands-free mode a stop word is also heard while a command runs; no other word is acted on then): dictation ends, every waiting approval is dropped — a step's, a form's, a revision's, and the questions to run a model's plan, resume a task or forget task history — a task waiting on a step ends as cancelled, and the running step is cancelled. When the step had already begun, Voice OS says “Stopped. It may have taken effect.” and names the step, because it cannot know how far the step got. None of the new ways to stop was tried on the real desktop or with the real microphone yet (MANUAL-PENDING, HW-4.11 to HW-4.13). All approvals go through one broker: one request waits at a time, `approve` grants tier 2 and only `approve submit` grants tier 3, a grant is used once and only for the exact action it was asked for (a step whose arguments or tier changed meanwhile does not run), and requests expire. `state/approvals.jsonl` (mode 600) keeps request ids, tiers and digests, never what was typed.

`scripts/soak.py [minutes]` drives one Voice OS actor through tasks, approvals, Stop, real test runs and code changes on the test suite's fake desktop and stand-in model, sampling memory, threads, descriptors and child processes.

`.venv/bin/python scripts/acceptance_guide.py` walks through docs/MANUAL-ACCEPTANCE.md steps 21–33 with your microphone. For each step it shows what to say, then what Voice OS logged, and records your pass or fail in `state/acceptance/`. It never opens the microphone or touches a window.

`scripts/field_check.py` runs the same features on the real desktop with phrases sent straight to the engine, in windows it opens and closes itself: `firefox`, `mousepad`, `focus`, `code`, `browse`, `github`, `form`, and `windows`. It refuses to start when less than 1.5 GB is free, or when swap is under 10% and less than 2 GB is free.

`.venv/bin/python scripts/plan_eval.py --providers groq gemini` measures plan quality: 20 fixed goals, each planned by one named provider alone and then run dry, with whether the plan was accepted at the first try, the replans, and the planning time. Results go to `state/evals/plan-eval-<time>.json` (mode 600) and a printed table. Every request is real and goes to the usage log; nothing from this computer is sent. Providers that spend money or credits (`openrouter`, `devdigest`) also need `--paid`, and need your approval. It has not been run against any provider yet.

<!-- architecture: begin (generated by state/verification/mission-2026-11-25/readme_arch.py; edit the generator's sources, not this text) -->
## System design and architecture

This section describes the system as the code has it. Two independent readers went through the code at commit `1f8a62e1` with no permission to run or change anything, and wrote down every component, flow and state machine with the file and line it comes from. The text and diagrams 2 to 10 below are generated from their results, so nothing is shown here that neither reader found in the code. Files and symbols are named, line numbers are not (they move with every commit). Diagram 1 is drawn by hand from the component list.

Six reviewed batches were merged after that commit (honest outcomes, questions about a named project, scrubbed logs, Stop from anywhere, a clean shutdown, and a batch of tests). Three further readers compared the sentences and diagrams of this section with what those merges changed, the last of them at commit `c10aa255`, and their corrections are applied below. The parts of the section those merges did not touch were not read a second time. No reader ran the program: what is described here is what the code says, and what was tried on a real desktop or with a real microphone is recorded in [docs/VOICE_OS_SYSTEM_SPECIFICATION.md](docs/VOICE_OS_SYSTEM_SPECIFICATION.md).

### Overview

- **Purpose:** a voice assistant for one person's Linux desktop. It hears a spoken command, works out what is meant,
  checks whether it may act, acts on the real desktop, checks the result and says what happened. The assistant is
  called Layla; the program and its folder are called Voice OS.
- **Supported system:** Ubuntu with the XFCE desktop on X11 (the health check wants `Desktop session: X11`), Python 3
  from the system with a project `.venv`, ALSA capture through `arecord`, Firefox, VS Code, the Xfce terminal and file
  manager. Nothing else was tried.
- **What it can do:** the generated catalogue [docs/CAPABILITIES.md](docs/CAPABILITIES.md) lists every capability with
  its tier, effects and example phrase; the catalogue is checked against the code by the commit gate.
- **Limits:** [docs/VOICE_OS_SYSTEM_SPECIFICATION.md](docs/VOICE_OS_SYSTEM_SPECIFICATION.md) holds every requirement
  with its state and the known limits.
- **Install, start, stop, troubleshoot:** "From a clean checkout to a running Layla" in this file; `./voice-os check`
  for the health check; `Quit Layla` in the settings of the details window (right-click the orb) to quit; `voice-os stop`, the orb's Stop or a spoken stop to stop what Layla is doing; the
  runbooks in [docs/runbooks/](docs/runbooks/README.md) for each message the health check or the window can give.

### Diagram 1: the whole system

```mermaid
flowchart TD
    person([Person]) --> mic[Microphone]
    mic --> capture["Audio capture: listen.py (arecord)"]
    capture --> stt["Speech recognition: stt.py (Vosk, on this computer)"]
    stt --> gate["Hands-free gate: handsfree.py"]
    key["Space key held in the details window: panel.py"] --> stt
    cli["voice-os run 'phrase': __main__.py"] --> actor
    gate --> actor["Actor, takes every phrase: ptt.py"]
    actor --> grammar["Fixed grammar, phrase tables and packs: parse.py, controls.py, packs.py"]
    actor --> pilot["Model planner: autopilot.py, taskplan.py, stepcheck.py"]
    pilot --> consent["Consent gate, what may leave the computer: consent.py"]
    consent --> models["Model chain, local or cloud: llm.py"]
    grammar --> runtime["Runtime, runs one step: runtime.py"]
    pilot --> runtime
    runtime --> orchestrator["Orchestrator, tasks of several steps: orchestrator.py"]
    runtime --> gateway["Authorisation gateway and tiers: authgate.py, authz.py"]
    gateway --> broker["Approval broker, the question to the person: approvals.py"]
    gateway --> caps["Capabilities and their contracts: registry.py, contracts.py, packs"]
    caps --> desktop["Desktop adapters: windows, apps, keys, pointer"]
    caps --> browser["Firefox: Browser Bridge, else accessibility tree and OCR"]
    caps --> files["File operations with undo: files.py, makefiles.py, filejournal.py"]
    runtime --> stores[("Stores under state/: tasks, context, audit log, effect log")]
    orchestrator --> stores
    runtime --> feedback["Feedback: speech.py, the lamp and the orb"]
    feedback --> person
    cancel["Stop: cancel.py"] -.-> runtime
    stopin["Stop button, Esc, the orb Stop box, a stop heard during a hands-free command, voice-os stop: Panel.stop_now"] -.-> cancel
    cancel -.-> pilot
```

### From the microphone to the plan

Every way in ends at one place, the Actor (`src/voice_os/ptt.py`, `Actor.accept`): speech in hands-free mode, speech while the Space key is held in the details window, a typed phrase from `voice-os run`, and a schedule. The Actor handles its own controls first (stop, approve, dictation, forms), then asks the fixed grammar, and only when that finds nothing does a model plan the request.

#### Diagram 2: voice to action in hands-free mode

```mermaid
sequenceDiagram
    participant N1 as Panel._load_model
    participant N2 as Hands-free activation
    participant N3 as Microphone
    participant N4 as Audio capture
    participant N5 as Speech recognition
    participant N6 as Window (panel)
    participant N7 as Actor
    participant N8 as Fixed grammar / Runtime
    participant N9 as Runtime
    participant N10 as execution part
    participant N11 as Speech output
    participant N12 as Orb
    N1->>N2: after the small model loads and a device is picked, _start_hands_free calibrates and starts...
    N3->>N4: record_utterance(device, threshold, 12 s, keep_going) yields one loudness segment
    N4->>N5: decode_hold in the mode the actor's state chooses (commands/page/free/paused)
    N5->>N2: Gate.admit decides whether the words act (name, follow-up 8 s, conversation 30 s, direct...
    N2->>N6: ignored words are shown with '(not for me...)', admitted words go to _hands_free_act, which...
    N6->>N7: actor.accept(text)
    N2->>N6: while that command runs on its own thread, only the stop words are heard, a stop word -) Panel._stop_heard -) stop_now, other words are dropped
    N7->>N8: after built-in controls, goals, schedules, reminders and multi-step splits...
    N9->>N10: pack claim, bind, then execute(task) (permission, approval, run, verify, audit: see the...
    N7->>N11: the reply is shown on the orb and spoken, hands-free is deaf while speaking and 0.6 s after
    N6->>N12: the outcome lamp (Done/Failed/Refused/Stopped/Approval/Unconfirmed) from the audit records...
    N2->>N2: Gate.acted opens the follow-up window and conversation after a named command's reply
```

#### Launcher and command line

Starts Voice OS from the project's own.venv and dispatches subcommands; with no subcommand it opens the window (orb + details window).

- **Files:** `voice-os`, `src/voice_os/__main__.py`
- **Interfaces:**
  - `voice-os (shell script)` (`voice-os`): takes argv; gives exec of $ROOT/.venv/bin/python -m voice_os with PYTHONPATH=$ROOT/src; exit 1 with a message when.venv is missing, also appended to state/logs/panel.log as a dated line when there is no terminal (voice-os)
  - `main` (`src/voice_os/__main__.py`): takes argv: panel (default) | listen | check | memory | hear | install | uninstall | autostart | bridge | console | studio | theater | run <phrase> | stop; flags --dry-run, --read-only, --profile; gives exit code
  - `build_actor` (`src/voice_os/__main__.py`): takes dry_run, read_only, profile, optional desktop/audit/spawn; gives a ptt.Actor wired like the window's, but with AuditLog source 'command line', no task store file, and CommandLinePilot (no plan file)
  - `answer_phrase / _run` (`src/voice_os/__main__.py`): takes one typed phrase; gives the reply, printed and spoken; exit 1 when the reply starts 'could not' or contains 'did not'
  - `CommandLinePilot` (`src/voice_os/__main__.py`): takes the actor's Autopilot; gives an autopilot that keeps no state/autopilot.json; 'continue the plan' with a window plan on disk only reads it and says WINDOW_PLAN
  - `_check` (`src/voice_os/__main__.py`): takes nothing; gives prints models, tools (arecord, xdotool, tesseract, xclip, espeak, firefox, import), microphones, speakers, host tier, GTK, vosk, anthropic; exit 1 if a required one is missing

- `_stop` (`src/voice_os/__main__.py`): takes nothing; gives a new private request file state/stop.request (mode 600, O_EXCL, O_NOFOLLOW, holding a random token) that the running window takes within 0.7 s and answers with its own Stop (Panel.stop_now); 'Stopped.' and exit 0 only when the window answered in state/stop.done.<token> that the Stop was done; exit 1 with what happened when no Voice OS runs, a request already waits, the Stop failed, a command had not ended 5 s later, or no answer came. It takes no phrase and starts nothing.
- **Inputs:** command line arguments
- **Outputs:** exit code; stdout/stderr lines; for 'run' a spoken reply
- **Depends on:** Window (panel); Actor; Audio capture; Speech recognition; Speech output; lifecycle.py (menu/autostart entries); bridge.py (execution part)
- **When it fails:** KeyboardInterrupt prints 'Stopped.' and returns 0; any other exception prints its text to stderr and returns 1 (src/voice_os/__main__.py). --dry-run with panel or listen is refused with exit 2 (src/voice_os/__main__.py). install/autostart on refuse when.venv/bin/python is missing (src/voice_os/__main__.py).
- **State it keeps:** none of its own; 'bridge on/off' writes browser_bridge to state/settings.json (src/voice_os/__main__.py)
- **Tests:** `tests/test_first_run.py::LauncherTests`, `tests/test_first_run.py::InstallTests`, `tests/test_cli_check.py::CheckTests`, `tests/test_autonomy.py::CommandLinePlanTests`, `tests/test_aios.py (test_command_line_install_status_and_uninstall)`
- **Limits to know:** 'listen' (src/voice_os/__main__.py) is the older open-microphone prototype: it drives voice_os.engine.Engine through listen.run_voice, not the Actor the window uses, and needs the large model (stt.ensure_model). It takes the window's lock state/panel.lock first: beside a running window it is refused with exit 1 ('Voice OS is already running. Quit it first, then run ./voice-os listen again.'), and a window started while it runs is refused in turn (__main__._listen, lifecycle.SingleInstance). 'hear' records about 4 s and prints both recognizer passes; nothing is saved (src/voice_os/__main__.py).

#### Window (panel) and its lifecycle

The GTK process: one instance per user, builds the Actor with every on-disk store, loads the speech model, runs hands-free or hold-to-talk, shows states on the details window and the orb, and shuts down cleanly on Quit or a signal.

- **Files:** `src/voice_os/panel.py`, `src/voice_os/lifecycle.py`
- **Interfaces:**
  - `run_panel` (`src/voice_os/panel.py`): takes read_only; gives exit code; 1 without DISPLAY or GTK 3; 0 when another instance holds the lock (that one is asked to show its details window); each refusal goes to stderr and, when stdout is not a terminal, is also appended to state/logs/panel.log as a dated 'Voice OS did not start: ...' line, without rotating the log (run_panel.refuse)
  - `SingleInstance.acquire/release` (`src/voice_os/lifecycle.py`): takes state/panel.lock; gives True if fcntl.flock(LOCK_EX|LOCK_NB) succeeded; the pid is written into the file; the kernel frees it on crash
  - `ask_running_window / take_request` (`src/voice_os/lifecycle.py`): takes state/show-details.request; gives a second launch writes the request file and waits 1.5 s for the running window to remove it; else raise_window by title via xdotool (src/voice_os/lifecycle.py)
  - `quiet_output` (`src/voice_os/lifecycle.py`): takes state/logs/panel.log; gives without a terminal: fd 1 to /dev/null (heard words are not kept), fd 2 appended to panel.log (mode 600, rotated once past 1,000,000 bytes)
  - `Panel.__init__` (`src/voice_os/panel.py`): takes read_only, context_line; gives the Actor with tasks.sqlite3, approvals.jsonl, effects file, context.sqlite3, schedules.json, form-drafts.jsonl, profile.json (src/voice_os/panel.py); autopilot.store = state/autopilot.json (src/voice_os/panel.py)
  - `Panel.run` (`src/voice_os/panel.py`): takes nothing; gives adopts coding-agent jobs, starts threads _load_model, _watch_screen, schedules (keep_ticking), shows the orb, installs 0.7 s follow timer, 60 s memory timer and SIGTERM/SIGHUP/SIGINT handlers, then Gtk.main
  - `Panel._on_destroy` (`src/voice_os/panel.py`): takes GTK destroy; gives marks closed, stops schedule thread, cancels the window's and the actor's tokens, actor.quit (ends coding-agent jobs, src/voice_os/ptt.py), cancel.end_signalled (waits for the helpers just signalled and SIGKILLs those still running, at most cancel.QUIT_BOUND, 0.6 s), Gtk.main_quit
- **Inputs:** X11 session, state/settings.json (hands_free, ui, browser_bridge, asked_autostart), config/agent.txt (effect_guard, models, sharing)
- **Outputs:** the details window and orb; lines on stdout (heard:, reply:, microphone:) and stderr (errors, start/stop)
- **Depends on:** GTK 3 / GdkX11 (python gi); Orb; Actor; Hands-free activation; Audio capture; Speech recognition; Speech output; bridge.py when browser_bridge is on (src/voice_os/panel.py)
- **When it fails:** Start and stop are written to stderr with the reason: '<time> Voice OS started, pid N' and 'stopped: <reason>' where reason is 'window closed', 'Quit in the details window', 'signal SIGTERM|SIGHUP|SIGINT' or 'error: <type>: <msg>' (src/voice_os/panel.py). A config/agent.txt that consents to nothing is logged at start, and so is the effect guard's mode, 'Effect guard (config/agent.txt): <mode>' (src/voice_os/panel.py). Each Stop writes 'stop requested' with what was running (a command, dictation, a waiting question, coding-agent jobs: kinds only), then 'stopped: ...' and 'not stopped yet: ...'; a command still ending is logged 'stopped: a command, N s after the stop request' when it ends, or 'not stopped 5 s after the stop request: a command' once (Panel.stop_now, Panel._watch_stop). These lines are written after the cancelling, and a line that cannot be written is lost, never raised (panel._logged). A failure adopting agent jobs is logged and the window starts anyway (src/voice_os/panel.py). An exception in the follow timer is logged once per distinct message and the timer keeps running (src/voice_os/panel.py). A command that raises in a worker is said as 'That did not finish.' (src/voice_os/panel.py). A yes to the first-run question and turning on the start-at-login switch write no menu or login entry when ROOT/.venv/bin/python is missing or not executable; the window says how to create the .venv instead (Panel._cannot_start).
- **State it keeps:** state/panel.lock (pid), state/show-details.request and state/stop.request (transient; a stop request left from before this start is removed unread), state/stop.done.<token> (the answer to one `voice-os stop`, removed by that command once read), state/settings.json (hands_free, ui, asked_autostart written here: src/voice_os/panel.py), state/logs/panel.log, state/logs/memory.log (one line a minute unless read-only: src/voice_os/panel.py)
- **Tests:** `tests/test_aios.py (test_one_window_at_a_time, test_without_a_terminal_errors_are_logged_and_heard_words_are_not)`, `tests/test_private_state.py`, `tests/test_mic_lost.py::PushToTalkTests`, `tests/test_mic_lost.py::HandsFreeTests`, `tests/test_listening_pins.py`, `tests/test_browse.py (decode_hold cases near line 536)`
- **Limits to know:** Closing the details window only hides it (src/voice_os/panel.py); Quit is the 'Quit Layla' button in Settings (src/voice_os/panel.py). Holding to talk is the Space key while the details window has focus (src/voice_os/panel.py); the big talk button and the orb's left click toggle hands-free listening, they do not record while held (src/voice_os/panel.py). Only one command runs at a time: _worker_lock/_worker_alive is taken by the hold, hands-free, the draft insert and the schedule thread (src/voice_os/panel.py). Low memory releases a local model that answered (src/voice_os/panel.py).

#### Orb

A small focus-refusing notification window under the window in front that mirrors the lamp state, heard line, reply, plan step and approval; left click toggles listening, right click toggles the details window. Its one control, a box at its top right, is Stop while Voice OS works and Reject while an approval or a question waits and nothing works; there is no Approve control. While Voice OS works only that box takes clicks.

- **Files:** `src/voice_os/orb.py`
- **Interfaces:**
  - `OrbModel.show/heard/reply/progress/approval/context` (`src/voice_os/orb.py`): takes state and text from the panel; gives an OrbView (plain Python)
  - `OrbWindow` (`src/voice_os/orb.py`): takes gtk, gdk, model, on_left, on_right, on_stop (Panel.stop_now), on_reject (Panel.reject_now: the word 'reject' through the hands-free turn path); gives a NOTIFICATION-type window titled PANEL_TITLE ('Layla') that never accepts focus (src/voice_os/orb.py)
  - `OrbWindow._press` (`src/voice_os/orb.py`): takes a button press; gives button 1 inside the control's box -> on_stop or on_reject; while Voice OS works every other click is let through (the input shape is only that box); otherwise button 1 -> on_left (panel._flip_listening), button 3 -> on_right (toggle_details); XTEST (synthetic) clicks are ignored
  - `OrbWindow.aside` (`src/voice_os/orb.py`): takes one pointer action of Voice OS's own (click, point, press_button, wheel, scroll, wrapped by panel.keep_clicks_off_the_orb); gives an empty input shape until it is over, so the click reaches the window under the orb; if the orb cannot step aside within ASIDE_WAIT 1 s, OrbInTheWay is raised and the action is not made
  - `COLORS` (`src/voice_os/orb.py`): takes -; gives lamp colour per state (Idle, Listening, Hands-free, Working, Speaking, Paused, Done, Failed, Refused, Stopped, Unconfirmed, Approval)
  - `ui_mode` (`src/voice_os/orb.py`): takes settings dict; gives 'window' when settings.json ui == 'window', else 'orb'
- **Inputs:** calls from Panel._show, _show_heard, _orb_reply, _apply_board, _follow
- **Outputs:** pixels; click callbacks
- **Depends on:** GTK 3 (imported inside functions)
- **When it fails:** placement errors are caught by Panel._follow (src/voice_os/panel.py)
- **State it keeps:** none on disk
- **Tests:** `tests/test_orb.py::ColourTests`, `tests/test_orb.py::MicrophoneTests`, `tests/test_orb.py::WindowTests`, `tests/test_orb.py::PlacementTests`
- **Limits to know:** orb.py is also a capability pack (listed in packs.MODULES, src/voice_os/packs.py) for 'show/hide the details'. I read only the parts that start or stop listening; drawing code was not reviewed.

#### Audio capture

Chooses a microphone, measures the room, and records 16 kHz mono 16-bit PCM through arecord, either while a key is held or as one loudness-segmented utterance.

- **Files:** `src/voice_os/listen.py`
- **Interfaces:**
  - `capture_devices` (`src/voice_os/listen.py`): takes nothing; gives [(plughw:C,D, label)] from 'arecord -l' (5 s timeout), USB/webcam first, then 'mic'
  - `pick_device` (`src/voice_os/listen.py`): takes nothing; gives the first listed device whose 0.3 s sample is not exact zeros, else any that opened, else 'default', else None
  - `calibrate` (`src/voice_os/listen.py`): takes device; gives threshold = max(450, 4 x median RMS of 0.6 s); 800 if nothing was read
  - `record_held` (`src/voice_os/listen.py`): takes device, still_held, cancel token, max_seconds=14; gives PCM bytes while held; b'' if the hold ended first; NO_SOUND if arecord ended before any data; None if arecord could not start. The arecord process is tracked by the cancel token (Stop kills it).
  - `record_utterance` (`src/voice_os/listen.py`): takes device, threshold, max_seconds=14, keep_going; gives one segment of speech (segment: from first chunk >= threshold with 0.3 s pre-roll until 0.8 s quiet, src/voice_os/listen.py); b'' for silence; NO_SOUND if the recorder ended before delivering 1 s (32000 bytes); None if arecord could not start
  - `run_voice` (`src/voice_os/listen.py`): takes Engine, transcriber, speaker; gives the prototype 'listen' loop (not used by the window)
- **Inputs:** ALSA capture device via arecord -D <dev> -f S16_LE -r 16000 -c 1 -t raw -q (src/voice_os/listen.py)
- **Outputs:** raw PCM bytes in memory
- **Depends on:** arecord (alsa-utils)
- **When it fails:** No arecord / OSError -> None (src/voice_os/listen.py); a device that is gone or busy -> NO_SOUND (src/voice_os/listen.py); the panel then forgets the device and the next try chooses again (src/voice_os/panel.py). Recorders are stopped with terminate, then kill after 1.5 s (src/voice_os/listen.py).
- **State it keeps:** none; audio is never written to disk by this module
- **Tests:** `tests/test_mic_lost.py::RecorderTests`, `tests/test_m1.py::MicrophoneChoice`, `tests/test_handsfree.py::SegmentTests`, `tests/test_listening_pins.py::IsolationTests`
- **Limits to know:** The window's hands-free recording is capped at 12 s (src/voice_os/panel.py); a hold at 14 s. Hands-free waits up to 1 s for its own recording to let go before a hold records (src/voice_os/panel.py).

#### Speech recognition

Offline Vosk/Kaldi transcription with optional JSON grammars and n-best readings; the panel's decode_hold chooses which passes to run for one recording.

- **Files:** `src/voice_os/stt.py`, `src/voice_os/panel.py (decode_hold)`, `src/voice_os/paths.py`
- **Interfaces:**
  - `Transcriber(model_path)` (`src/voice_os/stt.py`): takes a Vosk model folder; gives a recognizer factory; raises RuntimeError when MemAvailable < 256 MiB (src/voice_os/stt.py)
  - `Transcriber.transcribe` (`src/voice_os/stt.py`): takes pcm, rate, grammar (JSON list or None); gives text ('' for none)
  - `Transcriber.choices` (`src/voice_os/stt.py`): takes pcm, grammar, count=5; gives [(text, score)] best first (SetMaxAlternatives)
  - `Transcriber.dictation` (`src/voice_os/stt.py`): takes pcm; gives free text preferring readings with spoken punctuation within 2.0 of the best (pick_dictation, src/voice_os/stt.py)
  - `ensure_model` (`src/voice_os/stt.py`): takes nothing; gives paths.MODEL or RuntimeError; never downloads
  - `decode_hold` (`src/voice_os/panel.py`): takes transcriber, audio, mode in {paused, commands, page, free, stops}; gives the heard text. commands: grammar pass, a whole listed phrase that ranks first or within NEAR_TIE=1.0 wins; 'search... for' and non-phrase input get a free pass; page: page grammar else free; paused: tiny grammar, only PAUSED_PHRASES count; free: dictation; stops: while a hands-free command runs, a grammar of the stop words alone (handsfree.stop_phrases), one pass, nothing logged, anything else ''
- **Inputs:** PCM from Audio capture; grammar from parse.command_grammar / page_grammar / paused_grammar
- **Outputs:** text
- **Depends on:** vosk (python); models/vosk-model-small-en-us-0.15 (COMMAND_MODEL, src/voice_os/paths.py); models/vosk-model-en-us-0.22-lgraph if present (MODEL, src/voice_os/paths.py; used by 'listen'); Fixed grammar
- **When it fails:** Panel._load_model: no model folder -> 'The speech model is missing.'; vosk cannot be imported -> 'The speech recognizer (vosk) is not installed. Run ./voice-os check. The microphone is off.'; any other constructor error -> 'The speech model did not load.' and the microphone stays off (src/voice_os/panel.py). Malformed recognizer JSON yields '' (src/voice_os/stt.py).
- **State it keeps:** the loaded model in memory
- **Tests:** `tests/test_voice_regression.py::GrammarTests`, `tests/test_voice_regression.py::VocabularyTests`, `tests/test_voice_regression.py::DictationReadingTests`, `tests/test_listening_pins.py::MemoryGuardTests`, `tests/test_cli_check.py::RecognizerTests`, `tests/test_browse.py (decode_hold)`
- **Limits to know:** The window always uses the small model (src/voice_os/panel.py). Mode choice: 'free' while dictating/writing/a page draft/add-on wait/brainstorm session, 'page' in site mode, 'paused' while paused (src/voice_os/panel.py). A free pass is run in addition to the grammar pass in commands mode, so one hold may be decoded twice (src/voice_os/panel.py).

#### Fixed grammar and phrase tables

Code-only tables that both build the recognizer grammar and parse words into a Command; no model and no network.

- **Files:** `src/voice_os/parse.py`, `src/voice_os/controls.py`, `src/voice_os/packs.py`, `src/voice_os/projectask.py`, `config/spoken-names.txt`, `config/approved-roots.txt` (spoken names of projects)
- **Interfaces:**
  - `parse` (`src/voice_os/parse.py`): takes text; gives Command(kind in {empty, action, control, refuse, start_writing, write_text, dictation}, name, query, target, extra) by trying in order: finish install, start writing, _control, controls.control_command, github, web, maps, youtube, wiki/drive/calendar/gmail, library, section, named page, download, file command, write, open (src/voice_os/parse.py)
  - `control_command` (`src/voice_os/controls.py`): takes normalized phrase; gives Control(capability, arguments) or Control(refusal) or None; packs are tried last (src/voice_os/controls.py)
  - `packs.match / packs.claim / packs.phrases` (`src/voice_os/packs.py`): takes phrase (claim also the runtime); gives first pack capability; a screen-dependent claim over the older meaning; grammar phrases. Pack modules in order at src/voice_os/packs.py
  - `command_grammar / page_grammar / paused_grammar` (`src/voice_os/parse.py`): takes nothing; gives JSON phrase list + '[unk]' (words not in the small model dropped, src/voice_os/parse.py)
  - `is_command_phrase` (`src/voice_os/parse.py`): takes heard; gives True when it is one whole listed phrase, with or without a wake word
  - `heard_words / strip_aios / strip_wake / strip_layla / heard_slips` (`src/voice_os/parse.py`): takes transcript; gives normalized words, wake names removed, known mishearings rewritten
- **Inputs:** heard text
- **Outputs:** Command / Control objects; grammar JSON
- **Depends on:** text.normalize; sites/webcatalog/apps matchers (not opened)
- **When it fails:** No exceptions by design; an unmatched phrase is Command('dictation') (src/voice_os/parse.py); a refusal is Command('refuse', text) which the planner returns as the reply (src/voice_os/runtime.py)
- **State it keeps:** lru caches only
- **Tests:** `tests/test_m1.py::ParseTests`, `tests/test_controls.py::ParseTests`, `tests/test_controls.py::RecognitionTests`, `tests/test_packs.py::PackTests`, `tests/test_voice_regression.py::SentenceSlipTests`, `tests/test_voice_regression.py::Phase7SlipTests`
- **Limits to know:** Order matters: packs come after every older phrase so none changes meaning (src/voice_os/packs.py). The grammar is built from the same tables the parser uses (src/voice_os/controls.py).

A repository question is answered on this computer, never by a model. "what changed in voice os", "is my X repository clean", "what branch is X on", "what changed since the last commit", "check the git status" and "the git status of X" plan project_changes (tier 0, a git status of the approved project) in controls.control_command; "summarize the failures" is test_results and "run the existing test suite" is run_tests. A name the grammar does not hold is taken by the voice_os.projectask pack's claim only when, whole, it is an approved project's name or a name the owner gave it in config/approved-roots.txt; other words keep the meaning they had. projects.resolve matches a name whole or by its sound, never by a part ("classroom" is not classroomos). When two projects answer to the name, or no project is in view, it says "Say which project", and an approved project's name said next, within 60 s and before any Stop or other step, runs the same question for that project, once.

#### Hands-free activation (Gate and loop)

Decides, for each stretch of speech heard without the button, whether the actor hears it: her name, a follow-up window, a conversation, a safe direct command, an approval answer, dictation, or nothing.

- **Files:** `src/voice_os/handsfree.py`
- **Interfaces:**
  - `HandsFree.once / run / stop` (`src/voice_os/handsfree.py`): takes injected record, decode, act, ignored, ready, actor, say, lost, back, and optional stop_ready, hear_stop, on_stop; gives one turn: 'waiting' | 'lost' | 'silence' | 'ignored' | 'acted'
  - `Gate.admit` (`src/voice_os/handsfree.py`): takes heard text, actor; gives text for the actor, or None (ignored)
  - `addressed` (`src/voice_os/handsfree.py`): takes heard; gives (words after the name, whether the name was said)
  - `direct` (`src/voice_os/handsfree.py`): takes text; gives True when a whole fixed phrase plans to tier 0-1 with no click, writing, recipe, data change, memory effect or run-time-bound tier; or a listed control / 'help with...'
- **Inputs:** recordings from Panel._hands_free_record; actor state (paused, pending approvals, drafting)
- **Outputs:** calls to Panel._hands_free_act(text); hints spoken through Panel._hands_free_hint; while a command it heard runs, a stop word calls Panel._stop_heard (the command's token cancelled at once, then Panel.stop_now)
- **Depends on:** Fixed grammar (parse); runtime.plan and registry tiers (execution part) for direct; Window (panel)
- **When it fails:** an exception in one turn sleeps 0.5 s and the loop continues (src/voice_os/handsfree.py); no sound -> pause LOST_FIRST_PAUSE 1 s doubling to LOST_MAX_PAUSE 8 s, said once after LOST_SAY_AFTER=3 misses (src/voice_os/handsfree.py; src/voice_os/panel.py)
- **State it keeps:** in memory: follow_until (8 s), talk_until (30 s conversation), named_until, hinted, grant_after (2.5 s echo guard) (src/voice_os/handsfree.py)
- **Tests:** `tests/test_handsfree.py::AddressTests`, `tests/test_handsfree.py::GateTests`, `tests/test_handsfree.py::LoopTests`, `tests/test_handsfree.py::DirectPhraseTests`, `tests/test_handsfree.py::TierThreeLoopTests`, `tests/test_layla.py::WakeTests`, and 2 more
- **Limits to know:** Recordings under MIN_AUDIO_BYTES=9600 (0.3 s) are dropped (src/voice_os/handsfree.py). ready is false while a command runs, the key is held, Voice OS speaks, a draft is collected, or within 0.6 s after speaking (src/voice_os/panel.py). On by default: hands_free_wanted returns True unless settings.json says false (src/voice_os/lifecycle.py). While a command it heard runs (HandsFree._act_listening), the command runs on a thread of its own and the loop records only while Panel._stop_ready holds (hands-free on, the command running, Space not held, no draft, Voice OS not speaking and past the echo guard, sound delivered), decoding with the stop words alone; every other word is dropped there, not acted on, shown or logged. 'stop writing' or 'stop dictation' said while a dictated chunk is typed cancels that chunk and then ends only the dictation (src/voice_os/handsfree.py, src/voice_os/panel.py).

#### Actor (phrase dispatcher)

Turns one transcript into a reply: built-in controls (stop, pause, approve/reject, help, status), dictation and writing, forms, then goals for the autopilot, schedules and reminders, multi-step sentences to the orchestrator, and finally a single command through the runtime's fixed planner, with a model plan as the last resort.

- **Files:** `src/voice_os/ptt.py`
- **Interfaces:**
  - `Actor.__init__` (`src/voice_os/ptt.py`): takes desktop, cancel token, mode flags, audit, capabilities, planner, store paths, media/volume/screen/system, local_model, agent_model, effects; gives an actor owning Broker + Gateway (src/voice_os/ptt.py), PageDraft, Writer, FieldDictation, ContextStore, Runtime, FormSession, TaskStore, ActorSchedules, Orchestrator, LongTasks, Supervisor, Autopilot (or SessionOnlyPilot when not persisting, src/voice_os/ptt.py)
  - `Actor.accept` (`src/voice_os/ptt.py`): takes transcript, microphone_open; gives reply text; prepends a set-aside-file notice and spend-cap notices once (src/voice_os/ptt.py)
  - `Actor._accept` (`src/voice_os/ptt.py`): takes transcript; gives reply; dispatch order lines 395-760; the fixed-command path is self.runtime.command(text) (src/voice_os/ptt.py)
  - `Actor.halt` (`src/voice_os/ptt.py`): takes nothing; gives Stop: cancels the token, gateway.stop_now, stops agent pipelines/jobs, releases held keys, abandons drafts and forms, drops pending approvals and the autopilot plan, resets modes
  - `Actor.quit` (`src/voice_os/ptt.py`): takes nothing; gives number of coding-agent jobs ended (agentpipes.stop_all quitting=True)
  - `Actor._model_plan` (`src/voice_os/ptt.py`): takes goal words no command covered; gives autopilot (autonomy auto and ready), a free answer for questions, or a local-model plan (planning.plan_request) asked for approval as 'run_plan'
- **Inputs:** text from the window (hold or hands-free), the command line, or schedules
- **Outputs:** reply text; effects via Runtime (execution part)
- **Depends on:** Fixed grammar; Runtime (execution part: runtime.command, runtime.plan); Autopilot; Model chain; Consent gate; authgate.Gateway and approvals.Broker (execution part); Orchestrator and TaskStore (execution part)
- **When it fails:** Empty or [unk] -> 'I did not catch that.' (or 'Say approve or reject.' / 'Layla is paused.') (src/voice_os/ptt.py); while paused anything outside _DURING_PAUSE -> 'Layla is paused. Say resume listening.' (src/voice_os/ptt.py); a cancelled token -> 'Stopped.' (src/voice_os/ptt.py); unknown words that look like a task go to _model_plan (src/voice_os/ptt.py); dead ends may get a fuzzy 'did you mean' (src/voice_os/ptt.py).
- **State it keeps:** in memory: paused, phase, site_mode, addon_wait, session, confirm_wait/confirm_ticket, suggested, last/heard; on disk through its stores when persist is true (persists = not read_only and not dry_run, src/voice_os/policy.py; src/voice_os/ptt.py)
- **Tests:** `tests/test_m1.py::ActorTests`, `tests/test_m1.py::CancelTests`, `tests/test_autonomy.py::ActorAutopilotTests`, `tests/test_layla.py::HandsFreeAnswersTests`, `tests/test_e2e_scenarios.py`, `tests/test_acceptance_procedures.py`
- **Limits to know:** The module docstring calls it 'Push-to-talk commands' but it serves every input path. A hold and a hands-free phrase reach the same accept. Only the window passes tasks=state/tasks.sqlite3, so only it marks open tasks interrupted at start (src/voice_os/ptt.py; src/voice_os/panel.py).

#### Autopilot (model planner loop)

For an explicit goal ('autopilot...', 'agent...', 'do it for me...', a recipe, or an uncovered request with autonomy auto), observes, asks the model for a whole plan, checks it in code, runs it in rounds through the orchestrator, verifies from task-store records, retries/replans within bounds, and keeps an unfinished plan on disk.

- **Files:** `src/voice_os/autopilot.py`, `src/voice_os/taskplan.py`, `src/voice_os/stepcheck.py`, `src/voice_os/planning.py (local-model plan path, partly read)`
- **Interfaces:**
  - `explicit_goal` (`src/voice_os/autopilot.py`): takes text; gives the goal after a trigger word (_TRIGGER, src/voice_os/autopilot.py) or None
  - `Autopilot.start` (`src/voice_os/autopilot.py`): takes goal; gives reply; refuses when no model is ready; replaces any held/paused/kept plan; asks approval first when autonomy is 'plan' (Hooks.confirm -> Actor._plan_confirm, src/voice_os/ptt.py)
  - `Autopilot.plan` (`src/voice_os/autopilot.py`): takes goal, task_id; gives TaskPlan (recipe without a model, or the model's JSON through build_plan, up to MAX_PLAN_TRIES=2) or the reason
  - `build_plan` (`src/voice_os/taskplan.py`): takes model JSON, goal, check, task_id; gives TaskPlan or problems: parts must cover the request's words, every part a step, steps checked and ordered by dependencies
  - `check_step` (`src/voice_os/stepcheck.py`): takes {do: phrase} or {run: command line}; gives Checked(phrase, tier from the registry, capability, idempotent, ActionSpec) or a refusal (key-shaped text, unknown, not one command, invalid arguments, tier 4)
  - `must_ask / ask_first` (`src/voice_os/stepcheck.py`): takes goal, step, model; gives a reason a tier 0-1 step must wait for approve (it reaches out or runs a command and was written after reading screen/page text with words the person did not say; the title of a Firefox window or of a program Voice OS does not know counts as page text), or prints or reads project files (a line that prints project content, or a capability whose reply holds file text, such as read_document) that a cloud model would receive; the approve lets those files reach only the cloud models the question named, and when those models changed while it waited, nothing runs and the question is asked again
  - `Autopilot._run / _absorb / _recover` (`src/voice_os/autopilot.py`): takes session; gives rounds of up to SEGMENT=10 steps via Hooks.run_round (consent.run_round -> orchestrator.start, src/voice_os/consent.py); outcome from task-store step states
  - `Autopilot.save / restore / continue_plan` (`src/voice_os/autopilot.py`): takes session; gives state/autopilot.json (format 2, mode 600, whole-file write) while state in KEPT={running, recovering, waiting, paused}; removed otherwise
- **Inputs:** goal words; observation (consent.observe, src/voice_os/consent.py); model answers
- **Outputs:** spoken plan preview and outcome; steps executed through the orchestrator
- **Depends on:** Model chain; Consent gate; Orchestrator, TaskStore, Runtime and registry (execution part); recipes.py (not opened)
- **When it fails:** Model problem -> 'I could not plan that:...' or Stop's 'Stopped.' (src/voice_os/autopilot.py). Limits: MAX_TOTAL_STEPS=30, MAX_REPLANS=2, MAX_DECIDES=4 (src/voice_os/autopilot.py). A failed step is retried once only if idempotent, tier <= 1 and its reply matches _PASSING, after 2.0 s (src/voice_os/autopilot.py). A step whose state is running/unknown is never repeated and ends the plan (src/voice_os/autopilot.py). Dependent steps of a failed step are blocked (src/voice_os/autopilot.py). A save that fails with OSError is silently skipped (src/voice_os/autopilot.py).
- **State it keeps:** state/autopilot.json (window only; CommandLinePilot keeps none); Session in memory (last, held, paused)
- **Tests:** `tests/test_autonomy.py::AutopilotParseTests`, `tests/test_autonomy.py::LoopTests`, `tests/test_autonomy.py::ObserveTests`, `tests/test_taskplan.py::CompletenessTests`, `tests/test_taskplan.py::StepAndOrderTests`, `tests/test_capability_contract.py`, and 3 more
- **Limits to know:** Tiers come from the registry, never the model (src/voice_os/stepcheck.py). The model is gated by consent.gated(..., 'autopilot_round', None) so each request's content kinds are computed from the prompt parts (src/voice_os/ptt.py; src/voice_os/consent.py).

#### Model chain

One interface over OpenAI-compatible cloud providers and the local Ollama model: the first ready model answers, failures fall through, routes per purpose, spend caps, a usage log without prompts.

- **Files:** `src/voice_os/llm.py`, `src/voice_os/assistant.py (LocalModel, KEY_FILE)`, `src/voice_os/report.py (AgentSettings)`, `config/agent.txt`, `config/cloud-models.txt`, `config/local-model.txt`
- **Interfaces:**
  - `agent_chain` (`src/voice_os/llm.py`): takes purpose; gives ModelChain from config/agent.txt providers + routes + spend caps, LocalModel last; 'providers local' -> LocalModel only
  - `ModelChain.ask` (`src/voice_os/llm.py`): takes prompt, system, options; gives Answer from the first ready model; stops between models on Stop or when < MIN_REQUEST_SECONDS=5 s remain
  - `ModelChain.for_purpose / for_purpose` (`src/voice_os/llm.py`): takes purpose (plan, check, summary, code, change); gives the routed chain
  - `files_model` (`src/voice_os/llm.py`): takes chain; gives the chain, or LocalModel alone when cloud_files is no
  - `PROVIDERS` (`src/voice_os/llm.py`): takes -; gives groq, gemini, openrouter, cerebras, devdigest, openrouter-free, openrouter-pro
- **Inputs:** prompts from senders; keys from the environment or ~/.config/voice-os/.env (src/voice_os/assistant.py)
- **Outputs:** Answer(text|problem); state/logs/model-usage.jsonl lines (provider, model, purpose, seconds, tokens, cost; not prompt or answer) (src/voice_os/llm.py)
- **Depends on:** network for cloud providers; Ollama at the address in config/local-model.txt (qwen3.6b http://127.0.0.1 in this tree)
- **When it fails:** No ready model -> Answer(problem='No model is ready....') (src/voice_os/llm.py); answers record whether a request may have been sent (src/voice_os/llm.py).
- **State it keeps:** state/logs/model-usage.jsonl; per-model notices in memory
- **Tests:** `tests/test_autonomy.py::CloudModelTests`, `tests/test_autonomy.py::FallbackModelTests`, `tests/test_autonomy.py::ProviderOrderTests`, `tests/test_autonomy.py::UsageTests`, `tests/test_cloud_route.py`, `tests/test_deepseek_routes.py`
- **Limits to know:** CloudModel request code (src/voice_os/llm.py) and LocalModel/ModelManager were not reviewed in detail.

#### Consent gate for model requests (what may leave the computer)

Every request of the free question, compose, 'write... here', the plan request and the autopilot rounds is a gateway decision on consent computed from config/agent.txt; parts of an autopilot prompt whose kind a switch keeps local are replaced by a placeholder on a cloud route.

- **Files:** `src/voice_os/consent.py`
- **Interfaces:**
  - `decide` (`src/voice_os/consent.py`): takes model, purpose, kinds; gives Consent(purpose, route, kinds, refused=first kind no switch allows); route 'local' needs nothing
  - `gated / Gated.ask` (`src/voice_os/consent.py`): takes actor, model, action, kinds (None = autopilot, kinds computed); gives the model's Answer only after gateway.authorise grants and inside gateway.executing; else Answer(problem=reason)
  - `compose` (`src/voice_os/consent.py`): takes prompt parts, cloud, settings, held; gives (text to send, declared kinds); a disallowed part becomes PRIVATE
  - `observe` (`src/voice_os/consent.py`): takes actor; gives the autopilot's observation as labelled parts: front window and open window titles always, a title that may be a page's own (a Firefox window's, or one of a program Voice OS does not know) also as page text, withheld on a cloud route while cloud_page_text is off; planner notes, last command output and front-window text only as switches allow
  - `SWITCHES / FREE` (`src/voice_os/consent.py`): takes -; gives kind -> switch: screen_text cloud_screen_text, command_output cloud_command_output, results cloud_choice_text|cloud_page_text, page_text cloud_page_text, files cloud_files, choices cloud_choice_text; words and title need none
- **Inputs:** prompt, config/agent.txt (report.load_settings, src/voice_os/report.py)
- **Outputs:** a sent request or a refusal sentence (REFUSED, STOPPED, HALTED, NOTHING_READY, src/voice_os/consent.py)
- **Depends on:** authgate.Gateway (execution part); Model chain
- **When it fails:** No grant -> refusal text (src/voice_os/consent.py); route changed since the decision -> ROUTE_CHANGED and the grant released (src/voice_os/consent.py); Stop -> 'Stopped.' (src/voice_os/consent.py); no model answered -> recorded failed with sent_no_answer/unreached (src/voice_os/consent.py).
- **State it keeps:** actor.disclosed (last 64 texts with kinds, in memory, src/voice_os/consent.py)
- **Tests:** `tests/test_cloud_consent.py::SendTests`, `tests/test_cloud_consent.py::RefusalTests`, `tests/test_consent_fixes.py::ReplyKindsTests`, `tests/test_consent_fixes.py::StopTests`, `tests/test_consent_fixes.py::ForgedConsentTests`, `tests/test_cloud_disclosure.py`
- **Limits to know:** Per the module docstring, a model asked directly (not through Gated) is not decided here (src/voice_os/consent.py); which other modules ask models directly was not established. A read config file that cannot be read sends nothing (CLOSED, src/voice_os/report.py).

#### Speech output

Speaks replies with a long-lived Piper process (voice 'Layla' = en_US-amy-medium) played through aplay, falling back to espeak; a cancel token cuts playback.

- **Files:** `src/voice_os/speech.py`
- **Interfaces:**
  - `speak` (`src/voice_os/speech.py`): takes text, optional CancelToken; gives True if played to the end (or empty), False if stopped or nothing could play
  - `use_voice` (`src/voice_os/speech.py`): takes layla | lessac | ryan; gives the sentence said; restarts the Piper worker
  - `voice_label / speak_argv` (`src/voice_os/speech.py`): takes -; gives which engine and voice the next reply uses
- **Inputs:** reply text (max 20000 bytes to the worker)
- **Outputs:** sound
- **Depends on:** Piper in /home/ahmad/Projects/ClassroomOS/services/classroom-api/.venv (src/voice_os/speech.py); voice files in /home/ahmad/Projects/ClassroomOS/services/classroom-api/data/voices (src/voice_os/speech.py); aplay; espeak
- **When it fails:** Worker failure is retried once with a fresh process (src/voice_os/speech.py); then espeak; then 'speech: could not speak' on stderr, never the words (src/voice_os/speech.py).
- **State it keeps:** one Piper subprocess per Voice OS process (_ENGINE, src/voice_os/speech.py)
- **Tests:** `tests/test_speech_health.py::SpeakTests`, `tests/test_layla.py::VoiceTests`
- **Limits to know:** The voice and Piper paths are absolute paths into another project on this machine; on another computer only espeak speaks. While speaking, hands-free does not listen, and for 0.6 s after (src/voice_os/panel.py).

#### Settings files and their owners

Who reads and writes each pipeline setting.

- **Files:** `state/settings.json`, `config/agent.txt`, `config/cloud-models.txt`, `config/local-model.txt`, `config/spoken-names.txt`, `~/.config/voice-os/.env`
- **Interfaces:**
  - `lifecycle.load_settings / save_settings` (`src/voice_os/lifecycle.py`): takes state/settings.json; gives dict ({} on any read error); written whole via write_private (mode 600)
  - `report.load_settings` (`src/voice_os/report.py`): takes config/agent.txt; gives AgentSettings(autonomy, cloud_* switches, providers, routes, spend_caps) (src/voice_os/report.py); plus effect_guard, animate, glide_ms, typing_delay_ms, scroll_delay_ms, page_fetch keys (src/voice_os/report.py)
- **Inputs:** -
- **Outputs:** -
- **When it fails:** state/settings.json unreadable -> {} (defaults: hands_free on, ui orb, bridge off). config/agent.txt: unknown names/bad values keep defaults except consent switches read 'no', bare providers reads 'local', unreadable file is CLOSED (src/voice_os/report.py).
- **State it keeps:** state/settings.json keys: hands_free (panel Settings switch src/voice_os/panel.py, spoken 'hands free on/off' src/voice_os/panel.py and src/voice_os/layla.py), ui (details-window switch src/voice_os/panel.py), asked_autostart (first-run question src/voice_os/panel.py), browser_bridge ('voice-os bridge on|off' src/voice_os/__main__.py). config/*.txt are edited by the person; no pipeline code writes them (not exhaustively checked).
- **Tests:** `tests/test_aios.py`, `tests/test_private_state.py`, `tests/test_consent_fixes.py::SettingsNowTests`
- **Limits to know:** Read-only and dry-run sessions do not save the spoken hands-free setting (src/voice_os/panel.py).

### From the plan to the verified result

A step runs only through the runtime. The runtime asks the authorisation gateway, which decides by the capability's tier; the capability then runs once, inside a grant, after an "attempted" record was written to the effect log; only the capability's own check can mark the step verified.

A step whose check is only the capability's own reply (verify_level self_reported) is still recorded verified, but its audit record carries proof 'reported' and the gateway's 'verified' event says verification 'reported', not 'proved'.

#### Diagram 3: one command from the phrase to the feedback

```mermaid
sequenceDiagram
    participant N1 as Actor
    participant N2 as Runtime
    participant N3 as planner (fixed grammar / browser...
    participant N4 as Capability packs
    participant N5 as binders
    participant N6 as Capability registry
    participant N7 as Authorisation gateway
    participant N8 as Effect log
    participant N9 as Target binding
    participant N10 as worker thread
    participant N11 as worker
    participant N12 as capability.run
    participant N13 as Desktop adapters
    participant N14 as capability.verify
    participant N15 as Audit log
    participant N16 as Context store
    N1->>N2: the transcript (after stop/approve/task-command handling) is passed to Runtime.command
    N2->>N3: planned = self.planner(text): a Task of one step, a refusal string or None
    N2->>N4: a pack may claim the phrase by its on-screen state, or by an approved project's name (Runtime._claimed) before anything is bound
    N2->>N5: _bind makes described names exact (newest download, the window to close, pack bind, route...
    N2->>N6: tier_for and validate, tier 4 or invalid arguments -) blocked and logged
    N2->>N7: authorise(AuthorisationRequest owner=runtime, tier_source=registry, effects, uses, lifetime...
    N7->>N8: 'requested' then 'authorized' (auto grant for tier 0/1)
    N2->>N9: _prepare_step binds the target (tier)=1 with a bound kind), snapshot for tier)=2, preview...
    N2->>N10: _attempts -) _once: worker started and joined for capability.timeout_s
    N11->>N7: contract and target re-checked, drift checked, then gateway.executing writes 'attempted'...
    N12->>N13: effect primitives call authgate.require first (refuses only when the guard is on)
    N2->>N14: the capability's own check of the observed state, gateway.verified records 'verified' or...
    N2->>N15: _log appends one record (verified or failed with evidence)
    N2->>N16: memory.after writes changed notes through
    N2->>N1: the reply text is said and shown (_say)
```

#### Capability registry

The allowlist of what can run: a name absent from CAPABILITIES cannot run. Each entry is a voice_os.contracts.Capability with its run, verify, tier, time limit, retries and full contract. It also validates arguments and computes a step's tier from the capability and its arguments.

- **Files:** `src/voice_os/registry.py`, `src/voice_os/installcap.py`
- **Interfaces:**
  - `CAPABILITIES` (`src/voice_os/registry.py`): takes -; gives dict name -> Capability; 75 built-in entries via _spec (registry.py) plus every pack capability merged at registry.py (CAPABILITIES.update(packs.capabilities)). docs/CAPABILITIES.md (generated, checked by the gate's catalog check) states 160 capabilities, 85 from packs.
  - `validate` (`src/voice_os/registry.py`): takes Capability, arguments dict; gives None when acceptable, else a reason: missing/unexpected argument, privileged argument (sudo, root, shell, command, argv: registry.py), empty or non-text value, a value with newline; | & $ or backtick, an app or site not allowlisted, or a per-capability check (_control_arguments_ok, registry.py)
  - `tier_for` (`src/voice_os/registry.py`): takes capability name, arguments, capability table; gives int tier 0-4 or None for an unknown name; a privileged argument or a value 'sudo'/'su'/'pkexec' gives 4; click raises the tier by its label, dialog context and control words (clicks.tier_for_label, context_tier); run_command uses commands.tier_of; else max(capability.tier, capability.tier_of(arguments)). Never read from a model or a task file (docstring registry.py).
  - `browser_capabilities` (`src/voice_os/installcap.py`): takes -; gives CAPABILITIES plus install_extension: the table both the window (panel.py) and `voice-os run` (__main__.py) give the actor
  - `ROUTED / _route_binder` (`src/voice_os/registry.py`): takes step arguments, runtime; gives binds 'route' (local or a cloud provider from config/agent.txt's chain, voice_os.llm.route_label) before the tier is computed, so a cloud route raises the tier (cloudsend.route_tier); screen words only while cloud_screen_text allows, project files only while cloud_files allows (registry.py)
- **Inputs:** A capability name and the step's arguments (from the fixed grammar, a pack match, a pack claim, or a stored ActionSpec).
- **Outputs:** Validation result, a tier, and the Capability object whose run/verify the runtime calls.
- **Depends on:** Action contracts; Capability packs; the per-capability modules imported at registry.py (apps, sites, windows, clicks, browse, files, makefiles, patches, media,...)
- **When it fails:** Constructing a Capability with an invalid contract raises ValueError at import (contracts.py), so a bad entry stops Voice OS from loading. validate/tier_for never raise for bad input; they return a reason or tier 4 / None.
- **State it keeps:** none (module-level tables)
- **Tests:** `tests/test_capability_contract.py`, `tests/test_c1_contracts.py`, `tests/test_controls.py`, `tests/test_click_tiers.py`, `tests/test_equivalent_tiers.py`, `tests/test_capability_coverage.py`
- **Limits to know:** Several entries are replaced after definition with dataclasses.replace to attach binders and argument-dependent tiers (registry.py: click context, route binders, close_tab tier 2, propose_fix project binding, summarize_page sends binder). install_extension exists only in the table the window and CLI pass, not in registry.CAPABILITIES.

#### Action contracts

The typed vocabulary of a step: Capability (what can run and its full contract), ActionSpec (one planned step, made once and run from its fields), TargetRef, and Outcome with the rule that reads a step's outcome from the audit records it wrote.

- **Files:** `src/voice_os/contracts.py`
- **Interfaces:**
  - `Capability` (`src/voice_os/contracts.py`): takes name, tier, timeout_s, retry_limit, idempotent, arguments, run, verify, optional preview/valid/goal/tier_of/bind/private/bound_arguments, and keyword-only verify_level, method, expects, target_kind, effects, category, rollback, reversible; gives a frozen contract; __post_init__ raises when contract_problem finds a fault
  - `contract_problem` (`src/voice_os/contracts.py`): takes contract fields; gives "" or the reason: values outside closed sets (VERIFY_LEVELS effect|delivered|self_reported contracts.py; METHODS contracts.py; TARGET_KINDS contracts.py; effect kinds, categories, reversibility from authz), a tier-3 step marked idempotent, retries on a non-idempotent step or above tier 1, an irreversible action naming a rollback, a read that is not reversible
  - `ActionSpec` (`src/voice_os/contracts.py`): takes action_id, capability, arguments, target, tier, approval, idempotent, retry_limit, timeout_s, verification, verify_level, method, goal, expects, phrase, preview_digest; gives a step planned once; digest (contracts.py) binds approvals; to_json/from_json (contracts.py/455, SPEC_FORMAT 4 at contracts.py) store it in the task store
  - `APPROVALS` (`src/voice_os/contracts.py`): takes -; gives {0:'none', 1:'none', 2:'approve', 3:'approve submit'}
  - `classify` (`src/voice_os/contracts.py`): takes one audit record; gives Outcome: approval 'pending' -> WAITING; evidence 'stopped while it ran' (STOPPED_PART_WAY, a Stop after the step's run began) -> UNKNOWN; 'cancelled' -> CANCELLED; rejected/expired or evidence in _NOT_RUN -> BLOCKED; verified true -> SUCCEEDED; evidence in _UNCONFIRMED -> UNKNOWN; else FAILED. The evidence is read without the suffix '; finished after its time limit' (OVERDUE), so a step whose run returned after its limit is classed by its own check
  - `result_from_records` (`src/voice_os/contracts.py`): takes the records a step wrote (late rows dropped), what was said; gives ActionResult with the worst outcome (_SEVERITY, contracts.py); no records at all -> UNKNOWN
  - `private_evidence` (`src/voice_os/contracts.py`): takes evidence text; gives the text if it is a fixed code (also with the OVERDUE suffix), else 'Private evidence: N characters.'
- **Inputs:** Registry entries; audit records.
- **Outputs:** Validated contracts, specs, outcomes.
- **Depends on:** Effect and authorisation vocabulary (authz)
- **When it fails:** A malformed Capability or ActionSpec raises ValueError at construction (contracts.py). ActionSpec.from_json returns a reason string instead of raising for stored data (contracts.py).
- **State it keeps:** none
- **Tests:** `tests/test_contracts.py::test_a_step_is_its_worst_record_and_nothing_logged_is_unknown`, `tests/test_action_specs.py`, `tests/test_prepared_specs.py`, `tests/test_c1_contracts.py`
- **Limits to know:** Outcome has six values (contracts.py); 'running' is not an outcome. A timeout is UNKNOWN (evidence 'timeout' in _UNCONFIRMED, contracts.py), never retried. So are a worker's evidence after its time limit ('outcome unknown after its time limit', and the late rows 'finished after its time limit; not verified' and 'ended after its time limit') and a Stop after the step's run began ('stopped while it ran').

#### Capability packs

Groups of capabilities each defined in one module (PACK) with its phrase matcher, grammar phrases, planner commands and optional claim; merged into the registry and tried by the grammar after every older phrase.

- **Files:** `src/voice_os/packs.py`, `the 25 modules in packs.MODULES (packs.py:59-74), e.g. src/voice_os/fileops.py, src/voice_os/keyactions.py, src/voice_os/agentjobs.py`
- **Interfaces:**
  - `Pack` (`src/voice_os/packs.py`): takes name, capabilities, match, phrases, commands, claim; gives one pack
  - `MODULES` (`src/voice_os/packs.py`): takes -; gives the pack modules in the order their matchers are tried
  - `capabilities` (`src/voice_os/packs.py`): takes -; gives name -> Capability for every pack (PackCapability is the same class, packs.py)
  - `claim` (`src/voice_os/packs.py`): takes phrase, runtime; gives (capability, arguments) when a pack's on-screen state says the phrase is meant for it (e.g. numbers shown by voice_os.hints), or, for voice_os.projectask, when the words are an approved project's name said after "Say which project" or named in a repository question the grammar left alone, else None; asked by Runtime._claimed (runtime.py) before binding, tier or approval
- **Inputs:** Phrases (match/claim); runtime state (claim, bind).
- **Outputs:** Capabilities and matches.
- **Depends on:** Action contracts
- **When it fails:** A pack's bind that raises makes the runtime say 'I could not check that, so I did nothing.' (runtime.py).
- **State it keeps:** packs keep their own notes in Runtime.notes (e.g. fileops PLANS, fileops.py)
- **Tests:** `tests/test_packs.py`
- **Limits to know:** Pack modules may import only leaf modules at import time (packs.py; checked by tests/test_packs.py).

#### Effect and authorisation vocabulary (authz)

A leaf module holding the closed sets every contract uses (effect kinds, categories, reversibility), the owner table of actions that ask outside the runtime, the gate rule verdict_for, the effect-event schema written to state/effects.jsonl and its reader, and the gateway's request/grant types.

- **Files:** `src/voice_os/authz.py`, `src/voice_os/policy.py`
- **Interfaces:**
  - `EffectKind / EFFECT_KINDS` (`src/voice_os/authz.py`): takes -; gives keys, pointer, type, clipboard, spawn, signal, file_write, cloud_send, memory, network, schedule
  - `OWNER_TIERS / owner_tier` (`src/voice_os/authz.py`): takes (owner, action); gives the tier of an actor/forms/writer/field/page/engine/runtime action; a pair not listed is NEVER (4) and refused (e.g. ('actor','forget_tasks'), ('forms','submit_form'), ('actor','run_plan'))
  - `verdict_for` (`src/voice_os/authz.py`): takes tier, read_only, dry_run, stores; gives Verdict (authz.py): tier>=4 BLOCK; dry run PREVIEW; read-only and (tier>0 or memory effect) BLOCK; tier 3 ASK_NAMED ('confirm_echo'); tier 2 ASK ('confirm'); else ALLOW
  - `EFFECT_EVENTS / effect_event / outcomes / unfinished` (`src/voice_os/authz.py`): takes event name and fields / events; gives the twelve events of schema aios.effect-event/2 (authz.py) and a reader of an action's outcome
  - `AuthorisationRequest, Grant, Decision, Refusal` (`src/voice_os/authz.py`): takes -; gives what the gateway is asked and answers
  - `policy.persists / AUDIT_SINKS` (`src/voice_os/policy.py`): takes read_only, dry_run; gives False in read-only and dry-run mode: stores then keep changes in memory only; the audit sinks (audit.jsonl, approvals.jsonl, effects.jsonl and their locks/rotations, effect_guard.jsonl) are written in every mode
- **Inputs:** -
- **Outputs:** -
- **Depends on:** standard library only (authz.py docstring, line 1-5)
- **When it fails:** Pure functions; nothing to fail.
- **State it keeps:** none
- **Tests:** `tests/test_authz.py`, `tests/test_c1_owners.py`, `tests/test_effect_events.py::test_the_events_are_the_twelve_of_the_lifecycle`, `tests/test_readonly_strict.py`
- **Limits to know:** Approval words come from approvals.PHRASES (approvals.py): tier 2 'approve' or 'approve step', tier 3 'approve submit'; tier 4 has none.

#### Authorisation gateway

The one place permission is decided and the only way a capability acts: authorise decides (deny by default), ask/confirm put the question and check the answer, executing holds a grant while the effect runs and records attempted (fsync'd first), completed/failed/cancelled and verified. One gateway per process, made by the actor and shared with the runtime, forms and writer.

- **Files:** `src/voice_os/authgate.py`
- **Interfaces:**
  - `Gateway` (`src/voice_os/authgate.py`): takes broker, registry_tier, effects (EffectLog), redact, consent_policy,...; gives the gateway; its constructor runs the effect log's crash recovery once (authgate.py)
  - `Gateway.authorise` (`src/voice_os/authgate.py`): takes AuthorisationRequest; gives Decision; order in _decide (authgate.py): unknown tier/owner -> BLOCK unknown; code-tier owner pairs checked against OWNER_TIERS and raised to the registry tier; registry-tier requests only from owner 'runtime' and never below the registered tier; seconds must be in ALLOWED_SECONDS {15,30} (authz.py); revoked scope; consent and derived pairs; verdict_for; unhealthy effect log -> BLOCK 'unrecorded'; ALLOW issues an auto grant; ASK/ASK_NAMED returns a decision to ask. Any exception -> BLOCK 'error'. Writes 'requested' then 'authorized' or 'denied'.
  - `Gateway.ask` (`src/voice_os/authgate.py`): takes Decision, arguments (the spec digest), summary, on_drop, project; gives a Decision with a lease grant (a lease covering this tier-2 step in this project) or a broker Request; a decision is asked once only and never after a Stop since it was decided
  - `Gateway.confirm` (`src/voice_os/authgate.py`): takes the waiting request, the spoken phrase, arguments recomputed now, tier now, capability now; gives Grant ('spoken') or Refusal(gone|expired|phrase|changed|revoked|stopped); the tier is raised to the registered tier; Broker.grant checks phrase, deadline, capability, digest and tier
  - `Gateway.executing` (`src/voice_os/authgate.py`): takes grant, effect scope, stopped callback; gives a context manager: spends one use; writes 'attempted' durable; if that write fails the body does not run (Unrecorded); re-checks Stop; holds the grant in a ContextVar for the effect guard; then 'completed' / 'failed' / 'cancelled' with an execution field
  - `Gateway.verified` (`src/voice_os/authgate.py`): takes grant, ok, level; gives 'verified' or 'verification_failed' event, with verification 'proved', 'reported' (level self_reported: an ok that is the capability's own reply) or 'not_proved'
  - `Gateway.stop_now / write_stopped / stop` (`src/voice_os/authgate.py`): takes reason; gives Stop in two parts: in memory first (count up, drop every live grant, clear revocations, Broker.cancel), then the trail and 'denied' records
  - `Gateway.revoke / open_lease / release / withdraw` (`src/voice_os/authgate.py`): takes -; gives scope revocation, task leases, giving back an unused grant or withdrawing an unasked decision
- **Inputs:** AuthorisationRequests from the runtime and from the actor's own questions (voice_os.questions); spoken words; Stop.
- **Outputs:** Decisions, grants, broker questions, events in state/effects.jsonl, unauthorised-effect lines in state/effect_guard.jsonl.
- **Depends on:** Approval broker; Effect and authorisation vocabulary (authz); voice_os.paths
- **When it fails:** authorise never raises (exception -> BLOCK 'error', authgate.py). An effect log that cannot be written makes every tier>=1 request (or tier 0 with declared effects) BLOCK 'unrecorded' until a synced write succeeds (authgate.py; module docstring 'Persistence failure'). executing raises Unauthorised, Stopped or Unrecorded (authgate.py); a Refused raised inside the body is marked part_way and recorded failed/interrupted (authgate.py).
- **State it keeps:** in memory: live grants, asked decisions, leases, revocations, Stop count; on disk: the effect log (see Stores)
- **Tests:** `tests/test_authgate.py::test_each_unknown_or_unlisted_request_is_blocked_with_no_grant_and_no_question`, `tests/test_authgate.py::test_a_registry_tier_is_the_runtime_s_alone_and_never_below_the_registry`, `tests/test_effect_guard.py`, `tests/test_effect_enforce.py`, `tests/test_gateway_concurrency.py`, `tests/test_actor_gateway.py`, and 1 more
- **Limits to know:** The effect guard does nothing until config/agent.txt has a line 'effect_guard observe|enforce': authgate.LIMIT is 'off' as shipped (authgate.py), set at start by authgate.limit(report.guard_setting) (panel.py, __main__.py); a missing line reads 'off' (report.py), and the checked-in config/agent.txt has no such line. The tests raise it to 'enforce' (tests/conftest.py). So in the shipped configuration grants are still required by Gateway.executing around every capability run, but primitives reached outside a grant are not refused.

#### Approval broker

Knows the one request that waits for approval and spends each approval once, on exactly what was asked; keeps the approvals trail and the task-scoped lease.

- **Files:** `src/voice_os/approvals.py`
- **Interfaces:**
  - `Broker.ask` (`src/voice_os/approvals.py`): takes owner, capability, arguments, tier (2 or 3 only), summary, seconds; gives Request; any earlier waiting request is superseded
  - `Broker.heard` (`src/voice_os/approvals.py`): takes request; gives restarts the request's deadline once, when the reply that asked has been spoken in full
  - `Broker.grant` (`src/voice_os/approvals.py`): takes request, phrase, capability, arguments, tier; gives '' when granted (spent at once); else gone, expired, phrase (still waiting), changed
  - `Broker.reject / cancel` (`src/voice_os/approvals.py`): takes -; gives ends the request; cancel drops it and the lease (Stop)
  - `Broker.open_lease / use_lease` (`src/voice_os/approvals.py`): takes -; gives a lease covers only LEASABLE tier-2 capabilities run_tests, apply_change, undo_change (approvals.py), one project, a number of uses, a deadline
- **Inputs:** Requests from the gateway.
- **Outputs:** Grant/refusal answers; approvals trail lines.
- **Depends on:** voice_os.paths
- **When it fails:** Asking for a tier other than 2 or 3 raises ValueError (approvals.py). Trail writes wait at most TRAIL_LOCK_WAIT 0.2 s (approvals.py) and keep unwritten lines for the next write.
- **State it keeps:** state/approvals.jsonl (ids, capabilities, tiers, digests; never the arguments), moved to approvals.old.jsonl past TRAIL_LIMIT 256,000 bytes (approvals.py)
- **Tests:** `tests/test_approvals.py::test_only_tiers_two_and_three_can_be_asked_for`, `tests/test_approvals.py::test_the_tier_decides_the_words`, `tests/test_task_approvals.py`, `tests/test_confirm_forgets.py`
- **Limits to know:** The runtime asks with 15 s (runtime.py, _APPROVAL_SECONDS); the deadline counts from when the asking reply finished playing (Broker.heard).

#### Runtime

Plans one command (or takes a stored ActionSpec), lets a pack claim it, binds its target, asks the gateway, asks for approval when needed, runs the capability once (or retries an idempotent tier 0/1 step) in a worker thread under its time limit and grant, verifies it with the capability's own check, and writes one audit record per outcome.

- **Files:** `src/voice_os/runtime.py`, `src/voice_os/task.py`
- **Interfaces:**
  - `Runtime.command` (`src/voice_os/runtime.py`): takes text; gives spoken reply; runs a held stored spec when its words match (run_spec), else plans (planner -> plan, runtime.py), lets a pack claim, binds and executes
  - `Runtime.run_spec` (`src/voice_os/runtime.py`): takes ActionSpec, words; gives spoken reply; refuses a spec the registry no longer matches (STALE_SPEC, BLOCKED) or whose bound target/preview a new claim would change
  - `Runtime.spec_for` (`src/voice_os/runtime.py`): takes phrase; gives the ActionSpec a phrase plans to, a refusal, or None (used by the orchestrator to plan every step first)
  - `Runtime._bind` (`src/voice_os/runtime.py`): takes Task; gives '' when every step's described names are made exact (newest download, the window to close, a pack's bind), else what to say
  - `Runtime._begin_step` (`src/voice_os/runtime.py`): takes task, index, step; gives reply; computes tier, validates, checks a scheduled step still means the same, asks the gateway, prepares (target, snapshot, preview, spec), asks or runs
  - `Runtime.approve / reject` (`src/voice_os/runtime.py`): takes spoken text; gives runs the waiting step under the spoken grant after recomputing its tier and spec digest, then the task's later steps; or ends it as rejected
  - `Runtime._once` (`src/voice_os/runtime.py`): takes capability, step, late callback, grant; gives (said, verified, evidence); worker thread joined for capability.timeout_s; checks contract, bound target and desktop drift before acting; capability.run inside gateway.executing and cancel.tracking; then capability.verify and gateway.verified
  - `Runtime._log` (`src/voice_os/runtime.py`): takes task, step, approval, outcome, verified, evidence, late, proof; gives one audit record with task/step ids, capability, arguments, target identity, tier, approval, outcome, verified, evidence, dry_run, read_only, proof 'reported' when a verified step's capability is self_reported, and the contract keys; a private capability's words are replaced by a length
- **Inputs:** Phrases or stored specs from the actor and the orchestrator; spoken approve/reject.
- **Outputs:** Spoken replies; audit records; Runtime.notes changes; context-store write-through after every step (_run, runtime.py).
- **Depends on:** Capability registry; Authorisation gateway; Cancellation; Target binding and desktop snapshot; Audit log; Context store; voice_os.parse / controls (fixed grammar, pipeline part)
- **When it fails:** Unknown capability or tier None -> blocked 'unknown capability' (runtime.py); validation failure or tier 4 -> blocked (runtime.py); gateway BLOCK -> _refused with read-only words, UNRECORDED, or 'I cannot do that.' (runtime.py); target unavailable -> blocked (runtime.py); worker past its limit -> 'That timed out.' evidence 'timeout' (UNKNOWN), the capability refused again until the worker ends (tier>=2: forever until it ends; else OVERDUE_FACTOR 10 x its limit, runtime.py); a worker that raised -> 'That did not finish.' evidence 'error'; Stop before the step's run began -> Cancelled -> _stopped logs 'cancelled' with no step (CANCELLED) and says 'Stopped.'; Stop after its run began (inside gateway.executing) -> StoppedDuring -> _stopped logs that step with evidence 'stopped while it ran' (UNKNOWN) and says 'Stopped. It may have taken effect.' unless the step said what it left done (runtime.py); a worker ending after its limit writes a 'late' record ('finished after its time limit; not verified', 'outcome unknown after its time limit' or 'ended after its time limit', each UNKNOWN) and notifies (runtime.py).
- **State it keeps:** in memory: pending task and its ticket/decision, held spec, notes (StepNotes refuses writes from a timed-out or stopped worker, runtime.py), overdue table, last snapshot
- **Tests:** `tests/test_m2.py`, `tests/test_step_tokens.py`, `tests/test_prepared_specs.py`, `tests/test_target_binding.py`, `tests/test_bound_targets.py`, `tests/test_reliability.py`, and 1 more
- **Limits to know:** Retries: only an idempotent step of tier 0 or 1, at most min(step, capability) retry_limit + 1 tries (_tries, runtime.py), and only when the reply ends 'did not take focus.' or 'did not open.' (_RETRYABLE runtime.py, _can_retry runtime.py). Real players, volume, screen, system and models are passed in by the window and CLI only (runtime.py).

#### Orchestrator

Runs a task of several steps (one sentence with several commands, or a checked model plan): plans every step into an ActionSpec before any runs, stores the task, runs each step from its stored spec through the runtime, reads each step's outcome from its audit records, checkpoints it, and stops at the first step that fails, cannot be confirmed, waits for approval, starts dictation, is stopped or paused.

- **Files:** `src/voice_os/orchestrator.py`, `src/voice_os/recovery.py`
- **Interfaces:**
  - `Hooks` (`src/voice_os/orchestrator.py`): takes run, cancelled, waiting, drafting, check, spec, stale, hand, budget, held, paused, observed,...; gives what the orchestrator needs from the actor (plain functions in tests)
  - `Orchestrator.start` (`src/voice_os/orchestrator.py`): takes goal, steps, tiers, source, task_id, specs, needs, budget, most; gives spoken summary; check_limits (MAX_STEPS 10, MAX_REPEATS 3, orchestrator.py), validate (orchestrator.py), plan_problem (orchestrator.py), store.create, move to planned, run
  - `Orchestrator.resumable` (`src/voice_os/orchestrator.py`): takes stored task, first step; gives '' or why it may not go on; stored specs checked against the registry again
  - `Orchestrator._run / _attempt` (`src/voice_os/orchestrator.py`): takes task, start; gives the run loop; _attempt marks task running and the step running, hands the stored spec to the runtime, runs, marks verifying, reads result_from_records, checkpoints
  - `after_approval / after_question / after_rejection / hold_waiting / stop_waiting` (`src/voice_os/orchestrator.py`): takes -; gives continue or end a task whose step waited
  - `recovery.classify / decide / wait` (`src/voice_os/recovery.py`): takes ActionResult / class, spec, tries / seconds; gives failure class (browser down, page failed, network down, timed out, may have happened, not run, stopped, check failed); a wait before one more try only for a FAILED idempotent tier 0/1 step whose class passes by itself; at most MAX_RECOVERIES 3 per task (recovery.py)
- **Inputs:** A list of step phrases (and specs) from the actor (Actor._run_steps, ptt.py) or the autopilot.
- **Outputs:** Spoken summary; task-store writes before and after every step.
- **Depends on:** Runtime (through Hooks.run = Actor._run_one, ptt.py); Task store; Action contracts
- **When it fails:** A step that cannot be planned refuses the whole task before anything runs (orchestrator.py). Over MAX_SECONDS 300 s -> failed (orchestrator.py). UNKNOWN -> task failed, step left 'running', never repeated (orchestrator.py). A Stop while a step ran (evidence 'stopped while it ran') -> task cancelled, step left 'running', 'Stopped during step N of M. It may have taken effect.' (after an approve: the step named and the steps not run), never offered for resume (orchestrator.py). No records -> failed 'I could not check it' (orchestrator.py).
- **State it keeps:** the stored task in the task store; in memory: waiting task/index/request, recoveries used per task
- **Tests:** `tests/test_orchestrator.py::test_a_task_runs_in_order_and_every_step_is_recorded_verified`, `tests/test_orchestrator.py::test_stop_at_step_two_of_five_runs_no_later_step`, `tests/test_orchestrator.py::test_a_failed_check_stops_the_task_and_says_what_did_not_run`, `tests/test_longtask.py`, `tests/test_supervise.py`, `tests/test_resume.py`
- **Limits to know:** A plan's autopilot rounds are not retried here (orchestrator.py). Long tasks (voice_os.longtask) use their own budget instead of MAX_STEPS/MAX_SECONDS (Hooks.budget). longtask.py, supervise.py and autopilot.py were not read in detail.

#### Lifecycle state vocabulary

One State enum onto which the five existing vocabularies (Task.status, stored task status, stored step state, Outcome, autopilot session state) are mapped, with the allowed transition tables at command, task and step level.

- **Files:** `src/voice_os/lifecycle_states.py`
- **Interfaces:**
  - `State` (`src/voice_os/lifecycle_states.py`): takes -; gives created, ready, waiting_approval, running, verifying, recovering, paused, interrupted, completed, failed, blocked, cancelled, unconfirmed, previewed, skipped
  - `RUNTIME_TASK, STORED_TASK, STORED_STEP, OUTCOME, AUTOPILOT` (`src/voice_os/lifecycle_states.py`): takes -; gives the mapping tables
  - `COMMAND_TRANSITIONS, TASK_TRANSITIONS, STEP_TRANSITIONS` (`src/voice_os/lifecycle_states.py`): takes -; gives allowed moves
- **Inputs:** -
- **Outputs:** -
- **Depends on:** nothing from voice_os (ADR-0005)
- **When it fails:** -
- **State it keeps:** none
- **Tests:** `tests/test_lifecycle_states.py`, `tests/test_taskstore_transitions.py::test_every_allowed_task_move_is_written`
- **Limits to know:** The task store enforces the task and step tables on every write; the command table and the autopilot's states are checked only by the test recorder (lifecycle_states.py docstring).

#### Cancellation (Stop)

A token per utterance with a child per step; cancelling it signals the helper process groups Voice OS started for the task (SIGTERM, then SIGKILL after 0.3 s), never programs opened for the person. At Quit the window waits for the helpers it signalled, a bounded time, and kills what is left (cancel.end_signalled).

- **Files:** `src/voice_os/cancel.py`, `src/voice_os/ptt.py (Actor.halt, Actor.quit)`
- **Interfaces:**
  - `CancelToken` (`src/voice_os/cancel.py`): takes parent; gives cancel (cancel.py), child (cancel.py), check raising Cancelled (cancel.py), track/untrack of helper processes (cancel.py/139)
  - `Cancelled / Ended` (`src/voice_os/cancel.py`): takes message / result, started, returned, proved; gives the exception a step raises; Ended says what Stop met so the gateway records not_started / cancelled / returned
  - `tracking` (`src/voice_os/cancel.py`): takes token; gives context in which desktop helpers are tracked by the step's token
  - `Actor.halt` (`src/voice_os/ptt.py`): takes -; gives spoken stop and the Stop button: cancel the token, gateway.stop_now, stop agent pipelines and jobs, release modifier keys, abandon drafts and forms, drop the pending step and the autopilot plan, orchestrator.stop_waiting, then gateway.write_stopped
  - `Actor.quit` (`src/voice_os/ptt.py`): takes -; gives on Quit or a window destroyed by SIGTERM/SIGHUP/SIGINT: coding-agent jobs ended and waited for (agentpipes.stop_all quitting=True)
- **Inputs:** 'stop' phrases (ptt.py); Panel.stop_now, which the Stop button, Escape, the orb's Stop box, a stop word heard while a hands-free command runs and `voice-os stop` (state/stop.request, taken by the 0.7 s follow timer) all call (panel.py).
- **Outputs:** Signals to tracked helper groups; Cancelled in the running step, StoppedDuring once its run had begun; every running coding-agent job's process group gets SIGTERM before its record is saved, and one job's failure (a full disk) does not keep Stop from the next (agentjobs.Board.stop_all, Board._cancel).
- **Depends on:** Authorisation gateway (stop_now/write_stopped)
- **When it fails:** Cancelling twice is a no-op (cancel.py).
- **State it keeps:** none persistent
- **Tests:** `tests/test_cancel_safety.py::test_stop_after_an_app_opened_leaves_it_running`, `tests/test_cancel_safety.py::test_a_firefox_started_for_a_page_survives_stop`, `tests/test_step_tokens.py`, `tests/test_helper_tracking.py`, `tests/test_undo_cancel_gateway.py`
- **Limits to know:** A step past its time limit cancels only its own child token (runtime.py), so the spoken reply and the rest of the utterance go on. GRACE_SECONDS 0.3 (cancel.py) keeps Stop's last side effect under 500 ms. That SIGKILL comes from a daemon timer, which dies with the process, so Quit (and SIGTERM, SIGHUP, SIGINT, which destroy the window) calls cancel.end_signalled: a helper signalled less than 0.3 s ago is waited for until its grace time is over, one still running then gets SIGKILL and up to 0.3 s more, at most QUIT_BOUND 0.6 s in all; a helper that ended on SIGTERM costs no wait. Only a helper's first process is waited for: a process in its group that ignores SIGTERM after that first process ended can survive Quit.

#### Target binding and desktop snapshot

Before approval, a step's target (window, tab, file, project, job, app, folder) is bound by identity; just before it runs, the target is compared again and, for tier 2/3 steps not acting on a window or tab, the desktop snapshot is compared for drift. Either difference refuses the step.

- **Files:** `src/voice_os/targets.py`, `src/voice_os/snapshot.py`
- **Interfaces:**
  - `targets.locate` (`src/voice_os/targets.py`): takes capability name, target kind, arguments, ctx; gives TargetRef by identity (paths by device/inode/size/mtime, targets.py) or why not
  - `targets.changed` (`src/voice_os/targets.py`): takes bound target, name, arguments, ctx; gives '' or the refusal said
  - `snapshot.take / drift` (`src/voice_os/snapshot.py`): takes desktop / two snapshots; gives ContextSnapshot / '' or a difference; STALE_LINE 'What I saw is out of date; say it again.' (snapshot.py)
- **Inputs:** Step arguments; the desktop.
- **Outputs:** TargetRef stored on the step and in the ActionSpec digest.
- **Depends on:** Desktop adapters
- **When it fails:** Refusals are logged with evidence 'target unavailable', 'target changed' or STALE ('context stale'), all BLOCKED (contracts.py).
- **State it keeps:** none persistent
- **Tests:** `tests/test_target_binding.py`, `tests/test_bound_targets.py`, `tests/test_target_faults.py`, `tests/test_observed.py`
- **Limits to know:** A snapshot is observation only, never part of an approval or a grant (snapshot.py).

#### Desktop adapters

The X11 effect primitives (xdotool, xclip and friends) and the capabilities built on them: windows (maximize/minimize/restore/close), apps (open or focus an allowlisted app), keys and pointer (keyactions pack), clicks by visible words or accessible names.

- **Files:** `src/voice_os/desktop.py`, `src/voice_os/windows.py`, `src/voice_os/apps.py`, `src/voice_os/keyactions.py`, `src/voice_os/clicks.py`, `src/voice_os/a11y.py`, `src/voice_os/screen.py`, `src/voice_os/visualcheck.py`
- **Interfaces:**
  - `Desktop` (`src/voice_os/desktop.py`): takes -; gives key (desktop.py), click, activate, type_text, paste, clipboard (:346/), window queries; each effect primitive calls authgate.require first; helpers time-limited (HELPER_SECONDS 5.0, desktop.py) and tracked by the step's token
  - `apps.resolve_app / focus_or_launch` (`src/voice_os/apps.py`): takes spoken app name; gives an allowlisted App or None; focuses an existing window or launches it (apps._default_spawn, apps.py)
  - `windows.run_window_control / bind_close_window / run_close_window` (`src/voice_os/windows.py`): takes action, window; gives acts on 'this' window or an allowlisted app's front window, never Voice OS's own; close is tier 2 and bound to the window's X id, class and title (BOUND, windows.py)
  - `clicks.run_click / verify_click` (`src/voice_os/clicks.py`): takes label, index, context, control; gives a click found by accessible controls (the Bridge for Firefox pages, else AT-SPI) or by Tesseract OCR words, counted only when something visible changed (visualcheck.wait_for_change)
  - `screen.Screen (OCR)` (`src/voice_os/screen.py`): takes window id; gives words read with tesseract from a screenshot (screen.py)
- **Inputs:** Capability arguments from the runtime.
- **Outputs:** Key presses, clicks, window-manager requests, launched programs.
- **Depends on:** xdotool; xclip; tesseract; ImageMagick import (listed by voice-os check, __main__.py); AT-SPI (pyatspi); Authorisation gateway (require)
- **When it fails:** A helper that fails raises HelperFailed/DesktopError (desktop.py), caught by the runtime as 'error' (UNKNOWN). An unconfirmed click records 'nothing changed after click' or 'window gone after click' (UNKNOWN, never repeated; clicks.py, verify at).
- **State it keeps:** none
- **Tests:** `tests/test_windows.py::test_it_means_the_window_under_voice_os_and_never_voice_os`, `tests/test_clicks.py::test_risky_labels_are_tier_three`, `tests/test_keyactions.py`, `tests/test_click_context.py`, `tests/test_visualcheck.py`
- **Limits to know:** X11 only; `voice-os check` warns on Wayland (__main__.py). Click labels that send, buy, delete, install, publish, download, commit or push are tier 3 (clicks.py). keyactions.py (1944 lines) was read only in its docstring.

#### Browser Bridge and its OCR fallback

An opt-in loopback HTTP server that a paired Firefox add-on long-polls; on request the add-on reports the active tab's controls (role, name, box) or its readable text. It only reads; clicks stay with voice_os.clicks. Without it (or when its report does not match the window), the accessibility tree and Tesseract OCR are used.

- **Files:** `src/voice_os/bridge.py`, `browser-extension/voice-os-bridge/manifest.json`, `browser-extension/voice-os-bridge/background.js`, `browser-extension/voice-os-bridge/content.js`, `src/voice_os/browse.py`, `src/voice_os/sites.py`
- **Interfaces:**
  - `bridge.start / wanted` (`src/voice_os/bridge.py`): takes token file, port; gives a running BrowserBridge on 127.0.0.1 (PORT bridge.py) or why not; started by the window only when state/settings.json has browser_bridge true (panel.py; `voice-os bridge on`)
  - `HTTP endpoints` (`src/voice_os/bridge.py`): takes POST /v1/challenge (nonce, no token), GET /v1/poll, POST /v1/result; gives challenge: HMAC proof of the token over the add-on's nonce (bridge.py, proof bridge.py); poll: waits up to POLL_SECONDS 20 for a request id and kind (snapshot|text); result: accepts a parsed snapshot only for an open request (409 otherwise)
  - `BrowserBridge._local / _allowed` (`src/voice_os/bridge.py`): takes request headers; gives Host must be 127.0.0.1:PORT or localhost:PORT; Origin absent or moz-extension://; Bearer token compared with hmac.compare_digest
  - `BridgedScreen` (`src/voice_os/bridge.py`): takes screen, bridge, desktop; gives accessible_controls from the add-on when the report matches this Firefox window (title, geometry, tab's Firefox window; private windows never read, bridge.py), else the AT-SPI tree
  - `browse.run_read_page` (`src/voice_os/browse.py`): takes -; gives the page text from the Bridge, or OCR of the screen when the add-on gave none or little (browse.py)
  - `sites.open_https` (`src/voice_os/sites.py`): takes url from the site table, never from speech; gives focus a Firefox window already showing it or open it (https and an allowlisted host only, sites.py)
- **Inputs:** Add-on reports (untrusted page data); window titles and geometry.
- **Outputs:** Controls and page text to clicks, perception and read_page.
- **Depends on:** Firefox with the add-on installed by the person; state/browser-bridge.token (mode 600, bridge.py, ensure_token); Desktop adapters
- **When it fails:** A port in use -> the window prints why and uses the plain Screen (panel.py). Bodies over MAX_BODY 512,000 -> 413; bad JSON -> 400; no token/wrong host/web origin -> 403 (bridge.py). A report about another tab/window sets last_problem and falls back.
- **State it keeps:** state/browser-bridge.token
- **Tests:** `tests/test_bridge.py::test_a_paired_add_on_answers_with_the_pages_controls`, `tests/test_bridge.py::test_requests_without_the_token_from_a_web_page_or_for_another_host_are_refused`, `tests/test_bridge_protocol.py`, `tests/test_bridge_results.py`, `tests/test_addon_js.py`
- **Limits to know:** Off by default. The add-on manifest requests tabs, storage and http://127.0.0.1/* and is not allowed in private windows (manifest.json). The Bridge never clicks or types; it is a perception source.

#### File operations and undo

Spoken file reorganisation (organize, move into a named folder, rename consistently) as a planned, previewed, tier-2 batch carried out by a write-ahead journal with renameat2(RENAME_NOREPLACE), verified per change and put back by 'put everything back'. Separately: read-only file search/read in approved project roots, tier-1 creation of new folders and text files, and code changes (propose/apply/undo).

- **Files:** `src/voice_os/fileops.py`, `src/voice_os/fileplan.py`, `src/voice_os/filejournal.py`, `src/voice_os/files.py`, `src/voice_os/makefiles.py`, `src/voice_os/patches.py`
- **Interfaces:**
  - `fileops PACK (organize_files, move_files, rename_files: tier 2, rollback undo_files; undo_files tier 2; file_changes tier 0)` (`src/voice_os/fileops.py`): takes spoken phrases; gives capabilities whose bind makes the plan before approval and saves it as state/fileops/plan-<id>.txt; arguments hold the plan id and digest (fileops.py docstring)
  - `fileops._approved_plan / run_plan` (`src/voice_os/fileops.py`): takes step arguments; gives runs only the approved plan, once, with a matching digest, younger than PLAN_SECONDS 120 (fileops.py), under the cross-process lock state/fileops/lock
  - `fileops.bind_undo` (`src/voice_os/fileops.py`): takes -; gives a plan that puts back the newest undoable batch, naming which change it undoes
  - `filejournal.execute / recover / locked / move_noreplace` (`src/voice_os/filejournal.py`): takes plan, folder, cancel token; gives per-operation 'intent' then 'done' after verification; stops at the first surprise or Stop; recover resolves an 'intent' with no outcome by where the file is; nothing is ever deleted or overwritten
  - `files.load_library / _allow_root` (`src/voice_os/files.py`): takes config/approved-roots.txt; gives approved roots: no '..', no '~', must resolve to a directory, never /, /home, /tmp, /etc, /usr, /var, /proc, /sys, /dev, /root or the home folder itself; a line '<project>: <name>, <name>' gives a listed root up to 8 other spoken names (ApprovedRoot.spoken_names), matched whole by FileLibrary.spoken
  - `makefiles (create_folder, create_file, save_summary)` (`src/voice_os/makefiles.py`): takes name, where, text; gives tier 1: a folder only where none exists; a file only with O_CREAT|O_EXCL|O_NOFOLLOW mode 600; verified by what is on disk
  - `apply_change / undo_change` (`src/voice_os/registry.py`): takes -; gives tier 2, reversible 'partial'; apply only if the file is exactly as proposed, undo only if it is exactly as the change left it (patches.py docstring); history in state/patches/history.jsonl
- **Inputs:** Spoken file goals; the home folder; approved roots.
- **Outputs:** Moved/renamed files, new folders; journals in state/fileops/.
- **Depends on:** Runtime (bind, approval); Authorisation gateway (file_write primitives filejournal.move_noreplace, _make_folder, _remove_folder, makefiles._write_new, patchfiles.*: authgate.py)
- **When it fails:** Another batch running -> 'Another file change is running, so I changed nothing.' (fileops.py). Stop part way raises Cancelled with how far it got and how to put it back (fileops.py). A changed source identity stops the batch there.
- **State it keeps:** state/fileops/ (journals, plans, lock); state/patches/
- **Tests:** `tests/test_fileops.py::test_changes_are_tier_two_and_the_phrases_are_in_the_grammar`, `tests/test_ws_files.py`, `tests/test_makefiles.py`, `tests/test_patches.py`, `tests/test_patch_safety.py`, `tests/test_organize.py`
- **Limits to know:** Scope of file plans: visible files inside the home folder only, looked up one level at a time with O_NOFOLLOW; hidden, secret-looking, Voice OS's own and project (.git) files are protected (fileplan.py).

#### Stores

What Voice OS keeps on disk under state/ (mode 600 files in 700 folders, voice_os.paths) and who writes each.

- **Files:** `src/voice_os/audit.py`, `src/voice_os/taskstore.py`, `src/voice_os/contextstore.py`, `src/voice_os/authgate.py (EffectLog)`, `src/voice_os/approvals.py`, `src/voice_os/session.py`, `src/voice_os/paths.py`, `src/voice_os/policy.py`
- **Interfaces:**
  - `AuditLog.append` (`src/voice_os/audit.py`): takes record; gives state/audit.jsonl (paths.py): one JSON line per step outcome, redacted (audit.redact, audit.py) before it is kept; append only, no rotation; KEEP 2000 in memory (audit.py); at start only the newest whole record is read back, from the end of the file in 64 KiB pieces and at most 1 MiB, and a torn or unreadable last line is skipped for the whole line before it (AuditLog._load_last)
  - `EffectLog` (`src/voice_os/authgate.py`): takes path, redact; gives state/effects.jsonl: every gateway decision and effect, names/ids/closed sets only; 'attempted' fsync'd; rotated to effects.jsonl.1 past 2,000,000 bytes (authgate.py); inter-process flock on effects.jsonl.lock
  - `TaskStore` (`src/voice_os/taskstore.py`): takes path, persist; gives state/tasks.sqlite3 (schema 4, taskstore.py): goal, steps, ActionSpecs, status, step states, checkpoints, budgets, confirmations; every write checked against the lifecycle tables; no spoken replies, page text or dictated words
  - `ContextStore` (`src/voice_os/contextstore.py`): takes path, task, persist; gives state/context.sqlite3: an allowlist of notes (folder/file in use, last search, page and file opened, summaries, what was made) cleaned by a sanitizer, expiring after 7 days (contextstore.py)
  - `Broker trail` (`src/voice_os/approvals.py`): takes -; gives state/approvals.jsonl
  - `Session` (`src/voice_os/session.py`): takes -; gives state/session.json (paths.py): the writing session's fields, sheets and an install in progress, written atomically by write_private (paths.py)

- `commands.write_log / prune_logs` (`src/voice_os/commands.py`): takes a run's command line, folder and output; gives one log per run_command (state/commands/) and per run_tests (state/test-runs/), mode 600, written through the scrubber or not at all ('not kept: its output could not be checked for secrets'); each folder keeps its newest 200 logs and never removes one changed in the last 16 minutes; a read-only session keeps no command log
- **Inputs:** Runtime, gateway, orchestrator, actor.
- **Outputs:** Files under state/.
- **Depends on:** sqlite3; voice_os.paths
- **When it fails:** A task file SQLite cannot read is set aside as tasks.sqlite3.corrupt-<UTC time> and an empty one started; actor.notice says so (taskstore.py). A refused lifecycle move writes nothing and raises TransitionRefused (taskstore.py). ContextStore.after never raises (contextstore.py). An effect-log write failure fails closed (see gateway).
- **State it keeps:** Window (panel.py): audit.jsonl, approvals.jsonl, effects.jsonl, tasks.sqlite3, context.sqlite3, schedules.json, form-drafts.jsonl, profile.json, autopilot.json. `voice-os run` (__main__.build_actor, __main__.py): audit.jsonl (source 'command line'), effects.jsonl when on the real desktop, form-drafts.jsonl, profile.json; no tasks, approvals or context path, so those live in memory for the process.
- **Tests:** `tests/test_audit_log.py::test_secret_values_never_reach_the_log_whatever_their_key`, `tests/test_taskstore_transitions.py`, `tests/test_contextstore.py::test_text_with_a_secret_shape_is_refused_and_plain_text_kept`, `tests/test_effect_events.py`, `tests/test_ws_persistence.py`, `tests/test_private_state.py`
- **Limits to know:** Read-only and dry-run sessions keep task, context, autopilot, schedule and agent-job changes in memory only (policy.py docstring; ptt.py), but still write the audit sinks (policy.AUDIT_SINKS). Settings files (state/settings.json, config/agent.txt) belong to the pipeline part.

#### Health check

`voice-os check` reports whether the models, desktop tools, microphones, speakers, desktop session, host tier and optional settings are present; it reads only.

- **Files:** `src/voice_os/__main__.py`
- **Interfaces:**
  - `_check` (`src/voice_os/__main__.py`): takes -; gives printed lines and exit code: command and speech models, arecord, xdotool, tesseract, xclip, espeak, firefox, import, voice, microphones, speakers (not failing), Wayland warning, host tier, pyatspi
  - `_check_optional` (`src/voice_os/__main__.py`): takes -; gives approved projects, model chain, cloud_files, sharing problems, effect guard mode, Claude key, hands-free, start at login (never changes the exit code)
- **Inputs:** The installed tools and config files.
- **Outputs:** Text on stdout; exit 0 only when everything required is present.
- **Depends on:** shutil.which; voice_os.listen / speech device listing (pipeline part)
- **When it fails:** Missing items set ok False and print MISSING.
- **State it keeps:** none
- **Tests:** `tests/test_cli_check.py::test_every_line_is_printed_and_exit_is_0_when_all_is_present`, `tests/test_cli_check.py::test_the_guard_s_mode_is_printed`
- **Limits to know:** scripts/test_all.sh step 'health' runs it (test_all.sh).

#### Test architecture

A pytest suite of about 215 test files on fakes (no real desktop, no network, no state/ writes), guarded by session-wide fixtures, plus scripts/test_all.sh (the full matrix on a clean git archive) and the commit gate voice_os.devgate.

- **Files:** `tests/conftest.py`, `tests/gateways.py`, `tests/gateway_sentinel.py`, `tests/guard_recorder.py`, `tests/faults.py`, `tests/test_voice_os.py (FakeDesktop :33)`, `scripts/test_all.sh`, `scripts/gate.py`, `src/voice_os/devgate.py`
- **Interfaces:**
  - `pytest_configure` (`tests/conftest.py`): takes -; gives one temp folder per run for tempfile and TMPDIR; report.guard_setting forced to 'enforce' and authgate.limit('enforce'); the network guard started; optional guard recorder
  - `_gateway_sentinel (RFC-01 T6)` (`tests/conftest.py`): takes the suites in T6_SUITES (conftest.py); gives every Capability.run wrapped; a run without a live grant for that capability at a tier at least tier_for fails the test (conftest.py); names seen recorded for the capability-coverage ratchet (conftest.py, tests/test_capability_coverage.py NEVER_RUN)
  - `NetworkGuard` (`tests/conftest.py`): takes -; gives a PEP 578 audit hook refusing connections, datagrams and name lookups to anything but this computer; the test that tried fails
  - `_state_is_left_alone` (`tests/conftest.py`): takes -; gives each module fails if it changed entries of the repository's state/ folder
  - `memory_gateway / memory_log` (`tests/gateways.py`): takes -; gives the tests' composition root: a gateway with a broker and EffectLog.memory, the product consent policy
  - `Faults` (`tests/faults.py`): takes -; gives fault injection: target changes on grant, launched processes exiting, hanging steps, read-only folders, a Bridge add-on that stops answering (AddOnStandIn)
  - `scripts/test_all.sh` (`scripts/test_all.sh`): takes --quick, --in-place, --ref, --only, --skip, --live; gives steps env health ruff mypy catalog gate suite categories e2e benchmark phrases voice_auto voice_eval soak perf instance on a git archive of the ref; results in state/test-all/<stamp>/summary.md and results.tsv; heavy steps take state/pytest.lock
  - `devgate CHECKS` (`src/voice_os/devgate.py`): takes --base, --checks, --fix, --targeted, --require-certified; gives base, mypy, ruff, catalog, contracts (pytest of tests/test_c1_contracts.py, test_c1_owners.py, test_c0_ratchets.py, devgate.py), size, append_only, categories, secrets, commits (trailer), mic, revert, logs; targeted only when asked; run by scripts/gate.py
- **Inputs:** -
- **Outputs:** pass/fail.
- **Depends on:** pytest; ruff; mypy --strict; .venv of the main checkout (test_all.sh)
- **When it fails:** -
- **State it keeps:** state/pytest.lock shared by heavy runs
- **Tests:** `tests/test_suite_guards.py`, `tests/test_session_temp.py`, `tests/test_gate.py`, `tests/test_e2e_scenarios.py (21 test functions)`, `tests/test_benchmark.py`
- **Limits to know:** test_all.sh says it never speaks, records, clicks, types, uses the network, or changes state/settings.json (test_all.sh). Whether a git hook calls the gate was not established.

### Security and approval boundaries

#### Diagram 4: a step that needs the person's approve (tier 2), and one that needs "approve submit" (tier 3)

```mermaid
sequenceDiagram
    participant N1 as Runtime
    participant N2 as Authorisation gateway
    participant N3 as Approval broker
    participant N4 as Actor
    participant N5 as Person
    participant N6 as worker
    participant N7 as Audit log
    N1->>N2: authorise returns Verdict.ASK (tier 2)
    N1->>N2: after preparation, gateway.ask with arguments ('spec_digest': prepared.digest) and the project...
    N2->>N3: Broker.ask with tier 2, 15 s, the earlier waiting request is superseded
    N1->>N4: task.status awaiting_confirmation, reply '(preview) Say approve to (goal).', audit record...
    N5->>N4: says 'approve' (or 'approve step'), the actor routes it to Runtime.approve while runtime.pending
    N1->>N2: tier recomputed now, preview and spec rebuilt, gateway.confirm with the new digest, broker...
    N1->>N6: granted: _run with approval 'spoken' and the grant, later steps of the same command follow
    N1->>N7: expired -) 'That approval expired.' (evidence '15s'), wrong words -) 'Say approve or reject.'...
```

```mermaid
sequenceDiagram
    participant N1 as Runtime
    participant N2 as Authorisation gateway
    participant N3 as Actor
    participant N4 as Person
    participant N5 as worker
    N1->>N2: authorise returns Verdict.ASK_NAMED for tier 3
    N1->>N3: pending_mode 'echo', pending_echo 'approve submit', reply 'Say approve submit to (goal).'
    N4->>N3: a plain 'approve' grants nothing: Broker.grant returns PHRASE and the runtime answers 'Say...
    N4->>N1: 'approve submit' -) Runtime.approve -) gateway.confirm (tier 3 phrase set ('approve submit'))
    N1->>N5: runs once: a tier-3 step is never idempotent and never retried
```

The boundaries the readers found, with the file that enforces each:

| Boundary | Rule | Enforced in |
|---|---|---|
| what may run at all | Only a name in the capability table runs; an unknown name or a tier None is blocked 'unknown capability'. | `src/voice_os/runtime.py` |
| tier source | A runtime step's tier comes from registry.tier_for on its arguments, never from a model, page or task file; the gateway refuses a registry-tier request from any owner but the runtime and raises it to the registered tier. | `src/voice_os/registry.py`, `src/voice_os/authgate.py` |
| what needs approve | Tier 2 needs 'approve' (or 'approve step'), tier 3 'approve submit', tier 4 is never allowed; tier 0 and 1 run without a question. | `src/voice_os/authz.py`, `src/voice_os/approvals.py` |
| an approval covers one exact action | A grant is bound to the capability, the digest of the prepared ActionSpec (target identity and preview digest included) and the tier, recomputed when the person answers; any difference refuses it ('changed'). | `src/voice_os/runtime.py`, `src/voice_os/approvals.py` |
| approval time | A runtime question waits 15 s, counted again once from when its reply finished playing; a gateway request's seconds must be 15 or 30. | `src/voice_os/runtime.py`, `src/voice_os/approvals.py`, `src/voice_os/authgate.py` |
| leases | Only run_tests, apply_change and undo_change, tier 2, one project, a bounded number of uses, until a deadline, never past Stop; nothing of tier 3 or 4 is leased. | `src/voice_os/approvals.py` |
| no effect without a record | 'attempted' is written and fsync'd before the effect; when it cannot be, the effect does not start (UNRECORDED). While the log is unhealthy, tier>=1 requests are refused. | `src/voice_os/authgate.py` |
| capability run only inside a grant | capability.run is called only inside gateway.executing in the step's worker; the test sentinel fails any run outside it in the T6 suites. | `src/voice_os/runtime.py`, `tests/conftest.py` |
| effect guard at primitives | Each primitive calls authgate.require(kind, where); refusal happens only when config/agent.txt sets effect_guard observe/enforce (shipped 'off'). | `src/voice_os/authgate.py`, `src/voice_os/report.py` |
| read-only and dry-run modes | Dry run previews every step and runs none; read-only blocks tier>0 and tier-0 memory changes; neither persists protected state, but both write the audit sinks. | `src/voice_os/authz.py`, `src/voice_os/policy.py` |
| file confinement (reads) | Project reads only inside roots listed in config/approved-roots.txt; a root may not be /, /home, /tmp, /etc, /usr, /var, /proc, /sys, /dev, /root or the home folder; no '..'. | `src/voice_os/files.py` |
| file confinement (changes) | File plans touch only visible files inside home, looked up with O_NOFOLLOW at every level; moves never replace (RENAME_NOREPLACE); nothing is deleted; new files use O_EXCL/O_NOFOLLOW. | `src/voice_os/fileplan.py`, `src/voice_os/filejournal.py`, `src/voice_os/makefiles.py` |
| Bridge access | Loopback host header only, no web-page Origin, Bearer token compared in constant time, server proves the token first; bodies size-limited; page content is data. | `src/voice_os/bridge.py` |
| privacy of records | Audit records are redacted (secret keys and secret-shaped values); a private capability's words are replaced by a length; effect events hold only names, ids and closed sets; the approvals trail holds digests, never arguments. The logs of commands and test runs (state/commands, state/test-runs) are written through the scrubber: secret-looking lines, a named secret's value on the lines after its name and a private key block are [withheld] (some shapes stay, docs/KNOWN_LIMITS.md 2.6), and when the scrubber fails no log is written. The task-history export keeps no step arguments, evidence or results; a step of a private capability, a step with no stored spec and a step whose capability is no longer registered have their words and their task's goal withheld, and every kept word is redacted as the audit log redacts it. | `src/voice_os/audit.py`, `src/voice_os/runtime.py`, `src/voice_os/authz.py`, `src/voice_os/commands.py`, `src/voice_os/taskexport.py` |
| Stop | Stop cancels the utterance token (helpers SIGTERM then SIGKILL after 0.3 s), removes every live grant and waiting question in memory before any disk write; coding-agent jobs are signalled before their records are saved; programs opened for the person stay open. | `src/voice_os/ptt.py`, `src/voice_os/authgate.py`, `src/voice_os/cancel.py` |
| stop from outside the window | `voice-os stop` writes a new private request file (mode 600, O_EXCL, O_NOFOLLOW) that the running window takes and answers with its own Stop; it takes no phrase and starts nothing; the answer is read without following a link | `src/voice_os/__main__.py`, `src/voice_os/panel.py` |
| the orb's control | Stop while Voice OS works, Reject while a question waits, no Approve; Voice OS's own pointer actions step the orb aside first, and one it could not step aside for is not made (OrbInTheWay) | `src/voice_os/orb.py`, `src/voice_os/panel.py` |

| Boundary | Rule | Enforced in |
|---|---|---|
| one window per user | only the process holding the flock on state/panel.lock runs the window or `voice-os listen` (one recorder on the microphone, one actor on the desktop); the window alone keeps tasks.sqlite3 and autopilot.json | `src/voice_os/panel.py`, `src/voice_os/lifecycle.py`, `src/voice_os/__main__.py` |
| heard words are not kept on disk by the window | without a terminal stdout (heard:, reply:) goes to /dev/null; only stderr is logged | `src/voice_os/lifecycle.py`, `src/voice_os/panel.py` |
| what acts without her name in hands-free | stop words (also while a command it heard runs, when every other word is dropped), answers while an approval waits, dictation while dictating, follow-up/conversation commands, and direct phrases (tier 0-1, no click, no writing, no data change) | `src/voice_os/handsfree.py` |
| tier 3 by voice needs her name | 'approve submit' is admitted only with 'Layla' in the same words or alone just before, never within 2.5 s after the hint | `src/voice_os/handsfree.py` |
| while paused nothing else is heard | the paused grammar plus Gate.admit pass only stop and 'Layla, resume'; other words are dropped unshown | `src/voice_os/panel.py`, `src/voice_os/handsfree.py` |
| model steps cannot raise their own permission | a model step must be one registered capability via the fixed planner or an allowlisted command; tier from the registry; tier 4 and key-shaped text refused | `src/voice_os/stepcheck.py` |
| page-written steps ask first | a tier 0-1 step that runs a command or reaches out, written after the model read screen/page text (a page's window title counts), with words the person did not say, waits for approve; so does a step that prints or reads project files that would go to a cloud model, and its approve lets them reach only the models the question named | `src/voice_os/stepcheck.py`, `src/voice_os/autopilot.py` |
| what may leave the computer to a model | the person's words and window titles always, except that in the autopilot's observation a title that may be a page's own (Firefox, or a program Voice OS does not know) is page text and needs cloud_page_text; screen text, command output, results, page text, files and choices only with their config/agent.txt switch; 'providers local' sends nothing; each gated request is a gateway decision | `src/voice_os/consent.py`, `src/voice_os/llm.py` |
| project files to cloud models | with cloud_files no, the files model is the local model alone; in an autopilot plan, project files go to a cloud route only when the person approved a step's question that named every model of that route, and are withheld otherwise | `src/voice_os/llm.py`, `src/voice_os/consent.py`, `src/voice_os/stepcheck.py` |
| no model download | the speech model is never fetched; missing -> refusal | `src/voice_os/stt.py` |
| read-only / dry-run persist nothing | persist false: SessionOnlyPilot, quiet models, no memory.log, no saved hands-free setting | `src/voice_os/policy.py`, `src/voice_os/ptt.py`, `src/voice_os/panel.py` |

### Task lifecycle and state transitions

#### Diagram 5: a stored task, and the outcome classes of a step

```mermaid
stateDiagram-v2
    state "created" as N1
    state "planned" as N2
    state "running" as N3
    state "verifying" as N4
    state "awaiting_approval" as N5
    state "completed" as N6
    state "failed" as N7
    state "cancelled" as N8
    state "planned/verifying" as N9
    state "interrupted" as N10
    state "running/completed/failed/cancelled/inter..." as N11
    state "running/awaiting_approval (at start)" as N12
    state "interrupted/failed" as N13
    N1 --> N2: all steps planned and stored
    N2 --> N3: a step starts
    N3 --> N4: the step returned
    N4 --> N3: the next step starts
    N4 --> N5: a step asks for approval
    N4 --> N6: the last step verified
    N4 --> N7: UNKNOWN not from a Stop, FAILED, BLOCKED or no records
    N4 --> N8: Stop, also while the step ran with that step left running, or a cancelled outcome, a dry run's end
    N9 --> N10: 'pause the task' or the window's Pause before a step
    N5 --> N11: approve (approving, after_approval), reject (after_rejection), Stop...
    N12 --> N10: a start after an exit or crash
    N13 --> N3: an approved resume only (TaskStore.resuming)
```

```mermaid
stateDiagram-v2
    state "audit record" as N1
    state "waiting_approval" as N2
    state "cancelled" as N3
    state "blocked" as N4
    state "succeeded" as N5
    state "unknown" as N6
    state "failed" as N7
    N1 --> N2: approval 'pending'
    N1 --> N6: evidence stopped while it ran, read before the approval
    N1 --> N3: approval or evidence 'cancelled'
    N1 --> N4: approval rejected/expired, or evidence in _NOT_RUN (dry run, read...
    N1 --> N5: verified true
    N1 --> N6: evidence in _UNCONFIRMED (timeout, error, title unchanged, nothing...
    N1 --> N7: anything else: refused before acting or the check found the effect...
```

The window's own listening states (the lamp and the orb):

```mermaid
stateDiagram-v2
    state "Idle" as N1
    state "Listening" as N2
    state "Working" as N3
    state "Speaking" as N4
    state "Idle / Hands-free / Paused" as N5
    state "Hands-free" as N6
    state "Working/Speaking" as N7
    state "Done / Failed / Refused / Stopped /..." as N8
    state "outcome lamp" as N9
    state "Approval" as N10
    state "Idle (microphone off line)" as N11
    state "any" as N12
    state "Paused" as N13
    state "Idle / Hands-free" as N14
    N1 --> N2: Space pressed (_begin)
    N2 --> N3: recording ended, transcribing
    N3 --> N4: a reply is spoken
    N4 --> N5: worker finished
    N1 --> N6: model loaded with hands_free on, or the switch turned on
    N6 --> N3: admitted words (_hands_free_act)
    N7 --> N8: audit outcome of the hands-free command, shown OUTCOME_SECONDS=3
    N9 --> N6: 3 s timer
    N6 --> N10: a runtime or form approval is pending
    N6 --> N11: recordings deliver no sound
    N12 --> N13: Pause button or 'pause listening' (hands-free then decodes only the...
    N13 --> N14: Resume button or 'Layla, resume'
    N12 --> N14: Stop button / Esc / the orb Stop box / a stop heard during a hands-free command / voice-os stop
    N12 --> N11: Stop or Pause while recordings deliver no sound
```

### Browser integration

#### Diagram 6: a browser action through the Bridge, and without it

```mermaid
sequenceDiagram
    participant N1 as Window startup
    participant N2 as Browser Bridge
    participant N3 as Add-on background.js
    participant N4 as click capability
    participant N5 as BridgedScreen
    participant N6 as Add-on
    participant N7 as Desktop adapters
    N1->>N2: if settings.json browser_bridge is true, bridge.start listens on 127.0.0.1 and the screen...
    N3->>N2: POST /v1/challenge with a nonce, checks the HMAC proof before sending its token, then...
    N4->>N5: run_click asks accessible_controls(wid), BridgedScreen asks the bridge for a snapshot and...
    N2->>N6: the poll returns (id, kind), the add-on POSTs /v1/result with the snapshot, parsed and...
    N4->>N7: the control is re-read just before the click, desktop.click at its box, verified only when...
```

```mermaid
sequenceDiagram
    participant N1 as open_site capability
    participant N2 as sites.open_https
    participant N3 as verify_open_site
    participant N4 as Desktop
    participant N5 as click / read_page
    participant N6 as Screen (OCR)
    N1->>N2: an allowlisted https address from the site table: focus a Firefox window already showing it...
    N3->>N4: the active window title must contain the site's title token
    N5->>N6: with no add-on report: the AT-SPI tree, then Tesseract words of the window (clicks) or of the...
```

### Filesystem operations

#### Diagram 7: a file operation and its undo

```mermaid
sequenceDiagram
    participant N1 as Person
    participant N2 as fileops pack
    participant N3 as Runtime._bind
    participant N4 as fileops.bind_organize
    participant N5 as Runtime
    participant N6 as fileops.run_plan
    participant N7 as filejournal.execute
    participant N8 as filejournal
    participant N9 as files
    N1->>N2: 'organize my robotics notes' matches organize_files (tier 2)
    N3->>N4: resolves any cut-off batch, makes the Plan (fileplan) with ids and digest, saves the full list...
    N5->>N1: 'Say approve to move N files into...' (tier-2 approval bound to the spec digest)
    N6->>N7: the approved plan (same digest, younger than 120 s) runs under state/fileops/lock, each...
    N1->>N2: 'put everything back' -) undo_files, bind_undo builds the undo plan of the newest undoable...
    N8->>N9: execute_undo moves each file back (undo-intent, undo-done) and removes only folders the batch...
```

### Persistent memory

#### Diagram 8: what the stores hold and when they are written

```mermaid
sequenceDiagram
    participant N1 as Gateway.authorise
    participant N2 as state/effects.jsonl
    participant N3 as Gateway.executing
    participant N4 as Broker
    participant N5 as state/approvals.jsonl
    participant N6 as Runtime._log
    participant N7 as state/audit.jsonl
    participant N8 as Orchestrator
    participant N9 as state/tasks.sqlite3
    participant N10 as Runtime._run
    participant N11 as state/context.sqlite3
    participant N12 as filejournal
    participant N13 as state/fileops/
    participant N14 as run_command / run_tests
    participant N15 as state/commands/ and state/test-runs/
    N1->>N2: 'requested', then 'authorized' or 'denied', for every decision
    N3->>N2: 'attempted' fsync'd before the effect, 'completed', 'failed' or 'cancelled' after it
    N4->>N5: each question's requested/heard/granted/rejected/expired/superseded
    N6->>N7: after each step outcome (pending, verified, failed, blocked, cancelled, preview, late)
    N8->>N9: before and after every step: task status, step state, checkpoint
    N10->>N11: after every step: allowlisted notes that changed, sanitized
    N12->>N13: one journal per batch, each line flushed before the next operation
    N14->>N15: one log per run, through the scrubber or none at all, the newest 200 in each folder kept
```

### Startup and shutdown

#### Diagram 9: the window from start to quit

```mermaid
sequenceDiagram
    participant N1 as voice-os
    participant N2 as run_panel
    participant N3 as lifecycle.SingleInstance
    participant N4 as state/logs/panel.log
    participant N5 as Panel
    participant N6 as Quit button / SIGTERM / SIGHUP / SIGINT
    participant N7 as Panel._on_destroy
    participant N8 as Actor.quit
    N1->>N2: DISPLAY and GTK 3 checked
    N2->>N3: flock state/panel.lock, if held, ask the running window to show its details...
    N2->>N4: a refused start, no DISPLAY, no GTK 3 or the lock held, is a dated did not start line when there is no terminal
    N2->>N4: without a terminal stdout goes to /dev/null and stderr to panel.log, 'started, pid N' written
    N2->>N5: Panel builds the Actor (interrupted tasks are marked and reported), Panel.run starts threads...
    N6->>N7: window.destroy with exit_reason set
    N7->>N8: closed flag, schedule stop, tokens cancelled, coding-agent jobs ended
    N7->>N7: cancel.end_signalled waits at most 0.6 s for the signalled helpers and kills what is left, then Gtk.main_quit
    N2->>N4: finally: 'stopped: (reason)' and lock released
```

```mermaid
sequenceDiagram
    participant N1 as Window
    participant N2 as Actor
    participant N3 as Authorisation gateway
    participant N4 as Task store
    participant N5 as Context store
    participant N6 as Browser Bridge
    participant N7 as Quit / SIGTERM
    participant N8 as Actor.quit
    participant N9 as process exit
    participant N10 as EffectLog / Broker
    N1->>N2: authgate.limit(guard_setting), Actor built with audit, approvals trail, effect log, tasks...
    N2->>N3: Broker(trail) and Gateway(...), the gateway's constructor runs EffectLog.recover_once: an...
    N2->>N4: TaskStore(...), interrupt_open marks tasks left running or waiting as interrupted (nothing...
    N2->>N5: memory.restore(runtime.notes)
    N1->>N6: started only when turned on
    N7->>N8: coding-agent pipelines marked interrupted and jobs ended and waited for
    N9->>N10: kept (unwritten) events and trail lines are flushed at normal exit (atexit)
```

### Error handling and recovery

#### Diagram 10: a failure, the recovery after it, and Stop during a step

```mermaid
sequenceDiagram
    participant N1 as Runtime._once
    participant N2 as Audit log
    participant N3 as Orchestrator
    participant N4 as recovery
    participant N5 as Task store
    participant N6 as crash
    participant N7 as next start
    participant N8 as Person
    N1->>N2: a step that ran past its limit records 'timeout' (UNKNOWN), one that raised records 'error', a...
    N3->>N4: a FAILED step: classify, decide allows one more try only for an idempotent tier 0/1 step whose...
    N3->>N5: UNKNOWN: task failed, step left 'running' and never repeated, FAILED: task failed with 'say...
    N3->>N5: a Stop while a step ran: task cancelled, step left running, no resume offered
    N6->>N7: the task store marks open tasks interrupted, the effect log marks unended attempts...
    N8->>N3: 'resume the task': resumable checks the stored specs against the registry again, the resume is...
```

```mermaid
sequenceDiagram
    participant N1 as Person
    participant N2 as Actor
    participant N3 as Actor.halt
    participant N4 as Cancellation
    participant N5 as Authorisation gateway
    participant N6 as worker
    participant N7 as Runtime
    N1->>N2: 'stop', the Stop button, Esc, the orb Stop box, a stop heard while a hands-free command runs, or voice-os stop -) halt
    N3->>N4: cancel.cancel: tracked helper groups get SIGTERM then SIGKILL after 0.3 s
    N3->>N5: stop_now: every live grant removed, waiting question dropped (in memory, no disk wait), later...
    N6->>N7: the next primitive or token check raises, _once raises Cancelled, or StoppedDuring once the run had begun, _stopped logs approval cancelled, on that step with evidence stopped while it ran, UNKNOWN, and says Stopped. It may have taken effect.
```

### Architecture quality

- **Component boundaries.** One module owns one job: capture (`listen.py`), recognition (`stt.py`), activation
  (`handsfree.py`), the phrase dispatcher (`ptt.py`), the grammar (`parse.py`, `controls.py`), planning by a model
  (`autopilot.py`, `taskplan.py`, `stepcheck.py`), what may leave the computer (`consent.py`), running a step
  (`runtime.py`), tasks of several steps (`orchestrator.py`), authorisation (`authgate.py`, `authz.py`), the
  capabilities and their contracts (`registry.py`, `contracts.py`, `packs.py`).
- **Dependency direction.** Input modules call the Actor, the Actor calls the runtime, the runtime calls the gateway
  and then the capability, and capabilities call the desktop, browser and file adapters. Adapters do not call back
  into planning. The window (`panel.py`) wires the parts together and owns no decision about what may run.
- **Configuration ownership.** The component "Settings files and their owners" above names each file and who
  writes it. The person owns `config/agent.txt` and the other files under `config/`; the window writes only its own
  settings under `state/`.
- **State.** The component "Stores" above names every store, its format and when it is written. Only the window
  keeps the task store and the autopilot's plan file; a command-line run keeps no plan file.
- **Failure isolation.** A capability runs once, in a worker thread, with a time limit; an outcome that is not
  known (for example after a time limit) is never retried; at the next start open tasks become "interrupted" and
  nothing runs again by itself.
- **Security boundaries.** The tables under "Security and approval boundaries" list them with the file that
  enforces each. The tier of a step comes from the registry and its arguments, never from a model; an approval
  covers one exact prepared action; tier 4 never runs.
- **Testing strategy.** The component "Test architecture" above describes the suites, the fakes, the gateway
  sentinel that requires a grant for every capability run in the runtime's suites, the guards against network use
  and against writes to the real state folder, `scripts/test_all.sh` and the commit gate (`voice_os.devgate`).
- **Extension points.** A new capability is a registry entry or a pack module (`packs.MODULES`): the pack brings
  the capability, its phrase matcher and its phrases, and the catalogue, the contract pins and the coverage ratchet
  then require its tests.

### What the readers could not establish

They are listed so that nobody takes silence for a statement:

- What Runtime.execute, the orchestrator, approvals.Broker and authgate.Gateway do after the planner returns a Task (execution part; not opened here beyond runtime.command and runtime.plan).
- The internals of dictation (dictation.FieldDictation), writing.Writer, sites.PageDraft, forms.FormSession, fuzzy suggestions, schedules/reminders and recipes, all of which the Actor dispatches to before or instead of the fixed planner: not read.
- voice_os.engine.Engine (the 'listen' prototype path) was not read beyond its imports and handle signature (src/voice_os/engine.py).
- planning.plan_request beyond its first lines, taskplan.PLAN_SYSTEM text and read_steps/order_steps details: not read in full.
- CloudModel request handling, retries and usage logging (src/voice_os/llm.py) and LocalModel/ModelManager memory-based model choice (src/voice_os/assistant.py, voice_os.models): not reviewed.
- Which modules ask a model directly rather than through consent.Gated (the consent docstring says such requests are not decided there, src/voice_os/consent.py).
- Orb drawing, HintOverlay and the orb's own pack capabilities: not reviewed beyond click and state handling.
- layla.saved_switch / spoken_setting and voice selection by voice ('Layla', 'Ryan'): only the settings write at src/voice_os/layla.py was seen.
- Whether anything other than the person writes config/*.txt: not exhaustively checked.
- Test names are given at file::Class level; individual test methods were not mapped and no test was run.
- Not opened in detail: longtask.py, supervise.py, autopilot.py, questions.py (the actor's own question path beyond Actor._ask_confirm, ptt.py), consent.py and cloudsend.py (cloud sends), agentjobs.py/agentpipes.py (coding-agent jobs), schedules.py, forms.py, writing.py, keyactions.py beyond its docstring, a11y.py, perception.py, patches.py beyond its docstring, filejournal.execute_undo body, content.js of the add-on. Their roles above come from docstrings and call sites only.
- Whether a git hook runs voice_os.devgate on commit was not established; only scripts/gate.py invoking devgate.main was seen.
- The exact number of registered capabilities was not counted by running code (rule: no product code). The registry has 75 _spec entries (registry.py) and the generated docs/CAPABILITIES.md says 160, 85 from packs; install_extension is added only by installcap.browser_capabilities.
- The effect guard's value on Ahmad's machine depends on his config/agent.txt; the checked-in file has no effect_guard line, which reads 'off'.
- The window's single-instance lock, start/stop log and settings files belong to the pipeline part and were not read here.

- The loop behind `fix the failing tests` (autofix.py) and its question are not described in this section: no reader wrote it down.
- Not read again after the four merges: the vocabulary of effects and authorisation (authz.py) beyond its verification words, the lifecycle state vocabulary, target binding, the desktop adapters (Voice OS's own pointer actions are now wrapped so that the orb steps aside first, panel.keep_clicks_off_the_orb), the Browser Bridge and browser integration.
- How recovery.classify words a result that a Stop interrupted while its step ran was not established; the orchestrator returns before recovery for it.
- Diagram 8 lists the audit outcomes as before: a step whose result is only reported is still recorded as verified (with proof "reported"), and a step stopped while it ran still has the approval "cancelled".
<!-- architecture: end -->

### More detail by topic

The older design documents go deeper into single topics and are kept beside this section: [docs/architecture/](docs/architecture/system-overview.md) has the layer map, components, data flow, security, task orchestration, memory, reliability, deployment and the roadmap, each as written when its part was built. [docs/SYSTEM_DESIGN_HANDOFF.md](docs/SYSTEM_DESIGN_HANDOFF.md) is the short version for a coding agent: the module map, the capability packs in the order they match, the contracts, the state on disk, and the backlog. Where one of them differs from this section, this section is the newer.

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
- `state/commands/`, `state/test-runs/` — the output of each command line and test run with secrets withheld (mode 600); the newest 200 in each are kept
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
