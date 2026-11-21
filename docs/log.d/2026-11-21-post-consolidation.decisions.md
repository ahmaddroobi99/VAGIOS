# Decisions — post-consolidation verification — 2026-11-21

1. **Scope and authority.** Ahmad's pasted brief of 2026-11-20 23:3x MST ("post-consolidation verification, GATE-3 and
   release certification") asks for baseline verification, automated verification, a live acceptance matrix, a
   GATE-3/#69 safety review, a stability test, a worktree audit and a certification, and withholds: merging #69,
   activating GATE-3 live, removing worktrees or branches, restarting or interrupting the running Voice OS, pushing,
   and changing safety policy. This batch therefore only reads the root checkout and the running process, runs tests
   in its own worktrees (`post-consolidation`, branch `verify/post-consolidation`; `verify-main-a8`, detached), and
   commits its documents on its own branch. Nothing is pushed or merged.
2. **The baseline moved; continue.** The brief names `11dd422c`; `main` is `19b68814`. The two later commits change
   only `TABLE.md`, one new log file and one status file, and no code path, so the verification proceeds on
   `19b68814` and records the difference (BASELINE_VERIFICATION.md, discrepancy 1).
3. **Judge the consolidation as committed.** The recorded gate pass (`gate-3.txt`) judged the staged tree before the
   merge commit. The gate is run with `--committed --base 4336587c --targeted`, so the merge and both docs commits
   are judged as they are on `main`. `--require-certified` is not used: `4336587c`'s green whole-suite run is
   recorded only outside the repository logs
   (`state/backups/program/aios-2026-11-18-phase3/merge14-suite-after-pr32-4336587c.*`), so the `base` check stays an
   advisory, as in the consolidation's own runs.
4. **#69 is evaluated as a merge, without committing one.** A detached worktree at `19b68814` holds
   `git merge --no-commit --no-ff 52c6ef8` (git reported no conflict); the whole suite and the gate's checks run
   there. No merge commit exists anywhere.
5. **Live acceptance is not attempted.** Speaking, hearing, clicking and pairing need Ahmad (AGENTS.md §5). Playing
   synthetic speech into the microphone would act on the live desktop through the running instance, which the brief
   withholds, and would not be a human acceptance. The matrix references the existing procedures
   (`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, `scripts/acceptance_guide.py`) and adds steps only where none exist
   (B4, C4, A6). `voice-os run --dry-run` is not used either: it writes the live `state/audit.jsonl` and may call the
   cloud model chain.
6. **Stability: observe the live process, read-only; compare GATE-3 in isolation.** A second Voice OS would contend
   for the microphone, the window and the state, and activating observe mode live is withheld. So the two-hour test is
   a read-only observation of pid 243318 (every 30 s: /proc, the panel and memory logs, the audit files' sizes,
   `arecord -l`, the Bridge port, the Layla window, system memory), while the test runs load the machine, and the
   GATE-3 comparison is a whole-suite run on main + #69 against main plus a micro-benchmark of `authgate.require`
   (temporary trail, no live state).
7. **Archive unique worktree work before proposing removal.** Seven worktrees held work found nowhere else: the
   merge agent's staged merges in `merge-pr33`, `merge-pr34`, `merge-pr35`; GATE-3 step 2's uncommitted files in
   `aios-guard`; local-only commits in `verify-50-51`, `verify-52-54`, `probe-m1`. Each is kept as a local tag
   `archive/wt-<name>-2026-11-21` (commit trees built from a copy of the worktree's index, so no worktree, index or
   branch changed; `git diff <tag>` in each worktree is empty). Pushing the tags and removing worktrees are Ahmad's.
8. **Where the deliverables live.** The brief names the files but not their folder. They are under
   `docs/verification/2026-11-21/` so the repository root does not gain seven files and a later run does not
   overwrite them; `TABLE.md`, the tracking document, links them.
9. **Certification wording.** AGENTS.md §5 and the brief both bar certifying without the live checks. The
   recommendation is NOT CERTIFIED; it can become CONDITIONALLY CERTIFIED only when Ahmad accepts the listed
   limitations in writing.
10. **The gate's two failures over the consolidation range are reported, not waived or worked around.** Judged as
    committed, `4336587c..19b68814` fails `commits` (4 of the 34 imported historical commits lack the trailer) and
    `secrets` (imported `e691027` re-adds the injection test's fake OpenSSH key fixture, which `e1cb6795` had already
    put into `main`). The tree on `main` gains no new violation. Fixing either means rewriting `main`'s published
    history, which is forbidden, and the gate is not changed. The batch asks Ahmad to accept them as a one-time
    exception for that range: batches judged from `19b68814` or later do not see these commits.
