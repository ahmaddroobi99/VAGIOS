# Repair the existing approved-project patch implementation

Scope: corrective review of Claude's already-committed d5f3e5d write mode;
no new capability, model, approved root, milestone acceptance or live action.
User requested continuation with the existing Claude session. Source edits
stay in the Codex worktree until coordinated review/integration.

Requirements: AGENTS.md cancellation, approved scope and secret handling;
AIOS_NEXT_STEPS_REQUIREMENTS.md stage G exact preview/apply/test/rollback flow.

Reproduced before changes: five headless failures in
state/review/test_patch_safety.py (shared checkout), 0.09 s. Apply and undo
follow a redirected parent outside the approved root; Stop during backup
still writes; a cancelled model reply publishes a proposal; undo loses CRLF.

Design: retain root/parent/file identities and original bytes at proposal time;
open parent directories with no-follow checks, bind replacement to their FDs,
compare identity and bytes before replacement, and check cancellation directly
before replace. Preserve original bytes for backup/undo and retain applied state
if cancellation arrives just after replacement. Refuse changed roots/targets.
No external package is needed. Race limit: another writer can mutate a file in
the last interval between comparison and atomic replace; no unconditional
compare-and-swap filesystem guarantee is claimed.

- [x] Reproduce five review failures with scratch files inside this repository.
- [x] Add bounded file snapshot/atomic replacement support and wire patch flow.
- [x] Promote the regressions and test valid apply/undo and repeated cycles.
- [x] Run focused tests, full suite, strict mypy and whitespace checks.
- [x] Send concrete candidate to existing Claude for review/integration.

Ruling: this repairs existing code; it does not accept Stage G or add scope.
Ruling: microphone results remain separate; MIC-01 confirmed by the user,
additional guide rows lack action evidence and need user confirmation.

Evidence: 8 red baseline / 2 positive, 18 focused green; full 470 passed / 113 subtests; mypy84. Independent review and Claude integration pending.

Final review: three findings reproduced red and fixed in one pass. Final
focused 21 passed; full 473 passed / 113 subtests; strict mypy84 (58 files).
Ruling: integrate the four verified source/docs files only if shared source
and index still match the clean checkpoint. Later Claude changes are docs
only; no source overlap. User continuation authorizes this reversible fix.
No milestone accepted, no app restart, no real project patch executed.

Completed: candidate 9d7ec71 integrated as 87d66c1 after source/index overlap
checks; shared full suite 473 passed / 113 subtests in 38.93s. Claude notified
through COLLABORATION; its response to this repair is still pending. Human
acceptance is separate: MIC-01–05 confirmed, MIC-06–12 pending.
