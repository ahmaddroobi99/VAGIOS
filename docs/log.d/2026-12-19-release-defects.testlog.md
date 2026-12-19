# Test log: release-defects (fix/release-defects), 2026-12-19

All runs in the worktree with `TMPDIR=<scratchpad>/agent-tmp /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p
no:cacheprovider`; the whole suite is not run here (memory; the coordinator runs it after the merge).

## N-run-14 and N-run-15 (secret scrubbing)

- FAIL (before the fix, as intended) - `tests/test_scrubbed_logs.py -k "joined or inside_a_longer or Unclosed or
  FixLoopPath"`: 25 failed, 5 passed, 12 subtests passed (the joined names kept in both logs, every line after an
  unclosed bracket withheld, the FAILED and frame lines withheld whole).
- PASS - `tests/test_scrubbed_logs.py`: 32 passed, 81 subtests passed in 3.83 s.
- PASS - the reviewer's probe `review-r3-recheck/test_zz_probe_recheck_r3rules.py` (copied to the scratchpad, run
  against the worktree's src): 4 passed; JOINED NAMES KEPT IN THE LOG: []; FIX LOOP FILES FROM THE LOG equal those from
  the raw output; the unclosed-bracket reply says "line after 1 / line after 2 / 4 passed in 0.01s".
- PASS - `tests/test_secret_withholding.py tests/test_commands.py tests/test_fixes.py tests/test_devtools.py
  tests/test_untrusted_steps.py`: 116 passed, 438 subtests passed in 52.04 s.
- PASS - `tests/test_release_docs.py tests/test_acceptance_procedures.py tests/test_traceability_refs.py` (the
  KNOWN_LIMITS 2.6 edit): 30 passed, 71 subtests passed.
- PASS - spike: `files._bracket_ends` equals the old bracket walk on 3000 random bracket texts; 20000 lines of
  `token = {` through `_withhold` and `scrub_text` in 0.47 s (a walk each: about 285 s, from 300 of them in 4.28 s).
- PASS - `ruff check` and `mypy --strict` on src/voice_os/files.py and src/voice_os/commands.py: clean.
