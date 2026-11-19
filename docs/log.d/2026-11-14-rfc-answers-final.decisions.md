# Decisions: the RFC answers Ahmad confirmed (branch docs/rfc-answers-final, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Documentation only.

## 2026-11-14 — Six answers are final; twelve questions stay open

- **Ahmad's answer (2026-11-14, after he merged #46):** "Final: the 4 and D1/D2". The four questions resolved by
  his direction (RFC-01 Q2: the listen path gets the gateway; RFC-01 Q3: read-only and dry-run apply to the actor's
  questions; RFC-01 Q6: blocked and previewed decisions are recorded as structured audit events; RFC-03 Q2: an
  unrecognised consent value leaves the cloud send unpermitted) and his answers D1 (one append-only audit-writing
  interface; the trails need not share a file) and D2 (tier-3 approvals name the operation and its target) are final.
- **Not decided by this:** the 12 distinct open questions (RFC-01 Q1, Q4, Q5; RFC-02 Q1 = RFC-03 Q1, Q2, Q3, Q4, Q5;
  RFC-03 Q3, Q4, Q5, Q6) stay open, and so does the question inside D2 the document already named: must the spoken
  words name the action (a grammar change to `approvals.PHRASES`), or is a question that names operation and target
  enough. No Phase C increment assumes an answer to any of them. RFC-01..03 stay Draft and ADR-0006..0008 Proposed.
- **RFC-01 Q3's wording (Ahmad, 2026-11-14, asked after a review found it still marked pending):** F1's sentences
  stand: "I am in read-only mode, so I changed nothing and did not ask." / "This is a dry run, so I changed nothing
  and did not ask.", not the RFC's "Read only mode will not …" / "I would …". RFC-03 Q2's caveat (P7 read as
  covering a permission value, not only actions) is settled by his confirming RFC-03 Q2's answer as final ("Final:
  the 4 and D1/D2"), not by the wording answer.
- **Where:** `docs/gios/rfcs/DECISIONS_NEEDED.md`: the status paragraph, the four summary rows ("Confirmed (Ahmad,
  2026-11-14)"), the counts, the D1/D2 heading, the four per-question "Direction" lines, the "Suggested order of
  answering" and the line about #46; `docs/gios/rfcs/README.md`: #46 is merged.
