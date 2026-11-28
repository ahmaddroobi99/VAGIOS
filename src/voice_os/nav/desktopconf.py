"""The desktop's settings through its own tools: xfconf-query (XFCE's settings) and gsettings (GSettings on dconf).

Read on this laptop, 2026-11-17 (Xubuntu, XFCE): ``xfconf-query -l`` lists 22 channels. xsettings holds the look
(/Net/ThemeName Kiln, /Net/IconThemeName Papirus-Dark, /Gtk/FontName "Noto Sans 10"), xfwm4 the window frames
(/general/theme), xfce4-notifyd the notifications (/do-not-disturb false, /notify-location top-right),
xfce4-power-manager the display's power (/xfce4-power-manager/dpms-enabled, blank-on-ac) and keyboards the keyboard
(/Default/Numlock). There is no keyboard-layout channel (the layout is the system's: ``setxkbmap -query`` says us), no
night light (XFCE has none, no GNOME colour plugin schema, and neither redshift nor gammastep is installed), and the
backlight is /sys/class/backlight/intel_backlight. gsettings has 161 schemas; org.gnome.desktop.interface
color-scheme ('prefer-dark') is what GTK 4 programs and Firefox read for dark mode.

What may change is the allow-list ALLOWED, in four groups (appearance, keyboard, display power, notifications), each
entry with its type and the values it takes; everything else is refused with its reason (REFUSED). A theme must be
one installed in the theme or icon folders, a number must be inside its range, a choice one of its choices.

Programs run with an argument list, never a shell, each argument taken from the tables here or a value checked here
(never one starting with "-"), in their own session with a time limit and a small environment, tracked by the step's
cancel token so Stop ends them (voice_os.cancel). Only these command shapes are made:

    xfconf-query -c CHANNEL -l -v                            list a channel
    xfconf-query -c CHANNEL -p PROPERTY                      read one
    xfconf-query -c CHANNEL -p PROPERTY -s VALUE             change one that is set
    xfconf-query -c CHANNEL -p PROPERTY -n -t TYPE -s VALUE  set an allowed one that is not set yet
    xfconf-query -c CHANNEL -p PROPERTY -r                   undo of that: back to the default
    gsettings list-recursively SCHEMA | get SCHEMA KEY | set SCHEMA KEY VALUE
    setxkbmap -query            xdg-settings get default-web-browser
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from voice_os.cancel import CancelToken, end_group
from voice_os.nav.spoken import pick, words
from voice_os.authgate import require

# (exit status, output) of one program run; 124 when it ran past its time limit.
Runner = Callable[[tuple[str, ...], float, CancelToken], tuple[int, str]]
PROGRAMS = frozenset({"xfconf-query", "gsettings", "setxkbmap", "xdg-settings"})
READ_SECONDS = 5.0
WRITE_SECONDS = 8.0
MAX_OUTPUT = 256 * 1024
_ENV_KEYS = ("PATH", "HOME", "DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR",
             "XDG_CONFIG_HOME", "XDG_DATA_DIRS", "XDG_DATA_HOME", "XDG_CURRENT_DESKTOP")


def _environment() -> dict[str, str]:
    """The session's bus and display, nothing else: no tokens or keys reach the setting tools."""
    kept = {key: os.environ[key] for key in _ENV_KEYS if key in os.environ}
    kept.setdefault("PATH", "/usr/bin:/bin")
    kept["LC_ALL"] = "C.UTF-8"
    return kept


def run_program(argv: tuple[str, ...], seconds: float, cancel: CancelToken) -> tuple[int, str]:
    """Run one of PROGRAMS as an argument list in its own session; Stop ends it (it is tracked on ``cancel``)."""
    if not argv or argv[0] not in PROGRAMS or any(not isinstance(part, str) or "\x00" in part for part in argv):
        raise ValueError("not a setting tool")
    cancel.check()
    try:
        process = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, start_new_session=True, env=_environment())
    except OSError:
        return 127, ""
    cancel.track(process)
    try:
        output, late = end_group(process, seconds)
    finally:
        cancel.untrack(process)
    cancel.check()
    if late:
        return 124, ""
    return process.returncode or 0, output[:MAX_OUTPUT].decode("utf-8", errors="replace")


