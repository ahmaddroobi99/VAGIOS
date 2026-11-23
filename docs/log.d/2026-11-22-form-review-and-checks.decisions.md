# Decisions — form-review-and-checks — 2026-11-22

Branch `feat/form-review-and-checks` from `integrate/finish-2026-11-22` 250b2449, worktree
`.claude/worktrees/req-form-review-and-checks`. Scope: batch 2 of
`state/verification/finish-2026-11-21/requirements/BATCHES.md` (SPEC M5 forms). Files changed: `src/voice_os/forms.py`,
`src/voice_os/parse.py` (grammar list only), `src/voice_os/resume.py` (one read-only helper), new
`tests/test_form_review.py`, `scripts/test_report.py` (category), these entries.

## D1. The required-blank half of SPEC-2.4.7 is deferred, not narrowed

- **Decision:** "submit" still arms when a required field is blank. Only the format half (phone, number, date) is
  checked before arming.
- **Why:** every test that arms a submit uses `tests/test_m5.py::_form()`, whose First name, Last name and Email are
  `required=True` and blank: `tests/test_form_submit.py` (`_submit` asserts the exact arming sentence, then every
  `SubmitOutcomeTests` / `SubmitStepTests` case presses), and `tests/test_m5.py::FillTests::test_yes_and_submit_do_not_press_the_button`
  (fills First name only, then expects the arm and the press). The fields really are required in the fixture, so by
  the batch note the fixture is what is wrong; but `test_m5.py` may only be imported and `test_form_submit.py` is on
  the A9 list. No narrowing keeps those tests and still refuses a blank required field: any rule on `required`, on a
  blank value or on the invalid mark changes that fixture's arming (`test_a_field_already_invalid_before_the_press_...`
  arms a blank, required, invalid Email). A rule that skips snapshots not read by `inspect_active` would leave the old
  tests exercising a path production never takes, which weakens them.
