# Batch completion-run (the integrator's own work on integrate/finish-2026-11-22)

- Milestone: the completion run that began 2026-11-25 (Ahmad's brief "complete Voice OS end to end"). This file
  holds what the integrator did on the integration branch itself: the merges of reviewed batches, and the small
  edits a batch handed over because the file was not at its base.
- Merged, each after an independent review with no blocking finding:
  - [x] `fix/integration-green` (08e6ddf9) as 520d5234 on 2026-11-26. Whole suite of 520d5234: 3782 passed, 0 failed.
  - [x] `fix/phase9-reliability` (be944535, batch review-fixes-reliability) as 66cb05fa on 2026-11-27. Review:
    approved with five low or info notes (F1 to F5 of its review), none blocking. They are listed in this batch's
    decisions file with what happens to each.
  - [x] `feat/bridge-challenge` (3e04996b, batch bridge-challenge) as b1741c3b on 2026-11-27. Two independent
    reviews (security and correctness): approved, with low and info notes only (decisions D3).
  - [x] `feat/budget-and-test-guards` (88107254, batch budget-and-guards) as 080bf045 on 2026-11-27. Review (full
    lens): approved with three low notes (decisions D5 of `2026-11-27-completion-run-3`).
  - [x] `docs/first-run` (b655ebb2, batch docs-first-run) as e153b9ea on 2026-11-27. Review (full lens): approved,
    five low wording notes (decisions D11 of `2026-11-27-completion-run-5`).
  - [x] `fix/first-run` (12253597, batch first-run) as 536f4a98 on 2026-11-28. Review (full lens): approved with
    three notes, none blocking (decisions D19 of `2026-11-28-completion-run-1`).
  - [x] `feat/task-history-controls` (a1f1b3bd, batch task-history) as d7031079 on 2026-11-28. Review: the first
    round asked for changes, the re-check approved with two notes, none blocking (D19).
  - [x] `authz/confirm-forgets` (05b87904, batch confirm-forgets) as 12cb3a79 on 2026-11-28. Two reviews asked for
    changes, the re-check approved with three notes (decisions D22 of `2026-11-28-completion-run-2`).
  - [x] `fix/mic-lost` (337e9fe4, batch mic-lost) as aba1f147 on 2026-11-28. Approved in the third round, two notes (D22).
  - [x] `docs/acceptance-procedures` (d7a67750, batch acceptance-procedures) as 84e593a5 on 2026-11-28. Approved in the
    first round, three notes (D22).
  - [x] `authz/untrusted-steps` (e3453dfe, batch untrusted-steps) as abcbf30a on 2026-11-28: the two release-blocking
    defects. Two independent reviews, approved in the third round with two notes (D23).
  - [x] `fix/phase9-security` (9fe22c88, batch review-fixes-security) as 5a0bb876 on 2026-11-28. Approved in the
    fourth round with three notes (D24).
  - [x] `fix/honest-outcomes` (f9f99e23, batch honest-outcomes) as c581487b on 2026-11-28. Approved in the second
    round with three notes (decisions D28 of `2026-11-28-completion-run-3`).
  - [x] `feat/asked-skills` (92ab5031, batch asked-skills) as 8432b5ec on 2026-11-28. Approved in the second round with
    notes (D28).
  - [x] `fix/scrubbed-logs` (d14032b7, batch scrubbed-logs) as 62458e77 on 2026-11-28. Approved in the third round
    with four notes (decisions D30 of `2026-11-28-completion-run-4`).
  - [x] `feat/stop-anywhere` (86674a86, batch stop-anywhere) as 4602c5d4 on 2026-11-28. Approved in the third round
    with five notes (D31).
  - [x] `fix/quit-cleanly` (c3546d6a, batch quit-cleanly) as 1f0a38a7 on 2026-11-28. Approved in the first round with
    four notes (decisions D39, D40 of `2026-11-28-completion-run-6`).
  - [x] `test/after-merge-pins` (866776ac, batch after-merge-pins) as 868e4445 on 2026-11-28. Approved in the first
    round with two notes (D39).
- Handed over by batches and done here:
  - [x] R8 of the architecture-reliability review (from review-fixes-reliability, whose base had no
    `CHANGELOG.md`): the "Upgrading" section no longer says `state/approvals.jsonl` is only appended to. It names
    the 256,000-byte limit and the one old copy, the new `state/effect_guard.jsonl`, and the submit lines of
    `state/form-drafts.jsonl`.
  - [x] From bridge-challenge (whose base had no such page): `docs/runbooks/bridge-not-paired.md` has the four
    sentences the add-on's options page shows since add-on 0.3.0, with what each means and what to do;
    `docs/SYSTEM_DESIGN_CURRENT.md` names add-on 0.3.0 and the challenge request.
  - [x] From budget-and-guards: `docs/AUTONOMY.md` describes the `spend_cap` setting (what is counted, what the
    person hears, what is not capped).
  - [x] From first-run's review: `docs/architecture/deployment.md` describes what `./voice-os` starts in the words
    of `--help` since that batch (the orb, hands-free listening unless it was turned off).
  - [x] From untrusted-steps: `docs/USER_GUIDE.md` says what an autopilot step asks before it prints project
    content and before it runs something the model wrote after reading text, and what `cloud_files no` covers.
  - [x] From review-fixes-security: the add-on bullet of `docs/KNOWN_LIMITS.md` says what the code does, and the
    limit that stays (a look-alike publisher is read out as such).
- The first whole-suite run with budget-and-guards merged (688296d0) had one failure and one error, both from
  that batch's new test helpers meeting the whole suite, neither a product defect: fixed here (decisions D7 and D8
  of `2026-11-27-completion-run-4`). The phrases step of `scripts/test_all.sh` no longer depends on which window
  is in front (D9).
