# Remaining owner actions

**For Ahmad.** Everything the release still needs from you, in the order that unblocks the most. No agent takes any
of these steps without your explicit word (CLAUDE.md; AGENTS.md §3). Each item says why, how, and what it blocks;
where there is a choice, the recommendation comes first. Status as of 2026-11-21 (`main` `19b68814`); items the
coordinating session settles at the end carry a `@@FINAL` placeholder.

## 1. Run the live sitting (blocks READY FOR RELEASE)

- **Why:** no live check has been run by a person; every safety property is shown only on fakes
  (FINAL_ACCEPTANCE_MATRIX.md; FINAL_SECURITY_REVIEW.md S1–S3).
- **How:** first check that Voice OS was not started from an agent session (after this morning's second reboot, 08:11,
  it runs `unconfined` as pid 3240; FINAL_ACCEPTANCE_MATRIX.md "Before any sitting" step 1) and confirm the build; then:
  1. the safety sitting, rows E1–E6 (HW-4.1–4.4 of `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`), measuring
     Stop-to-last-effect (target under 500 ms);
  2. the microphone sitting, rows A2–A13, with `.venv/bin/python scripts/acceptance_guide.py <steps>` recording your
     answers;
  3. rows B, C, E7 and F as time allows.
- **Record:** your answers in `state/acceptance/` (the guide) and a new `docs/log.d/<date>-acceptance.testlog.md`.
- **Build to test:** @@FINAL:acceptance-build@@.

## 2. The Firefox Bridge (blocks rows D1–D5, 29 capabilities)

- **Choice A (recommended):** enable and pair it: `./voice-os bridge on`, then `./voice-os bridge pair` and paste the
  printed line into the add-on's options page (`__main__.py:188-207`). The window starts the Bridge from
  `state/settings.json` (`panel.py:723-735`); if `./voice-os bridge status` does not show it, restart Voice OS from
  the menu. Then run D1–D5.
- **Choice B:** accept D1–D5 in writing as a known limitation of this release (the browser then works through OCR
  and window titles, with weaker same-title tab identity).

## 3. The effect guard, GATE-3 (blocks the guard line of FINAL_SECURITY_REVIEW.md)

From `docs/verification/2026-11-21/GATE3_REVIEW.md` §6 (local branch `verify/post-consolidation`):

- **A (recommended):** keep #69 open; GATE-3 step 2 resumes in `aios-guard` and meets conditions 1–5 first (log
  entries in new files; a non-blocking observer; observations in their own bounded file; an off switch that can only
  lower the mode; the observe branch wrapped so it can never fail an effect).
- **B:** merge with `MODE = "off"` after condition 1 and a one-line change; observe is switched on later as its own
  decision.
- **C (not recommended):** merge as it stands; observe mode runs live from the next restart with findings 2–4 open.
- Condition 6 is yours in any case: your word to run observe mode in your session for a stated period.
- Taken: @@FINAL:gate3-choice@@.

## 4. Accept or refuse the gate exception (blocks both READY labels)

- **Why:** `scripts/gate.py --committed` over the consolidation (`4336587c..19b68814`) fails `secrets` (the test
  fixture's fake OpenSSH key in imported commit `e691027`; the same fixture was already on `main` through `e1cb6795`)
  and `commits` (`1f68652`, `c9c5fb6`, `e345fba`, `7e9467b` lack the trailer). Fixing either rewrites published
  history, which AGENTS.md forbids. Later gates with a base at or after `19b68814` do not see them.
- **Choice A (recommended):** accept both as a one-time exception, in writing (a line in the release's decision
  record).
- **Choice B:** refuse; the release then stays NOT READY until history is rewritten, which needs its own decision.
- Taken: @@FINAL:S18@@.

## 5. Decisions taken overnight that wait for your confirmation

- RC1's: I-3's raised tiers for close, quit, exit and save; I-5 typing task commands while dictating; I-9's scope;
  the effect declarations (a desktop setting as `spawn` + `file_write`); the editor-setting guard
  ([RC1_REPORT.md §6](RC1_REPORT.md); `docs/log.d/2026-11-18-aios-general-os.decisions.md` item 12).
- GATE-2's: the words BC-8 to BC-12, consent and settings entries 60, 73, 74/98, 86, 87, L-1; undo and schedules
  entries 51, 70, 71, L-6; the C2 contract entries; the open policy I-2
  ([GATE2_FINAL_VERIFICATION.md §8](GATE2_FINAL_VERIFICATION.md)).

## 6. Hardware and machine

- **Removable microphone (row A6):** plug in a USB microphone or headset for the disconnect check, or accept A6 as
  not tested.
- **Memory headroom:** 7.4 GiB RAM; during the `19b68814` suite available memory fell to 325 MiB and swap grew to
  8.3 GiB (`STABILITY_REPORT.md`). Run long test jobs when Voice OS is idle. The local model (`qwen3:4b`, about
  3.6 GiB) does not fit beside the browser: keep the cloud chain (recommended), or choose a smaller local model in
  `config/local-model.txt`.
- **Hands-free:** off in `state/settings.json`; turn it on for rows A4–A5 and choose its setting afterwards.

## 7. Repository housekeeping (each needs your word)

| Item | Why | How | Recommendation |
|---|---|---|---|
| Merge `docs/final-aios` (this documentation) | the FINAL_ documents and the inventory reach `main` | after the coordinating session fills the placeholders; a docs-only merge | merge after the placeholders are filled |
| Push the local archive tags | the 2026-11-21 certification (R9) found seven new `archive/wt-*` tags only in the local clone; `git tag -l 'archive/*'` lists 12 locally on 2026-11-21 (which of them are on `origin` was not checked: no network) | `git ls-remote --tags origin 'archive/*'`, then `git push origin <tag> …` for the missing ones | push (they preserve uncommitted work of removed worktrees, including the frozen refactor `archive/wt-aios-refactor-2026-11-20`) |
| Worktree clean-up | 133 worktrees, about 17 GiB | `docs/verification/2026-11-21/WORKTREE_CLEANUP_PLAN.md` steps 2–3 | follow the plan after the release decision |
| Fold `docs/status.d/` into `docs/STATUS.md` | STATUS.md last updated 2026-11-09; 30+ batch files | integrator `scripts/gate.py --integrator --collect` | another branch is refreshing it; merge that |
| The F2 fix batch | read-back clipboard operations outside the gateway (F1 is fixed by `da844438` on `chore/finish-2026-11-21`, which goes to `main` with that branch) | a small batch with tests | approve after the GATE-3 choice |
| Correct the stale claims | FINAL_ARCHITECTURE.md §15 (ARCHITECTURE.md's shared `autopilot.json`, the `taskstore` trim comment, the undo evidence text, the RC1 "approved folder" wording) | a small docs-and-comments batch; the undo check (`filejournal.verified_back`) may want a code fix with a test | approve as one batch |
| The WS10 package move | deferred in this release | FINAL_ARCHITECTURE.md §14.3: after the guard is certified, extract shared pieces first, then move leaf-most first | confirm the deferral and the order |

## 8. After the sitting

- Every FAIL becomes an issue with its steps.
- Undo any setting a step changed (rows F2–F3 undo their own changes).
- The coordinating session then fills the recommendation in [FINAL_RELEASE_READINESS.md](FINAL_RELEASE_READINESS.md)
  by its rule: @@FINAL:recommendation@@.
