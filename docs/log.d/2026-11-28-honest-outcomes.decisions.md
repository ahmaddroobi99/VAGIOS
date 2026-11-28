# Decisions — honest-outcomes — 2026-11-28

Batch W5-C of the completion run (`state/verification/mission-2026-11-25/plan/WAVES.md`), branch
`fix/honest-outcomes` from `1f8a62e1`. The owner's rule: nothing is reported as done or verified without evidence.
Written before the code, as the section asks: for each item, what the person hears, sees in the task list and finds
in the effect log today, and after the change. A pin moves towards saying less, never towards claiming more.

## H1. A5: "outcome unknown after its time limit" is UNKNOWN, not FAILED

- Today. A step whose worker ran past its time limit, then was refused its notes write (it did its work after the
  limit), returns evidence `outcome unknown after its time limit` (`runtime.py` `_once`). The evidence is not in
  `contracts._UNCONFIRMED`, so `classify` reads the step FAILED. The person hears "That timed out, and it may have
  finished just after; check it before you ask for it again." and then, in a task of several steps, "Once that is
  fixed, say resume the task to try again from step N." The task list shows the step `failed`, the task `failed`
  and resumable from that step; an idempotent tier 0 or 1 step whose words match a passing failure class (a page
  that "did not load") is tried again by the orchestrator's recovery. The late rows a worker writes after its limit
  (`finished after its time limit; not verified`, `ended after its time limit`) read FAILED on the console too.
- After. Every evidence string the runtime writes for "may have happened" is in `_UNCONFIRMED` and reads UNKNOWN:
  `outcome unknown after its time limit` and the two late rows (a worker that finished after its limit did act; one
  that stopped at its own check after its limit may have acted before it). The task says "Step N, <step>: <said> I
  could not confirm it, so I stopped and will not repeat it." (the orchestrator's existing UNKNOWN reply), offers no
  resume as if nothing happened, and nothing is retried. The effect log is unchanged (its ``cancelled`` with
  execution ``unknown`` already reads "unknown").
- Alternatives: a separate list in runtime.py checked by the orchestrator (two places to keep in step: rejected);
  classifying by the word "time limit" (a new phrase could be missed or caught wrongly: rejected).
- The test collects every evidence literal `runtime.py` writes (an AST walk) and requires each to be named in the
  test's table, so a new evidence string fails the test until someone says whether it may have happened.

## H2. A3: keys whose effect cannot be seen are "delivered", not "proved" (design when reached)

- Today. `keyactions.verify_keys` returns True for "<window> is still in front; the effect of the keys is not
  visible to Voice OS" and "another window came to the front after the keys". The runtime records the step
  verified, the task list shows it `verified`, the lamp says Done, the effect log writes `verified`, `proved`,
  verify level `delivered`.
- After (to be settled before its code, in H2a below): the reply, the record and the effect log say the keys were
  delivered and their effect was not seen; nothing verified by an effect check today loses its verification.

## H3. N-tasks-2: a self-reported ok is not written "proved" (design when reached)

- Today. `Gateway.verified` writes verification `proved` for any ok result, whatever the capability's
  `verify_level` (`self_reported`, `delivered`).
- After: only an observed level writes `proved`; the effect log and the task record say a self-reported result was
  reported by the capability. No effect check is added and no ratchet count moves.

## H4. N-tasks-1: a Stop during a step names the step and says it may have acted (design when reached)

- Today. Stop while a step runs is logged by `Runtime._stopped` with no step (`step_id` ""), counted cancelled; the
  orchestrator marks the running step `failed` and says "Stopped after K of N steps."
- After: the record names the step that was running; the reply says, for example, "Stopped during step 2 of 5. It
  may have taken effect." Whether the task can be resumed stays as today unless a reading shows a resume is safe.

## H2b. A3 deferred: the smallest honest change breaks the theme plan, and the right one needs files outside the batch

