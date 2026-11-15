# ADR-0007: One `QuotedData` type for untrusted text sent to a model

- **Status:** Proposed
- **See:** [RFC-02](../../rfcs/RFC-02-trusted-untrusted-data-types.md) (design approved 2026-11-11; implementation not approved)
- **Context:** Untrusted text is quoted by several helpers with different rules: `autopilot._data`
  (`autopilot.py:164-169`: scrubbed, `</data>` defused, cut), `agentjobs._as_data`, `_quoted_tests`, `_quoted_answer`
  (`agentjobs.py:485-512`: tags withheld in any spelling, no angle bracket left), `supervise.quoted`
  (`supervise.py:179`), and prompt rules in `taskplan` (`taskplan.py:471`, `505`, `516`) (debt D7).

## Decision (proposed)

A frozen `QuotedData(source, text)` in a leaf module, constructed only by one function that applies the strongest
current rule set (secret scrub as `files.scrub_text`/`llm.scrub`, every tag-like sequence neutralised, a length cap,
a source label). The model client accepts untrusted content only as `QuotedData`; a plain `str` stays the person's
own words or code-made text. Migration is one caller per unit, each with the existing injection tests unchanged.

## Consequences

- `test_injection`, `test_cross_safety` and the benchmark injection workflows stay the acceptance tests.
- The scrub must stay importable from a leaf: the leaf takes the scrub function as a parameter or the secret patterns
  move to a leaf first (decided in the implementing unit).

## Alternatives considered

- *Keep per-caller helpers, document the rule:* rejected; the rules have already diverged.
