# Runbook: a desktop tool or GTK is missing

Written 2026-11-22 against `250b2449`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints `<tool>: MISSING` for a program it looks up on `PATH`, or `GTK: MISSING`, and exits 1:

```text
xdotool: MISSING
GTK: MISSING
```

## Cause

`_check` (`src/voice_os/__main__.py`) looks up seven programs with `shutil.which` and imports GTK 3 through
`gi.require_version("Gtk", "3.0")`. Each is used as follows, with the Ubuntu package that provides it on this
machine (`dpkg -S`, 2026-11-22):

| Tool | Used for | Package |
|---|---|---|
| `arecord` | listing and recording the microphone | `alsa-utils` |
| `xdotool` | keys, typing, clicks, the window in front (X11 only) | `xdotool` |
| `tesseract` | reading words on the screen (OCR) | `tesseract-ocr` |
| `xclip` | the clipboard: pasting, and reading text Voice OS copied ("read this field") | `xclip` |
| `espeak` | the spoken reply when the Piper voice is not available | `espeak` |
| `firefox` | web pages, and the throwaway profile for add-on installs | `firefox` (on Ubuntu 26.04 it installs the snap) |
| `import` | screenshots for OCR (ImageMagick) | `imagemagick` (the program itself is in `imagemagick-7.q16`, which it installs) |

GTK is the orb and the details window (`python3-gi` and `gir1.2-gtk-3.0`). The `.venv` is made with
`--system-site-packages` so it sees them; a venv made without that flag prints `GTK: MISSING` even when the packages
are installed.

`Accessibility: not available` (no `pyatspi`, package `python3-pyatspi`) is not a failure: field resume uses the keyboard
instead, and the exit code does not change.

## Fix

1. See which tool is missing and whether it is installed at all (reads only):

   ```bash
   ./voice-os check
   dpkg -s xdotool | head -2
   .venv/bin/python -c "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk"
   ```

2. Install the missing package. **Needs Ahmad's word**: a system package install (AGENTS.md section 3).

   ```bash
   sudo apt install xdotool            # needs Ahmad's word; use the package named in the table
   ```

3. For `GTK: MISSING` with `python3-gi` installed, the venv lacks the system site packages. Making a new venv **needs
   Ahmad's word** too (README "Configure, disable, update, and uninstall" gives the two commands).

## Confirm

`./voice-os check` prints the tool's path (`xdotool: /usr/bin/xdotool`) or `GTK: available`, and exits 0 when nothing
else is missing. (MANUAL-PENDING: not run for this page.)
