"""The action contract's vocabulary: what an action does to the world (C1, docs/gios/phase-c/C1_ACTION_REGISTRY.md).

A leaf (ADR-0005): it imports the standard library only, so voice_os.contracts, policy, registry and every capability
pack can import it while they load. RFC-01 §11 names it as the gateway's contract module; C1 creates it.

Every capability states ``effects`` (voice_os.contracts.Capability), with no default: the kinds below, for any use of
them, a passing one included. The empty set states that the action only reads or computes on this machine. Ahmad's
seven effect classes (2026-11-16, C1 §9 Q5) are declared as:

- local computation: the empty set, with ``spawn`` when it starts a local process and ``signal`` when it signals one
  it did not start;
- UI interaction: ``keys``, ``pointer``, ``type``, ``clipboard``;
- filesystem changes: ``file_write``;
- memory changes: ``memory`` (what Voice OS keeps about the person);
- cloud disclosure: ``cloud_send``;
- external communication: ``network``;
- irreversible operations: not a kind, but the contract's ``reversible``.

The kinds:

- ``keys``: key presses into a window (voice_os.desktop.Desktop.key, key_repeat).
- ``pointer``: the pointer and what it does: a click, a move, a scroll, an accessibility button press, and the
  window-manager requests a person makes with it (bring a window to the front, maximize, minimize, close).
- ``type``: text typed or pasted into a window (Desktop.type_text, paste_text).
- ``clipboard``: the clipboard read or replaced, a use that puts it back included.
- ``spawn``: a program the action starts: an app, a launcher, Firefox with an address, a command line, tests, a
  coding agent, the helper that changes a player or the volume. Not the desktop layer's own helpers for keys, the
  pointer, the clipboard and reading the screen, which are the means of those kinds.
- ``signal``: a signal to a process the action did not start (an app asked to quit, a job another step started).
  Ending its own helper on a timeout is not one.
- ``file_write``: a file written, moved or deleted as the action's result: the person's or a project's, or one it
  makes for the person (a report, a summary, a proposed change, an add-on profile). Not the records every step keeps
  (the audit log, the context store's write-back, job and test logs).
- ``cloud_send``: content (the person's words, a page's text, files, results) sent to a model provider by any means:
  a cloud model, the Claude API, a coding agent that sends the repository, a chat site. Declared when the route may
  be a cloud one.
- ``network``: any other request that leaves the machine: an address, a search, a message, a form, an add-on store,
  a package index, a git remote.
- ``memory``: the action's purpose is to change what Voice OS keeps about the person (a memory forgotten or
  corrected). Read-only mode blocks it even at tier 0 (voice_os.policy.gate).

An action whose effects depend on its arguments declares the union.

Every capability also states (C1.2, no default either):

- ``category``: one of CATEGORIES, the twelve of the directive's categories that registered capabilities have (text
  entry and dictation, and task scheduling, are done only outside the runtime, so they wait for a producer, ADR-0001);
- ``reversible``: "yes" (no lasting effect, or undone without loss), "partial" (undone only in part or under
  conditions; what was sent cannot be taken back) or "no". It is how a contract states an irreversible operation;
- ``rollback``: the capability that undoes it ("" for none: a read needs none, and nothing undoes an irreversible
  one). Neither is said in an approval (C1 §9 Q3).

The owner table (C1.3; RFC-01 §11 makes it RFC-01's ``OWNER_TIERS``, the one owner table): the actions that ask
outside the runtime, each with its tier, which the actor's questions (voice_os.ptt.Actor._ask_confirm, through
voice_os.policy.question_refusal), the forms (voice_os.forms) and the writer (voice_os.writing) read where they ask.
A pair it does not list is refused in every mode before anything is asked or done (Ahmad, C1 §9 Q7: "fail closed at
runtime"); in read-only and dry-run mode the mode's own refusal comes first, with its words. Every name that reaches
the lookup is a literal in the code, so the refusal guards against a code change that forgets the table; spoken words
cannot reach it. Stop, halt and Quit are no owner actions and are never refused. A tier here never falls in a commit
that does not name the change (RFC-01 I-A5). RFC-01's ``("field", "dictate_text"): 1`` waits for its reader (unit
A7) in tests/test_c1_owners.py's table of the paths outside the runtime.

``CONTRACT_SCHEMA`` is the version of the contract's fields and of the contract keys each audit record carries
(voice_os.runtime.Runtime._log): raised by every change to either (C1 §9 Q4), never per action.

The gate's decision (RFC-01 unit A1): ``verdict_for`` is the rule voice_os.policy.gate applied, unchanged and in its
order, and ``Verdict`` its five answers, whose values are the gate's strings, so nothing stored or compared changes.

The effect events (C2, below): the contract of what voice_os.authgate writes into state/effects.jsonl, and its reader.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import Enum
from types import MappingProxyType
from typing import Literal, get_args

EffectKind = Literal["keys", "pointer", "type", "clipboard", "spawn", "signal", "file_write", "cloud_send", "memory",
                     "network"]
EFFECT_KINDS: frozenset[str] = frozenset(get_args(EffectKind))

Category = Literal["desktop-app-control", "browser-navigation", "browser-interaction", "filesystem", "clipboard",
                   "email-communication", "search-information", "persistent-memory", "agent-orchestration",
                   "system-configuration", "approval-cancellation", "recovery-rollback"]
CATEGORIES: frozenset[str] = frozenset(get_args(Category))

Reversible = Literal["yes", "partial", "no"]
REVERSIBLE: frozenset[str] = frozenset(get_args(Reversible))

# 1: effects (C1.1). 2: category, rollback, reversible, and the audit record's step_tier (C1.2).
CONTRACT_SCHEMA = 2

# Who asks outside the runtime (RFC-01's Owner; runtime, field and engine join with the gateway's units A2, A3, A7).
Owner = Literal["actor", "forms", "writer"]
OWNER_TIERS: Mapping[tuple[Owner, str], int] = MappingProxyType({
    ("actor", "forget_tasks"): 3, ("actor", "create_schedule"): 2, ("actor", "lease"): 2,
    ("actor", "resume_task"): 2, ("actor", "run_plan"): 2, ("actor", "resume_plan"): 2,
    ("actor", "rewrite_draft"): 2,
    ("forms", "fill_form"): 2, ("forms", "submit_form"): 3,
    ("writer", "replace_text"): 2,
})
# The tier nothing is ever allowed at (voice_os.policy.gate blocks it; voice_os.approvals never asks it).
NEVER = 4


def owner_tier(owner: Owner, action: str) -> int:
    """The tier of an owner action from OWNER_TIERS; NEVER for a pair it does not list, which its owner refuses."""
    return OWNER_TIERS.get((owner, action), NEVER)


class Verdict(str, Enum):
    """What the gate decides (RFC-01 §4.2). The values are voice_os.policy.gate's strings, so a decision written or
    compared as a string reads as before."""

    ALLOW = "allow"
    PREVIEW = "preview"
    ASK = "confirm"
    ASK_NAMED = "confirm_echo"
    BLOCK = "block"


def verdict_for(tier: int, *, read_only: bool, dry_run: bool, stores: bool = False) -> Verdict:
    """The gate's decision for a step or action of ``tier`` in this mode (voice_os.policy.gate's body, in its order).
    ``stores``: it changes what Voice OS keeps (the ``memory`` effect), which read-only mode blocks even at tier 0."""
    if tier >= NEVER:
        return Verdict.BLOCK
    if dry_run:
        return Verdict.PREVIEW
    if read_only and (tier > 0 or stores):
        return Verdict.BLOCK
    if tier >= 3:
        return Verdict.ASK_NAMED
    if tier >= 2:
        return Verdict.ASK
    return Verdict.ALLOW


# ------------------------------------------------------------------------------------------ C2: the effect events
#
# What the gateway (voice_os.authgate) writes, one JSON object per line, into state/effects.jsonl: every decision it
# makes and every effect it runs (C2 audit completeness, Ahmad 2026-11-18). The contract and its reader (``outcomes``)
# are here, in the leaf, so a reader needs nothing else; the writer, its file and its failure, duplicate, concurrency,
# crash-recovery, ordering, retention and redaction rules are voice_os.authgate's (its module docstring).
#
# One action is one ``correlation_id`` (the decision id the gateway gives it), the same on every event from
# ``requested`` to its last. The lifecycle is conditional, not every action has every event:
#
#   requested → authorized | denied → attempted → completed | failed | cancelled → verified | verification_failed
#             → rolled_back | rollback_failed
#
# and, written by the gateway that starts after a crash, ``recovered_unknown`` for an ``attempted`` with no end.
#
#   event                what happened                                         lifecycle_states.State (ADR-0004)
#   requested            an authorisation was asked for                        READY (WAITING_APPROVAL when it asks)
#   authorized           a grant was issued (auto, lease or spoken)            READY: allowed, nothing ran
#   denied               refused before or instead of a grant, or a grant      BLOCKED (PREVIEWED for a dry run's
#                        refused at the effect (forged, used, expired, revoked) preview)
#   attempted            the effect starts next; written and fsync'd first     RUNNING: from here it may have happened
#   completed            the run returned without raising                      VERIFYING: done, not yet proved
#   failed               the run raised                                        FAILED
#   cancelled            the run ended by Stop or its own time limit           CANCELLED
#   verified             the capability's own verify proved it                 COMPLETED (record_completed's rule)
#   verification_failed  its verify did not prove it                           FAILED
#   rolled_back          an action declared as this one's undo ran and was     — : written on the undo's own chain,
#                        verified; ``recovers`` names this one's correlation    naming the original in ``recovers``;
#   rollback_failed      that undo raised, was cancelled or not verified        the original's State stays as it was
#   recovered_unknown    a later start found its ``attempted`` with no end     UNCONFIRMED: may have happened
#
# "completed" never comes from a request or an authorisation, only from a run that returned; "verified" only from the
# capability's verify, with its level. A failed write of an event never means the effect did not happen: an
# ``attempted`` with no end reads as "attempted" (still running, or its end was not recorded), and as "unknown" once a
# later start has recorded ``recovered_unknown`` for it.
#
# No field holds arguments, a summary, dictated or page text, a token or a verify's evidence string: only names from
# the code, ids, closed sets and the approvals digest of the arguments (voice_os.approvals.digest).

EFFECT_EVENT_SCHEMA = "aios.effect-event/1"
EffectEvent = Literal["requested", "authorized", "denied", "attempted", "completed", "failed", "cancelled", "verified",
                      "verification_failed", "rolled_back", "rollback_failed", "recovered_unknown"]
EFFECT_EVENTS: frozenset[str] = frozenset(get_args(EffectEvent))
# Every event has every field ("" where it does not apply; ``tier`` None for a tier that was not one). ``seq`` and
# ``pid`` are the writer's: ``seq`` counts up by one per event in one process, so (pid, seq) orders one process's
# events exactly; across processes, ``ts`` (UTC, milliseconds) orders them.
EVENT_FIELDS = ("schema", "ts", "seq", "pid", "event", "event_id", "correlation_id", "task_id", "step_id", "action_id",
                "owner", "capability", "tier", "effects", "category", "reversible", "rollback", "verdict",
                "authorization", "approval", "reason", "execution", "verification", "verify_level", "digest",
                "grant_id", "recovers")
EVENT_STATES: Mapping[str, str] = MappingProxyType({
    "requested": "ready", "authorized": "ready", "denied": "blocked", "attempted": "running",
    "completed": "verifying", "failed": "failed", "cancelled": "cancelled", "verified": "completed",
    "verification_failed": "failed", "rolled_back": "", "rollback_failed": "", "recovered_unknown": "unconfirmed",
})
# ``reason``. A decision's: ok, lease, spoken, tier4, unknown (no such capability or owner, or a tier that is not an
# int from 0 to 4), owner_tier (a code tier its pair does not list, or below it), seconds, revoked, read_only, dry_run,
# unrecorded (the effect log cannot be written), error (the decision itself raised). A question's or grant's end:
# approvals' gone, expired, phrase, changed; rejected; dropped (Stop, or a newer question); forged (not a grant the
# gateway issued); used (no use left). A run's: raised, cancelled, not_verified. A recovery's: no_end.
REASONS: frozenset[str] = frozenset({
    "ok", "lease", "spoken", "tier4", "unknown", "owner_tier", "seconds", "revoked", "read_only", "dry_run",
    "unrecorded", "error", "gone", "expired", "phrase", "changed", "rejected", "dropped", "forged", "used", "raised",
    "cancelled", "not_verified", "no_end",
})
AUTHORIZATION: frozenset[str] = frozenset({"", "granted", "refused"})
EXECUTION: frozenset[str] = frozenset({"", "started", "returned", "raised", "cancelled", "unknown"})
VERIFICATION: frozenset[str] = frozenset({"", "proved", "not_proved"})
VIA: frozenset[str] = frozenset({"auto", "spoken", "lease"})
# The owner actions' categories that no registered capability has (C1 §3.3), as OWNER_CONTRACTS declares them.
OWNER_CATEGORIES: frozenset[str] = frozenset({"text-entry-dictation"})
# The events that end an attempt, and what a reader makes of an action (``outcomes``).
ENDS: frozenset[str] = frozenset({"completed", "failed", "cancelled", "recovered_unknown"})
OUTCOMES = ("not_attempted", "attempted", "unknown", "completed", "failed", "cancelled", "verification_failed",
            "verified", "rolled_back")


def event_state(event: Mapping[str, object]) -> str:
    """The lifecycle_states.State value an event means for its action ("" for the rollback events)."""
    name = str(event.get("event", ""))
    if name == "requested" and event.get("verdict") in {Verdict.ASK.value, Verdict.ASK_NAMED.value}:
        return "waiting_approval"
    if name == "denied" and event.get("verdict") == Verdict.PREVIEW.value:
        return "previewed"
    return EVENT_STATES[name]


def effect_event(event: str, **fields: object) -> dict[str, object]:
    """One event with every field of EVENT_FIELDS but the writer's ``seq`` and ``pid``. The closed sets are checked
    (ValueError on a value outside them, which only a change to the code can produce); names and ids are cut to the
    characters a name has (letters, digits, _ . : + -), so no sentence, page text or argument reaches the file."""
    if event not in EFFECT_EVENTS:
        raise ValueError(f"not an effect event: {event!r}")
    unknown = set(fields) - set(EVENT_FIELDS) - {"seq", "pid"}
    if unknown:
        raise ValueError(f"not effect event fields: {sorted(unknown)}")
    tier = fields.get("tier")
    return {
        "schema": EFFECT_EVENT_SCHEMA,
        "ts": _name(fields.get("ts"), 40),
        "event": event,
        "event_id": _name(fields.get("event_id"), 32),
        "correlation_id": _name(fields.get("correlation_id"), 32),
        "task_id": _name(fields.get("task_id"), 80),
        "step_id": _name(fields.get("step_id"), 80),
        "action_id": _name(fields.get("action_id"), 80),
        "owner": _name(fields.get("owner"), 16),
        "capability": _name(fields.get("capability"), 64),
        "tier": tier if type(tier) is int and 0 <= tier <= NEVER else None,
        "effects": sorted({_closed(kind, EFFECT_KINDS, "effect") for kind in _kinds(fields.get("effects"))}),
        "category": _closed(fields.get("category", ""), {"", *CATEGORIES, *OWNER_CATEGORIES}, "category"),
        "reversible": _closed(fields.get("reversible", ""), {"", *REVERSIBLE}, "reversible"),
        "rollback": _name(fields.get("rollback"), 64),
        "verdict": _closed(fields.get("verdict", ""), {"", *(verdict.value for verdict in Verdict)}, "verdict"),
        "authorization": _closed(fields.get("authorization", ""), AUTHORIZATION, "authorization"),
        "approval": _name(fields.get("approval"), 32),
        "reason": _closed(fields.get("reason", "ok"), REASONS, "reason"),
        "execution": _closed(fields.get("execution", ""), EXECUTION, "execution"),
        "verification": _closed(fields.get("verification", ""), VERIFICATION, "verification"),
        "verify_level": _name(fields.get("verify_level"), 32),
        "digest": _name(fields.get("digest"), 64),
        "grant_id": _name(fields.get("grant_id"), 32),
        "recovers": _name(fields.get("recovers"), 32),
    }


def outcomes(events: Iterable[Mapping[str, object]]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """What a reader makes of a log: the outcome of each action (by ``correlation_id``, one of OUTCOMES), and the
    actions whose events conflict, with the events in conflict.

    An event_id seen twice is read once (a copied line). An action is "rolled_back" when an undo's ``rolled_back``
    names it in ``recovers``; else "verified" or "verification_failed" by its verify; else "failed", "cancelled" or
    "completed" by its run; else "unknown" when a later start recorded ``recovered_unknown`` for it; else "attempted"
    when its effect started and no end was recorded (the run may still be going, or its end was not written: it may
    have happened); else "not_attempted". A second end of one action (two of completed, failed, cancelled and
    recovered_unknown, or verified and verification_failed both) is a conflict: listed, never resolved by overwriting,
    and the outcome is read by the order above."""
    seen: set[str] = set()
    by_action: dict[str, list[str]] = {}
    rolled_back: set[str] = set()
    for event in events:
        event_id = str(event.get("event_id", ""))
        if event_id and event_id in seen:
            continue
        seen.add(event_id)
        name = str(event.get("event", ""))
        correlation = str(event.get("correlation_id", ""))
        if name == "rolled_back" and event.get("recovers"):
            rolled_back.add(str(event["recovers"]))
        if correlation:
            by_action.setdefault(correlation, []).append(name)
    found: dict[str, str] = {}
    conflicts: dict[str, list[str]] = {}
    for correlation, names in by_action.items():
        ends = [name for name in names if name in ENDS]
        checks = [name for name in names if name in {"verified", "verification_failed"}]
        if len(ends) > 1 or len(checks) > 1:
            conflicts[correlation] = ends + checks
        found[correlation] = next((outcome for outcome, present in (
            ("rolled_back", correlation in rolled_back), ("verified", "verified" in names),
            ("verification_failed", "verification_failed" in names), ("failed", "failed" in names),
            ("cancelled", "cancelled" in names), ("completed", "completed" in names),
            ("unknown", "recovered_unknown" in names), ("attempted", "attempted" in names)) if present),
            "not_attempted")
    return found, conflicts


def unfinished(events: Iterable[Mapping[str, object]]) -> list[Mapping[str, object]]:
    """The ``attempted`` events whose action has no end (ENDS) in ``events``: in a log a crashed process left, the
    actions whose outcome is unknown."""
    attempted: dict[str, Mapping[str, object]] = {}
    ended: set[str] = set()
    for event in events:
        correlation = str(event.get("correlation_id", ""))
        if event.get("event") == "attempted" and correlation:
            attempted.setdefault(correlation, event)
        elif event.get("event") in ENDS:
            ended.add(correlation)
    return [event for correlation, event in attempted.items() if correlation not in ended]


def _closed(value: object, allowed: frozenset[str] | set[str], what: str) -> str:
    text = value.value if isinstance(value, Enum) else value
    if not isinstance(text, str) or text not in allowed:
        raise ValueError(f"{what} {value!r} is not in its closed set")
    return text


def _kinds(value: object) -> tuple[str, ...]:
    if value is None or value == "":
        return ()
    if isinstance(value, (set, frozenset, list, tuple)):
        return tuple(str(item) for item in value)
    raise ValueError(f"effects {value!r} is not a set of kinds")


_NAME_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:+-")


def _name(value: object, most: int) -> str:
    """``value`` as a name: only letters, digits and _ . : + -, at most ``most`` characters ("" for None)."""
    if value is None:
        return ""
    return "".join(character if character in _NAME_CHARACTERS else "_" for character in str(value)[:most])