@dataclass(frozen=True)
class Setting:
    """One setting Voice OS may change: where it lives, its type, and the values it takes."""

    id: str
    label: str
    group: str
    backend: str
    place: str
    key: str
    kind: str
    xftype: str = ""
    low: int = 0
    high: int = 0
    choices: tuple[tuple[str, str], ...] = ()
    unit: str = ""
    heard: tuple[str, ...] = ()


_XS, _NOTIFY, _POWER, _KEYS, _WM = "xsettings", "xfce4-notifyd", "xfce4-power-manager", "keyboards", "xfwm4"
_PM = "/xfce4-power-manager/"
_IFACE = "org.gnome.desktop.interface"
APPEARANCE, KEYBOARD, DISPLAY_POWER, NOTIFICATIONS = "appearance", "keyboard", "display power", "notifications"

ALLOWED: tuple[Setting, ...] = (
    Setting("theme", "the desktop theme", APPEARANCE, "xfconf", _XS, "/Net/ThemeName", "gtk_theme", "string",
            heard=("desktop theme", "system theme", "gtk theme", "app theme", "application theme")),
    Setting("window_theme", "the window theme", APPEARANCE, "xfconf", _WM, "/general/theme", "xfwm_theme", "string",
            heard=("window theme", "window border theme", "title bar theme")),
    Setting("icon_theme", "the icon theme", APPEARANCE, "xfconf", _XS, "/Net/IconThemeName", "icon_theme", "string",
            heard=("icon theme", "icons")),
    Setting("cursor_theme", "the cursor theme", APPEARANCE, "xfconf", _XS, "/Gtk/CursorThemeName", "cursor_theme",
            "string", heard=("cursor theme", "mouse cursor theme", "pointer theme")),
    Setting("cursor_size", "the cursor size", APPEARANCE, "xfconf", _XS, "/Gtk/CursorThemeSize", "int", "int", 16, 96,
            unit="pixels", heard=("cursor size", "mouse cursor size", "pointer size")),
    Setting("font_size", "the system font size", APPEARANCE, "xfconf", _XS, "/Gtk/FontName", "font_size", "string",
            6, 32, unit="points", heard=("font size", "system font size", "desktop font size")),
    Setting("monospace_font_size", "the fixed width font size", APPEARANCE, "xfconf", _XS, "/Gtk/MonospaceFontName",
            "font_size", "string", 6, 32, unit="points",
            heard=("monospace font size", "mono space font size", "fixed width font size")),
    Setting("event_sounds", "event sounds", APPEARANCE, "xfconf", _XS, "/Net/EnableEventSounds", "bool", "bool",
            heard=("event sounds", "system sounds")),
    Setting("color_scheme", "the color scheme", APPEARANCE, "gsettings", _IFACE, "color-scheme", "enum",
            choices=(("default", "default"), ("prefer-dark", "dark"), ("prefer-light", "light")),
            heard=("color scheme", "colour scheme", "dark mode")),
    Setting("numlock", "num lock at start", KEYBOARD, "xfconf", _KEYS, "/Default/Numlock", "bool", "bool",
            heard=("num lock", "number lock", "numlock")),
    Setting("key_repeat", "key repeat", KEYBOARD, "xfconf", _KEYS, "/Default/KeyRepeat", "bool", "bool",
            heard=("key repeat", "keyboard repeat")),
    Setting("key_repeat_delay", "the key repeat delay", KEYBOARD, "xfconf", _KEYS, "/Default/KeyRepeat/Delay", "int",
            "int", 100, 2000, unit="milliseconds", heard=("key repeat delay", "keyboard repeat delay")),
    Setting("key_repeat_rate", "the key repeat rate", KEYBOARD, "xfconf", _KEYS, "/Default/KeyRepeat/Rate", "int",
            "int", 1, 100, unit="per second", heard=("key repeat rate", "keyboard repeat rate")),
    Setting("display_power", "display power management", DISPLAY_POWER, "xfconf", _POWER, _PM + "dpms-enabled",
            "bool", "bool", heard=("display power management", "display power saving", "monitor power management")),
    Setting("display_sleep", "the display sleep time", DISPLAY_POWER, "xfconf", _POWER, _PM + "dpms-on-ac-sleep",
            "int", "uint", 0, 120, unit="minutes", heard=("display sleep time", "display sleep", "monitor sleep time")),
    Setting("display_off", "the display off time", DISPLAY_POWER, "xfconf", _POWER, _PM + "dpms-on-ac-off", "int",
            "uint", 0, 120, unit="minutes", heard=("display off time", "display off", "monitor off time")),
    Setting("screen_blank", "the screen blank time", DISPLAY_POWER, "xfconf", _POWER, _PM + "blank-on-ac", "int",
            "int", 0, 120, unit="minutes", heard=("screen blank time", "blank screen time", "screen blanking")),
    Setting("presentation_mode", "presentation mode", DISPLAY_POWER, "xfconf", _POWER, _PM + "presentation-mode",
            "bool", "bool", heard=("presentation mode",)),
    Setting("do_not_disturb", "do not disturb", NOTIFICATIONS, "xfconf", _NOTIFY, "/do-not-disturb", "bool", "bool",
            heard=("do not disturb", "notifications silence", "quiet mode")),
    Setting("notification_position", "where notifications show", NOTIFICATIONS, "xfconf", _NOTIFY, "/notify-location",
            "enum", "string", choices=(("top-left", "top left"), ("top-right", "top right"),
                                       ("bottom-left", "bottom left"), ("bottom-right", "bottom right")),
            heard=("notification position", "notification place", "notification corner")),
    Setting("notification_fade", "notification fade out", NOTIFICATIONS, "xfconf", _NOTIFY, "/do-fadeout", "bool",
            "bool", heard=("notification fade out", "notification fade", "notification fading")),
    Setting("notification_timeout", "how long notifications stay", NOTIFICATIONS, "xfconf", _NOTIFY, "/expire-timeout",
            "int", "int", 1, 60, unit="seconds", heard=("notification timeout", "notification time")),
)
BY_ID: dict[str, Setting] = {setting.id: setting for setting in ALLOWED}

