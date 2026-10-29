# Voice OS

Speech is the input. The system types, or it carries out an action.

The governing spec is [docs/SPEC.md](docs/SPEC.md). The original notes are in [requirements/REQUIREMENTS.md](requirements/REQUIREMENTS.md).

## Run

```bash
./voice-os
```

That opens a small window titled Voice OS and leaves the microphone off. Hold **Hold to talk**, or hold Space while the window is focused. Release to send. The lamp is red only while audio is being recorded.

```text
open mousepad
open the text editor
open terminal
open firefox
open mozilla firefox
open vscode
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
stop writing
review the form
show me the fields that still need information
fill the form my first name is ada
fill the form from my profile
change email to ada at example dot com
submit the form
approve submit
explain this project
find cancel token
read the file readme dot md
plan a change
edit the file readme
```

`open firefox` focuses a Firefox window that is already open. It does not start a new one. Words in front still count, as in “can you open mozilla firefox”. A phrase that is only the name counts too, so a misheard “oh been mozilla firefox” focuses Firefox. `open vscode` focuses Visual Studio Code, or starts it when that window is absent. `focus` never starts a program. Any other program name is refused.

`start writing` inserts the next phrase only when Mousepad is the active window. It says “Writing in Mousepad.” `write hello period` inserts “Hello.” into that window. `read that` reads the editor back. `stop writing` ends that mode. `pause writing` pauses inserts and still allows “open mousepad”. A terminal, Firefox, a tiny placeholder, or a missing window is not typed into. Proofreading is not included.

`review the form` names the fields in the focused window. `fill the form my first name is ada` previews the values and waits. Say `approve` to write them. That approval fills the named fields and does not press Submit. `yes` does not fill. `change email to ada at example dot com` replaces the preview before you approve. `submit the form` only asks for `approve submit`. That exact phrase is the one that presses the button. A password field stays blank. A field you did not name stays blank. `fill the form from my profile` reads `state/profile.json` when you have written that file. Voice OS does not create it and does not invent a name or an email. The form it can fill is a local window whose fields are exposed to accessibility. It does not fill a Firefox page.

`explain this project` reads only the roots in `config/approved-roots.txt`. The default root is this repository, named `voice-os`. It names the entry point, the test directory, and the dependency file, and it cites those paths. `find cancel token` lists matching paths inside that root. `read the file readme dot md` summarizes that one file. `plan a change` speaks a plan and does not edit. `edit the file readme` is refused. A path outside the root, a path in `state/` or `models/`, and a secret-looking file are not read. Text inside a file is quoted. It cannot approve an action or add a command.

`download the ublock origin extension` looks up the exact listing and the publisher. It then waits. Say `approve` on the next hold. `yes` does not install it. The browser that opens is a throwaway profile at `state/firefox-m3-profile`. Voice OS clicks Add to Firefox, then the browser’s own Add button. It does not install into the daily Firefox profile. If that extension is already enabled in the throwaway profile, Voice OS says so and leaves it installed. One sentence does not install an extension.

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
