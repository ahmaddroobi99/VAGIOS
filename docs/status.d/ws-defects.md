# Batch ws-defects (fix/ws-defects)

- Milestone: Ahmad's Master Engineering Directive (2026-11-21): the product defects the WS gap tests found
  (docs/verification/2026-11-21/WS_GAP_MAP.md, Defects D1-D3; observations O-7 and O-4). Worked 2026-11-22 10:00-10:58
  and 2026-11-23 00:00-01:45 MST (a usage-limit stop between).
- Base: `test/ws-gap-coverage` 31dceef0 (main 19b68814 plus the WS gap tests).
- Commits (each test first, each behind `scripts/gate.py --targeted`, exit 0): 3f43cd26 D1 with O-7 (llm, the local
  model); c528e105 D2 (orchestrator time limit); 90682278 D3 (theater label); f7e287da O-4 (task store
  secure_delete); then this documents commit (the map's Defects table, these entries).
- Checklist: D1 with O-7 [x]; D2 [x]; D3 [x]; O-4 [x]; the probe passes on the fixed code (3 passed, run 05 of the
  test log) [x]; the map's Defects table [x]; all `tests/test_ws_*.py` with the touched modules' tests once after the
  documents commit (recorded in the notes folder, `state/verification/finish-2026-11-21/ws-fix/`) [ ].
- Left for Ahmad (design decisions, not touched here): O-1 (resume reads only the task store, not the effect log),
  O-2 (no wall-clock budget for a whole autopilot plan), O-3 (audit.jsonl and fileops batches not bounded or pruned),
  O-5 (no tamper evidence for the logs), O-8 (the e2e harness counts read-only SQLite URIs as writes).
- Findings (not fixed here): on this computer's model server only, a reply's token counts that are not numbers still
  raise in `assistant.LocalModel.ask` and `models.ModelManager.record`, and `/api/tags` answered with JSON that is not
  an object raises in `models.ModelManager.installed`; a local body that is not JSON is still said as "The local model
  server stopped answering." (the O-7 words there); a cloud `content` that is a list of parts is read as its Python
  text (not a crash; unchanged).
- Resource use: the focused D2/D3/O-4 run took 7.42 s in pytest (195 tests); each gate's targeted pytest took about 5
  to 12 minutes, its lock waits up to 26 minutes behind other agents' whole-suite runs.
- Blockers: none. Not pushed, not merged.
- Next: the coordinator merges `test/ws-gap-coverage` and this branch.