# Never changed by voice, with what is said. Checked on the heard name before the allow-list.
REFUSED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<!num )(?<!number )(?<!caps )\b(?:lock|locking|password|passwords|security|secure|screensaver|screen saver|firewall|"
                r"encryption|keyring|login|log in|auto ?login|sudo|root|privacy)\b"),
     "That is a security setting. I never change security settings by voice."),
    (re.compile(r"\b(?:network|networks|wifi|wi fi|wireless|bluetooth|vpn|proxy|ethernet|hotspot|airplane|"
                r"internet|dns|ip)\b"),
     "That is a network setting. I do not change network settings by voice."),
    (re.compile(r"\b(?:power button|lid|suspend|hibernate|hibernation|shut ?down|power off|reboot|restart|"
                r"system sleep|computer sleep|sleep mode|inactivity|critical|battery action)\b"),
     "That decides when the computer sleeps or turns off. I do not change power-off settings by voice."),
    (re.compile(r"\b(?:user|users|account|accounts|group|groups|guest)\b"),
     "That is a user account setting. I do not change accounts by voice."),
    (re.compile(r"\b(?:package|packages|update|updates|upgrade|software|repository|repositories|sources|install)\b"),
     "That is a software and updates setting. I do not change packages or updates by voice."),
    (re.compile(r"\b(?:shortcut|shortcuts|hot ?key|hot ?keys|key ?binding|key ?bindings)\b"),
     "Keyboard shortcuts can start any command, so I do not change them by voice."),
    (re.compile(r"\b(?:default (?:browser|app|apps|application|applications|mail|email|terminal|file manager)|"
                r"preferred applications)\b"),
     "I do not change your default apps by voice; I can say which they are."),
    (re.compile(r"\b(?:brightness|backlight)\b"),
     "The screen brightness is changed through the power manager's administrator helper, so I only read it."),
    (re.compile(r"\b(?:resolution|refresh rate|display layout|monitor layout|scaling|scale|dpi|orientation|"
                r"rotation)\b"),
     "A display mode change could leave the screen unusable, so I do not change it by voice."),
    (re.compile(r"\b(?:keyboard layout|input source|input sources|layout)\b"),
     "A keyboard layout change could leave you unable to type your password, so I only read the layout."),
)
NOT_LISTED = ("That setting is not on the list I may change: the look of the desktop, the keyboard, the display's "
              "power saving and notifications.")


