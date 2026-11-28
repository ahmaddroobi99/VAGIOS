# Test log — ws-gap-coverage — 2026-11-21

Branch `test/ws-gap-coverage` from `main` 19b68814, worktree `.claude/worktrees/ws-gaps`. Tests only (no file under
`src/` changed). Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root (pyproject's
`pythonpath = src`, so the worktree's own `src/` is imported). Every pytest and mypy ran under
`flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock` (the gate takes the lock itself). Times are MST. Raw outputs:
`state/verification/finish-2026-11-21/ws-tests/` (local, ignored state). Every test runs on stand-ins and temporary
folders; nothing here is a live microphone, speaker, browser or desktop result.

## Before the 08:11 reboot (previous agent, session f41fd76d)

Its raw outputs were in `/tmp` and were lost at the reboot; the counts are as its session transcript shows them.

| When | Command | Result |
|---|---|---|
| 06:53 | `pytest -q -p no:cacheprovider tests/test_ws_recovery.py tests/test_ws_models.py tests/test_ws_files.py tests/test_ws_persistence.py` (drafts) | FAIL: 5 failed, 15 passed, 20 subtests. Expectations of the drafts corrected (a resume reply's wording, the replan count read from the prompts); the harness's read-only URI entries handled (decisions D4); no product change |
| 07:01 | same, all seven `tests/test_ws_*.py` | FAIL: 2 failed, 33 passed, 32 subtests (`JournalTamperTests` doctored the plan's first operation, which need not be a move: it now doctors the first move and checks that file; a voice test expected a request heard twice to be asked again) |
| 07:01 | `PYTHONPATH=. pytest -q -p no:cacheprovider -c pyproject.toml --rootdir . state/verification/ws-gaps/defects/ws_defects_probe.py` | FAIL as intended: 5 failed (D1 three bodies, D2, D3), 1 passed: the Defects of the map |
| 07:18 | `pytest -q -p no:cacheprovider tests/test_ws_files.py::JournalTamperTests tests/test_ws_voice.py::RecognitionRetryTests` | 1 failed, 3 passed; the failing voice test was then rewritten (`..._while_it_waits_is_not_asked_again_...`) and not run again before the reboot |
| 07:33 | `scripts/gate.py --targeted` for 2919a845 (`tests/test_ws_recovery.py`) | PASS, exit 0 (targeted PASS); the commit, reworded at 07:43 for the trailer order, is 9da5959c |

## 2026-11-21, after the reboot (sessions of 08:30 and 10:26)

The recovered files were checked first: `sha256sum -c SHA256SUMS` in `state/verification/ws-gaps/recovered/`, 13 OK
(08:30), and the five test files again after the copy into `tests/` (5 OK).

| When | Command | Result |
|---|---|---|
| 08:32-08:50 | `flock -w 3600 state/pytest.lock sh focused.sh f1 models files persistence voice browser studio`: one `pytest -q -rA -p no:cacheprovider tests/test_ws_<area>.py` per file (the lock was held by another agent's whole suite until 08:50) | PASS, each exit 0: models 4 passed, 2 subtests; files 10 passed, 11 subtests; persistence 7 passed, 2 subtests; voice 5 passed, 9 subtests, 1 warning (a `PyGIDeprecationWarning` from the system's `gi` package, not from Voice OS); browser 3 passed; studio 3 passed. The voice test that had never run (D6) passed |
| 10:26 | `scripts/gate.py --targeted --message-file msg2.txt` (models) | No result: the session ended in the network outage; its output file was empty |

## 2026-11-22 (resumed after the outage)

The five test files not yet committed were set aside in the notes folder (`ws-tests/pending/`) and brought back one
per commit, so that each commit holds one area. Raw outputs: `state/verification/finish-2026-11-21/ws-tests/runs/`
(`gate<N>-<area>.txt`, `all-ws.txt`, `check_refs*.txt`, `map_counts.txt`, `defects-probe-at-head.txt`).

| When | Command | Result |
|---|---|---|
| 09:15 | `sha256sum -c worktree-at-1025.sha256` from the worktree root; the five set-aside files against the same sums | OK: the 7 files in the worktree (models, recovery, `scripts/test_report.py`, the map and these three entries) and the 5 set-aside files |
| 09:15 | `scripts/gate.py --targeted --message-file msg2.txt` (models, `ws_models` as agents) | PASS, exit 0: every check PASS (targeted included), 1 advisory (the base 19b6881 has no recorded green whole-suite run). Commit e49cc35d |
| 09:16-09:37 | the same with msg3.txt (files, `ws_files` as safety) | No result: killed (exit 137) by the coordinator's session restart while it waited for the lock; empty output, no process left |
| 09:37 | the same, again | PASS, exit 0, the same advisory. Commit fdf788f0 |
| 09:38-09:54 | the same with msg4.txt (persistence, `ws_persistence` as memory); it waited for the lock behind another agent's two runs | PASS, exit 0, the same advisory; its targeted pytest ran `tests/test_ws_files.py tests/test_ws_models.py tests/test_ws_persistence.py tests/test_ws_recovery.py` (the branch's changed test files). Commit 4de8694b |
| 09:55 | the same with msg5.txt (voice, `ws_voice` as speech) | PASS, exit 0, the same advisory. Commit 64bbe0a0 |
| 09:55 | the same with msg6.txt (browser, `ws_browser` as browser) | PASS, exit 0, the same advisory. Commit ddbd7c8e |
| 09:56 | the same with msg7.txt (studio, `ws_studio` as integration) | PASS, exit 0, the same advisory. Commit 8b087c54 |
| 09:56 | at 8b087c54, all seven files together: `/usr/bin/time -v flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q -rA -p no:cacheprovider tests/test_ws_*.py` | PASS, exit 0: 35 passed, 32 subtests passed, 1 warning (the same `gi` deprecation) in 4.18 s. Per file: browser 3, files 10, models 4, persistence 7, recovery 3, studio 3, voice 5. Wall 4.74 s, user 2.85 s, system 0.31 s, max RSS 82,856 kB |
| 09:57 | at 8b087c54, the defects probe: `PYTHONPATH=. flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q -p no:cacheprovider -c pyproject.toml --rootdir . state/verification/ws-gaps/defects/ws_defects_probe.py` | FAIL as intended, exit 1: 5 failed (D1 for three bodies, as subtests; D2; D3), 1 passed, 1 subtest passed: the map's Defects are unchanged on this branch's head |
| 09:58 | `TMPDIR=<scratch> bash check_refs.sh` from the worktree root (every test reference in the map, after its four rows were set to cite their tests, decisions D7) | PASS: 148 cited, 143 distinct, 143 found, 0 missing |
| 09:58 | the same on a copy of the map with four bad references added (a missing file, class, test in a class, module-level function) | The control works: 147 distinct, 143 found, 4 missing, each of the four named |
| 09:58 | `python map_counts.py` (the map's rows by status, decisions D8) | 57 rows: 25 COVERED, 28 NEW, 4 PARTIAL, 0 GAP; 3 DEFECT. The same table is at the map's top |
| before the documents commit | `scripts/gate.py --targeted --message-file msg8.txt` | Its output is `runs/gate8-docs.txt` in the notes folder; the commit is made only on exit 0 (a file cannot hold the result of the gate that judges it) |
