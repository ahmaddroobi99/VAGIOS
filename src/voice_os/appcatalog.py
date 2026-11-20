"""Installed apps by name, from their desktop entries: "open calculator", "open gimp", "open libre office writer".

The apps are the ones the application menu offers: the desktop entries (freedesktop.org Desktop Entry
Specification 1.5) in the ``applications`` folder of $XDG_DATA_HOME (~/.local/share) and then of each folder in
$XDG_DATA_DIRS, in that order of precedence, so a user's own entry hides a system entry of the same id. That is
the order gtk-launch looks a desktop id up in (GLib's GDesktopAppInfo), so the entry checked here is the entry
that starts. In this laptop's session the folders are the Xubuntu overrides (/usr/share/xubuntu), the Flatpak
exports, /usr/local/share, /usr/share and the snaps (/var/lib/snapd/desktop), read from the session's
environment on 2026-11-02. Entries that are hidden, NoDisplay, of another desktop (OnlyShowIn/NotShowIn) or
whose TryExec program is missing are not offered, as in the menu; nor are entries whose Exec program is not
installed, which could only fail to start.

A spoken name matches, best first: the entry's Name ("mate calculator"), then its GenericName ("calculator")
or its Name without a vendor word ("libreoffice writer" without "libreoffice" is "writer"), then the program's
own name ("gimp", "atril"), then one of its Keywords ("photo"). Words run together match too ("libre office
writer" is "libreoffice writer"). When several apps match equally well their names are said and nothing starts.

Never started by voice, whatever is installed, each refused with its reason: remote access (AnyDesk, VNC,
Remmina), peer-to-peer file sharing (BitTorrent clients, Syncthing), system and settings tools (Categories
System, Settings or PackageManager: updaters, app stores, disks, firmware, printers, users, the session), disc
burning, terminal emulators other than Voice OS's own terminal, Terminal=true entries (Voice OS never types
into a terminal), entries that ask for administrator rights (pkexec, sudo, gksu), entries that run a shell, an
interpreter or another launcher, also through a wrapper ("nice xterm", "firejail bash") or a Flatpak's --command=,
and entries whose program lives in the home folder (scripts and AppImages put
there by hand, like the launchers on ~/Desktop, which voice_os.desktopitems never runs). The six allowlisted apps
(voice_os.apps) keep their own path: their entries only say which phrase opens them.

An app starts as ``gtk-launch <desktop id>`` and nothing else: no arguments and no files, so the entry's own
Exec line runs exactly as from the menu. A window of that app already open is brought forward instead. The
check is that app's window in front, known by its WM_CLASS (read with xprop, compared whole, as the spec's
StartupWMClass says, or else the program's name or the entry's id): a search by class alone matches parts of
names, and LibreOffice Calc's window would pass for Writer's. A start is refused while memory and swap are both
nearly used up (voice_os.memwatch.launch_headroom).
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.apps import APPS, _default_spawn, _front
from voice_os.memwatch import launch_headroom
from voice_os.packs import Match, Pack, PackCapability

MAX_ENTRIES = 3000
MAX_BYTES = 64 * 1024
MAX_SAID = 5
# Seconds to wait for the app's first window after gtk-launch. An estimate, not measured here: large programs
# (GIMP, LibreOffice) start in seconds to tens of seconds; the allowlisted Firefox gets 30 s (voice_os.apps).
START_SECONDS = 30.0
# MiB a program takes when it starts, for the memory check (voice_os.memwatch). Estimates for these large
# programs, not measured on this laptop; any other program counts as SMALL_MIB.
START_MIB = {"gimp": 400, "libreoffice": 500, "soffice": 500, "kdenlive": 600, "thunderbird": 500,
             "inkscape": 400, "blender": 800, "obs": 400, "krita": 500, "darktable": 500}
SMALL_MIB = 200
# A desktop id as gtk-launch takes it: never an option ("-…"), never a path or a space.
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,200}")
# Exec programs that start the app named by the entry's id, not by their own name.
_PROXIES = frozenset({"flatpak"})


@dataclass(frozen=True)
class Entry:
    """The [Desktop Entry] group of one .desktop file, untranslated keys only."""

    desktop_id: str
    name: str
    generic: str = ""
    keywords: tuple[str, ...] = ()
    categories: frozenset[str] = frozenset()
    exec_line: str = ""
    try_exec: str = ""
    terminal: bool = False
    no_display: bool = False
    hidden: bool = False
    only_show_in: frozenset[str] = frozenset()
    not_show_in: frozenset[str] = frozenset()
    wm_class: str = ""
    kind: str = "Application"

    @property
    def argv(self) -> list[str]:
        """The Exec line's words, field codes (%u, %F, …) left out; [] when it cannot be read."""
        try:
            words = shlex.split(self.exec_line)
        except ValueError:
            return []
        return [word.replace("%%", "%") for word in words if not re.fullmatch(r"%[a-zA-Z]", word)]

    @property
    def program(self) -> str:
        """The program the Exec line starts: the first word that is not ``env`` or a VAR=value."""
        for word in self.argv:
            if word == "env" or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", word):
                continue
            return word
        return ""


