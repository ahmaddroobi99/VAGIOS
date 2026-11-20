# Batch latecancel-sync (fix/latecancel-sync)

- Milestone: Phase C preparation, P1 (Ahmad's "Recommended Next Steps", 2026-11-14).
- Scope: test-only. `tests/test_agentpipes.py::LateCancelTests` now waits on an event set after step 1's settle and joins
  the pipeline thread; no sleep. No source change.
- Checklist: cause found [x]; fix [x]; file 30/30 [x]; full suite [see testlog]; independent review [x] (approve); merge (needs Ahmad) [ ].
- Blockers: none. Separate defect found, not in this batch: about 60 test files call `tempfile.mkdtemp()` without
  cleanup, so each full run leaves thousands of folders in `/tmp`; on 2026-11-14 that used up all 1,048,576 inodes of
  the `/tmp` tmpfs (cleared by a reboot).
- Next: review, then wait for Ahmad's word to merge.
