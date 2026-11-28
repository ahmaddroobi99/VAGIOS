"""Process control for the allowlisted apps: "is firefox responding", "quit mousepad", "force quit mousepad",
"restart mousepad".

Only the apps Voice OS itself opens (voice_os.apps.APPS, without the terminal: its shell and whatever runs in it
would end with it), and only the processes their own windows name: each window's _NET_WM_PID (xdotool
getwindowpid), kept only when that process runs the app's own program (Firefox's window names its main firefox
process, VS Code's its main code process, Thunar's "Thunar --daemon": seen 2026-11-01/02). A process is never
signalled when it is PID 1 or a kernel thread, belongs to another user (any of its real, effective, saved or
file-system user ids), is part of the desktop session (NEVER), is Voice OS itself or a process Voice OS runs inside
(VS Code, when Voice OS was started from its terminal), or when Voice OS runs as root. There is no
"kill <number>": a process is only ever named by its app.

- "is firefox responding" (tier 0): the app's windows are asked _NET_WM_PING, as the window manager asks
  (voice_os.xping, in a process of its own), and the state and CPU use of the app's processes are read from /proc
  twice, SAMPLE_SECONDS apart. A window that answers is responding; one that does not answer within PING_SECONDS
  is not. Where a window cannot be asked (no display, a window that does not take part), the answer comes from
  /proc alone and says that a frozen window can look idle.
- "quit mousepad" (tier 2, "approve"): SIGTERM to each of its processes, then up to STOP_SECONDS for them to end,
  checked in /proc: the PID is gone, now belongs to a newer process (another start time), or is a zombie (it
  has ended; its parent has not collected it yet).
- "force quit mousepad" (tier 3, "approve submit"): SIGKILL, only to processes that a quit in this session
  asked to end within FORCE_WITHIN seconds and that are still the same processes. Never a first step.
- Before each approve, the terminals the app holds and the agent sessions below it (Claude Code, Codex ..., in a
  terminal or not) are counted aloud (terminal_work), and counted again when the approve is given: if a terminal
  or a session started or ended in between, nothing is signalled. Programs that come and go in them do not count.
- "restart mousepad" (tier 2): the quit above, then, once its processes are gone, the app opened again as by
  "open mousepad" (voice_os.apps.focus_or_launch, with the same memory check).

A signal goes through a pidfd (os.pidfd_open, Linux 5.3): the process's start time is checked again once the
pidfd is open, so a PID that a newer process took in between is never signalled. The real sender and the real
ping are used only with the real desktop (voice_os.desktop.Desktop) and the real /proc. Tests give a fake /proc
(ctx.proc, as voice_os.memwatch does), a fake sender (ctx.send_signal) and a fake ping (ctx.ping_windows).
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.apps import _ALIASES, APPS, _candidates, focus_or_launch
from voice_os.desktop import Desktop
from voice_os.packs import Match, Pack, PackCapability
from voice_os.authgate import require

PROC = Path("/proc")
# How long a quit may take before Voice OS says the app is still running; tests shorten these.
STOP_SECONDS = 5.0
FORCE_SECONDS = 3.0
SAMPLE_SECONDS = 1.0
# How long a window may take to answer a ping before the app counts as not responding.
PING_SECONDS = 2.0
# A force quit follows a quit of the same app in this session by at most this many seconds.
FORCE_WITHIN = 120.0
# Percent of one core, over the sample, from which an app counts as busy.
BUSY_PERCENT = 90
# PF_KTHREAD in the flags field of /proc/<pid>/stat.
_KTHREAD = 0x00200000
ENDED = frozenset({"Z", "X", "x"})
_XPING = Path(__file__).with_name("xping.py")

# The apps that may be stopped (voice_os.apps.APPS without the terminal), each with the word its commands use and
# the programs its main process may run (argv[0] or comm, compared in lower case; comm is the first 15 characters).
STOPPABLE: dict[str, tuple[str, tuple[str, ...]]] = {
    "mousepad": ("mousepad", ("mousepad",)),
    "firefox": ("firefox", ("firefox",)),
    "vscode": ("vs code", ("code",)),
    "files": ("files", ("thunar",)),
    "task_manager": ("task manager", ("xfce4-taskmanager",)),
}
# Never signalled, whatever a window claims: the session, window manager, panel and desktop, sound, D-Bus, keyrings,
# portals and agents, the memory guard, login and privilege programs. Lower case.
NEVER = frozenset({
    "systemd", "init", "xorg", "x", "xwayland", "lightdm", "gdm", "login", "sshd", "sudo", "su", "pkexec", "polkitd",
    "xfce4-session", "xfwm4", "xfce4-panel", "xfdesktop", "xfsettingsd", "xfconfd", "xfce4-notifyd",
    "xfce4-power-manager", "xfce4-screensaver", "light-locker", "dbus-daemon", "dbus-broker", "pipewire",
    "pipewire-pulse", "wireplumber", "pulseaudio", "gnome-keyring-daemon", "ssh-agent", "gpg-agent",
    "at-spi-bus-launcher", "at-spi2-registryd", "xdg-desktop-portal", "xdg-desktop-portal-gtk",
    "xdg-document-portal", "xdg-permission-store", "polkit-mate-authentication-agent-1",
    "polkit-gnome-authentication-agent-1", "dconf-service", "gvfsd", "earlyoom", "snapd",
})
_NEVER15 = frozenset(name[:15] for name in NEVER)


@dataclass(frozen=True)
class Proc:
    """One process as /proc shows it. (pid, start) names it for its whole life: a reused PID has a later start."""

    pid: int
    ppid: int
    state: str
    start: int
    cpu: int
    flags: int
    uids: tuple[int, ...]
    comm: str
    program: str


def _stat(root: Path, pid: int) -> tuple[str, list[str]] | None:
    """The name and the fields after it in /proc/<pid>/stat; None when the process is gone or unreadable."""
    try:
        stat = (root / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    # The name is in parentheses and may hold spaces or parentheses itself: the fields follow the last ")".
    head, closed, rest = stat.rpartition(")")
    fields = rest.split()
    if not closed or len(fields) < 20:
        return None
    return head.partition("(")[2], fields


def read_proc(root: Path, pid: int) -> Proc | None:
    """/proc/<pid>/stat, status and cmdline; None when the process is gone or unreadable."""
    found = _stat(root, pid)
    base = root / str(pid)
    try:
        status = (base / "status").read_text(encoding="utf-8", errors="replace")
        cmdline = (base / "cmdline").read_bytes()
    except OSError:
        return None
    if found is None:
        return None
    comm, fields = found
    try:
        ppid, flags = int(fields[1]), int(fields[6])
        cpu, start = int(fields[11]) + int(fields[12]), int(fields[19])
    except ValueError:
        return None
    uids: tuple[int, ...] = ()
    for line in status.splitlines():
        if line.startswith("Uid:"):
            uids = tuple(int(value) for value in line.split()[1:5] if value.isdigit())
    args = cmdline.rstrip(b"\0").split(b"\0")
    argv0 = args[0].decode("utf-8", errors="replace")
    if len(args) == 1 and " " in argv0:
        # A process that rewrote its command line leaves one string of words (Firefox's content processes and
        # VS Code's helpers, seen 2026-11-02): its first word is the program.
        argv0 = argv0.split(" ", 1)[0]
    return Proc(pid, ppid, fields[0], start, cpu, flags, uids, comm, argv0.rsplit("/", 1)[-1])


def alive(root: Path, pid: int, start: int) -> bool:
    """The process (pid, start) still runs: not gone, not replaced by a newer one, not a zombie."""
    found = read_proc(root, pid)
    return found is not None and found.start == start and found.state not in ENDED


def runs_app(proc: Proc, key: str) -> bool:
    """The process runs one of the app's own programs (argv[0], or comm for a process that has none left)."""
    programs = STOPPABLE[key][1]
    return proc.program.casefold() in programs or proc.comm.casefold() in {program[:15] for program in programs}


