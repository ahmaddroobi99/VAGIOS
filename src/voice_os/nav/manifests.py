"""Editor extensions from their manifests: VS Code and its forks, every manifest read as untrusted data.

Where they are (read on this laptop, 2026-11-17, VS Code 1.143): the extensions installed for this person are in
~/.vscode/extensions, one folder per extension and version ("ms-python.vscode-pylance-2026.4.1"), each with its
manifest package.json: the npm package format with VS Code's ``contributes`` section
(code.visualstudio.com/api/references/extension-manifest). extensions.json beside them lists the folders the
default profile uses (with the publisher's display name), and .obsolete the folders VS Code will delete. VSCodium and
Code - OSS use ~/.vscode-oss/extensions and Cursor ~/.cursor/extensions (neither is installed here, so their paths
are the forks' documented defaults, unverified on this machine). The extensions shipped inside VS Code
(/usr/share/code/resources/app/extensions) are read only for the settings they declare (git.*, typescript.*) and for
"describe"; they are never listed as yours.

A manifest is written by whoever published the extension, so every field is checked for its kind and size, and
anything else is left out: a file over MAX_MANIFEST bytes, not UTF-8, not a JSON object, or reached through a
symbolic link is skipped, as is a folder that is a link; extensions.json's folder names must be plain names of
folders in the same directory (no "/", no "..", no link), so it can never point outside. Labels written "%key%" are
looked up in the folder's own package.nls.json. Nothing here runs, opens or follows what a manifest names (its
"main", "browser", icons or addresses). When one extension has several folders (versions kept until VS Code cleans
up), the folder extensions.json lists wins, else the highest version.
"""

from __future__ import annotations

import json
import math
import os
import re
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The largest manifest read: GitLens's package.json is 1.1 MB here; anything past this is not an extension's.
MAX_MANIFEST = 4 * 1024 * 1024
MAX_NLS = 4 * 1024 * 1024
MAX_LIST = 2 * 1024 * 1024
MAX_FOLDERS = 1000
MAX_SETTINGS = 3000
MAX_ENUM = 200
MAX_COMMANDS = 2000
MAX_EVENTS = 400
MAX_TEXT = 400

# A folder or extension name as VS Code writes it; never a path, never hidden, never "..".
_PLAIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,200}")
_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}")
# A setting key: dotted words ("python.analysis.typeCheckingMode"); language blocks ("[python]") are not settings.
KEY = re.compile(r"[A-Za-z0-9_$][A-Za-z0-9_$.\-]{0,200}")
_VERSION = re.compile(r"\d[0-9A-Za-z.+-]{0,40}")
_NLS = re.compile(r"^%([^%\s]{1,200})%$")
TYPES = frozenset({"string", "number", "integer", "boolean", "array", "object", "null"})


@dataclass(frozen=True)
class Editor:
    """One editor: where its extensions, its user settings and its own built-in extensions are."""

    key: str
    label: str
    extensions: str
    settings: tuple[str, ...]
    builtin: tuple[str, ...]


EDITORS: dict[str, Editor] = {
    "code": Editor("code", "VS Code", ".vscode/extensions", (".config/Code/User/settings.json",),
                   ("/usr/share/code/resources/app/extensions",)),
    "oss": Editor("oss", "VSCodium", ".vscode-oss/extensions",
                  (".config/VSCodium/User/settings.json", ".config/Code - OSS/User/settings.json"),
                  ("/usr/share/codium/resources/app/extensions",)),
    "cursor": Editor("cursor", "Cursor", ".cursor/extensions", (".config/Cursor/User/settings.json",),
                     ("/usr/share/cursor/resources/app/extensions",)),
}


def settings_path(home: Path, editor: Editor) -> Path:
    """The user settings.json the editor reads: the first candidate that exists, else the first."""
    for relative in editor.settings:
        if (home / relative).exists():
            return home / relative
    return home / editor.settings[0]


@dataclass(frozen=True)
class Declared:
    """One setting an extension declares (``contributes.configuration``), with what the manifest says of it."""

    key: str
    types: tuple[str, ...]
    enum: tuple[Any, ...]
    has_default: bool
    # The default when it is a value a voice can set (scalar), else None; a list or object default is said by its
    # shape in ``default_shape`` ("a list of 3").
    default: Any
    default_shape: str
    description: str
    minimum: float | None
    maximum: float | None
    deprecated: bool
    extension: str
    # For the editor-setting guard only (voice_os.editorext.guard; review of fb898c3): the categories the extension's
    # manifest declares ("AI", "Chat"), and the description in full (both forms), not clipped for speech.
    categories: tuple[str, ...] = ()
    risk: str = ""


