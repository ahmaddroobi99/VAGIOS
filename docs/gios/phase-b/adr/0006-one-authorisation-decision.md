# ADR-0006: One authorisation decision that every acting path calls

- **Status:** Proposed (no code until Ahmad accepts it)
- **See:** [RFC-01](../../rfcs/RFC-01-unified-authorization-gateway.md) (design approved 2026-11-11; implementation not approved)
- **Context:** `policy.gate` (`policy.py:6-18`) has one call site, `Runtime._begin_step` (`runtime.py:587`). Forms
  (`forms.py`), the actor's own questions (`ptt.py:1191` ask, `1216` grant), draft revision (`writing.py`) ask the same
  `approvals.Broker` without `gate`; the field-send path binds its words with `dictation.words_digest`
  (SECURITY_BOUNDARY_MAP §3; debt D6).

## Decision (proposed)

Add one function, `authorise(request) -> Decision`, in a leaf module, that composes the existing pieces in a fixed
order: tier from `registry.tier_for` (computed by the caller and passed in; never from model output), `policy.gate`,
and, for confirm decisions, the broker ask. Every acting path calls it; the existing askers are migrated one per unit.
A test counts the call sites of `Broker.ask` outside `authorise` and must see the number go down, never up.

## Consequences

- The tier source, the phrases ("approve", "approve submit") and the 15 s / 30 s expiries do not change.
- The prototype `voice-os listen` path (debt D14) either calls it or stays refused for tier ≥ 1; Ahmad decides.

## Alternatives considered

- *Leave the askers separate, add tests only:* weaker; a new path would still be free to skip `gate`.
