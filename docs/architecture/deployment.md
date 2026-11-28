# Deployment

## Running

| Command | What it does |
|---|---|
| `./voice-os` | Shows the orb and listens hands-free, unless you turned listening off (one at a time; a second start brings it forward) |
| `./voice-os run "phrase"` | One phrase through the same actor, then exit; `--dry-run`, `--read-only` |
| `./voice-os check` | Speech models, desktop tools, capture devices, accessibility, GTK |
| `./voice-os hear` | Records about 4 s after Enter; level, clipping, what each pass heard. Saves nothing |
| `./voice-os memory` | Memory log summary, memory free now, other assistant runtimes |
| `./voice-os install [--autostart]`, `uninstall`, `autostart on/off/status` | Menu entry and start-at-login entry |

## Start at login

An XDG entry, `~/.config/autostart/voice-os.desktop`, points at this
checkout's `./voice-os`. It is written only by your choice (first-run
question, the Settings switch, or `./voice-os autostart on`). It was turned on
at 12:03 on 2026-10-30 and has not been changed since. Without a terminal,
errors and start/stop lines go to `state/logs/panel.log`; ordinary output
(heard words) is discarded.

Startup as built: lock → window shown → model loaded in a thread → microphone
picked → idle with the microphone off. Shutdown: window closed or a signal →
`stopped: reason` logged → lock released. There is no service unit and no
restart loop.

## Dependencies

| Need | Used for | Notes |
|---|---|---|
| Python 3.14, `vosk==0.3.45` | Speech to text | `.venv/`; `pyproject.toml` pins vosk, pytest, mypy |
| Ollama at 127.0.0.1:11434 with `qwen3:0.6b` | Default project explanations | Today the AIOS-main runtime's server (another session); `config/local-model.txt` names model and address |
| `anthropic==1.15.0` and `ANTHROPIC_API_KEY` | “ask claude to …” explanations | Network; the key must be in the window's environment |
| `models/vosk-model-small-en-us-0.15` | Commands and free speech | 68 MB; the 205 MB model is too slow for commands here |
| Piper and its voices | Spoken replies | Read from `~/Projects/ClassroomOS/services/classroom-api/.venv` and `data/voices`: **a dependency on another project's folder**; espeak if missing |
| GTK 3 (gi), pyatspi | Window; accessibility | System packages |
| xdotool, xprop, wmctrl, xclip, xwininfo | Keys, windows, clipboard | X11 only |
| ImageMagick `import`/`convert`, tesseract | Screenshots and OCR | |
| arecord (ALSA), wpctl, gdbus | Microphone, volume, MPRIS | |
| Firefox (snap) | Browsing | Daily profile for your use; throwaway profiles under `state/` for checks |

Nothing is installed by Voice OS. New packages or models are your decision.

## VS Code accessibility

`~/.vscode/argv.json` contains `"force-renderer-accessibility": true` (written
at 13:27 on 2026-10-30, not by Voice OS). VS Code 1.143 accepts that switch
from argv.json on Linux (its startup code adds it to the allowed list next to
`password-store`). It takes effect when VS Code next starts; then dictation
tells the editor from the terminal without the spoken question. To undo,
delete that line and restart VS Code.

## Platform

X11 on XFCE (xfwm4) is the only supported desktop. Wayland would block
global keys, screenshots and other windows' state; none of that is detected
yet, so on Wayland Voice OS would fail without a clear message. A backend
check is **Planned**.

## Configuration

| File | Holds |
|---|---|
| `config/approved-roots.txt` | Project folders Voice OS may read |
| `config/github-owner.txt` | The GitHub account “my” means (`ahmaddroobi99`) |
| `state/settings.json` | Window settings |

## Updates and rollback

The checkout is the install: `git pull` updates, `git checkout <commit>`
rolls back, and the launcher and autostart entry keep working because they
point at `./voice-os`. Before restarting Voice OS on new code: run
`.venv/bin/python -m pytest -q`. A running window keeps its old code until it
is closed and started again. There is no database to migrate yet.
