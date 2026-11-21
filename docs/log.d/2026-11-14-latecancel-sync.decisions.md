# Decisions: the LateCancel test reads the pipeline record too early (branch fix/latecancel-sync, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's "Recommended Next Steps" P1: fix the flaky
`tests/test_agentpipes.py::LateCancelTests::test_cancel_after_the_step_ended_says_it_had_ended_and_claims_no_time` with
deterministic synchronization, not longer sleeps, and without disabling it. A test-only batch: no source change.

## 2026-11-14 — Cause: the test read the cancel's save, not step 1's settle

- **Evidence:** on main `95c0a43`, after a reboot (an empty `/tmp`), the file failed 25 of 25 runs, every time at
  `test_agentpipes.py:539`: `('cancelled', ['cancelled', 'skipped']) != ('cancelled', ['done', 'skipped'])`. The said
  sentence and the cancel note were already right (lines 536 and 538 passed).
- **Mechanism:** the test holds `Pipelines._settle` for step 1, then says "cancel the pipeline". `Pipelines._mark`
  (`agentpipes.py`) marks the pipeline cancelled, its running step cancelled, and saves. On release, `_settle` sees a
  pipeline that is no longer running and a job that is done, sets step 1 to done ("the answer stands") and saves again.
  The fixture's `settled()` returns as soon as the saved state is not "running" and no job runs, which is already true
  after `_mark`'s save. So it read the record between the two saves whenever the test thread got there first: the
  order depended on the scheduler, hence flaky under the full suite, and always on this machine after the reboot.
- **Product behaviour:** unchanged and as documented. The record ends `cancelled` with step 1 `done`; for the moment
  between the two saves a reader sees step 1 `cancelled`. Recorded here, not changed.
- **Decision:** the patched `_settle` sets an event after the real `_settle` has returned (and keeps its return value);
  the test waits for that event and joins this test's pipeline thread (picked as the `agent-pipeline-*` thread that was
  not alive before the approve) before reading the record. The `time.sleep(0.3)` before "step 2 never started" is
  replaced by the join plus the assertion that `_settle` returned False, after which `_run` returns without starting a
  step.
- **Alternatives:** a longer wait or a retry loop on the record (timing, not ordering; forbidden by the brief); make
  `_mark` skip the save (a product change for a test problem; the save is what makes a cancel survive a crash).

## 2026-11-14 — Review (independent, approve) and a noted pre-existing gap

- Review of `4fa716d`: approve. Mutations of `_settle` (DONE not kept, True returned, no save) and of `_start` (step 2
  runs) each fail the test, 3 runs each; the unmodified file passed 5 of 5.
- Noted, not changed (pre-existing, low): if Voice OS dies between `_mark`'s save and `_settle`'s save, the record keeps
  step 1 `cancelled` though its job record says done, since restart recovery (`agentpipes.py` around line 220) settles
  only pipelines still running. For Ahmad to prioritise; out of scope for a test-only batch.
