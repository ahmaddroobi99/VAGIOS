"""The answer to "Say which project": an approved project's name, said next, runs the question that was asked.

DIRECTIVE_10 Phase D (batch asked-skills; the coordinator's answer 6 of 2026-11-28). When a project capability cannot
tell which approved project is meant, projects.resolve says "Say which project. Approved projects are …" and keeps a
note of the question in memory only (``ctx.notes[ASKED]``: its arguments, the time, the Stop count then and the
audit log's count then; never on disk: no context-store item reads it). If the person's next words are the whole name of exactly one approved project,
or a name the owner gave it (files.FileLibrary.spoken), this pack's claim plans the same question again for that
project: the capability of the one audit row written since (the asking step's), its arguments with the project named,
its own
tier, and its own approval if it asks one. A name two projects answer to is planned too, and resolve asks which.

The note is used once. Any other words that reach the runtime drop it (the claim is asked for every phrase that plans
to one step or to none, and pops the note first), and so do a Stop (authgate.stops moved), WAIT_SECONDS passing, and
any other step recorded after the question (exactly one row, the asking step's, may follow the note). Words the actor
answers itself without the runtime (the clock, "repeat that") cannot drop it: within the minute the name still answers. A part of a name, a name that sounds
like one, or an unknown name is not claimed: those words keep the meaning they had. No capability, tier or phrase of
its own.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.packs import Pack

ASKED = "which_project"
WAIT_SECONDS = 60.0


def note(ctx: Any, arguments: dict[str, str]) -> None:
    """Keep the question resolve is about to say; called only when it says "Say which project. …"."""
    from voice_os.authgate import stops

    try:
        ctx.notes[ASKED] = {"arguments": dict(arguments), "at": time.monotonic(), "stops": stops(),
                            "audit": int(ctx.audit.count)}
    except Exception:
        pass  # a step past its time limit may not write notes; the question is then answered as before


def _claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    from voice_os.authgate import stops
    from voice_os.projects import spoken_roots

    notes = getattr(ctx, "notes", None)
    if not isinstance(notes, dict) or ASKED not in notes:
        return None
    waiting = notes.pop(ASKED)
    if not isinstance(waiting, dict) or waiting.get("stops") != stops():
        return None
    if time.monotonic() - float(waiting.get("at", 0.0)) > WAIT_SECONDS:
        return None
    audit = ctx.audit
    # The step that asked is the one row written since the note (its outcome is not read: a private capability's
    # words are not kept there).
    rows = audit.since(int(waiting.get("audit", -1)))
    if audit.count != int(waiting.get("audit", -1)) + 1 or len(rows) != 1:
        return None
    last = rows[0]
    capability = str(last.get("capability") or "")
    if not capability or last.get("verified"):
        return None
    if dict(last.get("arguments") or {}) != waiting.get("arguments"):
        return None
    if not spoken_roots(ctx.files, phrase):
        return None
    return capability, {**waiting["arguments"], "project": phrase}


PACK = Pack(name="which project", capabilities=(), match=lambda _phrase: None, claim=_claim)
