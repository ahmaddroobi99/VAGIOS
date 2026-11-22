# Worktree audit and cleanup plan

Audited 2026-11-20 23:39–23:51 MST against `origin/main` `19b68814`. **No worktree and no branch was removed.**
Removing any of them needs Ahmad's explicit word; this file is the proposal.

Evidence (`state/verification/post-consolidation/`, not in git): `worktrees.tsv` and `worktrees.json` (one row per
worktree: branch, HEAD, staged/unstaged/untracked counts, newest edit, commits not in main, commits on no remote, PRs,
archive, processes inside), `archive-manifest.tsv`, `cleanup-worktrees.sh` (the cleanup, dry run by default) and
`cleanup-dry-run.txt` (its output). The audit ran `git status` with `GIT_OPTIONAL_LOCKS=0`, so no worktree's index
was rewritten.

## Result

| Class | Count | Disk (without `.git`) | Meaning |
|---|---|---|---|
| ACTIVE | 4 | 0.2 GiB | in use or holding live work |
| ARCHIVED | 11 | 1.1 GiB | its unique work is in an archive tag; removable once the tag is on GitHub |
| REDUNDANT | 118 | 15.9 GiB | clean, and its HEAD is already in `main` |
| UNSAFE_TO_REMOVE | 0 | – | was 7 before this run archived their work (below) |

How a class was decided, in order: the root checkout and this run's worktrees are ACTIVE; a worktree with a process
working inside, or whose branch has an open PR, is ACTIVE; uncommitted changes with no archive covering them, or
commits that exist only locally with no archive tag, make it UNSAFE_TO_REMOVE; uncommitted changes covered by an
archive made after their last edit, or local-only commits kept by a tag, make it ARCHIVED; clean with HEAD in `main`
is REDUNDANT. An untracked `models` or `.venv` symlink to the main checkout's folders is the environment, not work
(82 of the 118 REDUNDANT worktrees have one; git did not ignore a symlink there).

## ACTIVE — keep

