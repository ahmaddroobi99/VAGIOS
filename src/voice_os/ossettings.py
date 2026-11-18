"""The desktop's own settings by voice: read any of them, change the few on the allow-list, and put a change back.

Ahmad's words (2026-11-17): "Then any settings on this operating system. I want all of those actions transferred to
this autonomous operating system." This desktop is XFCE, so its settings are xfconf channels (read and written with
xfconf-query); GTK 4 programs and Firefox also read GSettings (gsettings). The tools, the allow-list and the checks
are voice_os.nav.desktopconf; this module is the pack.

Capabilities, each tier fixed here:

- list_os_settings (0): "list the notification settings": every property of the channel (or GSettings schema) a
  plain name means (desktopconf.CHANNELS), the first ones said. Only named channels are read.
- read_os_setting (0): "what is my icon theme", "what is my keyboard layout", "what is my screen brightness", "is
  night light on", "are notifications on", "what is my default browser", "is dark mode on". The brightness is read
  from /sys/class/backlight, the layout from xfconf's keyboard-layout channel or else ``setxkbmap -query``, the
  default browser from ``xdg-settings get default-web-browser`` and its desktop entry's name.
- set_os_setting (2, "approve"): "set the icon theme to papirus light", "turn on do not disturb", "set the screen
  blank time to ten minutes". Only a setting of the allow-list (appearance, keyboard, display power,
  notifications); the value is checked against the setting's type (on/off, a whole number in its range, one of its
  choices, an installed theme); the current value is read and bound before the approval is asked, and the preview
  names it and the new one. The change is written ahead in an undo journal (voice_os.nav.journal), made with the
  setting's own tool, and read back. Security, network, power-off, users, packages, shortcuts, default apps,
  brightness, the display mode and the keyboard layout are refused with a sentence, as is any setting not listed.
- undo_os_setting (2): "undo the system setting": the newest change put back, only while the setting still holds the
  value Voice OS set; one that was not set before is reset to the program's default.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from voice_os.cancel import Cancelled
from voice_os.nav import journal
from voice_os.nav.desktopconf import (
    BY_ID, CHANNELS, NOT_LISTED, Places, Reading, Runner, Setting, list_gsettings, list_xfconf, read, refusal,
    reset, run_program, said_value, same, value_for, write,
)
from voice_os.packs import Match, Pack, PackCapability
from voice_os.paths import STATE

LIST = "list_os_settings"
READ = "read_os_setting"
SET = "set_os_setting"
UNDO = "undo_os_setting"
DONE = "ossettings_done"
RAN = "ossettings_ran"
NEW = "new"
ABSENT = "absent"
MAX_SAID = 12
# Settings that are only read: what they are, and how.
READ_ONLY = frozenset({"keyboard_layout", "brightness", "night_light", "default_browser"})
# On the allow-list for reading, never changed by voice: presentation mode stops the screensaver, so the screen no
# longer locks on its own (review of fb898c3; the design refuses changes to locking).
NOT_BY_VOICE = {"presentation_mode": "Presentation mode keeps the screen from locking on its own, so I do not turn it "
                                     "on or off by voice. Change it in the power manager yourself."}

# --- phrases ---

_READS: dict[str, str] = {}
for _id, _phrases in {
    "theme": ("what is my desktop theme", "what is my system theme", "what is my gtk theme", "what is the desktop theme",
              "which desktop theme am i using", "what is my app theme"),
    "window_theme": ("what is my window theme", "what is the window theme"),
    "icon_theme": ("what is my icon theme", "what is the icon theme", "which icon theme am i using"),
    "cursor_theme": ("what is my cursor theme", "what is the cursor theme"),
    "cursor_size": ("what is my cursor size", "how big is my cursor", "what is the cursor size"),
    "font_size": ("what is my system font", "what is my desktop font", "what is my font", "what is my font size",
                  "what is the system font", "what is my system font size"),
    "monospace_font_size": ("what is my monospace font", "what is my mono space font", "what is my fixed width font"),
    "keyboard_layout": ("what is my keyboard layout", "what is the keyboard layout", "which keyboard layout am i using",
                        "what keyboard layout do i have"),
    "brightness": ("what is my screen brightness", "what is the screen brightness", "how bright is my screen",
                   "how bright is the screen", "what is my brightness"),
    "night_light": ("is night light on", "is the night light on", "is my night light on", "what is my night light",
                    "is night mode on"),
    "do_not_disturb": ("are notifications on", "are my notifications on", "is do not disturb on",
                       "am i on do not disturb", "are notifications muted"),
    "notification_position": ("where do notifications show", "where do my notifications show"),
    "default_browser": ("what is my default browser", "which browser is my default", "what is my default web browser",
                        "which is my default browser"),
    "color_scheme": ("is dark mode on", "what is my color scheme", "what is my colour scheme", "is the dark mode on"),
    "key_repeat": ("is key repeat on",),
    "event_sounds": ("are event sounds on",),
    "display_power": ("is display power management on",),
    "presentation_mode": ("is presentation mode on",),
}.items():
    for _phrase in _phrases:
        _READS[_phrase] = _id

_LIST = re.compile(r"^(?:list|read|show|show me|tell me|what are) (?:all )?(?:of )?(?:the |my )?(?P<channel>[a-z ]{2,40}?)"
                   r" settings$")
_READ_NAMED = re.compile(r"^(?:what is|what's) (?:the |my )?(?P<name>[a-z0-9 ]{2,50}?) setting$")
_SET = re.compile(r"^(?:set|change|make) (?:the |my )?(?P<name>[a-z0-9 ]{2,50}?) (?:to|into) "
                  r"(?P<value>[a-z0-9][a-z0-9 .+-]{0,60})$")
_TURNS = (
    re.compile(r"^turn (?P<onoff>on|off) (?:the |my )?(?P<name>[a-z0-9 ]{2,50})$"),
    re.compile(r"^turn (?:the |my )?(?P<name>[a-z0-9 ]{2,50}?) (?P<onoff>on|off)$"),
    re.compile(r"^(?P<onoff>enable|disable|switch on|switch off) (?:the |my )?(?P<name>[a-z0-9 ]{2,50})$"),
)
_UNDO = frozenset({"undo the system setting", "undo the desktop setting", "undo the last system setting",
                   "undo the last desktop setting", "put the system setting back", "put the desktop setting back",
                   "put back the system setting", "undo the system setting change"})
_ON_WORDS = frozenset({"on", "enable", "switch on"})


def _claimed_name(name: str, *, switch: bool) -> tuple[Setting | None, str] | None:
    """The allowed setting a phrase names, or its refusal; None when the words are not a setting's (another command
    may take them). Matched by words only: a sound-alike would take phrases meant for something else."""
    reason = refusal(name)
    if reason:
        return None, reason
    from voice_os.nav.spoken import pick

    named_setting = re.search(r"\bsettings?$", name) is not None
    name = re.sub(r"\s*\bsettings?$", "", name).strip() or name

    allowed = [setting for setting in BY_ID.values() if not switch or setting.kind == "bool"
               or setting.id == "color_scheme"]
    found = pick(name, [(setting.id, (*setting.heard, setting.label.removeprefix("the "))) for setting in allowed],
                 fuzzy=False)
    if found.one is not None:
        return BY_ID[found.one], ""
    if found.found:
        names = ", ".join(BY_ID[item].label for item in found.found[:5])
        return None, f"Several settings match {name}: {names}. Say the whole name."
    # "set the wallpaper setting to blue": a setting by its own word, not on the list, is refused with why; other
    # words ("set a timer to five") are left for other commands.
    return (None, NOT_LISTED) if named_setting else None


def match(phrase: str) -> Match:
    if phrase in _UNDO:
        return UNDO, {"entry": NEW}
    if phrase in _READS:
        return READ, {"setting": _READS[phrase]}
    found = _LIST.match(phrase)
    if found and found.group("channel") in CHANNELS:
        return LIST, {"channel": found.group("channel")}
    found = _READ_NAMED.match(phrase)
    if found:
        named = _claimed_name(found.group("name"), switch=False)
        if named is not None:
            setting, said = named
            return (READ, {"setting": setting.id}) if setting is not None else None
    found = _SET.match(phrase)
    if found:
        named = _claimed_name(found.group("name"), switch=False)
        if named is not None:
            setting, said = named
            if setting is None:
                return said
            return SET, {"setting": setting.id, "value": " ".join(found.group("value").split()), "seen": NEW}
    for pattern in _TURNS:
        found = pattern.match(phrase)
        if not found:
            continue
        named = _claimed_name(found.group("name"), switch=True)
        if named is None:
            continue
        setting, said = named
        if setting is None:
            return said
        on = found.group("onoff") in _ON_WORDS
        value = ("dark" if on else "default") if setting.id == "color_scheme" else "on" if on else "off"
        return SET, {"setting": setting.id, "value": value, "seen": NEW}
    return None


# --- what the steps read ---


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def _runner(ctx: Any) -> Runner:
    """The setting tools, or the fake a test gives the runtime as ``os_settings_runner``."""
    given = getattr(ctx, "os_settings_runner", None)
    return given if callable(given) else run_program


def _places(ctx: Any) -> Places:
    share = getattr(ctx, "share_dirs", None)
    return Places(_home(ctx)) if share is None else Places(_home(ctx), tuple(Path(item) for item in share))


def _journal(ctx: Any) -> Path:
    return Path(getattr(ctx, "nav_state_dir", None) or STATE / "nav") / "os-settings.jsonl"


def _where(setting: Setting) -> str:
    tool = "xfconf" if setting.backend == "xfconf" else "gsettings"
    return f"{tool} {setting.place} {setting.key}"


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def run_list(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    backend, place = CHANNELS[arguments["channel"]]
    run = _runner(ctx)
    found = list_xfconf(place, run, ctx.cancel) if backend == "xfconf" else list_gsettings(place, run, ctx.cancel)
    if isinstance(found, str):
        return found
    if not found:
        ctx.notes[DONE] = f"{place} has no settings"
        return f"{place} has no settings set."
    said = "; ".join(f"{name} {value if len(value) <= 60 else value[:59] + '…'}".strip()
                     for name, value in found[:MAX_SAID])
    more = f" And {len(found) - MAX_SAID} more." if len(found) > MAX_SAID else ""
    ctx.notes[DONE] = f"{len(found)} settings read from {place}"
    return f"{place} has {len(found)} settings: {said}.{more}"


def _brightness(ctx: Any) -> str:
    root = Path(getattr(ctx, "sys_root", None) or "/sys") / "class" / "backlight"
    try:
        devices = sorted(root.iterdir())
    except OSError:
        devices = []
    for device in devices:
        try:
            level = int((device / "brightness").read_text(encoding="ascii")[:20].strip())
            most = int((device / "max_brightness").read_text(encoding="ascii")[:20].strip())
        except (OSError, ValueError, UnicodeError):
            continue
        if most > 0 and 0 <= level <= most:
            ctx.notes[DONE] = f"{device.name}: {level} of {most}"
            return (f"The screen brightness is {round(100 * level / most)} percent. I only read it: the power manager "
                    "changes it with an administrator helper.")
    return "This computer shows no screen backlight I can read."


def _keyboard_layout(ctx: Any) -> str:
    run = _runner(ctx)
    status, output = run(("xfconf-query", "-c", "keyboard-layout", "-p", "/Default/XkbLayout"), 5.0, ctx.cancel)
    if status == 0 and output.strip():
        ctx.notes[DONE] = "xfconf keyboard-layout /Default/XkbLayout"
        return f"The keyboard layout is {output.strip()}, set in the desktop's keyboard settings."
    status, output = run(("setxkbmap", "-query"), 5.0, ctx.cancel)
    found = re.search(r"^layout:\s*(\S+)", output, re.MULTILINE) if status == 0 else None
    if found is None:
        return "I could not read the keyboard layout."
    variant = re.search(r"^variant:\s*(\S+)", output, re.MULTILINE)
    ctx.notes[DONE] = "setxkbmap -query"
    extra = f", variant {variant.group(1)}" if variant else ""
    return f"The keyboard layout is {found.group(1)}{extra}, the system's own."


def _night_light(ctx: Any) -> str:
    run = _runner(ctx)
    status, output = run(("gsettings", "get", "org.gnome.settings-daemon.plugins.color", "night-light-enabled"), 5.0,
                         ctx.cancel)
    if status == 0 and output.strip() in {"true", "false"}:
        ctx.notes[DONE] = "gsettings night-light-enabled"
        return f"Night light is {'on' if output.strip() == 'true' else 'off'}."
    which = getattr(ctx, "which", None)
    from voice_os.nav.desktopconf import which as find

    programs = [name for name in ("redshift", "gammastep") if (which or find)(name)]
    ctx.notes[DONE] = "night light looked for: gsettings schema, redshift, gammastep"
    if programs:
        return (f"Night light here would be {programs[0]}, a program rather than a setting, so I cannot read whether "
                "it is on.")
    return "This desktop has no night light: XFCE has none, and neither redshift nor gammastep is installed."


_DESKTOP_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,120}\.desktop")


def _default_browser(ctx: Any) -> str:
    status, output = _runner(ctx)(("xdg-settings", "get", "default-web-browser"), 5.0, ctx.cancel)
    desktop_id = output.strip()
    if status != 0 or not _DESKTOP_ID.fullmatch(desktop_id):
        return "I could not read the default browser."
    from voice_os.appcatalog import entry_dirs, read_entry

    name = ""
    for folder in getattr(ctx, "application_dirs", None) or entry_dirs(_home(ctx)):
        entry = read_entry(Path(folder) / desktop_id, desktop_id[: -len(".desktop")])
        if entry is not None:
            name = entry.name
            break
    ctx.notes[DONE] = f"xdg-settings: {desktop_id}"
    return f"Your default browser is {name or desktop_id}" + (f" ({desktop_id})." if name else ".")


def _said_reading(setting: Setting, found: Reading) -> str:
    if setting.id == "do_not_disturb":
        on = found.present and found.value.strip() == "true"
        return f"Do not disturb is {'on: notifications are held' if on else 'off: notifications show'}."
    if setting.id == "color_scheme":
        said = said_value(setting, found.value)
        return f"The color scheme asks apps for {said} ({found.value})."
    if setting.kind == "font_size":
        return f"{_capital(setting.label.replace(' size', ''))} is {found.value}."
    return f"{_capital(setting.label)} is {said_value(setting, found.value)}."


def run_read(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    wanted = arguments["setting"]
    if wanted == "brightness":
        return _brightness(ctx)
    if wanted == "keyboard_layout":
        return _keyboard_layout(ctx)
    if wanted == "night_light":
        return _night_light(ctx)
    if wanted == "default_browser":
        return _default_browser(ctx)
    setting = BY_ID[wanted]
    found = read(setting, _runner(ctx), ctx.cancel)
    if not found.ok:
        return f"I could not read {setting.label}: {found.why}."
    ctx.notes[DONE] = f"{_where(setting)} read"
    if not found.present:
        return f"{_capital(setting.label)} is not set, so the program's default applies."
    return _said_reading(setting, found)


def verify_read(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE)
    return (True, done) if isinstance(done, str) else (False, said)


# --- changing one ---


def _seen(found: Reading) -> str:
    """What the setting held when the change was planned, as a short digest ("absent" when it was not set)."""
    return ABSENT if not found.present else hashlib.sha256(found.value.encode("utf-8")).hexdigest()[:16]


def _planned(arguments: dict[str, str], ctx: Any) -> tuple[Setting, Reading, str] | str:
    """The setting, what it holds now, and the checked new value; or what to say instead."""
    setting = BY_ID[arguments["setting"]]
    if setting.id in NOT_BY_VOICE:
        return NOT_BY_VOICE[setting.id]
    found = read(setting, _runner(ctx), ctx.cancel)
    if not found.ok:
        return f"I could not read {setting.label}, so I changed nothing: {found.why}."
    value, problem = value_for(setting, arguments["value"], found, _places(ctx))
    if problem:
        return problem
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,80}", value):
        return "That value cannot be set by voice."
    return setting, found, value


def bind_set(arguments: dict[str, str], ctx: Any) -> str:
    """The value as the setting's tool takes it and a digest of the current one, bound before the approval."""
    planned = _planned(arguments, ctx)
    if isinstance(planned, str):
        return planned
    setting, found, value = planned
    if found.present and same(setting, found.value, value):
        return f"{_capital(setting.label)} is already {said_value(setting, value)}."
    arguments["value"] = value
    arguments["seen"] = _seen(found)
    return ""


