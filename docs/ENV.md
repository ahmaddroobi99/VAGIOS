# Environment

Facts from the M0 probes on 2026-10-28. Each line is the command that produced it. Re-run the command before trusting a fact that can change (memory, mute, running services).

## OS and session

- `uname -a` → Linux acer-xubuntu 7.0.0-38-generic x86_64, Ubuntu kernel 7.0.0-38.
- `lsb_release -a` → Ubuntu 26.04.1 LTS (resolute). The spec’s “Xubuntu / Ubuntu” matches the desktop, not a separate Xubuntu release name.
- `echo $XDG_SESSION_TYPE $XDG_CURRENT_DESKTOP $DISPLAY` → `x11 XFCE :0.0`.

## Hardware

- `lscpu` / `nproc` → Intel Core i3-N305, 8 cores, no hyperthreads, max 3800 MHz.
- `free -h` → 7.4 GiB RAM, 3.8 GiB used, 3.6 GiB available, swap 3.7 GiB with 675 MiB used.
- `df -h ~` → /home is 303 G, 45 G used, 246 G free.
- `cat /proc/pressure/memory` → some/full avg10 = 0.00 at probe time. `earlyoom.service` is running.

## Python and desktop tools

- `python3 --version` → 3.14.4. Repo venv: `.venv/bin/python`, same version, created with system site packages. `vosk` imports from that venv.
- Present: `xdotool`, `wmctrl`, `xprop`, `xclip`, `gtk-launch`, `espeak`, `ffmpeg`, `arecord`, `aplay`, `tesseract`, ImageMagick `import`, `wpctl`.
- Missing: `pactl`, `espeak-ng`, `xsel`.
- Audio server is PipeWire, not a `pactl` install: `wpctl status` → PipeWire 1.6.2, `pipewire.service` and `pipewire-pulse.service` running. Default sink is the built-in speaker (volume 0.70). Default source is **HD Pro Webcam C920 Analog Stereo, muted**. Also present: built-in stereo mic and digital mic.

## Accessibility

- `pgrep -a at-spi` → `at-spi-bus-launcher` and `at-spi2-registryd` are running.
- `gsettings get org.gnome.desktop.interface toolkit-accessibility` → `false`. This is a GNOME key on an XFCE session.
- `.venv/bin/python` `gi` + `Atspi` imports. Desktop had 20 apps; names included XFCE, Thunar, and `xfce4-terminal`. **Firefox was not in the tree.**

## Browser

- `which firefox` → `/usr/bin/firefox`. `firefox --version` → Mozilla Firefox 158.0. `snap list` → firefox 158.0-2, rev 9057.
- No `chromium` or `google-chrome`.
- Snap profile ini `~/snap/firefox/common/.mozilla/firefox/profiles.ini` → Profile0 `fygc09xh.default`, Default=1. No `~/.mozilla/firefox/profiles.ini`.
- The daily Firefox process was pid 301690 during the probe. It was not started or stopped.

## Services that must be left alone

- `systemctl --type=service --state=running` → normal desktop stack plus `docker.service`, `containerd.service`, `earlyoom.service`, `cups.service`.
- `docker ps` → `classroomos-classroom-web-1` published on **3001**, `classroomos-classroom-api-1` on **127.0.0.1:8001**, `classroomos-primary-database-1` with container port 5432 and no host publish shown.
- `ss -ltnp` also shows 631 (CUPS) and 53 (resolved). Do not bind Voice OS to 3001, 8001, or 5432, and do not restart these units.

## Repository

- `git status` → branch `main`, no commits yet. Kit files, the prototype, and these docs are untracked.
- `du -sh models/vosk-model-en-us-0.22-lgraph` → 205M. Small model → 68M. `.venv` → 41M.
- Prototype code is `src/voice_os/` with entry `./voice-os`. Dependencies declared in `requirements.txt` (`vosk`). No `pyproject.toml`.

## 2026-10-29 — Readiness execution environment

- `.venv/bin/python` using `importlib.util.find_spec` and `importlib.metadata.version` → Vosk 0.3.45, pytest 9.0.2 and mypy 1.19.1 importable; Ruff not importable. Absence of executable files alone was not proof that modules were missing.
- `./voice-os check` → existing model paths and desktop tools present; GTK/accessibility available; Microphone: none listed; exit 1. No claim about host microphone hardware follows from this execution environment.
- `command -v Xvfb` / `command -v xvfb-run` → neither found. GDK_BACKEND=offscreen is unsupported. GTK OffscreenWindow on DISPLAY=:0 rendered successfully with explicit permission; no capture or speech started.

## 2026-10-30 — Media, volume, screen and page facts

- `./voice-os check` → exit 0; `Microphone: sof-hda-dsp DMIC (plughw:0,6)` and two more capture devices listed. Supersedes the 2026-10-29 "none listed" from the sandboxed run.
- `xdpyinfo` → screen 1920x1080 at 96 dpi. `xprop -root _NET_SUPPORTED` lists `_NET_CLOSE_WINDOW`, maximize, fullscreen and `_NET_MOVERESIZE_WINDOW`.
- `snap list firefox` → 159.0-1, rev 9137. `snap connections firefox` → slot `firefox:mpris` present, so Firefox may own an MPRIS name. `gdbus … ListNames` → no MPRIS player while nothing played.
- Accessibility bus (pyatspi) → xfce4-session, xfwm4, Thunar, xfce4-panel, code and others; Firefox absent. `gsettings get org.gnome.desktop.interface toolkit-accessibility` → false.
- `command -v` → `wpctl`, `amixer`, `gdbus`, `dbus-send`, `dbus-run-session`, `wmctrl`, `xprop`, `ffmpeg` present; `pactl`, `playerctl`, `sox` absent. `wpctl get-volume @DEFAULT_AUDIO_SINK@` → `Volume: 1.50` (150 percent, read only).
- `import -version` → ImageMagick 7.1.2-18 (installed 2026-10-12 per dpkg.log). `import -window ID` fails with "missing an image filename" when that window is unmapped; the Firefox window was minimized (`_NET_WM_STATE_HIDDEN`, Map State IsUnMapped) during the check. A viewable window gives a 1024-byte 32x32 grey thumbnail. Commands activate Firefox before any capture.
- `xdotool getwindowclassname` printed nothing for the Firefox window and the active window; window class is not relied on by the page controls.
- Small command model vocabulary: Vosk warned "Ignoring word missing in vocabulary" for `unmute`, `unpause`, `sudo`, `readme` and `vscode`. `un`, `mute`, `tab`, `screenshot`, `whats` and `reopen` are present.
