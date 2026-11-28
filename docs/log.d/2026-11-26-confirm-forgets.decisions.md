# Decisions — confirm-forgets — 2026-11-26

Branch `authz/confirm-forgets` from `integrate/finish-2026-11-22` 6a0f4532, worktree
`.claude/worktrees/m-confirm-forgets`. Scope: batch W2-A of
`state/verification/mission-2026-11-25/plan/WAVES.md`: I-8 and I-7 of `docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3
(Ahmad's Q6 of 2026-11-16: "fix all nine"; I-8: "Require explicit authorization"; I-7: "Apply appropriate
minimization and retention controls"), and p7-p8 REQ-P8-005.2 and REQ-P8-005.8.

This batch changes what the person meets (a new question). By the project's rule of 2026-11-16 the old behaviour, the
new behaviour and the regression tests of each such change are written here before its code (D1, D2, D3 were written
before any file under `src/` or `tests/` was edited), and each change is a commit of its own.

## D1. I-8, the five memory forgets ask first (written before the code)

**Old behaviour (at 6a0f4532, probed: `state/verification/mission-2026-11-25/confirm-forgets/probes/probe_base.out`).**
`forget_last` ("forget that"), `correct_wrong_memory` ("that is wrong"), `clear_task_context` ("clear this task
context"), `forget_project_context` ("forget this project") and `forget_context` ("forget the context") are tier 0
with the `memory` effect. In ordinary mode each deletes at once, from the session and from `state/context.sqlite3`
(`secure_delete`), and then says what it forgot. Read-only mode blocks them (the memory effect), a dry run previews
them, and hands-free none of them acts without the name.

**New behaviour.** The five are tier 2. In ordinary mode each first says what it will forget and waits:

| Said | Preview (said before the question) | Question |
|---|---|---|
| forget that | "I will forget the page Kalman filter - Wikipedia, at en.wikipedia.org." (the newest item, as "what do you remember" names it; with it, "also …" for the same file named by another item) | "Say approve to Forget the last thing I remembered." |
| that is wrong | the same preview | "Say approve to Correct the last thing I remembered." |
| clear this task context | "I will forget 2 things I remembered for this task: …; …." | "Say approve to Forget what I remembered for this task." |
| forget this project | "I will forget 2 things I remember for the project demo: …; …." | "Say approve to Forget what I remember for this project." |
| forget the context | "I will forget everything I keep about the work in hand: 3 remembered items, and this session's folder, file, options and likes." (a count, no names: this command's replies have never named an item) | "Say approve to Forget the task's context." |

- "approve" within the usual 15 seconds runs it, and the reply is the one it gave before ("Forgotten: …").
  "reject", or no answer, keeps everything.
- An item the sanitizer refused to keep (it may hold a secret) is named by its label only ("the page I opened
  last"), in the preview as in every other reply (`contextstore.Entry.said`): its remembered words are never said.
- With nothing to forget no question is asked: the sentence that said so before is said ("I remember nothing, so
  there is nothing to forget.", "I do not know which project is current, so nothing was forgotten.").
- The grant is bound to what was previewed, twice. (a) The runtime's own rule: the preview is made again at
  "approve" and a different one refuses ("That approval is no longer valid, so I did not run it."). (b) A digest
  of the items to forget (scope, item, task, times, values; 16 hex characters of SHA-256, never the words) is bound
  as the step's `items` argument before the question; the forget recomputes it when it runs and, when it differs,
  forgets nothing: "What I remember changed since I asked, so I forgot nothing. Say it again." So a change the
  preview's words cannot show (the same page title at another address) is caught too. A forget run with no bound
  digest forgets nothing (fail closed).
- Read-only mode still blocks, a dry run still previews, hands-free still needs the name (unchanged; tier 2 is
  blocked in read-only by its tier as well as by the memory effect).
- The audit log keeps, as for every tier-2 preview, the question and the preview's length, not its words; the four
  of `remember.py` are private as before, so their replies are a length too.

**"It asks again" (the section's words), as implemented.** A changed memory ends the waiting approval with one of
the two sentences above and nothing is deleted; the person says the command again and the new question previews the
items as they are then. The runtime does not put the new question itself: that would be a change to
`Runtime.approve` (`src/voice_os/runtime.py`), which this batch does not own, and every other previewed tier-2 step
(save summary, file moves, settings) already behaves this way. Alternative considered: re-ask inside the capability
(not possible: a capability cannot open a question). Recorded for the coordinator as a reading, not a gap in the
binding: nothing runs on a stale grant.

**No-op results change their record.** "forget this project" with no project in use, or with nothing remembered for
it, used to run and end verified; now it ends before the question, as every preview with nothing to do does
(`Runtime._prepare_step`: status failed, evidence "nothing to do"). The words said are the same.

**Alternatives.** Tier 3 ("approve submit"), as "forget my tasks" asks: rejected, the section and SPEC-2.6.8 say tier
2 with a preview, and tier 3 for the everyday "forget that" is heavier than Ahmad's answer requires. Preview by
count only for all five: rejected for `forget_last`, where the count is always one and the person must know which
item goes. Binding by the preview's words only: rejected, see (b).

**Files outside the batch's list, by the coordinator's written yes of 2026-11-25**
(`state/verification/mission-2026-11-25/confirm-forgets/coordinator-answer-1.md`, four limits), each edit named:

| File | Old pin | New pin | Why |
|---|---|---|---|
| `src/voice_os/fileagent.py` | `forget_context` entry: tier 0, `verify_level="self_reported"`, `valid`: no arguments; `run_forget_context` forgets at once | entry: tier 2, `preview`, `bind`, `bound_arguments={"items"}`, `valid` allows the bound `items`, `verify_level="effect"`; the bound-digest check at the top of `run_forget_context` | `forget_context` is that pack's entry (`tests/test_packs.py`, `tests/test_capability_contract.py` forbid overriding it from the registry). Nothing else in the file changes. |
| `tests/test_fileagent.py` | `test_nothing_in_use_is_said_and_forget_clears_it`: "forget the context" replies "Forgotten for this run only: …" at once; `test_reading_is_tier_0_and_opening_tier_1` lists `forget_context` at tier 0 | the question first, the place still in use before "approve", then the same reply; `forget_context` asserted tier 2 | pins move up only |
| `tests/test_e2e_scenarios.py` | Scenario "forget that" replies "Forgotten: …" at once | the question first, the file still in the store before "approve", then the same reply; the effect-log events of `forget_last` are the gated ones (asked, approved) at tier 2 | as above |
| `tests/test_readonly_confirm_gap.py` | `test_ordinary_mode_still_forgets`: "forget that" deletes at once; docstrings say tier 0 | the question, nothing deleted before "approve", the audit row approved by voice | as above |
| `tests/test_c0_ratchets.py` | `NOT_EFFECT_VERIFIED["forget_context"] = (0, "self_reported")` | the entry is taken off (the test demands it once the capability is verified by its effect); the count of tier ≥ 1 capabilities without an effect check stays 24 | limit 3 of the answer: `forget_context` gets an honest effect check instead of raising the count. `verify_forget_context` already reads the store itself (`ContextStore.holds_nothing`: no row in the file, nothing waiting, no scope held, no set-aside copy), so the level it declared was lower than the check it makes; only the declared level changes. |
| `tests/test_patches.py` | (D2's commit) "discard the change" replies "Discarded …" at once | the question first, the proposal still held before "approve", then the same reply | as above |

**Pins this batch owns that move (D1's commit):** `tests/test_c1_contracts.py` `DECISIONS` for the five: "abpp" →
"cbpp" (ordinary mode: allow → confirm; read-only block, dry run preview unchanged). `tests/test_remember.py`,
`tests/test_contextstore.py`: every forget driven through the actor goes through the question; a forget's `run`
called directly is given the digest its binder makes. `docs/CAPABILITIES.md` regenerated.

**Regression tests (written first, failing at 6a0f4532).** `tests/test_confirm_forgets.py`:
`ForgetAsksTests::test_each_forget_previews_what_goes_and_waits_for_approve` (five phrases: tier 2, the preview and
the question, the file unchanged until "approve", then gone; audit rows pending then spoken),
`::test_reject_keeps_everything`, `::test_the_grant_does_not_survive_a_changed_memory` (a changed preview; and a
change the words cannot show), `::test_nothing_to_forget_asks_nothing`,
`::test_a_private_item_is_named_by_its_label_only`, `::test_a_forget_without_its_bound_digest_forgets_nothing`,
`::test_read_only_blocks_and_a_dry_run_previews_as_before`, `::test_hands_free_still_needs_the_name`.

**Live checks this change needs (MANUAL-PENDING, Ahmad):** the five questions heard and answered by voice; see the
test log.

## D2. I-8, `discard_change` asks first (written before the code)

**Old behaviour.** "discard the change" (tier 0, effect `file_write`: a history line) drops the proposed code change
at once in every mode but a dry run, read-only mode included, and says "Discarded the proposed change to app.py.
Nothing was changed."

**New behaviour.** Tier 2. Ordinary mode: "I will discard the proposed change to app.py: 1 line added, 0 removed. No
file was changed by it. Say approve to Discard the proposed code change." "approve" discards it with the reply as
before; "reject" keeps the proposal ("apply the change" still works). With no proposal, or an applied one, no question:
the sentence said before ("There is no proposed change.", "The change is applied. Say undo the change first."). The
grant is bound to that proposal: its id is bound as the step's `change` argument before the question, and a
proposal with another id when it runs is not discarded ("The proposed change is not the one I asked about, so I
discarded nothing. Say discard the change again."). Read-only mode now blocks it, as it blocks `apply_change` and
every tier-2 step ("Read only mode will not discard the proposed code change."): stricter than before; a dry run
previews as before; hands-free needs the name as before (`handsfree._CHANGES_DATA`).

**Pins that move:** `tests/test_c1_contracts.py` `DECISIONS["discard_change"]` "aapp" → "cbpp"; `EXCEPTIONS`
keeps `discard_change` (it is still on hands-free's list while `file_write` is not a deciding effect, which is what
that table records) with its reason rewritten: I-8 is fixed, it asks. `tests/test_patches.py` as in D1's table.

**Regression tests (first):** `tests/test_confirm_forgets.py::DiscardAsksTests::test_discard_change_names_the_change_and_waits_for_approve`,
`::test_reject_keeps_the_proposal`, `::test_another_proposal_is_not_what_approve_discards`,
`::test_read_only_blocks_the_discard`.

## D3. I-7, `read_report` is as private as the summaries it reads (written before the code)

**Old behaviour.** `read_report` reads the page summaries aloud and its audit row keeps the whole reply, while
`summarize_page` and `summarize_it`, which made those words, keep a length.

**New behaviour.** `read_report` is `private=True`: its audit row says "Said N characters; the words are not kept."
and its evidence is the private form. What the person hears is unchanged; no tier, question or refusal changes.

**Regression test (first):** `tests/test_confirm_forgets.py::PrivacyTests::test_read_report_leaves_a_length_in_the_audit_log`.

## D0. Not an item of this batch: the integrator's fix of a failure at the base

`tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent` fails at
6a0f4532 (it asks a CloudModel with no grant; the enforcing effect guard refuses it). D1 edits
`tests/test_e2e_scenarios.py`, which that file imports, so the targeted gate selects it. The coordinator's two
approved lines (2026-11-26 08:14; identical on the integration branch and W2-F) are committed alone before D1:
the import of `tests.grants.with_grant` and `@with_grant("cloud_send")` on that test. Nothing else in the file.

**D2 as built (2026-11-26, after the tests).** The regression tests are named
`DiscardAsksTests::test_discard_change_names_the_change_and_waits_for_approve`, `::test_reject_keeps_the_proposal`,
`::test_another_proposal_is_not_what_approve_discards`, `::test_nothing_to_discard_asks_nothing` and
`::test_read_only_blocks_the_discard_and_a_dry_run_previews_it` (the last also checks that a dry run previews and
that hands-free still needs the name). `registry._control_arguments_ok` accepts for `discard_change` only the bound
`change`, eight hex characters (the form `patches` gives every proposal id). `tests/test_readonly_confirm_gap.py`'s
`session_only = {"discard_change"}` (tier-0 file capabilities) is left as it is: at tier 2 it no longer applies, and
that file is outside the batch's list for this item.

## D4. REQ-P8-005.2, the planner is told each remembered item's age

**Old.** `contextstore.planner_notes` labels a result list or page summary restored from the file "remembered from
earlier, not on the screen" but says nothing of its age (`docs/aios/requirements/p7-p8.md`, REQ-P8-005.2, PARTIAL).

**New.** The label carries the item's age, from the time it was last changed (`Entry.updated`, the same time
"what do you remember" uses for "from Sunday"): "Results remembered from earlier (3 days old), not on the screen: …",
"Page summary remembered from earlier (under a minute old), not on the screen: …". Ages are "under a minute", whole
minutes, hours or days. What was seen in this session keeps its old label (it is on the screen or just made; it has
no "remembered" age). Nothing the person hears changes; no tier, question or refusal changes; what reaches a cloud
planner is gated by the same settings as before (only the label's words change).

**Why this form.** The age goes before the label's colon and has no colon of its own: `consent.py` classes each
planner line (page text or results) by the text before its first colon, so that classification is unchanged.
Alternatives: a weekday as `remember.py` says it (rejected: a planner reasons better from "3 days old" than from
"Tuesday", and the weekday is ambiguous past a week); the age after the titles (rejected: it would read as part of
the last title, which is quoted data).

**Tests.** `tests/test_contextstore.py::PlannerNoteTests::test_each_remembered_item_reaches_the_planner_with_its_age`
(new; a fake clock, five ages), and `::test_restored_results_and_summary_are_labelled_remembered_not_on_the_screen`
(its two assertions now include "(under a minute old)": moved up, not loosened).

## D5. REQ-P8-005.8, retention counts from last use; expiry spares what the running task read (written before the code)

**Old.** A remembered item expires `RETENTION_SECONDS` (7 days) after its last change (`Entry.expires = updated +
retention`, `contextstore.sync`); reading it to act (opening the folder in use's main file, reading or saving the
report, "open it again") does not renew it, and `ContextStore.expire` removes an item past its time even while the
task of several steps that read it is still running
(`tests/test_contextstore.py::ExpiryTests::test_an_item_that_expires_while_running_leaves_the_session_too`, which
stays as it is: no task read that item).

**New.** (1) A step that reads a remembered item to act on it renews it: its `expires` becomes the step's time plus
the retention, written to the file in the same short transaction as the step's write-through; for the page summaries
each summary's own time is renewed too (they expire by their own times, `_expire_reports`). (2) While a task of
several steps or a plan runs (`current_task(active_only=True)`), an item a step of that task read is never removed
by `expire` (nor are the summaries by `_expire_reports`); once that task is over the item expires as any other.
Which steps read which item is a table in `contextstore.py` (`READS`, capability -> items, the pattern of
`PAGE_PICKS`), applied in `ContextStore.after`; "open it again", whose item depends on its argument, renews exactly
the page or the file it opened (`remember.run_open_again` calls `ContextStore.use`). Nothing the person hears
changes: "I keep them for 7 days" stays true (7 days from the last use); no tier, question or refusal changes.

**Why no new column.** `expires` already holds "last use + retention" once a use renews it; a `used` column would
repeat it (`used = expires - retention`). No schema change means no migration of an existing
`state/context.sqlite3`: the file stays at schema 2 and an older build still reads it. The age said to the planner
(D4) stays the time of the last change (`updated`): a use does not make the content newer. Alternatives: (a) a
`used` column, schema 3, migrated in place (rejected: no information `expires` lacks, and a migration is the one
risk the brief names); (b) renew every item the session holds after every step (rejected: nothing would ever expire
while Layla is in use, which keeps memory longer than the person asked); (c) renew what the planner was shown
(`planner_notes`, rejected for the same reason: every planned command would renew it); (d) track reads with a
wrapped notes dict (rejected: `runtime.py` owns the notes and is outside this batch; a wrapper cannot see reads of
plain text values).

**The table (each verified in the reader's code, 2026-11-26).** `place`: `main_file`, `open_file_here`,
`project_tech`, `search_docs` (each calls `options.place(ctx.notes)` unconditionally, `fileagent.py:294,597,496,522`);
`summaries`: `read_report`, `save_report` (`report.py:249,263`), `save_summary_file` (`makefiles._gathered`, :222).
Left out on purpose, and why: `move_files`/`rename_files` read the folder in use only when no fresh list is shown
(`fileops._these`), `create_file`/`create_folder` read the folder made only for "it"/"there"
(`makefiles._place`), so a table entry would renew what the step did not read; the remembered search is information
only (a pick reads the page again, `pick_result`, `choose_option`). Each of these needs one `ContextStore.use` line
in its own module (outside this batch's files): the smallest next step, recorded in the result.

**Regression tests (written first).** `tests/test_contextstore.py::LastUseTests`:
`test_a_step_that_reads_an_item_renews_its_retention` (fake clock: read at day 6, kept at day 12, in the file too,
gone at day 13 + 1 s), `test_a_step_that_does_not_read_it_does_not_renew_it`,
`test_the_summaries_read_for_the_report_are_renewed_each`,
`test_expiry_never_removes_what_the_running_task_read` (and it expires once that task is over),
`test_what_another_task_read_is_not_spared`, `test_the_summaries_the_running_task_read_stay_until_it_ends`,
`test_open_again_renews_only_what_it_opened`, and
`test_every_capability_in_the_table_is_registered`.

**D5 as built (2026-11-26, after the tests).** As written above. The renewal of a step that reads waits in the
store's pending changes (`_merge`) and is written by that step's own write-through, so a step still changes the file
in one transaction. A forget's bound fingerprint (D1) covers the summaries' own times: should a step read the
report between a forget's question and its "approve", the forget refuses with FORGET_CHANGED (the safe side), as for
any other change.

## D6. Stretch: PR #34's LockTests, ported

**What.** The tag `archive/wt-merge-pr34-2026-11-21` holds three `LockTests` for `tests/test_contextstore.py` (a
change, a forget and a forget-all that could not be written because another program held the file are finished by
the next sync), left out at the consolidation of 2026-11-21 because main lacked the behaviour. **Check.** Today's
store has it: refused changes wait, merged, in `_pending` / `_clear_all` and are made first by the next transaction
(`_apply_scopes`), covered by `WriteFailureTests`. **Decision.** Port the three tests as `LockTests` on today's seam
(`_locked`: another connection holds the file and the store waits 0.2 s), not PR #34's `store.busy_seconds` and
`hold` (today's store has no `busy_seconds`; adding a setting only for tests would be new surface). They add what
`WriteFailureTests` does not check: a changed value (A then B) reaches the file, and a forget-all leaves no byte of
what it forgot. No product code changes, so there is no failing run first: the tests pin existing behaviour.
Alternative: record "already covered" and port nothing (rejected: the two extra checks are cheap and were asked).

## D7. Review r1 C1 and C5: a use renews only what is still kept, and only what was used (2026-11-27)

**Finding C1 (blocking).** `ContextStore.after` renews what the step reads (`use`) before its write-through runs
`expire`, and `use` renewed without looking at the time: on a window left open for days, the first step that read an
item whose seven days had already run out (no step had expired it yet) gave it seven more, and `_renewed` lifted
every page summary's time to now, an old one whose own time was up included. At the base the step's sync removed
it. **Decision.** In `use`, an item whose `expires` is at or before now is not renewed (and not counted as read by
the running task), unless a step of the running task read it before (`_spared`: then it is still kept, as D5
promised, and the new read renews it). `_renewed` takes `since` (now minus the retention) and leaves a summary whose
own time is not after it alone, so `_expire_reports` takes it in the same step; for a spared summaries item `since`
is None (every one renewed, as before). **Alternatives.** Call `expire` at the top of `use` (rejected: `expire`
writes the file itself, so a step would no longer change the file in one transaction, D5); move `use` after `sync`
(rejected: the renewal would then be a second write after the step's own). **Tests (first, failing:
`r1-before.txt`).** `LastUseTests::test_a_read_after_the_item_expired_does_not_bring_it_back`,
`test_summaries_past_their_time_are_not_renewed_by_a_read` (the reviewer's two probes),
`test_a_read_renews_only_the_summaries_whose_own_time_is_not_up`.

**Finding C5 (low, taken: cheap).** "open the file again" renewed the remembered file before it looked for it, so a
file that is gone ("gone.txt is gone, so I did not open it.") was kept seven more days, and
`test_open_again_renews_only_what_it_opened` pinned that. **Decision.** `run_open_again` renews the file only when it
is there (`file.is_file()`), before it opens it. **Pin moved.** Old: that test used a gone file and asserted the
file was renewed. New: it opens a file that is there (the open itself is the stand-in, `mock.patch` of
`remember._open_file`: no editor, no window) and asserts the file is renewed and the page is not (the "only what it
opened" it is named for, unchanged); the new `test_open_again_does_not_renew_a_file_that_is_gone` asserts the gone
file keeps its own time and expires at day 7. Nothing is loosened: the renewal of an opened file is still checked,
and the gone case now has the stricter expectation. Nothing the person hears changes.

**Not taken in this round (non-blocking, recorded for the coordinator).** C3 ("asks again" is "say it again"):
re-asking needs `Runtime.approve`, which this batch does not own (D1 records the reading). C4 (an age on results and
summaries seen in a long session): the row's recorded gap (the restored label) is closed (D4); widening it is a
reading the coordinator may accept or schedule. S1 (a forget's question and binding cover only the project in use
while `_unname_elsewhere` also un-names the same file in other projects; BASE did the same at tier 0 with no
question): binding every scope and saying "also in N other projects" changes the preview's words, the fingerprint
and their pins; a follow-up item. S2 ("forget the context" deletes the set-aside damaged copies its question does not
count; BASE deleted them with no question): the same kind of change to `preview_forget_all` and `bind_forget_all`; a
follow-up item. C6: the gate6 row is added to the test log with this commit; the stale `session_only` set in
`tests/test_readonly_confirm_gap.py:152` is left (that file is open to this batch only for the pins of I-8,
coordinator-answer-1 limit 2).

## D8. Review r1 C2: a forget names a hidden file by its role only (2026-11-27)

**Finding.** The "also ..." parts of a forget's preview and reply (`_taken`) said the session's raw file name, so a
hidden file the sanitizer refuses to keep (`clean_path`: a dot part or a secret-like name, e.g. `.env`) was said
aloud: "I will forget the file I opened last; also .env as the file in use." The item itself is named by its label
only (D1). **Decision.** `_as(path, role)`: the part says the name and role when `clean_path` keeps the path, and the
role alone otherwise ("also the file in use"), for the file in use, the folder in use, the file opened and what was
made. It changes the preview and the reply alike (both use `_taken`), so the preview still says exactly what the
reply will. **Alternative.** Drop the refused parts from the list (rejected: the person would not hear that the file
in use goes too). No new word is spoken ("also the file in use" is made of words the forgets already say).
**Tests (first, failing: `r1-before.txt`).**
`ForgetTests::test_a_hidden_file_is_named_by_its_role_only_in_the_preview_and_the_reply` (the reviewer's probe, plus
the reply and a made file); `test_a_forgotten_file_leaves_every_item_that_names_it_and_what_is_left_keeps_its_place`
still pins the names of kept files.

## D9. Review r1 S2: "forget the context" names and binds the damaged copies it deletes (2026-11-28)

Written before the code (the rule of 2026-11-16: this adds a case to a refusal the person meets).

**Finding (security, low).** `forget_all` deletes every set-aside damaged copy of the memory file and of the forgets
file (`prune_set_aside(..., keep=0)`), and the reply says so, but the question (`preview_forget_all`) neither named
nor counted them and the approval's fingerprint (`bind_forget_all`) did not cover them: a copy set aside while the
question waited was deleted on that "approve". BASE deleted them at tier 0 with no question. **Old behaviour.** The
question: "I will forget everything I keep about the work in hand: 1 remembered item, and this session's folder,
file, options and likes." whether copies are on disk or not; the binding covers the remembered items only.
**New behaviour.** When copies are on disk (`ContextStore.set_aside_left`), the question ends ", and the damaged
copies of the memory file I had set aside." (the reply's own words: no new word is spoken); with none, it is word for
word as before. The binding covers the copies too (their names and sizes, hashed with the items' fingerprint; with no
copies the fingerprint is exactly the items' one, so every existing pin holds): a copy that appears, goes or changes
while the question waits ends the approval with the same FORGET_CHANGED reply as a changed memory, and nothing is
forgotten. **Alternatives.** Count the copies in the question (rejected: the reply does not count them, and the
preview says exactly what the reply will); leave the copies out of `forget_all` (rejected: they hold remembered
items, and "everything I keep" must cover them). **Regression tests (first, failing).**
`DamageTests::test_forget_the_context_names_the_set_aside_copies_in_its_question`,
`DamageTests::test_a_copy_set_aside_after_the_question_is_not_deleted_on_that_approve`; the question without copies
stays pinned by `tests/test_confirm_forgets.py` CASES and `tests/test_fileagent.py:114`; tier, hands-free and
read-only rules are unchanged.
