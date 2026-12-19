"""The computer's shutdown, restart and log out, as the capability power_off (Ahmad, 2026-12-19: "AIOS, shut down"
explains what will happen and asks first). Tier 2: the runtime says what ends and waits for approve; reject, stop or
silence leave the computer as it is.

The phrases are whole ones (voice_os.presence.power_action): "shut down", "shut down the computer", "restart the
computer", "log out of this computer". "restart firefox" stays the process-control pack's and "turn off the lights"
stays nobody's. Only the running window starts the session tool (Runtime.power_start, which voice_os.panel sets to
voice_os.lifecycle.start_power): a test, a typed run or any other composition says so and changes nothing.
"""

from __future__ import annotations

from typing import Any

from voice_os.packs import Match, Pack, PackCapability
from voice_os.presence import power_action, power_said

_GOALS = {"shutdown": "shut down the computer", "restart": "restart the computer", "logout": "log out of this session"}
NOT_HERE = "I can do that only from the running Layla window. Nothing was changed."
TOOK = "the session tool exited 0: the session manager took the request"


def match(phrase: str) -> Match:
    action = power_action(phrase)
    return ("power_off", {"action": action}) if action else None


def _valid(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"action"} and arguments["action"] in _GOALS


def _goal(arguments: dict[str, str]) -> str:
    # Read inside "Say approve to ...": what ends with it.
    what = _GOALS.get(arguments.get("action", ""), "shut down the computer")
    return f"{what}; open apps will close, and unsaved work in them may be lost"


def run_power(arguments: dict[str, str], ctx: Any) -> str:
    notes = getattr(ctx, "notes", None)
    if notes is not None:
        notes.pop("power", None)
    start = getattr(ctx, "power_start", None)
    if start is None:
        return NOT_HERE
    action = arguments["action"]
    problem = str(start(action))
    if problem:
        return problem
    if notes is not None:
        notes["power"] = action
    return power_said(action)


def verify_power(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The effect that can be seen before the session ends: the session tool took the request (it exited 0)."""
    took = getattr(ctx, "notes", {}).get("power") == arguments.get("action")
    return took, TOOK if took else said


PACK = Pack(
    name="computer power",
    capabilities=(
        PackCapability(
            name="power_off",
            tier=2,
            arguments=frozenset({"action"}),
            run=run_power,
            verify=verify_power,
            valid=_valid,
            goal=_goal,
            timeout_s=30.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="none",
            expects="The session manager took the request: the session ends.",
            retry_limit=0,
            effects=frozenset({"spawn"}),
            category="system-configuration", rollback="", reversible="no",
        ),
    ),
    match=match,
    phrases=lambda: ("shut down the computer", "restart the computer", "log out of this computer"),
)