def entry_dirs(home: Path, environ: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """The applications folders in gtk-launch's order: $XDG_DATA_HOME, then each of $XDG_DATA_DIRS (spec defaults
    ~/.local/share and /usr/local/share:/usr/share)."""
    env = os.environ if environ is None else environ
    data_home = env.get("XDG_DATA_HOME") or str(home / ".local" / "share")
    data_dirs = env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    found: dict[Path, None] = {}
    for folder in [data_home, *data_dirs.split(":")]:
        if folder.startswith("/"):
            found.setdefault(Path(folder) / "applications", None)
    return tuple(found)


def _flag(value: str) -> bool:
    # GLib's key files, and so gtk-launch, read "1" as true as well: Terminal=1 runs the program in a terminal.
    return value.strip().casefold() in {"true", "1"}


def _list(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(";") if part.strip())


def read_entry(path: Path, desktop_id: str) -> Entry | None:
    """The entry in one file; None when it has no [Desktop Entry] group, no Name, or cannot be read."""
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    fields: dict[str, str] = {}
    group = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1]
            continue
        key, sep, value = line.partition("=")
        # Localized keys (Name[de]) are skipped: the spoken names are the untranslated ones. A key given twice keeps
        # its last value, as GLib's key files do (gtk-launch), so the Exec and Terminal checked are the ones that run.
        if group == "Desktop Entry" and sep and "[" not in key:
            fields[key.strip()] = value.strip()
    if not fields.get("Name"):
        return None
    return Entry(
        desktop_id=desktop_id,
        name=fields["Name"],
        generic=fields.get("GenericName", ""),
        keywords=_list(fields.get("Keywords", "")),
        categories=frozenset(_list(fields.get("Categories", ""))),
        exec_line=fields.get("Exec", ""),
        try_exec=fields.get("TryExec", ""),
        terminal=_flag(fields.get("Terminal", "")),
        no_display=_flag(fields.get("NoDisplay", "")),
        hidden=_flag(fields.get("Hidden", "")),
        only_show_in=frozenset(item.casefold() for item in _list(fields.get("OnlyShowIn", ""))),
        not_show_in=frozenset(item.casefold() for item in _list(fields.get("NotShowIn", ""))),
        wm_class=fields.get("StartupWMClass", ""),
        kind=fields.get("Type", ""),
    )


def _current_desktops() -> frozenset[str]:
    return frozenset(part.casefold() for part in (os.environ.get("XDG_CURRENT_DESKTOP") or "XFCE").split(":") if part)


def _installed(program: str) -> bool:
    if program.startswith("/"):
        return os.access(program, os.X_OK)
    return shutil.which(program) is not None


