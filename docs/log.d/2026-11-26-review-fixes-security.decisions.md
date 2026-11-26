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