- **Alternatives:** warn but still arm (changes the exact sentence `_submit` asserts); a second "submit" to override
  (same); edit the fixture (not this batch's file).
- **To finish it:** whoever owns `tests/test_form_submit.py` and `tests/test_m5.py` after A9 fills the fixture's
  required fields before "submit" (or marks them not required where the test is not about them); then
  `_arm_submit` refuses while `[item for item in current.fields if item.required and not item.value.strip()]` is
  non-empty, naming them ("Last name and Email are required and still blank."), and a test
  `ValidationTests::test_a_required_blank_field_keeps_submit_unarmed_and_is_named` pins it.

## D2. A malformed value is named by its field, never repeated

- **Decision:** before "submit" is asked, each filled field whose label names a phone, date or number and whose value
  does not look like one is said ("Phone does not look like a phone number."), then "Correct it and say submit again.
  I have not submitted it." Nothing is asked of the gateway, so no approve can press anything. The value is not said
  and not recorded. A form with no such field, or with valid values, arms with the same words as before; the tier
  (3) and "approve submit" are unchanged (`ValidationTests::test_a_valid_form_arms_submit_exactly_as_before`).
- **Rules (by label words):** phone: phone, telephone, mobile, cell, tel; 7 to 15 digits (E.164's maximum) with
  `+ ( ) . - /` and spaces, an extension allowed. Date: date, birthday, dob; ISO, numeric either way round
  (`12/04/1990` is accepted as either), with the month's name, month and year, or a year alone (added on review: a graduation or start
  year is a date answer, and a false alarm blocks a submit). Number: labels starting "number
  of", "how many", "years", or with the word age or quantity; digits with thousands commas and decimals. Salary and
  amount were left out: free-text answers such as "negotiable" are common there, and a false alarm blocks a submit.
- **Alternatives:** read the input type from AT-SPI attributes (`text-input-type`): unverified live, and the batch
  asks for labels; say the value back (it would land in the reply history and logs).

## D3. The submit record says where and which versions, never values

- **Decision:** every `submit_form` audit record (the armed question's and the press's) carries `destination` (the
  host of Firefox's address bar when it was read with the page, its label containing "enter address", else the page
  name from the window title), `page`, `draft_version` (the form-drafts version this session's fill of the same
  window was saved as, "" when it was not filled here) and `resume_version` (the newest `resume-NNNN.txt` in the
  resume drafts folder, by name only: `resume.latest_version`; it is the newest saved, not proof it was attached).
  After a press, a line `{"action": "submit", "time", destination, page, versions, "result", "submitted"}` is added to
  the form-drafts file (time of day from `FormSession.wall`, ISO with offset); `result` is "submitted", "not
  submitted" (the page marked a field invalid) or "not confirmed", as the press's verdict.
- **Why the address bar:** the approval is bound to the form read when "submit" was asked, address bar included
  (`_FormTarget.fields_digest`), so the host recorded at arming is where the press goes. No URL parsing library:
  `tests/test_m5.py::IsolationTests` forbids `urllib` in forms.py; a small pattern takes the host.
- **Resume folder:** `drafts.parent / resume.FOLDER` ("resume-drafts"), which is where `ptt.Actor` keeps them beside
  `state/form-drafts.jsonl`; `FormSession(resumes=...)` overrides it. ptt.py still names the folder itself (not this
  batch's file).

## D4. "show my applications" is answered inside forms.py

- **Decision:** "show my applications", "list my applications", "what did i apply to", "what have i applied to",
  "show my submitted forms" read the submit lines back, newest first, at most five: "1 application on record.
  2026-11-22 10:31: Voice OS form at jobs.example.com, submitted, form draft 2, resume resume-0002.txt." Read only:
  no audit record, nothing asked, works in read-only and dry-run modes. "show my applications" joins the command
  grammar (every word is in the small model, checked with `vosk_model_find_word`); "what did i apply to" does not,
  so it cannot pull on "what did you hear" in the grammar pass.

## D5. Fields are read in the page's order

- **Decision:** `inspect_active` pushes a node's children last first, so its stack takes the first child first.
- **Why:** the new tree test showed the walk read a form from its last field up (`['Last name', 'First name']`), so
  "review all fields" and the fill preview listed a real page backwards. The fixture tests built `Snapshot`s by hand
  and never saw it. The fields visited are the same (first 40 children, 500 nodes); with the 500 cap a long page now
  loses its end rather than its start.

## D6. Implemented-but-untested items are pinned without product change

- SPEC-8.2 (the listing: values, "empty, required", the password line, the unlabelled count), SPEC-8.1 (a prefilled
  field not mentioned stays and is not written; a field already equal is not written), T14.10 (an unnamed entry from
  a tree is counted, not previewed and never written), SPEC-2.4.2 (password by role or label, STATE_REQUIRED,
  `description == "required"`, a prefilled value, a non-editable entry skipped) passed at once against 250b2449;
  they are new tests, not changes. "review all fields" was in `forms._REVIEW` but not in the grammar: added.

## D7. Spoken values meet the form's own labels; two fits are asked about (SPEC-2.4.3, stretch)

- **Decision:** a spoken fill is read after the form is (it was read before, against `_ALIASES` alone).
  "my <one to four words> is" names a field when the words, as plain letters and digits, are a label of this form
  (an exact label wins), are in that label's synonym group (`_SYNONYMS`: first/given name and forename;
  last name, surname, family name; email, e mail, email address; phone, phone number, telephone; mobile, mobile
  phone, mobile number, cell, cell phone; zip, zip code, postcode, postal code), or are held in the label as whole
  words ("phone" in "Mobile phone"). When two or more labels fit, none is filled and the preview asks: "Phone could
  be Home phone or Mobile phone; say which one, as my home phone is." The fill stays tier 2 behind its preview.
- **Kept as before:** the `_ALIASES` names are still found with or without "my", so "I have no Phone field" and the
  Email check are unchanged; `parse_facts` (and "change X to Y", which uses it) and "from my profile" are untouched.
  A value is presented by the name it was said as ("surname" capitalizes like Last name); an email said for a label
  other than Email ("Email address") is checked the same way.
- **Why the lookahead:** "my ... is" is tried at every "my", and words that name no field are not a boundary, so
  "my summary is my work is compilers" keeps "My work is compilers" whole and "my favourite my city is" still finds
  the city.
- **Alternatives:** fuzzy matching (edit distance) on labels: guesses on near misses, which a fill must not; filling
  the first of two fits: guesses; profile keys through the same matching: not asked by the item, left as it was.
