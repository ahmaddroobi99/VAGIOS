# Batch gate-claude-trailers (chore/gate-claude-trailers)

- Milestone: the completion run of 2026-11-25 (Ahmad's "MISSION: COMPLETE VOICEOS END TO END"). Base
  `integrate/finish-2026-11-22` = 9f53bcfe. A process fix, no product code.
- What: the gate's `commits` check takes the Co-Authored-By line of any Claude model (the line names the model that
  made the commit), so a branch made under two models passes. `--trailer` still names one line to take alone.
- Why now: Ahmad switched this session to Claude Fable 5.2 on 2026-11-25; commits made from here on end with that
  model's line, beside the Opus 5.5 lines of the earlier batches on the same integration branch.
- Files: `src/voice_os/devgate.py` (`CLAUDE_TRAILER`, `_message_ends_with`, `check_commits`, `--trailer`),
  `tests/test_gate.py` (three tests), `docs/process/PS2_WORKFLOW.md` (the `commits` row).
- Checklist:
  - [x] A branch with an Opus 5.5 commit and a Fable 5.2 commit passes; a pending message file too
    (`tests/test_gate.py::CommitMessageTests::test_a_commit_made_under_another_claude_model_passes_beside_an_older_one`,
    failed first).
  - [x] A last line that names no Claude model is still named
    (`::test_a_last_line_that_names_no_claude_model_is_still_named`, five shapes).
  - [x] `--trailer <line>` takes that line alone (`::test_a_trailer_that_is_passed_is_the_only_line_taken`).
- Commits: 918741f0 (the change, its tests and the rule's wording), then the test log's gate row.
- Blockers: none. Next: merged into the integration branch by the coordinator.
- Resources: the three tests run in about 6 s; nothing else measured.
