# Decisions — addon-store-choices — 2026-11-22

Branch `feat/addon-store-choices` from `integrate/finish-2026-11-22` 250b2449, worktree
`.claude/worktrees/req-addon-store-choices`. Brief: batch 1 of `state/verification/finish-2026-11-21/requirements/
BATCHES.md` (SPEC M3, the add-on store). Files changed: `src/voice_os/amo.py`, `installcap.py`, `extension.py`,
`choose.py` (one helper), `tests/test_addon_store.py` (new), its category in `scripts/test_report.py`, these entries.
The first agent's work (2026-11-22, stopped by a usage limit before a commit) was reviewed on 2026-11-23 against the
brief and kept; D1's probe was checked again (`consent.REPLY_KINDS` and its pin are as it says).

## D1. No new capability or pack: SPEC-2.2.3, SPEC-2.2.6 and the stretch items are deferred

- **Decision:** nothing is added to the registry or to `packs.MODULES`. "Open the add-on page for <name>" (SPEC-2.2.3),
  "open the settings of the <name> add-on" (SPEC-2.2.6) and "search the add-on store for <name>" (stretch SPEC-2.2.1)
  each need a new capability, and are left for the next round. Stretch SPEC-2.2.4 ("install this add-on" on a store
  page) needs no new capability but the page in view: the grammar reads it as `download_extension` with the query
  "this", and the browser planner is given only the words (its callers, `ptt.py` and the window, are not this batch's
  files), so it is left too; today it says "No extension matched this." and nothing opens.
- **Evidence:** a throw-away prototype pack with one tier-1 capability (`open_addon_page`) was added and reverted in
  this worktree. `set(installcap.browser_capabilities()) - set(consent.REPLY_KINDS)` was `['open_addon_page']`, which
  fails `tests/test_consent_fixes.py::ReplyKindsTests::test_every_registered_and_pack_capability_says_what_its_reply_reveals`.
  Every capability must be named in `consent.REPLY_KINDS` (`src/voice_os/consent.py`, what its reply may reveal to a
  cloud model). That file is not in this batch's list and the pin's test file is on the A9 list, so the brief's rule
  applies: stop on the item, do not edit the other file.
- **For the owner (next round):** name the two capabilities in `consent.REPLY_KINDS` (their replies quote listing and
  add-on names: `CHOICES` or `RESULTS`), then add the pack: both open the throwaway profile only through
  `ExtensionInstaller._open` (the one spawn primitive the effect guard lists for it), the listing by `_go` after
  `allowed_page`, `about:addons` by the launch command, each with its title checked (verify_level `effect`, which
  `tests/test_c0_ratchets.py` asks of a new acting capability), and a row in `tests/test_c1_contracts.py` DECISIONS.

## D2. "Which add-on is the official one" is answered by the browser planner, through the install's own lookup

- **Decision:** `installcap.browser_planner` reads "which add-on/extension is the official one for <name>", "which
  <name> add-on is the official one" and "what is the official <name> extension" (each must name an add-on or an
  extension, so "what is the official language of …" is not taken) and answers with `amo.official`: one search of the
  store, the listing named exactly so (amo.choose's rule: name or slug) with its publisher and users, and for up to
  three others why they are not it ("its name only starts the same", "its name is different"). Several named exactly
  so are listed and not guessed. "I opened nothing." ends every answer; nothing is kept for an install.
- **Tier:** the search is the runtime's gateway decision for the store lookup (`Runtime._addon_lookup`,
  `("runtime", "addon_lookup")`, tier 1 from the code's owner table, network only; Ahmad's E1/BC-8, 2026-11-18), as an
  install's lookup is. Tiers 0 and 1 both run without a question. A tier-0 capability would have needed a new
  capability (D1) and would have put a store lookup below the tier approved for it.
- **Modes:** read-only and dry runs look nothing up. The runtime's words for them name an install, so the planner says
  "Read only mode will not look up <name> in the add-on store." and "I would look up <name> in the add-on store and say
  which listing is the official one." instead (matched on the runtime's two sentences; pinned by
  `OfficialTests::test_read_only_and_dry_run_look_nothing_up_and_say_so`).

## D3. The listing's details are said as the install step's preview