# (pid, signal, start) → "" when sent, "gone" when that process no longer runs, else why it could not be sent.
Sender = Callable[[int, int, int], str]


def send_signal(pid: int, number: int, start: int) -> str:
    """The signal to the process (pid, start) through a pidfd, so a PID reused in between is never signalled: the
    signal of stop_app, restart_app and force_stop_app, under their grant (the effect guard's signal primitive)."""
    require("signal", "procctl.send_signal")
    try:
        handle = os.pidfd_open(pid)
    except ProcessLookupError:
        return "gone"
    except OSError as error:
        return error.strerror or "it could not be reached"
    try:
        # The pidfd names one process for good: a signal through it reaches that process or, once it has ended, none
        # (its number may pass to a newer process; the pidfd does not follow it). The start time read now proves the
        # pidfd was opened on the process asked for, not on a newer one that took the number before pidfd_open.
        found = read_proc(PROC, pid)
        if found is None or found.start != start or found.state in ENDED:
            return "gone"
        signal.pidfd_send_signal(handle, number)
    except ProcessLookupError:
        return "gone"
    except PermissionError:
        return "it is not permitted"
    except OSError as error:
        return error.strerror or "the signal failed"
    finally:
        os.close(handle)
    return ""


# (windows, seconds) → each window's answer to _NET_WM_PING: milliseconds, "silent" or "cannot".
Pinger = Callable[[list[int], float], dict[int, int | str]]


