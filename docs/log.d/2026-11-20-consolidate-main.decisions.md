# Decisions — consolidate-main — 2026-11-20

1. **Authorization and isolation.** The user explicitly requested merging all outstanding branches/PRs,
   resolving conflicts, pushing main, synchronizing locally, rerunning, and writing a development table and an
   A–Z Claude overnight prompt. Work is isolated in `.claude/worktrees/consolidate-main`. Existing runtime,
   tests, services, other worktrees and uncommitted guard development are preserved. No branch is deleted.
2. **Preserve newer replacements.** Thirteen distinct initial outstanding tips correspond to PRs #33–42,
   #66, #68 and #69. Many old patches already have reviewed replacements in main. Their ancestry is connected
   with an explicitly reviewed multi-parent merge; modern implementations remain. Unique guard/e2e changes
   are applied as patches, missing regression coverage is recovered, and the old report is archived under
   `docs/history/`. Its historical decision and test entries are imported into new dated log files with an explicit historical disclaimer. `TABLE.md` records each disposition. This avoids reverting current safety fixes merely
   to obtain a textual merge. In particular, the historical tier-2 installer experiment does not downgrade
   the current tier-3 installer.
3. **Conflict resolution.** `tests/test_step_tokens.py` keeps main's longer worker/lease timings and the
   guard branch's GC protection. GC is re-enabled only if it was enabled on entry. The category index includes
   both helper-tracking and e2e test files.
4. **Recover behavior with current contracts.** The old orchestration tests are adapted to the current
   prepared-contract and approved-file fixtures. A timeout cancels the child step token; the old change that
   treated it as cancellation of the whole utterance is not restored. Research restart must not repeat a
   previously completed search or summary.
5. **Honest durable memory.** A readable older database row does not prove that an in-memory replacement was
   stored. Recall compares scoped task/value content and counts only matching durable entries. Reproduced under
   a SQLite immediate write lock; no memory-store API redesign.
6. **Acronym filenames.** Whole-word topic matching recognizes an uppercase acronym followed by a CamelCase
   word (`MyAINotes`) while retaining the exclusion of unrelated words containing the letters.
7. **Fresh completion evidence.** Question jobs require a new successful non-timeout `TestRun` for the approved
   project. Persistent evidence from an earlier request is insufficient. Unreadable task snapshots are
   distinguished from readable empty snapshots and cannot certify a task transition.
8. **Handoff scope.** `TABLE.md` distinguishes implementation, historical fake tests, this integration's checks
   and remaining human acceptance. `CLAUDE_OVERNIGHT.md` prioritizes reproducible residuals and the existing
   authorized GATE-3 code/test plan. It does not authorize package installs, live enforcement changes, new
   services/APIs or automatic milestone acceptance.
9. **Commit attribution.** The integration was prepared in an OpenAI Codex session and finished, verified and
   committed in a Claude Code session the same evening. The merge commit ends with the gate's default trailer
   (`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`), and its body names the Codex preparation.
   Historical commit attribution is retained. No gate implementation or check is weakened.
10. **The e2e lifecycle pins follow GATE-3 step 0's N-5.** The first integrated whole-suite run failed two tests
    from #68 (`Scenario09…resumes_only_after_approve`, `Scenario10…tier_3_question…`). #68 was written on main
    before step 0, so it pinned `resume_task` and `forget_tasks` ending at a bare `completed`. Step 0's decision 4
    (`2026-11-19-aios-guard.decisions.md`, entry 85's N-5) deliberately ends an actor question's action at what it
    proved. The behaviour was meant to change, so the two pins now expect `verified`, with `verification` `proved`
    at level `task` (the resumed task ended completed) and `effect` (none of the forgotten tasks is stored). No
    source change.
11. **Historical report wording and the microphone check.** The gate's `mic` check flagged line 60 of
    `docs/history/COPILOT_DEVELOPMENT_REPORT_2026-11-02.md`, which says the microphone steps were not marked as
    settled: its "not" sat four words before the mark, outside the heuristic's three-word window. The word "as" is
    dropped from that phrase, and the report's header says so. The meaning is unchanged, the steps remain
    MANUAL-PENDING, and the check is not changed.
12. **`docs/system-design-current` joins as a fourteenth parent.** Its one commit (`7e9467b7`, pushed after the
    initial inventory, never a PR) is the system-design snapshot already carried in this tree, file for file,
    except a stray "enforceV" it introduced into `2026-11-11-gios-rfcs.decisions.md`; main's text is kept there. Adding
    it as a parent leaves no unmerged branch behind the root checkout.
13. **GATE-3's A8 stays out.** `feat/aios-guard` moved to `52c6ef8` (observe mode at all 65 primitives, `MODE =
    "observe"` in source) after the inventory, and its worktree holds uncommitted step 2 work. This merge carries
    step 0 (`2289571d`) only, so main's guard mode stays `off`. Shipping observe mode would make the running Voice
    OS write `unauthorised_effect` notes; that decision is Ahmad's at #69's merge, which stays open.
14. **Ahmad's word for main and the checkout (asked in the Claude session, 2026-11-20 evening).** If the full suite
    and the gate pass: commit, push to main, switch the root checkout from `docs/system-design-current` to main and
    fast-forward it, then stop the running Voice OS with SIGTERM and start it again on the new main.
