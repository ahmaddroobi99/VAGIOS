# Acceptance report

**Date:** 2026-11-01. **Branch:** `feat/aios-roadmap-2026-11-01`. This report keeps three kinds of evidence apart. Only the first counts as acceptance:

1. **Human acceptance:** you spoke into the microphone and confirmed the result.
2. **Live, typed:** a phrase typed with `voice-os run` acted on the real desktop. No microphone was involved.
3. **Automated:** synthetic Piper voices decoded by Vosk, and a fake desktop, with nothing touched.

## 1. The acceptance framework

- `scripts/acceptance_guide.py` is entirely human-driven. It prints what to say, you speak to the Voice OS window, it shows what was logged, and **your answer** marks a step. It never opens the microphone, presses a key or touches a window, so none of its steps can be run automatically.
- New: `scripts/acceptance_auto.py` covers what can be automated for the five workflows below: speech recognition (synthetic), the wake check, step splitting, parsing, dictation punctuation, and a dry run of the whole actor path. Its JSON records are in `state/acceptance/auto-*.json`.

## 2. Human acceptance status (unchanged today)

| Step | Status |
|---|---|
| MIC-01 What can I say | **PASS, confirmed by Ahmad** 2026-10-31 (the long help then; the short overview is new and unconfirmed) |
| MIC-02 Open an app, MIC-03 Open a site, MIC-04 Scroll, MIC-05 Dictate | **PASS, confirmed by Ahmad** 2026-10-31 |
| MIC-06 Stop during several steps … MIC-12 Restart and history | **MANUAL-PENDING** |
| Guide steps 21–40 (dictation in Firefox and VS Code, focus change, forms, GitHub signed in, YouTube and Stop, …) | **MANUAL-PENDING** |

To run them: `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`.

## 3. The five workflows

Automated run: `.venv/bin/python scripts/acceptance_auto.py 3`, 2026-11-01 09:37 (both Piper voices, 3 samples each, so 6 per workflow). Record: `state/acceptance/auto-20261101-093721.json`.

| Workflow | Voice → plan (synthetic) | Dry run through the actor (fake desktop) | Live, typed | Human |
|---|---|---|---|---|
| **W1** "AIOS, what can I say?" | 5/6: wake, help. Miss: "is what can i say" (one name-like sound never wakes, by design) | short overview; nothing started | not run (it would speak aloud) | MIC-01 confirmed for the old long help |
| **W2** "AIOS, open Firefox and go to GitHub." | 6/6 → `open_app`, `open_site` | `launch_application`, `open_site`; all records `dry_run`; 0 programs started | **ran for real 16:02 UTC** (see §4): Firefox open, GitHub open, both verified | MIC-02/03 confirmed separately |
| **W3** "AIOS, start dictation." + dictated words | command 6/6 (was 0/4 before today's grammar fix). Punctuation: "Hello world period" → "Hello world." 2/2; "… comma …" heard as "come up" / "karma" 0/2 | `start_writing` planned | not run (needs a text field you choose) | MIC-05 confirmed |
| **W4** "AIOS, open GitHub, find my classroom os repository, and summarize its read me." | 1/6. The steps split correctly in 6/6 (`open_site`, `open_own_repository`, `open_readme`, `summarize_page`), but "classroom" is not in the small model's grammar and was heard as "[unk]" or "make last resume" | 4 steps planned, all `dry_run` | **ran for real 16:05 UTC** (see §4): all four steps verified | MANUAL-PENDING (step 26) |
| **W5** "AIOS, open a text editor and write a summary of my current project." | 5/6 → `open_app`, `project_summary`. Miss: one name-like sound ("s") | `launch_application`, `project_summary`, all `dry_run` | not run live; on a fake desktop with real git: file saved (mode 600), opened, verified by bytes and title (`tests/test_projectreport.py`) | MANUAL-PENDING |

## 4. The live runs that happened by mistake

At 16:02 and 16:05 UTC two commands that were meant as dry runs ran for real in your Firefox (the `--dry-run` flag bug, fixed in c53feb7). From `state/audit.jsonl`:

- `open firefox and go to github`: `launch_application` verified (Firefox already open), `open_site` verified (title "GitHub — Original profile — Mozilla Firefox").
- `start dictation`: refused, "I could not find a text cursor in Firefox" (nothing typed).
- `open github, find my classroom os repository, and summarize its readme`: `open_site` → `open_own_repository` (ahmaddroobi99/ClassroomOS) → `open_readme` → `summarize_page`, **all four verified**. The summary came from key sentences because no model fits in memory. Its quality was poor: the OCR text of a README has broken sentence ends, so the "sentences" were fragments ("narrated video, and a laboratory. Classroom (the board, …").

These are typed live runs, not voice acceptance. Your Firefox tab was left on the ClassroomOS README. Nothing was clicked, typed or submitted.

## 5. What blocks full acceptance

1. **Microphone steps MIC-06–12 and guide steps 21–40.** Only you can run them.
2. **Repository names in long sentences.** The small Vosk model lacks "classroom". Proposed fix: a spoken-names list in config so that "find my <name> repository" phrases enter the grammar.
3. **"comma" in dictation** is misheard by the small model with both synthetic voices. "period" and "question mark" work.
4. **A model for real summaries.** Key-sentence summaries of OCR text are weak. A model that fits (or a Claude key) is needed for good page summaries.
5. **Live W3 and W5** need a text field you choose and a Mousepad window. Steps are in `docs/NEXT_DEVELOPMENT_STEPS.md`.
