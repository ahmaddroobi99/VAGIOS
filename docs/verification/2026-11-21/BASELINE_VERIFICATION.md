# Baseline verification — consolidated main

Checked 2026-11-20 23:34–23:50 MST by a Claude Code session, read-only (no file in the root checkout, no branch and
no running process was changed). Evidence folder: `state/verification/post-consolidation/` (not in git).

**Result: the baseline is intact.** `main` has moved two docs-only commits past the merge `11dd422c`; the code is the
merge's code, and the running Voice OS runs it.

## Identity

| Item | Found | How |
|---|---|---|
| Local `main` | `19b68814d24edac8aec262791e62325cae504620` (2026-11-20 21:56:52 -0700) | `git rev-parse HEAD` after `git fetch origin --prune` |
| GitHub `main` | the same commit | `git rev-parse origin/main` |
| Root checkout | on `main`, nothing modified, staged or untracked | `git status --porcelain=v1 --untracked-files=all` printed nothing |
| Merge commit | `11dd422c` (2026-11-20 21:54:42 -0700) is an ancestor of `main` | `git merge-base --is-ancestor 11dd422c HEAD` |
| Merge parents | 15: `4336587c` (main before the merge) and the 14 tips in the table below | `git cat-file -p 11dd422c` |
| After the merge | `353d1276` and `19b68814`, both docs only: `TABLE.md`, `docs/log.d/2026-11-20-consolidate-main-sync.testlog.md` (new), `docs/status.d/consolidate-main.md` | `git diff --stat 11dd422c HEAD`; no path outside `docs/` and `TABLE.md` |
| Code since the merge | unchanged: `src/`, `tests/`, `scripts/` and the launcher are identical at `11dd422c` and `19b68814` | `git diff --name-only 11dd422c HEAD` |
| Branch protection / CI | `main` is not protected on GitHub; no CI checks exist (the repository's own gate and suite are the checks) | `gh api …/branches/main/protection` (404); `gh pr checks 69` ("no checks reported") |

### Merge parents and pull requests

| Parent | Pull request (GitHub state) | Remote branch at that commit |
|---|---|---|
| `1c691548` | #33 merged | `fix/p7-safety` |
| `a0b04814` | #34 merged | `fix/p7-memory` |
| `406cc817` | #35 merged | `fix/p7-orch` |
| `887215cc` | #36 merged | `codex/p8-context-memory` |
| `bd73b1ac` | #37 merged | `fix/p7-keys` |
| `cfa5abc4` | #38 merged | `backup/sec-s2-memory-write-and-forget-cfa5abc` |
| `d1b7b70b` | #39 merged | `fix/p7-cancel` |
| `d6f52150` | #40 merged | `backup/s2-file-effects-pre-split` |
| `e345fba4` | #41 merged | `tmp/sec-s2-addon-tier2-proof` |
| `e6ba7876` | #42 merged | `fix/p7-send` |
| `1f686527` | #66 merged | `feat/copilot-handoff-completion` |
| `a0f8e386` | #68 merged (GitHub still shows it as a draft) | `test/aios-e2e-scenarios` |
| `2289571d` | #69 **open** (draft): its branch moved on to `52c6ef8` | none any more (`feat/aios-guard` is at `52c6ef8`) |
| `7e9467b7` | no PR | `docs/system-design-current` |

GitHub records #33–#42, #66 and #68 as merged at 2026-11-21 04:54:49 UTC with merge commit `11dd422c`. #69 is open;
its head `52c6ef8` is one commit on top of `2289571d`. Of the 147 local branches (this run's
`verify/post-consolidation` included), the only one not contained in `origin/main` is `feat/aios-guard`.

## The running Voice OS

| Item | Found | How |
|---|---|---|
| Process | pid 243318, `/home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`, started 2026-11-20 21:55:29 MST, one instance | `ps`, `pgrep -af voice_os` |
| Code it loaded | the root checkout's `src/` (`PYTHONPATH=/home/ahmad/Desktop/OS/src`); no file under `src/`, `scripts/`, `config/` or the launcher changed after the start | `/proc/243318/environ`; `find … -newermt '2026-11-20 21:55:29'` printed nothing |
| Code version | `11dd422c`, which equals `19b68814` for every code path | row above plus "Code since the merge" |
| Panel log | last line `2026-11-20T21:55:31 Voice OS started, pid 243318`; nothing logged since (no error) | `tail state/logs/panel.log` |
| Settings | hands-free off; the Firefox Bridge is not enabled, so nothing listens on 127.0.0.1:47863 | `state/settings.json`; `ss -tln` |
| Guard mode | `authgate.MODE = "off"` | `src/voice_os/authgate.py:699` |
| Window | the Layla window exists | `xdotool search --pid 243318 --name Layla` |
| Microphones | the three capture devices of the startup check are present: card 0 devices 0 (HDA Analog), 6 (DMIC), 7 (DMIC16kHz) | `arecord -l` |
| AppArmor label | `vscode (unconfined)`: it was started by the previous Claude Code session, which runs inside VS Code | `/proc/243318/attr/apparmor/current` |

The AppArmor label matters for live tests: `docs/USER_GUIDE.md` §7 says a Voice OS started inside VS Code cannot
control the browser's player (snap Firefox refuses the MPRIS calls) and refuses to quit VS Code. Before a live
acceptance sitting, Voice OS should be quit from its Settings and started from the applications menu (a restart,
which is Ahmad's to do or to authorize).

## The reported facts, checked

| Reported | Verdict | Evidence |
|---|---|---|
| Consolidated baseline is `main` at `11dd422c` | Partly: `main` is `19b68814`, two docs-only commits later | Identity table |
| Whole suite 3,568 passed, 0 failed, 3 skipped | Matches the record; it ran on the staged tree before the commit | `state/verification/consolidate-main/full-suite-2.log` (last line) and `.time` (exit 0, 14:36 wall, 1.32 GiB peak) |
| Gate passed | Only for the staged tree: `gate-3.txt` judged it before the commit (it prints `head 4336587`), with targeted tests in the earlier `gate-2.json`. Judged as committed, the range fails `commits` and `secrets` on imported history | `gate-3.txt`, `gate-2.json`; `AUTOMATED_VERIFICATION.md` |
| Targeted tests 1,873 passed | Matches | `gate-2.json` |
| Voice OS restarted | Yes: pid 243318 since 21:55:29 | process table |
| Three microphones detected | Yes, and still present | `check-host.log`; `arecord -l` |
| Speech models in the live checkout | Yes | `check-host.log` names both Vosk models under `/home/ahmad/Desktop/OS/models/` |
| Dry run succeeded | Yes: "Mousepad would be opened." | `dry-run.log` |
| #69 open; `52c6ef8` is the observe-mode commit | Yes | `gh pr view 69`; `git log 2289571d..52c6ef8` |
| MIC-06–12 pending | Yes: no answer is recorded; the newest file in `state/acceptance/` is from 2026-11-01 17:09 and none names those steps | `ls state/acceptance` |
| Redundant worktrees preserved | Yes: 133 worktrees exist, none removed | `WORKTREE_CLEANUP_PLAN.md` |

## Discrepancies

1. **Head moved.** The baseline named `11dd422c`; `main` is `19b68814`. Cause: two docs-only follow-ups
   (`353d1276` recorded the push and the restart; `19b68814` restored an on-main log file it had edited, which the
   append-only rule forbids). Net effect on that log file: none. No code changed.
2. **`TABLE.md` names `11dd422c` as `main`.** Its row says the record itself is "a docs-only commit on top", so it
   is accurate about the code, not about the head.
3. **The recorded gate pass judged the staged tree, not the committed merge.** Judged as committed
   (`--committed --base 4336587c`), the consolidation range fails two of the gate's checks. `commits` fails because
   4 of the 34 imported historical commits lack the trailer. `secrets` fails because an imported twin of
   `e1cb6795` re-adds the scrubber test's fake key fixture. The tree on `main` gains no new violation, and the
   failures cannot be removed without rewriting history (`AUTOMATED_VERIFICATION.md`). `TABLE.md`'s "Pre-commit
   gate PASS" row holds for the staged tree only.
4. **`docs/STATUS.md` is stale.** It was last updated 2026-11-09 (M8.1 part 2). Thirty batch files in
   `docs/status.d/` and the `docs/log.d/` entries since then are not folded in (an integrator step:
   `scripts/gate.py --integrator --collect`, then a STATUS rewrite). The current picture is in `TABLE.md`,
   `docs/status.d/` and `docs/log.d/`.
5. **`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` is dated.** Written 2026-11-08 against `b6d6c64`. It marks HW-5.1–5.6
   "blocked until `feat/p8-contract` is merged"; that branch is in `main`, so the blocker no longer holds. Its
   phrases use the old wake word "AIOS", which the grammar still accepts beside "Layla" (`src/voice_os/parse.py:39`).
6. **The live process carries VS Code's AppArmor label** (see above); the checklist (§0.1 step 3) asks for a start
   from the menu.
7. **#68 shows "draft" and "merged" together on GitHub.** Cosmetic: GitHub marked it merged when its head became
   part of `main`.
8. **Merging #69 as it stands would edit two log files that are now on `main`** (`docs/log.d/2026-11-19-aios-guard.
   decisions.md` and `.testlog.md`); see `GATE3_REVIEW.md`.