def refusal(heard: str) -> str:
    """Why a named setting is never changed by voice; "" when the name is not one of those."""
    said = words(heard)
    for pattern, reason in REFUSED:
        if pattern.search(said):
            return reason
    return ""


# --- reading ---


@dataclass(frozen=True)
class Reading:
    """A setting's value as its tool printed it: present or not set, and the text ("" when it could not be read)."""

    ok: bool
    present: bool
    value: str
    why: str = ""


def _xfconf_read(channel: str, prop: str, run: Runner, cancel: CancelToken) -> Reading:
    status, output = run(("xfconf-query", "-c", channel, "-p", prop), READ_SECONDS, cancel)
    if status == 0:
        return Reading(True, True, output.rstrip("\n"))
    if status == 1 and "does not exist" in output:
        return Reading(True, False, "")
    return Reading(False, False, "", "xfconf-query did not answer" if status in {124, 127} else "it could not be read")


def gvariant_text(output: str) -> str:
    """gsettings' printed value as plain text: 'Kiln' → Kiln, uint32 500 → 500, true → true."""
    text = output.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return re.sub(r"\\(.)", r"\1", text[1:-1])
    found = re.fullmatch(r"(?:u?int(?:16|32|64)|byte|double) (.+)", text)
    return found.group(1) if found else text


def gvariant(setting: Setting, value: str) -> str:
    """A value as gsettings set takes it: a string quoted with its quotes and backslashes escaped."""
    if setting.kind in {"bool", "int"}:
        return value
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def read(setting: Setting, run: Runner, cancel: CancelToken) -> Reading:
    if setting.backend == "xfconf":
        return _xfconf_read(setting.place, setting.key, run, cancel)
    status, output = run(("gsettings", "get", setting.place, setting.key), READ_SECONDS, cancel)
    if status != 0:
        return Reading(False, False, "", "gsettings did not answer" if status in {124, 127} else "it could not be read")
    return Reading(True, True, gvariant_text(output))


def same(setting: Setting, left: str, right: str) -> bool:
    """Two printed values of one setting are the same value (true and TRUE, 5 and 05)."""
    if setting.kind == "bool":
        return left.strip().casefold() == right.strip().casefold()
    if setting.kind == "int":
        try:
            return int(left.strip()) == int(right.strip())
        except ValueError:
            return False
    return left == right


def list_xfconf(channel: str, run: Runner, cancel: CancelToken) -> list[tuple[str, str]] | str:
    status, output = run(("xfconf-query", "-c", channel, "-l", "-v"), READ_SECONDS, cancel)
    if status != 0:
        return "That channel is not on this desktop." if status == 1 else "xfconf-query did not answer."
    found: list[tuple[str, str]] = []
    for line in output.splitlines():
        prop, _gap, value = line.partition(" ")
        if prop.startswith("/"):
            found.append((prop, value.strip()))
    return found


def list_gsettings(schema: str, run: Runner, cancel: CancelToken) -> list[tuple[str, str]] | str:
    status, output = run(("gsettings", "list-recursively", schema), READ_SECONDS, cancel)
    if status != 0:
        return "That schema is not on this computer." if status == 1 else "gsettings did not answer."
    found: list[tuple[str, str]] = []
    for line in output.splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == schema:
            found.append((parts[1], gvariant_text(parts[2])))
    return found


