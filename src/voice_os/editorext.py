"""The editor's extensions by their properties, and an editor setting changed: VS Code and its forks by voice.

Ahmad's words (2026-11-17): "VS Code and the coding agent, then extensions, then traverse each extension by its
properties. Then any settings." The extensions are read from their manifests (voice_os.nav.manifests: every
manifest is untrusted data, checked for kind and size); nothing is installed, enabled or run here.

Capabilities, each tier fixed here:

- list_editor_extensions (0): "list my editor extensions": the person's extensions, numbered, so "describe extension
  number three" names one.
- describe_editor_extension (0): "describe extension pylance": publisher, version, description, categories, when it
  starts (its activation events), and how many commands, settings, keybindings, languages and views it adds.
- editor_extension_settings (0): "show the settings of extension pylance": each setting it declares (type, choices,
  default) with the value in the person's settings.json, numbered.
- editor_extension_commands (0): "show the commands of extension git lens".
- read_editor_setting (0): "what is the editor setting type checking mode".
- open_extension_page (1): "show the page of extension pylance": VS Code shows the extension's page. It runs
  ``code --open-url vscode:extension/<id>``, the link VS Code's own extension view handles (read in VS Code 1.143's
  workbench: handleURL takes a path ``extension/<id>`` and opens that installed extension's page), so nothing is
  typed. Only an extension VS Code lists as installed in its default profile, or one built in, is opened: for any
  other id VS Code would look it up online. The check, as voice_os.editor's: a VS Code window whose title is
  "Extension: <its name>" comes to the front.
- open_editor_settings (1): "show the editor settings": Ctrl+Comma into the VS Code window in use (named when the
  step starts, brought to the front, never when keybindings.json binds that key elsewhere), checked by its title
  becoming "Settings".
- set_editor_setting (2, "approve"): "set editor setting type checking mode to strict". The setting must be declared
  by an extension (core VS Code settings have no manifest to check against), the value must fit its declared type,
  range or choices, and only on/off, numbers and named choices are set by voice: never free text, lists or objects,
  and never a setting about security, credentials, programs to run, paths or what is sent off the computer. The
  preview names the exact key, the old and the new value. settings.json must be plain JSON
  (voice_os.nav.jsonsettings: a file with comments is refused, never rewritten); the file's digest is bound before
  the approval is asked, so a file that changed since is not written. The old bytes are kept under state/nav, the
  change is written ahead in a journal (voice_os.nav.journal), the file is replaced in one step, and read back.
- undo_editor_setting (2): "undo the editor setting": the newest change put back, only while the setting still holds
  the value Voice OS set; the exact old file when nothing else changed in it since, else that one key.

A name is matched by voice_os.nav.spoken (exact, then a run of words, then sounding alike); several equally good
extensions are said, numbered, and the person picks one by its number.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.cancel import Cancelled
from voice_os.nav import journal, jsonsettings
from voice_os.nav.manifests import (
    EDITORS, KEY, Declared, Extension, Inventory, clean, declared_settings, inventory, scalar, settings_path,
)
from voice_os.nav.spoken import chosen_number, pick, words
from voice_os.options import Option, OptionSet
from voice_os.packs import Match, Pack, PackCapability
from voice_os.paths import STATE, write_private

LIST = "list_editor_extensions"
DESCRIBE = "describe_editor_extension"
SETTINGS = "editor_extension_settings"
COMMANDS = "editor_extension_commands"
READ = "read_editor_setting"
OPEN_PAGE = "open_extension_page"
OPEN_SETTINGS = "open_editor_settings"
SET = "set_editor_setting"
UNDO = "undo_editor_setting"

KIND = "editor extension"
KIND_SETTING = "editor setting"
NOTE = "editorext_options"
SETTINGS_NOTE = "editorext_settings"
DONE = "editorext_done"
RAN = "editorext_ran"
NEW = "new"
MAX_SAID = 12
MAX_SETTINGS_SAID = 8
# Seconds to wait for VS Code to show a page, and for its title after Ctrl+Comma. Tests shorten them.
PAGE_SECONDS = 20.0
KEY_SECONDS = 3.0
POLL = 0.25

# --- phrases ---

_NAME = r"(?P<name>[a-z0-9][a-z0-9 .'+-]{0,60}?)"
_SKEY = r"(?P<key>[a-z0-9][a-z0-9 .'_-]{0,90}?)"
_VALUE = r"(?P<value>[a-z0-9][a-z0-9 .'-]{0,60}?)"
_WHO = r"(?P<editor>editor|vs code|visual studio code|cursor|codium|vs codium|code oss)"
_EXT = r"(?:the )?(?:editor |vs code )?extension"
_EDITOR_WORDS = {"editor": "code", "vs code": "code", "visual studio code": "code", "code": "code",
                 "cursor": "cursor", "codium": "oss", "vs codium": "oss", "code oss": "oss"}

_LISTS = (
    re.compile(r"^(?:list|read|name|show) (?:me )?(?:all )?(?:of )?(?:my|the) (?P<editor>editor|vs code|cursor|"
               r"codium|code oss) extensions$"),
    re.compile(r"^(?:which|what) (?P<editor>editor|vs code|cursor|codium) extensions (?:do i have|are installed|"
               r"have i got)$"),
    re.compile(r"^how many (?P<editor>editor|vs code|cursor|codium) extensions do i have$"),
)
_ABOUT = (
    (DESCRIBE, re.compile(rf"^(?:describe|explain) {_EXT} {_NAME}$")),
    (DESCRIBE, re.compile(rf"^(?:describe|explain) the {_NAME} (?:editor |vs code )?extension$")),
    (DESCRIBE, re.compile(rf"^tell me about {_EXT} {_NAME}$")),
    (DESCRIBE, re.compile(rf"^tell me about the {_NAME} (?:editor |vs code )?extension$")),
    (DESCRIBE, re.compile(rf"^what does {_EXT} {_NAME} do$")),
    (DESCRIBE, re.compile(rf"^what does the {_NAME} extension do$")),
    (SETTINGS, re.compile(rf"^(?:show|list|read) (?:me )?the settings of {_EXT} {_NAME}$")),
    (SETTINGS, re.compile(rf"^(?:show|list|read) (?:me )?the settings of the {_NAME} extension$")),
    (SETTINGS, re.compile(rf"^(?:show|list|read) (?:me )?the {_NAME} extension settings$")),
    (SETTINGS, re.compile(rf"^what settings does {_EXT} {_NAME} have$")),
    (SETTINGS, re.compile(rf"^what settings does the {_NAME} extension have$")),
    (COMMANDS, re.compile(rf"^(?:show|list|read) (?:me )?the commands of {_EXT} {_NAME}$")),
    (COMMANDS, re.compile(rf"^(?:show|list|read) (?:me )?the commands of the {_NAME} extension$")),
    (COMMANDS, re.compile(rf"^(?:show|list|read) (?:me )?the {_NAME} extension commands$")),
    (COMMANDS, re.compile(rf"^what commands does {_EXT} {_NAME} have$")),
    (COMMANDS, re.compile(rf"^what commands does the {_NAME} extension have$")),
    (OPEN_PAGE, re.compile(rf"^show (?:me )?the page of {_EXT} {_NAME}$")),
    (OPEN_PAGE, re.compile(rf"^show (?:me )?the page of the {_NAME} extension$")),
    (OPEN_PAGE, re.compile(rf"^show (?:me )?the {_NAME} extension page$")),
)
_READS = (
    re.compile(rf"^(?:what is|what's|read|read me|tell me) (?:the |my )?{_WHO} setting {_SKEY}$"),
)
_SETS = (
    re.compile(rf"^(?:set|change|make) (?:the |my )?{_WHO} setting {_SKEY} (?:to|into) {_VALUE}$"),
)
_TURNS = (
    re.compile(rf"^turn (?P<onoff>on|off) (?:the |my )?{_WHO} setting {_SKEY}$"),
    re.compile(rf"^turn (?:the |my )?{_WHO} setting {_SKEY} (?P<onoff>on|off)$"),
    re.compile(rf"^(?P<onoff>enable|disable) (?:the |my )?{_WHO} setting {_SKEY}$"),
)
_OPEN_SETTINGS = frozenset({"show the editor settings", "show me the editor settings", "show the vs code settings",
                            "show vs code settings", "show me the vs code settings", "show the settings editor",
                            "show the settings page in vs code"})
_UNDO = frozenset({"undo the editor setting", "undo the last editor setting", "undo the editor setting change",
                   "put the editor setting back", "put back the editor setting", "undo the vs code setting",
                   "put the vs code setting back"})


def match(phrase: str) -> Match:
    if phrase in _OPEN_SETTINGS:
        return OPEN_SETTINGS, {"editor": "code"}
    if phrase in _UNDO:
        return UNDO, {"entry": NEW}
    for pattern in _LISTS:
        found = pattern.match(phrase)
        if found:
            return LIST, {"editor": _EDITOR_WORDS[found.group("editor")]}
    for name, pattern in _ABOUT:
        found = pattern.match(phrase)
        if found:
            heard = " ".join(found.group("name").split())
            return name, {"editor": "code", "name": heard}
    for pattern in _READS:
        found = pattern.match(phrase)
        if found:
            return READ, {"editor": _EDITOR_WORDS[found.group("editor")], "key": " ".join(found.group("key").split())}
    for pattern in _SETS:
        found = pattern.match(phrase)
        if found:
            return SET, {"editor": _EDITOR_WORDS[found.group("editor")], "key": " ".join(found.group("key").split()),
                         "value": " ".join(found.group("value").split()), "digest": NEW}
    for pattern in _TURNS:
        found = pattern.match(phrase)
        if found:
            value = "on" if found.group("onoff") in {"on", "enable"} else "off"
            return SET, {"editor": _EDITOR_WORDS[found.group("editor")], "key": " ".join(found.group("key").split()),
                         "value": value, "digest": NEW}
    return None


# --- what the steps read ---


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def _state(ctx: Any) -> Path:
    """state/nav, or the folder a test gives the runtime as ``nav_state_dir``."""
    return Path(getattr(ctx, "nav_state_dir", None) or STATE / "nav")


def _journal(ctx: Any) -> Path:
    return _state(ctx) / "editor-settings.jsonl"


def _inventory(ctx: Any, editor: str) -> Inventory:
    builtin = getattr(ctx, "editor_builtin_dirs", None)
    return inventory(_home(ctx), EDITORS[editor], None if builtin is None else [Path(item) for item in builtin])


def settings_file(arguments: dict[str, str], ctx: Any) -> Path:
    """The settings.json a step writes: its editor's, or the one the change being undone wrote."""
    editor = arguments.get("editor")
    if editor is None:
        entry = _entry(ctx, arguments.get("entry", NEW))
        editor = str(entry.record.get("editor", "code")) if entry is not None else "code"
    return settings_path(_home(ctx), EDITORS.get(editor, EDITORS["code"]))


