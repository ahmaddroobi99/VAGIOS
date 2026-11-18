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
"""

from __future__ import annotations

from collections.abc import Mapping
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
