# Batch direct-commands (feat/direct-commands)

- Milestone: Ahmad's request of 2026-11-14, "remove layla and make the command direct", settled as "safe direct": in
  hands-free a simple command (one fixed phrase, tier 0-1, no click or writing) needs no name; anything else starts
  with her name; tier 3 keeps her name or the button.
- Scope: `handsfree` (`direct`, `Gate.admit`: the simple-command branch, the waiting-approval guard), the words people
  see (orb, window, Settings, spoken intro, help and replies, `status`), README, user guide, architecture diagrams;
  tests for the rule, the review's cases and a check over every fixed phrase (415 act without the name).
- Checklist: failing test first [x]; first version [x]; independent review round 1 [x] (request changes: B1, S1-S5);
  Ahmad's choice [x] ("safe direct"); rework [x]; targeted tests [x] (15 files); whole suite [x] (2743 passed, 0 failed at 20b25b1);
  independent review round 2 [x] (request changes; taken, data phrases answered by Ahmad); round 3 [x] (approve; two small regressions fixed); round 4 [x] (approve after R4-a, fixed with a test); merge (needs Ahmad) [ ]; live check by Ahmad (MANUAL-PENDING) [ ].
- Risks: a simple command said nearby acts (tier 0-1, fixed phrases only); nothing that asks first acts without her
  name, and nothing at all while an approval waits.