| Worktree | Branch | Why it stays |
|---|---|---|
| root `/home/ahmad/Desktop/OS` | `main` | the running Voice OS loads its code |
| `aios-guard` | `feat/aios-guard` (`52c6ef8`, PR #69) | GATE-3 step 2 in progress: 12 files modified, last edit 2026-11-20 20:59, no agent running. Snapshot kept as `archive/wt-aios-guard-2026-11-21` (`de10bfa0`, local) |
| `post-consolidation` | `verify/post-consolidation` | this verification's branch |
| `verify-main-a8` | detached at `19b68814` | this verification's test of "main + #69" (an uncommitted `git merge --no-commit 52c6ef8`); reproducible, so removable after the #69 decision |

## The worktrees named in the request

| Worktree | Found | Class |
|---|---|---|
| `merge-pr33` | branch `merge/pr33` at #33's tip, a merge of `4336587c` in progress (572–573 staged paths). Against main the staged tree differs only in `src/voice_os/fileplan.py` (+4/−4) and `tests/test_fileops.py` (+40/−15): the merge agent's own acronym fix, replaced in the consolidation by the version Ahmad ruled on | ARCHIVED as `archive/wt-merge-pr33-2026-11-21` (`3b1d6338`, local) |
| `merge-pr34` | the same shape for #34; differs from main only by a `LockTests` class (3 tests: a change, a forget and a forget-all that could not be written are finished by the next sync) in `tests/test_contextstore.py` (+62), which the consolidation did not carry | ARCHIVED as `archive/wt-merge-pr34-2026-11-21` (`ae84350f`, local) |
| `merge-pr35` | the same shape for #35; differs from main by a `RepositoryStateTests` test in `tests/test_autonomy.py` (+23: command tests leave no log in `state/commands`) and a stricter resume-hint assertion in `tests/test_orchestrator.py` (+1/−1) | ARCHIVED as `archive/wt-merge-pr35-2026-11-21` (`eec182b2`, local) |
| `consolidate-main` | branch `integrate/consolidate-main` at `19b68814`, clean | REDUNDANT |

The three merge worktrees were left by the merge agent of the session that stopped at #33. Each archive commit has
the worktree's HEAD and `4336587c` as parents and the staged tree as its tree; `git diff --stat <tag>` in each
worktree prints nothing. The `merge-pr34` and `merge-pr35` test additions are candidates for a small follow-up
(port and run them against main), not a reason to keep the worktrees.

## ARCHIVED — removable after the tag is on GitHub

| Worktree | Archive | On GitHub |
|---|---|---|
| `aios-refactor`, `fixes`, `integrate`, `release`, `codex-click-safety` | `archive/wt-<name>-2026-11-20` (made by the 2026-11-20 cleanup) | yes |
| `merge-pr33`, `merge-pr34`, `merge-pr35` | `archive/wt-<name>-2026-11-21` | no |
| `verify-50-51` (1 local merge commit), `verify-52-54` (4), `probe-m1` (1) | `archive/wt-<name>-2026-11-21`, the HEAD itself | no |

Every 2026-11-20 archive still equals its worktree: tracked files match, and the one untracked file
(`codex-click-safety/state-click-review.diff`) has the same blob in the tag. The local-only commits of
`verify-*` and `probe-m1` are verification merges of branches that are now in `main`; the tags keep their
conflict resolutions.

## REDUNDANT — 118

All clean apart from the environment symlinks, HEAD contained in `main`, no process inside:
`agent-a1c12da76d43e3325`, `agent-a88204b1df6568d46`, `aios`, `aios-console`, `aios-docs`, `aios-docs2`, `aios-e2e`,
`aios-effects`, `aios-gateway`, `aios-nav`, `aios-review`, `aios-review2`, `aios-safety`, `aios-studio`,
`aios-theater`, `c0-baseline`, `c0-ratchets`, `c1-registry`, `codex-patch-safety`, `consolidate-main`,
`deepseek-routes`, `direct-commands`, `docs-gios`, `f1-readonly`, `fileops-iso`, `fix-step-tokens`, `fixes-meanings`,
`gios-phase-a`, `gios-phase-b`, `gios-rfcs`, `i1-cloud-disclosure`, `integ-approvals`, `integ-docs`,
`integ-meanings`, `integrate-20h`, `integrate-all`, `integrate-overnight`, `integrate-overnight2`, `integrate-s2`,
`integrate-s3`, `latecancel`, `layla`, `lifecycle-enforce`, `live-test`, `main-check`, `merge-pr29`, `merge-pr30`,
`merge-pr31`, `merge-pr32`, `next-cycle`, `p10-agent-pipelines`, `p11-long-horizon`, `p12-proactive`, `p7-agents`,
`p7-docs`, `p7-files`, `p7-fix-agents`, `p7-fix-bridge`, `p7-fix-cancel`, `p7-fix-keys`, `p7-fix-memory`,
`p7-fix-orch`, `p7-fix-safety`, `p7-fix-save`, `p7-fix-send`, `p7-form-submit`, `p7-memory`, `p7-phase8docs`,
`p7-speech`, `p8-benchmark`, `p8-bound-steps`, `p8-context-memory`, `p8-contract`, `p8-observed`, `p8-supervision`,
`p9-perception`, `phase6`, `phase7`, `probe-main`, `ps2-dev-gate`, `readonly-strict`, `reasoning`, `reasoning2`,
`rfc-final`, `ro-exceptions`, `s2-addon-install-hardening`, `s2-agent-jobs-lifecycle`,
`s2-agent-pipelines-robustness`, `s2-approvals-and-audit`, `s2-bridge-addon-snapshot`, `s2-browser-navigation-proof`,
`s2-cloud-route-consent`, `s2-file-effects`, `s2-memory-write-and-forget`, `s2-perception-verification`,
`s2-schedule-concurrency-parsing`, `s2-step-timeouts-and-stop`, `s3-autopilot-reporting`,
`s3-memory-durability-retention`, `s3-process-and-git-hardening`, `screen-capture-private`,
`sec-s0-cloud-secret-withholding`, `sec-s1-click-resolution-page-names`, `sec-s1-click-tier-before-ask`,
`sec-s1-dev-command-tiers`, `sec-s1-field-send-proof2`, `sec-s1-form-press-scope`, `sec-s1-keys-and-menu-tiers`,
`sec-s1-legacy-cli-entry-points`, `sec-s1-propose-change-runner-files`, `sec-s1-schedule-fire-binding`, `test-temp`,
`wf_b51087dd-7d5-1` … `wf_b51087dd-7d5-6`.

## The plan (each step needs Ahmad's word)

1. **Push the seven new archive tags** (outward-facing):

   ```sh
   git push origin archive/wt-aios-guard-2026-11-21 archive/wt-merge-pr33-2026-11-21 \
     archive/wt-merge-pr34-2026-11-21 archive/wt-merge-pr35-2026-11-21 archive/wt-verify-50-51-2026-11-21 \
     archive/wt-verify-52-54-2026-11-21 archive/wt-probe-m1-2026-11-21
   ```

2. **Remove the 118 REDUNDANT worktrees** (frees about 15.9 GiB):
   `state/verification/post-consolidation/cleanup-worktrees.sh --execute`. The script repeats every check at run
   time (still a worktree, HEAD still in `origin/main`, no change except the two symlinks, no process inside),
   deletes only the `models`/`.venv` symlinks (never their targets) and calls `git worktree remove` without
   `--force`, so git itself refuses anything with work in it.
3. **Remove the 11 ARCHIVED worktrees** after step 1: `cleanup-worktrees.sh --execute --archived`. It needs the tag
   on GitHub and re-proves the worktree still equals the tag before `git worktree remove --force`.
4. **Keep** the 4 ACTIVE worktrees. `verify-main-a8` goes once #69 is decided; `aios-guard` stays until GATE-3 step 2
   is resumed or dropped.

Not in this plan: deleting branches (146 local branches, this run's included, are already in `main`; that is a
separate decision), and `git worktree prune` (no worktree is prunable). The dry run printed 123 "would remove" lines (118 + the 5 archives
already on GitHub) and skipped the 6 whose tags are only local.
