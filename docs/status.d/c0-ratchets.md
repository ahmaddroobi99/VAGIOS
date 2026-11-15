# Batch c0-ratchets (test/c0-ratchets)

- Milestone: Phase C, C0.x (Ahmad's directives of 2026-11-14).
- Scope: test-only. `tests/test_c0_ratchets.py` (new, category safety), `scripts/test_report.py` (category). No
  change under `src/`.
- Checklist: tables and ratchets written [x]; pass on main's tree [x]; mutation checks [x] (27 caught, 2 controls pass); full suite [x] (2732 passed, 0 failed at 01caf43);
  independent review [x] (request changes; taken); merge (needs Ahmad) [ ].
- Blockers: none.
- Next: after this, C1 only on Ahmad's word; the first candidates lower these ratchets (one audit-writing interface
  per D1, mode checks into `voice_os.policy`).
