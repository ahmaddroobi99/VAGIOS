# Test log — completion-run-1 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-27-completion-run-6.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/gates/install-clean/`, `.../verify-d7031079/` and `.../completion-run/n28-1/`
(local, ignored state).

| When | Command | Result |
|---|---|---|
| 00:22–00:23 | `install_clean.sh 168128af`: a `git archive` of that commit in a scratch folder, then README's steps: `./voice-os check` with no `.venv`; `python3 -m venv --system-site-packages .venv`; `.venv/bin/pip install -r requirements.txt`; `./voice-os check`; `./voice-os install`; `./voice-os install --autostart`; `./voice-os uninstall`; `./voice-os --help` | exit 1 with the launcher's sentence; 0; 0 (vosk 0.3.45, anthropic 1.15.0 and 14 more, Python 3.14.4); 0; 0; 0; 0; 0. The speech models were linked from the main checkout. Voice OS was not started. The test wrote outside its scratch folder in two places (decisions D21). |
| 00:27 | `integrate.py fix/first-run` | merged as 536f4a98; one conflict, the category lists of `scripts/test_report.py`, resolved as the union; every test file in one category, ruff on the merged script and the catalogue check passed |
| 01:15 | `integrate.py feat/task-history-controls` | merged as d7031079; the same conflict and the same checks |
| 01:15–01:47 | `verify_head.sh d7031079`: `scripts/gate.py --committed --base 19b68814` in a worktree at that commit, then `scripts/test_all.sh --ref d7031079 --only ruff,mypy,catalog,suite,categories` on a clean export | gate exit 0; ruff, mypy (186 files) and the catalogue check passed; suite FAILED: 3884 passed, 3 warnings, 1 error, 10308 subtests passed in 1125.95 s. The error, at the end of the session: the capability ratchet names `export_task_history` (decisions D20). 0 test failures. |
| 01:50–01:52 | with the change of `tests/conftest.py`: `flock -w 3600 state/pytest.lock python -m pytest -q -p no:cacheprovider` on the 18 runtime suites (`T6_SUITES`, now with `tests/test_task_history.py`) and `tests/test_capability_coverage.py` | 446 passed, 1 warning, 453 subtests passed in 73.33 s, exit 0: the ratchet judged the run and found nothing (`t6-suites.txt`) |
| 01:53–01:54 | the same 18 suites with `VOICE_OS_CAPABILITY_RECORD` set to a file | 442 passed, 453 subtests passed in 75.48 s; 46 capabilities recorded as run, `export_task_history` among them (`t6-record.txt`) |

Not run for this commit: the whole suite (the next whole-suite run is made when the batches now in review are
merged; the gate's targeted run covers this commit). Not run at all: any live sitting. The ten desktop workflows and
the microphone sittings 6 to 12 are MANUAL-PENDING.
