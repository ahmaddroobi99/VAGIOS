# Test log — consolidate-main — 2026-11-20

Initial remote main: `4336587c94981c76c4a60d0f5768a87017a80dbd`.
Working tree: `/home/ahmad/Desktop/OS/.claude/worktrees/consolidate-main`.
Interpreter: `/home/ahmad/Desktop/OS/.venv/bin/python` (3.14.4).
Evidence directory: `/home/ahmad/Desktop/OS/state/verification/consolidate-main/`.
All standalone pytest runs use `flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock`.
The development gate acquires the lock internally and is not wrapped in flock.

## Inventory and preparation

| Command / inspection | Actual result | Disposition |
|---|---|---|
| `git fetch origin`, GitHub open-PR listing, `git for-each-ref` and merge-base/patch review | 284 local/origin references; 28 nonancestor aliases representing 13 distinct tips; open PRs #33–42, #66, #68, #69 | PASS inventory at start; later remote changes require recheck |
| Copy original documentation and SHA-256 manifest | Five files preserved under `original-docs/` and copied into the integration tree | PASS preservation |
| `git merge --no-ff --no-commit -s ours` with the 13 reviewed origin tips | Pending multi-parent merge, no commit made by that command | PASS ancestry preparation, not integration completion |
| `git apply --3way --index` for committed guard and e2e diffs | One conflict in `tests/test_step_tokens.py`, resolved; e2e patch applied | PASS patch application |
| `ruff check src tests scripts` and `git diff --check` | Exit 0 at the reviewed intermediate snapshot | PASS intermediate lint only |

## Regression reproduction

The commands below run `python -m pytest -q -p no:cacheprovider` under the shared lock.

| Selection | Actual result | Evidence / disposition |
|---|---|---|
| New `HonestRecallTests` cases before the memory fix | 2 failed, 1 passed, 39 deselected in 0.97 s | `memory-red.log`; expected RED: stale durable row was mistaken for the new value |
| `test_an_acronym_topic_matches_a_joined_name_without_matching_inside_other_words` before the filename fix | 1 failed in 0.89 s | `fileplan-red.log`; expected RED: preview found 2 instead of 3 matching files |
| `QuestionProofTests` before fresh-evidence/unreadable-snapshot fixes | 4 failed, 6 passed, 22 deselected, 13 subtests passed in 1.68 s | `questions-red.log`; expected RED |
| `PapersRestartTests` and `TimeoutInPlanTests`, initial port | 2 failed, 1 passed in 12.59 s | `recovered-tests.log`; fixture mismatch: model validator used the global contract and current save needs the approved library |
| Ruff on each fixed file pair | `All checks passed!`, exit 0 | `memory-lint.log`, `fileplan-ruff.log`, `questions-lint-final.log`; initial questions test lint was corrected |

## Focused post-fix verification

| Selection | Actual result | Evidence |
|---|---|---|
| `tests/test_remember.py` | PASS: 42 passed, 19 subtests passed in 6.97 s, exit 0 | `memory-green.log` |
| `tests/test_fileops.py` | PASS: 61 passed, 26 subtests passed in 1.04 s, exit 0 | `fileplan-green.log` |
| `tests/test_actor_gateway.py -k QuestionProof` | PASS: 7 passed, 22 deselected, 16 subtests passed in 1.37 s, exit 0 | `questions-green.log` |
| `tests/test_orchestrator.py::PapersRestartTests tests/test_task_approvals.py::TimeoutInPlanTests` | PASS: 3 passed in 3.37 s, exit 0 after fixture adaptation | `recovered-tests-adapted.log` |
| Independent read-only review of memory/filename changes | No blocker found; scope/content durability and filename exclusions checked | Separate guard reviewer |
| Independent read-only review of question proof and recovered orchestration tests | No material correctness or fixture-safety issue found | Separate memory reviewer |
| Independent document review | Local links resolve; historical counts verified; overnight authorization/milestone ambiguity corrected | Separate filename reviewer |

## Integrated tree, first runs

| Command | Actual result | Evidence / disposition |
|---|---|---|
| Whole suite under the lock, JUnit (`--junitxml`) | FAIL: 2 failed, 3566 passed, 3 skipped, 9761 subtests passed in 828.99 s; wall 15:07, peak RSS 1.33 GiB | `full-suite.log`, `.xml`, `.time`. Failed: `Scenario09…resumes_only_after_approve` and `Scenario10…tier_3_question…`, each expecting a bare `completed` where step 0's N-5 now writes `verified` (decisions entry 10) |
| `scripts/gate.py --integrator --targeted --trailer <Codex> --message-file merge-message.txt --json` | FAIL, exit 1: `mic` (historical report line 60), `targeted` (the same 2 e2e failures; 1871 passed, 6739 subtests in 594.05 s); `base` advisory; mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, revert, logs PASS | `gate.json`, `gate.time` |

