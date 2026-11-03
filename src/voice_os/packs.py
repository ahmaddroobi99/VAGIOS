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
dictation, pagecontrol, clicks, contracts, folders, text, paths, cancel): controls imports this module while it
is itself loading, so a pack that imports controls, registry, runtime, parse, sites or ptt at module level would
find them half-built. Such imports go inside functions (tests/test_packs.py checks it).
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

# A phrase's match: (capability name, arguments), a refusal to say, or None.
Match = tuple[str, dict[str, str]] | str | None


@dataclass(frozen=True)
class PackCapability:
    name: str
    tier: int
    arguments: frozenset[str]
    run: Callable[[dict[str, str], Any], str]
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]]
    # The argument check (registry.validate): False refuses the step before it runs.
    valid: Callable[[dict[str, str]], bool]
    # The goal line of the step, as shown in a plan, "Say approve to …", and the audit log.
    goal: Callable[[dict[str, str]], str]
    timeout_s: float = 15.0
    retry_limit: int = 0
    idempotent: bool = True
    # A tier that depends on the arguments ("press enter" is tier 3); never lower than ``tier``.
    tier_of: Callable[[dict[str, str]], int] | None = None
    # The reply says what the screen shows (words read by OCR, titles): the audit log keeps its length, never its
    # words, whether or not it was verified (voice_os.runtime).
    private: bool = False


def _no_phrases() -> Iterable[str]:
    return ()


@dataclass(frozen=True)
class Pack:
    name: str
    capabilities: tuple[PackCapability, ...]
    match: Callable[[str], Match]
    # Grammar phrases: every word must be in the small speech model (tests/test_voice_regression.py).
    phrases: Callable[[], Iterable[str]] = _no_phrases
    # The planner's command list entry for this pack, "" for none.
    commands: str = ""


# Pack modules, in the order their matchers are tried.
MODULES: tuple[str, ...] = ("voice_os.desktopitems", "voice_os.context", "voice_os.clispeak")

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


def phrases() -> list[str]:
    seen: dict[str, None] = {}
    for pack in packs():
        for phrase in pack.phrases():
            seen.setdefault(" ".join(phrase.split()), None)
    return [phrase for phrase in seen if phrase]


def planner_commands() -> str:
    return " | ".join(pack.commands for pack in packs() if pack.commands)