- **Decision:** `amo.Addon` keeps `summary`, `rating` (ratings.average) and `users` (average_daily_users) from the
  store's payload; `INSTALL_EXTENSION` gets `preview=preview_install`, so the reply that asks is
  `uBlock Origin: rated 4.8 out of 5, 9,876,543 users. Its listing says: "…" Say approve submit to install uBlock Origin
  by Raymond Hill.` The question, the step's goal, its audit record and its tier are unchanged.
- **Alternatives:** put the details in the goal (it is also the audit record's goal, the plan text and the approval
  request's summary, and the details are third-party text); say them only on "tell me more" (see D4's limits).
- **Reason:** the runtime binds the preview's digest into the approval, so "approve submit" runs only the listing whose
  details were said. The summary is the listing's own words: quoted, one line, printable only, double quotes made
  single, cut at a word to 160 characters. A listing the store gave no details for is asked exactly as before (the
  exact-string tests in `tests/test_m3.py` and `tests/test_addon_prompt.py` are unchanged).

## D4. A tie is a choice the next words answer

- **Decision:** `amo.choose` raises `AddonTie` (an `AddonLookupError`, same message) with the tied listings. The
  planner offers them ("More than one extension matched ublock origin: the first is uBlock Origin by Raymond Hill; the
  second is uBlock Origin by Copy Cat. Which one do you mean? Say the first one or the second one, or the publisher's
  name.") and keeps them in its stash. The next words the planner is given, within `CHOICE_SECONDS` (120 s), pick by
  place (`choose.ordinal`, the new public helper over choose's own ordinal patterns: "the second one", "number two",
  "install the first one"), by name, by publisher ("the one by beta works") or both. The pick goes through the same
  checks as a listing resolved at once (`ready`: publisher, id, store page, already installed) and becomes the same
  `install_extension` step: tier 3, "approve submit". No second lookup is made.
- **Asked again:** the words the tie came from, or a place not offered, ask again and keep the choice. Any other words
  drop it and mean what they mean anywhere else ("the second one" is then pick_result again).
- **Limits (deferred):** "tell me more" while the tier-3 question waits never reaches the runtime: the actor answers
  every word but reject with "Say approve submit." (`ptt.py:577`, not this batch's file). The legacy listen engine
  (`engine.py`) sends only install phrases to the add-on runtime, so a choice is answered in the window and the command
  line, not there. A pack that claims "the second one" while its own list shows on screen (`runtime._claimed`, after the
  planner) still takes it, as it takes any planned step today.

## D5. A stage that stopped is handed over; a refusal is not

- **Decision:** the five stage stops of `ExtensionInstaller` (the extensions page's title, the search results, the
  listing page, the Add to Firefox button, extensions.json after the prompt) raise `StageFailed` (an `ActionError`, same
  message). `install_addon` adds "You can press Add to Firefox yourself in the throwaway window." and leaves that window
  open, as it is left after an install. A page that left addons.mozilla.org or an address that could not be read, a
  profile or window that is not the throwaway one, and Stop are not handed over and close the window as before:
  pressing Add to Firefox on a page off the store could install anything.
- **Reason:** SPEC-7.7 asks the person to do the blocked step; the sentence must be true, and the window it names was
  closed on every failure before. The stage messages themselves are unchanged
  (`tests/test_addon_prompt.py::SettleTests` pins "uBlock Origin was not installed." exactly).

## D6. The installer's stages are tested inside an install grant

- **Decision:** `InstallerStageTests` drive `_open`, `_search` and `install_addon` on a fake Firefox window and process
  inside the grant of an approved `install_extension` step (`install_grant`, as `tests/test_dormant_paths.py` makes
  one), so they keep passing when the effect guard enforces in the test session (A9).

## Finding for the guard's owner (not changed here)

- **F1:** `INSTALL_EXTENSION.effects` is `{file_write, network, pointer, spawn}`, but the installer also presses keys and
  types (`_go`, `_search`: `Desktop.key`, `Desktop.type_text`) and reads the address through the clipboard
  (`pagecontrol.read_address`). With the guard enforcing in the running Voice OS, a real install would be refused at its
  first key, part way. The guard ships off, and which effects the step declares is the guard owner's review, so this
  batch only records it.
