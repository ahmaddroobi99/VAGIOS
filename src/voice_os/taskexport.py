"""Your task history as a file: "export my task history" (detailed-b MEM-006 (a)).

Tier 1, because nothing that exists is changed: one new file is made (voice_os.makefiles._write_new: O_CREAT|O_EXCL|
O_NOFOLLOW, mode 600, flushed to disk) in your Documents folder, or your home folder when there is none, named
task-history-<UTC time>.json; the reply says where and how many tasks it holds. A file of that name already there
gets the next number; nothing is written over.

What it holds, for each task the task store keeps (voice_os.taskstore; ``ctx.task_store``, handed to the runtime by
voice_os.longtask.LongTasks): its id, goal, where it came from, its status, when it was made and last moved (UTC, ISO
8601), and each step's words, state, tier and capability, with whether it was verified, its outcome and when it ran.
Never a step's planned arguments, its evidence, what it produced or the screen: what the export is for is the
history, not the session's data. A step of a private capability (Capability.private, whose words the audit log does
not keep, voice_os.runtime.Runtime._log) has its words withheld, and so has its task's goal, which holds the same
words; the task is marked ``withheld``. So is a step whose capability is not known (no spec stored, or a stored spec
whose capability is no longer registered). Every word
kept is redacted as the audit log redacts it (voice_os.audit.redact_text).

Verified by reading the file back: a regular file, mode 600, holding exactly the bytes written. Read-only mode blocks it and a
dry run only says it, as for every tier-1 step (voice_os.policy.gate), so they write nothing.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from voice_os.packs import Match, Pack, PackCapability

EXPORT = "export_task_history"
SCHEMA = "voice-os.task-history/1"
# The file just written and the digest of its bytes, for the check (notes of this session only).
EXPORTED = "task_history_file"
DIGEST = "task_history_digest"
EMPTY = "There is no stored task to export. Nothing was written."
_PHRASES = ("export my task history", "export my tasks", "export the task history", "export task history",
            "save my task history")


def match(phrase: str) -> Match:
    return (EXPORT, {}) if phrase in _PHRASES else None


def _when(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def _private(ctx: Any, capability: str) -> bool:
    """Whether a step's words are withheld: a private capability's, and one this table does not hold (renamed or
    removed by an upgrade, or no name), whose privacy cannot be told (fail closed)."""
    table = getattr(ctx, "capabilities", None) or {}
    found = table.get(capability) if capability else None
    return found is None or bool(getattr(found, "private", False))


def history(store: Any, ctx: Any) -> list[dict[str, Any]]:
    """Every stored task, newest first, as the export writes it (the module's docstring says what is left out).

    Every stored word is redacted as the audit log redacts it (voice_os.audit.redact_text: a spoken password, a URL's
    token). A step with no spec (a schema-1 row, or a spec that could not be read back), or whose capability is no
    longer registered, has an unknown capability, so whether it is private cannot be told: its words and its task's
    goal are withheld (fail closed)."""
    from voice_os.audit import redact_text

    tasks = []
    for task in store.recent(max(1, store.count())):
        steps, withheld = [], False
        for index, words in enumerate(task.steps):
            spec = task.specs[index] if index < len(task.specs) else None
            capability = spec.capability if spec is not None else ""
            private = spec is None or _private(ctx, capability)
            withheld = withheld or private
            result = task.results[index] if index < len(task.results) else None
            steps.append({
                "words": "" if private else redact_text(words),
                "state": task.step_states[index] if index < len(task.step_states) else "",
                "tier": task.tiers[index] if index < len(task.tiers) else None,
                "capability": capability,
                "verified": bool(result.verified) if result is not None else False,
                "outcome": redact_text(result.outcome) if result is not None else "",
                "ran": _when(result.at) if result is not None and result.at else "",
            })
        tasks.append({"id": task.task_id, "goal": "" if withheld else redact_text(task.goal), "withheld": withheld,
                      "source": task.source, "status": task.status, "created": _when(task.created),
                      "updated": _when(task.updated), "steps": steps})
    return tasks


def _place(ctx: Any) -> Path:
    from voice_os.folders import FOLDERS

    home = Path(getattr(ctx, "home", None) or Path.home())
    documents = home / FOLDERS["documents"]
    return documents if documents.is_dir() and not documents.is_symlink() else home


def run_export(_arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.makefiles import _write_failed, _write_new

    store = getattr(ctx, "task_store", None)
    if store is None or store.count() == 0:
        return EMPTY
    tasks = history(store, ctx)
    data = (json.dumps({"schema": SCHEMA, "exported": _when(time.time()), "tasks": tasks}, indent=2,
                       ensure_ascii=False) + "\n").encode("utf-8")
    place = _place(ctx)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    # Stop said while the store was read writes nothing (as makefiles.run_create_file checks right before its write).
    ctx.cancel.check()
    for number in range(1, 100):
        target = place / (f"task-history-{stamp}.json" if number == 1 else f"task-history-{stamp}-{number}.json")
        try:
            failed, removed = _write_new(target, data)
        except FileExistsError:
            continue
        except OSError as error:
            return f"I could not write the task history in {place.name or 'your home folder'}: {error.strerror}."
        if failed is not None:
            return _write_failed(target.name, place, failed, removed, ctx)
        break
    else:
        return "Too many task histories were exported this second, so nothing was written. Say it again."
    ctx.notes[EXPORTED], ctx.notes[DIGEST] = str(target), hashlib.sha256(data).hexdigest()
    home = Path(getattr(ctx, "home", None) or Path.home())
    shown = target.relative_to(home) if target.is_relative_to(home) else target
    count = len(tasks)
    return f"Exported {count} task{'s' if count != 1 else ''} to {shown}. The file is private to you."


def verify_export(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    import os
    import stat

    if said == EMPTY:
        return True, "no stored task"
    saved, digest = ctx.notes.get(EXPORTED), ctx.notes.get(DIGEST)
    if not isinstance(saved, str) or not said.startswith("Exported"):
        return False, "not written"
    try:
        found = os.lstat(saved)
        same = stat.S_ISREG(found.st_mode) and hashlib.sha256(Path(saved).read_bytes()).hexdigest() == digest
    except OSError:
        return False, "the file is gone"
    if not same:
        return False, "the file differs from what was written"
    if stat.S_IMODE(found.st_mode) != 0o600:
        return False, f"mode {stat.S_IMODE(found.st_mode):o}"
    return True, "file written, mode 600, read back"


PACK = Pack(
    name="task history export",
    capabilities=(
        PackCapability(
            name=EXPORT,
            tier=1,
            arguments=frozenset(),
            run=run_export,
            verify=verify_export,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Export my task history to a file.",
            timeout_s=10.0,
            idempotent=False,
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="A new private file in Documents holds the stored tasks.",
            retry_limit=0,
            effects=frozenset({"file_write"}),
            category="filesystem", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: _PHRASES,
    commands="export my task history",
)
