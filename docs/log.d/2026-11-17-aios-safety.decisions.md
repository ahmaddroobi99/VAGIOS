# Decisions: overnight SAFETY workstream (branch aios/safety, 2026-11-17)

Per-batch entry file (instead of editing docs/DECISIONS.md). Each fix is written down before its code
(`docs/gios/phase-c/I<n>_*.md`), its failing tests land as strict expected failures (as I-1's did, Ahmad's D8 there),
then the fix removes the markers. Decisions taken overnight are for Ahmad to confirm.

## 2026-11-17 — I-4: a fix is proposed only for the project its step is bound to

- **Ahmad's requirement (2026-11-16, Q6):** "Bind execution to the exact approved project."
- **Found:** `run_propose_fix` ignored its `project` argument and used the last test run's project
  (`fixes.py:155-160` at `0733483`), while the step's target and its question were for the project in view.
- **Decided overnight, for Ahmad to confirm (write-up §6):**
  - D1: one check (`fixes.project_problem`), run by `propose_fix`'s binder (refused before any question) and again
    by the handler (the run). Alternatives: the handler only (asks a question that "approve" then refuses); binding
    "this" to the run's project (changes what "this" means, and the goal line would need the project's name, which Q3
    keeps unchanged).
  - D2: the refusal "The last test run was of A, not B, so I proposed nothing. Run the tests of B first, then say
    propose a fix." (a refusal, no approval sentence changes).
  - D3: the fix job fails closed when another project comes into view during it, rather than a new grammar phrase.
- **Tests:** `tests/test_project_binding.py` (safety category): 4 strict expected failures, 3 pins of what must not
  change.
- **Fix (2026-11-17):** as proposed; `docs/gios/phase-c/I4_PROJECT_BINDING.md` §8. The change set is kept under the
  bound project's name (equal to the run's by the check).

## 2026-11-17 — I-5: task commands are words to write while dictation is on

- **Ahmad's requirement (2026-11-16, Q6):** "Ensure dictated content cannot unexpectedly execute commands."
- **Found:** `Actor._task_command` runs before the field, Mousepad and the page take the words (`ptt.py:602` at
  `0733483`), and hands-free admits every word while dictating; only the supervision phrases stood aside.
- **Decided overnight, for Ahmad to confirm (write-up §6):**
  - D1: typed with or without her name (the actor cannot tell; every other named command is typed during dictation
    already). Alternatives: act only when named (a gate-to-actor interface change, a wake-word rule change); act
    push to talk only (two behaviours for one phrase).
  - D2: the task commands only; the other command branches before the writer and the page (resume draft, forms,
    agent names, "new email", spoken settings, brainstorm) are listed in the write-up §3 for a decision.
- **Tests:** `tests/test_dictation_commands.py` (safety category): 10 strict expected failures, 2 pins.
- **Fix (2026-11-17):** as proposed; `docs/gios/phase-c/I5_DICTATION_COMMANDS.md` §8. "cancel the task" moved,
  unchanged, from `ptt.Actor._cancel_task` to `longtask.LongTasks.cancel_task` to keep `ptt.py` within its budget
  (1,943 → 1,882 lines; the budget lowered to 1,882, as its rule says).

## 2026-11-17 — I-9: every planned step goes through the runtime's gate

- **Ahmad's requirement (2026-11-16, Q6):** "Enforce the authorization gate on every execution path." Scope decided by
  Ahmad on 2026-11-16: every planned step goes through the existing runtime gate; no universal gateway (RFC-01's
  gateway is not approved).
- **Found:** `Actor._run_one` (`ptt.py:1377-1387` at `0733483`) ran every step but "run command" ones through
  `Actor.accept`, so dictation, the actor's questions, the task commands and the page follow-ups could take a step's
  words, and their own record counted as the step's result. Two ways in were reproduced: "long task …" said while
  dictating (closed by I-5), and the fix job approved after dictation started while its question waited (its first
  step "run the tests of calc" was typed into the field).
- **Decided overnight, for Ahmad to confirm (write-up §6):**
  - D1: the fix job's steps go through the runtime too.
  - D2: after a step, the actor still notes the site it opened (`_note_site`); the other things `accept` did around a
    runtime command (add-on wait, model plan for uncaught words, fuzzy suggestion) are not done for a step.
  - D3: a step that opens a coding agent opens it without starting dictation into its box.
- **Tests:** `tests/test_planned_steps.py` (safety category): 3 strict expected failures, 1 pin.
- **Fix (2026-11-17):** as proposed; `docs/gios/phase-c/I9_PLANNED_STEPS.md` §8. `Actor._run_one` sends every step to
  `Runtime.command` (which runs its held spec through `_begin_step`) and keeps `_note_site`; no other module changes.
  The pin of the write-up's test table was corrected before the fix: a sentence of two identical commands is not
  split into steps, so the pin runs the same two steps through the orchestrator with dictation off.

## 2026-11-17 — I-3: equivalent operations, equal tiers (never lowered)

- **Ahmad's requirement (2026-11-16, Q6):** "Normalize equivalent UI and keyboard operations."
- **Found:** a click whose label closes, quits, exits or saves was tier 1 (`clicks.tier_for_label`), where the keys
  that do the same are tier 2 (`keyactions._CHANGES`); "close this tab" (Ctrl+W) tier 1 where "press control w" is
  2; the field's "undo" with nothing of its own left pressed Ctrl+Z unasked.
- **Decided overnight, for Ahmad to confirm (write-up §6):** D1 the words close, quit, exit, save (whole words);
  D2 "close this tab" tier 2; D3 the field's undo refused with nothing of its own, pointing to the asked path.
- **For Ahmad, not changed:** D4 the writer's undo of a revision (its record says tier 2 with approval not required;
  recommended: ask, as "undo the change" does); D5 cancelling a schedule (not the same operation as creating one; with
  I-8); D6 "scratch that" (Ctrl+Z bounded by its own phrases, without a read-back).
- **Tests:** `tests/test_equivalent_tiers.py` (safety category): 7 strict expected failures, 4 pins.
- **Fix (2026-11-17):** as proposed, with one correction; `docs/gios/phase-c/I3_EQUIVALENT_TIERS.md` §8. The field's
  undo still presses Ctrl+Z after Voice OS's own "select everything" or "clear this field" (its "Say undo to bring it
  back" promise); only with nothing of its own left is it refused. Eight existing test files pinned the old tiers and
  were adapted (listed in §8); none lowers a tier.
