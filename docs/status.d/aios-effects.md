# Batch aios-effects (aios/effects)

- Milestone: the AIOS program's EFFECTS workstream (`docs/aios/GENERAL_OS_DESIGN.md` §7): C1.1, C1.2, C1.3 and C1.5
  of `docs/gios/phase-c/C1_ACTION_REGISTRY.md`, then the catalog and `docs/ARCHITECTURE.md`. Base `0733483`. Ahmad,
  2026-11-17: "Just make it voice to action — effect model."
- Scope: `voice_os.authz` (new leaf), `Capability.effects` on all 146, `stores` becomes the `memory` effect, the audit
  record's contract keys; `tests/test_c1_contracts.py` (conformance, decision table, tier pins, direct phrases, audit
  keys and readers); `tests/fixtures/direct-phrases.txt`.
- Checklist:
  - C1.1 [ ] (in progress); C1.2 [ ]; C1.3 [ ]; C1.5 [ ]; catalog and ARCHITECTURE.md [ ];
  - whole suite per step [ ]; gate per commit [ ];
  - independent review [ ]; Ahmad's word on the decisions marked "for Ahmad to confirm" [ ]; merge (needs Ahmad) [ ].
- Next: C1.1's gate and commit.
- Not started: C1.4 (argspec), skipped unless everything else is done and green.
