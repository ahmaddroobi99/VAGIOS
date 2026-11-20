# Phase 7 — Final report (local release candidate)

## Status on 2026-11-08

Everything after this section is the report as it stood at the release-candidate stage (2026-11-06, commit dbde9cb). It is
kept as the record of that stage and is not rewritten. Where it says "not merged, not pushed", "1470 passed" or "local",
that was true then. This section is the current state, from `git` and `gh` (read only) on 2026-11-08. It was written at
the same time as the documents it links to.

**Phase 7 is in `main`.**
- The branch was pushed on 2026-11-06 at 22:26 MST (`git push -u origin feat/phase7-bridge-memory`; `main` was pushed at
  22:26:24, `542dd22..e8fc9a3`, per `docs/TESTLOG.md`). Pull request 6, "Phase 7: Firefox Bridge, verified web picks, memory,
  reversible file operations, agent jobs", was opened at 22:26:53 MST.
- Ahmad merged pull requests 6 to 14 on GitHub on 2026-11-07 between 08:50 and 08:58 MST. The Phase 7 work itself entered
  `main` with pull request 7 (`fix/p7-memory`, merge 43e3617, 08:50:11, 40 commits, whose branch history held the Phase 7
  work) and pull request 6 (merge b190ffe, 08:50:54, the last two commits). Pull requests 8 to 14 added the first fixes.
- One of those merges (71c9c72, a GitHub web merge) left an unterminated docstring in `src/voice_os/report.py`, so `main` did
  not import. Pull request 15 (c859e5d, merge a4bf428, 2026-11-08 13:45:20 MST) repaired it.
- Pull request 16, "Phase 7 closure" (merge e1b9358, 2026-11-08 14:45:16 MST), added the safety fixes for REQ-P7-001 to 005, the
  remaining reviewed fixes and the Phase 8 design. Pull requests 17 to 20 (Phases 9, 10, 12 and 8, 15:17 to 16:24 MST) came
  after. `main` is 4b3efc8 (merge of pull request 20, 2026-11-08 16:24:44 MST).
- Details, merge by merge: `docs/PHASE7_INTEGRATION_REPORT.md`.

**Latest full-suite result on `main` with a record.** `state/backups/program/junit-p8a-02301a7.xml`: 1741 test cases, 4997
subtests, 0 failed, 0 errors, 0 skipped (run started 2026-11-08 16:21:11 MST, 180.8 s). It belongs to commit 02301a7, the
second parent of the merge 4b3efc8; `git diff --stat 02301a7 4b3efc8` prints nothing, so `main` has the same files.
`docs/TESTLOG.md` has no entry that describes this run. The last run in the TESTLOG for the Phase 7 closure is 87cc695: 1611
passed, 4880 subtests, 0 failed, `mypy --strict src` no issues (111 files), `ruff check src tests scripts` clean. The count
in section 4 below (1470) is the release-candidate figure. I read these records; I did not re-run the suite.

**Acceptance that remains pending (none has a record; none is marked passed anywhere):**
1. The Firefox Bridge has not been paired, so the live Bridge checks P7-1 to P7-4 and the 20 live browser trials
   (`scripts/browser_trials.py --live --yes-drive-my-desktop`) have not run. Only the simulated 20-trial run exists.
2. Microphone acceptance: MIC-06 to MIC-12 and Test I (`docs/PHASE7_MICROPHONE_ACCEPTANCE.md`). The synthetic-speech results
   are not microphone results.
3. One approved live coding-agent job (it calls the agents' APIs and needs Ahmad's word).
Also open from the records: the form-submit path (`forms.py` `confirm_submit`) did not get REQ-P7-002's treatment; the
work-in-progress commits on the `fix/p7-*` branches are not merged; the live steps in `docs/phase7/memory.md`, `fileops.md`
and `agents.md`.

**Where each status stands, in the words Ahmad asked to keep apart.** Implemented and Automatically tested: the features in
section 1, with the fixes of the audit (`docs/PHASE7_AUDIT_FINDINGS.md`). Live tested: none. User accepted: none. Blocked or
pending: items 1 to 3 above.

**Documents written with this status** (written at the same time by other writers):
- [PHASE7_ACCEPTANCE_MATRIX.md](PHASE7_ACCEPTANCE_MATRIX.md): one row per feature area and per requirement REQ-P7-001 to 007, with the status words kept apart.
- [PHASE7_FINAL_ACCEPTANCE.md](PHASE7_FINAL_ACCEPTANCE.md): the acceptance procedures only Ahmad can run (real desktop, microphone, paired add-on).
- [PHASE7_AUDIT_FINDINGS.md](PHASE7_AUDIT_FINDINGS.md): 173 audit findings, their verification, fixes and reviews, generated from the records.
- [PHASE7_SECURITY_REVIEW.md](PHASE7_SECURITY_REVIEW.md): the combined implementation reviewed for ten classes, and a scan of the repository history for credentials.
- [PHASE7_INTEGRATION_REPORT.md](PHASE7_INTEGRATION_REPORT.md): how Phase 7 reached `main`.
- [PHASE7_BROWSER_TRIALS.md](PHASE7_BROWSER_TRIALS.md): the 20 browser navigation trials (simulated run; live run not done).
- [PHASE7_SPEECH_RESULTS.md](PHASE7_SPEECH_RESULTS.md): synthetic speech results (not microphone acceptance).

