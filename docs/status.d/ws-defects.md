# Batch ws-defects (fix/ws-defects)

- Milestone: Ahmad's Master Engineering Directive (2026-11-21): the product defects the WS gap tests found
  (docs/verification/2026-11-21/WS_GAP_MAP.md, Defects D1-D3; observations O-7 and O-4). Started 2026-11-22.
- Base: `test/ws-gap-coverage` 31dceef0 (main 19b68814 plus the WS gap tests).
- Checklist: D1 with O-7 (llm, the local model) [ ]; D2 (orchestrator time limit) [ ]; D3 (theater label) [ ];
  O-4 (task store secure_delete) [ ]; probe passes on the final tree [ ]; the map's Defects table [ ]; all
  `tests/test_ws_*.py` and the touched modules' tests together once [ ].
- Left for Ahmad (design decisions, not touched here): O-1, O-2, O-3, O-5, O-8 (the map's Observations).
- Blockers: none. Not pushed, not merged.
