# Test log — post-consolidation verification — 2026-11-21

Commit under test: `main` `19b68814d24edac8aec262791e62325cae504620` (= `origin/main`). Interpreter
`/home/ahmad/Desktop/OS/.venv/bin/python` (3.14). Evidence folder (ignored, in the root checkout):
`state/verification/post-consolidation/`. Whole-suite runs hold `flock -w 3600 state/pytest.lock`; the gate takes
the lock itself. Every exit status below was written to a file of its own, not read through a pipe.

## Baseline (read-only)

| Command | Result | Disposition |
|---|---|---|
| `git fetch origin --prune`; `git rev-parse HEAD origin/main`; `git status --porcelain=v1 --untracked-files=all` | both `19b68814`; nothing modified, staged or untracked | PASS |
| `git merge-base --is-ancestor 11dd422c HEAD`; `git cat-file -p 11dd422c`; `git diff --name-only 11dd422c HEAD` | ancestor; 15 parents; only `TABLE.md`, `docs/log.d/2026-11-20-consolidate-main-sync.testlog.md`, `docs/status.d/consolidate-main.md` changed after it | PASS (docs-only head move) |
| `gh pr view` for #33–#42, #66, #68, #69; `gh pr checks 69`; `gh api …/branches/main/protection` | 12 merged at 2026-11-21 04:54:49 UTC with `11dd422c`; #69 open (draft), head `52c6ef8`; no CI checks; `main` not protected | PASS |
| `ps`, `/proc/243318/{cmdline,environ,attr/apparmor/current}`, `find src scripts config voice-os -newermt '2026-11-20 21:55:29'` | one Voice OS, pid 243318, since 21:55:29, `PYTHONPATH=…/OS/src`; no code file newer than its start; label `vscode (unconfined)` | PASS; the label is a finding |
| `ss -tln`, `state/settings.json`, `arecord -l`, `xdotool search --pid 243318 --name Layla` | no listener on 127.0.0.1:47863 (Bridge not enabled); hands-free off; three capture devices; the Layla window exists | recorded |

## Automated

| Command | Result | Evidence |
|---|---|---|
| Whole suite at `19b68814` (worktree `post-consolidation`, `models` linked): `flock … /usr/bin/time -v python -m pytest -q -p no:cacheprovider --junitxml=suite-main.xml` | PASS, exit 0: 3571 passed, 0 failed, 0 errors, 0 skipped, 9761 subtests passed, 3 warnings (system `gi` notices) in 925.78 s; wall 15:43; peak RSS 1,334,388 KiB | `suite-main.{out,err,rc,time,xml}`, `suite-main-report.md`, `suite-main-areas.md` |
| `scripts/gate.py --committed --base 4336587c… --targeted --json` (same worktree) | FAIL, exit 1: `secrets` (imported `e691027` re-adds the fake OpenSSH key fixture `e1cb6795` already put in main) and `commits` (imported `1f68652`, `c9c5fb6`, `e345fba`, `7e9467b` lack the trailer); mypy (185 files), ruff, catalog, contracts (56 + 1,483 subtests), size, append_only, categories, mic, revert, logs (strict) and targeted (76 files: 1,873 passed, 6,739 subtests, 564.6 s) pass; `base` advisory; wall 10:27, peak RSS 1,259,764 KiB | `gate-main.{out,err,rc,time}` |
| `scripts/gate.py --base 4336587c… --checks secrets,commits,mic,append_only --json` (not committed mode) | FAIL, exit 1: the same two violations; mic and append_only pass | `gate-main-net.{out,err,rc}` |
| Whole suite on `19b68814` + `git merge --no-commit --no-ff 52c6ef8` (worktree `verify-main-a8`, detached) | PASS, exit 0: 3578 passed, 0 failed, 0 errors, 0 skipped, 9832 subtests passed, 3 warnings in 857.20 s; wall 14:36; peak RSS 1,520,044 KiB; 214,517 major page faults (the main run: 1,067,820) | `suite-main-a8.{out,err,rc,time,xml}` |
| `scripts/gate.py --base 19b68814 --json` on that merged tree | FAIL, exit 1, on `append_only` only: `docs/log.d/2026-11-19-aios-guard.decisions.md` and `.testlog.md` are on main and #69 changes them; mypy (185 files), ruff, catalog, contracts (56 + 1,483 subtests), size, categories, secrets, commits, mic, revert, logs pass; `base` advisory; targeted not run (whole suite above) | `gate-main-a8.{out,err,rc,time}` |
| `authgate.require` micro-benchmark on the merged tree (`bench_guard.py`, temporary trail) | off 68 ns; observe granted 197 ns; observe ungranted, record only 4.0 µs; observe ungranted, written 62 µs; 241 bytes per line; 10,000 writes left 1,496 lines (one rotation copy) | `bench-guard-1.json` |

