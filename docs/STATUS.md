# Status

**Current gate:** human voice acceptance (Phase 4.5): MIC-01–05 confirmed,
MIC-06–12 pending. No milestone accepted without Ahmad.
**Branch:** `main` = `origin/main` after Ahmad approved the merge (2026-11-01):
PR #5's line + PR #4 + the agent engine + the model alternatives, fast-forwarded.
**ClassroomOS approved** as a root (`/home/ahmad/Projects/ClassroomOS`).
**Running app:** none since the 22:39 reboot; the next start runs main.

## Built this session (2026-11-01 afternoon)

- One model layer (llm.py): config/agent.txt `providers openrouter …`,
  config/cloud-models.txt `openrouter openai/gpt-4o openrouter/free`;
  spares on 402/404/429; `cloud_files` switch; every request's seconds,
  tokens and reported cost in state/logs/model-usage.jsonl (no text);
  `model status` reports today's use. brain.py folded in.
- Structured planner (taskplan.py): parts in the person's words, steps with
  ids/parts/needs/expect, do/run/decide, `cannot` with reasons; code checks
  completeness, steps, dependencies; tool/approval/verify/recovery from the
  registry. Prompt fixes from the live runs (placeholders, decide misuse).
- Execution engine (autopilot.py): Observe → Plan → Validate → Execute →
  Verify → Update → Continue; retry once / replan ≤ 2 / skip dependents;
  unknown outcomes never repeated; decide steps; final evidence check.
- Orchestrator says the done steps before an approval question.
- "continue the task you were doing yesterday" → the resume question.

## Latest verification (2026-11-01 ~13:00, HEAD 5baaa81 + docs)

- pytest **701 passed / 203 subtests**, 1 existing GLib warning, 61 s.
- Strict mypy: **no issues, 79 files**. Ruff (correctness set): clean.
- Target sentence end to end on fakes (real git and pytest): 7 parts,
  7 steps, two approvals, test fixed, "what changed" answered.
- Live planner (plan only, nothing run), 9 goals. GPT-4o round 2: 8
  planned (the target sentence: 8 steps, full coverage; 3 weak plans), 1
  refused. The prompt was tightened, then the credit ran out. Free router
  after the fix: 7 of 9, sensible `cannot`s, 9–115 s each.

## Blockers

- **OpenRouter credit:** none on the account; GPT-4o answers 402 and is skipped
  for 10 minutes at a time. Free alternatives in config/agent.txt order:
  Groq, Gemini, Cerebras (each needs its key), then OpenRouter's free models
  (work now, 30-55 s a plan). GitHub Models was retired by GitHub on
  2026-07-30 (found when Ahmad's token met a stub that answers "OK"). A
  local model needs about 3.6 GB free (1-2 GB is usual).
- Not tried on the real desktop or with the microphone: MIC-06–12, guide
  steps 21–40, autopilot live.
- earlyoom avoid list (SECURITY_REVIEW §4) needs approval; merged Codex
  worktree branches remain (deletion refused by the permission mode).

## Next gate (Ahmad)

1. Pick a faster free brain: a Groq key (console.groq.com/keys, no card)
   into ~/.config/voice-os/.env as GROQ_API_KEY, or credit for GPT-4o.
   Revoke the GitHub token made for GitHub Models: it is not stored or used.
2. Live checks in docs/NEXT_DEVELOPMENT_STEPS.md (ClassroomOS is approved),
   then MIC-06–12.
