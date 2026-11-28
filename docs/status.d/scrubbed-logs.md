# scrubbed-logs (W5-I, branch fix/scrubbed-logs, base 5a0bb876)

Milestone: the completion run of 2026-11-25 (release candidate), wave 5, batch I. Decisions:
docs/log.d/2026-11-28-scrubbed-logs.decisions.md; test runs: docs/log.d/2026-11-28-scrubbed-logs.testlog.md.

Checklist (requirement or finding → test):

- [x] S5 (review r1 of W5-S): an autopilot step that reads project files asks before their text goes to a cloud model
  (E1) → tests/test_untrusted_steps.py::FileReplyTests (4 tests)
- [ ] R5 and R6 (review r3 of W5-S): the destination approve binds the cloud models it named (E2)
- [ ] S3 (review r1 of W5-S): a page's title is page text for the step check
- [ ] B4 (panel B): command and test-run logs written through the scrubber, and pruned
- [ ] B5 (panel B): every configured provider's key shape is scrubbed
- [ ] B6 (panel B): the fix-the-tests question says model-written code runs unseen

Blockers: none. Next step: R5 and R6. Resource use: no new process, thread or file; tests only.