## Stability (read-only observation of pid 243318)

| Command | Result | Evidence |
|---|---|---|
| `live_sampler.sh 243318 7200 30` (every 30 s: `/proc`, panel/memory log and audit file sizes, `arecord -l`, port 47863, the Layla window, `/proc/meminfo`) | PASS for idle, exit 0: 240 samples over 2 h 0 min 6 s (23:37:58–01:38:04), never more than 31 s apart; the same process and start time throughout; 0.45 % CPU; RSS 21.9–22.4 MiB after the test load (12.6–38.2 MiB during it), swap 160–164 MiB, `VmHWM` unchanged; threads 7; fds 14–16; children 0; panel log, audit and effect files unchanged; memory log 120 lines, one a minute; three capture devices; Bridge port closed; window present. No action was taken, so there is no latency or Stop figure | `live-observation.{csv,meta}`, `live-observation-summary.json` |

## Worktrees

| Command | Result | Evidence |
|---|---|---|
| `worktree_audit.py` (`git worktree list --porcelain`; per worktree `GIT_OPTIONAL_LOCKS=0 git status`, `rev-list` against `origin/main` and `--remotes`, archive tags, processes' working directories) | 133 worktrees: 4 ACTIVE, 11 ARCHIVED, 118 REDUNDANT, 0 UNSAFE_TO_REMOVE (7 before archiving) | `worktrees.{tsv,json}` |
| `archive_worktrees.sh` (copied index + `git add -A` into it, `write-tree`, `commit-tree`, `git tag`) | 7 local tags `archive/wt-<name>-2026-11-21`; `git diff --stat <tag>` empty in each archived worktree; nothing pushed | `archive-manifest.tsv` |
| `cleanup-worktrees.sh --archived` (dry run) | 123 "would remove" (118 redundant + 5 archives on GitHub); 6 skipped (tags only local); nothing removed | `cleanup-dry-run.txt` |

## Gate on this batch (worktree `post-consolidation`, base `19b68814`)

| Command | Result | Evidence |
|---|---|---|
| `scripts/gate.py --targeted --message-file <commit message> --json`, before the commit | PASS, exit 0: 13 checks pass, `base` advisory (no green whole-suite run is recorded for `19b68814` in a log on `main` yet; this batch's test log records one); `secrets` judged 1,970 added lines; contracts 56 passed, 1,483 subtests; `targeted`: no test imports a changed file; wall 0:19 | `gate-docs-final.{out,err,rc,time}` |
| `scripts/gate.py --committed --targeted --json` on `dd23002f` | PASS, exit 0: the same 13 pass, `base` advisory | `gate-docs-committed.{out,err,rc}` |

## Manual acceptance

MANUAL-PENDING: every live check of `docs/verification/2026-11-21/LIVE_ACCEPTANCE_MATRIX.md` (31 items); BLOCKED:
6 (the Firefox Bridge is not enabled or paired; no removable microphone). No microphone, speaker, desktop or browser
check was run by an agent, and none is marked passed here.
