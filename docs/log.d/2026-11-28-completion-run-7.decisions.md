# Decisions — completion-run-7 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's last entries of the run that ends at 21:40 MST. It continues
`2026-11-28-completion-run-6.decisions.md`.

## D42. The merged head c10aa255 went into `main` by pull request 73

- The whole suite of c10aa255 passed (4159 tests), with the commit gate, lint, types and the catalogue check. The
  branch was pushed and merged into `main` by pull request 73 with a merge commit (`main` is 2b38cbe8, the same
  content). Voice OS was stopped with SIGTERM and started again from the main checkout, so the running build has
  the clean-shutdown fixes. The owner's setting for hands-free listening was not touched.
- Typed on the real desktop afterwards (not a microphone test): the time, the state of the named project, "open
  firefox" and `./voice-os stop` answered as they should, and a second `./voice-os listen` beside the running
  window was refused with "Voice OS is already running.", which is the fix for defect C5 seen live.

## D43. The specification and the release report are written again, for c10aa255

- D41's dated note is gone: three readers checked the merged head, so the documents describe the commit that is
  in `main`. The readers checked in full every defect the two merges touch and every claim that changed; for a
  defect whose code the two merges do not touch they carried the verdict of the check at 0f1412d3 over, and each
  such entry says so. The generator checked every test a reader cites against the whole-suite run of c10aa255.
- Result: release status **BLOCKED**, as before. 14 of the 118 requirement rows fail (17 before), 39 defects are
  closed (32 before) and 48 are open. Closed by the readers' verdict: C5, C6, FC-1, N-run-5, N-run-6, D1. Partly:
  C2 (the review's finding F1 is the open defect N-run-17), D2, A4. Two readers disagree with a claim of the
  integrator in the milder direction (D4 and D5 are partly closed, not open); their verdict stands.
- Of the simulated steps, `voice_eval` (four minutes of scoring synthetic voices, which reports scores and cannot
  fail) was not repeated on c10aa255: the two merges do not touch recognition, and its run on 0f1412d3 is in
  `2026-11-28-completion-run-5.testlog.md`. The other steps were run again, among them `voice_auto`, whose script
  the batch after-merge-pins made stricter.
- What stays for a next run, in this order: the open point of the clean-shutdown review (N-run-17), the health
  check by area (rows I11 and GB4), the sentences about Pause (the owner's decision first), then the owner's
  guided microphone sitting.
