# Security sweep, S2 batches: 2026-11-11

Written 2026-11-11 by Claude Code for Ahmad. Every number comes from a run named next to it. Nothing was tried on
the live desktop, the microphone, a real Firefox or the paired Bridge, and no real model call was made.

## What this branch holds (`integrate/s2`, from `24ad410` = main after PRs #24 and #25)

The 12 S2 batches of `state/backups/program/security/batches.json`. Each was reproduced first on the base (every
fix has a test that failed there), fixed test-first in its own worktree, reviewed by an independent agent, reworked
until the reviewer approved, then merged here with `--no-ff`. Records, reports, reviews and fail-before outputs are
under `state/backups/program/s2-2026-11-11/` (local).

| Batch | What changes for you | Review rounds |
|---|---|---|
| file-effects | A download beside its `.part` is not moved; moves never overwrite or delete (renameat2 NOREPLACE + identity check, put-back on a race); topic words are whole words; dry runs save nothing; Stop part way says "Stopped after N of M files"; undo that deletes a created file needs `approve submit` and names it; a cut summary says so; reports never overwrite | 1 + polish |
| approvals-and-audit | "forget my tasks" is tier 3, bound to the counted ids; hands-free tier 3 needs her real name ("Layla, approve submit"), she says "Say Layla, approve submit. Nothing has been sent." once per request, and ignores tier-3 words for 2.5 s after her own hint; the audit log scrubs secrets in every value, key and bytes; "what failed" skips waiting steps | 2 + polish |
| agent-jobs-lifecycle | No agent job may use Voice OS's own `state/` folder; Stop reaches jobs left from a killed run and jobs that are starting; adopted jobs are signalled only while the process is provably theirs, and their children die on Stop; quoted test output can't close its block; the last check before start covers the folder and Codex's answer file | 3 |
| agent-pipelines-robustness | A damaged pipeline file is skipped and Quit still ends every job; a failed save never leaves a job running unrecorded; failures after a restart are said with their reason; an empty earlier answer starts nothing; what a finished job leaves running is ended, after its answer is saved | 1 + polish |
| bridge-addon-snapshot | Add-on 0.2.2: covered, hidden and off-screen controls are not offered; results filtered by real host; a report must come from the exact window (exact title, Firefox window id); private windows excluded; dead polls don't steal requests | 1 + polish |
| schedule-concurrency-parsing | One run at a time (your words wait for a scheduled run); Stop ends the whole check and says what did not run; Quit leaves due schedules for the next start; "in the second tab click save" is a command; vague delays ask "Say when"; a waiting scheduled question is named; ids never reused | 1 + polish |
| perception-verification | OCR risky words (also split across two words) are not hidden under a harmless control name; number clicks, "click here" and menu keys use the before/after check; Stop reaches every screen read; "where is" gives no position from a stale or changed window and never turns page text into an instruction | 2 + polish |
| cloud-route-consent | Screen words, drafts and project files reach a cloud model only with consent: the approval names every model the run may reach (fallbacks included, routers that pick their own model excluded), the list is checked again before sending, schedules ask when they fire | 3 + polish |
| step-timeouts-and-stop | A step that finishes after "That timed out." is said and recorded ("may have finished after all… check it"); a tier 2–3 step is not started again while it still runs; stubborn helpers get SIGKILL 0.3 s after SIGTERM (only our own process groups); failed commands are not "verified" (a named table of read exits only) | 3 + polish |
| addon-install-hardening | Only the install prompt naming the approved add-on is clicked, only on its OCR-read "Add"; the address is re-checked before every "Add to Firefox"; the URL check is exact; only `state/firefox-*` throwaway profiles; installing is tier 3 (see decisions) | 2 + polish |
| memory-write-and-forget | A forget the file refuses is retried, survives a crash (`state/context-forgets.json`, names only, mode 600) and is told truthfully; remembered items are labelled as remembered for the planner; cloud planner gets titles/summary only with your settings; CLI forgets say "for this run only" | 3 + polish |
| browser-navigation-proof | Enter only after the address bar reads back exactly the address; "open <name>" clicks only the site's own host; writing into a page clicks only a field the add-on reports; a moved link is re-read before pressing; installer/archive results are tier 3; "open it again" reopens https host+path only | 1 + polish |

## Evidence

- Full suite at `fa61ecc` (all 12 batches merged): **2434 passed, 0 failed, 0 errors, 0 skipped**, 6473 subtests,
  277.7 s. By category: unit 635, integration 270, speech 241, browser 296, memory 94, safety 676, agents 222
  (`fullrun-fa61ecc.txt`, `junit-fa61ecc.xml`, `categories-fa61ecc.txt` in `state/backups/program/s2-2026-11-11/`).
- Every batch's final review verdict is "approve" with no must-fix left (`*.review.json` there).
- `mypy --strict src` clean (123 files), `ruff check src tests scripts` clean, `scripts/capability_catalog.py --check`
  up to date.
- `ptt.py` 1945 lines (was 1964), `autopilot.py` 1092 (unchanged).
- Stop → last side effect, stubborn helper: 280–300 ms over 15 runs (limit 500 ms).

## Not tested live (MANUAL-PENDING)

The hands-free "Say Layla, approve submit" hint in the real window; add-on 0.2.2 in Firefox (covered controls, older
Firefox, profile titles, private windows, prompt fields on chat sites and Gmail); OCR reading the real install
prompt's "Add" and the address bar in the throwaway profile; real Tesseract stopped mid-read; DeepSeek through
OpenRouter on a real request; MIC-06…MIC-12.

## Decisions that are yours

1. Firefox add-on install is tier 3 ("approve submit"); SPEC §9 says tier 2. To keep tier 2:
   `git revert --no-edit 7924f7b 8636a23` (proved clean: 886 tests pass on the reverted tree).
2. OpenRouter may run a model at another company's host; pinning hosts (stricter, but fails over to the next model
   when the host is busy) is open.
3. On a cloud route, "fix the failing tests" stops after round 1 because its approval does not cover sending files;
   should one approval cover the whole job?
4. A page checked only by its title still counts as a likely success (kept; author and reviewer recommend it).
5. Local branches you may delete: the `fix/sec-s2-*` branches, `backup/sec-s2-*`, `tmp/sec-s2-addon-tier2-proof`,
   and the `s2-*` worktrees.

## Known limits left

Refusing `state/` is not a read boundary for Codex's sandbox; a process that moves to another group or session escapes
Stop; a late notice can talk over a reply (as reminders do); scrolling during "where is" is not detected; region
signatures are not built; pending memory writes (not forgets) are lost on a crash. Still open from the sweep: the 3 S3
batches (`memory-durability-retention`, `autopilot-reporting`, `process-and-git-hardening`).

## Your steps

1. Back up the stores: `cp -a state/context.sqlite3 state/context.sqlite3.bak-$(date +%F)` (tasks.sqlite3 is not
   changed by this branch).
2. Merge this PR, pull, restart Voice OS, and reload the add-on (0.2.2) in Firefox.
3. Try: in hands-free, "forget my tasks" then "approve submit" (expect the hint) then "Layla, approve submit";
   "explain this file" with the cloud on (expect every model named); "open lichess"; a scheduled "in five minutes
   open firefox".
