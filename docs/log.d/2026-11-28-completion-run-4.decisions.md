# Decisions — completion-run-4 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's entries for the evening of 2026-11-28. It continues
`2026-11-28-completion-run-3.decisions.md`.

## D30. scrubbed-logs merged, with its last review's three low notes recorded and not fixed

- `fix/scrubbed-logs` (d14032b7) is merged as 62458e77. Round 1 and round 2 of its review asked for changes; the
  re-check of round 3 approved with four notes, none blocking. What it brings: the logs of commands and test runs
  are written through the scrubber and pruned; an autopilot step that reads project files asks before their text
  goes to a cloud model, and the approve covers only the models the question named; a page's title is page text
  for the step check; the fix-the-tests question says that model-written code runs unseen.
- Note R6 of that re-check: a secret's name joined to another word by "_", "." or camel case, with its value after
  a space, stays in the log with the value (`--db_password X`). This follows from an exception the coordinator
  wrote itself in the second round (a name touching "/", ".", "_" or "::" is part of a path or a test id, which the
  fix loop needs). The reviewer offers a one-line hardening for the flag shapes.
- Decision: recorded, not changed tonight. A change to `_names_a_secret` needs its own review round, and the run
  ends at 21:40. The log is a local file only its owner can read; the reply and the copy a model gets withhold
  these lines. The limits document read as if such a line were withheld, so its section 2.6 now says exactly which
  shapes are kept and which are withheld (R6), that a line where a name stands alone is withheld whole, a FAILED
  line included (R7), and that lines nested under a secret's name and every line after an unclosed bracket are
  withheld in the reply and the model's copy too (R8, with R3 of the second round still open).
- The sentence of the user guide that named the document path as an open defect (decision D26 of
  `2026-11-28-completion-run-2`) is replaced by what the merged batch does.

## D31. stop-anywhere merged

- `feat/stop-anywhere` (86674a86) is merged as 4602c5d4. Round 1 and round 2 asked for changes (among them: on a
  full disk Stop wrote a log line before it cancelled, so it stopped nothing); the re-check of round 3 approved with
  five notes, none blocking, after killing 11 of 13 mutations of the fix commits. One conflict, the category lists
  of `scripts/test_report.py`, resolved as the union.
- What it brings: `voice-os stop` from a terminal, which says "Stopped." only once the window answered; Stop and
  Reject on the orb; a spoken stop word heard while a command runs in hands-free mode; Stop that signals every
  running job before any record is saved and goes on past a failed save; "stop writing" during a dictated chunk
  ends only the dictation.
- Open after it, each low or unconfirmed: when what was running cannot be read, Stop's record says nothing was
  running (R6); a job whose cancel raised before its signal may still be counted as stopped (R7, from reading the
  code, not shown live); answer files of `voice-os stop` commands that gave up waiting stay in the state folder
  (R9); a "stop writing" heard during a chunk can be lost if another command takes the worker first (R10, not
  shown live).
- The live checks HW-4.11 (`voice-os stop`), HW-4.12 (the orb's Stop) and HW-4.13 (a spoken stop while a command
  runs) are MANUAL-PENDING for the owner. No test with a fake microphone stands for HW-4.13.

## D32. Two document gaps of earlier merges closed by the integrator

- "export my task history" (merged with task-history on 2026-11-28) was in no user document, and the limits
  document still said the history has no export. The user guide's section on resuming now says what the export
  writes, where, and what it leaves out; the limits line says that the history has an export and the audit log has
  none.

## D33. The batch agents were stopped at 19:09; what stays on branches

- Decision: after these two merges no further batch can be reviewed, merged and verified by the whole suite before
  the run ends at 21:40 (a review round took 35 to 45 minutes today, and each merge needs the whole suite, about
  25 minutes). The batch workflow is stopped so that the final verification has the test lock to itself. Nothing
  is deleted: every branch and worktree stays.
- In progress on branches, not merged: `fix/quit-cleanly` (c3546d6a: built, seven commits, each through its own
  commit gate; not reviewed, so not merged), the batch after-merge-pins (being built, nothing committed), true-words
  and check-by-area (not started). Parked by the owner's directive: `feat/new-skills`. Postponed:
  private-fields.
