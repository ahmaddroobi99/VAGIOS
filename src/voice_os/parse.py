"""Turn one transcript into a command."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from voice_os.apps import _ALIASES, resolve_app
from voice_os.files import file_command
from voice_os.text import normalize, number_word

WAKES = (
    "hey desktop",
    "okay desktop",
    "ok desktop",
    "hey os",
    "okay os",
    "ok os",
    "computer",
)

_EXTENSION = r"(?:browser\s+)?(?:extension|add on|addon)"
_ACTION = re.compile(
    rf"^(?:please\s+)?(?:download|install|add|get)\s+(?:the\s+)?{_EXTENSION}\s+(?:called\s+|named\s+)?(.+)$"
)
_ACTION_TAIL = re.compile(
    rf"^(?:please\s+)?(?:download|install|add|get)\s+(?:the\s+)?(.+?)\s+{_EXTENSION}$"
)
_WRITE = re.compile(r"^(?:please\s+)?(?:write|type|dictate)\s+(.+)$")
_START = re.compile(r"^(?:please\s+)?(?:start writing|start dictation|start dictating)$")
_FINISH = re.compile(r"^(?:please\s+)?(?:make it all set|finish setup|finish install|finish the install)$")
_OPEN = re.compile(r"(?:^|\s)(switch to|open|focus|show)\s+(?:the\s+)?(.+)$")
# Words heard before "open" in the failed holds, plus ordinary polite lead-in.
# "not" is absent on purpose, so "do not open firefox" is not an open command.
_FILLER = frozenset(
    {
        "a",
        "actually",
        "an",
        "been",
        "can",
        "could",
        "did",
        "do",
        "for",
        "hello",
        "hey",
        "hi",
        "i",
        "just",
        "like",
        "me",
        "my",
        "now",
        "oh",
        "ok",
        "okay",
        "pen",
        "please",
        "so",
        "the",
        "to",
        "uh",
        "um",
        "up",
        "want",
        "wanna",
        "well",
        "will",
        "would",
        "you",
    }
)


@dataclass
class Command:
    kind: str
    name: str = ""
    text: str = ""
    field_number: int | None = None
    sheet: str = ""
    query: str = ""
    extra: dict = field(default_factory=dict)
    target: str = ""


def strip_wake(text: str) -> tuple[str, bool]:
    norm = normalize(text)
    for wake in sorted(WAKES, key=len, reverse=True):
        if norm == wake:
            return "", True
        prefix = wake + " "
        if norm.startswith(prefix):
            return norm[len(prefix) :], True
    return norm, False


def parse(text: str) -> Command:
    norm = normalize(text)
    if not norm:
        return Command("empty")

    if _FINISH.match(norm):
        return Command("action", name="finish_install")
    if _START.match(norm):
        return Command("start_writing")

    control = _control(norm)
    if control is not None:
        return control

    action = _ACTION.match(norm) or _ACTION_TAIL.match(norm)
    if action:
        query = _clean_query(action.group(1))
        if query:
            return Command("action", name="download_extension", query=query)

    kind, _rest = file_command(norm)
    if kind:
        return Command("action", name=kind, text=norm.strip(" ?.!"))

    writing = _WRITE.match(norm)
    if writing:
        return Command("write_text", text=writing.group(1).strip())

    opened = _open_command(norm)
    if opened is not None:
        return opened

    return Command("dictation", text=norm)


def _open_command(norm: str) -> Command | None:
    """Find an allowlisted open even when polite words come first.

    The holds on 2026-10-28 were "hey i can you open mozilla firefox" and
    "oh been mozilla firefox". The verb does not have to be the first word.
    A phrase with no verb still counts when the only remaining words are an
    allowlisted name, which covers the misheard "oh been".
    """
    for match in _OPEN.finditer(norm):
        verb = match.group(1)
        target = match.group(2).strip()
        before = norm[: match.start(1)].strip()
        if before and any(word not in _FILLER for word in before.split()):
            continue
        if not target:
            continue
        if verb == "show" and resolve_app(target) is None:
            continue
        mode = "focus" if verb == "focus" else "launch"
        return Command("control", name="open_app", target=target, extra={"mode": mode})
    kept = [word for word in norm.split() if word not in _FILLER]
    phrase = " ".join(kept)
    if phrase in _ALIASES:
        return Command("control", name="open_app", target=phrase, extra={"mode": "launch"})
    return None


def is_control_or_action(command: Command) -> bool:
    return command.kind in {"action", "control", "empty"} or command.name in {"stop", "resume"}


def _control(norm: str) -> Command | None:
    exact = {
        "stop writing": "stop",
        "stop dictation": "stop",
        "stop dictating": "stop",
        "done writing": "stop",
        "stop": "stop",
        "resume": "resume",
        "resume writing": "resume",
        "resume dictation": "resume",
        "continue": "resume",
        "continue writing": "resume",
        "next field": "next_field",
        "next box": "next_field",
        "next text field": "next_field",
        "previous field": "previous_field",
        "last field": "previous_field",
        "next sheet": "next_sheet",
        "previous sheet": "previous_sheet",
        "new line": "newline",
        "newline": "newline",
        "new paragraph": "paragraph",
        "scratch that": "scratch",
        "undo that": "scratch",
        "delete that": "scratch",
    }
    if norm in exact:
        return Command("control", name=exact[norm])

    field_jump = re.match(r"^(?:resume\s+)?field\s+(\w+)$", norm)
    if field_jump:
        index = number_word(field_jump.group(1))
        if index is not None:
            name = "resume" if norm.startswith("resume") else "goto_field"
            return Command("control", name=name, field_number=index)

    sheet_jump = re.match(r"^(?:resume\s+)?sheet\s+(.+)$", norm)
    if sheet_jump:
        name = "resume" if norm.startswith("resume") else "goto_sheet"
        return Command("control", name=name, sheet=sheet_jump.group(1).strip())

    return None


def _clean_query(query: str) -> str:
    query = query.strip()
    for tail in (" please", " now", " for me"):
        if query.endswith(tail):
            query = query[: -len(tail)].strip()
    return query
