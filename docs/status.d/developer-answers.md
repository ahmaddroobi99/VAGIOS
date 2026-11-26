# Batch developer-answers (feat/developer-answers)

- Milestone: requirements synthesis 2026-11-22, batch 4 of
  `state/verification/finish-2026-11-21/requirements/BATCHES.md`: read-only developer answers made complete. Branch
  from `integrate/finish-2026-11-22` 250b2449, worktree `.claude/worktrees/req-developer-answers`. Not pushed, not
  merged.
- Scope: `src/voice_os/codehelp.py`, `devtools.py`, `files.py`, `patches.py`; new `tests/test_dev_answers.py`
  (registered under "agents" in `scripts/test_report.py`); these entries. No capability, tier or consent wording
  changed; no new network call (git fetch never runs).
- Checklist:
  - [x] detailed-a DEV-012 + detailed-b AT-N: "what changed in the project" says commits not pushed / behind its
    upstream (as of the last fetch) / no upstream, and whether the branch is merged into the default branch
    (`GitStatusTests`, 7 tests).
  - [x] base SPEC-10.4: "explain this project" names the declared test command and framework markers
    (`ExplainProjectTests`, 3 tests).
  - [x] base SPEC-10.9: the apply reply and the patch history say the remaining risks: failing tests by name, changed
    code files no test imports, a change no test checked (`ApplyRiskTests`, 3 tests; `UntestedFilesTests`, 1).
  - [~] next-steps SR-10, naming part: the proposal names the project and its folder (`ProposalNamingTests`,
    2 tests). Deferred: the apply question's words are made in `controls.py` (not this batch's file); the "which
    project" question is Ahmad's (flow change).
- Remaining: the apply question's project name (controls.py); "no remote, nothing pushed" for a repository with no
  remote (its exact answer is pinned in tests/test_codehelp.py, not this batch's file); see decisions D2, D6.
- Measured: no new process or service; "what changed" runs at most three more read-only git commands (remote,
  for-each-ref, branch --list), each through voice_os.readgit with its ten-second limit.
- Committed: eae79312 (DEV-012/AT-N, gate exit 0). Not committed: SPEC-10.4, SPEC-10.9 and the SR-10 naming part
  (devtools.py, files.py, patches.py and the rest of tests/test_dev_answers.py, with these records): their gate
  (2026-11-23 02:53-03:54) failed on a mypy lock timeout and 27 targeted failures in files this batch does not touch
  (test_m3 MisheardFollowTests, test_ws_persistence, test_ws_recovery, 16 not shown), and no second gate fitted the
  04:30 time box. The work is in the worktree, uncommitted, and as a patch in the notes folder.
- Blockers: the shared test lock (four gates queued, about 45 minutes each); the gate's default base 19b6881 makes
  every batch on the integration branch run about 2800 tests.
- Next: re-run the gate on the worktree as it is, explain or clear the 27 failures (run alone, and at 250b2449),
  commit; then the coordinator merges `feat/developer-answers` into the integration branch.
