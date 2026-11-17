# Batch c1-action-registry (docs/c1-action-registry)

- Milestone: Phase C, C1 design (Ahmad's directive of 2026-11-15: Stage 0 baseline and Stage 1 design, then stop
  for approval).
- Scope: documentation only: `docs/gios/phase-c/C1_ACTION_REGISTRY.md`, `docs/gios/phase-c/C1_ACTION_INVENTORY.md`,
  the RFC-01 amendment (its §11), this batch's log entries. No code or test change.
- Checklist: Stage 0 verified [x] (8fbc3bb: 2744 passed, 0 failed); inventory [x] (146 capabilities, 60 paths
  outside the runtime); design [x]; independent review, two passes [x] (2026-11-16); Ahmad's decisions on §9 [x]
  (2026-11-16: approved on a condition) and recorded [x]; RFC-01 amendment written [x]; third independent review
  (his condition) [x] (2026-11-16: 4 errors and 11 weaknesses corrected; a re-check of the corrections found 6 small
  errors, fixed, and that last fix was not checked again); merge (needs Ahmad) [ ].
- Next: Ahmad's word on merging, and his answer on I-9's scope and on how I-1 asks (§9, still open). After that, the
  five critical fixes (I-1, I-4, I-5, I-9, I-3), each its own PR, then C1.1.
