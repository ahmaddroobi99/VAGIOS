"""Start at login, a menu launcher, one window at a time, and a quiet error log.

The entries follow the freedesktop Desktop Entry and Desktop Application
Autostart specifications: ``$XDG_CONFIG_HOME/autostart`` and
``$XDG_DATA_HOME/applications``. Nothing is written until the person chooses
it in the window or runs ``./voice-os install``. An entry that Voice OS did not
write is never replaced or removed.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from voice_os.authgate import require
from voice_os.paths import open_private, private_dir, write_private

FILE_NAME = "voice-os.desktop"
MARK = "X-Voice-OS-Entry=true"
NOT_OURS = "{path} was not written by Voice OS, so I left it alone."
# Characters that make an Exec value need quotes (Desktop Entry spec, "The Exec key").
_RESERVED = set(" \t\n\"'\\><~|&;$*?#()`")


def _home(env: Mapping[str, str]) -> Path:
    return Path(env.get("HOME") or str(Path.home()))


def config_home(env: Mapping[str, str] = os.environ) -> Path:
    value = env.get("XDG_CONFIG_HOME", "")
    return Path(value) if value.startswith("/") else _home(env) / ".config"


def data_home(env: Mapping[str, str] = os.environ) -> Path:
    value = env.get("XDG_DATA_HOME", "")
    return Path(value) if value.startswith("/") else _home(env) / ".local" / "share"


def autostart_path(env: Mapping[str, str] = os.environ) -> Path:
    return config_home(env) / "autostart" / FILE_NAME


def launcher_path(env: Mapping[str, str] = os.environ) -> Path:
    return data_home(env) / "applications" / FILE_NAME


def exec_value(command: Path) -> str:
    text = str(command)
    if not any(char in _RESERVED for char in text):
        return text
    for char in ("\\", '"', "`", "$"):
        text = text.replace(char, "\\" + char)
    return f'"{text}"'


def entry_text(command: Path, *, autostart: bool) -> str:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        "Name=Layla",
        "GenericName=Voice assistant (Voice OS)",
        "Comment=Layla, your voice assistant. The microphone is on all the time while hands-free is on (the lamp shows it), or while you hold the button.",
        f"Exec={exec_value(command)}",
        "Icon=audio-input-microphone",
        "Terminal=false",
        "Categories=Utility;Accessibility;",
        "StartupNotify=false",
        MARK,
    ]
    if autostart:
        lines += ["X-GNOME-Autostart-enabled=true", "Hidden=false"]
    return "\n".join(lines) + "\n"


def is_ours(path: Path) -> bool:
    try:
        return MARK in path.read_text(encoding="utf-8")
    except OSError:
        return False


def write_entry(path: Path, command: Path, *, autostart: bool) -> str:
    """Write one entry. Returns a problem to report, or an empty string."""
    if path.exists() and not is_ours(path):
        return NOT_OURS.format(path=path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(entry_text(command, autostart=autostart), encoding="utf-8")
    temporary.chmod(0o644)
    temporary.replace(path)
    return ""


def remove_entry(path: Path) -> str:
    if not path.exists():
        return ""
    if not is_ours(path):
        return NOT_OURS.format(path=path)
    path.unlink()
    return ""


def autostart_enabled(env: Mapping[str, str] = os.environ) -> bool:
    path = autostart_path(env)
    if not is_ours(path):
        return False
    text = path.read_text(encoding="utf-8")
    return "Hidden=true" not in text and "X-GNOME-Autostart-enabled=false" not in text


def set_autostart(on: bool, command: Path, env: Mapping[str, str] = os.environ) -> str:
    """Turn start-at-login on or off and say what happened."""
    if on:
        return write_entry(autostart_path(env), command, autostart=True) or "Layla will start when you log in."
    return remove_entry(autostart_path(env)) or "Layla will not start when you log in."


def set_launcher(on: bool, command: Path, env: Mapping[str, str] = os.environ) -> str:
    """Add or remove the applications-menu entry and say what happened."""
    if on:
        return write_entry(launcher_path(env), command, autostart=False) or "Layla is in the applications menu."
    return remove_entry(launcher_path(env)) or "Layla is not in the applications menu."


def load_settings(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(path: Path, settings: Mapping[str, object]) -> None:
    write_private(path, json.dumps(dict(settings), indent=2, sort_keys=True) + "\n")


def hands_free_wanted(settings: Mapping[str, object]) -> bool:
    """Listening without the button is the default; only a saved choice turns it off.

    You asked on 2026-10-31 to stop holding a button: Voice OS listens like a
    voice assistant. Since 2026-11-14 simple commands that need no approval act without her name; anything else
    needs it, “Layla” (or the older “AIOS” and “computer”). The microphone lamp stays red while it listens.
    """
    return bool(settings.get("hands_free", True))


def should_ask_autostart(settings: Mapping[str, object], enabled: bool) -> bool:
    """The first-run question shows once, and never when start-at-login is already on."""
    return not enabled and not settings.get("asked_autostart")


class SingleInstance:
    """One window at a time. The system frees the lock when the process ends, even after a crash."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    def acquire(self) -> bool:
        private_dir(self.path.parent)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        self._fd = fd
        return True

    def release(self) -> None:
        if self._fd is None:
            return
        fcntl.flock(self._fd, fcntl.LOCK_UN)
        os.close(self._fd)
        self._fd = None


