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

``CONTRACT_SCHEMA`` is the version of the contract's fields and of the contract keys each audit record carries
(voice_os.runtime.Runtime._log): raised by every change to either (C1 §9 Q4), never per action.
"""

from __future__ import annotations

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
