"""A user settings.json changed by one key: read strictly, edited in place, replaced in one step, its old bytes kept.

Strict: the file must be plain JSON (RFC 8259): one object, no comments, no trailing commas, no key twice, no NaN,
UTF-8, at most MAX_BYTES, a regular file reached without a link. VS Code itself reads JSON with comments (JSONC); a
file that has them is refused for writing (no edit here could keep them), and the person is told why.

The edit touches only the one key's value. The text is scanned for its top-level members with the standard JSON
decoder (json.JSONDecoder.raw_decode reads and skips each value), the value's span is replaced by the new value's
JSON, and a new key is added after the last member with the file's own indentation. The result must parse to the old
object with only that key changed (or removed), or nothing is written.

The replacement: the folder is opened without following a link (O_DIRECTORY | O_NOFOLLOW), the file is read again
through it and must still be the bytes the change was planned on, the new text goes to a new file in that folder
(O_EXCL, the old file's mode), is synced and checked once more, and is renamed over the old one (rename(2) is
atomic on POSIX); the folder is synced. As voice_os.patchfiles says of its own replacement, the checks find a stale
plan but are not a compare-and-swap against a program writing the file at the same instant.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.cancel import CancelToken
from voice_os.authgate import require

MAX_BYTES = 1024 * 1024
ABSENT = "absent"
_SPACE = re.compile(r"[ \t\n\r]*")


class NotPlain(ValueError):
    """The file is not one plain JSON object this module can edit safely. The message is said after the
    file's name: "settings.json is not plain JSON: …"."""


class Changed(ValueError):
    """The file is no longer the one the change was planned on."""


def digest(data: bytes | None) -> str:
    """SHA-256 of the file's bytes, 24 hex digits; ABSENT for no file."""
    return ABSENT if data is None else hashlib.sha256(data).hexdigest()[:24]


def _no_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for key, value in pairs:
        if key in found:
            raise NotPlain(f"has the key {key} twice")
        found[key] = value
    return found


def _no_constant(name: str) -> Any:
    raise NotPlain(f"has {name}, which is not JSON")


def parse(text: str) -> dict[str, Any]:
    """The object of a plain JSON text; NotPlain otherwise."""
    try:
        data = json.loads(text, object_pairs_hook=_no_twice, parse_constant=_no_constant)
    except NotPlain:
        raise
    except (ValueError, RecursionError) as error:
        raise NotPlain("is not plain JSON: it may have comments or a trailing comma") from error
    if not isinstance(data, dict):
        raise NotPlain("is not one JSON object")
    return data


@dataclass(frozen=True)
class Loaded:
    path: Path
    exists: bool
    text: str
    data: dict[str, Any]
    digest: str
    mode: int

    def value(self, key: str) -> tuple[bool, Any]:
        return (key in self.data, self.data.get(key))


def _read_at(folder: int, name: str) -> bytes | None:
    """The bytes of a regular file in an open folder, None when there is none; NotPlain for a link or a big file."""
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, dir_fd=folder)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise NotPlain("is a link or cannot be read") from error
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise NotPlain("is not a plain file")
        if info.st_size > MAX_BYTES:
            raise NotPlain("is too large")
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise NotPlain("is too large")
    return data


def _folder(path: Path) -> int:
    try:
        return os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as error:
        raise NotPlain("is in a folder that is missing or is a link") from error


def load(path: Path) -> Loaded:
    """The settings file as it is now; NotPlain when it cannot be edited safely. A missing file is an empty object
    whose folder exists."""
    folder = _folder(path)
    try:
        data = _read_at(folder, path.name)
        mode = 0o600
        if data is not None:
            mode = stat.S_IMODE(os.stat(path.name, dir_fd=folder, follow_symlinks=False).st_mode)
    finally:
        os.close(folder)
    if data is None:
        return Loaded(path, False, "", {}, ABSENT, mode)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise NotPlain("is not UTF-8 text") from error
    return Loaded(path, True, text, parse(text), digest(data), mode)


def _skip(text: str, at: int) -> int:
    """The first place at or after ``at`` that is not JSON white space."""
    found = _SPACE.match(text, at)
    return found.end() if found is not None else at