- Tried (patch kept in `state/verification/mission-2026-11-25/honest-outcomes/a3-tried.patch`): `verify_keys`
  returns False with "keys delivered; their effect is not visible to Voice OS" (or "...; another window came to
  the front after them"), both in `contracts._UNCONFIRMED`, so the outcome is UNKNOWN, as for an unseen click. Its
  tests passed (`a3-focused2.txt`), but the gate's targeted run failed in `tests/test_choose.py`
  (`gate3.txt`): "find a dark blue theme, compare the options, and apply the selected theme" now stops after its
  first step (Ctrl+K Ctrl+T opens VS Code's colour themes, a FRONT key action) with "I could not confirm it, so I
  stopped and will not repeat it." instead of reading the options and asking "Say approve". The theme plan is a
  feature the owner uses; changing its test would ship a regression, so the change was not committed.
- Why it is larger than its description: telling a delivered-only result apart while letting a task go on needs an
  outcome between SUCCEEDED and UNKNOWN. `contracts.Outcome` is read by `lifecycle_states.OUTCOME` (every value must
  be in it; `audit.last_failure` indexes it), the panel's lamp table (`panel._OUTCOME_LAMPS`), `recovery.classify`
  and the orchestrator's success path (`orchestrator.py` below line 342, where a step is marked `verified`), and
  the task store's step states: all outside this batch's files.
- Smallest next step (a batch that owns those files): add `Outcome.DELIVERED` ("delivered, effect not seen"):
  classify a record with `verified: true` and a delivered evidence as DELIVERED; map it to State.COMPLETED's
  neighbour or a new state in lifecycle_states; lamp "Sent"; the orchestrator goes on after it but says "Done,
  N steps; 1 of them delivered, not checked"; `Gateway.verified` writes it with level `delivered` and a word that is
  not "proved". Then `verify_keys` returns its delivered evidence for the FRONT check.

## H3a. N-tasks-2 settled: a self-reported ok is written "reported" (coordinator's answer 1)

- Today. `Gateway.verified(grant, ok=True, level="self_reported")` writes event `verified` with verification
  `proved`. The runtime's audit row is `verified: true` with the capability's evidence; nothing in it says the
  result is the capability's own reply. The person hears the capability's reply; the lamp says Done; the task
  list shows the step `verified`. 24 capabilities acting at tier 1 or more are self-reported
  (`tests/test_c0_ratchets.py::NOT_EFFECT_VERIFIED`), and so is every test fake that uses `tests/faults.py`'s
  `FAKE_CONTRACT`.
- After. The effect log writes event `verified` with verification `reported` and level `self_reported`; the
  runtime's audit row of that step gains `"proof": "reported"` (a key only added, ADR-0009; absent on every other
  row, so `tests/test_c1_contracts.py::AuditKeyTests`, whose fake is effect-checked, keeps its key set). A checked
  (effect, task, delivered) ok is still `proved`; a failed one is still `verification_failed` / `not_proved`. What
  the person hears, the lamp and the task list do not change: this item says what was recorded, and adding a check
  is Wave 3's W3-A1. No ratchet count moves.
- `authz.VERIFICATION` gains the one word `reported` (`src/voice_os/authz.py`, outside the batch's list; allowed by
  `coordinator-answer-1.md`). Nothing else in authz.py changes: `_closed` and `conforms` read the set.
- Readers of the effect log's `verification` field (grep for "verification", "proved", "not_proved" in `src/`,
  `scripts/`, the console's Python and JavaScript, on 2026-11-28 at `aa3343f4`):
  - `authz.py:344` (the event builder, `_closed`): accepts the word because it is in the set.
  - `authz.py:384` (`conforms`): the same; an old line with "", "proved" or "not_proved" still conforms.
  - `authgate.py` `Gateway.verified` (the writer) and `_undo_ended` (writes "proved" or "" for an undo's
    rollback, unchanged).
  - No reader counts, shows or speaks the field: `authz.outcomes` reads the event names (`verified` stays
    `verified`), and the console's `dashboard.js` and `live.js` do not read it (their "verification" is the
    word in a heading, and the approval words). `contracts.ActionSpec.verification`, `taskplan.py:168` and
    `orchestrator.py:139` are another field of that name (the check's function name), not this one.
  - So the word reaches nothing the person hears or sees as "verified".
- Moved pins: none found (the four tests that pin `("proved", <level>)` are effect or task levels:
  `tests/test_e2e_scenarios.py:474, 1091, 1137`, `tests/test_single_schedule_cancel.py:214`). The closed set
  itself is pinned only by the new test
  `tests/test_honest_outcomes.py::SelfReportedTests::test_the_vocabulary_has_the_new_word_and_old_lines_still_conform`.
- Alternatives: verification "" with the level in `verify_level` (no claim, but a reader must infer it: the
  coordinator preferred an explicit word); "not_proved" (means its check did not prove it, which a reader reads
  as failed: rejected).

## H4a. N-tasks-1 settled: a Stop while a step's effect ran is recorded on that step as may-have-acted

- Today. Stop while a step's capability is running (`Runtime._once`: the run returns or raises after the token was
  cancelled) raises `Cancelled`; `Runtime._stopped` logs one row with no step (`step_id` "", no capability),
  approval `cancelled`, evidence `cancelled`, so `contracts.classify` reads it CANCELLED (the console counts a
  cancel). The person hears "Stopped." for a single command. In a task the orchestrator marks the running step
  `failed`, the task `cancelled`, and says "Stopped after K of N steps." (K counts the steps done before it, so the
  stopped step reads as not done, and `failed` reads as "it did not happen"). The effect log is right already
  (`cancelled` with execution `cancelled`, or `unknown` for a notes write after the work; the gateway's record).
- After. When the step's run had begun (its grant's `executing` block was entered and `capability.run` called), the
  row names the step (`step_id`, `capability` and its contract keys, as every step row) with evidence
  `stopped while it ran` (`contracts.STOPPED_PART_WAY`, in `_UNCONFIRMED`), approval still `cancelled`, verified
  false; `classify` reads that evidence UNKNOWN before it looks at the approval, so the lamp says Unconfirmed, not
  Cancelled. A single command still says "Stopped." (or what a file batch said it left done). In a task the
  orchestrator says "Stopped during step 2 of 3. It may have taken effect.", leaves that step `running` (the task
  store's "may have happened", as after an UNKNOWN step), and moves the task `cancelled`.
- Kept. A Stop that came before the run began (before the gateway's attempted record, between steps, while an
  approval was asked, the gateway refusing a stopped grant) is still the plain row with no step, CANCELLED, and the
  task still says "Stopped after K of N steps." with the step marked `failed` as before.
- Resume: unchanged, none. The task is `cancelled`, which `TaskStore.resumable` does not offer (`RESUMABLE` is
  interrupted, failed, awaiting approval). A resume would run the stopped step again, and it may have acted: in
  doubt, no resume (the section's rule). The person can say the step again after checking it.
- Alternatives: approval of the step's own run (`auto`, `spoken`) with the new evidence (the row would then not
  say Stop came; rejected); a flag on the runtime set before the raise (state that outlives a Cancelled caught
  elsewhere; rejected for a `Cancelled` subclass that carries the step, `runtime.StoppedDuring`); marking the step
  `failed` with the new words (the task list would still say it did not happen; rejected).
- Moved pin (found by the focused run, `n1-focused.txt`): `tests/test_browse.py::StepTests::test_stop_during_a_step_ends_the_run`
  ("Stopped after 1 of 3 steps." → "Stopped during step 2 of 3. It may have taken effect."): its Stop comes after
  the click of step 2 was made, so the old words said the step had not happened when it had. The pin moves towards
  saying less (it no longer implies the click did nothing); `desk.pasted` and the run's end are unchanged.

## H5. The owner's list of false successes (DIRECTIVE_11 section 6): each case and the test that pins it

Each test below drives the public path (the actor or the runtime on the existing fakes) and asserts both the reply
and the record: never verified, never "Done". Read on 2026-11-28 at this branch; no new test was needed, because
each case had one.

- A file save that fails: `tests/test_save_check.py::SaveTests::test_no_sign_of_a_save_is_not_a_save` (no sign: not a
  save) and `tests/test_save_check.py::SaveTests::test_a_save_whose_file_cannot_be_found_is_said_unconfirmed` (verified false, UNKNOWN, "the save is
  not confirmed"); `tests/test_task_history.py::WriteFailureTests::test_a_failed_write_that_removed_its_file_says_nothing_was_saved`.
- A browser navigation that fails: `tests/test_bridge_results.py::PickTests::test_an_error_page_at_the_results_address_is_never_said_to_be_opened` ( "Server
  Not Found", "Problem loading page", a security warning, a 404 → "<title> did not open: Firefox shows ...", record
  verified false) and `tests/test_bridge_results.py::PickTests::test_another_pages_title_at_the_results_address_is_uncertain_and_never_said_to_be_opened`.
- An application that does not start: `tests/test_app_start.py::SpawnTests::test_a_firefox_that_starts_but_shows_no_window_did_not_open`
  ("Firefox did not open.", at most two starts) and the case above it ("Mousepad could not be started.");
  `tests/test_projectreport.py::ActorTests::test_mousepad_not_opening_is_said_and_not_verified`.
- An external send that cannot be confirmed and is never sent twice by a retry:
  `tests/test_send_verification.py::TerminalSendTests::test_an_enter_the_screen_does_not_show_is_unconfirmed_and_never_pressed_again`
  (UNKNOWN, "I cannot confirm", Enter pressed once) and
  `tests/test_cross_safety.py::UnverifiedSubmissionTests::test_c_an_unverified_send_is_unconfirmed_and_nothing_presses_enter_again` (in a
  task: no retry presses Enter again).
- A cancel that races the end of a step: `tests/test_honest_outcomes.py::StopTests` (this batch, N-tasks-1: Stop
  while the step's effect runs is UNKNOWN on that step, "Stopped during step 2 of 3. It may have taken effect.");
  `tests/test_single_schedule_cancel.py::StopTests::test_stop_while_the_schedule_file_is_written_is_recorded_cancelled`.
- A step whose end state is ambiguous: `tests/test_honest_outcomes.py::TimeLimitTests` (A5: after its time limit,
  UNKNOWN, not retried, no offer to try again); `tests/test_keyactions.py::ClickTests::test_a_click_that_changes_nothing_is_reported_and_unconfirmed`
  and `tests/test_hints.py::ClickTests::test_a_click_that_changes_nothing_is_unconfirmed` ("nothing changed after
  click": verified false, UNKNOWN).
- Known gap kept open: a key press whose effect no check can see is still recorded verified (A3, deferred: H2b).

## H6. Round 1, C1: a check that could not confirm a step is UNKNOWN whatever the runtime joins to it

- Found by the review of `e552a412` (`review-r1-full.json`, C1, blocking). `Runtime._once` joins
  "; finished after its time limit" to the capability's own check when its run returned after its limit, inside
  the 0.4 s the runtime waits. "no read-back after Enter; finished after its time limit" was in no set, so it read
  FAILED: an idempotent tier 0 step was run again by recovery, and a send that may have gone was offered "say resume
  the task to try again from step 1" with its step `failed` (the reviewer's probes, `review-r1-full/probe1.txt`,
  `probe2.txt`). H1's walk skipped `+`, so it never saw the joined string.
- Today (at `e552a412`). Heard in a task: "Step 1, send it: I pressed Enter. I did not run: open git hub. Once that
  is fixed, say resume the task to try again from step 1." Task list: step `failed`, task resumable from it. The
  lamp: Failed.
- After. The joined words are a constant, `contracts.OVERDUE`, and `classify` (and `private_evidence`, so a private
  capability's row keeps it) reads the evidence before them: the check decides the class, the suffix only says
  when. An unconfirmed check after the limit is UNKNOWN: "Step 1, send it: I pressed Enter. I could not confirm it,
  so I stopped and will not repeat it. I did not run: open git hub.", the step left `running` (may have happened, a
  resume warns first), nothing tried again. A check that saw the step fail is still FAILED, one that saw it done is
  still SUCCEEDED (`tests/test_step_tokens.py:205` keeps "the file is there; finished after its time limit"
  verified). The effect log is unchanged.
- The walk (`tests/test_honest_outcomes.py::runtime_evidence`) now expands `+`, reads the names a function sets to
  a string, and writes `{check}` for the capability's own words; every joined shape it finds is tried with every
  unconfirmed evidence, so a new suffix the runtime joins cannot turn "could not confirm" into FAILED unseen.
- Alternatives: the overdue mark in a separate record key (a new key every reader of the row would have to learn,
  and the console shows the evidence: rejected); adding each joined string to `_UNCONFIRMED` (every unconfirmed
  string twice, and the next suffix forgotten: rejected).
- Moved pins: none.
