# Overnight 2026-11-10/11: Layla, DeepSeek, the open S1 fixes, Phase 8 M8.2, Phase 11

Written 2026-11-11 00:2x MST by Claude Code for Ahmad's morning. Every number comes from a run named next to it.
Nothing was tried on the live desktop, the microphone or a paired Firefox Bridge.

## What you asked (2026-11-10 23:0x, dictated)

Rename the assistant to Layla ("hi Layla, do 1, 2, 3, 4") with a girl's voice; make it behave like a normal desktop
app, hands-free, no "microphone on/off", no keyboard or mouse; use DeepSeek through OpenRouter; research what an
autonomous / intelligent / general-intelligence OS means and raise Layla toward it; work through Phases 8–12 overnight
with all the tests.

## What is in this branch (`integrate/overnight`, from `main` f50a5fd)

Each piece was built test-first in its own worktree, reviewed by an independent agent, reworked where the review asked,
re-reviewed, then merged here. Review files are under `state/backups/program/overnight-2026-11-11/` (local).

| Piece (branch) | What it does | Review |
|---|---|---|
| Layla (`feat/layla`) | Wake words "hey / hi / hello / okay Layla" and a leading "Layla" (old names still work); misheard forms only before a command; female voice (Piper Amy, named "layla"; "ryan voice" / "female voice" switch); "I'm Layla" in replies, window, orb, settings, `.desktop` Name; "Layla, hands free on/off"; a voice **pause keeps listening only for "Layla, resume"** (nothing else is acted on, shown or kept; the lamp says so) | approve, round 2 |
| DeepSeek (`feat/deepseek-routes`) | OpenRouter `deepseek/deepseek-v4.1-flash` first on plan, check, summary and code; `deepseek-v4-pro` first for code changes; reasoning-only replies retried once; one deadline per ask inside the step's time limit; Stop honoured between models | approve, round 2 |
| Field proof (`fix/sec-s1-field-send-proof`) | Before an approved Enter or select-all, the field is proved by read-back (start text + dictated words); a coding agent's box read between its edges; send approvals bound to a keyed digest of the words with a preview; chat sites only by the add-on's https address | approve, round 2 |
| Click names (`fix/sec-s1-click-resolution-page-names`) | A click is judged by the control actually found (its text, link path, dialog or form owner); page words only raise the tier; the add-on never names a field by its contents (add-on 0.2.1) | approve, round 2 |
| Schedules (`fix/sec-s1-schedule-fire-binding`) | Schedules never click or press keys; a fire is bound to the previewed capability and tier; every run and expiry is recorded and said | approve, round 1 |
| Phase 8 M8.2 (`feat/p8-observed`) | `ContextSnapshot`; a tier 2–3 step whose window changed between ask and approve is refused ("What I saw is out of date; say it again."); step results checkpointed; plans validated before they run | approve, round 1 |
| Phase 11 (`feat/p11-long-horizon`) | "long task within … and … steps …" with step and time budgets that can only stop work; a confirmation after each verified step; "how far along are you"; resume after a restart never repeats a verified step and never silently repeats one that may have happened | approve, round 2 (after reconciling with M8.2: tasks.sqlite3 schema 4) |

Also: `docs/research/AUTONOMOUS_OS_RESEARCH.md` (definitions, levels, where Layla stands, next capabilities, what must
not change) and `docs/research/autonomy_tasks.json` (T1–T12).