The base advisory: the gate reads certification from the logs inside the base commit, and none at `4336587c`
records a whole suite there. The base was in fact green: the merge agent's checkpoint 1 on a clean copy of
`4336587c` had 3531 test cases and 9683 subtests with 0 failures and 0 errors in 843.55 s
(`state/backups/program/aios-2026-11-18-phase3/merge14-suite-after-pr32-4336587c.*`). The advisory stays, since it
does not fail the gate.

## Integrated tree, completion

| Command | Actual result | Evidence / disposition |
|---|---|---|
| `tests/test_e2e_scenarios.py` with the two pins aligned with N-5 (RED is the first whole-suite run above) | PASS: 16 passed, 42 subtests passed in 5.03 s | `e2e-n5-green.log` |
| The gate's `mic` heuristic over the historical report, the imported logs, `TABLE.md` and `CLAUDE_OVERNIGHT.md` after the rewording | No line flagged | decisions entry 11 |
| `ruff check src tests scripts`, `git diff --check` | PASS, exit 0 | |
| Whole suite under the lock, JUnit, on the final code tree (merge parents as committed, docs still being edited) | PASS: 3568 passed, 3 skipped, 0 failed, 9761 subtests passed in 859.84 s; wall 14:36, peak RSS 1.32 GiB, exit 0. `scripts/test_report.py`: 3571 test cases, 9761 subtests, 0 failures, 0 errors | `full-suite-2.log`, `.xml`, `.time` |
| The 3 skips (`test_editorext`/`test_ossettings` `PhraseTests`, `test_voice_regression` `VocabularyTests`: "the small command model is not present", because the worktree had no `models` link) rerun with `models` linked to the root checkout's | PASS: 6 passed, 26 subtests passed in 1.49 s | `model-tests.log` |
| `scripts/gate.py --integrator --targeted --message-file merge-message-2.txt --json` (default Claude trailer) | FAIL, exit 1, on `mic` only: the index still held the report's old line 60, and decisions entry 11 quoted it. `targeted` PASS: 1873 passed, 6739 subtests in 553.53 s; mypy (185 files), ruff, catalog, contracts (56 + 1483 subtests), size, append_only, categories, secrets, commits, revert, logs PASS; `base` advisory. Wall 9:46, peak RSS 1.22 GiB | `gate-2.json`, `gate-2.time`. Entry 11 reworded, everything staged, the heuristic rerun over all 40 changed Markdown files: 0 lines flagged |
| `scripts/gate.py --integrator --message-file merge-message-2.txt` on the staged final tree (code unchanged since the targeted run) | PASS, exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs; `base` advisory; targeted not rerun (its code was unchanged) | `gate-3.txt` |

## Push, synchronization and rerun

| Command | Actual result | Evidence |
|---|---|---|
| `git commit -F merge-message-2.txt` in the worktree, then the 14 tips and `4336587c` checked with `git merge-base --is-ancestor` | `11dd422c`, 15 parents; every tip is an ancestor | |
| `git push origin HEAD:main`, `git fetch`, `gh pr view` | `4336587c..11dd422c`, fast-forward; `origin/main` = `11dd422c`; #33–#42, #66, #68 MERGED; #69 OPEN (its branch is at A8) | |
| `kill -TERM 3130` (Ahmad's word), then in the root checkout `git checkout main`, `git pull --ff-only origin main` | `panel.log`: "Voice OS stopped: signal SIGTERM" at 21:55:16; root checkout clean on `main` at `11dd422c` | `state/logs/panel.log` |
| `./voice-os check` (host) | PASS, exit 0: both speech models, arecord/xdotool/tesseract/xclip/espeak/firefox/import, 3 microphones, GTK, accessibility, hands-free off, start at login on; Claude API key unset (as before). Wall 0.65 s, peak RSS 69 MiB | `check-host.log`, `.time` |
| `./voice-os run --dry-run "open mousepad"` | PASS, exit 0: "heard: open mousepad", "Mousepad would be opened." Wall 4.83 s, peak RSS 44 MiB | `dry-run.log`, `.time` |
| `setsid -f ./voice-os` (session DISPLAY, XAUTHORITY, DBus) | Started: `panel.log` "Voice OS started, pid 243318" at 21:55:31; process alive, Layla window listed by `wmctrl` | startup only; no spoken command or speaker check |

## Manual acceptance

MANUAL-PENDING: visible listening indicator, actual microphone transcripts and speaker audio, real Firefox/desktop
actions, approval interactions, sustained use, and measured Stop-to-last-effect latency. Automated fake runs do not
substitute for these checks. Follow the linked acceptance procedures in `TABLE.md` and the existing project docs.
