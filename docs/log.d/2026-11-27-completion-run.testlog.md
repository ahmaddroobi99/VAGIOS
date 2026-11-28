# Test log — completion-run — 2026-11-27

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. Python:
/home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root, under
`flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/completion-run/` and `.../verify-<sha>/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 2026-11-26 17:05–17:22 | `verify_head.sh 520d5234`: `scripts/gate.py --committed --base 19b68814`, then `scripts/test_all.sh --ref 520d5234 --only ruff,mypy,catalog,suite,categories` (the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; 3782 passed, 3 warnings, 10153 subtests passed in 963.58 s (`verify-520d5234/`) |
| 2026-11-27 10:09 | `integrate.py fix/phase9-reliability` (merge `--no-ff`; the script then checks that every test file is in exactly one category, ruff on the merged `scripts/test_report.py`, and that the catalogue matches the code) | merged as 66cb05fa. One conflict, mechanical: the category lists of `scripts/test_report.py`, resolved as the union of both sides. The script's three checks passed. |
| 2026-11-27 10:11 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py` (after the changelog edit, D1) | PASS: 21 passed, 54 subtests passed in 0.82 s (`completion-run/r8-docs-tests.txt`) |

The whole suite of the head after this commit is run next (`verify_head.sh`); its row is added with the next
integrator commit.

MANUAL-PENDING: none of the integrator's own.
