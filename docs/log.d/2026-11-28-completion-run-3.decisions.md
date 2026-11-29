# Decisions — completion-run-3 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's entries for the afternoon of 2026-11-28. It continues
`2026-11-28-completion-run-2.decisions.md`.

## D27. The owner's directives of the day, and what they changed

- In the morning Ahmad had the reviewed head 1f8a62e1 pushed, merged into `main` (pull request 70; `main` is
  699b943f, the same content), pulled and started. He then asked for new features, and an hour later pasted a
  directive that says the opposite: finish the existing project, no feature outside the release requirements, two
  implementation engineers at most, reviewers beside them. Three more directives of the same kind followed, and a
  typed message: ten hours (until 21:40 MST), in this order: ready to use, the README with the full architecture,
  one unified specification, future things, a cleanup of documents and temporary files. Each is saved verbatim in
  `state/verification/mission-2026-11-25/` (DIRECTIVE_8 to DIRECTIVE_15).
- Decisions taken from them: the two new-feature batches were stopped. The daily brief and quick notes are parked
  on `feat/new-skills` (the brief is built, nothing is merged). The batch asked-skills was cut down to the defect
  the owner names himself (a project found by its spoken name with no cloud question) and his own wordings; the
  terminal in a folder, the file copy and the single-file rename are out. Merges into `main` go by pull request
  after the whole suite passed. Nothing is deleted while the release is being certified. The release status uses
  his three words: READY, CONDITIONAL, BLOCKED.

## D28. Two batches merged in the afternoon

- `fix/honest-outcomes` (f9f99e23) as c581487b. Round 1 of its review asked for changes; the re-check approved with
  three notes. A step that ran out of time, or whose check could not confirm it after its time limit, is unknown
  and is not retried; a result a capability only reports about itself is logged "reported", not "proved"; a Stop
  after a step began names the step and says it may have taken effect. Open after it: a key press whose effect
  cannot be seen is still classified as a success (the outcome class and the lamp), and the readers that count
  successes still count a reported step as verified.
- `feat/asked-skills` (92ab5031) as 8432b5ec. Round 1 asked for changes (any words after "what changed in" were
  taken as a project name); the re-check approved with notes, after comparing 1063 phrases against the base and
  finding none that changed its capability. Open after it, as before the batch: a name known only to the
  approved-roots file inside a compound sentence still goes to the model planner.

## D29. One test failed in the whole suite of 8432b5ec, and it was the test

- What happened: 4048 passed, 1 failed: `tests/test_homefiles.py::ActorTests::test_newest_downloads_are_spoken_and_the_log_keeps_no_names`.
  The test asserts that the word "report" is nowhere in the audit record of "what did i download", with a download
  called report.pdf.
- The cause: since honest-outcomes the record's proof word for a result the capability reports about itself is
  "reported". The record holds no file name: its outcome is "Read 50 characters aloud." and its evidence
  "Private evidence: 41 characters." (the failing output is in
  `state/verification/mission-2026-11-25/verify-8432b5ec/test-all/suite.log`).
- Decision: the test's file gets a name no field of a record can hold by itself (zebraquartz.pdf), and the test
  asserts that this name is not in the record. The check is as strict as before and no longer depends on the
  record's own vocabulary. No product code changed.
- The batch's own gate did not run this test file (the targeted selection did not reach it): a reminder that a
  merge is only verified by the whole suite.