def shown(entry: Entry, desktops: frozenset[str]) -> bool:
    """True when the application menu would offer the entry here and its program is installed."""
    if entry.kind != "Application" or entry.hidden or entry.no_display or not _ID.fullmatch(entry.desktop_id):
        return False
    if entry.only_show_in and not entry.only_show_in & desktops:
        return False
    if entry.not_show_in & desktops:
        return False
    if entry.try_exec and not _installed(entry.try_exec):
        return False
    return bool(entry.program) and _installed(entry.program)


def load_entries(dirs: tuple[Path, ...], desktops: frozenset[str] | None = None) -> list[Entry]:
    """The apps the menu offers, in precedence order. The id is the path below the folder with "/" read as "-";
    the first file of an id hides the others, even when it is itself hidden (as in GLib)."""
    wanted = _current_desktops() if desktops is None else desktops
    seen: set[str] = set()
    found: list[Entry] = []
    count = 0
    for folder in dirs:
        try:
            paths = sorted(folder.rglob("*.desktop"))
        except OSError:
            continue
        for path in paths:
            count += 1
            if count > MAX_ENTRIES:
                return found
            desktop_id = str(path.relative_to(folder))[: -len(".desktop")].replace("/", "-")
            if desktop_id in seen:
                continue
            seen.add(desktop_id)
            entry = read_entry(path, desktop_id)
            if entry is not None and shown(entry, wanted):
                found.append(entry)
    return found


