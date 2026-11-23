# Test log — form-review-and-checks — 2026-11-22

Branch `feat/form-review-and-checks` from `integrate/finish-2026-11-22` 250b2449, worktree
`.claude/worktrees/req-form-review-and-checks`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree
root (pyproject's `pythonpath = src`). Every pytest ran under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`;
the gate takes the lock itself. Times are MST. Raw outputs: `state/verification/finish-2026-11-21/req-form-review-and-checks/`
(local state, not committed). Every test runs on fakes (tests/test_m5.py's form, a fake AT-SPI tree and pyatspi module,
the in-memory gateway and effect log) and temporary folders; nothing here is a live browser, desktop or speech result.

| When | Command | Result |
|---|---|---|
| 10:30 | `PYTHONPATH=src python -c "...vosk.Model(COMMAND_MODEL).vosk_model_find_word(w)..."` for review, all, fields, show, my, applications, what, did, i, apply, to | every word found (ids 79854, 106439, 142639, 60836, 17560, 115555, ...): the new grammar phrases can be heard by the small model |
| 10:36 | `pytest tests/test_form_review.py -q -p no:cacheprovider` at 250b2449 + the new test file only (before any product change; `before.txt`) | FAIL as intended: 8 failed, 6 passed, 4 subtests passed. Failing: `ReviewTests::test_review_all_fields_is_in_the_command_grammar` (not in `command_phrases()`); `UnnamedTests::test_an_unnamed_entry_is_not_previewed_or_written` (`['Last name', 'First name'] != ['First name', 'Last name']`: the walk read the form last field first, decisions D5); `ValidationTests::test_a_malformed_phone_or_date_is_said_before_submit` x4 subtests (armed: "Say approve submit to submit the form. I have not submitted it."); `SubmitRecordTests::test_show_my_applications_...` ("I did not catch that."); `SubmitRecordTests::test_the_submit_record_has_destination_...` (`KeyError: 'destination'`). Passing at once (implemented, untested before): the review listing (SPEC-8.2), PreserveTests x2 (SPEC-8.1), AccessibleReadTests (SPEC-2.4.2), the valid-form arming |
| 10:42 | same, after the forms.py, resume.py and parse.py changes and two added tests (page order from a tree; "show my applications" in the grammar) (`after1.txt`) | PASS: 11 passed, 8 subtests passed in 2.10 s (6 min 21 s waiting for the lock) |
| 10:44 | `ruff check src/voice_os/forms.py src/voice_os/resume.py src/voice_os/parse.py tests/test_form_review.py` | PASS: All checks passed |
| 2026-11-23 00:05 | review of the uncommitted work after the usage-limit stop: `%Y` (a year alone) joins the date shapes and `ValidationTests::test_a_valid_form_arms_submit_exactly_as_before` gains `{"Date of birth": "1990"}`; `ruff check src/voice_os/forms.py tests/test_form_review.py` | ruff PASS. The tests of this change are the targeted pytest of the gate run before commit 1 (`runs/gate-2.txt`); its counts are in the next row's commit |