- Independent verification of 820742e3 by three reviewers (the voice-to-action path, reliability, the person's path
  from install to stop) on 2026-11-27: no release-blocking defect, 21 findings, five of them high. Three fix
  batches are being built (first-run, mic-lost, docs-first-run); the rest is planned and listed in the decisions.
- **The candidate is not release-ready: its certification is FAIL** (`docs/VOICE_OS_RELEASE_CERTIFICATION.md`, tested
  commit 4c8b5aa6). The panel's security reviewer found two release-blocking defects, each reproduced by a second
  reviewer: text Voice OS reads can steer the autopilot into commands and searches nobody asked for, and a project
  file's text can reach a cloud model against `cloud_files no`. The fix batch untrusted-steps is started and not
  merged. The automated runs of 4c8b5aa6 that can fail all pass (3857 tests, 0 failed).
- After the run's deadline (20:17 MST on 2026-11-27) Ahmad pasted a directive for a certification with gates. Its
  section 14 allows only an inspection of the existing evidence then, so nothing was tested again and nothing was
  fixed. Five independent readers checked 118 requirement rows against the code of 4c8b5aa6, and four more checked
  the documents written from their rows. Result, in `docs/`: `VOICE_OS_RELEASE_CERTIFICATION.md` (seven gates: six
  fail, live desktop acceptance is pending), `VOICE_OS_ACCEPTANCE_MATRIX.md`, `VOICE_OS_KNOWN_LIMITATIONS.md` (72
  defects, 68 open; 23 of them fail a requirement row), `VOICE_OS_INSTALLATION.md`, `VOICE_OS_USER_GUIDE.md` and
  `VOICE_OS_V1_RELEASE_NOTES.md`. Decisions D13 to D17 of `2026-11-27-completion-run-6`.
- The agents were stopped at 17:00 on 2026-11-27, and that run ended at its deadline. On 2026-11-28 at 00:21 MST
  Ahmad answered "Until nothing fails" to the question how far a new fix run may go (about 13 to 15 hours, three
  agents at a time), and "Approved" for a `pip install` of `requirements.txt` in a throwaway clean checkout
  (decisions D18). The run works through the defects that fail a requirement row of the certification, the two
  release-blocking ones first.
- The installation steps of README were run for the first time in a clean checkout (commit 168128af, Python
  3.14.4): the `.venv`, `pip install -r requirements.txt`, `./voice-os check`, `install`, `install --autostart` and
  `uninstall` all exit 0; the launcher without `.venv` exits 1 with its sentence. Voice OS was not started.
  The test wrote outside its scratch folder in two places (decisions D21).
- The first whole-suite run with first-run and task-history merged (d7031079) had one error: the capability
  coverage ratchet did not know the new capability `export_task_history`. Not a product defect; fixed here by
  making that batch's own suite one of the runtime's suites (decisions D20).
- Seven batches were merged in the night of 2026-11-28, and that head (1f8a62e1) went into `main` in the morning on
  the owner's word (pull request 70). Six more were merged in the afternoon and evening: honest-outcomes,
  asked-skills (D28), scrubbed-logs (D30), stop-anywhere (D31), quit-cleanly and after-merge-pins (D39). Not
  built: check-by-area, true-words. Parked by the owner's directive (no new features in this release):
  new-skills. Postponed: private-fields. Deferred: heard-right.
- The whole suite of 8432b5ec had one failing test, which was the test's own check and not a defect (D29).
- Open low defects the last reviews left: what the command log still keeps and what it withholds too much (D30),
  and Stop's record when what was running cannot be read (D31).
- **Release status at c10aa255: BLOCKED** (`docs/VOICE_OS_RELEASE_REPORT.md`, decisions D43 of
  `2026-11-28-completion-run-7`): 14 of 118 requirement rows fail, 48 defects are open, and two release batches are
  not built (true-words, check-by-area). The state of every requirement is in
  `docs/VOICE_OS_SYSTEM_SPECIFICATION.md`. The certification of 2026-11-27 in
  `docs/VOICE_OS_RELEASE_CERTIFICATION.md` describes 4c8b5aa6 and is marked superseded (D37).
- `main` on GitHub holds c10aa255 since pull request 73 of 2026-11-28 (D42); before it 0f1412d3 by pull request 71
  and 1f8a62e1 by pull request 70. Each merge into `main` was made on the owner's word and after the whole suite of
  that head passed.
- Next step: the open point of the clean-shutdown review (a helper's child that ignores the signal), the health
  check by area, the sentences about Pause after the owner's decision; then the owner's guided microphone sitting
  (specification, section 2.3).
- MANUAL-PENDING: none of the integrator's own. Each merged batch lists its own in its test log.
