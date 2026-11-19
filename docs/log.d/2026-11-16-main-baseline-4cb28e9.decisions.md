# Decisions: main baseline at `4cb28e9`, after I-1 (branch docs/main-baseline-4cb28e9, 2026-11-16)

Per-batch entry file. Documentation only.

## 2026-11-16 (night) — Ahmad's I-1 deployment directive, carried out

- **Phase 1, hands-free off in the running process.** The window reads `hands_free` only at start and from its own
  switch.
  - `state/settings.json` got `"hands_free": false` (a copy of the earlier file is in the session scratchpad).
  - Voice OS was stopped with SIGTERM (pid 3183) and started again as its autostart entry does (`voice-os`), as pid
    171160 at 20:43:31.
  - It started with hands-free off: no `arecord`, so the microphone was closed.
- **Phase 2, #62.** Ahmad merged #62 himself at 20:38:58 MST, at its final head `79584d6` (`4cb28e9`), before the
  checks he asked for had run. They were run on the merge:
  - the whole suite at `4cb28e9`: 2780 passed, 0 failed;
  - ruff, mypy and the catalog check: passed; the gate: OK;
  - the reviewer's final check of the merged version, the last two test fixes included: approve.

  Then Voice OS was stopped, the main checkout fast-forwarded to `4cb28e9` (its old code was never mixed with new
  files), and Voice OS started again as pid 211572 on the new code.
- **Phase 4, wordings.** Ahmad kept the folder list's parentheses and "your words and every installed theme".
- **Phase 4, the "did not leave this computer" reply.** It is a separate PR: branch `fix/choice-reply-truth`.
- **Phase 4, obsolete branches deleted after checking.** Local and remote, with their last commits:
  - `docs/c1-action-registry` (remote `68762cb`, local `f9d8455`). `68762cb` is not on `main`, but its design sentence
    is on `main` word for word (#60), and its log edits are superseded by `2026-11-16-c1-a3-wording`.
  - `fix/i1-cloud-disclosure` (`ceddec4`), `docs/c1-a3-wording` (`567cb34`) and `fix/i1-cloud-disclosure-fix`
    (`79584d6`): all on `main`.
  - The local `rework/c1-action-registry` (`68762cb`), as above.

  No worktree was removed.
- **The reviewer's notes, taken here:**
  - N9: the fix's status file now says 17 tests were added, where it said 20.
  - N10: `docs/status.d/i1-cloud-disclosure.md` on `main` is stale; the integrator folds and removes it.
  - N11: the gate line on the moved entries was a run of mine ("OK: no violation").
- **Phase 6 not started.** I-1 is fully verified only when its live acceptance passes (the test log's
  MANUAL-PENDING checks), so I-4, I-5, I-9, I-3 and C1.1 wait for that.