**Correction of estimated times.** Two test-log entries of 2026-11-06 carried times that were estimates, not clock readings;
`docs/TESTLOG.md`, entry "Correction (written 2026-11-06 22:52 MST) — estimated times in two earlier entries", made in commit
a3cf624 (2026-11-06 22:50:46 MST by git), gives the supported window (development 21:09 to 22:01, integration and final
checks 22:02 to 22:15 on 2026-11-06).

---

## Release-candidate report, as written on 2026-11-06

**Branch:** `feat/phase7-bridge-memory` (worktree `.claude/worktrees/phase7`), from main `e8fc9a3`. **At the time this
report was written (2026-11-06, last commit dbde9cb at 22:15:51 MST) the branch was not merged into main and not pushed.
Both statements are out of date: see "Status on 2026-11-08" above.** Briefs: Ahmad, 2026-11-04 (Phase 7 execution prompt) and 2026-11-06 (continue, validate,
complete). Engineering work is done to the extent the repository's gates allow; **acceptance is not complete**: the
live and human-only checks below are pending.

## 1. Features completed

| Area | What it does now | Where |
|---|---|---|
| Firefox Bridge | Web results, buttons and fields from the paired add-on: exact links, clicked at their own place, re-located just before the click; protocol v2 (tab facts, tab-list reports for PDFs, page text); OCR and the accessibility tree stay the fallback, and which source acted (and why the add-on was not used) is in the evidence | `bridge.py`, `pagecontrol.py`, `clicks.py`, `browse.py`, add-on 0.2.0 |
| Browser verification | Every web pick judged on address (exact or shown, redirect history), title, tab, content: SUCCESS / FAILURE / UNCERTAIN; uncertain is never said as opened | `pageverify.py` |
| Semantic targets | "find the search box" (text fields only), "select the documentation tab", "read this article", alongside "click the X button", "open the second result", "scroll to the X section" | `controls.py`, `clicks.py` |
| Persistent context | Folder, file, results, opened page, summaries kept across restarts (7 days, sanitized, secure delete); "what do you remember", "forget that", "clear this task context", "open it again", "summarize it"; corrupt state databases set aside, not fatal | `contextstore.py`, `remember.py`, `paths.set_aside` |
| Safe file operations | "organize my robotics notes", "move these documents into a folder called …", "rename these files consistently", "put everything back", "what did you do with my files": plan → preview → approve (bound to the plan's digest) → write-ahead journal → no-replace rename → verify → undo, also after a restart; nothing is ever deleted or overwritten | `fileplan.py`, `filejournal.py`, `fileops.py` |
| Preview before approval | A step can say what it will do before "Say approve"; saving summaries is tier 2 with that preview | `registry.Capability.preview`, `runtime.py`, `makefiles.py` |
| Cross-application goals | "research <topic>, summarize three useful papers, and save the results in my notes" by recipe; verified picks; preview + approve before the file; one retry after a cancellable 2 s wait | `recipes.py`, `autopilot.py` |
| Terminal agents | With no terminal running the agent: Claude Code / Codex as read-only jobs (tier 3), tracked, cancellable (also by Stop), answers read back as data; the Phase 6 terminal path unchanged | `agentjobs.py`, `ptt.py`, `termagents.py` |
| Measurement tools | 20-trial navigation benchmark (simulated with known truth; live on request), build performance probe, Phase 7 phrases in the synthetic speech evaluation | `tests/test_browser_trials.py`, `scripts/browser_trials.py`, `scripts/perf_probe.py`, `scripts/voice_eval.py` |

## 2. Architecture changes

`docs/ARCHITECTURE.md` §16. No new service, port, dependency or background process: the Bridge listener is the
existing opt-in one (`./voice-os bridge on`); agent jobs are child processes of Voice OS that Stop ends, and quitting
Voice OS ends them too (they run in their own session; only a Voice OS killed outright leaves one running). New state:
`state/context.sqlite3`, `state/fileops/`, `state/agentjobs/` (all mode 600, folders 700).

## 3. Important design decisions

In `docs/DECISIONS.md` (2026-11-06 entries) and per area in `docs/phase7/{browser,memory,fileops,agents}.md`. The ones
that change behaviour: the add-on still never clicks; link destinations are hints, never targets; uncertain pages are
never "opened"; `save_summary_file` tier 1 → 2 with a preview; moves by `renameat2(RENAME_NOREPLACE)` (not
link-then-unlink); agent jobs read-only with `--restricted` / `--ignore-user-config` (a repository's own settings
hooks and the user's MCP servers would otherwise run outside the read-only intent).

## 4. Tests executed and exact results

| Check | Result |
|---|---|
| Full suite, final (`flock state/pytest.lock .venv/bin/python -m pytest -q -p no:cacheprovider`) | 1470 passed, 4620 subtests (§4a) |
| `mypy --strict src` | no issues, 111 source files |
| `ruff check src tests scripts` | all checks passed |
| New test files | test_bridge_results, test_bridge_protocol, test_pageverify, test_browser_trials, test_phase7_flow, test_contextstore, test_remember, test_fileops, test_agentjobs |
| Simulated navigation benchmark (20 trials, known truth) | 20/20 correct; verified success 14/14; **0 false successes**; fallback 4/20 (OCR trials); 0 retries |
| End-to-end goal on stand-ins | research → 2 verified picks → 2 summaries → preview → approve → file bytes as expected → remembered after restart |
| Phrase corpus | 678 → 706 recorded phrases; no recorded meaning changed except where noted in DECISIONS |
| Synthetic speech, Phase 7 phrases | commands 149/150, page 142/150 (§4b) |
| Secrets scan of the diff | only test fixtures (fake keys used to test redaction); no state, model, token or database file committed |

### 4a. Full suite

Final run at 09f54c4 (after every merge and fix): **1470 passed, 4620 subtests, 1 warning** (a GLib deprecation that
was there before Phase 7), 131.5 s. Baseline at e8fc9a3: 1317 passed, 3793 subtests. Earlier points: 1345 + 1
failed before the merges (fixed, 6b19b08), 1380 after the memory merge, 1413 after the agent-job merge, 1468 after
the file-operations merge.

### 4b. Synthetic speech (Piper → Vosk small model, not a microphone)

`scripts/voice_eval.py 3` on the 25 Phase 7 phrases, two voices, three samples each (150 per grammar): before the
mishearing fixes **commands 145/150, page 133/150**; after (09f54c4) **commands 149/150, page 142/150**, decode median
0.178 s. Piper's synthesis varies run to run, so the two runs are indicative, not a controlled comparison. Left: long
"ask codex to …" sentences heard with words changed ("… explain the failing test"), and on the page grammar "forget
that" heard as "for death death", "these" as "his". This is not microphone acceptance.

## 5. Performance measurements

`scripts/perf_probe.py --runs 5`, same machine, under the shared lock; medians of 5 fresh processes (baseline at 21:3x, Phase 7 after all merges). The planning sets differ by the 28 new phrases. For scale: the running window (main build) had 222 MiB resident after 40 min and 170 MiB after 82 min (`ps -o rss`, pid 3218); Phase 7 adds no background process, so its standing cost is these deltas plus the small context database.

| Metric | Baseline (main e8fc9a3) | Phase 7 | Change |
|---|---|---|---|
| Import of the window module | 0.208 s | 0.224 s | +0.016 s (+8 %) |
| Actor setup (stand-in desktop) | 0.4 ms | 0.8 ms | +0.4 ms (three new packs) |
| Planning, median / p95 / max per phrase | 272.6 / 406.2 / 1209.4 µs (678 phrases) | 287.1 / 442.5 / 1371.3 µs (706 phrases) | +5 % median, +9 % p95 |
| Process memory after setup and planning | 36.7 MiB | 38.7 MiB | +2.0 MiB |
| Browser navigation (live) | Phase 6: pick-by-meaning median 14.4 s (6 runs) | **not measured** (live run pending) | — |
| Navigation decision logic (simulated) | — | median 0.006 s, p95 0.306 s | — |
| Context write-through, one item (ext4) | — | 5.85 ms median, 6.86 ms p95 | — |
| Stop → agent job gone | — | 31.8 ms median (exits on SIGTERM); 427 ms (ignores it) | — |
| Recovery | restart tests pass (tasks, autopilot, context, file journal) | same, plus file-batch and agent-job recovery | — |

## 6. Known limitations

- Live Bridge behaviour is unverified until the add-on is paired; Firefox's PDF viewer gives address and title only;
  server-side redirects that never commit a URL are not in the tab history.
- The live 20-trial benchmark was not run (it takes over the desktop for several minutes).
- Agent jobs never ran against a real request (doing so calls the agents' APIs): stdin prompts, plan-mode output,
  `--restricted` with the OAuth login, and Codex's login with `--ignore-user-config` are unverified.
- File operations: files only (no folders), 4 levels deep, one undo per batch; crash recovery runs at the next file
  command, not at window start; the 15 s approval is short for a long list (the list is in a file).
- Memory: secure delete covers the database file, not freed journal blocks or SSD remapping; some harmless text that
  looks like a secret is refused (kept in the session only); the audit log is never rewritten by "forget".
- Each area's own list: `docs/phase7/*.md`.

## 7. Pending physical and human acceptance (MANUAL-PENDING; none of these is passed)

`docs/PHASE7_MICROPHONE_ACCEPTANCE.md`: MIC-06–12, Test I (Phase 6 goals by voice), P7-1–4 (Bridge, after pairing).
Also: the live benchmark; one approved live agent job; the live steps in `docs/phase7/memory.md`,
`docs/phase7/fileops.md` (scratch folder), `docs/phase7/agents.md`.

## 8. Security review findings

- No new network listener; the Bridge stays opt-in, loopback-only, token-paired; the add-on gained no permission.
- Page text, link names and agent answers are data: read out, never followed (tests feed injected instructions).
- Nothing persisted holds a password, token, cookie, secret variable or credential URL of the shapes the sanitizer
  knows (raw-byte tests); addresses go through `source_link`. (2026-11-11: a blocklist of known shapes, not proof
  that no secret can be kept; see `docs/architecture/security.md`.)
- File operations cannot delete, overwrite, follow links out of scope, or touch protected paths (hidden, secret,
  Voice OS state, git projects, `~/Documents/robotics-notes*.txt`); approval is bound to the exact plan.
- Agent jobs are read-only by construction and checked again (`unsafe()`) before every start; no Voice OS key is in
  their environment; tier 3.
- Found and fixed during integration: a fetched pick could be confirmed by a window whose title never changed;
  "go to the search bar" was taken by the new field phrase.

## 9. Recovery instructions

- Undo Phase 7 entirely: main is untouched (`e8fc9a3`); the branch can simply not be merged. [Out of date: Phase 7 was merged on 2026-11-07, see Status on 2026-11-08]
- Before-work checkpoints: `refs/checkpoints/phase7-wip-2026-11-06`, `refs/checkpoints/main-docs-2026-11-04`, and
  `state/backups/2026-11-06-phase7/`.
- File changes made by voice: "put everything back" (from the journal, after a restart too); journals in
  `state/fileops/`.
- Remembered context: "forget the context" or delete `state/context.sqlite3` while Voice OS is stopped (deleted while
  it runs, the file is made again, empty and private, at the next write, and what the session still holds stays
  until the restart); a corrupt one is set aside by itself and the copy deleted after 7 days or by "forget the
  context".
- A running agent job: Stop, or "cancel the codex job".

## 10. Commits

On the branch (first parent, oldest first): c4290f4 docs repair · 8f66b96 Bridge results · acd0894 protocol v2 ·
1241e4a pageverify · c0ce2ba benchmark · 5808c44 microphone procedures · ab4b779 perf probe · 0f27962 papers recipe and
retry wait · e2678ff search box / tab / article · f0b23f2 status · 8d0d9e6 browser notes · 6b19b08 search-bar fix ·
08fa890 merge memory (73b8078, 2eae0b6, e64ca32, 2f1f849) · 92f0035 test fake fix · 0a12623 preview before approval ·
27fb4bd merge agent jobs (45e4f59, 9e53552, 9761c5a, 6b4f4e1, bbb5e31) · fffa742 decisions and test log · 73a6d07
fetched-pick fix · f215088 merge file operations (f37a02f, 187bc46, 50662da, a07f6a8, 77308f7, 4032dcb) · 2b56a32
catalog · 5b47825 end-to-end flow · ebc0da0 user guide and architecture · 09f54c4 mishearing fixes · and the
commit of this report.

## 11. Remaining work

1. Ahmad: pair the Bridge, then P7-1–4 and the live benchmark (`scripts/browser_trials.py --live
   --yes-drive-my-desktop`).
2. Ahmad: microphone acceptance (MIC-06–12, Test I).
3. Ahmad's word for one live agent job (it sends a request to Anthropic's / OpenAI's service).
4. Ahmad's word to merge `feat/phase7-bridge-memory` into `main`, and separately to push. [Out of date: Phase 7 was merged on 2026-11-07, see Status on 2026-11-08]
5. Clean-ups that need his word: old worktrees and branches (including the three Phase 7 stage branches, now merged
   into the Phase 7 branch).

## 12. Recommended Phase 8 priorities

1. Live evidence first: pairing, the live benchmark, microphone acceptance; fix what they find.
2. Recovery at window start for file batches and agent jobs (now at the next command).
3. The details window: show file-operation plans and agent-job answers (they are files today).
4. Add-on-side scroll-to-heading for "scroll to the X section" (now Ctrl+F), if live trials show the need.
5. Rotation of journals, job folders and the audit log.
