# Test log — review-fixes-reliability — 2026-11-26

Branch `fix/phase9-reliability` from `integrate/finish-2026-11-22` 6a0f4532, worktree
`.claude/worktrees/m-review-fixes-reliability`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree
root (pyproject's `pythonpath = src`). Every pytest and mypy ran under
`flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`; the gate takes the lock itself. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/review-fixes-reliability/` (local state, not committed). Every test runs on
fakes (hand-built snapshots, a fake AT-SPI tree and pyatspi module, the in-memory gateway and effect log) and
temporary folders; nothing here is a live browser, desktop or speech result.

| When | Command | Result |
|---|---|---|
| 08:10-08:44 | `pytest -q -p no:cacheprovider tests/test_form_review.py -k "AddressBarTests or CrowdedWindowTests"` at 6a0f4532 plus the new tests only (`red-R3-R4.txt`; 33 min of it waiting for the lock) | FAIL as intended: 10 failed, 3 passed. R3: "my address is 12 main street" previewed "Search with Google or enter address 12 main street." and "my search is python jobs" "... enter address Python jobs."; with a "Street address" field it asked "Address could be Street address or Search with Google or enter address; say which one"; the DuckDuckGo and plain labels were proposed too; read from the tree, the address bar was proposed; `Field` had no `chrome`. R4 (next commit): the crowded window read the address bar and "Answer 1" to "Answer 9" of 20, and no submit button |
| 08:12 | after the R3 change in forms.py, the R4 tests set aside for their own commit: `pytest -q -p no:cacheprovider tests/test_form_review.py tests/test_m5.py tests/test_form_submit.py tests/test_form_fill_target.py tests/test_form_target.py` then `mypy --strict src/voice_os/forms.py`, one lock (`green-R3.txt`); `ruff check src/voice_os/forms.py tests/test_form_review.py` (`ruff-R3.txt`) | PASS: 111 passed, 23 subtests passed in 3.22 s (the older form tests unchanged); mypy: no issues; ruff: all checks passed |
| — | R3 live: a fill said for "address" in a real Firefox | MANUAL-PENDING. 1. Open a form page in Firefox with a name field and no address field. 2. Say "fill the form my address is 12 main street". 3. Expect the preview to propose nothing for the address bar and "approve" to say "Filled nothing. I did not submit."; the address bar still shows the page's address. 4. With a separate search bar enabled in Firefox, say "fill the form my search is python jobs": the search bar stays empty |
