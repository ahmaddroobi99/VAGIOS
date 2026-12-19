"""Capability packs: capabilities added as a group, each pack in one module with its phrases, checks and grammar.

A pack module defines ``PACK``: its capabilities, each with everything the runtime needs (tier, arguments, run and
verify, an argument check, the goal line shown in plans and the audit log, and optionally a tier that depends on
the arguments), a matcher from a spoken phrase to one of them, the phrases it adds to the speech grammar, and
the commands it teaches the planner. The rest of Voice OS asks this module:

- voice_os.controls.control_command tries the packs after every older phrase, so no older phrase changes meaning;
- voice_os.registry adds the pack capabilities, their argument checks and their tiers;
- voice_os.parse adds the pack phrases to the grammar; voice_os.taskplan adds the pack commands to the planner.

Policy stays code: a pack's tier, argument check and verify are functions in its own module, never read from a
model or a page. A pack module may import only leaf modules at import time (voice_os.apps, desktop, screen,
dictation, pagecontrol, clicks, contracts, folders, text, paths, cancel, options, contextstore): controls imports
this module while it is itself loading, so a pack that imports controls, registry, runtime, parse, sites or ptt at
module level would find them half-built. Such imports go inside functions (tests/test_packs.py checks it).
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from voice_os.contracts import Capability

# Compatibility name; packs and the registry hold the same object and contract.
PackCapability = Capability

# A phrase's match: (capability name, arguments), a refusal to say, or None.
Match = tuple[str, dict[str, str]] | str | None


def _no_phrases() -> Iterable[str]:
    return ()


def _no_claim(_phrase: str, _ctx: Any) -> tuple[str, dict[str, str]] | None:
    return None


@dataclass(frozen=True)
class Pack:
    name: str
    capabilities: tuple[PackCapability, ...]
    match: Callable[[str], Match]
    # Grammar phrases: every word must be in the small speech model (tests/test_voice_regression.py).
    phrases: Callable[[], Iterable[str]] = _no_phrases
    # The planner's command list entry for this pack, "" for none.
    commands: str = ""
    # A phrase an older command also understands, taken while what this pack shows says it is meant for the pack:
    # "click number five" with numbers on the screen (voice_os.hints) is number five, not the fifth search result.
    # Asked by Runtime._claimed with the runtime, after the parse (which never changes) and before any tier is known.
    claim: Callable[[str, Any], tuple[str, dict[str, str]] | None] = _no_claim


# Pack modules, in the order their matchers are tried.
MODULES: tuple[str, ...] = (
    "voice_os.desktopitems", "voice_os.context", "voice_os.orb", "voice_os.hints", "voice_os.resultlist",
    "voice_os.procctl", "voice_os.power", "voice_os.clispeak", "voice_os.keyactions", "voice_os.choose", "voice_os.fileagent", "voice_os.termagents",
    # Pipelines before single jobs: "ask codex to …, then ask claude code to …" is one pipeline, not one Codex request.
    "voice_os.remember", "voice_os.taskexport", "voice_os.agentpipes", "voice_os.agentjobs",
    "voice_os.folderpick",
    "voice_os.webcatalog",
    "voice_os.webplace", "voice_os.appcatalog",
    "voice_os.fileops",
    "voice_os.perception",
    "voice_os.console.pack",
    # Editor extensions by their properties and the desktop's settings (docs/aios/GENERAL_OS_DESIGN.md §6): last, so
    # no older phrase changes meaning.
    "voice_os.editorext", "voice_os.ossettings",
    "voice_os.projectask",
)

_loaded: tuple[Pack, ...] | None = None


def packs() -> tuple[Pack, ...]:
    global _loaded
    if _loaded is None:
        _loaded = tuple(importlib.import_module(name).PACK for name in MODULES)
    return _loaded


def capabilities() -> dict[str, PackCapability]:
    return {capability.name: capability for pack in packs() for capability in pack.capabilities}


def names() -> frozenset[str]:
    return frozenset(capabilities())


def private(name: str) -> bool:
    """True for a pack capability whose reply must not be kept in the audit log."""
    packed = capabilities().get(name)
    return packed is not None and packed.private


def match(phrase: str) -> Match:
    """The first pack capability the phrase names, a refusal, or None."""
    for pack in packs():
        found = pack.match(phrase)
        if found is not None:
            return found
    return None


def claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """The pack capability that takes this phrase now, over its older meaning (Pack.claim); None for none.

    A claim that raises takes nothing, and the phrase keeps its older meaning. A pack whose own check of the screen
    cannot tell takes the phrase instead, and its bind refuses: the older meaning is another action (voice_os.hints).
    """
    for pack in packs():
        try:
            found = pack.claim(phrase, ctx)
        except Exception:
            continue
        if found is not None:
            return found
    return None


def phrases() -> list[str]:
    seen: dict[str, None] = {}
    for pack in packs():
        for phrase in pack.phrases():
            seen.setdefault(" ".join(phrase.split()), None)
    return [phrase for phrase in seen if phrase]


def planner_commands() -> str:
    return " | ".join(pack.commands for pack in packs() if pack.commands)
