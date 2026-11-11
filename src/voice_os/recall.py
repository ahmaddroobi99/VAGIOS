"""What was done lately, read from the audit log on disk so it survives a restart.

"what was i doing" says the last few verified actions, newest first, with
their local times. Only goals are spoken; the log never holds page text or
dictated words, so neither can be. Commands run with `voice-os run` (other
programs and checks use it) are marked in the log and left out.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os.lifecycle_states import record_completed

SPOKEN = 3
_TAIL_BYTES = 256 * 1024


def tail_records(path: Path | None, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The newest records: the end of the file when there is one, else those in memory."""
    if path is None or not path.is_file():
        return list(records)
    try:
        with path.open("rb") as handle:
            size = handle.seek(0, 2)
            handle.seek(max(0, size - _TAIL_BYTES))
            lines = handle.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return list(records)
    if size > _TAIL_BYTES:
        # The first line was cut by the seek.
        lines = lines[1:]
    found = []
    for line in lines:
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            found.append(item)
    return found


def _when(stamp: str, now: datetime) -> str:
    try:
        moment = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(now.tzinfo)
    except ValueError:
        return ""
    clock = moment.strftime("%I:%M %p").lstrip("0")
    days = (now.date() - moment.date()).days
    if days == 0:
        return f"at {clock}"
    if days == 1:
        return f"yesterday at {clock}"
    return f"on {moment.strftime('%A')} at {clock}"


def recent_actions(records: list[dict[str, Any]], now: datetime, limit: int = SPOKEN) -> list[str]:
    """Up to ``limit`` verified, real (not dry-run) actions, newest first, repeats folded."""
    spoken: list[str] = []
    last_goal = ""
    for item in reversed(records):
        if not record_completed(item) or item.get("capability") == "recall_activity":
            continue
        if item.get("source") == "command line":
            continue
        goal = str(item.get("goal") or "").strip().rstrip(".")
        if not goal or goal == last_goal:
            continue
        last_goal = goal
        when = _when(str(item.get("ts") or ""), now)
        spoken.append(f"{when}, {goal[:1].lower()}{goal[1:]}" if when else goal)
        if len(spoken) >= limit:
            break
    return spoken


def run_recall(_arguments: dict[str, str], ctx: Any) -> str:
    audit = ctx.audit
    records = tail_records(audit.path, audit.records)
    actions = recent_actions(records, datetime.now().astimezone())
    ctx.notes["recall"] = len(actions)
    if not actions:
        return "I have no finished actions on record."
    return "Most recent first. " + ". ".join(action[:1].upper() + action[1:] for action in actions) + "."


def verify_recall(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    count = ctx.notes.get("recall")
    return isinstance(count, int), f"{count} actions read from the audit log" if isinstance(count, int) else said
