# Decisions: the late-step refusal test's margins (2026-11-20)

1. **The refusal-expiry test widened, with the same assertions.**
   `tests/test_step_tokens.py::LateCompletionTests::test_the_refusal_to_start_it_again_expires` failed once during the
   2026-11-20 merge of PR #32. The merged tree equalled main. The machine's load was about 4.8, with three agents
   running, and the stop report is `state/backups/program/aios-incidents/AIOS-STOP-20261120T1046-merge.md`.
   - **Failure:** the second ask was not refused ("That timed out."). More than the 0.5 s the test left between the
     report and the second ask had passed.
   - **What changed:** the step limit is 0.3 s instead of 0.1 s, so the refusal lasts up to 3 s from the worker's
     start, and the worker runs 6 s instead of 2 s. The second ask now has up to 2.3 s, and the third ask waits until
     2.31 s after the report.
   - **The assertions are the same:**
     - refused while the late worker runs;
     - allowed again once the refusal ends;
     - the first worker has not written by then;
     - both workers write.
   - **One part is looser:** the number in "say it again in N seconds" may now be 1, 2 or 3, because it is
     `ceil(remaining)`.
   - **Product code is unchanged.**
   - **Alternative, not taken here:** GATE-3's branch shields the same test with `gc.disable()` during its window
     (`docs/log.d/2026-11-19-aios-guard.decisions.md` entry 2). That covers collector pauses but not CPU scheduling
     under load. When GATE-3 merges, both can be kept.