def _forms(extension: Extension) -> tuple[str, ...]:
    """The names an extension is heard by: its display name, that name before a dash or colon, its package name
    (without a leading "vscode-"), its publisher and name, its id."""
    short = re.split(r"\s+[-—–:|(]\s*|\s*[—–]\s*", extension.display_name)[0]
    trimmed = re.sub(r"^(?:vscode|vs-code|code)[-_.]", "", extension.name)
    return (extension.display_name, short, extension.name, trimmed, f"{extension.publisher} {extension.name}",
            extension.id)


def _publisher(extension: Extension) -> str:
    return extension.publisher_name or extension.publisher


def _options(found: list[Extension], editor: str) -> OptionSet:
    options = tuple(Option(number, extension.display_name, extension.description, extension.id, "extension",
                           publisher=_publisher(extension))
                    for number, extension in enumerate(found, start=1))
    return OptionSet(0, "", f"your {EDITORS[editor].label} extensions", KIND, "extensions", editor, options)


def resolve(arguments: dict[str, str], ctx: Any, verb: str) -> Extension | str:
    """The one extension the heard name means, or what to say: "number two" is the second one just said, several
    equally good matches are said numbered (and kept, so the next "number two" picks one)."""
    editor = arguments["editor"]
    label = EDITORS[editor].label
    found = _inventory(ctx, editor)
    every = {extension.id: extension for extension in found.every()}
    heard = arguments["name"]
    number = chosen_number(heard)
    if number is not None:
        shown = ctx.notes.get(NOTE)
        if not (isinstance(shown, OptionSet) and shown.kind == KIND and shown.list_name == editor and shown.fresh()):
            return f"Say list my editor extensions first, then {verb} number {number}."
        option = shown.by_number(number)
        if option is None or option.raw not in every:
            return f"There is no number {number} in the extensions I said."
        return every[option.raw]
    picked = pick(heard, [(extension.id, _forms(extension)) for extension in every.values()])
    if picked.one is not None:
        return every[picked.one]
    if picked.found:
        several = [every[identity] for identity in picked.found]
        ctx.notes[NOTE] = _options(several, editor)
        said = "; ".join(f"{number}, {extension.display_name} by {_publisher(extension)}"
                         for number, extension in enumerate(several[:MAX_SAID], start=1))
        return f"Several {label} extensions match {heard}: {said}. Say {verb} number one, or the whole name."
    return f"I found no {label} extension called {heard}. Say list my editor extensions to hear them."


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def run_list(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    editor = EDITORS[arguments["editor"]]
    found = _inventory(ctx, editor.key)
    if not found.extensions:
        return f"I found no {editor.label} extensions in your home folder's {editor.extensions}."
    ctx.notes[NOTE] = _options(list(found.extensions), editor.key)
    shown = found.extensions[:MAX_SAID]
    names = "; ".join(f"{number}, {extension.display_name}" for number, extension in enumerate(shown, start=1))
    more = f" And {len(found.extensions) - len(shown)} more." if len(found.extensions) > len(shown) else ""
    left = len(found.skipped)
    skipped = f" {_counted(left, 'older or unreadable folder')} left out." if left else ""
    ctx.notes[DONE] = f"{len(found.extensions)} extensions read from {editor.extensions}"
    return (f"You have {_counted(len(found.extensions), editor.label + ' extension')}: {names}.{more}{skipped} "
            "Say describe extension, and a name or a number.")


def _activation(events: tuple[str, ...]) -> str:
    if not events:
        return "It starts when one of its contributions is used."
    if "*" in events:
        return "It starts with the editor."
    shown = list(events[:3])
    more = f" and {len(events) - 3} more" if len(events) > 3 else ""
    return f"It starts on {_join(shown)}{more}."


def run_describe(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    extension = resolve(arguments, ctx, "describe extension")
    if isinstance(extension, str):
        return extension
    head = f"{extension.display_name} {extension.version}".strip() + f", by {_publisher(extension)}"
    if extension.builtin:
        head += ", built into the editor"
    parts = [head + "."]
    if extension.description:
        parts.append(extension.description.rstrip(".") + ".")
    if extension.categories:
        parts.append(f"Categories: {_join(list(extension.categories))}.")
    parts.append(_activation(extension.activation))
    parts.append(f"It adds {_counted(len(extension.commands), 'command')}, {_counted(len(extension.settings), 'setting')}, "
                 f"{_counted(extension.keybindings, 'keybinding')}, {_counted(extension.languages, 'language')} and "
                 f"{_counted(extension.views, 'view')}.")
    if not extension.listed and not extension.builtin:
        parts.append("It is not in the editor's default profile list.")
    ctx.notes[DONE] = f"read {extension.id} {extension.version} from {extension.folder.name}/package.json"
    return " ".join(parts)


def _shown(value: Any) -> str:
    """A JSON value as it is said: strings in quotes, true and false, numbers, null."""
    if isinstance(value, str):
        return json.dumps(clean(value, 80), ensure_ascii=False)
    if isinstance(value, bool) or value is None:
        return json.dumps(value)
    if isinstance(value, (int, float)):
        return json.dumps(value)
    if isinstance(value, list):
        return f"a list of {len(value)}"
    if isinstance(value, dict):
        return f"an object with {len(value)} keys"
    return "a value"


def _declared_said(setting: Declared) -> str:
    kind = " or ".join(setting.types) or "any value"
    if setting.enum:
        shown = [_shown(item) for item in setting.enum[:6]]
        more = f" and {len(setting.enum) - 6} more" if len(setting.enum) > 6 else ""
        kind = f"one of {', '.join(shown)}{more}"
    elif setting.minimum is not None or setting.maximum is not None:
        low = "" if setting.minimum is None else f" from {setting.minimum:g}"
        high = "" if setting.maximum is None else f" to {setting.maximum:g}"
        kind += low + high
    default = (setting.default_shape or _shown(setting.default)) if setting.has_default else "none"
    return f"{kind}, default {default}"


def _user_settings(ctx: Any, editor: str) -> tuple[dict[str, Any] | None, str]:
    path = settings_path(_home(ctx), EDITORS[editor])
    try:
        return jsonsettings.load(path).data, ""
    except jsonsettings.NotPlain as why:
        return None, f"Your values are not said: {path.name} {why}."


def run_settings(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    extension = resolve(arguments, ctx, "show the settings of extension")
    if isinstance(extension, str):
        return extension
    if not extension.settings:
        ctx.notes[DONE] = f"{extension.id} declares no settings"
        return f"{extension.display_name} declares no settings."
    values, problem = _user_settings(ctx, arguments["editor"])
    yours = [setting for setting in extension.settings if values is not None and setting.key in values]
    lines = []
    for number, setting in enumerate(extension.settings[:MAX_SETTINGS_SAID], start=1):
        mine = f", yours {_shown(values[setting.key])}" if values is not None and setting.key in values else ""
        lines.append(f"{number}, {setting.key}: {_declared_said(setting)}{mine}.")
    count = len(extension.settings)
    more = f" And {count - MAX_SETTINGS_SAID} more." if count > MAX_SETTINGS_SAID else ""
    options = tuple(Option(number, setting.key, setting.description, setting.key, "setting")
                    for number, setting in enumerate(extension.settings, start=1))
    ctx.notes[SETTINGS_NOTE] = OptionSet(0, "", f"the settings of {extension.display_name}", KIND_SETTING,
                                         "settings", arguments["editor"], options)
    ctx.notes[DONE] = f"{count} settings read from {extension.folder.name}/package.json"
    set_here = "" if values is None else f" You set {len(yours)} of them."
    return " ".join(part for part in (
        f"{extension.display_name} declares {_counted(count, 'setting')}.{set_here}", *lines, more.strip(), problem,
        "Say set editor setting, a name or number, to, and a value.") if part)


def run_commands(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    extension = resolve(arguments, ctx, "show the commands of extension")
    if isinstance(extension, str):
        return extension
    if not extension.commands:
        ctx.notes[DONE] = f"{extension.id} adds no commands"
        return f"{extension.display_name} adds no commands."
    shown = [command.title for command in extension.commands[:MAX_SAID]]
    count = len(extension.commands)
    more = f" And {count - len(shown)} more." if count > len(shown) else ""
    ctx.notes[DONE] = f"{count} commands read from {extension.folder.name}/package.json"
    return (f"{extension.display_name} adds {_counted(count, 'command')}: {'; '.join(shown)}.{more} "
            "Run them from the command palette.")


# --- settings by name ---


def _key_forms(key: str) -> tuple[str, ...]:
    """A setting key and each dotted tail of it: "python.analysis.typeCheckingMode", "analysis.typeCheckingMode",
    "typeCheckingMode"."""
    parts = key.split(".")
    return tuple(".".join(parts[start:]) for start in range(len(parts)))


def declared_key(heard: str, table: dict[str, Declared], ctx: Any, editor: str) -> Declared | str:
    """The declared setting a heard key means: its exact key, "number two" of the settings just said, or the one
    key whose words match; several matches are said."""
    if heard in table:
        return table[heard]
    number = chosen_number(heard)
    if number is not None:
        shown = ctx.notes.get(SETTINGS_NOTE)
        if isinstance(shown, OptionSet) and shown.kind == KIND_SETTING and shown.list_name == editor and shown.fresh():
            option = shown.by_number(number)
            if option is not None and option.raw in table:
                return table[option.raw]
        return f"Say show the settings of extension, and a name, first; then number {number}."
    picked = pick(heard, [(key, _key_forms(key)) for key in table])
    if picked.one is not None:
        return table[picked.one]
    if picked.found:
        shown_keys = ", ".join(picked.found[:5])
        more = f" and {len(picked.found) - 5} more" if len(picked.found) > 5 else ""
        return f"Several editor settings match {heard}: {shown_keys}{more}. Say more of the name."
    return (f"No extension I can read declares a setting called {heard}. VS Code's own settings are not declared "
            "in a manifest, so I cannot check their type; change them in the settings editor: say show the editor "
            "settings.")


def run_read(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    editor = arguments["editor"]
    table = declared_settings(_inventory(ctx, editor))
    setting = declared_key(arguments["key"], table, ctx, editor)
    if isinstance(setting, str):
        return setting
    values, problem = _user_settings(ctx, editor)
    owner = _owner(ctx, editor, setting)
    declared = f"{owner} declares it: {_declared_said(setting)}."
    if values is None:
        ctx.notes[DONE] = f"{setting.key} declared by {setting.extension}; settings.json not plain JSON"
        return f"{setting.key}. {declared} {problem}"
    ctx.notes[DONE] = f"{setting.key} read from settings.json"
    if setting.key in values:
        return f"{setting.key} is {_shown(values[setting.key])} in your settings. {declared}"
    return f"{setting.key} is not in your settings.json, so the default applies. {declared}"


def _owner(ctx: Any, editor: str, setting: Declared) -> str:
    for extension in _inventory(ctx, editor).every():
        if extension.id == setting.extension:
            return extension.display_name
    return setting.extension


# Settings never changed by voice, refused in three ways, each failing closed (review of fb898c3: a deny-list of a few
# words let "set editor setting initial permission mode to bypass permissions" turn off a coding agent's prompts):
# 1. a key whose words name security, credentials, a program, a path, the network, approvals or what leaves this
#    computer;
# 2. a declaration whose description says so (the key may not: "claudeCode.initialPermissionMode");
# 3. any setting of a coding agent or AI assistant extension: those run commands and send code on their own, so
#    every one of their settings is the person's to change in the editor.
_GUARDED = re.compile(r"\b(?:trust|trusted|security|secure|proxy|ssl|tls|certificate|certificates|cert|auth|"
                      r"authentication|token|tokens|password|passwords|secret|secrets|credential|credentials|api key|"
                      r"apikey|key file|unsafe|insecure|force|path|paths|command|commands|executable|exe|args|"
                      r"arguments|argv|env|environment|shell|interpreter|url|urls|uri|endpoint|telemetry|"
                      r"crash reporter|sync|permission|permissions|bypass|danger|dangerous|dangerously|skip|sandbox|"
                      r"sandboxed|approval|approvals|approve|autoapprove|confirm|confirmation|confirmations|guest|"
                      r"access|verify|verification|remote|debug|debugging|tunnel|tunnels|autorun|auto run|yolo|"
                      r"allow|allowed|allowlist|denylist|blocklist|execute|execution|exec|run|runs|script|scripts|"
                      r"hook|hooks|terminal|install|download|update|updates|server|host|hosts|port|ports|share|"
                      r"liveshare|deploy|publish|upload|privacy|policy|policies|signing|gpg|ssh|network|internet|"
                      r"online|account|login|signin|cloud|privileged|admin|root|sudo|mcp|agent|agents|agentic|"
                      r"skill|skills|chat|ai|copilot|assistant|read only|readonly|modify|modifies)\b")
_RISKY_DESCRIPTION = re.compile(r"\b(?:danger|dangerous|dangerously|security|insecure|unsafe|permission|permissions|"
                                r"bypass|sandbox|trust|trusted|credential|credentials|token|password|secret|"
                                r"remote|arbitrary|execute|executes|execution|mcp|agent|agents|agentic|skill|skills|"
                                r"read only|readonly|modify|modifies|install|installs|without (?:asking|confirmation|"
                                r"prompting|approval)|auto(?:matically)? (?:approve|run|execute|accept))\b")
# Coding agents and AI assistants by the categories their manifest declares, by extension id and by setting prefix
# (lower case). Review re-check of 0139db7: the Azure MCP server (category "AI") was missed by id and words.
_AGENT_CATEGORIES = frozenset({"ai", "chat", "machine learning"})
_AGENT_EXTENSIONS = re.compile(r"^(?:anthropic\.|openai\.|github\.copilot|continue\.|saoudrizwan\.|"
                               r"rooveterinaryinc\.|kilocode\.|codeium\.|tabnine\.|sourcegraph\.|"
                               r"amazonwebservices\.|google\.gemini|googlecloudtools\.|windsurf|zencoder|augment|"
                               r"blackboxapp\.|qodo|cline|cursor|aws-?toolkit)")
_AGENT_KEYS = re.compile(r"^(?:claude|claudecode|chatgpt|codex|openai|copilot|github\.copilot|continue|cline|roo|"
                         r"cody|codeium|tabnine|gemini|amazonq|aws|augment|windsurf|cursor)[.\-]")
GUARDED = ("decides about security, credentials, a program to run, a path or what leaves this computer, so I do not "
           "change it by voice. Change it in the settings editor yourself.")
AGENT = ("belongs to a coding agent or AI assistant, which runs commands and sends code on its own, so I do not "
         "change its settings by voice. Change it in the settings editor yourself.")
_ON = frozenset({"on", "true", "yes", "enabled", "enable"})
_OFF = frozenset({"off", "false", "no", "disabled", "disable"})


def guarded(key: str) -> bool:
    """Whether a key's own words name something never changed by voice (layer 1)."""
    return _GUARDED.search(words(key)) is not None


def guard(setting: Declared) -> str:
    """Why a declared setting is never changed by voice, or "" when it may be (all three layers)."""
    if (_AGENT_EXTENSIONS.match(setting.extension.casefold()) or _AGENT_KEYS.match(setting.key.casefold())
            or any(category.casefold() in _AGENT_CATEGORIES for category in setting.categories)):
        return AGENT
    if guarded(setting.key) or _RISKY_DESCRIPTION.search(words(setting.risk or setting.description)):
        return GUARDED
    return ""


def _number(heard: str) -> float | None:
    text = words(heard)
    if re.fullmatch(r"\d{1,9}", text):
        return float(text)
    whole, _point, part = text.partition(" point ")
    from voice_os.controls import spoken_number

    left = int(whole) if whole.isdigit() else spoken_number(whole)
    if left is None:
        return None
    if not part:
        return float(left)
    digits = [word if word.isdigit() else str(spoken_number(word)) for word in part.split()]
    if not all(re.fullmatch(r"\d", digit) for digit in digits):
        return None
    return float(f"{left}.{''.join(digits)}")


def _from_json(text: str) -> tuple[bool, Any]:
    """A value bound into the step as JSON ('"strict"', 'true', '14'); (False, None) for spoken words."""
    if not re.fullmatch(r'"[^"\\]{0,200}"|true|false|null|-?\d{1,12}(?:\.\d{1,6})?', text):
        return False, None
    try:
        return True, json.loads(text)
    except ValueError:
        return False, None


def value_for(setting: Declared, heard: str) -> tuple[bool, Any, str]:
    """(True, the JSON value, "") for a value the setting's declaration accepts, else (False, None, what to say)."""
    types = set(setting.types)
    if not types & {"boolean", "number", "integer", "string"} and not setting.enum:
        return False, None, f"{setting.key} takes {' or '.join(setting.types) or 'a value'}; I do not set that by voice."
    bound, value = _from_json(heard)
    if bound:
        problem = _fits(setting, value)
        return (True, value, "") if not problem else (False, None, problem)
    said = words(heard)
    if setting.enum and said in _ON | _OFF and any(isinstance(item, bool) for item in setting.enum):
        return True, said in _ON, ""
    if setting.enum and not all(isinstance(item, bool) for item in setting.enum):
        picked = pick(heard, [(index, (words(str(item)) if item is not None else "null",))
                              for index, item in enumerate(setting.enum)], fuzzy=True)
        if picked.one is not None:
            chosen = setting.enum[picked.one]
            problem = _fits(setting, chosen)
            return (True, chosen, "") if not problem else (False, None, problem)
        choices = ", ".join(_shown(item) for item in setting.enum[:8])
        return False, None, f"{setting.key} is one of: {choices}."
    if "boolean" in types and said in _ON | _OFF:
        return True, said in _ON, ""
    if types & {"number", "integer"}:
        number = _number(heard)
        if number is not None:
            value = int(number) if number.is_integer() else number
            problem = _fits(setting, value)
            return (True, value, "") if not problem else (False, None, problem)
    if "boolean" in types:
        return False, None, f"{setting.key} is on or off. Say turn the editor setting on or off."
    if types & {"number", "integer"}:
        return False, None, f"Say a number for {setting.key}."
    return False, None, (f"{setting.key} takes free text. I set only on or off, numbers and named choices by voice; "
                         "type it in the settings editor.")


def _fits(setting: Declared, value: Any) -> str:
    """"" when the declaration accepts the value; else why not."""
    if not scalar(value) or isinstance(value, str) and any(mark in value for mark in "\n;|&$`"):
        return f"That value cannot be set for {setting.key} by voice."
    if setting.enum:
        return "" if value in setting.enum and type(value) in {type(item) for item in setting.enum} \
            else f"{setting.key} is one of: {', '.join(_shown(item) for item in setting.enum[:8])}."
    types = set(setting.types)
    if isinstance(value, bool):
        return "" if "boolean" in types else f"{setting.key} is not on or off."
    if isinstance(value, (int, float)):
        if not types & {"number", "integer"}:
            return f"{setting.key} is not a number."
        if "integer" in types and "number" not in types and not float(value).is_integer():
            return f"{setting.key} takes a whole number."
        if setting.minimum is not None and value < setting.minimum:
            return f"{setting.key} is at least {setting.minimum:g}."
        if setting.maximum is not None and value > setting.maximum:
            return f"{setting.key} is at most {setting.maximum:g}."
        return ""
    if value is None:
        return "" if "null" in types else f"{setting.key} cannot be empty."
    return f"{setting.key} takes free text, which I do not set by voice."


@dataclass(frozen=True)
class Planned:
    setting: Declared
    value: Any
    path: Path
    loaded: jsonsettings.Loaded


def _plan(arguments: dict[str, str], ctx: Any) -> Planned | str:
    """The change a step names, checked against the declaration and the file: or what to say instead."""
    editor = arguments["editor"]
    label = EDITORS[editor].label
    table = declared_settings(_inventory(ctx, editor))
    setting = declared_key(arguments["key"], table, ctx, editor)
    if isinstance(setting, str):
        return setting
    refusal = guard(setting)
    if refusal:
        return f"{setting.key} {refusal}"
    ok, value, problem = value_for(setting, arguments["value"])
    if not ok:
        return problem
    path = settings_path(_home(ctx), EDITORS[editor])
    try:
        loaded = jsonsettings.load(path)
    except jsonsettings.NotPlain as why:
        return f"I do not change {label}'s settings.json by voice: it {why}. Change it in the editor."
    return Planned(setting, value, path, loaded)


def bind_set(arguments: dict[str, str], ctx: Any) -> str:
    """The exact key, the value as JSON, and the file's digest, bound before the approval is asked."""
    planned = _plan(arguments, ctx)
    if isinstance(planned, str):
        return planned
    present, old = planned.loaded.value(planned.setting.key)
    if present and same_value(old, planned.value):
        return f"{planned.setting.key} is already {_shown(old)}."
    arguments["key"] = planned.setting.key
    arguments["value"] = json.dumps(planned.value, ensure_ascii=False)
    arguments["digest"] = planned.loaded.digest
    return ""


def _old_said(planned: Planned) -> str:
    present, old = planned.loaded.value(planned.setting.key)
    if present:
        return _shown(old)
    if planned.setting.has_default:
        return f"not set (default {planned.setting.default_shape or _shown(planned.setting.default)})"
    return "not set"


def preview_set(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    planned = _plan(arguments, ctx)
    if isinstance(planned, str):
        return planned, False
    if planned.loaded.digest != arguments.get("digest"):
        return "The settings file changed since I read it, so I changed nothing. Say it again.", False
    label = EDITORS[arguments["editor"]].label
    return (f"In {label}'s settings.json, {planned.setting.key} changes from {_old_said(planned)} to "
            f"{_shown(planned.value)}. A copy of the file is kept; undo the editor setting puts it back.", True)


def _backup(ctx: Any, entry_id: str) -> Path:
    return _state(ctx) / "editor-settings" / f"{entry_id}.json"


def _looking_only(ctx: Any) -> bool:
    from voice_os.policy import keeps

    return not keeps(ctx)


def run_set(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    planned = _plan(arguments, ctx)
    if isinstance(planned, str):
        return planned
    key, value, loaded = planned.setting.key, planned.value, planned.loaded
    if key != arguments["key"] or loaded.digest != arguments["digest"]:
        return "The settings file changed after you were asked, so I changed nothing. Say it again."
    label = EDITORS[arguments["editor"]].label
    if _looking_only(ctx):
        return f"I would set {key} to {_shown(value)} in {label}'s settings.json."
    try:
        text = jsonsettings.edited(loaded, key, value)
    except jsonsettings.NotPlain as why:
        return f"I changed nothing: settings.json {why}."
    present, old = loaded.value(key)
    entry_id = journal.new_id()
    backup = _backup(ctx, entry_id)
    ctx.cancel.check()
    if loaded.exists:
        write_private(backup, loaded.text)
    folder = _journal(ctx)
    journal.append(folder, "intent", entry_id, editor=arguments["editor"], path=str(planned.path), key=key,
                   old_present=present, old=old if present else None, new=value, before=loaded.digest,
                   backup=str(backup) if loaded.exists else "")
    try:
        after = jsonsettings.replace(planned.path, text, loaded.digest, ctx.cancel, loaded.mode)
    except Cancelled:
        journal.append(folder, "failed", entry_id, why="stopped before the file was replaced")
        raise
    except jsonsettings.Changed as why:
        # Refused before the rename: the editor wrote the file first, and nothing of ours was written (review
        # re-check of 0139db7: said as "may have changed", it blocked every older undo).
        journal.append(folder, "failed", entry_id, why=str(why))
        return f"I changed nothing: {why}."
    except (jsonsettings.NotPlain, OSError) as why:
        # The rename may have happened before the error (a folder sync after it): the file says what is true.
        outcome, digest = _settled(planned.path, key, value, loaded.digest)
        if outcome == "failed":
            journal.append(folder, "failed", entry_id, why=str(why))
            return f"I changed nothing: {why}."
        if outcome == "open":
            return _may_have_changed(key, label, str(why))
        after = digest
    seen = _read_back(planned.path, key)
    if not _held(seen, (True, value)):
        outcome, _digest = _settled(planned.path, key, value, loaded.digest)
        if outcome == "failed":
            journal.append(folder, "failed", entry_id, why="read back shows the file as it was")
            return f"I changed nothing: reading {label}'s settings.json back showed it as it was."
        # Neither the old file nor the new value: the intent stays open, so undo reports it and never guesses.
        return _may_have_changed(key, label, "reading the file back did not show the new value")
    journal.append(folder, "done", entry_id, after=after)
    ctx.notes[RAN] = {"kind": "set", "path": str(planned.path), "key": key, "present": True, "value": value,
                      "entry": entry_id}
    was = _shown(old) if present else "not set"
    return f"{key} is now {_shown(value)} in {label}'s settings; it was {was}. Say undo the editor setting to put it back."


def _settled(path: Path, key: str, value: Any, before: str) -> tuple[str, str]:
    """After a write that reported a problem, what the file shows: "failed" (exactly as before), "done" (the new
    value is there) or "open" (neither, or unreadable); with the file's digest now. Review of fb898c3: a change that
    may have happened was journaled as failed, so "I changed nothing" was said and undo skipped it."""
    try:
        now = jsonsettings.load(path)
    except (jsonsettings.NotPlain, OSError):
        return "open", ""
    if now.digest == before:
        return "failed", now.digest
    return ("done" if _held(_read_back(path, key), (True, value)) else "open"), now.digest


def _may_have_changed(key: str, label: str, why: str) -> str:
    return (f"{key} may have changed in {label}'s settings.json ({why}). Look at the file before you change it again; "
            "undo will not put back a change it cannot be sure of.")


def same_value(left: Any, right: Any) -> bool:
    """Two JSON values are the same setting value: false is never 0, nor true 1 (Python's bool is an int)."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    return bool(left == right) and (left is None) == (right is None)


def _held(seen: tuple[bool, Any], wanted: tuple[bool, Any]) -> bool:
    return seen[0] == wanted[0] and (not seen[0] or same_value(seen[1], wanted[1]))


def _read_back(path: Path, key: str) -> tuple[bool, Any]:
    try:
        return jsonsettings.load(path).value(key)
    except jsonsettings.NotPlain:
        return False, None


def verify_change(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """settings.json, read again, holds what the step wrote (or, after an undo, what was there before)."""
    ran = ctx.notes.get(RAN)
    if not isinstance(ran, dict):
        return False, said
    seen = _read_back(Path(ran["path"]), ran["key"])
    wanted = (True, ran["value"]) if ran["present"] else (False, None)
    shown = f"{ran['key']} = {_shown(seen[1])}" if seen[0] else f"{ran['key']} not set"
    return _held(seen, wanted), f"settings.json reads {shown}"


# --- undo ---


def _entry(ctx: Any, entry_id: str) -> journal.Entry | None:
    found = journal.entries(_journal(ctx))
    if entry_id == NEW:
        return journal.latest(_journal(ctx))
    return next((entry for entry in reversed(found) if entry.id == entry_id), None)


@dataclass(frozen=True)
class Undo:
    entry: journal.Entry
    path: Path
    key: str
    loaded: jsonsettings.Loaded
    old_present: bool
    old: Any
    new: Any


def _undo_plan(arguments: dict[str, str], ctx: Any) -> Undo | str:
    entry = _entry(ctx, arguments["entry"])
    if entry is None or entry.state == "undone":
        return "There is no editor setting change to put back."
    record = entry.record
    key = record.get("key")
    editor = record.get("editor")
    if not isinstance(key, str) or not KEY.fullmatch(key) or editor not in EDITORS:
        return "The last editor setting change cannot be read, so I put nothing back."
    path = settings_path(_home(ctx), EDITORS[str(editor)])
    if str(path) != record.get("path"):
        return "The last editor setting change was to another settings file, so I put nothing back."
    if entry.state == "intent":
        return (f"The last change of {key} may not have finished (Voice OS stopped, or could not read the result back). Look at it in the settings "
                "editor; I put nothing back.")
    try:
        loaded = jsonsettings.load(path)
    except jsonsettings.NotPlain as why:
        return f"I do not change that settings.json by voice: it {why}."
    present, now = loaded.value(key)
    new = record.get("new")
    if not present or not same_value(now, new):
        return f"{key} changed since I set it, so I put nothing back."
    return Undo(entry, path, key, loaded, bool(record.get("old_present")), record.get("old"), new)


def bind_undo(arguments: dict[str, str], ctx: Any) -> str:
    planned = _undo_plan(arguments, ctx)
    if isinstance(planned, str):
        return planned
    arguments["entry"] = planned.entry.id
    return ""


def preview_undo(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    planned = _undo_plan(arguments, ctx)
    if isinstance(planned, str):
        return planned, False
    back = _shown(planned.old) if planned.old_present else "not set"
    return f"{planned.key} goes back from {_shown(planned.new)} to {back} in settings.json.", True


def _restored_text(planned: Undo) -> str:
    """The exact old file when nothing else changed in it since, else the file with only that key put back."""
    backup = str(planned.entry.record.get("backup") or "")
    if backup and planned.loaded.digest == planned.entry.extra.get("after"):
        try:
            text = Path(backup).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            text = ""
        if text and jsonsettings.digest(text.encode("utf-8")) == planned.entry.record.get("before"):
            return text
    if planned.old_present:
        return jsonsettings.edited(planned.loaded, planned.key, planned.old)
    return jsonsettings.edited(planned.loaded, planned.key, None, remove=True)


def run_undo(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    planned = _undo_plan(arguments, ctx)
    if isinstance(planned, str):
        return planned
    if planned.entry.id != arguments["entry"]:
        return "The newest editor setting change is another one than you were asked about, so I put nothing back."
    if _looking_only(ctx):
        return f"I would put {planned.key} back."
    try:
        text = _restored_text(planned)
        jsonsettings.replace(planned.path, text, planned.loaded.digest, ctx.cancel, planned.loaded.mode)
    except (jsonsettings.Changed, jsonsettings.NotPlain, OSError) as why:
        return f"I put nothing back: {why}."
    seen = _read_back(planned.path, planned.key)
    wanted = (True, planned.old) if planned.old_present else (False, None)
    if not _held(seen, wanted):
        return f"I wrote {planned.key} back, but reading the file did not show its old value."
    journal.append(_journal(ctx), "undone", planned.entry.id)
    ctx.notes[RAN] = {"kind": "undo", "path": str(planned.path), "key": planned.key, "present": planned.old_present,
                      "value": planned.old}
    back = _shown(planned.old) if planned.old_present else "not set"
    return f"{planned.key} is back to {back}."


# --- the editor window ---


def _plain(title: str) -> str:
    from voice_os.dictation import plain_title

    return plain_title(title).split(" - ")[0].strip()


@dataclass(frozen=True)
class Shown:
    window_id: int
    title: str
    wanted: str


def _code_windows(desktop: Any) -> dict[int, str | None]:
    from voice_os.editor import _window_titles

    return _window_titles(desktop)


def run_open_page(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    if arguments["editor"] != "code":
        return "I open extension pages only in VS Code."
    extension = resolve(arguments, ctx, "show the page of extension")
    if isinstance(extension, str):
        return extension
    if not (extension.listed or extension.builtin):
        return (f"{extension.display_name} is not in VS Code's list of installed extensions, so VS Code would look it "
                "up online. I did not open it.")
    if _looking_only(ctx):
        return f"VS Code would show the page of {extension.display_name}."
    wanted = f"Extension: {extension.display_name}"
    ctx.cancel.check()
    before = _code_windows(ctx.desktop)
    from voice_os.projects import _spawn_code

    # Not on the cancel token: Stop never ends the editor (voice_os.cancel).
    (ctx.spawn or _spawn_code)(("code", "--open-url", f"vscode:extension/{extension.id}"))
    end = time.monotonic() + PAGE_SECONDS
    while True:
        ctx.cancel.check()
        found = [wid for wid, title in _code_windows(ctx.desktop).items()
                 if title is not None and clean(_plain(title), 160) == clean(wanted, 160) and before.get(wid) != title]
        if found or time.monotonic() >= end:
            break
        time.sleep(POLL)
    if len(found) != 1:
        return (f"I could not confirm that VS Code shows {extension.display_name}'s page." if not found else
                f"Several VS Code windows show {extension.display_name}'s page; I cannot tell which opened it.")
    wid = found[0]
    ctx.desktop.activate(wid)
    active = ctx.desktop.active_window()
    if active is None or active.id != wid:
        return f"VS Code shows {extension.display_name}'s page, but its window did not come to the front."
    ctx.notes[DONE] = Shown(wid, str(active.title or ""), wanted)
    return f"VS Code shows the page of {extension.display_name}."


def _code_target(ctx: Any) -> Any:
    from voice_os.dictation import window_in_use

    target = window_in_use(ctx.desktop)
    if target is None or target.kind != "code":
        return None
    try:
        return target if target.wid in ctx.desktop.windows_by_class("code") else None
    except Exception:
        return None


def run_open_settings(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE, None)
    if arguments["editor"] != "code":
        return "I open the settings editor only in VS Code."
    target = _code_target(ctx)
    if target is None:
        return "Use a VS Code window, then say that again."
    from voice_os.keyactions import _bring_to_front, code_rebound

    rebound = code_rebound()
    if rebound is None or "ctrl+comma" in rebound:
        return "VS Code's keybindings.json changes Ctrl+Comma or cannot be read, so I did not press it."
    if _looking_only(ctx):
        return "I would press Ctrl+Comma in VS Code to show its settings."
    ctx.cancel.check()
    if not _bring_to_front(ctx.desktop, target):
        return "VS Code did not come to the front."
    ctx.desktop.key("ctrl+comma")
    end = time.monotonic() + KEY_SECONDS
    title = ""
    while True:
        ctx.cancel.check()
        title = str(ctx.desktop.title(target.wid) or "")
        if _plain(title) == "Settings" or time.monotonic() >= end:
            break
        time.sleep(POLL)
    if _plain(title) != "Settings":
        return "I pressed Ctrl+Comma in VS Code, but its title does not show the settings editor."
    ctx.notes[DONE] = Shown(target.wid, title, "Settings")
    return "VS Code shows its settings editor. Say set editor setting, a name, to, and a value, to change one here."


def verify_shown(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The VS Code window the step brought forward is still in front, titled as the page it was to show."""
    shown = ctx.notes.get(DONE)
    if not isinstance(shown, Shown):
        return False, said
    active = ctx.desktop.active_window()
    title = str(getattr(active, "title", "") or "")
    ok = (active is not None and active.id == shown.window_id and active.id in ctx.desktop.windows_by_class("code")
          and clean(_plain(title), 160) == clean(shown.wanted, 160))
    return ok, f"active VS Code title {_plain(title)!r}"


def verify_read(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE)
    return (True, done) if isinstance(done, str) else (False, said)


# --- argument checks ---

_PLAIN = re.compile(r"[a-z0-9][a-z0-9 .'+-]{0,60}")
_SPOKEN_KEY = re.compile(r"[a-z0-9][a-z0-9 .'_-]{0,90}")
_DIGEST = re.compile(r"new|absent|[0-9a-f]{24}")
_ENTRY = re.compile(r"new|[0-9a-f]{12}")


def _editor_ok(arguments: dict[str, str]) -> bool:
    return arguments.get("editor") in EDITORS


def _valid_list(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"editor"} and _editor_ok(arguments)


def _valid_named(arguments: dict[str, str]) -> bool:
    return (set(arguments) == {"editor", "name"} and _editor_ok(arguments)
            and _PLAIN.fullmatch(arguments["name"]) is not None)


def _key_ok(key: str) -> bool:
    return _SPOKEN_KEY.fullmatch(key) is not None or KEY.fullmatch(key) is not None


def _valid_read(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"editor", "key"} and _editor_ok(arguments) and _key_ok(arguments["key"])


def _valid_set(arguments: dict[str, str]) -> bool:
    if set(arguments) != {"editor", "key", "value", "digest"} or not _editor_ok(arguments):
        return False
    value = arguments["value"]
    return (_key_ok(arguments["key"]) and _DIGEST.fullmatch(arguments["digest"]) is not None
            and (_PLAIN.fullmatch(value) is not None or _from_json(value)[0]))


def _goal_set(arguments: dict[str, str]) -> str:
    label = EDITORS.get(arguments.get("editor", "code"), EDITORS["code"]).label
    return f"set the {label} setting {arguments.get('key', '')} to {arguments.get('value', '')}"


def _capability(name: str, tier: int, arguments: frozenset[str], run: Any, verify: Any, valid: Any, goal: Any,
                *, method: str, target: str, expects: str, seconds: float, idempotent: bool,
                level: str = "self_reported", **more: Any) -> PackCapability:
    return PackCapability(name=name, tier=tier, arguments=arguments, run=run, verify=verify, valid=valid, goal=goal,
                          timeout_s=seconds, idempotent=idempotent, verify_level=level, method=method,
                          target_kind=target, expects=expects, retry_limit=0, **more)


_NAMED = frozenset({"editor", "name"})
PACK = Pack(
    name="editor extensions",
    capabilities=(
        _capability(LIST, 0, frozenset({"editor"}), run_list, verify_read, _valid_list,
                    lambda arguments: "List your editor extensions.", method="read", target="none",
                    expects="The editor's extensions are said, numbered.", effects=frozenset(), category="search-information", rollback="", reversible="yes", 
                    seconds=30.0, idempotent=True),
        _capability(DESCRIBE, 0, _NAMED, run_describe, verify_read, _valid_named,
                    lambda arguments: f"Describe the editor extension {arguments.get('name', '')}.", method="read",
                    target="none", expects="What extension {name} is and what it adds is said.", effects=frozenset(), category="search-information", rollback="", reversible="yes", 
                    seconds=30.0,
                    idempotent=True),
        _capability(SETTINGS, 0, _NAMED, run_settings, verify_read, _valid_named,
                    lambda arguments: f"List the settings of the editor extension {arguments.get('name', '')}.",
                    method="read", target="none",
                    expects="The settings extension {name} declares are said, with your values.", effects=frozenset(), category="system-configuration", rollback="", reversible="yes", 
                    seconds=30.0,
                    idempotent=True, private=True),
        _capability(COMMANDS, 0, _NAMED, run_commands, verify_read, _valid_named,
                    lambda arguments: f"List the commands of the editor extension {arguments.get('name', '')}.",
                    method="read", target="none", expects="The commands extension {name} adds are said.",
                    effects=frozenset(), category="search-information", rollback="", reversible="yes", 
                    seconds=30.0, idempotent=True),
        _capability(READ, 0, frozenset({"editor", "key"}), run_read, verify_read, _valid_read,
                    lambda arguments: f"Say the editor setting {arguments.get('key', '')}.", method="read",
                    target="none", expects="The editor setting {key}, its declaration and your value are said.",
                    effects=frozenset(), category="system-configuration", rollback="", reversible="yes", 
                    seconds=30.0, idempotent=True, private=True),
        _capability(OPEN_PAGE, 1, _NAMED, run_open_page, verify_shown, _valid_named,
                    lambda arguments: f"Show the page of the editor extension {arguments.get('name', '')} in VS Code.",
                    method="subprocess", target="app", level="effect",
                    expects="A VS Code window titled with the page of extension {name} is in front.", effects=frozenset({"spawn"}), category="desktop-app-control", rollback="", reversible="yes", 
                    seconds=40.0,
                    idempotent=False),
        _capability(OPEN_SETTINGS, 1, frozenset({"editor"}), run_open_settings, verify_shown, _valid_list,
                    lambda arguments: "Show VS Code's settings editor.", method="keys", target="window",
                    level="effect", expects="The VS Code window in use shows its settings editor, in front.",
                    effects=frozenset({"keys"}), category="desktop-app-control", rollback="", reversible="yes", 
                    seconds=15.0, idempotent=True),
        _capability(SET, 2, frozenset({"editor", "key", "value", "digest"}), run_set, verify_change, _valid_set,
                    _goal_set, method="file", target="file", level="effect",
                    expects="The settings.json file, read back, holds the new value of {key}.", effects=frozenset({"file_write"}), category="system-configuration", rollback=UNDO, reversible="yes", 
                    seconds=30.0, idempotent=False,
                    bind=bind_set, preview=preview_set),
        _capability(UNDO, 2, frozenset({"entry"}), run_undo, verify_change,
                    lambda arguments: set(arguments) == {"entry"} and _ENTRY.fullmatch(arguments["entry"]) is not None,
                    lambda arguments: "put the last editor setting change back", method="file", target="file",
                    level="effect", expects="The settings.json file, read back, holds the setting's value from before.",
                    effects=frozenset({"file_write"}), category="recovery-rollback", rollback=SET, reversible="yes", 
                    seconds=30.0, idempotent=False, bind=bind_undo, preview=preview_undo),
    ),
    match=match,
    phrases=lambda: ("list my editor extensions", "which editor extensions do i have", "describe extension python",
                     "show the settings of extension python", "show the commands of extension python",
                     "show the page of extension python", "show the editor settings", "show the vs code settings",
                     "what is the editor setting type checking mode",
                     "set editor setting type checking mode to strict", "undo the editor setting",
                     "put the editor setting back"),
    commands=("list my editor extensions | describe extension <name> | show the settings of extension <name> | "
              "show the commands of extension <name> | show the page of extension <name> | show the editor settings | "
              "what is the editor setting <setting> | set editor setting <setting> to <value> | "
              "turn on editor setting <setting> | undo the editor setting"),
)
