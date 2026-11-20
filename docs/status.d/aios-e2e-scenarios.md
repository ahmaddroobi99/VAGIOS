# Batch aios-e2e-scenarios (test/aios-e2e-scenarios)

- Milestone: Ahmad's "Integration Completion and Certification", Phase 6: the ten end-to-end acceptance scenarios.
- Scope: `tests/test_e2e_scenarios.py` (new), its category in `scripts/test_report.py`, these entries. No product code.
- Checklist: the ten scenarios automated or simulated on fakes [x]; the map to existing tests [x]; run at 39780ea5,
  90 passed [x]; microphone and live-desktop acceptance (MANUAL-PENDING) [ ].
- Findings (not fixed here): the writer's unasked revision leaves a `requested` with no decision (F1); "read that"
  acts with no C2 event (F2, known); details in the integration-cert SCENARIOS.md.
- Resource use: the new file runs in about 5 s (16 tests); the run with the mapped tests in about 30 s.
- Next: the coordinator re-runs the file at the final main and pushes the branch.
