# Decisions — review-fixes-security — 2026-11-26

Branch `fix/phase9-security` from `integrate/finish-2026-11-22` = 6a0f4532, worktree
`.claude/worktrees/m-review-fixes-security`. Brief: batch W2-0a of the completion run
(`state/verification/mission-2026-11-25/plan/WAVES.md`): the findings of the independent security review of the finish
run (`state/verification/finish-2026-11-21/phase9/security.md`, SEC-1 to SEC-5), R7, R12 and R13 of the architecture
and reliability review (`.../phase9/architecture-reliability.md`), and what the effect guard still needs before
`effect_guard enforce` can be offered. The effect guard ships off; nothing here changes its default or loosens what
enforce refuses. Each finding was checked against the code at the base first, and has a test that failed before its
fix (the test log).

Where a change is one the person meets (a different answer, a new refusal), the old behaviour, the new behaviour and
the regression tests were written here before the code (the project's rule of 2026-11-16), and the change has a
commit of its own.

## D1. SEC-1: a listing is never called official because of its name

- **Confirmed at the base** (`sec1-base-spike.txt` in the notes folder): `amo.verdict("bitwarden", [Bitwarden Password
  Manager by Bitwarden Inc. (1,000,000 users), Bitwarden by bw-team (40 users)])` said "The official one is Bitwarden
  by bw-team: the only listing named exactly Bitwarden, with 40 users. Not it: Bitwarden Password Manager by Bitwarden
  Inc. (its name only starts the same). I opened nothing." The uBlock case likewise.
- **Old behaviour:** "which add-on is the official one for <name>" called the one listing whose name or store address
  equals the words "the official one", and said of every other listing "Not it", with a reason taken from its name.
- **New behaviour:** the answer says what the store says and nothing more.
  - One listing named exactly so: "The only listing named exactly Bitwarden is Bitwarden by bw-team, with 40 users.
    The other listings: Bitwarden Password Manager by Bitwarden Inc., with 1,000,000 users. The store alone does not
    tell which one is official. I opened nothing."
  - The other listings are said with their publishers and users, those the store marks first, then the most used
    first (three at most, the rest counted), so the listing most people use is never left out behind a look-alike.
  - The store's own mark is the only thing said for the store: a listing its search result marks as promoted in the
    category `recommended` is said as "…, which the store recommends", one in the category `line` as "…, which the
    store lists as by Firefox". When a listing that is said carries a mark, the sentence "The store alone does not
    tell which one is official." is left out: the store did say something, and it is said in the store's terms. The
    word "official" is never Voice OS's own claim.
  - A listing matched only by its store address (its name is different) is said so: "The only listing whose store
    address is exactly <words> is …", never "named exactly".
  - Several named exactly so, and none named exactly so, are said as before, each listing now with its users and the
    store's mark, and the same closing sentence when no mark was said.
  - The sentence for a listing with no publisher ("…names no publisher, so I cannot say it is the official one.") is
    gone with the claim it qualified: such a listing is said as "<name> by a publisher it does not name", as elsewhere.
  - Not changed: the tie's offer before an install (`installcap`) says each listing with its publisher and users as
    before, without the store's mark (a finding for the coordinator, not this item); the dry run's sentence "I would
    look up <name> in the add-on store and say which listing is the official one." names the question asked.
- **Alternatives:** rank by users and call the most used one official (a guess, and a number an impostor can inflate
  less easily than a name but still not the store's word); keep "official" when the store recommends the listing (the
  store's word is "recommended", not "official": said as the store says it); say "has far more users" for a listing
  far ahead (the two numbers are said next to each other, which says it without a threshold of ours).
- **Unverified, and why it is safe:** the shape of the store's `promoted` value was not read from the live store (no
  network in this batch). The add-ons server's API documents an object with `category` and `apps`; a list of such
  objects is read too. Anything else, another category, or a mark that names apps without `firefox`, reads as no mark,
  which only brings back the sentence that the store does not tell. MANUAL-PENDING step 1 of the test log checks it.
- **Pins changed on purpose:** `tests/test_addon_store.py::OfficialTests::
  test_which_is_the_official_one_names_the_exact_listing_and_its_publisher_and_opens_nothing` pinned the defect ("The
  official one is …", "(its name only starts the same)"); it now pins the new sentence in full. Nothing else it
  checked is loosened (one lookup with the name, nothing opened, nothing pending, nothing kept for an install).
- **Regression tests:** `OfficialTests::test_a_name_match_alone_is_never_called_official_and_the_most_used_listing_is_not_ruled_out`
  (the reviewer's Bitwarden and uBlock cases, as a pure call and through the actor),
  `::test_the_store_s_own_mark_is_said_in_the_store_s_terms`, `::test_the_other_listings_are_said_most_used_first_and_the_rest_counted`,
  `::test_a_listing_matched_by_its_store_address_is_not_said_to_be_named_so`.

## D2. SEC-2: after a tie, only an explicit answer picks a listing, and a decline drops the offer

Written before the code: the person meets a different answer.

- **Confirmed at the base** (the reviewer's spike, repeated as the failing test): with listings "uBlock Origin by
  Raymond Hill" and "uBlock Origin by Never Mind" offered, "never mind" was answered "Say approve submit to install
  uBlock Origin by Never Mind." and that install waited (`runtime.pending`); "no thanks" likewise for a publisher
  named "No Thanks".
- **Old behaviour:** after the offer, any next words that equal a listing's publisher picked that listing, with or
  without "by". The offer ended "Say the first one or the second one, or the publisher's name." No word declined:
  "no" or "never mind" dropped the offer only because they matched nothing, and then meant whatever they mean
  elsewhere.
- **New behaviour:**
  - A listing is picked only by its place ("the second one", as before), by "by <publisher>" or "from <publisher>"
    (with "the one", "the extension" or "the add on" before it, as before), by its name when that names one listing,
    or by "<name> by <publisher>". The publisher's name alone picks nothing: like any other words it drops the offer
    and means what it means anywhere else.
  - The offer ends "Say the first one or the second one, or say by and the publisher's name."
  - "no", "nope", "no thanks", "no thank you", "never mind", "nevermind", "neither", "neither one", "neither of
    them", "none", "none of them", "nothing", "not now", "forget it" and "cancel" decline: the offer is dropped and the
    answer is "I installed nothing." They are read before anything else, so a listing or a publisher named with one
    of them cannot be picked by saying it. (In the window "cancel" is Stop's word and never reaches the planner, and
    "no" answers a "Did you mean …?" first when one waits; R12 is about Stop.)
    A decline typed with punctuation ("No, thanks!") is read the same.
  - Unchanged: the pick is planned as any install is (the same checks, `install_extension`, tier 3, "approve
    submit"); a place not offered and the words the tie came from ask again and keep the offer; other words drop it;
    it is not answered after `CHOICE_SECONDS`.
- **Why the publisher's name alone no longer picks:** publisher names are free text chosen on the store. A listing
  under the same add-on name could carry a publisher named with any phrase people say next ("Never Mind", "Open
  Firefox"), and take those words. With "by" the person says they are choosing.
- **Alternatives:** keep the bare publisher and refuse only decline phrases (any phrase not on the list is still
  taken); ask again when the words equal a publisher (the offer would then hold on to words the person meant for
  something else, and say an attacker's publisher back).
- **Pins changed on purpose:** `tests/test_addon_store.py::TieTests::
  test_words_that_do_not_choose_ask_again_or_drop_the_choice` pinned the offer's last sentence ("…, or the publisher's
  name."), which promised what is no longer true; it pins the new sentence. Nothing it checks is loosened.
- **Regression tests:** `TieTests::test_a_decline_drops_the_choice_and_asks_for_no_install` (through the actor:
  publishers "Never Mind", "No Thanks", "Neither", "None Of Them", "Forget It"; nothing pending, "approve submit" not
  said, nothing installed, the offer gone), `::test_every_decline_word_drops_the_choice_even_where_a_listing_carries_it`
  (the planner alone, every decline word, a listing named "Not Now" by "Cancel"),
  `::test_a_publisher_s_name_alone_picks_nothing_and_by_or_from_does`.

## D3. R12: a choice offered does not outlive Stop

- **Confirmed at the base** (the failing test, `r12-fail.txt` in the notes folder): a tie offered, "stop", then "the
  second one" within `CHOICE_SECONDS` was planned as the install of the second listing, and its tier-3 question
  waited.
- **Old behaviour:** Stop dropped every waiting question and grant, but the tie's offer is kept by the browser planner
  (`stash["choice"]`), which Stop never reaches; "the second one" after Stop still picked a listing.
- **New behaviour:** after Stop the offer is not answered: "the second one" then means what it means anywhere else.
  Nothing else changes (no new question, no tier moves; a new offer made after the Stop is answered as before).
- **Decision:** the offer keeps the number of Stops this process had seen when it was made (`authgate.stops()`), and is
  not answered once that number has moved. `Gateway.stop_now`, Stop's first part, which `ptt.Actor.halt` already
  calls, counts it, in memory (no file, no lock of the effect log).
- **Why there:** `ptt.py` is at its size budget and is not this batch's file, and the planner is given only the
  person's words. A decision, a grant and a continuation are each bound to their gateway's Stop count already (RFC-01
  §4.5: nothing that began before Stop goes on after it); the offer is bound the same way. The count is the
  process's, not one gateway's, because the planner holds no gateway; a process has one gateway (I-A4).
- **Alternatives:** drop the offer from `agentpipes.stop_all`, which Stop also calls with the runtime (the coding
  agents' module would then know about add-on offers); make the offer a question in the broker (a larger change to
  how a tie is asked); a `drop()` on the planner called from `halt` (needs `ptt.py`).
- **Regression test:** `tests/test_addon_store.py::TieTests::test_a_choice_offered_does_not_outlive_stop` (through the
  actor, and with the planner alone and another gateway's Stop).

## D4. SEC-5: a listing's name and publisher are cleaned like its summary

- **Confirmed at the base** (the failing test, `sec5-fail.txt` in the notes folder): `amo._addon` cleaned only the
  summary. A name or an author name with a newline, a right-to-left override (U+202E) or 200 characters went as
  written into the tie's offer, the official answer, the tier-3 question ("install X by Y"), the step's arguments and
  the audit record.
- **Decision:** the listing's name and each author's name are read on one line, printable characters only (what is not
  printable becomes a space, as in the summary, through one shared helper `amo._printable`), and cut to
  `amo.NAME_MOST` (60) characters with "…"; the joined publisher ("A, B, and C") is cut to `amo.PUBLISHER_MOST`
  (120). Quotes are left as they are (only the summary is said inside quotes). A listing whose name is nothing once
  cleaned is not a listing. Done where the store's reply is read (`amo._addon`, `amo._publisher`), so every later use
  has the cleaned words: what is said, what is shown, the step's arguments, what the installer types into the store's
  search box.
- **Consequences, each on the safe side:** a name that hid a character inside "uBlock Origin" reads as the plain
  words, so it now ties with the real listing and the person is asked which one, with both publishers and their users,
  where the hidden character used to keep it from matching at all. A name longer than 60 characters (the store's own
  limit is 50) is installed by hand: the installer's checks of the page title and of the prompt's heading look for the
  whole name, so a cut name stops at a stage and is handed over (SPEC-7.7); nothing is pressed for it. No tier or
  question changes.
- **Alternatives:** clean only what is said and keep the raw name for matching (the raw name would still reach the
  arguments, the audit record and the search box); drop a listing with a hidden character (a name with an emoji
  sequence holds one too).
- **Regression tests:** `tests/test_addon_store.py::ListingTextTests::test_a_listing_s_name_and_publisher_are_one_printable_bounded_line`
  (a newline, U+202E, a zero-width space and 200 characters in each; several authors; an ordinary listing unchanged),
  `::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words`.

## D5. SEC-3: the guard switch does not fail open silently

Written before the code: the person meets a different answer from `voice-os check`, and a mistyped guard line now
closes sharing like any other line the strict reader cannot read.

- **Confirmed at the base** (the reviewer's spike, repeated as the failing tests): `effect_guard enforcee`,
  `effect_guard on` and `effect_guard yes` read "off" with `settings_problem` empty, so `voice-os check` printed
  "Sharing (config/agent.txt): as written"; and a valid `effect_guard enforce` read "off" when any unrelated line of
  the file could not be read. No surface said the guard's mode.
- **Old behaviour:** `report.read_guard` returned "off" when the value was not off, observe or enforce (silently), and
  "off" whenever `settings_problem` named any line. `voice-os check` had no guard line.
- **New behaviour:**
  - An `effect_guard` line whose value is not exactly one of off, observe, enforce (`on`, `enforcee`, `yes`, none, two
    words) is a line the strict reader cannot read: `settings_problem` names it ("config/agent.txt line N
    ('effect_guard enforcee') is not a setting I can read, so nothing leaves this computer."), the file reads CLOSED
    as for any such line (the fail-closed rule of fix round 3), and the guard reads "off" (it is turned on only by a
    value it can read). The window's start log already says `settings_problem` (`panel.py:284-285`).
  - A line elsewhere that the strict reader refuses still closes sharing, and no longer lowers a valid
    `effect_guard observe|enforce` line: the guard reads that line's mode.
  - `voice-os check` prints "Effect guard (config/agent.txt): off|observe|enforce" after the Sharing line.
  - Unchanged: the shipped default and `authgate.LIMIT` stay "off"; a missing or unreadable file reads "off"; a valid
    line is read as before.
- **Not done here (outside this batch's files):** the window's start log line "Effect guard: <mode>" belongs in
  `panel.py` (batch W2-D's file): one `_life(f"Effect guard (config/agent.txt): {guard_setting()}")` after
  `authgate.limit(guard_setting())` in `Panel.__init__`. Recorded for the coordinator.
- **Alternatives:** read `on` as observe (a guess at what the person meant, and no word said about it); keep a bad
  guard value out of the strict reader and only print it in `check` (sharing would stay open on a file that holds a
  line nobody can read, unlike every other setting).
- **Pins changed on purpose:** `tests/test_effect_guard.py::GuardSettingTests::test_the_setting_reads_off_unless_it_says_observe_or_enforce`
  pinned "autonomy plan / this is no setting / effect_guard enforce" as "off"; it now pins "enforce". The other cases
  it pins are unchanged. `tests/test_cli_check.py::CheckTests::test_every_line_is_printed_and_exit_is_0_when_all_is_present`
  gains the guard line.
- **Regression tests:** `GuardSettingTests::test_a_guard_value_it_cannot_read_is_a_settings_problem_that_names_the_line`,
  the changed pin above, `tests/test_cli_check.py::CheckTests::test_the_guard_s_mode_is_printed`.

## D6. SEC-4: the rollback comment in authgate names the switch that really turns the guard off

- **Confirmed at the base:** `authgate.py:699` said "in the code, MODE = "off"". `require` reads
  `MODES.get(kind, MODE)`, and `MODES` names all eleven kinds "enforce", so `MODE` is never consulted: that rollback
  would change nothing.
- **Change (comment only):** the code rollback is every `MODES` entry "off". The comment also says why neither `MODE`
  nor `LIMIT`'s default is one: `MODE` covers only a kind `MODES` does not name, and `LIMIT` is set by `limit` from the
  person's `effect_guard` line at start (`engine.py:84`, `panel.py:330`, `__main__.py:293`), so its default "off" holds
  only until then.
- **Alternatives:** the reviewer's "LIMIT = "off"" (the brief's wording): rejected because `limit()` overwrites it at
  every composition root, so with `effect_guard enforce` in the file it would still enforce.
- **Test:** none (a comment); the existing pins of `MODE`, `MODES` and `LIMIT` in `tests/test_effect_guard.py` and
  `tests/test_effect_enforce.py` hold the code it describes.

## D7. R7: a pipeline step's job starts outside the lock Stop takes

- **Confirmed at the base** (`agentpipes.py` `Pipelines._start`): the step's job was launched inside
  `with self._lock:`; for a later step that launch runs `Gateway.continuing` → `executing`, which writes `attempted`
  (fsync'd) and the end event, each waiting up to the effect log's lock wait (0.2 s) when another writer holds it.
  Stop's `agentpipes.stop_all` → `Pipelines._mark` takes the same lock on the window's thread, so Stop waited with it.
- **Change:** `_start` checks and decides under the lock as before, then launches after releasing it, and takes the
  lock again to keep the job for the pipeline. A later step's continuation is given `stopped=` "the pipeline is
  marked" (`Pipelines._marked`), so a Stop that marks the pipeline while `attempted` is written refuses the job before
  it starts (recorded `cancelled`, `not_started`; the step is skipped as before). A Stop that marks it after the job
  started is seen when the job is kept: the job is ended (`Board._cancel`, no wait) and the step is recorded
  `cancelled` with its job id (as a running step is when Stop marks it). One pipeline runs at a time
  (`run_pipeline`), so no other step can start in between; the busy check is unchanged.
- **Alternatives:** an `RLock` (Stop would still wait); launching on a separate thread (a new thread per step, which
  the brief rules out); passing the request's cancel token to `Board.start` (Stop's mark is not that token).
- **Unchanged for the person:** what is said for Stop, cancel, a failed or refused step; step 1 under the start's own
  grant (also launched outside the lock now, with the same checks).
- **Pin changed on purpose:** `tests/test_effect_guard.py::InternalEntryTests::test_the_callers_of_each_internal_entry_are_the_pinned_ones`
  names `agentpipes.Pipelines._start` as a caller of the unguarded `Board._cancel` (Voice OS ending a job it started and
  cannot keep, as `begin` and `_run` already do).
- **Tests:** `tests/test_agentpipes.py::StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts`
  (the `attempted` write held as another writer's lock holds it; `stop_all` returns in under 0.1 s; step 2 never
  starts), `::test_a_stop_that_lands_as_a_later_step_s_job_starts_ends_that_job_and_says_the_step_was_cancelled`.

## D8. Guard readiness (a): a grant past its expiry or its step's time limit is not live

- **Confirmed at the base** (`authgate.py`, `Gateway.executing`): the `live()` it gives the effect guard reads only
  "the block has not ended, no Stop since it began, its scope not revoked". A grant whose own expiry
  (`_Live.expires_at`: the request's lifetime + `GRACE`) has passed, or whose step's time limit has cancelled the
  step's token (`runtime.py:918`, `stopped=` answers "timed_out"), still read live, so an overdue worker's next effect
  read `granted` (GATE3_REVIEW finding 6; FINAL_SECURITY_REVIEW S8).
- **Old behaviour:** in observe or enforce mode, an effect made inside the block after the grant's expiry or after the
  caller's token was cancelled (Stop through the token, or the step's time limit) was granted.
- **New behaviour:** `live()` is also false once `self.clock()` is past the grant record's `expires_at`, or once the
  caller's `stopped` answers anything but "" (`_asked_to_stop`, the same reading `executing` already makes before the
  body). The held grant's `stopped()` (Stop since the block began) also reads true when the caller's `stopped` answers
  "stopped", so an effect after a Stop through the token is refused as Stop (`Stopped`), and after the step's time
  limit as `Unauthorised` (not live). Effects within the grant's time and before its token is cancelled are unchanged.
- **Where the person meets it:** only with `effect_guard enforce` in config/agent.txt (shipped "off"; LIMIT unchanged):
  an action still acting after its own time limit or its grant's expiry is stopped at its next effect, recorded
  `unauthorised_effect` with decision `not_live` (observe mode records it and lets it go on). With the guard off, the
  same `live()` is read by `authgate.current()`, `Gateway.continues` and `Gateway.open_lease`, which already read Stop
  and revocation: they now also read an overdue grant as none. Their callers ask inside a block that has just begun
  (`ExtensionInstaller.install_addon` at its start, a pipeline's continuation as its first step starts, a lease inside
  its question's grant), so nothing the person does today changes; `actorschedules` reads `current()` for the
  decision id of its audit row after the write, which after a Stop already read none.
- **Alternatives:** a timer that revokes the grant at expiry (a new thread per grant, which the brief rules out);
  checking expiry in `require` itself (the guard would need the gateway's clock; `live` already holds it).
- **Regression tests:** `tests/test_effect_guard.py::LiveTests::test_a_grant_past_its_expiry_is_not_live`,
  `::test_a_grant_past_its_step_s_own_time_limit_is_not_live_and_a_stop_of_its_token_is_stop`; the existing
  `tests/test_effect_enforce.py` (every kind, Stop inside the block) and `ContinuationTests` hold the rest.

## D9. Guard readiness (b): install_extension declares every kind its installer uses

- **Confirmed at the base:** `INSTALL_EXTENSION.effects` was `file_write, network, pointer, spawn`. The real
  `ExtensionInstaller.install_addon` also presses keys and types (`_search`, `_go`: `Desktop.key`, `Desktop.type_text`)
  and, before each press of Add to Firefox, reads the address bar through the clipboard (`_require_amo_address` →
  `pagecontrol.read_address` → `bar_text`: `set_clipboard_text`, `restore_clipboard`). Run under its own approved
  grant with `effect_guard enforce`, it was refused at its first key (`guard-b-fail.txt`:
  "desktop.Desktop.key: keys without a live grant").
- **Old behaviour:** with the guard off or observing, no difference; with it enforcing, an approved add-on install
  stopped part way, after Firefox had opened.
- **New behaviour:** `INSTALL_EXTENSION.effects` is `clipboard, file_write, keys, network, pointer, spawn, type`. Its
  tier (3, "approve submit"), its question, its arguments and its checks are unchanged; the grant of an approved
  install permits the kinds that install already used. Nothing is removed (`file_write` and `network` stay declared,
  as the capability's own description of what it does to the world).
- **Alternatives:** keep the declaration and exempt the installer's keys (an exemption that would spread, which
  `InternalEntryTests` exists to prevent); read the address only through the bridge add-on (not present in the
  throwaway profile).
- **Regression test:** `tests/test_effect_enforce.py::InstallerEffectsTests::test_the_real_installer_uses_only_kinds_install_extension_declares`
  (the real `install_addon` from its start to "uBlock Origin is installed.", against fake primitives that call
  `require` as `authgate.PRIMITIVES` names them, under enforce, in the spoken tier-3 grant of `install_extension`).

## D10. R13: media's read and change share one program call

- **Confirmed at the base:** `media.read_tool` repeated `run_tool`'s body (`subprocess.run(argv, capture_output=True,
  text=True, timeout=3, check=False)`, `OSError`/`SubprocessError` and a non-zero exit read as None).
- **Decision:** one private `media._output(argv)` holds that call; `run_tool` asks the guard (`require("spawn",
  "media.run_tool")`) and then calls it; `read_tool` calls it for a read (`is_read`) and hands anything else to
  `run_tool`, as before. No behaviour changes: the guard's `require` stays on `run_tool` only, and `_output` is not
  an entry the guard lists (it is private and called only by those two).
- **Alternatives:** `read_tool` calling `run_tool` under an exemption (an exemption the guard's tests exist to
  prevent); leaving the copy (the review's nit stays open).
- **Regression test:** `tests/test_effect_enforce.py::MediaReadTests::test_a_read_and_a_change_make_their_program_call_through_one_helper`
  (both answer alike for an answer, a failure, a missing program and a hang, with the same options; both go through
  `_output`; `run_tool` without a grant is refused before it). The existing `MediaReadTests` hold the read/change split.

## Round 1 of the independent review (2026-11-27): the answers

The reviews of 696a6d3b (`state/verification/mission-2026-11-25/review-fixes-security/review-r1-*.json`) asked for
changes. Each entry below was written before its code; each finding was reproduced by a test first (the test log).

## D11. C1: an expiry bounds a block only when its request named how long the action takes

- **Found by the review (C1), confirmed:** D8 made `live()` false past the grant record's `expires_at`. Only a runtime
  step names a lifetime (`runtime.py`: its tries times its timeout); every other request names none, so its grant
  expires `GRACE` (30 s) after it is made, though its block can rightly run longer. A consented cloud send
  (`consent.gated`) whose first model times out after `llm.CLOUD_TIMEOUT` (40 s) asks the next model inside the same
  block, and that model's `require("cloud_send")` was then refused (enforce) or recorded `not_live` (observe). At the
  base it was answered.
- **Old behaviour (since D8, this branch only):** in observe/enforce, any block outliving its grant's expiry had its
  next effect read as not live, whether or not its request said how long it would take.
- **New behaviour:** the expiry is read inside a block only for a grant whose request named a lifetime
  (`AuthorisationRequest.lifetime > 0`: a runtime step, whose `expires_at` covers its tries and time limit) and for a
  continuation (`Gateway.continues` names its own seconds). A grant whose request named none (a consent send, a
  question's action, a phrase, a form, writing) is bounded inside its block as at the base: by Stop, a revocation, its
  block's end and the caller's `stopped` token; its expiry still refuses it before its block begins (`_spend`). Its
  owner gives it a lifetime to bound its block too (consent.py is not this batch's file: that is left to its owner).
- **Strictness:** against the base nothing is lowered (the base read no expiry inside a block); against D8, the expiry
  no longer reaches grants that never said how long they live.
- **Alternatives:** give consent's request a lifetime equal to its chain's bound (`consent.py`, outside the batch's
  files; and the other lifetime-0 owners would still meet it); a longer `GRACE` (lengthens the window in which an
  unused grant can be spent).
- **Regression tests:** `tests/test_effect_enforce.py::ExpiryTests::test_a_consented_send_still_asks_the_next_model_after_a_long_timeout`
  (the review's probe: two cloud models, the first timing out after 40 s on the gateway's clock; the second is asked
  and answers), `tests/test_effect_guard.py::LiveTests::test_a_grant_past_its_expiry_is_not_live` (now with a request
  that names a lifetime: live until lifetime + GRACE, not after), `::test_a_grant_whose_request_named_no_lifetime_is_bounded_by_its_block_not_its_expiry`.

## D12. S2: "cancel the pipeline" that lands as a step's job starts waits for that start, then ends the job

- **Found by the review (S2), confirmed:** since D7 a later step's job is launched outside `Pipelines._lock`. A
  "cancel the pipeline" whose mark came while that launch ran found no job kept for the pipeline, said "Cancelled the
  pipeline … before step 2 of 2, Claude Code, started." and recorded "cancelled between steps; process groups gone:
  True" (verified), while step 2's agent had been started with its request; `_start` then ended it with no wait and
  nothing measured. At the base the cancel waited on the lock and found the job.
- **Old behaviour (since D7, this branch only):** said and audited "before step 2 … started" for a step whose agent
  had started.
- **New behaviour:** `_start` notes, under the lock, that a step's job is being started (one event per pipeline). A
  cancel whose mark finds no running job but a start under way claims that start (under the same lock) and waits for
  it, at most `START_WAIT` seconds. The start then hands the job it made to the cancel instead of ending it itself; the
  cancel ends it through the guarded `Board.cancel` (its `signal` grant) and waits for its group, so the reply says
  "Cancelled the pipeline on … at step 2 of 2, Claude Code; its processes ended within N seconds." and the note and
  audit row name the job, as for a running step. When the start made no job (the continuation was refused by the
  mark), "before step 2 … started" is said, which is then true. Stop is unchanged: it never waits (R7); the start ends
  a job Stop marked against, as before.
- **Alternatives:** launching under the lock again (undoes R7: Stop waits on the effect log); the cancel polling the
  board (no bound on what it finds); always saying "may have started" (true but says less than is known).
- **Regression test:** `tests/test_agentpipes.py::StopTests::test_cancel_the_pipeline_as_a_later_step_s_job_starts_ends_that_job_and_says_so`
  (the review's probe, with the cancel made while step 2's agent runs and has its request).

## D13. S3 and C2: the R7 test pins that the later step never starts

- **Found by both reviews (S3, C2), confirmed:** `StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts`
  passed with `Pipelines._marked` answering False (the refusal undone): its snapshot came from Stop's own save, before
  the pipeline's thread ended. The test now waits for the pipeline's thread to end, then reads the board (no job of
  step 2's agent was ever made) and the last save (`done`, `skipped`). No product code changes.

## D14. S1: a listing's own name or publisher never says the answer's own words

- **Found by the review (S1), confirmed:** the store's mark ("…, which the store recommends") is the one thing said
  for the store, but a look-alike's publisher (the listing's own free text, cleaned by SEC-5 only to one bounded
  printable line) could carry the same words: "bw-team, with 1,000,000 users, which the store recommends" was said
  word for word like the real listing, and "Raymond Hill, with 9,876,543 users" made a tie's offer read like two
  genuine listings.
- **Old behaviour:** a listing's name and publisher were said as the store gave them (after SEC-5's cleaning).
- **New behaviour:** when a listing's name or publisher holds a word the answers themselves put around a listing
  ("with", "which", "user(s)", "store", "recommend(s/ed)", "official", "listing(s)", the places "first" … "fifth") or
  a ";" or ":" (the answers' own separators), it is not read out: the publisher is said as "a publisher whose name I
  will not read out", the name as "a listing whose name I will not read out". This is in what is said
  (`amo.spoken`, used by "which is the official one" and by a tie's offer) only; the listing's fields, the tier-3
  question, the step's arguments and the installer's search are unchanged. A withheld listing can still be picked by
  its place ("the second one"). It never counts as the store's mark (only `promoted` does, as before).
- **Pin changed on purpose:** `tests/test_addon_store.py::ListingTextTests::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words`
  asserted that the tie's offer said the hostile publisher "Raymond Hill, with 9,876,543 users x…" as if real; it now
  asserts the offer withholds it (every other assertion of the test is kept).
- **Alternatives:** turning separators into spaces in the stored fields (changes what the installer types and what the
  step's arguments compare, review C6); quoting the publisher (a spoken quote is not heard).
- **Regression tests:** `tests/test_addon_store.py::ListingTextTests::test_a_publisher_or_name_holding_the_answer_s_own_words_is_not_read_out`
  (the review's probe: the forged authors give no "which the store" and no "users" clause for the look-alike, in the
  answer and in the tie's offer).

## D15. C3: a tie for the exact name still says the other listings

- **Found by the review (C3), pre-existing at the base:** when two or more listings tie for the exact name, the answer
  said only the tied ones, so two look-alikes named "Bitwarden" hid "Bitwarden Password Manager" with its million
  users. The answer now adds "The other listings: …; N more." as the single-match answer does (marked first, then the
  most used), and the closing sentence reads their marks too. Test:
  `tests/test_addon_store.py::OfficialTests::test_a_tie_for_the_exact_name_still_says_the_other_listings`.

## D16. S5: what D8 changes with the guard off (a correction of D8)

- D8 said the person meets the expiry and token reading only with the guard on. `authgate.current()` is read whatever
  the mode: `ExtensionInstaller.install_addon` (at its start) and `actorschedules` (the decision id of its audit row).
  With the guard off, a held grant whose step token answered (Stop or the time limit) or, for a grant that named a
  lifetime (D11), whose expiry passed, now reads as no grant there: `install_addon` refuses with "an add-on is installed
  only by its approved install_extension step", and the schedule's audit row carries no decision id. Both fail closed.
  An install reaches `current()` at its start, inside its block's first moments, so an approved install is not met
  by it in practice.

## D17. The rest of round 1

- **C4:** `InstallerEffectsTests` now patches `extension.os.killpg` and `extension.os.getpgid`, so its fake Firefox's
  pid (4242) can never be signalled on the real machine should the test fail; it asserts no group was signalled.
- **S4:** `media._output` (the unguarded program call) is pinned to its two callers, `media.run_tool` (after its
  `require`) and `media.read_tool` (after `is_read`), in `tests/test_effect_guard.py`, as the internal entries are.
  The test's `_references` now skips a name only assigned to (`nav.desktopconf.reset` keeps a local `_output`, no
  reference to the helper); its one other user, the `open_own` pin, has no such assignment.
- **C8 (not a defect):** R13 asks for one shared private helper, so its name is the item's evidence; S4 asks for a
  stronger pin of the same name. The behaviour checks stay beside it.
- **C5, C6 (not changed here):** C5 (quitting does not wait for a step's job being started) is unconfirmed and costs a
  wait on quitting; C6's first half (the installer types the cleaned name) is a question about the live store's names
  (MANUAL), and its second half is closed by D14.

## Round 2 of the independent review (2026-11-28): the answers

The re-check of a7cadd41 (`state/verification/mission-2026-11-25/review-fixes-security/review-r2-recheck.json`) asked
for changes. Each entry below was written before its code; each finding was reproduced by a test first (the test log).

## D18. R1: the tier-3 install question names the listing as the answers do

- **Found by the re-check (R1), confirmed; its line is the base's:** `installcap.install_task` made the goal, and so
  "Say approve submit to install …", from the raw name and publisher. D14 withheld a forged publisher in the official
  answer and a tie's offer only, so at the moment of consent a look-alike was said as "install Bitwarden by bw-team,
  with 1,000,000 users, which the store recommends", and a tie's pick the offer had withheld was read out in the
  question ("by Raymond Hill, with 9,876,543 users").
- **Old behaviour:** the question (and the task's goal, the approval's summary and the audit's goal) said the listing's
  name and publisher as the store gave them (SEC-5's cleaning only). What the store says before it (`amo.details`)
  began with the raw name.
- **New behaviour:** the goal is `"install " + amo.spoken(addon)`: a name or publisher D14 (and D19) withholds is said
  "a listing whose name I will not read out" / "a publisher whose name I will not read out" in the question too; an
  ordinary one is said exactly as before ("install uBlock Origin by Raymond Hill"). `amo.details` says "This listing:"
  for a withheld name. The step's arguments keep the raw name and publisher, so the install's binding checks
  (`_install`, `preview_install`) and the approval digest are unchanged. No tier, question or refusal is added: the
  same tier-3 question is asked, with fewer of the listing's own words in it.
- **Pin moved on purpose:** `tests/test_addon_store.py::ListingTextTests::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words`
  asserted that the question ended with the cut hostile publisher ("…."). It now asserts the question withholds it, and
  SEC-5's "cut, and said to be cut" is pinned with a long publisher that holds none of the answers' words (its goal
  starts "install uBlock Origin by Raymond Hill x" and ends with "…"); the length bound is kept.
- **Alternatives:** a separate withholding for the question (two rules to keep alike); refusing to install a listing
  whose publisher is withheld (a new refusal; the person can still hear the store's own mark and choose).
- **Regression test:** `tests/test_addon_store.py::ListingTextTests::test_the_install_question_withholds_a_publisher_the_answers_withhold`
  (the re-check's two probes: no "which the store", no "users", no "bw-team" in the look-alike's question; the tie's
  pick withheld in the question as in the offer; the arguments keep the raw publisher).

## D19. R2 and R4: look-alike letters, the other mark's words and a clause of its own are not read out

- **Found by the re-check (R2), confirmed:** `amo._plain` (D14) looked only at the a-z words of a name or publisher.
  Cyrillic or Armenian look-alike letters ("wіth 1,000,000 սsers, whіch the stоre rеcommends") passed it, and the
  window's transcript shows that sentence exactly as the store's mark. Words of the store's other mark ("listed as by
  Firefox"), a count without "users" ("1,000,000 people use it") and a sentence after a period ("bw-team. Mozilla
  vouches for this one") were said as written. **R4:** no test pinned the ";" / ":" rule.
- **Old behaviour:** such a name or publisher was read out.
- **New behaviour:** a name or publisher is read out only when (1) every letter is a to z once accents are dropped
  (NFKD, combining marks removed: "Jérôme Müller" is read; a Cyrillic, Greek, Armenian or other letter, or a Latin one
  that does not fold to a-z such as "ı" or "ł", withholds it), (2) it holds none of D14's words nor "lists", "listed",
  "firefox", "mozilla", "people", nor ";" / ":", and (3) no author's name adds a clause or a sentence of its own: a
  word after a comma, or after ".", "!" or "?" and a space, withholds it unless that word is a company suffix (Inc,
  Ltd, LLC, GmbH, Co, Corp, Limited, PLC, SA, AG, BV). The clause rule reads each author's name, not the publisher
  made of several ("Alice Smith, Bob Jones, and Carol White" is the answers' own join and is read as before);
  `Addon.authors` keeps those names (not compared, so two listings compare as before).
- **Stricter than the re-check asked (on purpose):** it proposed withholding letters that do not fold to ASCII only
  inside an otherwise Latin word or a text that mixes scripts. A name written wholly in look-alike letters of one
  other script ("ԝһісһ") passes that rule and the word check alike, and how the voice reads such letters is unverified,
  so any letter outside a-z withholds. The cost: a publisher or name written in another script (or with "ł", "ø", "ß")
  is said "a publisher whose name I will not read out"; it is still listed with its users and the store's mark, and
  still picked by its place.
- **Alternatives:** a confusables table (a new dependency or a large hand-made table); transliterating (says words the
  store did not); the re-check's narrower script-mixing rule (see above).
- **Regression test:** `tests/test_addon_store.py::ListingTextTests::test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out`
  (the re-check's probes; "bw-team; Bitwarden Inc." and "bw-team: Bitwarden Inc.", whose only tell is the separator,
  for R4; accented names, "Bitwarden, Inc.", "Example Co., Ltd." and several authors still read).

## D20. R3 and R5: a cancel that cannot settle a starting step's job says so and never leaves it running

- **R3 (found by the re-check, non-blocking, confirmed):** when the start a cancel claimed (D12) was still under way
  after `START_WAIT`, the cancel said "… before step 2 of 2, Claude Code, started." and noted "cancelled between
  steps; process groups gone: True" (verified), while that start then made and ended its job itself. **New:** when the
  wait runs out with the start still under way, the reply is "Cancelled the pipeline on … ; step N of M, <agent>, may
  have started and is being ended." and the note "step N was still starting after <START_WAIT> s; it ends its own job;
  not verified", which `verify_cancel` does not accept (the audit row says unverified). The bound is `START_WAIT`
  (5 s); within it D12's reply is unchanged.
- **R5 (found by the re-check, non-blocking, confirmed):** a cancel whose own save failed after `_mark` claimed a start
  left that claim in `_handed`; the start then handed its job over to nobody and the job ran on, watched by no
  pipeline, until Stop or `JOB_SECONDS`. **New:** on any exception from `_mark`, `Pipelines.cancel` withdraws its claim
  under the lock (a job already handed over is ended as the start ends one for Stop) and re-raises, so the start ends
  its own job. The reply is still "That did not finish." (the cancel did not finish).
- **Alternatives:** waiting longer (no bound is long enough for a held effect-log write); `_mark` saving only after
  the claim is settled (moves Stop's save order too).
- **Regression tests:** `tests/test_agentpipes.py::StopTests::test_a_cancel_whose_wait_for_a_starting_step_runs_out_says_it_may_have_started_and_is_not_verified`,
  `::test_a_cancel_whose_own_save_fails_leaves_no_starting_step_s_job_running` (the re-check's probes).
- **R6 (info):** no change asked; this round's commits keep one finding group each.

## Round 3 of the independent review (2026-11-28): the answers

The re-check of 65ae251f (`state/verification/mission-2026-11-25/review-fixes-security/review-r3-recheck.json`) asked
for changes; the coordinator's answer (`coordinator-answer-round3.md` in the same folder) decides how N1 and N2 are
fixed. Each entry below was written before its code; each finding was reproduced by a test first (the test log).

## D21. N1: the store's own "By Firefox" listings are named, and a withheld name is said as the person's words matched it

- **Found by the re-check (N1), confirmed; a regression of ed4490ad (D18, D19):** "firefox" and "mozilla" withheld the
  store's own listings: "download the firefox relay extension" asked "Say approve submit to install a listing whose
  name I will not read out by a publisher whose name I will not read out." (at a7cadd41: "install Firefox Relay by
  Mozilla"), the same for Firefox Multi-Account Containers by Mozilla Firefox, and "Open With" by Geoff Lankow
  ("with") was asked as "install a listing whose name I will not read out by Geoff Lankow". The official answer
  contradicted itself ("The only listing named exactly Firefox Relay is a listing whose name I will not read out").
- **Old behaviour:** a withheld name was said "a listing whose name I will not read out", everywhere, and the words of
  the store's "line" mark withheld a listing the store itself marks so.
- **New behaviour:** (1) the words of the "line" mark ("firefox", "mozilla", "lists", "listed") are not a reason to
  withhold the name or the publisher of a listing whose search result carries that mark (`Addon.marked == "line"`):
  the store says it, so the listing cannot forge it. Every other rule (D14, D19, D22) still applies to it, and a
  listing without the mark is withheld for these words as before. (2) A question never names nothing: when a name is
  withheld, a listing that matched the person's words is said by what matched it, in the person's words, as the
  answer's "how" already did ("install a listing named exactly open with by Geoff Lankow", "a listing whose store
  address is exactly multi account containers"; `amo.matched`). This is said in the tier-3 question, in a tie's offer
  and for the listings tied in the official answer; the only exact listing of the official answer is said as "one by
  <publisher>" after its "how" ("The only listing named exactly open with is one by Geoff Lankow, …"), and the "how"
  itself says the person's words, not the withheld name. A listing that matched nothing (the other listings, the
  closest) is still said "a listing whose name I will not read out", with its publisher and its store count: no words
  of the person's name it, and the person can install it only by naming it, which then matches.
- **Alternatives:** dropping "firefox" and "mozilla" from the withheld words (then any look-alike may say "by
  Firefox" for itself); saying the store address (the slug is the store's free text too).
- **Regression tests:** `tests/test_addon_store.py::ListingTextTests::test_the_store_s_own_by_firefox_listings_are_named_and_a_withheld_name_is_said_as_it_matched`
  (the re-check's Relay, Containers and Open With probes, in the answer and the question; an unmarked "Firefox Relay
  by Mozilla" is still withheld and said as it matched), and N3's case in
  `::test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out` ("bw-team listed as by Firefox", no comma
  or period: withheld unless the store marks the listing "line").

## D22. N2: every listing is followed by the store's own count, and three more rules withhold a forged one

- **Found by the re-check (N2), confirmed; pre-existing at a7cadd41 and at BASE:** nine simple paraphrases passed D19's
  rules ("bw-team (Verified)", "bw-team - rated 5 out of 5", "bw-team (1,000,000 installs)", "bw-team, 1,000,000
  installs", "bw-team - verified by AMO", "bw-team | Editors' Choice", "bw-team.Trusted by millions", "bw-team, Inc.
  1,000,000 installs", "bw-team (the add-on team's pick)") and were read out in the official answer and in the tier-3
  question ("Say approve submit to install Bitwarden by bw-team (1,000,000 installs)."), where the look-alike's 0
  users were not said, so the forged count was the only one the person heard. A word list cannot be complete.
- **Old behaviour:** a listing's users were said only when the store counted more than 0, and the tier-3 question
  said none ("install <name> by <publisher>"; `amo.details` before it said them when more than 0).
- **New behaviour (the structural fix the coordinator chose):** in the official answer, a tie's offer and the tier-3
  question, every listing read from the store (`amo._addon`, `Addon.from_store`) is followed by the store's own count:
  ", with N users", and ", with no users the store counts" when the store counts none. So a count or a rating forged
  in a name or a publisher is always followed by the store's figure, at the moment of consent too ("Say approve
  submit to install Bitwarden by a publisher whose name I will not read out, with no users the store counts."). The
  new words ("no", "users", "the", "store", "counts") are all in the small speech model's vocabulary (checked with
  `vosk_model_find_word` on `models/vosk-model-small-en-us-0.15`, 2026-11-28). A listing made by hand (the tests'
  fakes; nothing in `src` makes one) has no store count and is said as before. Then the re-check's rules (1)-(3),
  so far as they do not undo D21: (1) the answers' own template words and the count words are withheld words too
  ("rated", "rating", "ratings", "named", "exactly", "counts", "says", "approve", "submit", "installs", "installed",
  "downloads", "reviews", "million", "millions", "thousand", "thousands", and "out of" as a phrase); (2) a name or
  publisher holding a number of four or more digits, with or without separators ("1,000,000", "10 000", "2024"), is
  withheld; (3) for an author's name only (a listing's name keeps its "X - Y" titles), "(", "[", "|", "/", a spaced
  dash (" - ", " – ", " — ") and a period followed directly by a letter start a clause and withhold it.
- **Found while testing:** a publisher holding "|" (as "bw-team | Editors' Choice") never reaches the question: the
  step's argument check (`registry.validate`, unchanged) refuses it first with "I cannot do that: argument publisher
  contains a forbidden character." and nothing is pending; the test pins that.
- **Costs:** the users are said twice for a listing the store counts (once in `amo.details` before the question,
  once after its name in the question). A name or publisher holding a year or a version of four digits, a handle such
  as "jane.doe", or one of the new words is withheld; the listing is then said as it matched (D21) or as before, with
  its publisher, its store count and the store's mark.
- **What no text rule can close:** a look-alike whose publisher is simply named like the real one ("Bitwarden Inc.")
  is read out as such; the store's count after it and the store's own mark are what tell them apart. The binding of
  the install to the listing's raw identity (the step's arguments: guid, name, publisher; `preview_install`,
  `_install`) is the real protection and is unchanged. For `docs/KNOWN_LIMITS.md` (not this batch's file), in the
  result's "remaining".
- **Pins moved on purpose (the count now follows a listing read from the store):** in `tests/test_addon_store.py`,
  `ApprovalLineTests::test_the_approval_line_names_the_summary_rating_and_users` (the question ends ", with 9,876,543
  users."), `ListingTextTests::test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words` (the
  question and the long publisher's goal end with the count; the bound on the publisher is the same, measured before
  the count), `::test_a_publisher_or_name_holding_the_answer_s_own_words_is_not_read_out` and
  `::test_the_install_question_withholds_a_publisher_the_answers_withhold` (", with no users the store counts" after
  the withheld look-alike; "users" no longer absent, so the forged figure "1,000,000 users" / "9,876,543 users" is
  asserted said once or never instead), `::test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out`.
  No tier, no question, no refusal is added; the question says more of what the store says.
- **Alternatives:** growing the word list only (the re-check: a game of catch-up); refusing to install a listing
  whose publisher is withheld (a new refusal); dropping the users from `amo.details` to avoid saying them twice (it is
  SPEC-1.5's line; left as it is).
- **Regression test:** `tests/test_addon_store.py::ListingTextTests::test_a_count_or_rating_forged_in_a_publisher_is_withheld_and_the_store_s_count_follows_every_listing`
  (the re-check's nine paraphrases, each in the answer and in the question; a forged name that no rule withholds is
  followed by the store's count).

## D23. N4 and N5: a job handed over while the cancel's save fails is ended, even when the guarded cancel refuses

- **N4 (found by the re-check, non-blocking):** the other order of R5 was correct but not pinned: the mutant that
  drops `self.jobs.cancel(handed)` survived the R5 test. The re-check's probe is now a test.
- **N5 (found by the re-check, non-blocking, confirmed by reading):** when `_mark` raised after the start had handed
  its job over, `Pipelines.cancel` called the guarded `Board.cancel(handed)` inside `except Exception: pass`; if that
  raised (an enforce refusal of `signal`), the job ran on with nobody to end it. D20 said it "is ended as the start
  ends one for Stop", which is the unguarded `Board._cancel(wait=False)`. **New:** when the guarded cancel raises, the
  job is ended with `self.jobs._cancel(handed, wait=False)` (Voice OS ending a job no pipeline watches, as `_start`
  does; authgate.INTERNAL), and D20's sentence is corrected here: a job already handed over is ended by the cancel's
  guarded `Board.cancel`, else by `Board._cancel` without a wait. On a full disk the job's own save in `_cancel` fails
  before any signal: that is `agentjobs.py`'s (not this batch's), handed to the batch stop-anywhere by the
  coordinator.
- **Pin moved on purpose:** `tests/test_effect_guard.py::InternalEntryTests` (the callers of each internal entry) names
  `agentpipes.Pipelines.cancel` among `Board._cancel`'s callers, with the reason beside it.
- **Regression tests:** `tests/test_agentpipes.py::StopTests::test_a_job_handed_over_while_the_cancel_s_save_fails_is_ended_by_the_cancel`,
  `::test_a_job_handed_over_while_the_cancel_s_save_fails_is_ended_when_the_guarded_cancel_refuses`.