def ping_windows(windows: list[int], seconds: float, run: Callable[..., Any] = subprocess.run) -> dict[int, int | str]:
    """Each window's answer to _NET_WM_PING (voice_os.xping, run in isolated mode as a process of its own, so its X
    connection never meets the Voice OS window's): milliseconds, "silent" or "cannot"; {} when it could not ask."""
    if not windows:
        return {}
    try:
        done = run([sys.executable, "-I", str(_XPING), f"{seconds:g}", *(str(window) for window in windows)],
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds + 5, check=False)
    except (OSError, subprocess.SubprocessError):
        return {}
    if done.returncode != 0:
        return {}
    answers: dict[int, int | str] = {}
    for line in bytes(done.stdout or b"").decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) != 2 or not parts[0].isdigit() or int(parts[0]) not in windows:
            continue
        if parts[1].isdigit():
            answers[int(parts[0])] = int(parts[1])
        elif parts[1] in {"silent", "cannot"}:
            answers[int(parts[0])] = parts[1]
    return answers


def _root(ctx: Any) -> Path:
    return Path(getattr(ctx, "proc", None) or PROC)


def _real(ctx: Any) -> bool:
    """The real desktop and the real /proc: only then are the real sender and the real ping used."""
    return isinstance(getattr(ctx, "desktop", None), Desktop) and _root(ctx) == PROC


@dataclass(frozen=True)
class _System:
    root: Path
    send: Sender
    uid: int
    own: int


def _system(ctx: Any) -> _System | str:
    root = _root(ctx)
    send: Sender | None = getattr(ctx, "send_signal", None)
    if send is None:
        if not _real(ctx):
            # A test's desktop or process table never meets the real sender: its numbers may be real processes here.
            return "No signal sender is set for this desktop, so I signal nothing."
        send = send_signal
    uid = os.getuid()
    if uid == 0:
        return "Voice OS is running as root, so it stops no programs."
    return _System(root, send, uid, os.getpid())


def _pinger(ctx: Any) -> Pinger | None:
    given: Pinger | None = getattr(ctx, "ping_windows", None)
    if given is not None:
        return given
    return ping_windows if _real(ctx) else None


def _pause(seconds: float) -> None:
    time.sleep(seconds)


@dataclass(frozen=True)
class Stopped:
    """What a quit, force quit or restart signalled, for its verify and for a force quit that follows."""

    app: str
    pids: tuple[tuple[int, int], ...]
    at: float
    action: str


@dataclass(frozen=True)
class _Found:
    """The app's windows whose process runs its program, those main processes, and what to say when there are none."""

    windows: tuple[int, ...]
    mains: tuple[Proc, ...]
    problem: str = ""


def _key(word: str) -> str:
    return next(key for key, (spoken, _programs) in STOPPABLE.items() if spoken == word)


def _app_processes(ctx: Any, key: str, root: Path) -> _Found:
    """The main processes the app's windows name (_NET_WM_PID) that run the app's program, with their windows."""
    label = APPS[key].label
    try:
        windows = _candidates(ctx.desktop, APPS[key])
    except Exception:
        windows = []
    if not windows:
        return _Found((), (), f"{label} is not open.")
    named: list[tuple[int, int]] = []
    for wid in windows:
        try:
            pid = int(ctx.desktop.pid(wid) or 0)
        except Exception:
            pid = 0
        if pid > 0:
            named.append((wid, pid))
    if not named:
        return _Found((), (), f"I cannot tell which process runs {label}: its windows do not say.")
    procs = {pid: read_proc(root, pid) for pid in dict.fromkeys(pid for _wid, pid in named)}
    found = [proc for proc in procs.values() if proc is not None]
    if not found:
        return _Found((), (), f"{label} is not running.")
    mains = [proc for proc in found if runs_app(proc, key)]
    if not mains:
        other = found[0]
        return _Found((), (), f"{label}'s window names process {other.pid}, which runs {other.program or other.comm}, "
                              f"not {label}, so I leave it alone.")
    kept = {proc.pid for proc in mains}
    return _Found(tuple(wid for wid, pid in named if pid in kept), tuple(mains))


def _lineage(system: _System) -> set[int]:
    """Voice OS's own process and every process above it: stopping one of those would stop Voice OS."""
    chain: set[int] = set()
    pid = system.own
    for _ in range(64):
        chain.add(pid)
        found = read_proc(system.root, pid)
        if found is None or found.ppid <= 1 or found.ppid in chain:
            break
        pid = found.ppid
    return chain


