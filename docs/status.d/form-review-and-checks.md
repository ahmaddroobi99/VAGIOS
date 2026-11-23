# Batch form-review-and-checks (feat/form-review-and-checks)

- Milestone: SPEC M5 (job and web forms), batch 2 of the 2026-11-22 requirements synthesis
  (`state/verification/finish-2026-11-21/requirements/BATCHES.md`). Base `integrate/finish-2026-11-22` 250b2449.
- Scope: `src/voice_os/forms.py`, `src/voice_os/parse.py` (grammar list), `src/voice_os/resume.py`
  (`latest_version`), new `tests/test_form_review.py`, its category in `scripts/test_report.py`, these entries.
- Checklist:
  - [x] SPEC-8.2 "review all fields": listing tested; phrase added to the command grammar.
  - [x] SPEC-8.1 prefilled fields kept, equal fields not rewritten: tested (no product change).
  - [x] T14.10 unnamed entry from a fake AT-SPI tree: not previewed, never written.
  - [x] SPEC-2.4.2 accessible read of password, required, described and prefilled fields: tested.
  - [~] SPEC-2.4.7: phone, date and number values checked before submit is asked (done); a blank required field
    still arms (deferred: the submit tests' fixture is blank and required and is not this batch's file; decisions D1).
  - [x] SPEC-2.5.6: destination, page, draft and resume versions in every submit record, a kept line per press, and
    "show my applications" (read only).
  - [x] Found and fixed: a form was read from its last field up (decisions D5).
  - [x] Stretch SPEC-2.4.3: "my <words> is" matched to the form's own labels (synonyms, exact first);
    two fits are asked about, never filled (decisions D7).
- Tiers, consent and wording unchanged: submit is tier 3 with "approve submit"; fill tier 2 behind its preview.
- Blockers: none. Not pushed, not merged.
- Next: the owner of tests/test_form_submit.py and tests/test_m5.py fills the fixture's required fields, then the
  required-blank refusal (D1) lands with its test.