def preview_set(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    planned = _planned(arguments, ctx)
    if isinstance(planned, str):
        return planned, False
    setting, found, value = planned
    if _seen(found) != arguments.get("seen") or value != arguments["value"]:
        return f"{_capital(setting.label)} changed since I read it, so I changed nothing. Say it again.", False
    return (f"{_capital(setting.label)} ({_where(setting)}) changes from {said_value(setting, found.value, found.present)}"
            f" to {said_value(setting, value)}. Say undo the system setting to put it back.", True)


def _looking_only(ctx: Any) -> bool:
    from voice_os.policy import keeps

    return not keeps(ctx)


def run_set(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    planned = _planned(arguments, ctx)
    if isinstance(planned, str):
        return planned
    setting, found, value = planned
    if _seen(found) != arguments["seen"] or value != arguments["value"]:
        return f"{_capital(setting.label)} changed after you were asked, so I changed nothing. Say it again."
    if _looking_only(ctx):
        return f"I would set {setting.label} to {said_value(setting, value)}."
    run = _runner(ctx)
    folder = _journal(ctx)
    entry_id = journal.new_id()
    journal.append(folder, "intent", entry_id, setting=setting.id, backend=setting.backend, place=setting.place,
                   key=setting.key, old_present=found.present, old=found.value if found.present else None, new=value)
    # Stop part way leaves the intent with no outcome: the change may have happened, and undo says so.
    problem = write(setting, value, found.present, run, ctx.cancel)
    back = read(setting, run, ctx.cancel)
    good = back.ok and back.present and same(setting, back.value, value)
    if not good:
        # Review of fb898c3: a tool that timed out may still have applied the value. Only a read-back that shows the
        # old value proves nothing changed; anything else leaves the intent open, which undo reports and never
        # guesses at.
        unchanged = back.ok and back.present == found.present and (
            not found.present or same(setting, back.value, found.value))
        if unchanged:
            journal.append(folder, "failed", entry_id, why=problem or "read back shows the old value")
            return f"I changed nothing: {problem or 'reading it back showed the old value'}."
        return (f"{_capital(setting.label)} may have changed ({problem or 'reading it back showed neither value'}). "
                "Look at it in the settings before you change it again; undo will not put back a change it cannot "
                "be sure of.")
    journal.append(folder, "done", entry_id)
    ctx.notes[RAN] = {"setting": setting.id, "present": True, "value": value}
    return (f"{_capital(setting.label)} is now {said_value(setting, value)}; it was "
            f"{said_value(setting, found.value, found.present)}. Say undo the system setting to put it back.")


def verify_change(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The setting, read again with its own tool, holds what the step set (or, after an undo, what it held)."""
    ran = ctx.notes.get(RAN)
    if not isinstance(ran, dict) or ran.get("setting") not in BY_ID:
        return False, said
    setting = BY_ID[ran["setting"]]
    back = read(setting, _runner(ctx), ctx.cancel)
    if not back.ok:
        return False, f"{_where(setting)} could not be read back"
    if ran["present"]:
        good = back.present and same(setting, back.value, str(ran["value"]))
    else:
        good = not back.present
    return good, f"{_where(setting)} reads {back.value if back.present else 'not set'}"


# --- undo ---


def _undo_planned(arguments: dict[str, str], ctx: Any) -> tuple[journal.Entry, Setting, Reading] | str:
    path = _journal(ctx)
    entry = journal.latest(path) if arguments["entry"] == NEW else next(
        (item for item in reversed(journal.entries(path)) if item.id == arguments["entry"]), None)
    if entry is None or entry.state == "undone":
        return "There is no system setting change to put back."
    record = entry.record
    setting = BY_ID.get(str(record.get("setting")))
    if setting is None or (record.get("place"), record.get("key")) != (setting.place, setting.key):
        return "The last system setting change cannot be read, so I put nothing back."
    if entry.state == "intent":
        return (f"The last change of {setting.label} may not have finished when Voice OS stopped. Look at it in the "
                "settings yourself; I put nothing back.")
    old = record.get("old")
    if record.get("old_present") and (not isinstance(old, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,80}",
                                                                                     old)):
        return f"The old value of {setting.label} cannot be set back by voice."
    now = read(setting, _runner(ctx), ctx.cancel)
    if not now.ok:
        return f"I could not read {setting.label}, so I put nothing back."
    if not now.present or not same(setting, now.value, str(record.get("new"))):
        return f"{_capital(setting.label)} changed since I set it, so I put nothing back."
    return entry, setting, now


def bind_undo(arguments: dict[str, str], ctx: Any) -> str:
    planned = _undo_planned(arguments, ctx)
    if isinstance(planned, str):
        return planned
    arguments["entry"] = planned[0].id
    return ""


def _old(entry: journal.Entry, setting: Setting) -> str:
    return said_value(setting, str(entry.record.get("old") or ""), bool(entry.record.get("old_present")))


def preview_undo(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    planned = _undo_planned(arguments, ctx)
    if isinstance(planned, str):
        return planned, False
    entry, setting, now = planned
    return (f"{_capital(setting.label)} ({_where(setting)}) goes back from {said_value(setting, now.value)} to "
            f"{_old(entry, setting)}.", True)


def run_undo(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    planned = _undo_planned(arguments, ctx)
    if isinstance(planned, str):
        return planned
    entry, setting, _now = planned
    if entry.id != arguments["entry"]:
        return "The newest system setting change is another one than you were asked about, so I put nothing back."
    if _looking_only(ctx):
        return f"I would put {setting.label} back to {_old(entry, setting)}."
    run = _runner(ctx)
    was_set = bool(entry.record.get("old_present"))
    old = str(entry.record.get("old") or "")
    try:
        problem = write(setting, old, True, run, ctx.cancel) if was_set else reset(setting, run, ctx.cancel)
    except Cancelled:
        raise
    if problem:
        return f"I put nothing back: {problem}."
    back = read(setting, run, ctx.cancel)
    good = back.ok and (back.present and same(setting, back.value, old) if was_set else not back.present)
    if not good:
        return f"I put {setting.label} back, but reading it did not show {_old(entry, setting)}."
    journal.append(_journal(ctx), "undone", entry.id)
    ctx.notes[RAN] = {"setting": setting.id, "present": was_set, "value": old}
    return f"{_capital(setting.label)} is back to {_old(entry, setting)}."


# --- argument checks ---

_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,80}")
_SEEN = re.compile(r"new|absent|[0-9a-f]{16}")
_ENTRY = re.compile(r"new|[0-9a-f]{12}")


def _valid_set(arguments: dict[str, str]) -> bool:
    return (set(arguments) == {"setting", "value", "seen"} and arguments["setting"] in BY_ID
            and _VALUE.fullmatch(arguments["value"]) is not None and _SEEN.fullmatch(arguments["seen"]) is not None)


def _label(arguments: dict[str, str]) -> str:
    setting = BY_ID.get(arguments.get("setting", ""))
    return setting.label if setting is not None else arguments.get("setting", "").replace("_", " ")


PACK = Pack(
    name="desktop settings",
    capabilities=(
        PackCapability(
            name=LIST, tier=0, arguments=frozenset({"channel"}), run=run_list, verify=verify_read,
            valid=lambda arguments: set(arguments) == {"channel"} and arguments["channel"] in CHANNELS,
            goal=lambda arguments: f"List the {arguments.get('channel', '')} settings.", timeout_s=15.0,
            idempotent=True, verify_level="self_reported", method="subprocess", target_kind="none",
            expects="The {channel} settings are said.", effects=frozenset(), category="system-configuration", rollback="", reversible="yes",
            retry_limit=0, private=True,
        ),
        PackCapability(
            name=READ, tier=0, arguments=frozenset({"setting"}), run=run_read, verify=verify_read,
            valid=lambda arguments: set(arguments) == {"setting"} and (arguments["setting"] in BY_ID
                                                                       or arguments["setting"] in READ_ONLY),
            goal=lambda arguments: f"Say {_label(arguments)}.", timeout_s=15.0, idempotent=True,
            verify_level="self_reported", method="subprocess", target_kind="none",
            expects="The value of {setting} is said.", effects=frozenset(), category="system-configuration", rollback="", reversible="yes",
            retry_limit=0,
        ),
        PackCapability(
            name=SET, tier=2, arguments=frozenset({"setting", "value", "seen"}), run=run_set, verify=verify_change,
            valid=_valid_set, goal=lambda arguments: f"set {_label(arguments)} to {arguments.get('value', '')}",
            timeout_s=30.0, idempotent=False, verify_level="effect", method="subprocess", target_kind="none",
            expects="The desktop setting {setting}, read back with its own tool, holds the new value.", effects=frozenset({"spawn", "file_write"}), category="system-configuration", rollback=UNDO, reversible="yes",
            retry_limit=0,
            bind=bind_set, preview=preview_set,
        ),
        PackCapability(
            name=UNDO, tier=2, arguments=frozenset({"entry"}), run=run_undo, verify=verify_change,
            valid=lambda arguments: set(arguments) == {"entry"} and _ENTRY.fullmatch(arguments["entry"]) is not None,
            goal=lambda arguments: "put the last system setting change back", timeout_s=30.0, idempotent=False,
            verify_level="effect", method="subprocess", target_kind="none",
            expects="The last desktop setting changed by voice, read back, holds its value from before.",
            effects=frozenset({"spawn", "file_write"}), category="recovery-rollback", rollback=SET, reversible="yes",
            retry_limit=0, bind=bind_undo, preview=preview_undo,
        ),
    ),
    match=match,
    phrases=lambda: ("list the notification settings", "list the appearance settings", "what is my desktop theme",
                     "what is my icon theme", "what is my keyboard layout", "what is my screen brightness",
                     "is night light on", "are notifications on", "what is my default browser", "is dark mode on",
                     "turn on do not disturb", "turn off do not disturb", "turn on dark mode",
                     "set the cursor size to thirty two", "set the key repeat delay to five hundred",
                     "undo the system setting", "put the system setting back"),
    commands=("list the <appearance|notification|power manager|keyboard|window manager> settings | what is my "
              "<desktop theme|icon theme|system font|keyboard layout|screen brightness|default browser> | is night "
              "light on | are notifications on | set the <icon theme|cursor size|key repeat delay|screen blank time> "
              "to <value> | turn on <do not disturb|dark mode|key repeat|presentation mode> | turn off <do not "
              "disturb|dark mode|key repeat|presentation mode> | undo the system setting"),
)
