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
3. **R4-1 and N-5's residual: the two static pins see the shapes the re-checks named** (`tests/test_consent_fixes.py`).
   - The delegation walk (`DelegationTests._delegates`) follows calls through any voice_os function, four calls deep,
     and resolves `import … as`, dotted module paths, a capability table looked up then `.run`, and `getattr` or
     `__getattribute__` with a literal name (the consent re-check 4's p24 shapes, each a mutant test here). The widened
     walk finds one pair narrower than its class, `focus_application` to `open_project` (the re-check 4's p25). It
     cannot run: `run_focus` gives `_recent_project_window` `may_open` False, so `open_repo_of_this_command` is never
     called. It is excused by name (`UNREACHED`) with that reason, and a test shows `run_focus` never reaches it. For
     Ahmad to confirm. Alternative: widen `focus_application`'s reply kinds to include choices (a reply that reveals
     nothing would be withheld on a cloud route).
   - The ask pin also catches `__getattribute__('ask')`, `__dict__['ask']`, `http.client`'s connections, a cloud model's
     `opener` called directly, a sending program (curl, wget, …) first in a literal argument list, and the SDK's
     `messages.batches.create` (the re-check 3's I to N, each a mutant). The three sends of those kinds in src today are
     listed: the two `opener` requests of `CloudModel` and the console's loopback check (`console/embed.answers`,
     127.0.0.1 only).
   - These pins stay the second line: GATE-3's `require("cloud_send")` at every send (step 1) is the first.
4. **Entry 85's N-5: an actor question whose action returns words ends at what it proved** (`questions.proof`), read
   back from Voice OS's own state after the action, never from what it said: `forget_tasks` when none of the tasks is
   stored any more; the fix job's `lease` when the project's last test run passed (a job that fixed nothing is
   `verification_failed`); `resume_task`, `run_plan` and `resume_plan` when every task the action started or moved ended
   `completed` and there was one (level `task`); `rewrite_draft` when a new proposed revision is held. Nothing spoken
   changes. For Ahmad to confirm. Alternative: the actions return `Outcome` themselves (`ptt.py` is at its line budget).
5. **C2's information is written into the contract, not changed** (`authz.outcomes`, `approvals._flush_at_exit`,
   `authgate._flush_at_exit`): both kinds of `cancelled` read "cancelled" alike, and the events tell them apart by
   `execution`; with several brokers or logs on one file the exit flush writes each one's kept lines in its own order,
   so lines of two can stand out of time order, and each carries its time. Acceptable as it is (the brief).
6. **Entry 85's tracking items: the runtime's steps tracked, the clipboard tracked where it can be, Stop's key release
   never refused, typing given a ceiling** (`desktop.py`, `runtime.py`; `tests/test_helper_tracking.py`).
   - A runtime step's run is inside `cancel.tracking(token)` with the step's own token, so the desktop and clipboard
     helpers it starts are ended by Stop and by its time limit, as a typing phrase's already were. A helper that does
     not finish now fails the step (`HelperFailed`: "That did not finish.") instead of reading as an exit that is not 0;
     only a real desktop meets it (the tests' desktops are fakes).
   - The clipboard's reads (`xclip -o`) run in a session of their own, tracked by the phrase's or the step's token,
     and are refused once Stop came (`Cancelled`). Its writes (`xclip -i`) are refused once Stop came and are never
     tracked: the process `xclip -i` leaves to serve the clipboard must outlive the paste, so it is never ended or
     waited for. What a paste saved is always put back, after Stop too: the person's clipboard is never left holding
     our words.
   - `Desktop.release_modifiers` (Stop's own, `authgate.EXEMPT`) runs outside any tracking, so a cancelled token never
     refuses it; the EXEMPT helper stays out of `tracking`.
   - Typing's time limit has a ceiling, `TYPE_CEILING` (60 s a helper). A text whose typing would take longer is typed
     by several helpers in order, each within the ceiling, and Stop is looked for before each (a tracked helper raises
     `Cancelled` once its token is cancelled).
   For Ahmad to confirm, with the 60 s value. Alternatives: track the `xclip -i` parent only (its holder would still
   outlive it; not done: a second tracking mechanism for one helper); paste a long text instead of typing it (changes
   what the person sees).
