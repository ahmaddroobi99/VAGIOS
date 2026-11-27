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

## D2. R4: the page has a read of its own, before the browser's bars

- **Decision:** `inspect_active` first looks for the pages showing in the window in front (`_pages`: AT-SPI's
  document-web and document-frame roles), then reads them (`_walk`, 500 objects, the page's order), then reads the
  window outside any page in a second read of 500 objects of its own. The page's fields come first in the snapshot
  (`chrome` False), the browser's own after them (`chrome` True). A window with no page is read exactly as before,
  in one read, and tells no field apart (`chrome` None).
- **Why:** one read of 500 objects started at the window, and a browser's bars come before its page in the tree.
  With 40 tabs and 40 bookmark folders (480 objects) the read took the address bar and 9 of a form's 20 fields and
  never reached its submit button: "submit" said "There is no submit button." (`red-R3-R4.txt`). Since
  form-review-and-checks D5 the fields are read first to last, so what a crowded window lost was the form's end.
- **How the page is found:** from the window's end (the last child first), reading only each object's role and
  children, 500 objects at most, never entering a page. In Firefox the toolbox (tabs, navigation bar, bookmarks)
  precedes the browser box in the window, so the page is met within a few objects however many tabs there are; a
  search in the tree's order would have spent itself on the same crowd.
- **The submit record's site** (`_submit_record`) is taken from an address bar that is not a field of the page
  (`chrome` is not False). With the page read first, a page's own field labelled "Search or enter address" would
  otherwise come before the real address bar and name the destination.
- **Cost, stated:** one more pass over the window's bars that reads two properties of each object, and at most
  1,000 fully read objects (500 of the page, 500 outside it) where it was 500. The bars' read still ends at 500:
  past that many objects before the address bar (more than about 80 tabs), the record names the page instead of
  the site, as it does in any window whose address bar is not read.
- **Alternatives:** one read that takes the window's children last first (the review's first suggestion): a window
  with no page would then lose its start instead of its end past 500 objects, undoing D5's order for dialogs, and
  the address bar would share the page's budget (a long page would lose the site); a larger single budget: the
  crowd grows with the tabs, a fixed number only moves the cliff.
- **Unverified live:** the order of Firefox's real accessibility tree (toolbox before the page) is from Firefox's
  window document, not from a read here; no browser may be started by this batch. If a browser put its page first,
  the search still finds it (it walks the bars before it, within 500 objects). MANUAL-PENDING in the test log.

## D3. R4 left the computed-getattr pin red: its key moves to the helper that now holds the getattr

