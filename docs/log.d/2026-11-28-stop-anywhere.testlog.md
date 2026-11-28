# Test log, batch stop-anywhere (feat/stop-anywhere), 2026-11-28

Raw outputs are in `state/verification/mission-2026-11-25/stop-anywhere/` of the main checkout (not in git).

## S1. Stop on a full disk

- Red, at the base code with the new test:
  `flock ... pytest -q -x tests/test_agentjobs.py -k test_stop_on_a_full_disk_ends_every_running_job`
  → 1 failed, 67 deselected (fulldisk-fail.txt): `OSError: [Errno 28] No space left on device` raised from
  `Board._cancel`'s `self.save(live)` up through Stop. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_agentjobs.py tests/test_agentpipes.py`
  → 107 passed, 709 subtests passed in 46.50 s (fulldisk-pass.txt). PASS.
