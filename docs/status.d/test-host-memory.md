# Batch test-host-memory (fix/test-host-memory)

- Milestone: the completion run of 2026-11-25; finding R1 of the architecture and reliability review of the finish run
  (`state/verification/finish-2026-11-21/phase9/architecture-reliability.md`). Base `integrate/finish-2026-11-22` =
  9984cfe6. Tests only: no product code changes.
- What: `tests/conftest.py` gains an autouse fixture, `_host_memory_is_roomy`: in every test the real `/proc` reads as
  a roomy machine for `memwatch._meminfo`; any other folder (a test's own fake `/proc`) is read as it is.
- Why: `memwatch.launch_headroom` falls back to the real `/proc/meminfo` when a context names no `proc`
  (`registry.py`, `appcatalog.py`, `sites.py`, `procctl.py` callers), so with the laptop's swap under 25 % free a fake
  Firefox start was refused and the gate failed in files the change under test never touched (2026-11-23, four batches).
- Checklist:
  - [x] The real `/proc` is never what a test reads for memory
    (`tests/test_host_isolation.py::HostMemoryTests::test_the_real_proc_reads_as_a_roomy_machine_whatever_the_host_has`,
    failed first).
  - [x] No large start is refused for the host's memory (`::test_no_large_start_is_refused_for_the_hosts_memory`;
    fails on a host low on swap without the fixture, see the test log's stand-in run).
  - [x] A test's own folder is still read as it is (`::test_a_tests_own_folder_is_still_read_as_it_is`), and
    `tests/test_memwatch.py` passes unchanged.
  - [x] Only the memory totals are stood in for (`::test_a_sample_of_the_real_proc_still_reads_a_process`).
- Not done here: passing `proc` through the six `registry.open_https` calls and `research.py` (product code; the
  review's optional part). `stt.py`'s memory guard and `models.available_mib` read `/proc/meminfo` by path and are not
  covered by this fixture; no failure from them is on record.
- Next: merged into the integration branch by the coordinator; the whole suite runs there.
