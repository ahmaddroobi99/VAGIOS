# Batch review-fixes-reliability (fix/phase9-reliability)

- Milestone: completion run of 2026-11-25, batch W2-0b: the findings of the independent architecture and reliability
  review (`state/verification/finish-2026-11-21/phase9/architecture-reliability.md`) that belong to this batch.
  Base `integrate/finish-2026-11-22` 6a0f4532.
- Scope: `src/voice_os/forms.py`, `src/voice_os/devtools.py`, `src/voice_os/files.py`, `src/voice_os/listen.py`,
  `tests/test_form_review.py`, `tests/test_dev_answers.py`, `tests/test_listen_dictation_controls.py`, new
  `tests/test_review_reliability.py` (registered in `scripts/test_report.py`), these entries; one key of
  `tests/test_consent_fixes.py` (coordinator-approved, decisions D3).
- Checklist (finding → tests):
  - [x] R3, the browser's own fields are never a fill target → `tests/test_form_review.py::AddressBarTests` (7 tests;
    decisions D1).
  - [x] R4, the page is read before the browser's bars, each in a read of its own →
    `tests/test_form_review.py::CrowdedWindowTests` (4 tests; decisions D2). Its move of the page roles into `_page_roles` left the computed-getattr pin red; the pin's key moved in 7c522d30 → `tests/test_consent_fixes.py::ForgedConsentTests` (decisions D3).
  - [~] R5, `untested_files` bounded (20,000 files and folders), takes the cancel token, no whole-file read →
    `tests/test_dev_answers.py::UntestedFilesTests` (3 new tests; decisions D4). Left: `patches._risks` (not
    this batch's file) does not pass `ctx.cancel` yet, so Stop does not reach the search in the product.
  - [x] R6, the files/devtools import cycle: what a project declares is read in files, devtools takes only public
    names → `tests/test_review_reliability.py::FilesAndDevtoolsTests` (3 tests; decisions D5).
  - [x] R11, `arecord -l` with a time limit (5 s, a timeout is no microphone) →
    `tests/test_review_reliability.py::CaptureListingTests` (2 tests; decisions D6).
  - [x] R10, tests that depend on the machine: no git configuration of the machine →
    `tests/test_dev_answers.py::MachineIndependenceTests`; no wall clock →
    `tests/test_listen_dictation_controls.py::BridgeLossTests` (decisions D7). `tests/test_effect_guard.py`'s bounds
    are W2-0a's.
  - [ ] R8, CHANGELOG "Upgrading" (no CHANGELOG.md at this base: for the integrator).
- Tiers, consent and wording: unchanged. A fill is tier 2 behind its preview, a submit tier 3 with "approve submit".
- MANUAL-PENDING: see the test log (a live Firefox read is needed to confirm the tree's shape).
- Blockers: none. Not pushed, not merged.