- **What happened:** the R4 commit (589fc176) moved forms.py's one computed getattr, the page roles
  (`getattr(pyatspi, name)` for `name` in the constant tuple `("ROLE_DOCUMENT_WEB", "ROLE_DOCUMENT_FRAME")`), out of
  `_hidden_page` into a helper of its own, `_page_roles`, which `_hidden_page`, `_pages` and `_is_page` share. The pin
  `COMPUTED_GETATTRS` in `tests/test_consent_fixes.py` lists computed getattrs by call site, so
  `ForgedConsentTests::test_consent_stays_with_the_policy_and_the_gateway` failed ("('forms', '_hidden_page'): 0
  computed getattrs, listed 1"). The gate of the R4 commit did not select that file: it reads forms.py as text and
  does not import it. The gate of R5 did.
- **Decision:** the key `("forms", "_hidden_page"): 1` becomes `("forms", "_page_roles"): 1`; the count stays 1, no
  other entry changes. What the getattr can reach is unchanged: the names are the same two constant strings written in
  the helper, never from a page, a model, a setting or an argument, and the object is the pyatspi module.
- **Alternative:** the getattr back in `_hidden_page` and the role set written again in `_pages` and `_is_page`:
  two copies of one table to keep in step. Approved by the coordinator (coordinator-answer-1.md of this batch's
  notes, 2026-11-26 17:45): this one key, in a commit of its own, after R4 and before R5. The file is outside this
  batch's list; this is the only line of it changed.

## D4. R5: the search for test files is bounded, can be stopped, and reads no file whole

- **Decision:** `devtools.untested_files` counts every file and folder it looks at and ends after
  `MAX_FILES_SEEN` (20,000), where it counted only test files (400) and so walked a whole approved folder that has
  few tests. It takes the step's cancel token as an optional third argument, looked at before the walk and every
  200 files (`Cancelled`, as every other step). `files._safe_text_from_file` reads the first 64 KiB of a file
  instead of the whole file cut to 64 KiB (it serves the project search and the bundle too; what it returns is the
  same).
- **Past the bound** tests are not found, so more changed files are named as untested, never fewer: the function
  already under-counts by design ("never invents a test"). 20,000 is the review's figure: a project of that size
  is walked in well under a second on a warm cache, and `files._SCAN_LIMIT` (4,000, the spoken search) was too low
  for a monorepo's tests to be found.
- **Not done, and why:** the one caller, `patches._risks`, is not in this batch's files, so it does not pass the
  token yet. Until it does, the search is bounded but Stop does not end it. The change there is small: `_risks`
  takes `ctx.cancel` and passes it on (`untested_files(root.path, [...], cancel)`), and `run_apply_change` decides
  what a Stop at that point says (the change is applied and tested by then: the reply should still say so). It
  needs its own test in tests/test_dev_answers.py (`ApplyRiskTests`). Recorded in the status entry and the result.
- **Alternatives:** a time limit inside the search: a second clock beside the step's own; the cap bounds the work
  without one. Reading the token from a module global: no other step does.

## D5. R6: what a project declares is read in files; devtools takes only public names from it

- **Decision:** `TestCommand`, `declared_tests`, `declared_in`, `frameworks` and the tables and manifest readers
  behind them (`_SAID`, `_DECLARED_IN`, `PYTHON_FRAMEWORKS`, `JS_FRAMEWORKS`, `_python_name`, `_pyproject_names`)
  move from `voice_os.devtools` to `voice_os.files`, beside `_dependencies`, the manifest reader they already used.
  `files.explain_report` no longer imports devtools (it did inside the function). The three helpers devtools still
  needs get public names in files, the same functions: `confined_file`, `safe_text`, `safe_text_from_file`.
  devtools re-exports `TestCommand` and `declared_tests` (`voice_os.patches` and the tests ask devtools for them).
- **Behaviour:** none changes; what is read, said and run is the same. Pinned by
  `tests/test_review_reliability.py::FilesAndDevtoolsTests` (the direction of the imports, read from the sources).
- **Alternatives:** a third module for the shared helpers: one more module for five small functions, and files
  would still need the declared test command for "explain this project"; the import left lazy with a comment: the
  review's point is that the cycle is hidden, not that it fails today.

## D6. R11: the microphones are listed with a time limit

- **Decision:** `listen.capture_devices` runs `arecord -l` with `timeout=5` and treats `subprocess.SubprocessError`
  (a timeout among them) as no microphone, as `playback_devices` and `sysinfo` already do for their listings. What
  is parsed and its order are unchanged.
- **What the person meets:** where a sound system did not answer, `voice-os check` and the window's microphone
  choice hung; now, after 5 s, they say what they say when there is no microphone. No tier or wording changes.
- **Alternative:** a shorter limit: `arecord -l` only lists, and 5 s is the figure of the neighbouring listings.

## D7. R10: two tests no longer depend on the machine

- **Decision (git):** the scratch repositories of `tests/test_dev_answers.py` are set up with
  `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1` (`_git` and the `git init` of `_repository`), so the
  person's `~/.gitconfig` and `/etc/gitconfig` are not read for them; a `commit.gpgsign` there failed the setup
  commits. The code under test is not changed: what it runs is its own concern.
  `MachineIndependenceTests` sets up a repository under a configuration that signs every commit with a failing
  program.
- **Decision (clock):** `BridgeLossTests` showed that the second request after a silent add-on is refused at once
  with `assertLess(elapsed, 1.5)`. It now shows the property itself, without a clock: during the second request the
  bridge's `snapshot` is not called (`mock.patch.object(..., wraps=...)`, `assert_not_called`), so no request is
  placed and nothing can wait on the add-on. A mutant that keeps the silent add-on counted as connected fails the
  new check (`drafts/mutant_R10_bridge.py` in this batch's notes; the test log).
- **Not changed:** `tests/test_effect_guard.py`'s two 0.1 s bounds and `tests/test_ws_browser.py` are not this
  batch's files (W2-0a owns the first); they stay as they are, for their owners.
- **Alternatives:** widening the bound to about 1 s (the review's first proposal): the brief forbids loosening a
  timing bound, and a wider bound still fails on a machine loaded enough; a fake clock in the bridge: the bridge's
  waits use `time.monotonic` and a `Condition`, and the property is about not asking, which the spy shows directly.
