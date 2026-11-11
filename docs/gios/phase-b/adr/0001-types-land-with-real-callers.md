# ADR-0001: A new type lands only with real code that uses it

- **Status:** Accepted (Ahmad, 2026-11-11: "use the recommended defaults from Phase A", decision 1)
- **Context:** The directive suggests a first deliverable of versioned GoalSpec, TaskSpec, AgentManifest and
  CapabilityManifest (`docs-GIOS/1.md` §14). AGENTS.md §4 forbids "empty modules, stubs or placeholders for later
  milestones" and allows a `Protocol` only with two implementations. Phase A recorded the conflict
  (`docs/gios/phase-a/README.md`, "Conflicts to resolve before Phase C").

## Decision

A contract, enum, dataclass or module enters `src/voice_os/` only in the same change as production code that reads or
writes it. "Uses it" means a call on a runtime path (reachable from `__main__`), not only a test. A member of an enum
or a field of a dataclass is held to the same rule: an enum state that no current vocabulary produces is not added
(EXECUTION_STATE_MACHINE §2.3). Tests may be the *only* user of a function whose purpose is conformance (for example
the transition table, whose enforcing writer is a later unit), and the ADR or spec says so explicitly.

## Consequences

- DATA_CONTRACTS.md specifies in full only what Phase C unit 1 uses; every other contract is marked **proposed** with
  its named first user.
- `lifecycle_states.State` has 15 members, not the directive's 13 plus extras: VALIDATING, PLANNING, TIMED_OUT and
  FINALIZING wait for a writer.
- A reviewer rejects a PR that adds a type with no runtime caller.

## Alternatives considered

- *Land all directive contracts at once, unused:* rejected; it is the placeholder AGENTS.md forbids and it would be
  designed without evidence.
- *Never add contracts until a large refactor:* rejected; the leaf-first route (ADR-0005) makes small, used additions
  possible now.