def ask_running_window(path: Path, wait: float = 1.5, poll: float = 0.1) -> bool:
    """Ask the Voice OS already running to show its details window; True when it took the request within ``wait``.

    The orb and the details window share the title "Layla" (dictation.PANEL_TITLE), and a hidden window cannot be brought forward
    from outside, so a second launch leaves a request file instead. The running window looks for it every 0.7
    seconds (voice_os.panel, take_request) and removes it as it shows the window. A Voice OS from before the orb
    never removes it: after ``wait`` it is removed here, and the caller raises that window by its title.
    """
    try:
        # In a folder made 700 when it is missing (voice_os.paths), as every file of state/.
        fd = open_private(path, os.O_WRONLY | os.O_TRUNC)
        try:
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        finally:
            os.close(fd)
    except OSError:
        return False
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if not path.exists():
            return True
        time.sleep(poll)
    path.unlink(missing_ok=True)
    return False


def take_request(path: Path) -> bool:
    """True once for each request a second launch left (ask_running_window); the request is removed."""
    try:
        path.unlink()
    except OSError:
        return False
    return True


def raise_window(title: str = "") -> bool:
    """Bring the running window forward. The title must match exactly; without one, her name ("Layla") is tried
    first, then "Voice OS", the title before 2026-11-10."""
    titles = [title] if title else ["Layla", "Voice OS"]
    try:
        for name in titles:
            found = subprocess.run(
                ["xdotool", "search", "--name", f"^{name}$"], capture_output=True, text=True, timeout=3, check=False
            )
            ids = found.stdout.split()
            if ids:
                done = subprocess.run(["xdotool", "windowactivate", ids[0]], capture_output=True, timeout=3,
                                      check=False)
                return done.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
    return False


_XFCE_FLAGS = {"shutdown": "--halt", "restart": "--reboot", "logout": "--logout"}


def power_argv(action: str, which: Callable[[str], str | None] = shutil.which,
               env: Mapping[str, str] = os.environ) -> tuple[str, ...]:
    """The program that shuts down, restarts or logs out of this session ("shutdown", "restart", "logout"), with no
    shell and no root: Xfce's own session tool, which asks open apps to close first, then logind's (systemctl,
    loginctl), which needs no password for the person at the computer; () when none is installed."""
    if which("xfce4-session-logout"):
        return ("xfce4-session-logout", _XFCE_FLAGS[action])
    if action == "logout":
        session = env.get("XDG_SESSION_ID", "")
        return ("loginctl", "terminate-session", session) if session and which("loginctl") else ()
    if which("systemctl"):
        return ("systemctl", "poweroff" if action == "shutdown" else "reboot")
    return ()


def start_power(action: str) -> str:
    """Run the session tool power_argv chooses for ``action``, under the approval that asked for it (the capability
    power_off, voice_os.power): "" when it took the request (it exited 0), else what to say."""
    require("spawn", "lifecycle.start_power")
    argv = power_argv(action)
    if not argv:
        return "I cannot find this desktop's session tool, so nothing was changed."
    try:
        done = subprocess.run(list(argv), start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=20, check=False)
    except OSError:
        return "The session tool did not start, so nothing was changed."
    except subprocess.TimeoutExpired:
        return "The session tool did not answer within 20 seconds, so I ended it."
    return "" if done.returncode == 0 else "The session tool refused, so nothing was changed."


def quiet_output(log: Path, limit: int = 1_000_000) -> None:
    """Without a terminal, keep errors in a small log and drop ordinary output.

    Ordinary output includes what was heard, so it is not kept on disk. The
    log is rotated once at ``limit`` bytes.
    """
    private_dir(log.parent)
    try:
        if log.stat().st_size > limit:
            log.replace(log.with_name(log.name + ".1"))
    except OSError:
        pass
    errors = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    nothing = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nothing, 1)
    os.dup2(errors, 2)
    os.close(nothing)
    os.close(errors)
