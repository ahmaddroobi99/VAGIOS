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

## 2026-10-30 — AIOS brief inspection (read only)

- `. /etc/os-release; uname -r` → Ubuntu 26.04.1 LTS, kernel 7.0.0-38-generic. `$XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE` → XFCE x11.
- `lscpu` → Intel Core i3-N305, 8 CPUs. `free -h` → 7.4 GiB total, 2.3 GiB available at the check. `lspci` → Intel Alder Lake-N UHD Graphics only. `df -h ~` → 237 GB free of 303 GB.
- `arecord -l` / `aplay -l` → sof-hda-dsp: capture HDA Analog, DMIC, DMIC16kHz; playback HDA Analog, HDMI 1–3, Deep Buffer. `pgrep` → pipewire and pipewire-pulse running.
- `python3 --version` → 3.14.4; `node --version` → v22.22.1; `npm --version` → 9.2.0; `git --version` → 2.53.0.
- `.venv/bin/python -c "import …"` → PySide6, PyQt6, gi, pydantic and yaml import; Xlib, playwright and selenium do not. `command -v` → `geckodriver` (snap) and `docker` present; `ollama` absent; nothing listens on 11434.
- No faster_whisper, whisper, ctranslate2, onnxruntime, silero_vad or torch in `.venv`. ClassroomOS venv → onnxruntime 1.31.0, piper-tts 1.8.0.
- `at-spi-bus-launcher` running; pyatspi imports.
- Other repositories (read only): `~/Desktop/aios` (git, `ahmaddroobi99/aios`, "spec phase 0"), `~/Desktop/OS-req-Claudi` (git, last commit "record phase 1 progress at the install gate"), `~/Desktop/AIOS-main (2)` (agiresearch/AIOS download, no git).

## 2026-10-30 — Dictation and browsing facts

- `xprop WM_CLASS` (this xdotool has no `getwindowclassname`) → Firefox `"Navigator", "firefox_firefox"`; VS Code `"code", "com.microsoft.vscode"`; Mousepad `"mousepad", "org.xfce.mousepad"`; terminal `"xfce4-terminal", "Xfce4-terminal"`.
- Accessibility bus: VS Code shows the application and its frames only, with no editor or terminal object; snap Firefox is absent. Mousepad exposes its text.
- `xclip -i` keeps running to serve the clipboard and held the caller's stdout open until its output was detached.
- Firefox find bar: whole-window Tesseract (`--psm 3`) read none of its grey words; the bottom 80 px cropped, grey and doubled read “Highlight All Match Case Match Diacritics Whole Words 1 of 1 match” with `--psm 6`. The selected match read as “nstallatio”.
- Snap Firefox refused `os.killpg` from a script (PermissionError); `wmctrl -i -c` closed the window.
- The X PRIMARY selection held text selected earlier in another program, not the Firefox page.
- `gh repo list` → `ahmaddroobi99/ClassroomOS` is private, so a signed-out profile cannot find it; `phone-reachability-verifier` is public.
- Memory: earlyoom killed Firefox content processes at 12:05–12:06 PDT; 2.4–3.2 GB available during the live checks, which stop below 1.5 GB.

## 2026-10-30 — Memory event, VS Code accessibility, GitHub titles

- `journalctl` 12:05–12:06 PDT: earlyoom (`mem 10%, swap 10%` limits) killed nine Firefox content processes, then tumblerd, snap userd, xfce4-notifyd, PipeWire, WirePlumber, portals, gvfs and gnome-keyring, and at 12:06:28 the session `dbus-daemon`; lightdm then closed the session and autologged in again. No Voice OS process was sent a signal. `/etc/default/earlyoom` `--avoid` lists Xorg, xfwm4, xfce4-session, xfce4-panel, xfdesktop, lightdm, systemd and code, not dbus-daemon.
- 13:00 PDT: `code` processes about 3.2–3.3 GiB RSS in total (two windows, Pylance, Claude and Codex extensions), Firefox about 1.4 GiB. Voice OS 241 MiB plus its Piper process 136 MiB. Swap later fell to 18–312 MiB free while `~/Desktop/AIOS-main (2)` ran `runtime.launch` (813 MiB) and `llama-server` (826 MiB), started by another session.
- VS Code 1.143.1, isolated profile, extensions disabled: started normally, nothing in its accessibility tree is focused. With `--force-renderer-accessibility`, the focused object is `entry` named after the open file (editor), `entry` “Terminal 1, zsh Use Shift+Alt+F1 …” (terminal), `entry` “Search: Type Search Term …” (search), `list item` (command palette). A fresh profile first focuses a “Continue with GitHub” button. The focused lookup took 0.13 s.
- GitHub titles: a repository without a description is “GitHub - owner/Name · GitHub”; a missing one is “Page not found · GitHub · GitHub”; loading shows “Mozilla Firefox” first. Signed-out repository search failed once after several searches in a minute.

## 2026-10-30 — Window manager and speech vocabulary facts

