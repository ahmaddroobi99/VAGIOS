# Decisions — gate-claude-trailers — 2026-11-25

Branch `chore/gate-claude-trailers` from `integrate/finish-2026-11-22` = 9f53bcfe.

## D1. The `commits` check takes any Claude model's Co-Authored-By line

- Decision: unless `--trailer` is passed, a commit message must end with a line of the shape
  `Co-Authored-By: Claude <model and version> <noreply@anthropic.com>` (`devgate.CLAUDE_TRAILER`). With `--trailer
  <line>` that one line is taken alone, as before. `--collect` writes the line `--trailer` names, or the built-in
  `devgate.TRAILER` when none is passed.
- Reason: the line says which model made the commit. On 2026-11-25 Ahmad switched the session from Claude Opus 5.5 to
  Claude Fable 5.2, so the integration branch now holds commits of both. One exact line could not be true for both:
  either the check failed on honest commits or new commits would have to name a model that did not make them.
- Alternatives: keep one exact line and pass `--trailer` per run (a branch with both models then fails whichever line
  is passed); keep writing the Opus 5.5 line on commits made by another model (untrue); drop the check (it is what
  marks agent commits, PS2_WORKFLOW.md).
- What stays refused (tested): no trailer; another co-author; `Claude` with no model name; another address; another
  letter case; words after the address.
- Evidence: the test log of this batch.