def _refusal(proc: Proc, key: str, system: _System, lineage: set[int]) -> str:
    """Why this process of the app may not be signalled; "" when it may."""
    label = APPS[key].label
    if proc.pid <= 1:
        return "process 1 is the system's own"
    if proc.flags & _KTHREAD or proc.ppid == 2:
        return f"process {proc.pid} is part of the system"
    if not proc.uids or set(proc.uids) != {system.uid}:
        return f"process {proc.pid} belongs to another user"
    if proc.program.casefold() in NEVER or proc.comm.casefold()[:15] in _NEVER15:
        return f"process {proc.pid} ({proc.comm}) is part of the desktop session"
    if proc.pid in lineage:
        return f"Voice OS itself runs inside {label}" if proc.pid != system.own else "that is Voice OS itself"
    if not runs_app(proc, key):
        return f"process {proc.pid} runs {proc.program or proc.comm}, not {label}"
    return ""


def _numbers(procs: list[Proc]) -> str:
    listed = [str(proc.pid) for proc in procs]
    if len(listed) == 1:
        return f"process {listed[0]}"
    return f"processes {', '.join(listed[:-1])} and {listed[-1]}"


def _signal_all(system: _System, procs: list[Proc], number: int) -> tuple[list[Proc], str]:
    sent: list[Proc] = []
    for proc in procs:
        why = system.send(proc.pid, number, proc.start)
        if why == "gone":
            continue
        if why:
            return sent, f"{_numbers([proc])}: {why}"
        sent.append(proc)
    return sent, ""


def _wait_gone(system: _System, procs: list[Proc], seconds: float, ctx: Any) -> list[Proc]:
    end = time.monotonic() + seconds
    left = [proc for proc in procs if alive(system.root, proc.pid, proc.start)]
    while left and time.monotonic() < end:
        ctx.cancel.check()
        _pause(0.1)
        left = [proc for proc in left if alive(system.root, proc.pid, proc.start)]
    return left


def _family(root: Path, mains: tuple[Proc, ...], key: str) -> list[Proc]:
    """The app's main processes and the processes below them that run its program too (Firefox's content
    processes, VS Code's helpers); not the programs it started (Thunar starts Firefox; VS Code runs shells).

    Each is read now, the main processes again too: they were read before the ping, which can wait PING_SECONDS,
    and their CPU time from then would count that wait as part of the sample that follows."""
    parents: dict[int, list[int]] = {}
    try:
        listed = [int(entry.name) for entry in root.iterdir() if entry.name.isdigit()]
    except OSError:
        listed = []
    for pid in listed:
        found = _stat(root, pid)
        if found is not None and found[1][1].isdigit():
            parents.setdefault(int(found[1][1]), []).append(pid)
    family: dict[int, Proc] = {}
    for main in mains:
        again = read_proc(root, main.pid)
        if again is not None and again.start == main.start:
            family[main.pid] = again
    queue = list(family.values())
    while queue:
        for pid in parents.get(queue.pop().pid, []):
            child = read_proc(root, pid) if pid not in family else None
            if child is not None and runs_app(child, key):
                family[pid] = child
                queue.append(child)
    return list(family.values())


def _load(states: set[str], percent: int, count: str) -> str:
    if "D" in states:
        return f"it is waiting for the disk or a device, at {percent} percent of one core"
    if percent >= BUSY_PERCENT:
        return f"it is busy: {percent} percent of one core over the last second, across {count}"
    return f"it is idle: {percent} percent of one core, {count}"