def _members(text: str) -> tuple[int, int, list[tuple[str, int, int, int]]]:
    """Where the top-level object opens and closes, and each member's (key, key start, value start, value end)."""
    decoder = json.JSONDecoder()
    at = _skip(text, 0)
    if text[at:at + 1] != "{":
        raise NotPlain("is not one JSON object")
    opened = at
    at = _skip(text, at + 1)
    found: list[tuple[str, int, int, int]] = []
    if text[at:at + 1] == "}":
        return opened, at, found
    while True:
        if text[at:at + 1] != '"':
            raise NotPlain("has a key that is not a string")
        start = at
        key, at = decoder.raw_decode(text, at)
        at = _skip(text, at)
        if text[at:at + 1] != ":":
            raise NotPlain("has a key with no value")
        value_start = _skip(text, at + 1)
        _value, at = decoder.raw_decode(text, value_start)
        found.append((str(key), start, value_start, at))
        at = _skip(text, at)
        if text[at:at + 1] == ",":
            at = _skip(text, at + 1)
            continue
        if text[at:at + 1] == "}":
            return opened, at, found
        raise NotPlain("is not plain JSON")


def _indent(text: str, members: list[tuple[str, int, int, int]]) -> str:
    if not members:
        return "    "
    start = members[0][1]
    line = text.rfind("\n", 0, start) + 1
    lead = text[line:start]
    return lead if lead.strip() == "" and lead else "    "


def edited(loaded: Loaded, key: str, value: Any, *, remove: bool = False) -> str:
    """The file's text with ``key`` set to ``value`` (or removed), every other byte kept; NotPlain when the result
    would not be the old object with only that change."""
    text = loaded.text if loaded.exists else "{}\n"
    opened, closed, members = _members(text)
    rendered = json.dumps(value, ensure_ascii=False)
    place = next((index for index, member in enumerate(members) if member[0] == key), None)
    if remove:
        if place is None:
            return text
        _key, start, _value_start, end = members[place]
        if place > 0:
            new = text[:members[place - 1][3]] + text[end:]
        elif len(members) > 1:
            new = text[:start] + text[members[1][1]:]
        else:
            new = text[:opened + 1] + text[closed:]
    elif place is not None:
        _key, _start, value_start, end = members[place]
        new = text[:value_start] + rendered + text[end:]
    else:
        entry = f"{json.dumps(key, ensure_ascii=False)}: {rendered}"
        indent = _indent(text, members)
        if members:
            last = members[-1][3]
            new = text[:last] + f",\n{indent}{entry}" + text[last:]
        else:
            new = text[:opened + 1] + f"\n{indent}{entry}\n" + text[closed:]
    wanted = {name: item for name, item in loaded.data.items() if not (remove and name == key)}
    if not remove:
        wanted[key] = value
    if parse(new) != wanted:
        raise NotPlain("cannot be edited without changing more than that setting")
    return new


def replace(path: Path, text: str, planned: str, cancel: CancelToken, mode: int = 0o600) -> str:
    """Put ``text`` in place of the file, which must still have the digest ``planned``; the new digest. Changed when
    the file moved on since it was planned, NotPlain when it cannot be reached safely."""
    require("file_write", "nav.jsonsettings.replace")
    data = text.encode("utf-8")
    folder = _folder(path)
    temporary = f".{path.name}.voice-os-{uuid.uuid4().hex}.tmp"
    replaced = False
    try:
        if digest(_read_at(folder, path.name)) != planned:
            raise Changed("the settings file changed since the change was planned")
        cancel.check()
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600,
                             dir_fd=folder)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fchmod(stream.fileno(), mode)
                os.fsync(stream.fileno())
            cancel.check()
            if digest(_read_at(folder, path.name)) != planned:
                raise Changed("the settings file changed while it was being replaced")
            os.replace(temporary, path.name, src_dir_fd=folder, dst_dir_fd=folder)
            replaced = True
            os.fsync(folder)
        finally:
            if not replaced:
                try:
                    os.unlink(temporary, dir_fd=folder)
                except OSError:
                    pass
    finally:
        os.close(folder)
    return digest(data)
