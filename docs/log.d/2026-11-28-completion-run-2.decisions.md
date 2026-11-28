# Decisions — completion-run-2 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's entries for the second part of the night of 2026-11-28. It
continues `2026-11-28-completion-run-1.decisions.md`.

## D22. Five more batches merged, each after a review with no blocking finding

- `authz/confirm-forgets` (05b87904) as 12cb3a79. The five forget commands and "discard the change" say what they
  will remove and wait for "approve" (tier 2); the audit row of a read report keeps a length, not the words. Round
  1 (security and correctness) asked for changes; the re-check approved with three notes. One conflict, resolved
  here: the contract pins of `tests/test_c1_contracts.py` keep both sides (task-history added a capability, this
  batch raised two).
- `fix/mic-lost` (337e9fe4) as aba1f147. A microphone lost in the middle of a session is noticed, said and chosen
  again when it comes back; an error inside a hands-free command is answered. Rounds 1 and 2 asked for changes; the
  third approved with two notes. Its finding F4 (Stop and Pause put the lamp back to "the microphone is on"
  without asking whether it delivers) belongs to the Stop controls and is an item of the batch stop-anywhere.
- `docs/acceptance-procedures` (d7a67750) as 84e593a5. The owner's live procedures match the code; the hands-free
  item of the microphone sitting is rewritten for the "safe direct" decision of 2026-11-14 and can be run as it is
  written. Approved in round 1 with three notes.
- `authz/untrusted-steps` (e3453dfe) as abcbf30a: decision D23.
- `fix/phase9-security` (9fe22c88) as 5a0bb876: decision D24.

## D23. The two release-blocking defects are fixed in the code of the integration branch

- What was wrong (the independent security review of 2026-11-27, findings B1 and B2, each reproduced by a second
  reviewer): text that Voice OS reads could make the autopilot run commands and web searches nobody asked for, and
  the text of a project file could reach a cloud model against `cloud_files no`, or without the promised question.
- What the batch does: a step a model wrote after reading a page, the screen, a file, command output or search
  results waits for "approve" before it runs a command, searches, opens an address or starts a program, unless
  the person asked for it in their own words. Text of a project file printed by a command or by a plain question
  in an autopilot round counts as file text: with `cloud_files no` it stays on the computer, with `cloud_files yes`
  the person is asked first and told every cloud route it will reach. A build target or script whose name says it
  deletes is tier 3 (B3).
- The reviews: two independent reviewers (security, correctness) in round 1, both found the same gap (B2 was not
  met for a plain question such as "show the first lines of …"); the re-check of round 2 found one more (the
  question named only the first cloud route); the re-check of round 3 approved, with the earlier probes, its own
  and eight mutations of the fix.
- What stays open, found by those reviews and given to the batch scrubbed-logs, which is being built:
  - a page's title reaches the planner as a window title, which counts as the person's own words (S3);
  - with `cloud_files yes`, the text an autopilot step read from a document goes to the cloud model's check with
    no question (S5; the second half of B2 on another path);
  - the approve names the cloud routes that are ready when it asks and does not bind later requests to them (R5).
  Until that batch is merged, B2 is closed for `cloud_files no` and open in part for `cloud_files yes`.
- Done here for the batch, in `docs/USER_GUIDE.md` (not its file): what an autopilot step that prints project
  content asks; what a step written after reading text asks; and a corrected sentence about `cloud_files no`, which
  said "nothing of a project leaves". That was never true of the report of a build or a test run, which is
  command output and can quote source lines. The owner's choice whether such reports should count as file text
  is recorded for him.

## D24. A batch that was still asked for changes after its last round

- `fix/phase9-security` had three review rounds, the most the round allowed, and round 3 still had two blocking
  findings, both in what Layla says about a store listing before an install: the store's own listings were asked
  about with no name at all (a regression of the round's own fix), and nine simple paraphrases put a forged count
  or rating into the tier-3 question.
- Decision: one more round, with the fix the reviewer named as the one that closes both without a growing word
  list: every listing is followed by the store's own user count, also when it is zero, and a withheld name is said
  as the person's words matched it, never as nothing
  (`state/verification/mission-2026-11-25/review-fixes-security/coordinator-answer-round3.md`). The round's limit is
  now five for every batch.
- Round 4 approved: none of the nine paraphrases is read out, the store's own listings are named again, 16 of 18
  mutations of the fix are caught, and the two that survive are recorded as a note (R7).
- One conflict, resolved here: the fixture of `tests/test_cli_check.py` keeps both sides (first-run's stand-ins for
  the recognizer and the Claude library, this batch's guard mode).
- Done here for the batch: the add-on bullet of `docs/KNOWN_LIMITS.md` said three things that have not been true
  since the batch addon-store-choices (no summary in the question, a tie ends in an error, "the official one" is
  not answered). It now says what the code does and names the limit that stays: a look-alike whose publisher is
  simply named like the real one is read out as such.

## D25. Defects older than the batch that met them

Reviewers found these beside the batches they reviewed. None is a regression of this run. Each is listed in
`state/verification/mission-2026-11-25/NEW_DEFECTS.md` and must be in the next edition of the register.

| What | Where it goes |
|---|---|
| On a full disk Stop does not stop a running agent job: the job is saved before its process group is signalled (the reviewer rates it possibly high) | first item of stop-anywhere |
| A step that changes a remembered item loses the change when it is the first step after the item's seven days ran out | no batch yet |
| A page's title counts as the person's own words; a document step's text goes to the cloud check unasked | scrubbed-logs (D23) |
| The window's own first-run question writes entries without the `.venv` check; the window blames the speech model when the recognizer is missing | quit-cleanly |
| The window's introduction and two documents say Pause turns the microphone off; in hands-free mode it stays on, as the lamp says | new batch true-words |
| The spoken help names a phrase that needs the name in hands-free mode; "ros documentation" does not reach the ROS site | true-words |
| The installer's refusals say a listing's raw name ("…, which the store recommends is already installed") | no batch yet |

## D26. What was cut to fit the time Ahmad gave

- The run ends at 15:20 MST. The usage limit allows about 39 million weighted units in five hours, and the
  batches still to build, with the certification after them, need more than what is left.
- Order from here: scrubbed-logs, stop-anywhere, quit-cleanly, honest-outcomes, check-by-area, after-merge-pins,
  true-words. The certification (a re-check of every register entry at the new head, the documents again, a fact
  check) starts at 12:30 at the latest, with whatever is merged by then.
- Cut: the "Planning" state of the orb (stop-anywhere), the root cause of the six order-dependent capabilities
  (after-merge-pins). Not started: private-fields. Each stays in the register or the plan as open.