# Channels and schemas by the names a person gives them: "list the notification settings".
CHANNELS: dict[str, tuple[str, str]] = {
    "appearance": ("xfconf", _XS), "look": ("xfconf", _XS), "theme": ("xfconf", _XS), "x settings": ("xfconf", _XS),
    "window manager": ("xfconf", _WM), "window": ("xfconf", _WM),
    "notification": ("xfconf", _NOTIFY), "notifications": ("xfconf", _NOTIFY),
    "power manager": ("xfconf", _POWER), "power": ("xfconf", _POWER), "display power": ("xfconf", _POWER),
    "keyboard": ("xfconf", _KEYS), "keyboards": ("xfconf", _KEYS),
    "screensaver": ("xfconf", "xfce4-screensaver"), "screen saver": ("xfconf", "xfce4-screensaver"),
    "desktop": ("xfconf", "xfce4-desktop"), "panel": ("xfconf", "xfce4-panel"),
    "file manager": ("xfconf", "thunar"), "terminal": ("xfconf", "xfce4-terminal"),
    "session": ("xfconf", "xfce4-session"), "display": ("xfconf", "displays"), "displays": ("xfconf", "displays"),
    "keyboard shortcut": ("xfconf", "xfce4-keyboard-shortcuts"),
    "keyboard shortcuts": ("xfconf", "xfce4-keyboard-shortcuts"),
    "mouse": ("xfconf", "pointers"), "pointer": ("xfconf", "pointers"), "touchpad": ("xfconf", "pointers"),
    "gnome interface": ("gsettings", _IFACE), "interface": ("gsettings", _IFACE),
    "gnome notification": ("gsettings", "org.gnome.desktop.notifications"),
    "input source": ("gsettings", "org.gnome.desktop.input-sources"),
}


# --- places of installed themes ---


@dataclass(frozen=True)
class Places:
    """Where themes are installed: the home folder's own and the shared data folders (XDG Base Directory)."""

    home: Path
    share: tuple[Path, ...] = field(default=(Path("/usr/local/share"), Path("/usr/share")))

    def themes(self) -> tuple[Path, ...]:
        return (self.home / ".themes", self.home / ".local" / "share" / "themes",
                *(base / "themes" for base in self.share))

    def icons(self) -> tuple[Path, ...]:
        return (self.home / ".icons", self.home / ".local" / "share" / "icons",
                *(base / "icons" for base in self.share))


_THEME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,80}")
_MAX_THEMES = 2000


def _named_dirs(roots: Sequence[Path], wanted: Callable[[Path], bool]) -> list[str]:
    found: dict[str, None] = {}
    for root in roots:
        try:
            entries = sorted(root.iterdir())
        except OSError:
            continue
        for entry in entries[:_MAX_THEMES]:
            try:
                if _THEME.fullmatch(entry.name) and entry.is_dir() and wanted(entry):
                    found.setdefault(entry.name, None)
            except OSError:
                continue
    return list(found)


def installed(kind: str, places: Places) -> list[str]:
    """The installed names a theme setting may take: GTK themes (a gtk-3.0 or gtk-4.0 folder), window themes (an
    xfwm4 folder), icon themes (an index.theme that is not only cursors) and cursor themes (a cursors folder)."""
    if kind == "gtk_theme":
        return _named_dirs(places.themes(), lambda path: (path / "gtk-3.0").is_dir() or (path / "gtk-4.0").is_dir())
    if kind == "xfwm_theme":
        return _named_dirs(places.themes(), lambda path: (path / "xfwm4").is_dir())
    if kind == "icon_theme":
        return _named_dirs(places.icons(), lambda path: (path / "index.theme").is_file()
                           and any(child.is_dir() and child.name != "cursors" for child in path.iterdir()))
    if kind == "cursor_theme":
        return _named_dirs(places.icons(), lambda path: (path / "cursors").is_dir())
    return []


# --- the value asked for ---

_ON = frozenset({"on", "true", "yes", "enabled", "enable", "one"})
_OFF = frozenset({"off", "false", "no", "disabled", "disable", "zero"})
_FONT = re.compile(r"^(?P<family>[A-Za-z0-9][A-Za-z0-9 ._+-]{0,80}?) (?P<size>\d{1,2}(?:\.\d)?)$")


def number_heard(heard: str, unit: str) -> int | None:
    """A whole number from spoken words or digits, its unit dropped: "ten minutes" → 10; "never" for minutes is 0."""
    drop = {"minute", "minutes", "second", "seconds", "millisecond", "milliseconds", "pixel", "pixels", "point",
            "points", "percent", "per", *unit.split()}
    text = " ".join(word for word in words(heard).split() if word not in drop)
    if unit == "minutes" and text in {"never", "off", "zero"}:
        return 0
    if text.isdigit():
        return int(text)
    from voice_os.controls import spoken_number

    return spoken_number(text)


