# ADR-0005: New contracts live in leaf modules

- **Status:** Accepted for Phase C unit 1
- **Context:** `contracts.py` is not a leaf: it defers into `dictation`, `pagecontrol` and `targets`, and it is inside
  the 62-module runtime component (DEPENDENCY_GRAPH §2, §3; re-measured on `5f3afbf`). Only 13 modules import nothing
  from `voice_os`, among them `paths`, `cancel`, `text`, `policy`, `recall`.

## Decision

Every new contract module imports nothing from `voice_os` — not at module level, not deferred, not under
`TYPE_CHECKING`. It may import the standard library only. Existing modules import it; adapters from old types to new
ones live in the old modules (or in a new adapter module), never in the leaf. A test parses the leaf with `ast` and
fails on any `voice_os` import.

## Consequences

- The leaf can be imported by packs at load time without the half-built-module problem (`packs.py:13-16`).
- `lifecycle_states` cannot call `contracts.classify`; it maps `Outcome` *values* (strings), and `audit` does the
  `classify` call. That keeps the dependency direction contracts → lifecycle_states possible later.
- `recall` stays a leaf-only importer (it imports `lifecycle_states` and the standard library).

## Alternatives considered

- *Extract a clean core from `contracts.py`:* rejected for now; its deferred imports would have to be cut first,
  which touches the composition root.
