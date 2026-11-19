# Batch choice-reply-truth (fix/choice-reply-truth)

- Milestone: Phase C safety fixes, after I-1 (Ahmad's directive of 2026-11-16, P0: "Fix misleading cloud/local response").
- Scope: `llm.ModelChain.attempts` (each model a request reached); `options.sent`, `Choice.cloud`/`with_list`/
  `local_answered`, `options.match_note`; the choice and folder replies; `TruthfulReplyTests`.
- Checklist: change [x]; tests [x]; whole suite [x] (`db74659`: 2785 passed, 0 failed); gate [x];
  independent review [x] (request changes, then re-check: the code holds; its one test, E1, added, and that addition was
  not checked again); Ahmad's word on W1, N1–N3 (decisions entry) [ ]; merge (needs Ahmad) [ ].
- Next: Ahmad's word on merging.
