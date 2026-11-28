# Decisions — test-host-memory — 2026-11-25

Branch `fix/test-host-memory` from `integrate/finish-2026-11-22` = 9984cfe6.

## D1. The suite stands in for the host's memory totals, in one autouse fixture

- Decision: `tests/conftest.py::_host_memory_is_roomy` replaces `memwatch._meminfo` for each test: `Path("/proc")`
  answers with fixed roomy totals (8 GB, 6 GB available, all swap free); every other folder is read by the real
  function. Product code is unchanged.
- Reason: the headroom check is right to read the real machine in the running app, and wrong to let the machine the
  tests run on decide them. A test of a tight machine already passes its own folder (`tests/test_memwatch.py`).
- Alternatives: give every test context a `proc` (about twenty files reach the path, and six `registry.open_https`
  calls and `research.py` pass none, so product code would have to change first); an environment variable read by
  `memwatch` (test-only behaviour in product code); skip the check when `PYTEST_CURRENT_TEST` is set (the same, worse).
- Scope: `memwatch._meminfo` only, so `sample()` of the real `/proc` reports the stand-in's available memory and swap
  inside tests; a process's own RSS is still read from the machine (tested).
- Evidence: the test log of this batch; the review's finding R1.
