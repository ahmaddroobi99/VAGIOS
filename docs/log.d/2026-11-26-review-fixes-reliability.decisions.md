# Decisions — review-fixes-reliability — 2026-11-26

Branch `fix/phase9-reliability` from `integrate/finish-2026-11-22` 6a0f4532, worktree
`.claude/worktrees/m-review-fixes-reliability`. Scope: batch W2-0b of the completion run
(`state/verification/mission-2026-11-25/plan/WAVES.md`): the findings R3, R4, R5, R6, R11, R10 and R8 of the
independent architecture and reliability review of 2026-11-25
(`state/verification/finish-2026-11-21/phase9/architecture-reliability.md`). One finding per commit.

## D1. R3: a field of the browser's own is never a fill target

Written before the code (the rule of 2026-11-16: what the person meets changes).

- **Old behaviour:** a spoken fill was matched to every labelled field read from the window in front, and the read
  takes the whole Firefox window, so its address bar ("Search with Google or enter address") was one of them. "Fill
  the form my address is 12 main street" on a form with no address field previewed "Search with Google or enter
  address 12 main street. ... Say approve to fill."; after "approve" the street address was typed into the address
  bar and the reply was "Filled Search with Google or enter address." "My search is python jobs" did the same. On a
  form with a "Street address" field the preview asked "Address could be Street address or Search with Google or
  enter address; say which one".
- **New behaviour:** a field that is the browser's own is never proposed, asked about or written. The first two
  sentences above now preview no change for the address bar (the preview still lists it as it stands, "... stays
  https://...", as it did for any fill before); "approve" then says "Filled nothing. I did not submit." With a
  "Street address" field, the address goes there without a question. Nothing else of a fill changes: tier 2 behind
  its preview and "approve"; submit tier 3 with "approve submit".
- **How a field is told to be the browser's:** `Field.chrome`. `inspect_active` sets it when the window has a page
  (a showing web document, AT-SPI's document-web or document-frame role): `False` for a field read inside the page,
  `True` for one read outside it (the address bar, a separate search bar, the find bar). `None` when it was not
  told (a window with no page, a snapshot built elsewhere): then only a field labelled as Firefox labels its
  address bar, "Search [with <engine>] or enter address" as the whole label, counts. Kept in one helper
  (`_browsers_own`) used where a spoken name is matched (`_spoken_facts`), where a preview's changes are settled
  (`_plan_changes`, which "change X to Y" and the profile go through) and where the approved values are written
  (`approve_fill`: such a field is reported as not having kept the value, never written).
- **Alternatives:** skip every label containing "enter address" (the review's smallest fix): a page's own "Enter
  address line 1" could then never be filled by voice, and Firefox's separate search bar or find bar stayed a
  target; leave the bars out of the snapshot: the submit record reads the site's host from the address bar
  (form-review-and-checks D3) and the approval is bound to it.
- **Regression tests (tests/test_form_review.py, `AddressBarTests`):**
  `test_a_spoken_address_or_search_proposes_nothing_for_the_browsers_address_bar`,
  `test_a_spoken_address_fills_the_forms_own_address_field_without_asking`,
  `test_the_address_bar_is_left_alone_whichever_search_engine_names_it`,
  `test_the_address_bar_read_from_firefoxs_own_tree_is_never_written`,
  `test_any_field_of_the_browsers_own_bars_is_left_alone_and_the_pages_own_is_filled`,
  `test_a_change_or_an_approved_value_never_reaches_a_field_of_the_browsers_own`. The older fill tests
  (`FreeLabelTests`, `PreserveTests`, tests/test_m5.py, tests/test_form_fill_target.py) are unchanged and pass.
- **Unverified live:** that Firefox's real tree gives the page the document-web role with the address bar outside it
  is from the AT-SPI role's definition and the fixtures, not from a browser read here (none may be started). The
  label rule covers an English Firefox when the page is not found.