def spoken(text: str) -> str:
    """A name as it is heard: lower case words, "&" as "and", "+" as "plus", any other mark a space."""
    text = text.replace("&", " and ").replace("+", " plus ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.casefold()).split())


def _forms(text: str) -> set[str]:
    # "LibreOffice" is also heard as "libre office", "HexChat" as "hex chat".
    split = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return {form for form in (spoken(text), spoken(split)) if form}


def _base(program: str) -> str:
    """The program's name without its folder or version: "/snap/bin/kdenlive" → "kdenlive", "gimp-3.2" → "gimp"."""
    return re.sub(r"[-_]?\d+(?:\.\d+)*$", "", Path(program).name)


def _id_name(desktop_id: str) -> str:
    """The app part of an id: the reverse-DNS "org.xfce.ristretto" → "ristretto" ("org.gnome.Rhythmbox3" →
    "Rhythmbox"), the snap "kdenlive_kdenlive" → "kdenlive"; any other id ("display-im7.q16") is itself."""
    parts = desktop_id.split(".")
    if len(parts) >= 3:
        return re.sub(r"\d+$", "", parts[-1]) or parts[-1]
    head, _, tail = desktop_id.partition("_")
    if not tail:
        return desktop_id
    return head if tail == head else tail


# A first word of a Name that names the maker, not the app: "MATE Calculator" is also "calculator".
_VENDORS = frozenset({"gnu", "mate", "xfce", "gnome", "kde", "libreoffice", "mozilla", "microsoft", "google"})


def _names(entry: Entry) -> list[tuple[int, str]]:
    """Every spoken name of the entry with its rank: 0 Name, 1 GenericName, 2 program, 3 keyword."""
    found = [(0, form) for form in _forms(entry.name)]
    found += [(1, form) for form in _forms(entry.generic)]
    words = entry.name.split()
    if len(words) > 1 and words[0].casefold() in _VENDORS:
        found += [(1, form) for form in _forms(" ".join(words[1:]))]
    program = _base(entry.program)
    own = _forms(_id_name(entry.desktop_id)) | (set() if program in _PROXIES else _forms(program))
    found += [(2, form) for form in own]
    found += [(3, form) for keyword in entry.keywords for form in _forms(keyword) if len(form.replace(" ", "")) >= 3]
    return found


_EDGE = frozenset({"the", "a", "an", "my", "app", "application", "program"})


def heard_name(words: str) -> str:
    """The spoken name without "the" in front or "app" behind: "the gimp app" → "gimp"."""
    parts = spoken(words).split()
    while parts and parts[0] in _EDGE:
        parts.pop(0)
    while parts and parts[-1] in _EDGE:
        parts.pop()
    return " ".join(parts)


def rank(entry: Entry, heard: str) -> int | None:
    """How well the entry matches the heard name (0 best), or None."""
    joined = heard.replace(" ", "")
    ranks = [number for number, form in _names(entry) if form == heard or form.replace(" ", "") == joined]
    return min(ranks) if ranks else None


# Never started by voice, said from the spoken name alone before any desktop entry is read, so a name that is
# not installed is not searched for on the web either.
REMOTE = ("That is remote access software: it gives control of this computer to another one. "
          "I never start remote access by voice.")
SHARING = "That shares files peer to peer. I do not start file sharing by voice."
SYSTEM = ("That changes the system. I do not start system or settings tools by voice; "
          "open it from the menu yourself.")
SESSION = "That ends or locks your session, or turns the computer off. I will not do that by voice."
# How a name no installed app has is answered. The actor takes it as a dead end (voice_os.ptt): the words may
# have been a misheard command, as after "I cannot open that.".
NO_SUCH_APP = "There is no app called "
_NEVER = (
    (re.compile(r"\b(?:any ?desk|team ?viewer|remmina|x ?11 ?vnc|(?:tight |tiger |real )?vnc(?: viewer| server)?|"
                r"rust ?desk|no ?machine|krdc|vinagre|parsec|remote desktop|chrome remote desktop)\b"), REMOTE),
    (re.compile(r"\b(?:transmission|q ?bit ?torrent|deluge|k ?torrent|bit ?torrent|u ?torrent|torrents?|"
                r"syncthing|soulseek|nicotine|frostwire|a ?mule)\b"), SHARING),
    (re.compile(r"\b(?:synaptic|g ?parted|software updater|update manager|firmware updater|snap store|app center|"
                r"app store|software center|disks|disk utility|x ?kill|settings|system settings|preferences|"
                r"control (?:center|centre|panel)|package (?:manager|installer)|g ?debi)\b"), SYSTEM),
    (re.compile(r"\b(?:log ?out|log off|shut ?down|power off|reboot|restart the computer|lock screen|"
                r"lock the screen|suspend|hibernate)\b"), SESSION),
)


def never_reason(name: str) -> str:
    """Why a spoken name is never started, from the name alone; "" for any other name."""
    heard = spoken(name)
    for pattern, reason in _NEVER:
        if pattern.search(heard):
            return reason
    return ""


# The six allowlisted apps' programs: their entries only say the phrase that opens them (voice_os.apps).
_ALLOWLISTED = {Path(app.launch[0]).name: key for key, app in APPS.items() if app.launch}
_SAY_APP = {"vscode": "vs code", "task_manager": "task manager"}
_EXO_LAUNCH = {"WebBrowser": "firefox", "FileManager": "files", "TerminalEmulator": "terminal"}
_ADMIN = frozenset({"sudo", "pkexec", "gksu", "gksudo", "kdesu", "kdesudo", "su", "beesu", "doas", "run0", "xdg-su",
                    "su-to-root", "lxsudo", "lxqt-sudo", "gnomesu", "sudo-rs"})
_TERMINALS = frozenset({
    "xterm", "uxterm", "lxterm", "koi8rxterm", "gnome-terminal", "konsole", "tilix", "terminator", "kitty",
    "alacritty", "urxvt", "rxvt", "st", "xfce4-terminal", "mate-terminal", "lxterminal", "qterminal", "sakura",
    "guake", "tilda", "wezterm", "foot", "ghostty", "x-terminal-emulator",
})
# Shells, interpreters and launchers, and the wrappers that start the program named after them ("nice xterm",
# "firejail bash", "systemd-run --user xterm"): whatever they run next is not the entry's own app.
_RUNNERS = frozenset({
    "sh", "bash", "dash", "zsh", "fish", "ksh", "csh", "tcsh", "python", "python3", "perl", "ruby", "node", "nodejs",
    "java", "cautious-launcher", "xdg-open", "gtk-launch", "exo-open", "gio", "xfce4-appfinder", "dbus-send",
    "gdbus", "nohup", "setsid", "wine", "mono", "lua", "php", "tclsh", "wish", "pkexec", "env", "x-www-browser",
    "nice", "ionice", "timeout", "stdbuf", "taskset", "chrt", "time", "xargs", "watch", "script", "busybox", "flock",
    "firejail", "bwrap", "systemd-run", "dbus-launch", "dbus-run-session", "flatpak-spawn", "toolbox", "distrobox",
    "chroot", "unshare", "nsenter", "sg", "strace", "ltrace", "gdb", "valgrind", "xvfb-run", "torsocks", "torify",
    "proxychains", "proxychains4", "prime-run", "optirun", "primusrun", "gamemoderun", "mangohud", "eatmydata",
    "fakeroot", "faketime", "unbuffer", "expect", "parallel", "ssh", "screen", "tmux", "byobu", "rlwrap",
})
_SCRIPT = re.compile(r"\.(?:sh|bash|py|pl|rb|js|tcl|lua|php|appimage)$", re.IGNORECASE)
_SYSTEM_CATEGORIES = frozenset({"System", "Settings", "PackageManager", "SoftwareManagement", "HardwareSettings",
                                "DesktopSettings", "Security", "Monitor"})
_SYSTEM_WORDS = re.compile(r"\b(?:store|updater|updates?|installer|firmware|partition|disks?|log ?out|logout)\b")
_SESSION = frozenset({"xfce4-session-logout", "xkill", "xflock4", "gnome-session-quit", "systemctl", "shutdown",
                      "reboot", "poweroff", "halt", "loginctl", "dm-tool", "light-locker-command"})


def _from_home(entry: Entry, home: Path) -> bool:
    """The Exec program (after its links) lies in the home folder, or the Exec line names the home folder."""
    program = entry.program
    if program.startswith("~") or "$HOME" in entry.exec_line or str(home) in entry.exec_line:
        return True
    found = program if program.startswith("/") else shutil.which(program)
    if not found:
        return False
    where = Path(found).resolve()
    return where == home or home.resolve() in where.parents


def _started(entry: Entry) -> list[str]:
    """The program and each later word of the Exec line as a program's name: a wrapper starts the program named
    after it ("nice xterm" starts xterm), and a Flatpak the one its --command= names ("--command=bash")."""
    argv = entry.argv
    first = argv.index(entry.program) if entry.program in argv else 0
    names: list[str] = []
    for word in argv[first:]:
        if word.startswith("--command="):
            word = word.partition("=")[2]
        names.append(Path(word).name)
    return names


def refusal(entry: Entry, home: Path) -> str:
    """Why this app is never started by voice, or "" when it may start. The first reason that applies is said.

    Terminals, shells, launchers and session programs count anywhere on the Exec line, not only first: a wrapper
    ("nice", "firejail", "systemd-run") or a Flatpak's --command= starts the program named later.
    """
    label = entry.name
    program = Path(entry.program).name
    started = _started(entry)
    words = [Path(word).name for word in entry.argv] + started
    text = spoken(" ".join([entry.name, entry.generic, _id_name(entry.desktop_id), program]))
    if program in _ALLOWLISTED:
        key = _ALLOWLISTED[program]
        return f"{label} opens as {APPS[key].label}: say open {_SAY_APP.get(key, key)}."
    if program == "exo-open" and any(word in _EXO_LAUNCH for word in words):
        return f"Say open {next(_EXO_LAUNCH[word] for word in words if word in _EXO_LAUNCH)}."
    if "RemoteAccess" in entry.categories or _NEVER[0][0].search(text):
        return f"{label} gives remote control of this computer. I never start remote access by voice."
    if "P2P" in entry.categories or _NEVER[1][0].search(text):
        return f"{label} shares files peer to peer. I do not start file sharing by voice."
    if any(word in _ADMIN for word in words) or program.endswith("-pkexec"):
        return f"{label} asks for administrator rights. I never start that by voice."
    if _from_home(entry, home):
        return (f"{label} runs a program from your home folder, like the launchers on your desktop. "
                "I do not start those by voice.")
    if "TerminalEmulator" in entry.categories or any(name in _TERMINALS for name in started):
        return "The only terminal I open is my own: say open terminal. I never type into it."
    if entry.terminal:
        return f"{label} runs in a terminal, and I never type into a terminal."
    if any(name in _SESSION for name in started):
        return f"{label} ends or locks the session. I will not do that by voice."
    if (any(name in _RUNNERS or re.fullmatch(r"python\d*(?:\.\d+)?", name) for name in started)
            or _SCRIPT.search(program)):
        return f"{label} runs other programs or scripts. I do not start it by voice."
    if "DiscBurning" in entry.categories:
        return f"{label} writes to discs. I do not start disk tools by voice."
    if entry.categories & _SYSTEM_CATEGORIES or _NEVER[2][0].search(text) or _SYSTEM_WORDS.search(text):
        return (f"{label} is a system or settings tool. I do not start those by voice; "
                "open it from the menu yourself.")
    return ""


@dataclass(frozen=True)
class Choice:
    """The one app a name means, or what to say instead ("" when nothing installed has that name)."""

    entry: Entry | None
    said: str = ""


def choose(name: str, entries: list[Entry], home: Path) -> Choice:
    heard = heard_name(name)
    if not heard:
        return Choice(None)
    ranked = sorted((number, index, entry) for index, entry in enumerate(entries)
                    if (number := rank(entry, heard)) is not None)
    if not ranked:
        return Choice(None)
    best = ranked[0][0]
    group: list[Entry] = []
    programs: set[tuple[str, str]] = set()
    for number, _index, entry in ranked:
        # The same app twice (a .deb entry and a snap entry): the one of higher precedence stays.
        same = (spoken(entry.name), _base(entry.program))
        if number == best and same not in programs:
            programs.add(same)
            group.append(entry)
    allowed = [entry for entry in group if not refusal(entry, home)]
    if len(allowed) == 1:
        return Choice(allowed[0])
    if allowed:
        names = ", ".join(entry.name for entry in allowed[:MAX_SAID])
        return Choice(None, f"Several apps match {heard}: {names}. Say the whole name.")
    return Choice(None, refusal(group[0], home))


_CLASS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")


def wm_classes(entry: Entry) -> tuple[str, ...]:
    """The WM_CLASS names (instance or class) the app's windows carry: its StartupWMClass when the entry gives one
    (with the id, which snaps use), else the program's name and the entry's id."""
    if entry.wm_class:
        candidates = [entry.wm_class, entry.desktop_id]
    else:
        program = "" if _base(entry.program) in _PROXIES else entry.program
        candidates = [Path(program).name, _base(program), entry.desktop_id, _id_name(entry.desktop_id)]
    seen: dict[str, None] = {}
    for item in candidates:
        if item and _CLASS.fullmatch(item):
            seen.setdefault(item, None)
    return tuple(seen)


def _class_words(desktop: Any, wid: int) -> set[str]:
    try:
        return set(str(desktop.wm_class(wid)).casefold().split())
    except Exception:
        return set()


def _windows(desktop: Any, classes: tuple[str, ...]) -> list[int]:
    """The app's shown windows: found by class, then kept only when a WM_CLASS name is one of ``classes`` whole
    (xdotool's search matches parts: "libreoffice" finds Calc too). Placeholder windows of 100 px or less are
    skipped, as voice_os.apps does."""
    wanted = {cls.casefold() for cls in classes}
    found: list[int] = []
    for cls in classes:
        try:
            ids = list(desktop.windows_by_class(cls))
        except Exception:
            continue
        for wid in ids:
            if wid in found or not _class_words(desktop, wid) & wanted:
                continue
            try:
                _x, _y, width, height = desktop.geometry(wid)
            except Exception:
                continue
            if width > 100 and height > 100:
                found.append(int(wid))
    return found


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def installed(ctx: Any) -> list[Entry]:
    """The apps the menu offers. Tests and field checks give their own folders in ``ctx.application_dirs``."""
    dirs = getattr(ctx, "application_dirs", None)
    return load_entries(tuple(dirs) if dirs is not None else entry_dirs(_home(ctx)))


def launch(entry: Entry, ctx: Any) -> str:
    """Bring the app's window forward, or start it with gtk-launch and wait for its window. Returns what is said."""
    label = entry.name
    ctx.notes.pop("installed_app", None)
    ctx.cancel.check()
    if getattr(ctx, "dry_run", False):
        return f"{label} would be opened."
    classes = wm_classes(entry)
    desktop = ctx.desktop
    found = _windows(desktop, classes)
    if not found:
        need = START_MIB.get(_base(entry.program), SMALL_MIB)
        tight = launch_headroom(_base(entry.program), getattr(ctx, "proc", None) or Path("/proc"), need_mib=need)
        if tight:
            return f"I did not open {label}: {tight}."
        ctx.cancel.check()
        # Not on the cancel token: Stop never ends the app (voice_os.cancel).
        (ctx.spawn or _default_spawn)(("gtk-launch", entry.desktop_id))
        end = time.monotonic() + START_SECONDS
        while not found and time.monotonic() < end:
            ctx.cancel.check()
            time.sleep(0.25)
            found = _windows(desktop, classes)
    if not found:
        return f"{label} did not open."
    ctx.cancel.check()
    wid = _front(desktop, found)
    desktop.activate(wid)
    active = desktop.active_window()
    if active is None or active.id != wid:
        return f"{label} is open but did not take focus."
    ctx.notes["installed_app"] = (entry.desktop_id, wid, classes, label)
    return f"{label} is open."


def run_open_installed_app(arguments: dict[str, str], ctx: Any) -> str:
    name = arguments["name"]
    reason = never_reason(name)
    if reason:
        return reason
    choice = choose(name, installed(ctx), _home(ctx))
    if choice.entry is None:
        return choice.said or f"{NO_SUCH_APP}{heard_name(name) or name} on this computer."
    return launch(choice.entry, ctx)


def verify_launch(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The window run brought forward is the active one, and a WM_CLASS name of it is that app's."""
    noted = ctx.notes.get("installed_app")
    if not isinstance(noted, tuple) or said != f"{noted[3]} is open.":
        return False, said
    desktop_id, wid, classes, _label = noted
    active = ctx.desktop.active_window()
    if active is None or active.id != wid:
        return False, "the app's window is not in front"
    if wid not in _windows(ctx.desktop, classes):
        return False, "the window in front is not that app's"
    return True, f"active {active.title or wid} ({desktop_id})"


_NAME = re.compile(r"[a-z0-9]+(?: [a-z0-9]+){0,3}")


def name_ok(arguments: dict[str, str]) -> bool:
    """One to four plain spoken words: never a path, a desktop id from speech, or an option."""
    return set(arguments) == {"name"} and _NAME.fullmatch(arguments.get("name", "")) is not None


def match(_phrase: str) -> Match:
    # Reached from "open the <name>" and "open <name> app" (voice_os.parse._open_command, through
    # voice_os.webplace.place_command), never by a phrase of its own: older "open" phrases keep their meaning.
    return None


OPEN_INSTALLED_APP = "open_installed_app"
PACK = Pack(
    name="installed apps",
    capabilities=(
        PackCapability(
            name=OPEN_INSTALLED_APP,
            tier=1,
            arguments=frozenset({"name"}),
            run=run_open_installed_app,
            verify=verify_launch,
            valid=name_ok,
            goal=lambda arguments: f"Open the installed app {arguments.get('name', '')}.",
            timeout_s=START_SECONDS + 10,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="app",
            expects="The app's window is in front.",
            retry_limit=0,
            effects=frozenset({"pointer", "spawn"}),
            category="desktop-app-control", rollback="close_window", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("open calculator", "open the calculator"),
    commands="open <installed app by name> (calculator, gimp, libre office writer, document viewer, image viewer)",
)