def run_app_status(arguments: dict[str, str], ctx: Any) -> str:
    """Whether the app's windows answer a ping, and how its processes are doing in /proc: never a guess."""
    ctx.notes.pop("app_status", None)
    key = _key(arguments["app"])
    label, word = APPS[key].label, STOPPABLE[key][0]
    root = _root(ctx)
    found = _app_processes(ctx, key, root)
    if found.problem:
        return found.problem
    pinger = _pinger(ctx)
    ctx.cancel.check()
    try:
        answers = pinger(list(found.windows), PING_SECONDS) if pinger is not None else {}
    except Exception:
        answers = {}
    answered = [value for value in answers.values() if isinstance(value, int)]
    silent = sum(1 for value in answers.values() if value == "silent")
    asked = len(answered) + silent
    family = _family(root, found.mains, key)
    before = {(proc.pid, proc.start): proc.cpu for proc in family}
    ctx.cancel.check()
    _pause(SAMPLE_SECONDS)
    ctx.cancel.check()
    later = [proc for proc in (read_proc(root, pid) for pid, _start in before)
             if proc is not None and (proc.pid, proc.start) in before]
    used = sum(proc.cpu - before[(proc.pid, proc.start)] for proc in later)
    percent = max(0, round(100 * used / os.sysconf("SC_CLK_TCK") / SAMPLE_SECONDS)) if SAMPLE_SECONDS > 0 else 0
    now = [read_proc(root, main.pid) for main in found.mains]
    states = {proc.state for proc, main in zip(now, found.mains, strict=True) if proc is not None and proc.start == main.start}
    running = [proc for proc in later if proc.state not in ENDED]
    ping = f"{len(answered)} answered, {silent} silent" if answered or silent else "not asked"
    ctx.notes["app_status"] = (key, tuple((proc.pid, proc.start) for proc in found.mains), "".join(sorted(states)),
                               percent, ping)
    count = f"{len(running)} process{'es' if len(running) != 1 else ''}"
    if not states or states <= ENDED:
        return f"{label} has ended: its process is gone or only its entry is left."
    if states & {"T", "t"}:
        return f"{label} is paused: its process was stopped by a signal, so it cannot respond. Say quit {word} to end it."
    windows = "its window" if asked == 1 else "its windows"
    if silent:
        which = windows if silent == asked else f"{silent} of its {asked} windows"
        return (f"{label} is not responding: {which} did not answer within {PING_SECONDS:g} seconds, and "
                f"{_load(states, percent, count)}. If it stays stuck, say quit {word}.")
    if answered:
        return f"{label} is responding: {windows} answered in {max(answered)} milliseconds, and {_load(states, percent, count)}."
    if "D" in states:
        return (f"{label} is waiting for the disk or a device, so it may not respond until that finishes. "
                f"It used {percent} percent of one core.")
    if percent >= BUSY_PERCENT:
        return (f"{label} is busy: {percent} percent of one core over the last second, across {count}. It may be "
                f"slow to respond; if it stays stuck, say quit {word}.")
    return (f"{label} is running and idle: {percent} percent of one core, {count}. A frozen window can look idle "
            f"too; if it does not answer, say quit {word}.")


