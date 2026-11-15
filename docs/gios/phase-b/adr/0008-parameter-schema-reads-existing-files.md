# ADR-0008: A typed parameter schema that reads today's files unchanged

- **Status:** Proposed
- **See:** [RFC-03](../../rfcs/RFC-03-typed-versioned-configuration.md) (design approved 2026-11-11; implementation not approved)
- **Context:** `report.load_settings` (`report.py:64-95`) and `motion.load_motion` (`motion.py:41`) parse the same
  `config/agent.txt`; unknown names and bad values silently keep defaults; there is no version, no report of what was
  ignored, and many limits are constants (`runtime.py:47`, `ptt.py:119`, `orchestrator.py:59-60`,
  `autopilot.py:77-79`) (debt D9).

## Decision (proposed)

A leaf `parameters` module declares each parameter (name, type, default, range, scope, mutability, security class,
source file) per PARAMETER_SCHEMA.md, reads the existing files **in their existing line format**, returns the same
values the current loaders return, and additionally reports unknown names and rejected values. The existing loaders
become thin readers of it, one per unit, with their current tests unchanged. Security-class parameters (tiers,
approval phrases, consent defaults' meaning) are not parameters: they are code.

## Consequences

- No file is rewritten or renamed; no new file is required.
- `./voice-os check` can later print the ignored lines (a visible change, its own unit).

## Alternatives considered

- *A new TOML/YAML file:* rejected; a migration of the person's config with no measured benefit, and a new dependency.
