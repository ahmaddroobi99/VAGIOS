# Decisions — aios-guard (GATE-3: RFC-01 A8 and A9, the effect guard measured then enforced), 2026-11-19

Branch `feat/aios-guard` (worktree `.claude/worktrees/aios-guard`) from `7bf83ef`, GATE-2's certified head. Contract:
`state/backups/program/aios-2026-11-18-phase3/GATE3_BRIEF.md` (Ahmad's milestone D, D1–D3). Each entry: the decision,
its source, the alternatives, the reason. "For Ahmad to confirm" marks a reading of mine.

## Step 0: GATE-2's residuals (`docs/aios/GATE2_FINAL_VERIFICATION.md` §7)

1. **N4-1 and N4-2 (the auth re-check 4) are one commit.** Both are the same function's two findings (the writer's
   `_deliver` and the undo that calls it), and N4-2's fix needs N4-1's three-way outcome. The brief asks for each
   residual in its own commit; each has its own failing test (`PasteAttemptTests`), recorded failing on `7bf83ef`.
   For Ahmad to confirm. Alternatives: two commits, the first leaving the undo half-fixed.
   - `Desktop.paste` says what a paste did: `pasted`, `failed` (Ctrl+V tried and reported a failure: it may have
     landed) or `not_attempted` (returned before Ctrl+V: the clipboard could not be saved or written, or the guard
     refused). `paste_text` keeps its bool for every other caller.
   - The writer reads `not_attempted` as "nothing landed" (`_deliver` returns None), so an earlier revision's recovery
     stays when focus left inside the helper (N4-1, the reviewer's case 2b).
   - The undo's `before_change` (where it spends its derivation) runs inside the paste's guard, just before Ctrl+V. An
     undo whose paste was never attempted spends nothing, says the existing sentence "The editor is not in focus."
     (evidence `focus refused`), puts nothing on the clipboard and can be asked again (N4-2). **Spoken words:** that
     undo said BC-9's "The undo did not finish, so the draft may be partly changed. The original draft is on the
     clipboard: paste it into Mousepad." before; it now says "The editor is not in focus.", which is true (no Ctrl+V
     was pressed). For Ahmad to confirm.
2. **The order-dependent timing test is shielded from collection pauses, its margins unchanged.**
   `tests/test_step_tokens.py::LateCompletionTests::test_the_refusal_to_start_it_again_expires` failed in both of this
   step's gate runs (`gate3/gate-n4.txt`, `gate-n4-2.txt`: 1 failed, 3125 passed each) and passed alone and with its
   neighbours (`gate3/step0-n4-after.txt`). Its 1 s window (a 0.1 s limit, refused for ten times that from the
   worker's start) must hold from the first report to the second ask; decisions entry 46 of the gateway branch found
   the whole run's large heap (about 1.07 M tracked objects once `tests/test_authgate.py` is imported) gives one
   collection about 140 ms, and the heap is larger in the whole targeted run. The window is now run with the collector
   off (`gc.collect()` first, `gc.disable()` until the second ask returns). Nothing GATE-3 changed reaches that path (a
   bare runtime step); the product holds no such heap, and real limits are seconds. For Ahmad to confirm.
   Alternatives: wider margins (rejected: that loosens what the test checks); leaving it (every gate run fails).
