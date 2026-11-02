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

### Later the same day: after the voice fixes

`.venv/bin/python scripts/acceptance_auto.py 3`, 10:19, record `state/acceptance/auto-20261101-101921.json`. These fixes were made in between: spoken names in the grammar (c45450f), a lone "ios" before a command wakes (c45450f), "which to vs code" → "switch to vs code" (a6e4f03), and spoken punctuation preferred in free speech (588a2cd).

| Workflow | Voice → plan | Remaining misses |
|---|---|---|
| W1 | **6/6** | — |
| W2 | **5/6** | "s open firefox …": one common sound, never a wake (by design) |
| W3 command | **5/6** | "videos start dictation": same reason |
| W3 dictation punctuation | **10/12** (6 sentences × 2 voices) | "comma" read as "camo" or "karma" with no "comma" among the near readings |
| W4 | **6/6** (was 1/6) | — |
| W5 | **6/6** | — |

Full `scripts/voice_eval.py 3` after a6e4f03: commands 433/444, page 433/444, searches 24/24, sentences 6/6 (was 2/6), topics 60/60.

## 4. The live runs that happened by mistake

At 16:02 and 16:05 UTC two commands that were meant as dry runs ran for real in your Firefox (the `--dry-run` flag bug, fixed in c53feb7). From `state/audit.jsonl`:

- `open firefox and go to github`: `launch_application` verified (Firefox already open), `open_site` verified (title "GitHub — Original profile — Mozilla Firefox").
- `start dictation`: refused, "I could not find a text cursor in Firefox" (nothing typed).
- `open github, find my classroom os repository, and summarize its readme`: `open_site` → `open_own_repository` (ahmaddroobi99/ClassroomOS) → `open_readme` → `summarize_page`, **all four verified**. The summary came from key sentences because no model fits in memory. Its quality was poor: the OCR text of a README has broken sentence ends, so the "sentences" were fragments ("narrated video, and a laboratory. Classroom (the board, …").

These are typed live runs, not voice acceptance. Your Firefox tab was left on the ClassroomOS README. Nothing was clicked, typed or submitted.

## 5. What blocks full acceptance

1. **Microphone steps MIC-06–12 and guide steps 21–40.** Only you can run them.
2. **Repository names in long sentences.** Fixed for names listed in `config/spoken-names.txt` (W4 by voice 6/6). A name that is not listed is still lost.
3. **"comma" in dictation:** now 10/12 synthetic. The rest are readings with no "comma" anywhere among the near alternatives.
4. **A model for real summaries.** Key-sentence summaries of OCR text are weak. A model that fits (or a Claude key) is needed for good page summaries.
5. **Live W3 and W5** need a text field you choose and a Mousepad window. Steps are in `docs/history/NEXT_DEVELOPMENT_STEPS.md`.


## 2026-11-01 15:15 — Brief tests A–E, typed live on the real desktop

`scripts/live_session.py`, one real actor, no microphone. Records: `state/acceptance/live-test-*.json`.

| Test | Result | Steps | Time | Evidence / cause |
|---|---|---|---|---|
| A YouTube, second video, play | **FAIL** (not verified) | open, search verified; result picking not verified; 2 replans | 20 s | A video did play (screenshot). Picking saw no result list, and MPRIS is refused by AppArmor inside VS Code. |
| B VS Code, tests, summary | **PASS** | 4 phrases, approve given | 68 s | 718 passed, explained |
| C folder + text file | **PASS** | 2 | 0.1 s | ~/aios-test/notes.txt on disk |
| D Mousepad explanation | **PASS** after a fix | 2 | 2.4 s | accessibility read-back matched; screenshot |
| E research → summary → file | **FAIL** | search verified; no result opened | 21 s | web results cannot be picked yet; the outcome check reported all three parts not done |

Microphone acceptance (MIC-06–12) is still pending.

## 2026-11-01 19:21 — Test E again, after web results moved to the page Firefox shows

| Test | Result | Steps | Time | Evidence |
|---|---|---|---|---|
| E research → summary → file (autopilot sentence) | **PASS** | 9, all verified; autopilot completed | 38.7 s | Three different results opened and summarized from their page text; `~/Documents/robotics-simulation-summary.txt` holds the three summaries. Record: `state/acceptance/live-test-e13-20261101-192108.json` |

This was a typed live run, not voice acceptance. Runs e3–e12 before it failed, and those failures led to the fixes
listed in TESTLOG.md. Result order on DuckDuckGo changes between searches, and some results open robot checks,
which are never answered. A run can therefore take a replan or end "not done", and when it does it says so.