def value_for(setting: Setting, heard: str, current: Reading, places: Places) -> tuple[str, str]:
    """(the value to set, as the tool prints it, "") or ("", what to say): checked against the setting's type."""
    said = words(heard)
    if setting.kind == "bool":
        if said in _ON:
            return "true", ""
        if said in _OFF:
            return "false", ""
        return "", f"{setting.label.capitalize()} is on or off. Say turn it on or turn it off."
    if setting.kind in {"int", "font_size"}:
        font = _FONT.match(current.value) if current.present and setting.kind == "font_size" else None
        given = _FONT.match(heard)
        # A value bound before (the font's own family and a size) is read as it is.
        number = (int(float(given.group("size"))) if given and font and given.group("family") == font.group("family")
                  else number_heard(heard, setting.unit))
        if number is None:
            return "", f"Say a number for {setting.label}."
        if not setting.low <= number <= setting.high:
            unit = f" {setting.unit}" if setting.unit else ""
            return "", f"{setting.label.capitalize()} goes from {setting.low} to {setting.high}{unit}."
        if setting.kind == "int":
            return str(number), ""
        if font is None:
            return "", "I cannot read the font's name, so I did not change its size."
        return f"{font.group('family')} {number}", ""
    if setting.kind == "enum":
        found = pick(heard, [(value, (spoken, value)) for value, spoken in setting.choices], fuzzy=False)
        if found.one is None:
            choices = ", ".join(spoken for _value, spoken in setting.choices)
            return "", f"{setting.label.capitalize()} is one of: {choices}."
        return found.one, ""
    names = installed(setting.kind, places)
    if not names:
        return "", f"I found no installed themes for {setting.label}."
    found_name = pick(heard, [(name, (name,)) for name in names], fuzzy=True)
    if found_name.one is not None:
        return found_name.one, ""
    if found_name.found:
        return "", (f"Several themes match {heard}: {', '.join(found_name.found[:6])}. Say the whole name.")
    return "", f"No installed theme is called {heard}. I see: {', '.join(names[:8])}."


def said_value(setting: Setting, value: str, present: bool = True) -> str:
    """A value as it is said: on or off, a number with its unit, a choice by its spoken name."""
    if not present:
        return "not set"
    if setting.kind == "bool":
        return "on" if value.strip().casefold() == "true" else "off"
    if setting.kind == "int":
        return f"{value} {setting.unit}".strip()
    if setting.kind == "enum":
        return next((spoken for choice, spoken in setting.choices if choice == value), value)
    return value


# --- changing ---


def write(setting: Setting, value: str, present: bool, run: Runner, cancel: CancelToken) -> str:
    """Set the value; "" when the tool said it did, else why not. A value starting with "-" is never passed on."""
    require("file_write", "nav.desktopconf.write")
    if not value or value.startswith("-") or "\n" in value or "\x00" in value:
        return "That value cannot be passed to the setting tool."
    argv: tuple[str, ...]
    if setting.backend == "xfconf":
        head = ("xfconf-query", "-c", setting.place, "-p", setting.key)
        argv = (*head, "-s", value) if present else (*head, "-n", "-t", setting.xftype, "-s", value)
    else:
        argv = ("gsettings", "set", setting.place, setting.key, gvariant(setting, value))
    status, output = run(argv, WRITE_SECONDS, cancel)
    if status == 0:
        return ""
    return "the setting tool did not answer" if status in {124, 127} else "the setting tool refused the value"


def reset(setting: Setting, run: Runner, cancel: CancelToken) -> str:
    """Remove an xfconf property Voice OS set when it was not set before, so the program's default applies again."""
    if setting.backend != "xfconf":
        return "only an XFCE setting can be put back to not set"
    status, _output = run(("xfconf-query", "-c", setting.place, "-p", setting.key, "-r"), WRITE_SECONDS, cancel)
    return "" if status == 0 else "the setting tool did not put it back"


def which(program: str) -> str | None:
    return shutil.which(program)
