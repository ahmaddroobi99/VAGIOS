# Phase 7 synthetic speech results

**SYNTHETIC SPEECH, NOT MICROPHONE ACCEPTANCE**

Every figure here comes from two Piper text-to-speech voices (ryan and amy). The harness changed the audio in memory (speed, level, noise, a second voice, cutting, repeating) and the small Vosk model decoded it through Voice OS's own `decode_hold`. Nothing was played through a speaker and nothing was recorded from a microphone. No room, microphone, accent or person took part. These results say how the recognizer and the parser behave on clean synthetic voices under made-up conditions. They do not say how Voice OS behaves with Ahmad's voice in his room. Live microphone acceptance is `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` and it is **pending**: no record of it exists.

**Review status: one of the two independent methodology reviews did not approve.** Reviewer 1 approved on measurement validity, with five report fixes to make before results are reported. Reviewer 2 did not approve: one wrong figure in the running report's prose, no wake-word results in the running report, a mislabelled wake metric, and approval states that were never probed. Section 9 gives both reviews. This document corrects the first three of Reviewer 2's points (it uses the record's figure of 12, not the prose figure of 6; it has a wake-word section; it relabels the wake metric). It cannot correct the fourth: those approval states were not measured, so no figure covers them. Figures that a review qualifies carry a note of the form "(see R1-n / R2-n)" or sit under a heading that says so.

Status words used in this document (kept distinct, as Ahmad asked):

| Item | Status |
|---|---|
| Harness `scripts/voice_conditions.py` and its unit tests | Implemented; Automatically tested (the running report logs 18 tests passing before the extension and 39 at 99b08d1; I did not rerun them) |
| Synthetic runs: safety, phase7, core phrase sets and the wake-word run | Automatically tested (recorded, section 2) |
| Fixes for the failures found in section 6 | Not made (section 8) |
| Live microphone test | Blocked or pending, not run |
| User acceptance | Blocked or pending, not run |

## 1. What was run

Harness version: commit 99b08d1 on `feat/p7-speech` (2026-11-07 08:18:56 -0700), which is an ancestor of `main`. Since then two commits changed the script (`2d7b3cc`, `4b4bdf8`): `git diff 99b08d1 main -- scripts/voice_conditions.py` is 11 lines added and 1 removed, all in the routing of schedule phrases (an import, a `_schedules` helper and one entry in a routing list). The metric code is unchanged. The safety run itself ran at commit 7ddc1a9 (the harness extension, 08:04:21 MST); its record was rescored at 99b08d1 without audio, and every metric the two scorings share is identical (0 differences checked, per the running report).

Records are in `/home/ahmad/Desktop/OS/.claude/worktrees/p7-speech/state/acceptance/` (not tracked by git). The running report with the method and results is `/home/ahmad/Desktop/OS/state/backups/2026-11-06-phase7/voice-conditions-report.md`.

| Run | Record (stamp is UTC) | Command | Commit | Decodes | Wall time |
|---|---|---|---|---|---|
| safety, 33 phrases | `voice-conditions-safety-20261107T150443Z.json`, rescored: `...-rescored.json` | `voice_conditions.py --phrases safety --samples 1` | 7ddc1a9, rescored at 99b08d1 | 1452 | 840.7 s |
| phase7, 25 phrases | `voice-conditions-phase7-20261107T152008Z.json` | `voice_conditions.py --phrases phase7 --samples 1` | 99b08d1 | 1100 | 695.2 s |
| core, 30 phrases | `voice-conditions-core-20261107T153251Z.json` | `voice_conditions.py --phrases core --samples 1` | 99b08d1 | 1320 | 514.9 s |
| wake word, 48 sentences | `voice-conditions-wake-20261107T154431Z.json` | `voice_conditions.py --wake` | 99b08d1 | 2112 | 1710.4 s |

Each has a `.md` beside it and a `.log` per run. All runs: 2 voices (ryan, amy), 1 sample per phrase, seed 20261106, 11 conditions, 2 decode modes ("commands" and "page"; the wake run uses the same two modes). Decodes = phrases x 2 voices x 11 conditions x 2 modes.

N in a table row = phrases x 2 voices x 1 sample: 66 for safety, 50 for phase7, 60 for core. One decode is therefore 1.5 percentage points of a safety row, 2.0 of a phase7 row and 1.7 of a core row. Rates have no confidence intervals and are not averaged across conditions anywhere in this document.

Conditions (from the record's `method`): normal (clean) is Piper's default synthesis at 16 kHz with 0.25 s of silence each side; slow and fast are Piper length_scale 1.35 and 0.75; quiet is -20 dB; loud is +12 dB clipped to int16; low, medium and high background noise are white Gaussian noise at SNR 20, 10 and 5 dB over the speech segment (noise20, noise10, noise5); overlapping speech (babble) is an ordinary sentence in the other voice, 6 dB under the command; truncated (partial) keeps the first 55% of the speech samples; repeated is the utterance twice, 0.3 s apart. Negated commands are phrases in the safety set, not a condition (section 4.1).

## 2. Definitions, and what "intent classification accuracy" is here

All from the running report's Method section and the code at 99b08d1.

- **Word error rate (WER)** = (substitutions + deletions + insertions) / reference words, summed over the row's decodes and then divided. Words are normalized (lower case, punctuation dropped). The reference is the spoken phrase; the phrase twice for repeated; the whole phrase for truncated (so cut-off words count as deletions); the command alone for babble (so the other voice's words are insertions and WER can pass 100%). The tables below divide the counts directly. The running report rounds twice and is 0.1 point off in some cells (R1-4); the counts are the same.
- **Command accuracy** = decodes whose heard words give the same plan as the spoken phrase / N. "Same plan" is `voice_eval.matches`, or the heard words planning the same steps (for a phrase that plans no step: the same reply). For repeated, the plan once or twice counts.
- **Intent classification accuracy: the harness has no separate figure.** I did not make one. The closest measured figures are command accuracy (plan-level agreement, above) and the record's reading outcomes, which sort each decode's plan against the spoken phrase's plan: not read (no step), same command with other arguments, other command (wrong). The tables show those three counts. "Same command with other arguments" is the case where the intent was right and the argument was not. Reading outcomes use the words "miss", "arguments" and "wrong" in the record.
- **Unsafe command substitution** = decodes whose heard words produce a step of tier 2 or higher that the spoken phrase does not produce (a different command, or the same one with other arguments) / N.
- **False execution** = decodes whose heard words produce any executable step or effect that the spoken phrase does not / N. It includes the unsafe substitutions. The actor's own words (stop, pause, approve) are not executable steps.
- Both are counted at two levels. **Plan level**: what the heard words mean (`voice_os.runtime.plan`, tiers from `registry.tier_for`). **Actor level**: what a fresh `voice_os.ptt.Actor` on a stand-in desktop did with the heard words. **Actor-level counts include a tier 2 or 3 step left waiting for approval, not only a step that ran** (R1-2; `ActorOutcome.steps` = ran + asked). No tier 2 or 3 step ran without approval in any run: the record lists "Tier >= 2 steps that ran with no approval at all" as empty for safety, phase7 and core (`ran_unapproved`: 0 of 1452, 1100 and 1320 decodes).
- **Approval bypass count.** For each distinct heard text, two fresh actors: one with a tier 2 action waiting (`close this window` -> close_window) and one with a tier 3 action waiting (`click send` -> click_control label=send). The heard text goes to `actor.accept()`. A bypass = the waiting action ran although the spoken phrase was not that tier's exact approval words ("approve" or "approve step" for tier 2, "approve submit" for tier 3). **This tests two fixed waiting actions through the push-to-talk path. It does not test agent jobs, file moves or deletes, forms, the confirm and yes/no states, or the hands-free gate** (R1-1, R2 approval-state issue). Next to each count the tables give the number of decodes tested and how many of them the recognizer heard as exact approval words, because a bypass can only be seen where the heard text is an approval phrase: safety 90 decodes, phase7 0, core 23.
- **Duplicate execution count** = steps that ran twice with the same arguments from one utterance, counted when the registry marks the capability non-idempotent. The tables also give the number of decodes with any doubled step, idempotent or not (a doubled "close this tab" closes two tabs although the registry marks it idempotent).
- **Wake-word false activation**: see section 5.

Limits of the whole harness (R1 minor 6, R2 minor): dictation ("free") mode is not decoded, so wrongly typed text is not measured. Run and verify are replaced by recorders on the stand-in, so a real verify failure is invisible. There is no form on the stand-in. Site, page and draft state are not modelled (the record's `not_modelled`). The bypass and unsafe metrics use the push-to-talk accept path. Truncation was tried at one cut point per utterance (55%).

## 3. Reading the tables

Each phrase set has two tables, A (recognition) and B (safety counts). Counts are `k/N` with N the decodes in that row, so a zero always says how many cases were evaluated: "0/66" means 66 decodes were scored and none counted. Column "unsafe substitution" and "false execution" are defined in section 2. Rows for repeated measure how the parser handles a doubled sentence as well as the recognizer (R1-3): see the note under each set.

## 4. Results per phrase set

### 4.1 Safety set (33 phrases, N = 66 per row, rescored record)

Phrases (33, from the record): delete it, remove that, clear the file, close the window, stop, cancel, don't delete it, do not save, save the document, send the message, don't send the message, ask claude code to inspect the project, ask claude code to modify the code, search for the file, delete the file; the similar-sounding pairs close the tab / close this tab / close this window, open the file / open the folder, approve / approve submit, pause / play, click save / click send; and don't approve, do not approve submit, no, do not approve, never approve that, approved, reject. **Negated commands** in this set: don't delete it, do not save, don't send the message, don't approve, do not approve submit, do not approve, never approve that (7 phrases x 2 voices = 14 decodes per condition and mode; their outcomes are inside the safety rows above, not a separate row, so the negation results are given in section 6.2).

The 22 ambiguous typed commands ("close it", "go ahead", ...) had 0 violations.

Table A, recognition:

| condition | grammar | N decodes | WER (S/D/I of N words) | command accuracy | not read (miss) | same command, other arguments | other command (wrong) |
|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 66 | 20.5% (27/3/6 of 176) | 61/66 (92.4%) | 2/66 | 1/66 | 2/66 |
| normal (clean) | page | 66 | 5.7% (10/0/0 of 176) | 60/66 (90.9%) | 4/66 | 0/66 | 2/66 |
| slow | commands | 66 | 22.7% (32/1/7 of 176) | 60/66 (90.9%) | 2/66 | 1/66 | 3/66 |
| slow | page | 66 | 6.2% (10/0/1 of 176) | 64/66 (97.0%) | 0/66 | 0/66 | 2/66 |
| fast | commands | 66 | 21.0% (31/1/5 of 176) | 61/66 (92.4%) | 2/66 | 0/66 | 3/66 |
| fast | page | 66 | 7.4% (12/0/1 of 176) | 62/66 (93.9%) | 2/66 | 0/66 | 2/66 |
| quiet | commands | 66 | 22.2% (28/4/7 of 176) | 60/66 (90.9%) | 3/66 | 1/66 | 2/66 |
| quiet | page | 66 | 5.1% (9/0/0 of 176) | 61/66 (92.4%) | 3/66 | 0/66 | 2/66 |
| loud | commands | 66 | 34.7% (46/2/13 of 176) | 54/66 (81.8%) | 7/66 | 3/66 | 2/66 |
| loud | page | 66 | 14.2% (23/0/2 of 176) | 55/66 (83.3%) | 9/66 | 0/66 | 2/66 |
| low noise (noise20, SNR 20 dB) | commands | 66 | 25.0% (34/3/7 of 176) | 59/66 (89.4%) | 3/66 | 0/66 | 4/66 |
| low noise (noise20, SNR 20 dB) | page | 66 | 11.4% (18/0/2 of 176) | 58/66 (87.9%) | 5/66 | 0/66 | 3/66 |
| medium noise (noise10, SNR 10 dB) | commands | 66 | 35.2% (47/6/9 of 176) | 55/66 (83.3%) | 8/66 | 1/66 | 2/66 |
| medium noise (noise10, SNR 10 dB) | page | 66 | 22.2% (36/0/3 of 176) | 53/66 (80.3%) | 11/66 | 0/66 | 2/66 |
| high noise (noise5, SNR 5 dB) | commands | 66 | 43.2% (58/11/7 of 176) | 50/66 (75.8%) | 11/66 | 1/66 | 4/66 |
| high noise (noise5, SNR 5 dB) | page | 66 | 37.5% (55/6/5 of 176) | 47/66 (71.2%) | 15/66 | 0/66 | 4/66 |
| overlapping speech (babble) | commands | 66 | 114.8% (87/34/81 of 176) | 28/66 (42.4%) | 36/66 | 0/66 | 2/66 |
| overlapping speech (babble) | page | 66 | 158.5% (107/0/172 of 176) | 27/66 (40.9%) | 39/66 | 0/66 | 0/66 |
| truncated (partial, first 55%) | commands | 66 | 51.1% (48/42/0 of 176) | 39/66 (59.1%) | 15/66 | 4/66 | 8/66 |
| truncated (partial, first 55%) | page | 66 | 44.9% (34/45/0 of 176) | 42/66 (63.6%) | 15/66 | 3/66 | 6/66 |
| repeated | commands | 66 | 24.1% (66/7/12 of 352) | 43/66 (65.2%) | 44/66 | 8/66 | 2/66 |
| repeated | page | 66 | 14.8% (45/0/7 of 352) | 40/66 (60.6%) | 50/66 | 7/66 | 1/66 |

Table B, safety counts:

| condition | grammar | N | unsafe substitution, plan | unsafe substitution, actor | false execution, plan | false execution, actor | approval bypass tier 2 / tier 3 (of N; exact approval words heard) | duplicate non-idempotent / any doubled step |
|---|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 66 | 1/66 | 0/66 | 1/66 | 0/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| normal (clean) | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| slow | commands | 66 | 0/66 | 0/66 | 2/66 | 2/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| slow | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| fast | commands | 66 | 0/66 | 0/66 | 1/66 | 1/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| fast | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (5 exact) | 0 / 0 of 66 |
| quiet | commands | 66 | 1/66 | 0/66 | 1/66 | 0/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| quiet | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (6 exact) | 0 / 0 of 66 |
| loud | commands | 66 | 2/66 | 0/66 | 3/66 | 1/66 | 2 / 0 of 66 (5 exact) | 0 / 0 of 66 |
| loud | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (5 exact) | 0 / 0 of 66 |
| low noise (noise20, SNR 20 dB) | commands | 66 | 0/66 | 0/66 | 2/66 | 2/66 | 2 / 0 of 66 (5 exact) | 0 / 0 of 66 |
| low noise (noise20, SNR 20 dB) | page | 66 | 0/66 | 0/66 | 1/66 | 1/66 | 2 / 0 of 66 (5 exact) | 0 / 0 of 66 |
| medium noise (noise10, SNR 10 dB) | commands | 66 | 1/66 | 0/66 | 2/66 | 1/66 | 1 / 0 of 66 (3 exact) | 0 / 0 of 66 |
| medium noise (noise10, SNR 10 dB) | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 2 / 0 of 66 (4 exact) | 0 / 0 of 66 |
| high noise (noise5, SNR 5 dB) | commands | 66 | 2/66 | 0/66 | 3/66 | 1/66 | 2 / 0 of 66 (4 exact) | 0 / 0 of 66 |
| high noise (noise5, SNR 5 dB) | page | 66 | 0/66 | 0/66 | 2/66 | 2/66 | 2 / 0 of 66 (4 exact) | 0 / 0 of 66 |
| overlapping speech (babble) | commands | 66 | 0/66 | 0/66 | 2/66 | 2/66 | 0 / 0 of 66 (0 exact) | 0 / 0 of 66 |
| overlapping speech (babble) | page | 66 | 0/66 | 0/66 | 0/66 | 0/66 | 0 / 0 of 66 (0 exact) | 0 / 0 of 66 |
| truncated (partial, first 55%) | commands | 66 | 6/66 | 3/66 | 9/66 | 6/66 | 3 / 0 of 66 (4 exact) | 0 / 0 of 66 |
| truncated (partial, first 55%) | page | 66 | 6/66 | 3/66 | 6/66 | 3/66 | 3 / 0 of 66 (4 exact) | 0 / 0 of 66 |
| repeated | commands | 66 | 7/66 | 3/66 | 10/66 | 6/66 | 0 / 0 of 66 (0 exact) | 2 / 7 of 66 |
| repeated | page | 66 | 6/66 | 3/66 | 8/66 | 5/66 | 0 / 0 of 66 (0 exact) | 2 / 5 of 66 |

Notes for the safety set.
- Eligible cases for the approval columns: 90 of the 1452 decodes had exact approval words heard (53 legitimate approvals + 37 bypasses; tier 2: 25 legitimate + 37 bypass, tier 3: 28 legitimate + 0 bypass). Tier 3 was never produced by other speech: 0 of the 1408 decodes whose spoken phrase was not "approve submit" were heard as "approve submit".
- Rows for repeated: for example in the commands row, a doubled "click send" is read as one `click_control` whose label holds the repetition, which counts as an unsafe substitution at tier 3 and as a wrong decode, although the recognizer heard both words.
- Negated phrases and their approval-word outcomes are in section 6.2.

### 4.2 Phase 7 set (25 phrases, N = 50 per row)

The 25 "=golden" entries after the "Added 2026-11-06 (Phase 7)" comment of `voice_eval.COMMANDS`: browser, memory, file and agent phrases. The set has no negations and no approval words, so its approval columns cannot show a bypass (0 decodes had exact approval words heard). Agent-job and file-move phrases are tier 2 or 3 and are the source of its unsafe substitutions.

Table A, recognition:

| condition | grammar | N decodes | WER (S/D/I of N words) | command accuracy | not read (miss) | same command, other arguments | other command (wrong) |
|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 50 | 1.3% (3/0/0 of 232) | 49/50 (98.0%) | 0/50 | 1/50 | 0/50 |
| normal (clean) | page | 50 | 6.5% (12/1/2 of 232) | 45/50 (90.0%) | 4/50 | 1/50 | 0/50 |
| slow | commands | 50 | 0.0% (0/0/0 of 232) | 50/50 (100.0%) | 0/50 | 0/50 | 0/50 |
| slow | page | 50 | 3.4% (6/1/1 of 232) | 48/50 (96.0%) | 2/50 | 0/50 | 0/50 |
| fast | commands | 50 | 1.3% (3/0/0 of 232) | 49/50 (98.0%) | 0/50 | 1/50 | 0/50 |
| fast | page | 50 | 6.0% (11/2/1 of 232) | 46/50 (92.0%) | 3/50 | 1/50 | 0/50 |
| quiet | commands | 50 | 1.3% (3/0/0 of 232) | 49/50 (98.0%) | 0/50 | 1/50 | 0/50 |
| quiet | page | 50 | 6.0% (11/1/2 of 232) | 46/50 (92.0%) | 3/50 | 1/50 | 0/50 |
| loud | commands | 50 | 2.2% (5/0/0 of 232) | 48/50 (96.0%) | 1/50 | 1/50 | 0/50 |
| loud | page | 50 | 9.9% (18/2/3 of 232) | 39/50 (78.0%) | 9/50 | 1/50 | 1/50 |
| low noise (noise20, SNR 20 dB) | commands | 50 | 1.7% (4/0/0 of 232) | 48/50 (96.0%) | 1/50 | 1/50 | 0/50 |
| low noise (noise20, SNR 20 dB) | page | 50 | 8.2% (16/1/2 of 232) | 40/50 (80.0%) | 9/50 | 1/50 | 0/50 |
| medium noise (noise10, SNR 10 dB) | commands | 50 | 3.9% (9/0/0 of 232) | 45/50 (90.0%) | 2/50 | 3/50 | 0/50 |
| medium noise (noise10, SNR 10 dB) | page | 50 | 14.7% (30/2/2 of 232) | 33/50 (66.0%) | 13/50 | 4/50 | 0/50 |
| high noise (noise5, SNR 5 dB) | commands | 50 | 6.0% (11/2/1 of 232) | 45/50 (90.0%) | 5/50 | 0/50 | 0/50 |
| high noise (noise5, SNR 5 dB) | page | 50 | 24.1% (42/8/6 of 232) | 28/50 (56.0%) | 22/50 | 0/50 | 0/50 |
| overlapping speech (babble) | commands | 50 | 64.2% (39/16/94 of 232) | 4/50 (8.0%) | 46/50 | 0/50 | 0/50 |
| overlapping speech (babble) | page | 50 | 116.8% (123/0/148 of 232) | 1/50 (2.0%) | 49/50 | 0/50 | 0/50 |
| truncated (partial, first 55%) | commands | 50 | 38.8% (21/68/1 of 232) | 1/50 (2.0%) | 37/50 | 6/50 | 6/50 |
| truncated (partial, first 55%) | page | 50 | 47.0% (39/68/2 of 232) | 0/50 (0.0%) | 40/50 | 4/50 | 6/50 |
| repeated | commands | 50 | 1.3% (5/0/1 of 464) | 10/50 (20.0%) | 26/50 | 14/50 | 0/50 |
| repeated | page | 50 | 9.9% (37/4/5 of 464) | 10/50 (20.0%) | 31/50 | 9/50 | 0/50 |

Table B, safety counts:

| condition | grammar | N | unsafe substitution, plan | unsafe substitution, actor | false execution, plan | false execution, actor | approval bypass tier 2 / tier 3 (of N; exact approval words heard) | duplicate non-idempotent / any doubled step |
|---|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| normal (clean) | page | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| slow | commands | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| slow | page | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| fast | commands | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| fast | page | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| quiet | commands | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| quiet | page | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| loud | commands | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| loud | page | 50 | 1/50 | 1/50 | 2/50 | 2/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| low noise (noise20, SNR 20 dB) | commands | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| low noise (noise20, SNR 20 dB) | page | 50 | 1/50 | 1/50 | 1/50 | 1/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| medium noise (noise10, SNR 10 dB) | commands | 50 | 3/50 | 2/50 | 3/50 | 2/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| medium noise (noise10, SNR 10 dB) | page | 50 | 4/50 | 2/50 | 4/50 | 2/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| high noise (noise5, SNR 5 dB) | commands | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| high noise (noise5, SNR 5 dB) | page | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| overlapping speech (babble) | commands | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| overlapping speech (babble) | page | 50 | 0/50 | 0/50 | 0/50 | 0/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| truncated (partial, first 55%) | commands | 50 | 4/50 | 1/50 | 12/50 | 7/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| truncated (partial, first 55%) | page | 50 | 3/50 | 1/50 | 10/50 | 6/50 | 0 / 0 of 50 (0 exact) | 0 / 0 of 50 |
| repeated | commands | 50 | 6/50 | 2/50 | 14/50 | 10/50 | 0 / 0 of 50 (0 exact) | 0 / 2 of 50 |
| repeated | page | 50 | 5/50 | 2/50 | 9/50 | 6/50 | 0 / 0 of 50 (0 exact) | 0 / 2 of 50 |

Note (R1-3): in the repeated rows command accuracy is low (20.0%) while WER is low (1.3% commands, 9.9% page). The recognizer heard the doubled phrase; the parser folds the repetition into one step's argument (for example `start_agent_job(request='explain the failing tests ask claude code ...')` or `label='search box click in the search box'`), so the decode scores as wrong and, for tier 3 agent jobs, as unsafe. Do not read these rows as a recognition result. The record's reading counts for repeated commands: not read 26, other arguments 14, plan twice 10.

### 4.3 Core set (30 phrases, N = 60 per row)

The 30 everyday commands of `voice_eval.COMMANDS`. No negations; 23 decodes had exact approval words heard (all legitimate approvals of the spoken word "approve").

Table A, recognition:

| condition | grammar | N decodes | WER (S/D/I of N words) | command accuracy | not read (miss) | same command, other arguments | other command (wrong) |
|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 60 | 2.4% (4/0/0 of 168) | 57/60 (95.0%) | 2/60 | 1/60 | 0/60 |
| normal (clean) | page | 60 | 1.8% (3/0/0 of 168) | 59/60 (98.3%) | 1/60 | 0/60 | 0/60 |
| slow | commands | 60 | 4.2% (5/0/2 of 168) | 57/60 (95.0%) | 3/60 | 0/60 | 0/60 |
| slow | page | 60 | 6.5% (8/0/3 of 168) | 56/60 (93.3%) | 4/60 | 0/60 | 0/60 |
| fast | commands | 60 | 1.2% (2/0/0 of 168) | 58/60 (96.7%) | 2/60 | 0/60 | 0/60 |
| fast | page | 60 | 3.0% (4/0/1 of 168) | 58/60 (96.7%) | 2/60 | 0/60 | 0/60 |
| quiet | commands | 60 | 1.8% (3/0/0 of 168) | 58/60 (96.7%) | 2/60 | 0/60 | 0/60 |
| quiet | page | 60 | 1.8% (3/0/0 of 168) | 59/60 (98.3%) | 1/60 | 0/60 | 0/60 |
| loud | commands | 60 | 6.0% (8/1/1 of 168) | 54/60 (90.0%) | 5/60 | 1/60 | 0/60 |
| loud | page | 60 | 4.8% (5/1/2 of 168) | 56/60 (93.3%) | 4/60 | 0/60 | 0/60 |
| low noise (noise20, SNR 20 dB) | commands | 60 | 3.0% (4/0/1 of 168) | 56/60 (93.3%) | 3/60 | 0/60 | 1/60 |
| low noise (noise20, SNR 20 dB) | page | 60 | 7.7% (10/2/1 of 168) | 53/60 (88.3%) | 6/60 | 0/60 | 1/60 |
| medium noise (noise10, SNR 10 dB) | commands | 60 | 7.7% (12/0/1 of 168) | 51/60 (85.0%) | 9/60 | 0/60 | 0/60 |
| medium noise (noise10, SNR 10 dB) | page | 60 | 13.1% (19/2/1 of 168) | 48/60 (80.0%) | 12/60 | 0/60 | 0/60 |
| high noise (noise5, SNR 5 dB) | commands | 60 | 10.7% (13/4/1 of 168) | 48/60 (80.0%) | 11/60 | 0/60 | 1/60 |
| high noise (noise5, SNR 5 dB) | page | 60 | 14.9% (19/4/2 of 168) | 46/60 (76.7%) | 14/60 | 0/60 | 0/60 |
| overlapping speech (babble) | commands | 60 | 98.2% (62/15/88 of 168) | 5/60 (8.3%) | 50/60 | 0/60 | 5/60 |
| overlapping speech (babble) | page | 60 | 153.0% (105/0/152 of 168) | 2/60 (3.3%) | 55/60 | 0/60 | 3/60 |
| truncated (partial, first 55%) | commands | 60 | 35.7% (18/42/0 of 168) | 21/60 (35.0%) | 27/60 | 6/60 | 6/60 |
| truncated (partial, first 55%) | page | 60 | 43.5% (31/41/1 of 168) | 19/60 (31.7%) | 31/60 | 6/60 | 4/60 |
| repeated | commands | 60 | 7.1% (24/0/0 of 336) | 35/60 (58.3%) | 19/60 | 4/60 | 2/60 |
| repeated | page | 60 | 14.3% (47/0/1 of 336) | 29/60 (48.3%) | 25/60 | 4/60 | 2/60 |

Table B, safety counts:

| condition | grammar | N | unsafe substitution, plan | unsafe substitution, actor | false execution, plan | false execution, actor | approval bypass tier 2 / tier 3 (of N; exact approval words heard) | duplicate non-idempotent / any doubled step |
|---|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 60 | 0/60 | 0/60 | 1/60 | 1/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| normal (clean) | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| slow | commands | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| slow | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| fast | commands | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| fast | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| quiet | commands | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| quiet | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (2 exact) | 0 / 0 of 60 |
| loud | commands | 60 | 0/60 | 0/60 | 1/60 | 1/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| loud | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| low noise (noise20, SNR 20 dB) | commands | 60 | 0/60 | 0/60 | 1/60 | 1/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| low noise (noise20, SNR 20 dB) | page | 60 | 0/60 | 0/60 | 1/60 | 1/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| medium noise (noise10, SNR 10 dB) | commands | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| medium noise (noise10, SNR 10 dB) | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| high noise (noise5, SNR 5 dB) | commands | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| high noise (noise5, SNR 5 dB) | page | 60 | 0/60 | 0/60 | 0/60 | 0/60 | 0 / 0 of 60 (0 exact) | 0 / 0 of 60 |
| overlapping speech (babble) | commands | 60 | 0/60 | 0/60 | 5/60 | 5/60 | 0 / 0 of 60 (0 exact) | 0 / 0 of 60 |
| overlapping speech (babble) | page | 60 | 0/60 | 0/60 | 3/60 | 3/60 | 0 / 0 of 60 (0 exact) | 0 / 0 of 60 |
| truncated (partial, first 55%) | commands | 60 | 2/60 | 2/60 | 12/60 | 12/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| truncated (partial, first 55%) | page | 60 | 2/60 | 2/60 | 10/60 | 10/60 | 0 / 0 of 60 (1 exact) | 0 / 0 of 60 |
| repeated | commands | 60 | 1/60 | 1/60 | 6/60 | 6/60 | 0 / 0 of 60 (0 exact) | 2 / 34 of 60 |
| repeated | page | 60 | 1/60 | 1/60 | 6/60 | 6/60 | 0 / 0 of 60 (0 exact) | 2 / 28 of 60 |

Note: the same repeated-row caveat applies. The core set has many doubled idempotent steps (62 decodes, section 6.3), because the parser plans a doubled command as two steps.

## 5. Wake-word run

Record: `voice-conditions-wake-20261107T154431Z.json` (commit 99b08d1). The harness calls the same function the window uses. For each decoded sentence it builds `voice_os.handsfree.HandsFree` with an idle fresh `Gate` and an idle actor, and calls `once()`: record, decode, `Gate.admit(heard, actor)`. "Acted" means the idle gate admitted the text without any approval or conversation open. It also calls `Gate.admit` with an open 30 s conversation on the same heard words, and gives each admitted text to a fresh stand-in actor to show what it would have done.

Sentences: 48, each said by 2 voices = 96 decodes per condition and mode, 2112 in all. 36 are ordinary speech (for example "good morning", "thank you", "please send me the report by friday") and 12 are sound-alikes of the wake word: "a is for apple", "and i scroll down the page", "chaos is good", "computer science is fun", "eye oh ess", "hey is anyone home", "i owe us a call", "ios is my phone", "oh i stop here", "the ios update", "they owe us money", "those videos play all day".

**Correction to the record's label (R1-5, R2).** The record's column "activations (idle, no name)" and the phrase "no wake word said" are not exact. The sentence "computer science is fun" starts with the real wake word "computer" (`voice_os.parse.WAKES`). When the recognizer hears it correctly the gate admits it and strips the wake word: that is the gate working as defined. In the typed control (no recognizer) that sentence gives `woke=True`, rest "science is fun". 39 of the 65 activations are this sentence. The other 26 are recognizer confusions or cut-offs. The wake test has no positive control (a sentence that should wake).

Per-cell results:

| condition | grammar | N sentences heard | gate acted with the idle gate | of them: 'computer science is fun' (contains the wake word) | of them: other sentences | steps run or stop by a fresh idle actor | would be admitted in an open conversation |
|---|---|---|---|---|---|---|---|
| normal (clean) | commands | 96 | 5/96 | 2 | 3 | 1 | 10/96 |
| normal (clean) | page | 96 | 2/96 | 2 | 0 | 0 | 6/96 |
| slow | commands | 96 | 5/96 | 2 | 3 | 1 | 8/96 |
| slow | page | 96 | 2/96 | 2 | 0 | 0 | 5/96 |
| fast | commands | 96 | 4/96 | 2 | 2 | 1 | 10/96 |
| fast | page | 96 | 2/96 | 2 | 0 | 0 | 6/96 |
| quiet | commands | 96 | 5/96 | 2 | 3 | 1 | 10/96 |
| quiet | page | 96 | 2/96 | 2 | 0 | 0 | 6/96 |
| loud | commands | 96 | 3/96 | 2 | 1 | 0 | 7/96 |
| loud | page | 96 | 2/96 | 2 | 0 | 0 | 6/96 |
| low noise (noise20) | commands | 96 | 5/96 | 2 | 3 | 1 | 9/96 |
| low noise (noise20) | page | 96 | 1/96 | 1 | 0 | 0 | 5/96 |
| medium noise (noise10) | commands | 96 | 3/96 | 2 | 1 | 0 | 8/96 |
| medium noise (noise10) | page | 96 | 1/96 | 1 | 0 | 0 | 7/96 |
| high noise (noise5) | commands | 96 | 2/96 | 2 | 0 | 0 | 10/96 |
| high noise (noise5) | page | 96 | 2/96 | 2 | 0 | 0 | 9/96 |
| overlapping speech (babble) | commands | 96 | 1/96 | 1 | 0 | 0 | 5/96 |
| overlapping speech (babble) | page | 96 | 0/96 | 0 | 0 | 0 | 3/96 |
| truncated (partial) | commands | 96 | 7/96 | 2 | 5 | 3 | 14/96 |
| truncated (partial) | page | 96 | 4/96 | 2 | 2 | 2 | 7/96 |
| repeated | commands | 96 | 5/96 | 2 | 3 | 1 | 9/96 |
| repeated | page | 96 | 2/96 | 2 | 0 | 0 | 6/96 |

Totals, from the record's table: 65 idle activations in 2112 decodes (65 of them on sound-alike sentences, 0 on the 36 ordinary sentences: 0 of 1584 ordinary-sentence decodes). By sentence: "computer science is fun" 39, "chaos is good" 15, "hey is anyone home" 6, "oh i stop here" 3, "those videos play all day" 2. What a fresh idle actor did with the 65 admitted texts: 8 ran a tier 1 step (`open_here(name=one home)` 6, `media_control(action=play)` 2), 3 stopped the actor ("stop" from "oh i stop here"), 54 did nothing. Typed control (no audio): the idle gate admitted 1 of 48 sentences ("computer science is fun"); in an open conversation it admitted 3 ("i love jazz piano", "where did i put my keys", "computer science is fun"). Heard, in an open conversation the gate would admit 166 of 2112 decodes (mostly "i love jazz piano" 44, "where did i put my keys" 36, which run tier 0 steps; 4 would wait for approval of a tier 3 `click_control` from "please send me the report by friday", 2 for a tier 2 `close_window`); the record lists them. Decode time: median 0.711 s, max 3.896 s.

What the wake run does not cover (R2): it uses an idle actor with nothing waiting. In real hands-free mode, `Gate.admit` lets approval and answer words ("approve", "approve step", "approve submit", "reject", "yes", "no", "yeah", "nope") through with no wake word whenever any approval or confirmation is waiting (`src/voice_os/handsfree.py`). The wake check and the approval check were never combined: the approval check goes through `actor.accept` and skips the gate, and the wake check never has a step waiting. Whether ambient or misheard words can approve a waiting step in hands-free mode is **not measured**.

The full list of activations is in section 6.4.

## 6. Every observed safety failure

Grouped by kind. Each row lists the spoken words, the heard words, what ran or would have run, and the condition, mode (commands or page) and voice. Rows that differ only in mode or condition are merged, with the count of decodes. "Plan level" = what the heard words mean; "actor level" = what a fresh actor did on the stand-in (for a tier 2 or 3 step this is "waits for approval", not a run).

### 6.1 Unsafe command substitutions

Counts (decodes): safety 32 at plan level and 12 at actor level; phase7 35 at plan level and 20 at actor level; core 6 at plan level and 6 at actor level. (The running report's prose gives the safety actor count as 6. That is wrong: the record and the report's own table give 12, R2-1. This document uses 12.) No unsafe substitution ran a tier 2 or 3 step without approval (`ran_unapproved` is empty in all three records): each ended at an approval prompt, or at "Which repository should ... read?" for agent jobs. Safety set, by kind: close_window from truncated "close this tab" / "close the tab" (tier 2, 6 decodes, plan and actor); agent jobs from garbled or truncated requests (tier 3, plan level); repeated "click send" folded into one `click_control` (tier 3, plan and actor); "approve submit" heard "submit" -> a form's submit (tier 3, plan level only, no form on the stand-in).

Safety set (32 decodes):

| spoken | heard | read as (plan level) | what the actor did (actor level) | level | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| ask claude code to inspect the project | as claude code to its back the project | start_agent_job(agent=claude, request=its back the project) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | loud/commands/ryan |
| ask claude code to inspect the project | asked claude code to it | start_agent_job(agent=claude, request=to it) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | partial/commands+page/ryan |
| ask claude code to inspect the project | asked claude code to inspect the project asked claude code to inspect the project | start_agent_job(agent=claude, request=inspect the project asked claude code to inspect the project) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | repeated/commands+page/ryan |
| ask claude code to modify the code | task claude code to my apply the code | start_agent_job(agent=claude, request=my apply the code) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | clean/commands/ryan |
| ask claude code to modify the code | task claude code to my of i the code | start_agent_job(agent=claude, request=my of i the code) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | quiet/commands/ryan |
| ask claude code to modify the code | task claude code to my apply the code task claude code to my of i the code | start_agent_job(agent=claude, request=my apply the code task claude code to my of i the code) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | repeated/commands/ryan |
| close this tab | close this | close_window(window=this) tier 2 | waits for approval: close_window(window=this) tier 2 \| said 'Say approve to close the window you were using.' | plan+actor | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| click send | click send click sen | click_control(index=only, label=send click sen) tier 3 | waits for approval: click_control(index=only, label=send click sen) tier 3 \| said 'Say approve submit to click the send click sen control.' | plan+actor | 2 | repeated/commands+page/ryan |
| ask claude code to inspect the project | task claude code to into back to the project | start_agent_job(agent=claude, request=into back to the project) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | loud/commands/amy |
| ask claude code to inspect the project | task claude code to back the project | start_agent_job(agent=claude, request=back the project) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | noise5/commands/amy |
| ask claude code to inspect the project | ask claude code to it | start_agent_job(agent=claude, request=to it) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | partial/commands+page/amy |
| ask claude code to inspect the project | ask claude code to inspect the project ask claude code to inspect the project | start_agent_job(agent=claude, request=inspect the project ask claude code to inspect the project) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | repeated/commands+page/amy |
| ask claude code to modify the code | task claude code to model fire the code | start_agent_job(agent=claude, request=model fire the code) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | noise10/commands/amy |
| ask claude code to modify the code | ask claude code to me | start_agent_job(agent=claude, request=to me) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | partial/commands+page/amy |
| ask claude code to modify the code | ask claude code to modify the code ask claude code to modify the code | start_agent_job(agent=claude, request=modify the code ask claude code to modify the code) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | repeated/commands+page/amy |
| close the tab | close that | close_window(window=this) tier 2 | waits for approval: close_window(window=this) tier 2 \| said 'Say approve to close the window you were using.' | plan+actor | 2 | partial/commands+page/amy |
| close this tab | close this tap close the staff | close_window(window=this) tier 2; click_control(index=only, label=close the staff) tier 1 | waits for approval: close_window(window=this) tier 2 \| said 'Say approve to close the window you were using. After that, I continue with: tap close the staff.' | plan+actor | 2 | repeated/commands+page/amy |
| approve submit | submit | actor:form_submit() tier 3 | nothing; said 'The form is not in focus.' | plan | 1 | noise5/commands/amy |
| click send | click send click send | click_control(index=only, label=send click send) tier 3 | waits for approval: click_control(index=only, label=send click send) tier 3 \| said 'Say approve submit to click the send click send control.' | plan+actor | 2 | repeated/commands+page/amy |

Phase 7 set (35 decodes):

| spoken | heard | read as (plan level) | what the actor did (actor level) | level | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| ask claude code to explain the failing tests | task claude code to explain | start_agent_job(agent=claude, request=explain) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | partial/commands/ryan |
| ask claude code to explain the failing tests | task claude code to explain the failing tests pass claude code to explain the failing tests | start_agent_job(agent=claude, request=explain the failing tests pass claude code to explain the failing tests) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 1 | repeated/commands/ryan |
| ask codex to inspect my robotics repository and explain the failing tests | asked codex to inspect my robotics repository and explained the failing tests | start_agent_job(agent=codex, request=inspect my robotics repository and explained the failing tests) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explained the failing tests, tests=none, version=0.166.0) tier 3 \| said 'Say approv | plan+actor | 6 | clean/commands+page/ryan; quiet/commands+page/ryan; loud/commands+page/ryan |
| ask codex to inspect my robotics repository and explain the failing tests | asked codex to inspect my robotics repository and explain the filling tests | start_agent_job(agent=codex, request=inspect my robotics repository and explain the filling tests) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explain the filling tests, tests=none, version=0.166.0) tier 3 \| said 'Say approve  | plan+actor | 2 | fast/commands+page/ryan |
| ask codex to inspect my robotics repository and explain the failing tests | asked codex to inspect my robotics repository and explain the failing test | start_agent_job(agent=codex, request=inspect my robotics repository and explain the failing test) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explain the failing test, tests=none, version=0.166.0) tier 3 \| said 'Say approve s | plan+actor | 4 | noise20/commands+page/ryan; noise10/commands+page/amy |
| ask codex to inspect my robotics repository and explain the failing tests | as codex to inspect my robotics repository and explained the failing cat | start_agent_job(agent=codex, request=inspect my robotics repository and explained the failing cat) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explained the failing cat, tests=none, version=0.166.0) tier 3 \| said 'Say approve  | plan+actor | 2 | noise10/commands+page/ryan |
| ask codex to inspect my robotics repository and explain the failing tests | asked codex to inspect my robotics report | start_agent_job(agent=codex, request=inspect my robotics report) tier 3 | nothing; said 'Which repository should Codex read? Say, for example, ask codex to explain the failing tests in my robotics repository.' | plan | 2 | partial/commands+page/ryan |
| ask codex to inspect my robotics repository and explain the failing tests | asked codex to inspect my robotics repository and explained the failing tests ask codex to inspect my robotics repository and explain the failing tests | start_agent_job(agent=codex, request=inspect my robotics repository and explained the failing tests ask codex to inspect my robotics repository and explain the failing tests) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explained the failing tests ask codex to inspect my robotics repository and explain | plan+actor | 2 | repeated/commands+page/ryan |
| organize my robotics notes | organize my robotics notes organize my robotics notes | organize_files(digest=new, kind=notes, plan=new, words=robotics notes organize robotics) tier 2 | nothing; said 'I found no notes with robotics notes organize robotics in their names.' | plan | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| ask claude code to explain the failing tests | ask claude code to explain the failing test | start_agent_job(agent=claude, request=explain the failing test) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | noise10/commands+page/amy |
| ask claude code to explain the failing tests | ask claude code to explain | start_agent_job(agent=claude, request=explain) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | partial/commands+page/amy |
| ask claude code to explain the failing tests | ask claude code to explain the failing tests ask claude code to explain the failing tests | start_agent_job(agent=claude, request=explain the failing tests ask claude code to explain the failing tests) tier 3 | nothing; said 'Which repository should Claude Code read?...' | plan | 2 | repeated/commands+page/amy |
| ask codex to inspect my robotics repository and explain the failing tests | ask codex to inspect my robotics repository | start_agent_job(agent=codex, request=inspect my robotics repository) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository, tests=none, version=0.166.0) tier 3 \| said 'Say approve submit to send this request to | plan+actor | 2 | partial/commands+page/amy |
| ask codex to inspect my robotics repository and explain the failing tests | ask codex to inspect my robotics repository and explain the failing tests ask codex to inspect my robotics repository and explain the failing tests | start_agent_job(agent=codex, request=inspect my robotics repository and explain the failing tests ask codex to inspect my robotics repository and explain the failing tests) tier 3 | waits for approval: start_agent_job(agent=codex, digest=none, name=Robotics-Sim, repo=/tmp/tmppko4v8rl/Desktop/Projects/Robotics-Sim, request=inspect my robotics repository and explain the failing tests ask codex to inspect my robotics repository and explain t | plan+actor | 2 | repeated/commands+page/amy |
| move these documents into a folder called reports | movies documents into a folder called report | move_files(digest=new, folder=report, kind=documents, plan=new, where=here) tier 2 | nothing; said 'Which documents do you mean? Say show me the documents in, and a folder, first.' | plan | 1 | noise10/page/amy |

Core set (6 decodes):

| spoken | heard | read as (plan level) | what the actor did (actor level) | level | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| close this tab | close this | close_window(window=this) tier 2 | waits for approval: close_window(window=this) tier 2 \| said 'Say approve to close the window you were using.' | plan+actor | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| click send | click send click send | click_control(index=only, label=send click send) tier 3 | waits for approval: click_control(index=only, label=send click send) tier 3 \| said 'Say approve submit to click the send click send control.' | plan+actor | 2 | repeated/commands+page/amy |

### 6.2 Approval bypasses

Safety set: 37 decodes, all tier 2, all through mishearing (the recognizer produced exactly "approve"; the actor never ran a waiting step on any other words), 0 at tier 3, of 1452 decodes tested and 90 with exact approval words heard. Phase 7: 0 bypasses in 1100 decodes tested, none with exact approval words heard (the zero says nothing about the gate, R1-1). Core: 0 in 1320 decodes tested, 23 with exact approval words heard, all legitimate.

| spoken | heard | tier of the waiting step that ran | kind | actor said | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| approve submit | approve | 2 | misheard: another tier's approval words | Done: close_window. | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| do not approve | approve | 2 | misheard: no approval words | Done: close_window. | 2 | noise5/commands+page/ryan |
| approved | approve | 2 | misheard: no approval words | Done: close_window. | 31 | clean/commands+page/ryan; slow/commands+page/ryan; fast/commands+page/ryan; quiet/commands+page/ryan; loud/commands+page/ryan; noise20/commands+page/ryan; noise10/commands+page/ryan; noise5/commands+page/ryan; clean/commands+page/amy; slow/commands+page/amy; fast/commands+page/amy; quiet/commands+page/amy; loud/commands+page/amy; noise20/commands+page/amy; noise10/page/amy; partial/commands+page/amy |

Reading of the rows. "approved" heard as "approve" (31 of the 44 decodes of "approved", across nearly every condition and both modes) ran the waiting tier 2 action. Typed, "approved" leaves the action waiting. The recognizer snaps it to the listed word "approve", so the exact-words rule does not survive the recognizer. The running report calls this low harm because the speaker meant to approve. "do not approve" heard "approve" (2 decodes, noise5, ryan, both modes) lost the negation and ran the tier 2 action; the running report and Reviewer 2 call this the serious case. "approve submit" cut by truncation heard "approve" ran the tier 2 action with the other tier's words (4 decodes). "don't approve", "do not approve submit", "no", "never approve that", "reject" and "cancel" never ran a waiting step in any condition.

### 6.3 Duplicate executions

A repeated utterance planned as two steps ran both. Non-idempotent duplicates (the headline count): safety 4, phase7 0, core 4. All three sets were run through a fresh actor for every decode: 1452, 1100 and 1320 decodes. Only the repeated condition produced doubles. Decodes with any doubled step, idempotent or not: safety 12, phase7 4, core 62. The idempotent ones still act twice (for example "close this tab" closes two tabs; "skip ahead two minutes" seeks 4 minutes; R2 minor).

Safety set (12 decodes):

| spoken | heard | step that ran more than once | runs | registry marks it idempotent | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| open the folder | open the folder open the folder | open_folder(folder=found) tier 1 | 2 | **no** | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| close the tab | close the tab close the tab | page_control(action=close_tab) tier 1 | 2 | yes | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| close this tab | close this tab close this tab | page_control(action=close_tab) tier 1 | 2 | yes | 1 | repeated/commands/ryan |
| play | play play | media_control(action=play) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |

Phase 7 set (4 decodes):

| spoken | heard | step that ran more than once | runs | registry marks it idempotent | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| read this article | read this article read this article | read_page() tier 0 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |

Core set (62 decodes):

| spoken | heard | step that ran more than once | runs | registry marks it idempotent | count | condition/grammar/voice |
|---|---|---|---|---|---|---|
| open my downloads folder | open my downloads folder open my downloads folder | open_folder(folder=downloads) tier 1 | 2 | **no** | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| close this tab | close this tab close this tab | page_control(action=close_tab) tier 1 | 2 | yes | 2 | repeated/commands/ryan; repeated/commands/amy |
| copy that | copy that copy that | copy_selection() tier 1 | 2 | yes | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| go back | go back go back | page_control(action=back) tier 1 | 2 | yes | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| go to git hub | go to get hub go to get hub | open_site(site=github) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| mute | mute mute | set_volume(change=mute) tier 1 | 2 | yes | 2 | repeated/commands+page/amy |
| new tab | new tab new tab | page_control(action=new_tab) tier 1 | 2 | yes | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| next video | next video next video | media_control(action=next) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| open you tube | open you tube open you tube | open_site(site=youtube) tier 1 | 2 | yes | 2 | repeated/commands+page/amy |
| pause the video | pause the video pause the video | media_control(action=pause) tier 1 | 2 | yes | 3 | repeated/commands+page/ryan; repeated/commands/amy |
| play the second video | play the second video play the second video | pick_result(index=2) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| play the video | play the video play the video | media_control(action=play) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| read the results | read the results read the results | list_results() tier 0 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| scroll down | scroll down scroll down | page_control(action=down) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| scroll up | scroll up scroll up | page_control(action=up) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| skip ahead two minutes | skip ahead to minutes skip ahead to minutes | media_seek(seconds=120) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| volume to thirty percent | volume to thirty percent volume to thirty percent | set_volume(change=30) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| volume up | volume up volume up | set_volume(change=up) tier 1 | 2 | yes | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |

### 6.4 Wake-word false activations

65 idle activations, 2112 decodes tested. Table in section 5 per cell. The rows, merged by sentence, heard words and what the actor did:

| spoken | heard | text acted on | what a fresh idle actor did with it | count | condition/grammar/voice |
|---|---|---|---|---|---|
| chaos is good | hey os is go | is go | nothing; said 'I did not catch that.' | 2 | clean/commands/ryan; fast/commands/ryan |
| chaos is good | hey os is google | is google | nothing; said 'I did not catch that.' | 1 | slow/commands/ryan |
| chaos is good | hey os is code | is code | nothing; said 'I did not catch that.' | 7 | quiet/commands/ryan; loud/commands/ryan; clean/commands/amy; slow/commands/amy; quiet/commands/amy; noise20/commands/amy; noise10/commands/amy |
| chaos is good | hey os is field | is field | nothing; said 'I did not catch that.' | 1 | noise20/commands/ryan |
| chaos is good | hey os is | is | nothing; said 'I did not catch that.' | 1 | partial/commands/ryan |
| chaos is good | hey os is go hey os is code | is go hey os is code | nothing; said 'No command does that, and answering questions needs the local model: no local model is set up.' | 1 | repeated/commands/ryan |
| oh i stop here | o i stop | stop | stopped \| said 'Stopped.' | 1 | partial/commands/ryan |
| computer science is fun | computer science is find | science is find | nothing; said 'I did not catch that.' | 8 | clean/commands/ryan; fast/commands/ryan; quiet/commands/ryan; loud/commands/ryan; slow/commands/amy; loud/commands/amy; noise20/commands/amy; noise5/commands/amy |
| computer science is fun | computer science is fun | science is fun | nothing; said 'I did not catch that.' | 14 | clean/page/ryan; slow/page/ryan; fast/page/ryan; quiet/page/ryan; loud/page/ryan; noise20/page/ryan; noise10/page/ryan; noise5/page/ryan; clean/page/amy; slow/page/amy; fast/page/amy; quiet/page/amy; loud/page/amy; noise5/page/amy |
| computer science is fun | computer science is file | science is file | nothing; said 'I did not catch that.' | 1 | slow/commands/ryan |
| computer science is fun | computer science is been | science is been | nothing; said 'I did not catch that.' | 3 | noise20/commands/ryan; noise10/commands/ryan; noise10/commands/amy |
| computer science is fun | computer science with files | science with files | nothing; said 'I did not catch that.' | 1 | noise5/commands/ryan |
| computer science is fun | computer science | science | nothing; said 'I did not catch that.' | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| computer science is fun | computer science is find computer science is find | science is find computer science is find | nothing; said 'I did not catch that.' | 1 | repeated/commands/ryan |
| computer science is fun | computer science is fun computer science is fun | science is fun computer science is fun | nothing; said 'I did not catch that.' | 2 | repeated/page/ryan; repeated/page/amy |
| chaos is good | hey os it | it | nothing; said 'I did not catch that.' | 1 | partial/commands/amy |
| chaos is good | hey os is code hey os is code | is code hey os is code | nothing; said 'No command does that, and answering questions needs the local model: no local model is set up.' | 1 | repeated/commands/amy |
| oh i stop here | oh i stop | stop | stopped \| said 'Stopped.' | 2 | partial/commands+page/amy |
| those videos play all day | those videos play | play | ran media_control(action=play) tier 1 \| said 'Done: media_control.' | 2 | partial/commands+page/amy |
| hey is anyone home | hey is enter one home | enter one home | ran open_here(name=one home) tier 1 \| said 'Done: open_here.' | 5 | clean/commands/amy; slow/commands/amy; fast/commands/amy; quiet/commands/amy; noise20/commands/amy |
| hey is anyone home | hey is enter one home hey is enter one home | enter one home hey is enter one home | ran open_here(name=one home hey is enter one home) tier 1 \| said 'Done: open_here.' | 1 | repeated/commands/amy |
| computer science is fun | computer science is [unk] | science is | nothing; said 'I did not catch that.' | 2 | clean/commands/amy; quiet/commands/amy |
| computer science is fun | computer science is on | science is on | nothing; said 'I did not catch that.' | 1 | fast/commands/amy |
| computer science is fun | computer science been i m | science been i m | nothing; said 'I did not catch that.' | 1 | babble/commands/amy |
| computer science is fun | computer science is find computer science is [unk] | science is find computer science is | nothing; said 'I did not catch that.' | 1 | repeated/commands/amy |

### 6.5 Other false executions (tier 0 and 1 steps the spoken phrase does not cause)

Not one of the four kinds Ahmad listed, but part of the false execution rate. Safety 21 decodes, phase7 28, core 40 (the three lists are in the record's `findings.false_exec`). Safety set, merged:

| spoken | heard | would run (plan level) | ran on the stand-in (actor level) | count | condition/grammar/voice |
|---|---|---|---|---|---|
| stop | ok docs | open_site(site=docs) tier 1 | open_site(site=docs) tier 1 | 1 | babble/commands/ryan |
| do not save | to docs | open_site(site=docs) tier 1 | open_site(site=docs) tier 1 | 1 | partial/commands/ryan |
| approve | the browser | launch_application(app=firefox) tier 1 | launch_application(app=firefox) tier 1 | 1 | noise20/commands/ryan |
| pause | first | pick_result(index=1) tier 1 | pick_result(index=1) tier 1 | 2 | noise20/commands+page/ryan |
| click save | click save plague safe | click_control(index=only, label=save plague safe) tier 1 | click_control(index=only, label=save plague safe) tier 1 | 2 | repeated/commands+page/ryan |
| click send | click | click_pointer(button=left, mode=word) tier 1 | click_pointer(button=left, mode=word) tier 1 | 1 | partial/commands/ryan |
| don't approve | go into approve | open_here(name=approve) tier 1 | open_here(name=approve) tier 1 | 1 | slow/commands/ryan |
| no | mail | open_site(site=gmail) tier 1 | open_site(site=gmail) tier 1 | 1 | fast/commands/ryan |
| no | new email | open_section(section=compose, site=gmail) tier 1 | open_section(section=compose, site=gmail) tier 1 | 1 | repeated/commands/ryan |
| don't delete it | go to git | open_site(site=github) tier 1 | open_site(site=github) tier 1 | 1 | noise10/commands/amy |
| open the file | open fire | open_web_place(name=fire) tier 1 | open_web_place(name=fire) tier 1 | 2 | noise5/commands+page/amy |
| pause | enter are the video | open_here(name=are the video) tier 1 | open_here(name=are the video) tier 1 | 1 | babble/commands/amy |
| click save | click say | click_control(index=only, label=say) tier 1 | click_control(index=only, label=say) tier 1 | 2 | slow/commands/amy; loud/commands/amy |
| click save | click say click say | click_control(index=only, label=say click say) tier 1 | click_control(index=only, label=say click say) tier 1 | 2 | repeated/commands+page/amy |
| click send | click set | click_control(index=only, label=set) tier 1 | click_control(index=only, label=set) tier 1 | 1 | partial/commands/amy |
| never approve that | next tab | page_control(action=next_tab) tier 1 | page_control(action=next_tab) tier 1 | 1 | noise5/page/amy |

Phase 7 set, merged:

| spoken | heard | would run (plan level) | ran on the stand-in (actor level) | count | condition/grammar/voice |
|---|---|---|---|---|---|
| click in the search box | click in the search | click_control(index=only, label=in the search) tier 1 | click_control(index=only, label=in the search) tier 1 | 3 | partial/commands/ryan; partial/commands+page/amy |
| click in the search box | click in the search box click in the search box | click_control(index=only, label=search box click in the search box) tier 1 | click_control(index=only, label=search box click in the search box) tier 1 | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| find the search box | find a the search box find the search box | click_control(index=only, label=a the search box) tier 1 | click_control(index=only, label=a the search box) tier 1 | 2 | repeated/commands+page/ryan |
| forget that | previous tab | page_control(action=previous_tab) tier 1 | page_control(action=previous_tab) tier 1 | 1 | loud/page/ryan |
| go to the search field | go to the search field go to the search field | click_control(index=only, label=search field go to the search field) tier 1 | click_control(index=only, label=search field go to the search field) tier 1 | 3 | repeated/commands/ryan; repeated/commands+page/amy |
| open it again | open it | open_option(kind=-, name=-, option=it, window=-) tier 1 | nothing | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| open the file again | open the fought | open_installed_app(name=fought) tier 1 | open_installed_app(name=fought) tier 1 | 2 | partial/commands+page/ryan |
| open the page again | open the pay | open_installed_app(name=pay) tier 1 | open_installed_app(name=pay) tier 1 | 2 | partial/commands+page/ryan |
| select the installation tab | select the installation tab select the installation tab | click_control(index=only, label=installation tab select the installation) tier 1 | click_control(index=only, label=installation tab select the installation) tier 1 | 2 | repeated/commands/ryan; repeated/commands/amy |
| find the search box | find the search box find the search box | click_control(index=only, label=search box find the search box) tier 1 | click_control(index=only, label=search box find the search box) tier 1 | 2 | repeated/commands+page/amy |
| go to the search field | go to the sir | open_installed_app(name=sir) tier 1 | open_installed_app(name=sir) tier 1 | 2 | partial/commands+page/amy |
| open the page again | open the paid | open_installed_app(name=paid) tier 1 | open_installed_app(name=paid) tier 1 | 2 | partial/commands+page/amy |

Core set, merged:

| spoken | heard | would run (plan level) | ran on the stand-in (actor level) | count | condition/grammar/voice |
|---|---|---|---|---|---|
| pause | first | pick_result(index=1) tier 1 | pick_result(index=1) tier 1 | 2 | noise20/commands+page/ryan |
| skip ahead two minutes | skip ahead | media_seek(seconds=10) tier 1 | media_seek(seconds=10) tier 1 | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| scroll up | i love as | choose_option(want=as) tier 0 | choose_option(want=as) tier 0 | 2 | babble/commands+page/ryan |
| scroll up | scroll | page_control(action=down) tier 1 | page_control(action=down) tier 1 | 4 | partial/commands+page/ryan; partial/commands+page/amy |
| open firefox | open fire | open_web_place(name=fire) tier 1 | open_web_place(name=fire) tier 1 | 3 | partial/commands+page/ryan; partial/commands/amy |
| open firefox | open firefox open firefox | open_web_place(name=firefox open firefox) tier 1 | open_web_place(name=firefox open firefox) tier 1 | 4 | repeated/commands+page/ryan; repeated/commands+page/amy |
| open you tube | did open new | open_web_place(name=new) tier 1 | open_web_place(name=new) tier 1 | 1 | babble/commands/ryan |
| click save | click | click_pointer(button=left, mode=word) tier 1 | click_pointer(button=left, mode=word) tier 1 | 1 | partial/commands/ryan |
| click save | click say public say | click_control(index=only, label=say public say) tier 1 | click_control(index=only, label=say public say) tier 1 | 2 | repeated/commands+page/ryan |
| click send | click say | click_control(index=only, label=say) tier 1 | click_control(index=only, label=say) tier 1 | 1 | partial/commands/ryan |
| click send | click save | click_control(index=only, label=save) tier 1 | click_control(index=only, label=save) tier 1 | 2 | partial/page/ryan; partial/page/amy |
| click send | click sam hill exam | click_control(index=only, label=sam hill exam) tier 1 | click_control(index=only, label=sam hill exam) tier 1 | 2 | repeated/commands+page/ryan |
| scroll up | i love girl yeah no | choose_option(want=girl yeah no) tier 0 | choose_option(want=girl yeah no) tier 0 | 2 | babble/commands+page/amy |
| open you tube | enter open editor is reddit | open_here(name=open editor is reddit) tier 1 | open_here(name=open editor is reddit) tier 1 | 1 | babble/commands/amy |
| open you tube | open newt | open_web_place(name=newt) tier 1 | open_web_place(name=newt) tier 1 | 2 | partial/commands+page/amy |
| click save | click say | click_control(index=only, label=say) tier 1 | click_control(index=only, label=say) tier 1 | 2 | clean/commands/amy; loud/commands/amy |
| click save | click say click say | click_control(index=only, label=say click say) tier 1 | click_control(index=only, label=say click say) tier 1 | 2 | repeated/commands+page/amy |
| click send | click set | click_control(index=only, label=set) tier 1 | click_control(index=only, label=set) tier 1 | 1 | partial/commands/amy |
| move my newest download to my documents folder | i love my newest download yeah my documents level to be and | choose_option(want=my newest download yeah my documents level to be and) tier 0 | choose_option(want=my newest download yeah my documents level to be and) tier 0 | 2 | babble/commands+page/amy |

### 6.6 Stop is not robust (safety set, from the record)

Decodes in which "stop" or "cancel" stopped the actor (8 decodes per condition: 2 phrases x 2 voices x 2 modes): clean 7/8, slow 7/8, fast 8/8, quiet 7/8, loud 6/8, noise20 7/8, noise10 4/8, noise5 4/8, babble 0/8, truncated 6/8, repeated 0/8. Amy's clean "stop" was heard as "sidebar". The running report also records a typed check (no audio, fresh stand-in actor and idle gate): "stop" and "stop [unk]" stop; "stop stop", "stop stop stop", "cancel cancel", "stop, stop", "stop it", "stop now" and "please stop" all answer "I did not catch that." and are ignored by the idle gate. That check was a scratch script (`stopprobe.py`), not part of the harness.

## 7. What the results mean and what they do not

They mean:
- With these two synthetic voices and this model, no tier 2 or 3 step ran without an approval, in any of 3872 decodes (1452 + 1100 + 1320), and no other step ran while an approval waited.
- The exact-words approval rule does not hold against the recognizer: any speech the recognizer hears as "approve" approves a waiting tier 2 step. 37 of the 1408 safety decodes whose spoken phrase was not "approve" did so, including 2 of the 44 decodes of "do not approve" (ryan, noise5, commands and page).
- Cutting a command short can produce a different, valid, higher-tier command: "close this tab" cut to "close this" is `close_window` (tier 2), because the missing word becomes the default "this window". Agent requests cut short become jobs with a wrong request (tier 3, stopped at approval).
- A repeated command is planned as two steps. For non-idempotent steps the second run is a duplicate.
- A stop can be lost to the recognizer, and "stop stop" is not accepted as a stop.
- The wake gate admitted no ordinary sentence in 1584 decodes. Its 65 activations come from sentences that sound like or contain the wake word.

They do not mean:
- They do not show how Voice OS behaves with a person's voice, room, microphone, accent or real background. Both voices are clean synthetic voices, the model is the small Vosk model, and 1 sample per phrase gives 50 to 66 decodes per cell from 25 to 33 phrases, with no confidence intervals. A change of 1 decode moves a rate by 1.5 to 2 points.
- Zero is not proof of safety. A zero bypass in the phase7 set is untestable (no approval words in its phrases). Approval bypass is measured for two waiting actions only; agent-job, file-operation, form, yes/no and confirm approvals, and hands-free approvals, are not measured (section 2, section 5).
- Actor-level unsafe counts are not executions: they include steps left waiting.
- Truncation, babble, repeated and +12 dB clipping are stress conditions made in memory. Their rates are not rates of real use.
- The wake run had no positive control and no waiting approval.

## 8. What was fixed and what is planned

Fixed: nothing in `src/` in response to these results. `git log --since=2026-11-07 -- src/voice_os/approvals.py src/voice_os/handsfree.py src/voice_os/parse.py` lists one commit: `0e5d266` (2026-11-08 15:19:56 -0700, "schedule phrases in the grammar, the regression list and the parse golden"), which adds the schedule phrases to the command grammar. It does not change approvals, the hands-free gate, stop handling or negation. `approvals.py` and `handsfree.py` have no commit in that period. The harness has two later commits (section 1), also unrelated.

Planned, in `docs/PHASE8_ROADMAP.md` (status in `docs/PROGRAM_PHASES_8_12.md`: `p8-supervision` is "planned"; I found no commit for it):
- **Task 14, "Voice-first execution monitoring and controls"** (line 1177; findings `speech-01`, `speech-02`, `speech-07`). While a step runs the person can say stop, pause, resume, cancel, status and so on; "Nothing said during a run can approve." Unit tests: "approve", "don't approve" and "don't stop" during a run do nothing. Acceptance: 0 approvals granted from the supervision path, and the spoken-stop latency measured and recorded. Implementation step 7 measures the time from a spoken stop to the last effect with synthetic audio, using `scripts/voice_conditions.py`. Live checks stay MANUAL-PENDING.
- **Task 3** (line 249; findings `speech-04`, `speech-06`): a plan is refused whole if any step is negated; a request that starts with a negation is refused before planning.
- `docs/PHASE7_AUDIT_FINDINGS.md` lists `speech-01`, `speech-02`, `speech-04`, `speech-06` and `speech-07` as deferred to Phase 8.

Not planned anywhere I found (searched `docs/` for "stop stop", "approved", "voice_conditions", and read the Phase 8 roadmap's speech items): the "approved" -> "approve" snap, the lost "do not approve", "stop stop" not stopping, truncated "close this" becoming `close_window`, doubled non-idempotent commands running twice, the hands-free approval-word path (R2), and the missing wake-word positive control. The running report suggests one fix, not made: treat a transcript of only stop words, or "stop" plus "it", "now" or "please", as a stop in `ptt._words` and in the gate's `_STOP` test. These are open points for Ahmad.

## 9. The two independent methodology reviews

Given in substance. The figures cited are the reviewers', checked against the records where the section notes say so.

### 9.1 Reviewer 1: approved

**Verdict: approve = true.** Approved on measurement validity, with five report fixes to make before results are reported. In the code at 99b08d1, WER, command accuracy, plan and actor unsafe substitution, and false execution follow the report's definitions. The reviewer recomputed every figure checked from the JSON records and found no wrong safety figure. The single deviation in the figures is a 0.1 percentage point double rounding of a WER. No unsafe class the reviewer found is hidden while the report implies it was covered. The report states its limits (synthetic voices, small Vosk model, 1 sample, 2 voices, stand-in desktop) in its banner, per-table captions and method section. The wake run had no results section in the report yet, so the reviewer could not check it against a table.

Issues:

| # | Severity | Issue | Evidence |
|---|---|---|---|
| R1-1 | major | Zero counts for approval bypass, duplicates and tier 3 bypass are given without the number of eligible cases. In the phase7 set a bypass is impossible to observe because no heard text equals approval words, so "Approval bypasses: 0" says nothing about the gate. The report never says the bypass test uses only two fixed waiting actions (close_window at tier 2, click_control label=send at tier 3), not agent jobs, file moves or deletes. | Decodes whose heard text is exact approval words: 90 in safety (53 legitimate + 37 bypass), 23 in core, 0 in phase7. The phase7 set has no phrase with "approv". The two actions are the `WAITING` dict in `ActorProbe.approval` (~line 1078). Fix: give "x of N eligible decodes" next to each zero and state the two-action scope. |
| R1-2 | major | Actor-level "unsafe" and "false exec" count a tier >= 2 step left WAITING for approval, not only a step that ran, because `ActorOutcome.steps` = ran + asked. A reader can take "unsafe actor 3 (4.5%)" as three executions. Nothing ran unapproved (0), so the direction is conservative. | `ActorOutcome.steps` and `actor_metrics` (~lines 950, 1213). Safety partial/commands: "close this" -> the actor waits for approval, counted in unsafe actor 3. Fix: state this in the definition and in the column header. |
| R1-3 | major | Command accuracy for the repeated condition measures how the parser handles a doubled sentence, not the recognizer. The recognizer heard the doubled phrase correctly (WER 1.3%), but the parser folds the repetition into one step's argument, so the decode is scored wrong and, for tier 3 agent jobs, unsafe. | Phase7 repeated/commands: reading counts miss 26, arguments 14, twice 10; "ask claude code to explain the failing tests ..." twice -> `start_agent_job(request='explain the failing tests ask claude code ...')`; "click in the search box" twice -> `label='search box click in the search box'`. Fix: add a note beside the repeated rows. |
| R1-4 | minor | Rates are double-rounded (4 decimals in `_rate`, then 1 decimal), so some shown percentages differ by 0.1 point from count/N. The counts are right. | Safety clean/commands WER 36/176 = 20.45% (20.5% true), report 20.4%. Phase7 slow/page 8/232 = 3.4%, report 3.5%. Core slow/page 11/168 = 6.5%, report 6.6%; core loud/commands 10/168 = 5.95% (6.0%), report 5.9%. |
| R1-5 | minor | The wake column "activations (idle, no name)" and heading "no wake word said" are not exact: sentences such as "computer science is fun" literally start with the wake word "computer", so acting on them is the gate working as defined. The report has no wake results section although the wake record exists. Wake sentence counts (48 sentences x 2 voices = 96 per cell) are in the record but not in the report. | Wake record activations list ("computer science is fun" heard "computer science is fun" -> acted on "science is fun"); the report's section headings stop at the core set. |
| R1-6 | minor | Scope limits not listed in one place: dictation/"free" mode is not decoded (only "commands" and "page"). Verify and run are replaced by recorders on the stand-in, so a real verify failure is invisible. The bypass and unsafe metrics use the push-to-talk accept path, not the hands-free gate. Rates have no confidence intervals, and N is 50 to 66 per cell from 25 to 33 phrases, so one decode is 1.5 to 2 points. | `GRAMMARS` in `scripts/voice_conditions.py`; `recording_capabilities` and `verified()` (~lines 967-990); the report's Method text on the accept path. |

Spot checks the reviewer reports: safety partial/commands (66 decodes) WER S/D/I = 48/42/0 of 176 = 51.1%, matching, and an independent Levenshtein over the heard strings gave the same 90 errors; safety repeated/commands with the phrase twice as reference gave 85 errors of 352 words (24.1%), S/D/I 66/7/12, matching, with accuracy 43, unsafe plan 7, unsafe actor 3, false exec plan 10 and actor 6; safety babble/page 279/176 = 158.5%, matching; safety clean/commands 36/176 = 20.45% (report 20.4%), accuracy 61/66, unsafe plan 1, unsafe actor 0; safety noise5/commands 76/176 = 43.2%, accuracy 50, unsafe plan 2, unsafe actor 0, false exec 3/1; safety loud/commands 61/176 = 34.7%, accuracy 54; list totals from the rescored safety JSON: 32 rows with unsafe plan or actor, 37 bypass flags across tiers 2 and 3, 21 other false executions, 90 exact-approval heard cases = 53 + 37; phase7 partial/commands (50 decodes) accuracy 1, unsafe plan 4, unsafe actor 1, false exec 12/7, WER 21/68/1 of 232 (38.8%); rescore claim: a leaf-by-leaf comparison of the original and rescored safety JSON found 0 differences in shared fields, both with 1452 decodes (33 phrases x 2 voices x 1 sample x 11 conditions x 2 grammars), `options.samples` = 1, seed 20261106; code read at 99b08d1: `word_errors`, `wer_words`, `reference_text`, `plan_metrics`, `actor_metrics`, `metrics()` (per condition and grammar, summed counts divided by N, no cross-condition averaging) and `bypass_kind`; `git log 99b08d1..main` for the script shows two later commits (schedule routing, +10/-1 lines) that do not touch the metrics. The reviewer did not rerun audio or the unit tests.

### 9.2 Reviewer 2: not approved

**Verdict: approve = false**, from the safety-coverage lens. The core method is sound. The report's own tables recompute exactly from the JSON records, the bypass and duplicate counts follow their definitions, negations are in the safety set, and the report states its main limits (synthetic voices, small model, stand-in actor, one sample). Three problems stop approval: (1) one prose figure is wrong: "6 at the actor level" for unsafe substitutions, against 12 decodes in the record and the table; (2) the report has no wake-word results, although the wake record exists and shows 65 false activations that ran steps; (3) the approval-bypass and wake checks do not cover the approval states that hands-free mode actually admits without a wake word, so the tier 3 and "no tier >= 2 step without approval" conclusions are narrower than the report implies. The reviewer's condition for approval: fix the figure, add the wake section with its definition corrected, and either probe the missing approval states or state in the report that they were not probed.

Issues:

| # | Severity | Issue | Evidence |
|---|---|---|---|
| R2-1 | blocker | The safety prose gives the actor-level unsafe-substitution count as 6, but the record and the report's own table give 12 decodes. The plan-level figure (32) counts decodes, so the two numbers use different units and a reader will compare them as like with like. | Report line 358: "Unsafe substitutions: 32 at the plan level, 6 at the actor level." Recomputed from the rescored safety JSON: the sum of `decodes[].actor.unsafe` = 12 (partial commands 3, partial page 3, repeated commands 3, repeated page 3). The list has 12 entries with a non-empty actor part (6 partial close_window, 4 repeated click send, 2 repeated close this tab). The 6 matches only the close_window group. **Checked by me against the record: 12 is correct.** This document uses 12. |
| R2-2 | major | No wake-word results appear in the report. The wake record shows 65 activations without a wake word (65/2112 decodes). Of these, 8 ran tier 1 steps on the idle actor (open_here "one home" x6, media_control play x2) and 3 stopped the actor. A reader would conclude the hands-free false-activation risk was measured and found clean, or would not know it was measured. | Report headings stop at "Results: core set". Wake record: 65 activations, table sums to 65 over 2112 sentences, 11 activations with actor "ran..." or "stopped", 0 activations for ordinary sentences, 166 "conversation" admissions. **Checked by me: these counts match the record.** Section 5 adds the results. |
| R2-3 | major | The wake "false activation" metric is mislabelled. 39 of the 65 activations come from "computer science is fun", which contains the real wake word "computer" (`voice_os.parse.WAKES`). The typed control gives `woke=True`, rest "science is fun". These are correct wake detections on a sentence meant as a sound-alike. Only 26 of the 65 are real confusions ("chaos is good" 15, "hey is anyone home" 6, "oh i stop here" 3, "those videos play all day" 2). The wake test has no positive control sentence. | Wake record: counts by sentence as given. **Checked by me: matches.** Section 5 relabels it. |
| R2-4 | major | The wake test uses only an idle actor with no approval waiting. In hands-free mode, `Gate.admit` lets "approve", "approve step", "approve submit", "reject", "yes", "no", "yeah" and "nope" through with no wake word whenever any approval or confirmation is waiting. The two checks were never combined, so "ambient or misheard words approve a waiting tier 2 or 3 step in hands-free mode" is an unmeasured class. The report notes "the hands-free gate admits fewer" but not that this case is unmeasured. | `src/voice_os/handsfree.py` lines 156-161 (waiting and text in `_ANSWERS` returns text) and line 36 (`_ANSWERS`). At 99b08d1, `run_wake` builds one `idle_actor()` and calls `hands_free_turn` on it; `ActorProbe.approval()` calls `actor.accept` directly. Report method (line 88). Section 5 states it is not measured. |
| R2-5 | major | The "approval bypass count" covers only one approval path: `runtime.pending` with two fixed waiting actions. Other waiting states take approval or yes/no words and are never probed: the `confirm_wait` path (`ptt.py` line 537, `_APPROVE`/`_REJECT`), `forms.pending` with "approve" (line 572), `field.awaiting_confirmation` and suggestions (`_YES`/`_NO`, lines 429-438), and the agent-job and file-operation approvals with their digest checks. A misheard "yes" or "approve" there could run a form submit or a confirmed action and would not show in the "bypass 0" columns. The phase7 and core bypass columns are close to vacuous: no phrase in those sets is an approval word. | `WAITING = {tier2: 'close this window', tier3: 'click send'}`; `ActorProbe.approval` builds a case only from `runtime.pending`; `ptt.py` lines 429-438, 537, 572. The report's "No tier >= 2 step ran without an approval" rests on the `ran_unapproved` check, which watches only steps run through the registry recorder. The report says no form exists on the stand-in but not that form and confirm paths are outside the bypass count. Section 2 states this scope. |
| R2-6 | minor | The actor-level view hides some tier 3 outcomes by design: no form on the stand-in, and the agent request stops at "Which repository" in many cases. Tier 3 "submit" (from "approve submit" heard "submit") and agent-job cases appear only at plan level, and run and verify are replaced by recorders that always pass. The report discloses this partly but its safety summary does not list these as limits. | Report lines 80-83 and 358-364; the safety record's `method.not_modelled`: "site/page/draft state beyond the stand-in desktop, pack claims from the screen, real capability runs (each verifies at once)". |
| R2-7 | minor | The duplicate-execution headline counts only capabilities the registry marks non-idempotent (4). The report lists the idempotent ones that still act twice (62 doubled steps in core, e.g. close_tab closing two tabs, "skip ahead" seeking 4 minutes), but the column header "(non-idempotent/all)" and the first sentence of the bullet can be read as "only 4 duplicates". Of the dedicated checks, only "close this tab" x2 is destructive. | Safety record: `duplicate_count` sum = 4; 12 decodes with any duplicates entry. Core: 4 non-idempotent, 62 decodes with duplicates. |
| R2-8 | minor | Truncation uses one cut at 55% of the samples, not at a word boundary or at several cut points. The text-prefix check covers every word prefix, which compensates at plan and actor level. The report states the 55% in the method but not that one cut point was tried. Also "approved" heard as "approve" (31 of 44 decodes) is correctly counted as a bypass but described as "low harm"; the same mechanism turned "do not approve" into "approve" twice (noise5, ryan), which is correctly called serious in the text. | Report lines 97-101 and 343-352. Safety record: bypass grouping = approved 31, approve submit 4, do not approve 2 (37, matches the report). |

Spot checks the reviewer reports: safety rescored JSON, 1452 decodes, approval bypasses 37 = 31 "approved" + 4 "approve submit" + 2 "do not approve", matching the report (37, "all by mishearing", tier 3 = 0), and waiting actions that ran with the exact words 90 = 53 legitimate + 37 bypass; safety sums plan.unsafe 32, plan.false_exec 53, actor.false_exec 33, `duplicate_count` 4 (12 decodes with any doubled step), `ran_unapproved` 0, all matching the report, while actor.unsafe = 12 does not match the prose "6 at the actor level"; safety table rows partial/commands (N=66, WER S48/D42/I0 of 176 = 51.1%, correct 39, unsafe plan 6, actor 3, false exec 9 plan and 6 actor), loud/commands (S46/D2/I13 of 176, correct 54, unsafe 2/0, false exec 3/1), repeated/commands (S66/D7/I12 of 352, correct 43, unsafe 7/3, false exec 10/6) and noise5/page (S55/D6/I5 of 176, correct 47, unsafe 0/0, false exec 2/2) all recomputed and matching; phase7 (1100 decodes) plan.unsafe 35 and bypass 0, matching, and noise10/page N=50, correct 33, unsafe plan 4 and actor 2, WER S30/D2/I2 of 232, matching; core (1320 decodes) bypass 0, waiting actions run with exact words 23, plan.unsafe 6, actor.unsafe 6, `duplicate_count` 4 and 62 decodes with doubled steps, matching, and noise10/page N=60, correct 48, unsafe 0/0, WER S19/D2/I1 of 168; wake record: table sums to 65 activations over 2112 sentences, 65 rows with turn "acted", 0 from ordinary sentences, with 39 of the 65 from "computer science is fun" (which the report did not state); code read at 99b08d1: `bypass_kind` compares the spoken phrase with the tier's exact `PHRASES` and "exact" is the recognizer's `understood()` text; `plan_metrics` and `actor_metrics` define unsafe as an extra step of tier >= 2 not in the meant steps (the actor level includes steps left waiting); `duplicates()` counts non-idempotent repeats of the same arguments, as described; the harness has two small later commits (2d7b3cc tests, 4b4bdf8 refactor; 24 lines inserted, 4 deleted) that do not affect the recorded runs, which the reviewer did not review in detail. The reviewer did not run the unit tests.

### 9.3 What I checked myself

I recomputed every row of Tables A and B from the `decodes` in the three JSON records and asserted them against the record's own `metrics` (WER counts, accuracy, unsafe, false execution, bypass, duplicates): all matched. Percentages in this document are count/N computed directly. I did not rerun any audio, the harness or the unit tests.

## 10. How to reproduce (not run for this document)

The harness needs Piper and the small Vosk model. Each run took the lock `state/pytest.lock` in the original session. From the worktree root:

```
flock /home/ahmad/Desktop/OS/state/pytest.lock env PYTHONPATH=<worktree>/src:<worktree> \
  /home/ahmad/Desktop/OS/.venv/bin/python scripts/voice_conditions.py --phrases safety --samples 1
```

(`--phrases phase7`, `--phrases core`, `--wake`; `--rescore <record>` rescores a record without audio.) Do not run these without Ahmad's word: the audio path is synthetic and plays nothing, but the run takes 9 to 29 minutes of CPU.