def verify_app_status(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    found = ctx.notes.get("app_status")
    if not isinstance(found, tuple) or len(found) != 5:
        return False, said
    _key_name, pids, states, percent, ping = found
    return bool(pids), (f"{len(pids)} main process{'es' if len(pids) != 1 else ''} read from /proc: state "
                        f"{states or 'gone'}, {percent} percent of a core; ping: {ping}")


def _stop(arguments: dict[str, str], ctx: Any, action: str) -> str:
    ctx.notes.pop("procctl", None)
    key = _key(arguments["app"])
    app, word = APPS[key], STOPPABLE[key][0]
    system = _system(ctx)
    if isinstance(system, str):
        return system
    found = _app_processes(ctx, key, system.root)
    if found.problem:
        return found.problem
    live = [proc for proc in found.mains if proc.state not in ENDED]
    lineage = _lineage(system)
    for proc in live:
        why = _refusal(proc, key, system, lineage)
        if why:
            return f"I will not stop {app.label}: {why}."
    ctx.cancel.check()
    sent, problem = _signal_all(system, live, signal.SIGTERM)
    ctx.notes["procctl"] = Stopped(key, tuple((proc.pid, proc.start) for proc in sent), time.monotonic(), action)
    if problem:
        return f"I could not ask {app.label} to quit: {problem}."
    left = _wait_gone(system, sent, STOP_SECONDS, ctx)
    if left:
        return (f"{app.label} is still running {STOP_SECONDS:g} seconds after I asked it to quit ({_numbers(left)}). "
                f"To end it at once, say force quit {word}, then approve submit; {_loss(arguments, 'will')}.")
    ended = f"{app.label} has quit: {_numbers(sent)} ended." if sent else f"{app.label} has quit."
    if action != "restart":
        return ended
    from voice_os.memwatch import launch_headroom

    tight = launch_headroom(key, system.root)
    if tight:
        return f"{ended} I did not open it again: {tight}."
    spawn = getattr(ctx, "spawn", None)
    if spawn is None and not _real(ctx):
        # A test's desktop never starts a real program.
        return f"{ended} I did not open it again: no launcher is set for this desktop."
    ctx.cancel.check()
    opened = focus_or_launch(app, ctx.desktop, ctx.cancel, spawn=spawn)
    if opened == f"{app.label} is open.":
        return f"{app.label} has quit and opened again."
    return f"{ended} {opened}"


def run_stop_app(arguments: dict[str, str], ctx: Any) -> str:
    return _stop(arguments, ctx, "quit")


def run_restart_app(arguments: dict[str, str], ctx: Any) -> str:
    return _stop(arguments, ctx, "restart")


def run_force_stop_app(arguments: dict[str, str], ctx: Any) -> str:
    key = _key(arguments["app"])
    app, word = APPS[key], STOPPABLE[key][0]
    record = ctx.notes.get("procctl")
    if (not isinstance(record, Stopped) or record.app != key or not record.pids
            or time.monotonic() - record.at > FORCE_WITHIN):
        return f"Say quit {word} first. I force an app to quit only when it did not quit after I asked it to."
    system = _system(ctx)
    if isinstance(system, str):
        return system
    lineage = _lineage(system)
    left: list[Proc] = []
    for pid, start in record.pids:
        proc = read_proc(system.root, pid)
        if proc is None or proc.start != start or proc.state in ENDED:
            continue
        why = _refusal(proc, key, system, lineage)
        if why:
            return f"I will not force {app.label} to quit: {why}."
        left.append(proc)
    ctx.notes["procctl"] = Stopped(key, record.pids, record.at, "force")
    if not left:
        if _app_processes(ctx, key, system.root).mains:
            # Opened again since: that one was never asked to quit.
            return (f"The {app.label} I asked to quit has ended. To stop the one open now, say quit {word} first.")
        return f"{app.label} has already quit."
    ctx.cancel.check()
    sent, problem = _signal_all(system, left, signal.SIGKILL)
    if problem:
        return f"I could not force {app.label} to quit: {problem}."
    still = _wait_gone(system, sent, FORCE_SECONDS, ctx)
    if still:
        return (f"{app.label} is still there after being forced ({_numbers(still)}): it may be waiting for the disk, "
                "and it ends when that finishes.")
    return f"Forced {app.label} to quit: {_numbers(sent)} ended." if sent else f"{app.label} has already quit."


def _verify_ended(arguments: dict[str, str], ctx: Any, said: str, action: str, opened: tuple[str, ...]) -> tuple[bool, str]:
    key = _key(arguments["app"])
    record = ctx.notes.get("procctl")
    if not isinstance(record, Stopped) or record.app != key or record.action != action:
        return False, said
    root = _root(ctx)
    left = [pid for pid, start in record.pids if alive(root, pid, start)]
    if left:
        return False, f"process {', '.join(map(str, left))} still in /proc"
    count = len(record.pids)
    gone = f"{count} process{'es' if count != 1 else ''} gone from /proc" if count else "no process was left to signal"
    if action != "restart":
        return said.startswith(opened), gone
    # Opened again: the window in front is the app's, run by a process of its program that is not one that quit.
    active = ctx.desktop.active_window()
    try:
        pid = int(ctx.desktop.pid(active.id)) if active is not None else 0
    except Exception:
        pid = 0
    proc = read_proc(root, pid) if pid > 0 else None
    fresh = proc is not None and runs_app(proc, key) and all(pid != old for old, _start in record.pids)
    return said.startswith(opened) and fresh, f"{gone}; new process {pid} in front" if fresh else f"{gone}; not reopened"


def verify_stop_app(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return _verify_ended(arguments, ctx, said, "quit", (f"{APPS[_key(arguments['app'])].label} has quit",))


def verify_force_stop_app(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    label = APPS[_key(arguments["app"])].label
    return _verify_ended(arguments, ctx, said, "force", (f"Forced {label} to quit", f"{label} has already quit"))


def verify_restart_app(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return _verify_ended(arguments, ctx, said, "restart", (f"{APPS[_key(arguments['app'])].label} has quit and opened",))


_NAMES = "|".join(re.escape(alias) for alias in sorted((alias for alias, key in _ALIASES.items() if key in STOPPABLE),
                                                        key=len, reverse=True))
_TAIL = r"(?: app| application| program)?"
_BARE = rf"(?:the |my )?(?P<app>{_NAMES})"
_APP = _BARE + _TAIL
# Narrow, anchored phrases with their own verbs: "stop" alone stays the cancel word and "close …" stays a window's.
_PHRASES = (
    ("app_status", re.compile(rf"^is {_APP} (?:responding|not responding|frozen|stuck|hanging|hung|running|still running|"
                              r"working)$")),
    ("stop_app", re.compile(rf"^(?:quit|exit) {_APP}$")),
    ("stop_app", re.compile(rf"^end {_BARE} (?:process|app|application|program)$")),
    ("force_stop_app", re.compile(rf"^force (?:quit|close|stop|exit|kill) {_APP}$")),
    ("force_stop_app", re.compile(rf"^force {_APP} to (?:quit|close|stop)$")),
    ("restart_app", re.compile(rf"^(?:restart|relaunch) {_APP}$")),
)
_TERMINAL = re.compile(r"^(?:quit|exit|restart|relaunch|force (?:quit|close|stop|exit|kill)) (?:the |my )?"
                       r"(?:terminal|xfce terminal|xfce4 terminal)(?: app| window)?$")
_SPOKEN_NUMBER = (r"(?:\d+|(?:(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
                  r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
                  r"hundred|thousand|and) ?)+)")
_BY_NUMBER = re.compile(rf"^(?:kill|quit|end|terminate|force quit|force kill) (?:the )?(?:process|pid|task)"
                        rf"(?: number| id)? {_SPOKEN_NUMBER}$|^(?:kill|terminate) {_SPOKEN_NUMBER}$")
_KILL = re.compile(rf"^kill {_APP}$")


def match(phrase: str) -> Match:
    if _BY_NUMBER.match(phrase):
        return "I do not stop processes by number. Say quit and the name of an app I open, such as quit mousepad."
    if _TERMINAL.match(phrase):
        return "I do not quit terminals: the commands running in them would end too. Close it yourself if you are sure."
    found = _KILL.match(phrase)
    if found:
        word = STOPPABLE[_ALIASES[found.group("app")]][0]
        return f"Say quit {word}. If it does not quit, say force quit {word}."
    for name, pattern in _PHRASES:
        found = pattern.match(phrase)
        if found:
            return name, {"app": STOPPABLE[_ALIASES[found.group("app")]][0]}
    return None


def _app_ok(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"app"} and arguments["app"] in {spoken for spoken, _programs in STOPPABLE.values()}


def _label(arguments: dict[str, str]) -> str:
    return APPS[_key(arguments["app"])].label if _app_ok(arguments) else "the app"


# What ending an app's processes ends besides its unsaved work, said before the approve. The file manager's one
# process ("Thunar --daemon") runs every file manager window and every copy or move they started.
_ENDS = {"files": "every file manager window closes and a copy or move in progress stops"}


def _loss(arguments: dict[str, str], may: str) -> str:
    """What the approve risks: the app's own line in _ENDS, else unsaved work that ``may`` ("may", "will") be lost."""
    return (_ENDS.get(_key(arguments["app"]), "") if _app_ok(arguments) else "") or f"unsaved work in it {may} be lost"


# Agent programs, named as the sessions they are wherever they run below the app (in its terminals, or under VS
# Code's extension host with no terminal: they end with it), with their singular and plural names. Lower case, as
# comm or argv[0].
AGENTS = {"claude": ("a Claude Code session", "Claude Code sessions"), "codex": ("a Codex session", "Codex sessions"),
          "aider": ("an Aider session", "Aider sessions"), "gemini": ("a Gemini session", "Gemini sessions"),
          "opencode": ("an OpenCode session", "OpenCode sessions")}


def _and(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _agent(proc: Proc) -> str:
    """The AGENTS key the process runs, "" for any other program."""
    for name in (proc.comm.casefold(), proc.program.casefold()):
        if name in AGENTS:
            return name
    return ""


def terminal_work(root: Path, mains: tuple[Proc, ...], key: str) -> str:
    """What ending the app also ends besides its unsaved work, said before the approve; "" when nothing.

    - Its terminals: the controlling terminals of the processes below the app's main processes that do not run the
      app's program. A terminal the app holds (VS Code's integrated terminals) closes with it, and what runs there
      gets its hang-up. A program the app started without a terminal (Thunar starting Firefox) keeps running and
      is not counted.
    - Agent sessions (AGENTS) anywhere below it, terminal or not, by kind; an agent started by another agent is that
      session's work, not one more session.

    Only these counts are said, never each program: the approve is bound to this sentence (it is computed again
    when the approve is given), and a build or an agent at work starts and ends programs all the time."""
    children: dict[int, list[int]] = {}
    try:
        listed = [int(entry.name) for entry in root.iterdir() if entry.name.isdigit()]
    except OSError:
        listed = []
    ttys: dict[int, int] = {}
    for pid in listed:
        found = _stat(root, pid)
        if found is None or not found[1][1].isdigit():
            continue
        children.setdefault(int(found[1][1]), []).append(pid)
        tty = found[1][4]
        ttys[pid] = int(tty) if tty.lstrip("-").isdigit() else 0
    terminals: set[int] = set()
    sessions: dict[str, int] = {}
    seen = {main.pid for main in mains}
    # (pid, whether an agent is above it)
    queue = [(pid, False) for pid in seen]
    while queue:
        parent, under_agent = queue.pop()
        for pid in children.get(parent, []):
            if pid in seen:
                continue
            seen.add(pid)
            proc = read_proc(root, pid)
            if proc is None or proc.state in ENDED or runs_app(proc, key):
                queue.append((pid, under_agent))
                continue
            if ttys.get(pid, 0) != 0:
                terminals.add(ttys[pid])
            agent = _agent(proc)
            if agent and not under_agent:
                sessions[agent] = sessions.get(agent, 0) + 1
            queue.append((pid, under_agent or bool(agent)))
    parts = []
    if terminals:
        parts.append("its terminal and what runs in it" if len(terminals) == 1
                     else f"its {len(terminals)} terminals and what runs in them")
    agents = [AGENTS[name][0] if count == 1 else f"{count} {AGENTS[name][1]}"
              for name, count in sorted(sessions.items())]
    if agents:
        parts.append(_and(agents))
    if not parts:
        return ""
    return f"Ending {APPS[key].label} also ends {', and '.join(parts)}."


def _work_preview(force: bool) -> Callable[[dict[str, str], Any], tuple[str, bool]]:
    """The preview of a quit, force quit or restart: the terminals and what runs in them that end with the app.

    Read only from the real /proc with the real desktop, or from a test's process table (as _system decides who may
    be signalled). Said before the approve and computed again when it is given (voice_os.runtime.Runtime.approve):
    a terminal or session that started or ended in between changes it, and the approval no longer holds."""

    def preview(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
        if not _app_ok(arguments) or (getattr(ctx, "proc", None) is None and not _real(ctx)):
            return "", True
        key, root = _key(arguments["app"]), _root(ctx)
        record = getattr(ctx, "notes", {}).get("procctl")
        if force and isinstance(record, Stopped) and record.app == key:
            # A force quit ends only the processes the quit asked to end.
            mains = tuple(proc for proc in (read_proc(root, pid) for pid, _start in record.pids)
                          if proc is not None and (proc.pid, proc.start) in record.pids)
        else:
            mains = _app_processes(ctx, key, root).mains
        return terminal_work(root, mains, key), True

    return preview


PACK = Pack(
    name="process control",
    capabilities=(
        PackCapability(
            name="app_status",
            tier=0,
            arguments=frozenset({"app"}),
            run=run_app_status,
            verify=verify_app_status,
            valid=_app_ok,
            goal=lambda arguments: f"Say whether {_label(arguments)} is responding.",
            timeout_s=PING_SECONDS + SAMPLE_SECONDS + 10.0,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="app",
            expects="Whether the app runs, and how busy it is, is said.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="", reversible="yes",
        ),
        # Read inside "Say approve to ...", so these stay lower case.
        PackCapability(
            name="stop_app",
            tier=2,
            arguments=frozenset({"app"}),
            run=run_stop_app,
            preview=_work_preview(force=False),
            verify=verify_stop_app,
            valid=_app_ok,
            goal=lambda arguments: f"quit {_label(arguments)}; {_loss(arguments, 'may')}",
            timeout_s=STOP_SECONDS + 10.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="app",
            expects="The app's main processes have quit.",
            retry_limit=0,
            effects=frozenset({"signal"}),
            category="desktop-app-control", rollback="launch_application", reversible="partial",
        ),
        PackCapability(
            name="force_stop_app",
            # SIGKILL leaves the app no time to save and ends its terminals' work at once: "approve submit" (S3).
            tier=3,
            arguments=frozenset({"app"}),
            run=run_force_stop_app,
            preview=_work_preview(force=True),
            verify=verify_force_stop_app,
            valid=_app_ok,
            goal=lambda arguments: f"force {_label(arguments)} to quit at once; {_loss(arguments, 'will')}",
            timeout_s=FORCE_SECONDS + 10.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="app",
            expects="The app's main processes are gone.",
            retry_limit=0,
            effects=frozenset({"signal"}),
            category="desktop-app-control", rollback="", reversible="no",
        ),
        PackCapability(
            name="restart_app",
            tier=2,
            arguments=frozenset({"app"}),
            run=run_restart_app,
            preview=_work_preview(force=False),
            verify=verify_restart_app,
            valid=_app_ok,
            goal=lambda arguments: f"quit {_label(arguments)} and open it again; {_loss(arguments, 'may')}",
            timeout_s=STOP_SECONDS + 45.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="app",
            expects="The app's processes quit and it is open again.",
            retry_limit=0,
            effects=frozenset({"pointer", "signal", "spawn"}),
            category="desktop-app-control", rollback="", reversible="partial",
        ),
    ),
    match=match,
    phrases=lambda: ("is firefox responding", "is vs code responding", "is mousepad responding", "quit mousepad",
                     "quit firefox", "force quit mousepad", "force quit firefox", "restart mousepad", "restart firefox"),
    commands=("is <app> responding | quit <app> | force quit <app> (only after quit <app> did not end it) | "
              "restart <app> (apps: mousepad, firefox, vs code, files, task manager)"),
)