@dataclass(frozen=True)
class Command:
    command: str
    title: str


@dataclass(frozen=True)
class Extension:
    id: str
    name: str
    publisher: str
    display_name: str
    version: str
    description: str
    categories: tuple[str, ...]
    activation: tuple[str, ...]
    commands: tuple[Command, ...]
    settings: tuple[Declared, ...]
    keybindings: int
    languages: int
    views: int
    folder: Path
    builtin: bool = False
    # Listed in extensions.json, the default profile's own list, and the publisher's name there.
    listed: bool = False
    publisher_name: str = ""


@dataclass(frozen=True)
class Inventory:
    """The extensions of one editor: the person's (one per id), and how many folders were left out and why."""

    editor: Editor
    extensions: tuple[Extension, ...]
    skipped: tuple[tuple[str, str], ...]
    builtin: tuple[Extension, ...] = ()

    def every(self) -> tuple[Extension, ...]:
        """The person's extensions, then the built-in ones whose ids they do not have."""
        own = {extension.id for extension in self.extensions}
        return self.extensions + tuple(extension for extension in self.builtin if extension.id not in own)


def read_json(path: Path, limit: int) -> tuple[Any, str]:
    """The JSON value of a regular file reached without a link, and "" ; or None and why not."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    except OSError:
        return None, "missing or a link"
    try:
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None, "not a file"
            if info.st_size > limit:
                return None, "too large"
            data = stream.read(limit + 1)
    except OSError:
        return None, "unreadable"
    if len(data) > limit:
        return None, "too large"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "not UTF-8"
    try:
        return json.loads(text), ""
    except (ValueError, RecursionError):
        return None, "not JSON"


def clean(value: Any, limit: int = MAX_TEXT) -> str:
    """A manifest string as plain words: no control characters, no markup marks, one line, at most ``limit``."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", value)
    text = re.sub(r"[`*_#<>\[\]]", "", text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def scalar(value: Any) -> bool:
    """A JSON value a setting can take by voice: a short string, true or false, a finite number, or null."""
    if isinstance(value, bool) or value is None:
        return True
    if isinstance(value, int):
        return abs(value) < 10**15
    if isinstance(value, float):
        return math.isfinite(value)
    return isinstance(value, str) and len(value) <= 200 and "\n" not in value


class _Labels:
    """package.nls.json of one folder, read the first time a "%key%" label is met."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.table: dict[str, str] | None = None

    def __call__(self, value: Any, limit: int = MAX_TEXT) -> str:
        if isinstance(value, dict):
            # A command title may be {"value": "…", "original": "…"}.
            value = value.get("value")
        if not isinstance(value, str):
            return ""
        found = _NLS.match(value)
        if found is None:
            return clean(value, limit)
        if self.table is None:
            data, _problem = read_json(self.folder / "package.nls.json", MAX_NLS)
            self.table = {str(key): text for key, text in data.items()
                          if isinstance(key, str) and isinstance(text, str)} if isinstance(data, dict) else {}
        return clean(self.table.get(found.group(1), ""), limit)


def _strings(value: Any, most: int, limit: int = 120) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(text for text in (clean(item, limit) for item in value[:most] if isinstance(item, str)) if text)


def _count(value: Any) -> int:
    if isinstance(value, list):
        return min(len(value), 100000)
    if isinstance(value, dict):
        # "views" is {container: [view, …]}.
        return sum(len(item) for item in value.values() if isinstance(item, list))
    return 0


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:  # an int too large for a float (review of fb898c3): no bound, never a crash
        return None
    return number if math.isfinite(number) else None


def _types(spec: dict[str, Any], enum: tuple[Any, ...]) -> tuple[str, ...]:
    raw = spec.get("type")
    named = (raw,) if isinstance(raw, str) else tuple(item for item in raw if isinstance(item, str)) \
        if isinstance(raw, list) else ()
    found = tuple(dict.fromkeys(item for item in named if item in TYPES))
    if found or not enum:
        return found
    # A setting with an enum and no type takes the kind of its values.
    kinds = {"boolean" if isinstance(item, bool) else "string" if isinstance(item, str) else "null"
             if item is None else "number" for item in enum}
    return tuple(sorted(kinds))


RISK_TEXT = 8000


def _declared(raw: Any, labels: _Labels, extension: str, categories: tuple[str, ...] = ()) -> list[Declared]:
    groups = raw if isinstance(raw, list) else [raw]
    found: list[Declared] = []
    for group in groups[:200]:
        properties = group.get("properties") if isinstance(group, dict) else None
        if not isinstance(properties, dict):
            continue
        for key, spec in properties.items():
            if len(found) >= MAX_SETTINGS:
                return found
            if not isinstance(key, str) or not KEY.fullmatch(key) or not isinstance(spec, dict):
                continue
            listed = spec.get("enum")
            enum = tuple(item for item in listed[:MAX_ENUM] if scalar(item)) if isinstance(listed, list) else ()
            has_default = "default" in spec
            default = spec.get("default")
            described = labels(spec.get("markdownDescription")) or labels(spec.get("description"))
            risk = " ".join(part for part in (labels(spec.get("markdownDescription"), RISK_TEXT),
                                              labels(spec.get("description"), RISK_TEXT)) if part)
            found.append(Declared(
                key=key, types=_types(spec, enum), enum=enum, has_default=has_default,
                default=default if scalar(default) else None,
                default_shape="" if scalar(default) else _shape(default), description=described, minimum=_number(spec.get("minimum")), maximum=_number(spec.get("maximum")),
                deprecated=bool(spec.get("deprecationMessage") or spec.get("markdownDeprecationMessage")),
                extension=extension, categories=categories, risk=risk,
            ))
    return found


def _shape(value: Any) -> str:
    """A default that is a list or an object, said by its shape only."""
    if isinstance(value, list):
        return f"a list of {len(value)}"
    if isinstance(value, dict):
        return f"an object with {len(value)} keys"
    return "a value"


def _commands(raw: Any, labels: _Labels) -> tuple[Command, ...]:
    if not isinstance(raw, list):
        return ()
    found: list[Command] = []
    for item in raw[:MAX_COMMANDS]:
        if not isinstance(item, dict) or not isinstance(item.get("command"), str):
            continue
        command = item["command"]
        if not KEY.fullmatch(command):
            continue
        title = labels(item.get("title"), 120)
        category = labels(item.get("category"), 60)
        found.append(Command(command, f"{category}: {title}" if category and title else title or command))
    return tuple(found)


_CACHE: dict[tuple[str, int, int, bool], Extension | None] = {}
_CACHE_MOST = 4000


def load_manifest(folder: Path, *, builtin: bool = False) -> tuple[Extension | None, str]:
    """The extension in one folder, or None and why it was left out. Kept while the manifest is unchanged."""
    manifest = folder / "package.json"
    try:
        info = manifest.lstat()
    except OSError:
        return None, "no manifest"
    if not stat.S_ISREG(info.st_mode):
        return None, "manifest is a link"
    key = (str(manifest), info.st_mtime_ns, info.st_size, builtin)
    if key in _CACHE:
        cached = _CACHE[key]
        return cached, "" if cached is not None else "unusable manifest"
    data, problem = read_json(manifest, MAX_MANIFEST)
    extension = _extension(data, folder, builtin) if not problem else None
    if len(_CACHE) >= _CACHE_MOST:
        _CACHE.clear()
    _CACHE[key] = extension
    return extension, problem or ("" if extension is not None else "unusable manifest")


def _extension(data: Any, folder: Path, builtin: bool) -> Extension | None:
    if not isinstance(data, dict):
        return None
    name, publisher = data.get("name"), data.get("publisher")
    if not isinstance(name, str) or not _PART.fullmatch(name):
        return None
    if not isinstance(publisher, str) or not _PART.fullmatch(publisher):
        # Built-in extensions say "vscode"; one of the person's without a publisher is not installable.
        return None
    labels = _Labels(folder)
    raw_version = data.get("version")
    version = raw_version if isinstance(raw_version, str) and _VERSION.fullmatch(raw_version) else ""
    contributes = data.get("contributes")
    parts: dict[str, Any] = contributes if isinstance(contributes, dict) else {}
    identity = f"{publisher}.{name}".casefold()
    categories = _strings(data.get("categories"), 20, 60)
    return Extension(
        id=identity, name=name, publisher=publisher,
        display_name=labels(data.get("displayName"), 120) or name,
        version=version,
        description=labels(data.get("description")),
        categories=categories,
        activation=_strings(data.get("activationEvents"), MAX_EVENTS),
        commands=_commands(parts.get("commands"), labels),
        settings=tuple(_declared(parts.get("configuration"), labels, identity, categories)),
        keybindings=_count(parts.get("keybindings")),
        languages=_count(parts.get("languages")),
        views=_count(parts.get("views")),
        folder=folder,
        builtin=builtin,
    )


def folders(base: Path) -> list[Path]:
    """The extension folders directly in ``base``: plain names, real folders (no links), at most MAX_FOLDERS."""
    found: list[Path] = []
    try:
        with os.scandir(base) as entries:
            for entry in entries:
                if len(found) >= MAX_FOLDERS:
                    break
                if entry.name.startswith(".") or not _PLAIN.fullmatch(entry.name):
                    continue
                try:
                    if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                        continue
                except OSError:
                    continue
                found.append(Path(entry.path))
    except OSError:
        return []
    return sorted(found)


def listed(base: Path) -> dict[str, tuple[str, str]]:
    """extensions.json: folder name → (extension id, publisher's display name), plain folder names only."""
    data, _problem = read_json(base / "extensions.json", MAX_LIST)
    found: dict[str, tuple[str, str]] = {}
    if not isinstance(data, list):
        return found
    for item in data[:MAX_FOLDERS]:
        if not isinstance(item, dict):
            continue
        identifier, where = item.get("identifier"), item.get("relativeLocation")
        if not isinstance(identifier, dict) or not isinstance(identifier.get("id"), str) or not isinstance(where, str):
            continue
        if not _PLAIN.fullmatch(where) or where.startswith("."):
            continue
        metadata = item.get("metadata")
        publisher = clean(metadata.get("publisherDisplayName"), 80) if isinstance(metadata, dict) else ""
        found[where] = (identifier["id"].casefold(), publisher)
    return found


def _obsolete(base: Path) -> frozenset[str]:
    data, _problem = read_json(base / ".obsolete", MAX_LIST)
    return frozenset(name for name, value in data.items() if isinstance(name, str) and value) \
        if isinstance(data, dict) else frozenset()


def version_key(version: str) -> tuple[int, ...]:
    """A version as numbers to compare ("2026.4.1" → (2026, 4, 1)); a version that is not numbers sorts first."""
    return tuple(int(part) for part in re.findall(r"\d+", version)[:6])


def _from(base: Path, *, builtin: bool) -> tuple[list[Extension], list[tuple[str, str]]]:
    chosen: dict[str, Extension] = {}
    skipped: list[tuple[str, str]] = []
    names = {} if builtin else listed(base)
    gone = frozenset() if builtin else _obsolete(base)
    for folder in folders(base):
        if folder.name in gone:
            skipped.append((folder.name, "obsolete"))
            continue
        extension, problem = load_manifest(folder, builtin=builtin)
        if extension is None:
            skipped.append((folder.name, problem))
            continue
        entry = names.get(folder.name)
        if entry is not None and entry[0] == extension.id:
            extension = _with(extension, listed=True, publisher_name=entry[1])
        held = chosen.get(extension.id)
        if held is None or _better(extension, held):
            if held is not None:
                skipped.append((held.folder.name, "older version"))
            chosen[extension.id] = extension
        else:
            skipped.append((folder.name, "older version"))
    return sorted(chosen.values(), key=lambda item: (item.display_name.casefold(), item.id)), skipped


def _with(extension: Extension, *, listed: bool, publisher_name: str) -> Extension:
    from dataclasses import replace

    return replace(extension, listed=listed, publisher_name=publisher_name)


def _better(new: Extension, held: Extension) -> bool:
    if new.listed != held.listed:
        return new.listed
    return (version_key(new.version), new.folder.name) > (version_key(held.version), held.folder.name)


def inventory(home: Path, editor: Editor, builtin_dirs: Iterable[Path] | None = None) -> Inventory:
    """The person's extensions of ``editor`` under ``home`` and the editor's built-in ones."""
    own, skipped = _from(home / editor.extensions, builtin=False)
    shipped: list[Extension] = []
    for base in (tuple(builtin_dirs) if builtin_dirs is not None else tuple(Path(item) for item in editor.builtin)):
        found, _left = _from(base, builtin=True)
        shipped += found
    return Inventory(editor, tuple(own), tuple(skipped), tuple(shipped))


def declared_settings(found: Inventory) -> dict[str, Declared]:
    """Every setting key the extensions declare, the person's extensions first (a key declared twice keeps the first)."""
    table: dict[str, Declared] = {}
    for extension in found.every():
        for setting in extension.settings:
            table.setdefault(setting.key, setting)
    return table
