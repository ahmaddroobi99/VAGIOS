"""The answer to "Say which project": an approved project's name, said next, runs the question that was asked.

DIRECTIVE_10 Phase D (batch asked-skills; the coordinator's answer 6 of 2026-11-28). When a project capability cannot
tell which approved project is meant, projects.resolve says "Say which project. Approved projects are …" (or "<name>
could be A or B. Say which project.") and keeps a note of the question in memory only (``ctx.notes[ASKED]``: its
arguments, the time, the Stop count then and the audit log's count then; never on disk: no context-store item reads
it). If the person's next words are the whole name of an approved project, or a name the owner gave it
(files.FileLibrary.spoken), this pack's claim plans the same question again for that project: the capability of the
one audit row written since (the asking step's), its arguments with the project named, its own tier, and its own
approval if it asks one. A name two projects answer to is planned too, and resolve asks which again.

The note is used once. Any other words that reach the runtime drop it (the claim is asked for every phrase that plans
to one step or to none, and pops the note first), and so do a Stop (authgate.stops moved), WAIT_SECONDS passing, and
any other step recorded after the question (exactly one row, the asking step's, may follow the note). Words the actor
answers itself without the runtime (the clock, "repeat that") cannot drop it: within the minute the name still
answers. A part of a name, a name that sounds like one, or an unknown name is not claimed: those words keep the
meaning they had.

The claim also takes a repository question the grammar left alone because its words are no name the grammar holds
("what changed in lab seven", controls.asked_name), when those words, whole, are an approved project's name or a name
the owner gave one (the coordinator's answer 7): that project's project_changes, at its own tier. Words that are no
approved project's name keep the meaning they had ("what changed in python"). No capability, tier or phrase of its
own.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.packs import Pack

ASKED = "which_project"
WAIT_SECONDS = 60.0
# The clock of the minute the note waits (a name of its own, so a test moves this clock and no other).
_now = time.monotonic


def note(ctx: Any, arguments: dict[str, str]) -> None:
    """Keep the question resolve is about to say; called only when it says "Say which project. …"."""
    from voice_os.authgate import stops

    try:
        ctx.notes[ASKED] = {"arguments": dict(arguments), "at": _now(), "stops": stops(),
                            "audit": int(ctx.audit.count)}
    except Exception:
        pass  # a step past its time limit may not write notes; the question is then answered as before


def _claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    notes = getattr(ctx, "notes", None)
    if not isinstance(notes, dict):
        return None
    if ASKED in notes:
        answered = _answer(phrase, ctx, notes.pop(ASKED))
        if answered is not None:
            return answered
    return _named(phrase, ctx)


def _named(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """A repository question that planned nothing ("what changed in lab seven"), whose words are the whole name of an
    approved project or a name the owner gave one: that project's question (the coordinator's answer 7). Any other
    words keep the meaning they had."""
    from voice_os.controls import PROJECT_CHANGES, asked_name
    from voice_os.parse import parse
    from voice_os.projects import spoken_roots

    name = asked_name(phrase)
    if not name or parse(phrase).kind != "dictation" or not spoken_roots(ctx.files, name):
        return None
    return PROJECT_CHANGES, {"project": name}


def _answer(phrase: str, ctx: Any, waiting: Any) -> tuple[str, dict[str, str]] | None:
    from voice_os.authgate import stops
    from voice_os.projects import spoken_roots

    if not isinstance(waiting, dict) or waiting.get("stops") != stops():
        return None
    if _now() - float(waiting.get("at", 0.0)) > WAIT_SECONDS:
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
