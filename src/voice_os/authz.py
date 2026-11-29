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
- ``schedule``: a schedule of Voice OS's own kept or cancelled (state/schedules.json). No registered capability has it;
  the actor's schedule questions do (``OWNER_CONTRACTS``), which is why it joined with RFC-01 A6 (§11: "``EffectKind``
  in ``src/`` gains them only when something there produces them"). ``settings`` still waits for one.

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
that does not name the change (RFC-01 I-A5). RFC-01's ``("field", "dictate_text"): 1`` joined it with its reader (unit
A7, voice_os.phrases), with the other typing parts' pairs (GATE-2's A7+).

``CONTRACT_SCHEMA`` is the version of the contract's fields and of the contract keys each audit record carries
(voice_os.runtime.Runtime._log): raised by every change to either (C1 §9 Q4), never per action.

The gate's decision (RFC-01 unit A1): ``verdict_for`` is the rule voice_os.policy.gate applied, unchanged and in its
order, and ``Verdict`` its five answers, whose values are the gate's strings, so nothing stored or compared changes.

The effect events (C2, below): the contract of what voice_os.authgate writes into state/effects.jsonl, and its reader.

The gateway's types (RFC-01 A2, at the end): what voice_os.authgate.Gateway is asked (``AuthorisationRequest``) and
answers (``Decision``, ``Grant``, ``Refusal``), with the owner actions' contracts for its events (``OWNER_CONTRACTS``).
"""

from __future__ import annotations

import time
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Literal, get_args

EffectKind = Literal["keys", "pointer", "type", "clipboard", "spawn", "signal", "file_write", "cloud_send", "memory",
                     "network", "schedule"]
EFFECT_KINDS: frozenset[str] = frozenset(get_args(EffectKind))

Category = Literal["desktop-app-control", "browser-navigation", "browser-interaction", "filesystem", "clipboard",
                   "email-communication", "search-information", "persistent-memory", "agent-orchestration",
                   "system-configuration", "approval-cancellation", "recovery-rollback"]
CATEGORIES: frozenset[str] = frozenset(get_args(Category))

Reversible = Literal["yes", "partial", "no"]
REVERSIBLE: frozenset[str] = frozenset(get_args(Reversible))

# 1: effects (C1.1). 2: category, rollback, reversible, and the audit record's step_tier (C1.2).
CONTRACT_SCHEMA = 2

# Who asks (RFC-01's Owner): the three that ask outside the runtime, and the runtime, which joined with the gateway
# (A2, A3); field dictation with A7 and the page draft with A7+ (GATE-2: each typing part asks for its phrases); the
# listen path's prototype dictator with Q2.
Owner = Literal["actor", "forms", "writer", "runtime", "field", "page", "engine"]
OWNER_TIERS: Mapping[tuple[Owner, str], int] = MappingProxyType({
    ("actor", "forget_tasks"): 3, ("actor", "create_schedule"): 2, ("actor", "lease"): 2,
    ("actor", "resume_task"): 2, ("actor", "run_plan"): 2, ("actor", "resume_plan"): 2,
    ("actor", "rewrite_draft"): 2,
    ("forms", "fill_form"): 2, ("forms", "submit_form"): 3,
    ("writer", "replace_text"): 2,
    # RFC-01 A7 and A7+ (GATE-2): the typing parts' phrases, tier 1 from the code (voice_os.phrases).
    ("field", "dictate_text"): 1, ("writer", "type_text"): 1, ("writer", "undo_typing"): 1,
    ("page", "aim_field"): 1, ("page", "type_text"): 1,
    # RFC-01 Q2 (GATE-2): the listen path's prototype dictator (voice_os.dictate), tier 1 from the code.
    ("engine", "dictate_text"): 1,
    # GATE-2 step 4 (E2–E6): the actor's model requests, tier 2 as the same request sent to Claude is (I-1's
    # route_tier); authorised by the person's configured consent (CONSENT_PAIRS), never asked.
    ("actor", "answer_question"): 2, ("actor", "compose_text"): 2, ("actor", "write_text"): 2,
    ("actor", "plan_request"): 2, ("actor", "autopilot_round"): 2,
    # GATE-2's E7 (BC-9): the writer's undo of an approved revision, at the revision's tier (I-3's rule of equal tiers),
    # granted only as derived from that revision's approved decision (DERIVED_PAIRS), never asked.
    ("writer", "restore_text"): 2,
    # GATE-2's E8 (BC-10): cancelling every schedule asks first, at the tier of create_schedule; cancelling one named
    # schedule stays unasked, a tier-1 decision of its own.
    ("actor", "cancel_schedules"): 2, ("actor", "cancel_schedule"): 1,
    # GATE-2's E1 (BC-8): the add-on store lookup while planning, tier 1 from the code (network).
    ("runtime", "addon_lookup"): 1,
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
#   failed               the run raised (after ``attempted`` it may have       FAILED; never "did not happen" unless
#                        partly happened: a consented send's ``failed`` may    its reason is ``unreached`` (a send no
#                        mean its content reached a provider)                  request of which provably left)
#   cancelled            the run ended by Stop or its own time limit           CANCELLED (UNCONFIRMED for execution
#                        (execution: not_started, the effect never began;      unknown); after ``attempted`` it may
#                        cancelled, it may have partly happened; unknown, its  have partly happened, unless
#                        work may have been done after its limit; returned,    not_started: it is never "did not
#                        its effect ran to its end before Stop was seen, and   happen" otherwise; after a returned
#                        its proof follows: ``verified`` or                    one, its proof decides: COMPLETED or
#                        ``verification_failed``). The action says which       FAILED, read "verified" or
#                        (cancel.Ended's started and returned, fix round 4,    "verification_failed" with no
#                        the N6 decision); the gateway never infers it         conflict
#   verified             the capability's own verify proved it                 COMPLETED (record_completed's rule)
#   verification_failed  its verify did not prove it                           FAILED
#   rolled_back          an undo that names this action (AuthorisationRequest — : written on the undo's own chain,
#                        .undoes_action) ran and was verified                   naming the original in ``recovers``;
#   rollback_failed      that undo raised, was cancelled or not verified        the original's State stays as it was
#
# An undo is never inferred from capability names (``Capability.rollback`` is declared per capability, not per use:
# ``page_control`` both undoes an opened site and scrolls; the C2 review's C2-1). The two rollback events are written
# only for a step whose caller names the action it undoes by its correlation id, and only when that action declared
# this step's capability as its rollback; no caller in src names one yet (GATE-2's E7, the writer's undo, is the first).
#   recovered_unknown    a later start found its ``attempted`` with no end     UNCONFIRMED: may have happened
#
# "completed" never comes from a request or an authorisation, only from a run that returned; "verified" only from the
# capability's verify, with its level. A failed write of an event never means the effect did not happen: an
# ``attempted`` with no end reads as "attempted" (still running, or its end was not recorded), and as "unknown" once a
# later start has recorded ``recovered_unknown`` for it.
#
# No field holds arguments, a summary, dictated or page text, a token or a verify's evidence string: only names from
# the code, ids and closed sets. Not even a digest of the arguments (C2-10): an unkeyed digest of a search, a file name
# or typed text lets anyone holding the file confirm a guess; ``grant_id`` and ``approval`` link an event to its
# question in the approvals trail.

# 2: the writer's ``run`` (C2-9) and each try's ``attempt`` (C2-3), and no ``digest`` (C2-10); see EVENT_FIELDS.
EFFECT_EVENT_SCHEMA = "aios.effect-event/2"
EffectEvent = Literal["requested", "authorized", "denied", "attempted", "completed", "failed", "cancelled", "verified",
                      "verification_failed", "rolled_back", "rollback_failed", "recovered_unknown"]
EFFECT_EVENTS: frozenset[str] = frozenset(get_args(EffectEvent))
# Every event has every field ("" where it does not apply; ``tier`` None for a tier that was not one). ``seq``, ``pid``
# and ``run`` are the writer's: ``seq`` counts up by one per event of one log, so (pid, seq) orders one process's
# events exactly; across processes, ``ts`` (UTC, milliseconds) orders them. ``run`` names the writer for crash
# recovery: the boot, the process's start and a nonce of the log (authgate.EffectLog), so an attempt is called
# unknown only when the process that wrote it is gone, and a reused pid is never taken for it.
# ``attempt`` numbers the tries of one action from 1 (a step that may be tried again, the runtime's _attempts): its
# attempted, its end (completed, failed, cancelled, recovered_unknown), its verify and an undo's rollback event carry
# it; the decision's events (requested, authorized, denied) carry 0.
EVENT_FIELDS = ("schema", "ts", "seq", "pid", "run", "event", "event_id", "correlation_id", "attempt", "task_id",
                "step_id", "action_id",
                "owner", "capability", "tier", "effects", "category", "reversible", "rollback", "verdict",
                "authorization", "approval", "reason", "execution", "verification", "verify_level", "grant_id",
                "recovers")
# ``lost``, the writer's too, on one event only: the first a log writes after it had to drop events it kept back
# (authgate.KEPT of them wait while its locks are not free; past that the oldest go), with how many it dropped since
# the last event it wrote (the C2 re-check's R2). Not in EVENT_FIELDS, which every event has: absent otherwise, so a
# reader that does not know it reads every event, and every outcome, as before, and the schema stays 2.
LOST = "lost"
# ``route`` and ``sends``: a consented model request's, on its ``authorized`` and ``attempted`` only (GATE-2 fix round 1,
# the consent review's L-3): where it may go (llm.route_label: the concrete cloud models, or "local") and the kinds of
# content it carries (SENT_KINDS, voice_os.consent's). ``model``, on its ``completed`` only (fix round 2, for Ahmad to
# confirm): the model that answered it, in every mode: since fix round 4 the configured name the chain asked
# (assistant.Answer.asked, "<provider>:<model>"), never the provider's reply, and kept only in an id's shape (fix round
# 3, N7). Like ``lost`` they are not in
# EVENT_FIELDS: absent from every other event, so a reader that does not know them reads every event and every outcome
# as before, and the schema stays 2.
CONSENT_FIELDS = ("route", "sends", "model")
SENT_KINDS: frozenset[str] = frozenset({"words", "title", "screen_text", "command_output", "results", "page_text",
                                        "files", "choices"})
_ROUTE = re.compile(r"[A-Za-z0-9 ./:_,-]+")
_MODEL_ID = re.compile(r"[A-Za-z0-9._:/@+-]{1,80}")
EVENT_STATES: Mapping[str, str] = MappingProxyType({
    "requested": "ready", "authorized": "ready", "denied": "blocked", "attempted": "running",
    "completed": "verifying", "failed": "failed", "cancelled": "cancelled", "verified": "completed",
    "verification_failed": "failed", "rolled_back": "", "rollback_failed": "", "recovered_unknown": "unconfirmed",
})
# ``reason``. A decision's: ok, lease, spoken, tier4, unknown (no such capability or owner, or a tier that is not an
# int from 0 to 4), owner_tier (a code tier its pair does not list, or below it), seconds, revoked, read_only, dry_run,
# unrecorded (the effect log cannot be written), error (the decision itself raised). A question's or grant's end:
# approvals' gone, expired, phrase, changed; rejected; dropped (Stop, or a newer question); forged (not a grant the
# gateway issued); used (no use left); stopped (Stop came first: the grant was removed, or the effect had not started
# when it came); timed_out (the step's own time limit came while its attempted was written, so it did not start);
# after_limit (a run that did its work after its time limit and was then refused its record, so its
# outcome is unknown, C2-5); source (a registry tier asked by an owner other than the runtime); scope (an effect scope wider than
# the grant's declared effects). A run's: raised, cancelled, not_verified, interrupted (refused part way by the effect
# guard: its grant ended while it ran); for a consented send no model answered, unreached (no request of it provably
# left: nothing was ready, a refused connection, a name that did not resolve) or sent_no_answer (anything else, an HTTP
# error or a time-out after connecting among them: its content may have reached a provider; the C2 re-check 2's N5).
# A grant given up unused: released (its caller returned before acting),
# changed (what it was for changed before it ran: its target, the desktop, its prepared spec). A recovery's: no_end.
REASONS: frozenset[str] = frozenset({
    "ok", "lease", "spoken", "tier4", "unknown", "owner_tier", "seconds", "revoked", "read_only", "dry_run",
    "unrecorded", "error", "gone", "expired", "phrase", "changed", "rejected", "dropped", "forged", "used", "raised",
    "cancelled", "not_verified", "no_end", "stopped", "source", "scope", "interrupted", "released", "after_limit",
    "timed_out", "consent", "no_consent", "undo", "unreached", "sent_no_answer",
})
AUTHORIZATION: frozenset[str] = frozenset({"", "granted", "refused"})
# ``not_started``: ``attempted`` was written, then Stop came before the effect began (Gateway.executing, or the action
# saying it did nothing), so it did not run. ``returned`` on a ``cancelled``: the effect ran to its end before Stop was
# seen, and its proof follows (fix round 5, the C2 re-check 4's N9).
EXECUTION: frozenset[str] = frozenset({"", "started", "returned", "raised", "cancelled", "unknown", "not_started"})
# ``reported``: the run's own reply is all its check saw (verify_level self_reported): an ok that is not proved.
VERIFICATION: frozenset[str] = frozenset({"", "proved", "not_proved", "reported"})
VIA: frozenset[str] = frozenset({"auto", "spoken", "lease", "consent", "undo"})
# The owner actions' categories that no registered capability has (C1 §3.3), as OWNER_CONTRACTS declares them.
OWNER_CATEGORIES: frozenset[str] = frozenset({"text-entry-dictation", "task-scheduling"})
# The events that end an attempt, and what a reader makes of an action (``outcomes``).
ENDS: frozenset[str] = frozenset({"completed", "failed", "cancelled", "recovered_unknown"})
OUTCOMES = ("not_attempted", "attempted", "unknown", "completed", "failed", "cancelled", "verification_failed",
            "verified", "rolled_back")


def event_state(event: Mapping[str, object]) -> str:
    """The lifecycle_states.State value an event means for its action ("" for the rollback events)."""
    name = str(event.get("event", ""))
    if name == "cancelled" and event.get("execution") == "unknown":
        return "unconfirmed"
    if name == "requested" and event.get("verdict") in {Verdict.ASK.value, Verdict.ASK_NAMED.value}:
        return "waiting_approval"
    if name == "denied" and event.get("verdict") == Verdict.PREVIEW.value:
        return "previewed"
    return EVENT_STATES[name]


def effect_event(event: str, **fields: object) -> dict[str, object]:
    """One event with every field of EVENT_FIELDS but the writer's ``seq``, ``pid`` and ``run``. The closed sets are
    checked (ValueError on a value outside them, which only a change to the code can produce); a name or an id is kept
    only when it has the shape of one (``_SHAPES``: a capability's name, a hex id, a task or step id, a time), else it
    is "", so no sentence, page text or argument reaches the file, not even as words joined by underscores (C2-12)."""
    if event not in EFFECT_EVENTS:
        raise ValueError(f"not an effect event: {event!r}")
    unknown = set(fields) - set(EVENT_FIELDS) - {"seq", "pid", "run"} - set(CONSENT_FIELDS)
    if unknown:
        raise ValueError(f"not effect event fields: {sorted(unknown)}")
    tier = fields.get("tier")
    built = {
        "schema": EFFECT_EVENT_SCHEMA,
        "ts": _name(fields.get("ts"), 40, "ts"),
        "event": event,
        "event_id": _name(fields.get("event_id"), 32, "event_id"),
        "correlation_id": _name(fields.get("correlation_id"), 32, "correlation_id"),
        "attempt": attempt if type(attempt := fields.get("attempt")) is int and attempt >= 0 else 0,
        "task_id": _name(fields.get("task_id"), 80, "task_id"),
        "step_id": _name(fields.get("step_id"), 80, "step_id"),
        "action_id": _name(fields.get("action_id"), 80, "action_id"),
        "owner": _name(fields.get("owner"), 16, "owner"),
        "capability": _name(fields.get("capability"), 64, "capability"),
        "tier": tier if type(tier) is int and 0 <= tier <= NEVER else None,
        "effects": sorted({_closed(kind, EFFECT_KINDS, "effect") for kind in _kinds(fields.get("effects"))}),
        "category": _closed(fields.get("category", ""), {"", *CATEGORIES, *OWNER_CATEGORIES}, "category"),
        "reversible": _closed(fields.get("reversible", ""), {"", *REVERSIBLE}, "reversible"),
        "rollback": _name(fields.get("rollback"), 64, "rollback"),
        "verdict": _closed(fields.get("verdict", ""), {"", *(verdict.value for verdict in Verdict)}, "verdict"),
        "authorization": _closed(fields.get("authorization", ""), AUTHORIZATION, "authorization"),
        "approval": _name(fields.get("approval"), 32, "approval"),
        "reason": _closed(fields.get("reason", "ok"), REASONS, "reason"),
        "execution": _closed(fields.get("execution", ""), EXECUTION, "execution"),
        "verification": _closed(fields.get("verification", ""), VERIFICATION, "verification"),
        "verify_level": _name(fields.get("verify_level"), 32, "verify_level"),
        "grant_id": _name(fields.get("grant_id"), 32, "grant_id"),
        "recovers": _name(fields.get("recovers"), 32, "recovers"),
    }
    answered = fields.get("model")
    if answered:
        # The model that answered a consented send, on its ``completed`` (fix round 2: entry 60's gap), in every mode.
        # It comes from the provider's reply, so only an id's shape is kept (fix round 3, the C2 re-check 2's N7: no
        # sentence in any field, C2-12): no space, at most 80 characters of [A-Za-z0-9._:/@+-]; anything else is "".
        text = str(answered)
        built["model"] = text if _MODEL_ID.fullmatch(text) else ""
    route, sends = fields.get("route"), fields.get("sends")
    if route or sends:
        text = str(route or "")
        built["route"] = text if len(text) <= 600 and _ROUTE.fullmatch(text) else ""
        built["sends"] = ",".join(sorted({_closed(kind, SENT_KINDS, "sends") for kind in str(sends or "").split(",")
                                          if kind}))
    return built


# The events that belong to one try of an action (``attempt`` from 1); the others are its decision's (attempt 0).
ATTEMPT_EVENTS: frozenset[str] = frozenset({"attempted", "completed", "failed", "cancelled", "verified",
                                            "verification_failed", "recovered_unknown"})


def _attempt_of(event: Mapping[str, object]) -> int:
    """The try an event belongs to: its ``attempt``; 1 for a try's event that has none (schema 1)."""
    attempt = event.get("attempt")
    if type(attempt) is int and attempt >= 1:
        return attempt
    return 1 if event.get("event") in ATTEMPT_EVENTS else 0


def conforms(event: Mapping[str, object]) -> bool:
    """Whether ``event`` still holds only the contract's values in its closed fields (after a redaction, C2-7)."""
    try:
        return (event.get("schema") == EFFECT_EVENT_SCHEMA and event.get("event") in EFFECT_EVENTS
                and event.get("verdict") in {"", *(verdict.value for verdict in Verdict)}
                and event.get("authorization") in AUTHORIZATION and event.get("reason") in REASONS
                and event.get("execution") in EXECUTION and event.get("verification") in VERIFICATION
                and event.get("category") in {"", *CATEGORIES, *OWNER_CATEGORIES}
                and event.get("reversible") in {"", *REVERSIBLE}
                and set(_kinds(event.get("effects"))) <= EFFECT_KINDS
                and (event.get("tier") is None or type(event.get("tier")) is int)
                and type(event.get("attempt")) is int)
    except (TypeError, ValueError):
        return False


def outcomes(events: Iterable[Mapping[str, object]]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """What a reader makes of a log: the outcome of each action (by ``correlation_id``, one of OUTCOMES), and the
    actions whose events conflict, with the events in conflict.

    An event_id seen twice is read once (a copied line). An action is "rolled_back" when an undo's ``rolled_back``
    names it in ``recovers``. Otherwise its outcome is its last try's (the highest ``attempt``; a step tried again
    after "did not open." has two, C2-3): "verified" or "verification_failed" by its verify; else "failed",
    "cancelled" or "completed" by its run, a ``cancelled`` whose execution is unknown (work done after its time limit,
    C2-5) reading "unknown"; else "unknown" when a later start recorded ``recovered_unknown`` for it;
    else "attempted" when its effect started and no end was recorded (the run may still be going, or its end was not
    written: it may have happened); and "not_attempted" for an action no try of which began. A second end of one try
    (two of completed, failed, cancelled and recovered_unknown, or verified and verification_failed both, with the
    same ``attempt``) is a conflict: listed, never resolved by overwriting, and the outcome is read by the order
    above. Ends of different tries are no conflict.

    Both kinds of ``cancelled`` read "cancelled" alike: one whose execution is ``not_started`` (Stop met the action
    before its effect) and one whose execution is ``cancelled`` or ``returned`` (Stop met it while it ran, or after its
    effect returned). The outcome says that Stop ended the action; its events tell the two apart by ``execution``, and
    a reader that needs to know reads those (the C2 re-check 4's information; GATE-3 step 0: acceptable as it is)."""
    seen: set[str] = set()
    tries: dict[str, dict[int, list[str]]] = {}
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
            unknown_end = name == "cancelled" and event.get("execution") == "unknown"
            tries.setdefault(correlation, {}).setdefault(_attempt_of(event), []).append(
                "cancelled_unknown" if unknown_end else name)
    found: dict[str, str] = {}
    conflicts: dict[str, list[str]] = {}
    for correlation, by_try in tries.items():
        for names in by_try.values():
            ends = [name.removesuffix("_unknown") if name == "cancelled_unknown" else name for name in names
                    if name in ENDS or name == "cancelled_unknown"]
            checks = [name for name in names if name in {"verified", "verification_failed"}]
            if len(ends) > 1 or len(checks) > 1:
                conflicts.setdefault(correlation, []).extend(ends + checks)
        last = by_try[max(by_try)] if max(by_try) >= 1 else []
        found[correlation] = next((outcome for outcome, present in (
            ("rolled_back", correlation in rolled_back), ("verified", "verified" in last),
            ("verification_failed", "verification_failed" in last), ("failed", "failed" in last),
            ("unknown", "cancelled_unknown" in last), ("cancelled", "cancelled" in last),
            ("completed", "completed" in last), ("unknown", "recovered_unknown" in last),
            ("attempted", "attempted" in last)) if present),
            "not_attempted")
    return found, conflicts


def unfinished(events: Iterable[Mapping[str, object]]) -> list[Mapping[str, object]]:
    """The ``attempted`` events whose try has no end (ENDS) in ``events``: in a log a crashed process left, the tries
    whose outcome is unknown. A try is its action's ``correlation_id`` and its ``attempt``, so the end of a first try
    never ends the second (C2-3)."""
    attempted: dict[tuple[str, int], Mapping[str, object]] = {}
    ended: set[tuple[str, int]] = set()
    for event in events:
        key = (str(event.get("correlation_id", "")), _attempt_of(event))
        if event.get("event") == "attempted" and key[0]:
            attempted.setdefault(key, event)
        elif event.get("event") in ENDS:
            ended.add(key)
    return [event for key, event in attempted.items() if key not in ended]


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


# The shape each name or id field must have to be kept (C2-12): a capability's name (as the registry's 160 are), an
# owner, a verify level, an id (uuid4 hex, or a part of one: lower-case letters and digits only), a request or lease
# id or "auto", a task, step or action id (an id, a capability's name, "<id>-<n>" or "<id>:<n>"), and a UTC time.
_SHAPES: Mapping[str, re.Pattern[str]] = MappingProxyType({
    "capability": re.compile(r"[a-z][a-z0-9_]*"), "rollback": re.compile(r"[a-z][a-z0-9_]*"),
    "owner": re.compile(r"[a-z]+"), "verify_level": re.compile(r"[a-z_]+"),
    "event_id": re.compile(r"[0-9a-z]+"), "correlation_id": re.compile(r"[0-9a-z]+"),
    "grant_id": re.compile(r"[0-9a-z]+"), "recovers": re.compile(r"[0-9a-z]+"),
    "approval": re.compile(r"[0-9a-z]+"),
    "task_id": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*"), "step_id": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*"),
    "action_id": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*"),
    "ts": re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z"),
})


def _name(value: object, most: int, field: str) -> str:
    """``value`` when it has its field's shape (``_SHAPES``) and at most ``most`` characters; "" otherwise (and for
    None): never a part of a sentence."""
    if value is None:
        return ""
    text = str(value)
    return text if len(text) <= most and _SHAPES[field].fullmatch(text) else ""


# ------------------------------------------------------------------ RFC-01 A2: what the gateway is asked and gives
#
# voice_os.authgate.Gateway decides with these (RFC-01 §4.2). A ``Grant`` is made only there (an AST test, T3) and is
# valid only by identity in its table: a copy is not the grant.

TierSource = Literal["registry", "code"]
Via = Literal["auto", "spoken", "lease", "consent", "undo"]
OWNERS: frozenset[str] = frozenset(get_args(Owner))
# How long a question may wait, in seconds: the runtime's, the forms' and the writer's 15, the actor's 30
# (dictation.CONFIRM_SECONDS). A request with another value is refused, so the expiries stay constants of the code.
# RFC-01 §4.2 also named 20, which no caller asks (ADR-0001: a member nothing produces is not added).
ALLOWED_SECONDS: frozenset[float] = frozenset({15.0, 30.0})
# The most uses an auto grant may have: a step of tier 0 or 1 that may be tried again (its retry limit, plus one).
MAX_USES = 8
# What an owner action does, for the effect events (C2): its effects, its category and whether it can be undone, as
# tests/test_c1_owners.py's table of the paths declares the path that acts with its pair. A pair gains its entry with
# its gateway unit (the forms A4, the writer A5; the actor's with A6).
# The actor's (A6) are what its question's approve does itself: deleting stored tasks, keeping a schedule, moving a
# stopped task's record on, a draft sent to cloud models; a lease changes only what may be approved; run_plan only hands
# steps to the runtime, each with its own decision (``DELEGATED_PAIRS``).
OWNER_CONTRACTS: Mapping[tuple[Owner, str], tuple[frozenset[EffectKind], str, Reversible]] = MappingProxyType({
    ("forms", "fill_form"): (frozenset({"type"}), "browser-interaction", "partial"),
    ("forms", "submit_form"): (frozenset({"network", "pointer"}), "browser-interaction", "no"),
    ("writer", "replace_text"): (frozenset({"clipboard", "keys", "pointer", "type"}), "text-entry-dictation", "yes"),
    ("actor", "forget_tasks"): (frozenset({"memory"}), "persistent-memory", "no"),
    ("actor", "create_schedule"): (frozenset({"schedule"}), "task-scheduling", "yes"),
    ("actor", "lease"): (frozenset(), "approval-cancellation", "yes"),
    ("actor", "resume_task"): (frozenset({"memory"}), "agent-orchestration", "partial"),
    ("actor", "run_plan"): (frozenset(), "agent-orchestration", "partial"),
    ("actor", "resume_plan"): (frozenset({"memory"}), "agent-orchestration", "partial"),
    ("actor", "rewrite_draft"): (frozenset({"cloud_send"}), "text-entry-dictation", "partial"),
    # A7, A7+: what one phrase of each typing part may do (its window brought forward is "pointer").
    ("field", "dictate_text"): (frozenset({"clipboard", "keys", "pointer", "type"}), "text-entry-dictation", "partial"),
    ("writer", "type_text"): (frozenset({"clipboard", "keys", "pointer", "type"}), "text-entry-dictation", "yes"),
    ("writer", "undo_typing"): (frozenset({"keys", "pointer"}), "text-entry-dictation", "yes"),
    ("page", "aim_field"): (frozenset({"keys", "pointer"}), "browser-interaction", "yes"),
    ("page", "type_text"): (frozenset({"clipboard", "keys", "pointer", "type"}), "text-entry-dictation", "partial"),
    ("engine", "dictate_text"): (frozenset({"keys", "pointer", "type"}), "text-entry-dictation", "partial"),
    # Step 4: what a model request does is send (what was sent cannot be taken back).
    ("actor", "answer_question"): (frozenset({"cloud_send"}), "search-information", "partial"),
    ("actor", "compose_text"): (frozenset({"cloud_send"}), "text-entry-dictation", "partial"),
    ("actor", "write_text"): (frozenset({"cloud_send"}), "text-entry-dictation", "partial"),
    ("actor", "plan_request"): (frozenset({"cloud_send"}), "agent-orchestration", "partial"),
    ("actor", "autopilot_round"): (frozenset({"cloud_send"}), "agent-orchestration", "partial"),
    ("writer", "restore_text"): (frozenset({"clipboard", "keys", "pointer", "type"}), "text-entry-dictation", "partial"),
    ("actor", "cancel_schedules"): (frozenset({"schedule"}), "task-scheduling", "no"),
    ("actor", "cancel_schedule"): (frozenset({"schedule"}), "task-scheduling", "no"),
    ("runtime", "addon_lookup"): (frozenset({"network"}), "search-information", "partial"),
})
# Owner actions authorised only by a single-use grant derived from the approved action they undo (GATE-2's E7): the
# request names it (``undoes_action``), and the gateway grants one only when that action completed on it and declared
# this action as its rollback, once; otherwise it is refused, never asked.
DERIVED_PAIRS: frozenset[tuple[str, str]] = frozenset({("writer", "restore_text")})
# The approved action each derived undo may be derived from (GATE-2 fix round 1, the auth review's M-2): the writer's
# restore_text only from the writer's own replace_text.
DERIVED_FROM: dict[tuple[str, str], tuple[str, str]] = {("writer", "restore_text"): ("writer", "replace_text")}
# The consented model requests whose answer is only ever typed (compose, "write … here"): refused in read-only mode,
# which refuses that typing, so nothing is sent for a text that could not be written (GATE-2 fix round 1, the consent
# review's I-1). The others (the free question, the plan request, the autopilot's rounds) are sent in every mode.
TYPED_SENDS: frozenset[tuple[str, str]] = frozenset({("actor", "compose_text"), ("actor", "write_text")})
# The model requests whose authorisation is the person's configured consent (GATE-2 step 4, Ahmad 2026-11-18): the
# gateway grants one only for a Consent of the policy (voice_os.consent.decide) that names the request's route and
# every kind of content it sends, and refuses nothing; asked in no mode, since the configuration decides in every mode
# (the 2026-11-14 read-only rule concerns persistent changes). Reviewed like OWNER_TIERS.
CONSENT_PAIRS: frozenset[tuple[str, str]] = frozenset({
    ("actor", "answer_question"), ("actor", "compose_text"), ("actor", "write_text"), ("actor", "plan_request"),
    ("actor", "autopilot_round")})


@dataclass(frozen=True)
class Consent:
    """The person's configured consent for one model request (GATE-2 step 4), as the policy computed it at decision
    time (voice_os.consent.decide, made only there, and only through ``Gateway.consent``, which accepts no other: by
    identity and once, the consent review's M-1): ``purpose``; the concrete ``route`` it may reach (llm.route_label,
    "local" when nothing leaves); the ``kinds`` of content it sends; ``refused``, the kind its switch does not let go
    ("" when every kind may)."""

    purpose: str
    route: str
    kinds: frozenset[str]
    refused: str = ""
# Owner actions whose approve only hands steps to the runtime, which decides each of them in the session's own mode
# (voice_os.policy.ACTOR_QUESTIONS' DELEGATED class): the gateway asks them in every mode, read-only and dry-run
# included, as they were asked before it (RFC-01 §9, BC-1: "Resume / run-plan questions are still asked in read-only
# mode, because their steps are each gated"). Reviewed like OWNER_TIERS (I-A5): a pair here is never one that acts.
DELEGATED_PAIRS: frozenset[tuple[str, str]] = frozenset({("actor", "run_plan"), ("actor", "resume_plan")})


@dataclass(frozen=True)
class AuthorisationRequest:
    """What a caller asks the gateway (RFC-01 §4.2). ``tier`` comes from voice_os.registry.tier_for (``tier_source``
    "registry", the runtime's steps only, never below the capability's registered tier) or from OWNER_TIERS ("code",
    never below the table's tier); ``arguments`` are digested (voice_os.approvals.digest), never kept or
    written; ``summary`` is what the person hears, never kept or written. ``effects``, ``category``, ``reversible``,
    ``rollback``: the capability's contract (a code request's come from OWNER_CONTRACTS); ``undoes_action``: the
    correlation id of the one action this one undoes, when its caller names it (never inferred). ``ask_now`` False: the caller prepares what the question covers after the
    verdict and asks with Gateway.ask. ``uses``: the auto grant's uses (a step's tries); ``lifetime``: how long the
    action may take, which the grant lives past by authgate.GRACE."""

    owner: Owner
    capability: str
    tier: int | None
    tier_source: TierSource
    arguments: Mapping[str, Any]
    summary: str
    seconds: float
    read_only: bool
    dry_run: bool
    effects: frozenset[str] = frozenset()
    category: str = ""
    reversible: str = ""
    rollback: str = ""
    undoes_action: str = ""
    task_id: str = ""
    step_id: str = ""
    action_id: str = ""
    project: str = ""
    target: str = ""
    unattended: bool = False
    ask_now: bool = True
    uses: int = 1
    lifetime: float = 0.0
    on_drop: Callable[[], None] | None = None
    clock: Callable[[], float] = time.monotonic
    # A model request's consent (CONSENT_PAIRS); None for every other request.
    consent: Consent | None = None


@dataclass(frozen=True)
class Scope:
    """What a grant covers: one capability, the digest of one exact prepared action, and the target and project."""

    capability: str
    digest: str
    target: str = ""
    project: str = ""


@dataclass(frozen=True, eq=False)
class Grant:
    """Permission to act once (``uses`` times for a step's tries), until ``expires_at`` (monotonic). Identity, not
    equality: only the object the gateway issued is the grant. ``decision_id`` is its action's correlation id (C2),
    ``approval`` the approvals request id, the lease id, or "auto"."""

    grant_id: str
    owner: Owner
    scope: Scope
    tier: int
    via: Via
    expires_at: float
    uses: int = 1
    decision_id: str = ""
    approval: str = ""
    verdict: Verdict = Verdict.ALLOW
    effects: frozenset[str] = frozenset()
    category: str = ""
    reversible: str = ""
    rollback: str = ""
    undoes_action: str = ""
    task_id: str = ""
    step_id: str = ""
    action_id: str = ""
    # A consented model request's: the route it may reach and the kinds of content it may send (GATE-2 step 4).
    route: str = ""
    sends: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Decision:
    """The gateway's answer: the verdict, the tier it applied, why (authz.REASONS), the action's id, and a grant (an
    allow or a lease) or the question that waits (``request``, a voice_os.approvals.Request)."""

    verdict: Verdict
    tier: int
    reason: str
    decision_id: str = ""
    grant: Grant | None = None
    request: Any = None
    asked: AuthorisationRequest | None = None
    lease: str = ""
    # How many Stops the gateway had seen when it decided: a decision older than the last Stop is never asked.
    generation: int = 0


@dataclass(frozen=True)
class Refusal:
    """Why words did not grant a question: approvals.GONE, EXPIRED, PHRASE, CHANGED, or "revoked"."""

    why: str