- xfwm4 honours `wmctrl -b add/remove,maximized_vert,maximized_horz`, `xdotool windowminimize` and `wmctrl -c`; `xprop _NET_WM_STATE` reads back `MAXIMIZED_VERT`, `MAXIMIZED_HORZ`, `HIDDEN`, `FOCUSED`.
- Vosk small model: “maximize”, “minimize”, “restore”, “close”, “copy”, “paste”, “window”, “selection”, “clipboard” are in its vocabulary; “unmaximize” is not.
- `mousepad --disable-server FILE` restores its previous session into a first window titled “Mousepad” before opening FILE; a restored tab with unsaved changes made closing ask “Save Changes”. Live window checks use a throwaway Firefox instead.

## 2026-10-30 — earlyoom thresholds and VS Code argv.json

- `earlyoom --dryrun` (v1.9.0) with the current arguments: “user mem total: 4823 MiB”, SIGTERM at 10% of that (about 482 MiB) when swap is also under 10%. At 14:20 swap free was 4 of 3804 MiB, so available memory alone decides. `--avoid` subtracts 300 from a matching process's oom_score.
- The same dry run with `dbus-daemon` added to `--avoid` parsed and printed the new pattern. `/etc/default/earlyoom` itself is unchanged: the sudo edit was blocked by Claude Code's permission rules.
- VS Code 1.143.1 `out/mainImpl.js`: argv.json switches on Linux are `disable-hardware-acceleration`, `force-color-profile`, `disable-lcd-text`, `proxy-bypass-list`, `remote-debugging-port`, plus `force-renderer-accessibility` and `password-store`. `~/.vscode/argv.json` (modified 13:27) has `"force-renderer-accessibility": true`; the running VS Code main process started at 12:08:22, so it is not active yet (`a11y.focused_in` on it returned nothing).
- An isolated VS Code launch took available memory from about 2.2 GB to 1.5 GB before its first step; the probe stopped at its 1.6 GB floor.

## 2026-10-30 night — Clipboard, hidden windows, servers

- `xclip -selection clipboard -o; echo $?` with nothing copied → “Error: target STRING not available”, exit 1; `-t TARGETS` → “target TARGETS not available”, exit 1. The SECONDARY selection behaves the same. An owned clipboard lists its targets (UTF8_STRING, STRING, TEXT, or image/png for a picture).
- `xprop -root _NET_CLIENT_LIST_STACKING` at 22:56 listed Handy's “Recording” window (WM_CLASS “handy”, 256×200) on top; `xwininfo -id` → Map State IsUnMapped, no `_NET_WM_STATE`. Windows on other workspaces and minimized ones stay in the stacking list too.
- `curl -s 127.0.0.1:11434/api/tags` at 22:50 → no answer; `pgrep -af "ollama|llama-server|runtime.launch"` → nothing. The local model server (from `~/Desktop/AIOS-main (2)/runtime/launch_ollama.sh`) was not running.
- Desktop idle time via `XScreenSaverQueryInfo` (libXss): reset every few seconds between 22:36 and 23:05 while you worked; checks that open windows waited for 15 idle minutes.
- `./voice-os check` → exit 0: both Vosk models, xdotool, tesseract, xclip, espeak, firefox, import, three capture devices (DMIC, DMIC16kHz, HDA Analog), Ryan voice, accessibility and GTK available.

## 2026-10-31 08:54 PDT — Current startup check

- `./voice-os check` → exit 0: both speech-model directories, desktop tools, three capture devices, GTK and accessibility available; Ryan voice; approved project voice-os; hands-free and start at login on.
- The same command reports “The local model qwen3:0.6b is not installed.” and Claude API key not set; supersedes the earlier local-server-not-running observation for this session.
- `free -m` → 7,609 MiB RAM, 3,611 MiB available; 11,996 MiB swap, 0 used. `ps -p 3095 -o pid,lstart,etime,%cpu,rss,args` → Voice OS started 08:49:14, lifetime CPU 10.1%, RSS 275,460 KiB. `rg 'VmRSS|VmHWM' /proc/3095/status` → both 275,460 KiB (269 MiB); not a controlled idle benchmark.

## 2026-11-20 — Current system-design rerun

- `.venv/bin/python --version` → Python 3.14.4. Source baseline `git rev-parse HEAD` → `9096ede6bbc378d8839d71474e7a21f09f1e8579`.
- Host `./voice-os check` → exit 0: both Vosk model paths, listed desktop tools, GTK/accessibility and three microphones (DMIC, DMIC16kHz, HDA Analog). Voice is Layla/Amy; hands-free is off; start at login remains on. The sandbox check returned no microphone devices, so it was not used to infer host hardware absence.
- Same host check → local `qwen3:4b` installed (2.3 GB) but unavailable at that observation: 577 MiB available versus 3,613 MiB needed; `qwen3:0.6b` absent. Configured cloud routes are listed; no provider completion was tested. Direct Claude API key remains unset.
- Host `ss -ltn` → the existing local model server listens on 11434. Other observed listeners: 53, 631, 5345, 35089, 57130, 42865. No service or listener was changed.
- Host `/proc` process inspection → Voice OS PID 3130, RSS 22,188 KiB at that instant (not a controlled idle benchmark). `./voice-os` → exit 0, `Voice OS is already running. Its window is in front.` Existing process source revision was not determined.
- `/usr/bin/time -v ./voice-os check` → wall 0.92 s, peak RSS 68,672 KiB; launcher → 0.75 s, 68,720 KiB. Commands and raw-output paths: `docs/log.d/2026-11-20-system-design-current.testlog.md`.