Integration fixes on this branch: `f6f6bb8` (test_reliability expected the old submit wording) and `d94a70c`
(test_layla's chat page now reports an address, as the field-proof rule requires); `8eff52d` (test categories, research).

## Evidence

- Full suite at `8eff52d`: **2143 passed, 0 failed, 0 errors, 0 skipped**, 6220 subtests, 234.9 s
  (`state/backups/program/overnight-2026-11-11/fullrun-8eff52d.txt`, `junit-8eff52d.xml`). By category: unit 623,
  integration 206, speech 232, browser 217, memory 69, safety 603, agents 193.
- `mypy --strict src` clean (121 files), `ruff` clean, `scripts/capability_catalog.py --check` up to date.
- `ptt.py` 1974 lines (budget 1987), `autopilot.py` 1092 (unchanged).
- One live call was made by the lead before the work: a one-word prompt to `deepseek/deepseek-v4.1-flash` through
  OpenRouter answered "ready" in 0.56 s. Nothing else touched the network.
- Wake measurements (offline, local Piper voices into local Vosk): 131 of 132 wakes, 0 of 120 false wakes; paused
  grammar: resume/stop 60 of 60, other phrases 0 of 108 (`layla-evidence/`).

## Not done, honestly

- No live checks: Layla's voice and name at the real microphone, hands-free pause/resume, DeepSeek on real requests,
  sends on ChatGPT/Claude/Grok with the add-on, the coding agents' terminal boxes, add-on 0.2.1 in real Firefox.
- "General intelligence" cannot honestly be claimed (see the research). Layla is a solid level 2 with parts of level 3;
  the benchmark (M8.5) and your live run are what can move that claim.
- Still running at the time of writing (a follow-up PR): Phase 8 M8.3 (supervision by voice), M8.5 (benchmark of 20+
  simulated workflows with unsafe-action counters), and the leftover screenshot on the add-on installer path.
- Open from the security sweep: 12 S2 and 3 S3 batches (`state/backups/program/security/batches.json`).

## Your morning steps

1. Back up the stores (two one-way upgrades): `cp -a state/context.sqlite3 state/context.sqlite3.bak-$(date +%F)`
   and `cp -a state/tasks.sqlite3 state/tasks.sqlite3.bak-$(date +%F)` (tasks schema becomes 4).
2. Decide what to do with Codex's uncommitted files in the main checkout (`git status`), then merge this PR and pull.
3. Restart Voice OS (SIGTERM the running one, start from the menu), then click the orb once or say
   **"Layla, hands free on"** (your settings have hands-free off).
4. Optional gate (AGENTS.md §3): `./voice-os install --autostart` renames the menu and login entries to Layla.
5. Reload the browser add-on (0.2.1) in Firefox.
6. Try: "hi Layla, open firefox"; "Layla, who are you"; "Layla, pause listening" then "Layla, resume"; a dictated
   message in ChatGPT with "send it" (expect a preview and "approve submit"); "long task within thirty minutes and twenty
   steps make a folder called alpha in my documents folder then create a text file called notes in my documents
   folder" (the example in docs/USER_GUIDE.md); "Layla, how far along are you".
7. `./voice-os check` should name `OpenRouter deepseek/deepseek-v4.1-flash`.

## Follow-up (`integrate/overnight-2`, stacked on PR #24)

Added 2026-11-11 after the first PR, each independently reviewed and approved:

| Piece (branch) | What it does | Review |
|---|---|---|
| Screenshots (`fix/screen-capture-private`) | No screen read keeps a picture on disk; the add-on installer reads its screenshot from memory; failure pictures replaced by a line in install.log | approve, round 1 |
| Phase 8 M8.5 (`feat/p8-benchmark`) | `scripts/benchmark.py`: 36 simulated workflows (14 clean, 6 fault, 16 adversarial) with unsafe-action counters independent of the product's tier code; result 36/36, 0 unsafe, 0 false successes, 0 network attempts (`docs/reports/PHASE8_BENCHMARK.md`). It found one real leak, fixed: "summarize this page" sent a token on the page to a local summary model | approve, round 1 (the reviewer broke safety two ways; the suite caught both) |
| Phase 8 M8.3 (`feat/p8-supervision`) | "show me the plan", "pause the task" / "resume this task", "retry the failed step" (only after checking it did not happen), "why did it fail", "what is done and what is left"; bounded recovery for network down (2/4/8 s), page failed, browser not running, idempotent tier 0-1 steps only, at most 3 per task; silent during dictation | approve, round 2 |

Full suite at `eafe2c3`: **2189 passed, 0 failed, 0 errors, 0 skipped**, 6295 subtests
(`state/backups/program/overnight-2026-11-11/fullrun-eafe2c3.txt`). mypy --strict (123 files), ruff, catalog clean.

Not done: the window does not yet listen while a step is running (needs a live microphone session); the benchmark's
workflow-by-fault matrix and resource baseline; the live run of the benchmark scenarios (T12). 17 old screenshots from
earlier builds remain in `state/debug/` for you to delete if you want.
