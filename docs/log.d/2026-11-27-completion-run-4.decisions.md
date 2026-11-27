# Decisions — completion-run-4 — 2026-11-27

Branch `integrate/finish-2026-11-22`, the integrator's entries for the first whole-suite run after
budget-and-guards was merged (head 688296d0: 1 failed, 1 error, 3855 passed).

## D7. The network guard's probe binds its socket in its own folder

- Decision: in `tests/test_suite_guards.py` the probe's local socket is bound at `probe.socket` in the inner run's
  own folder, not at `<temp folder>/socket`.
- Reason: `NetworkGuardTests::test_a_non_loopback_connect_fails_the_test` failed in the whole-suite run with
  "OSError: AF_UNIX path too long". A socket path holds 108 bytes; the run's temp folder was longer (the clean
  export sits under a long scratch path). The guard was right; the probe depended on the machine's temp path.
- Evidence: `verify-688296d0/test-all/suite.log`; this batch's test log (the same long temp path, after the fix).

## D8. Six capabilities run in the runtime's suites only when the whole suite runs; the ratchet no longer counts them

- What was found: in the whole-suite run the capability ratchet said "these now run on a fake: take file_changes,
  latest_file, open_again, open_option, organize_files, undo_files off NEVER_RUN". With the seventeen runtime suites
  run on their own, none of the six runs (two record runs, 45 names each). So whether they run depends on what
  test files that ran earlier left in the process, not on a test of the runtime's suites.
- Decision: `tests/test_capability_coverage.py` names the six in `UNSTABLE`; `tests/conftest.py` leaves them out
  of what ran before it judges. They stay on NEVER_RUN: no test runs them on purpose. The ratchet now gives the
  same answer for the whole suite and for the runtime suites alone.
- Alternatives: take them off NEVER_RUN (tried first: the runtime suites alone then fail with "no test runs these
  any more"); judge only whole-suite runs (the gate's targeted runs would then never judge).
- Open, for a batch: which earlier test file leaves the state that makes a runtime suite run these six, and
  whether that state is test-only or the product's own (a process-wide "last action" would be a product matter).
  Then a test of their own in a runtime suite, and the six leave both sets.
- This changes a test helper that an independent reviewer had approved (budget-and-guards). It is the integrator's
  fix of a failure that only the merged tree shows; it gets its review with the release-quality pass.

## D9. The phrases step accepts both right answers to "start dictation"

- Decision: in `scripts/test_all.sh` an expected answer may be `a||b`; "start dictation" expects "write in" or "not
  in focus".
- Reason: the step runs the real actor in dry-run mode, and a dry run still reads which window is in front of the
  real desktop. With no editor in front the answer is "The editor is not in focus.", which is right. The step
  failed on that in the idle run of 12:15 (22 of 23).
- Evidence: `certification/688296d0-idle/phrases.log`; `completion-run/phrases-check/phrases.log` (23 of 23).
