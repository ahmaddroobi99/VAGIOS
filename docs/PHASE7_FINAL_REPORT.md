# Phase 7 — Final report (local release candidate)

**Branch:** `feat/phase7-bridge-memory` (worktree `.claude/worktrees/phase7`), from main `e8fc9a3`. **Not merged into
main, not pushed.** Briefs: Ahmad, 2026-11-04 (Phase 7 execution prompt) and 2026-11-06 (continue, validate,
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
- Nothing persisted holds a password, token, cookie, secret variable or credential URL (raw-byte tests); addresses go
  through `source_link`.
- File operations cannot delete, overwrite, follow links out of scope, or touch protected paths (hidden, secret,
  Voice OS state, git projects, `~/Documents/robotics-notes*.txt`); approval is bound to the exact plan.
- Agent jobs are read-only by construction and checked again (`unsafe()`) before every start; no Voice OS key is in
  their environment; tier 3.
- Found and fixed during integration: a fetched pick could be confirmed by a window whose title never changed;
  "go to the search bar" was taken by the new field phrase.

## 9. Recovery instructions

- Undo Phase 7 entirely: main is untouched (`e8fc9a3`); the branch can simply not be merged.
- Before-work checkpoints: `refs/checkpoints/phase7-wip-2026-11-06`, `refs/checkpoints/main-docs-2026-11-04`, and
  `state/backups/2026-11-06-phase7/`.
- File changes made by voice: "put everything back" (from the journal, after a restart too); journals in
  `state/fileops/`.
- Remembered context: "forget the context" or delete `state/context.sqlite3`; a corrupt one is set aside by itself.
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
4. Ahmad's word to merge `feat/phase7-bridge-memory` into `main`, and separately to push.
5. Clean-ups that need his word: old worktrees and branches (including the three Phase 7 stage branches, now merged
   into the Phase 7 branch).

## 12. Recommended Phase 8 priorities

1. Live evidence first: pairing, the live benchmark, microphone acceptance; fix what they find.
2. Recovery at window start for file batches and agent jobs (now at the next command).
3. The details window: show file-operation plans and agent-job answers (they are files today).
4. Add-on-side scroll-to-heading for "scroll to the X section" (now Ctrl+F), if live trials show the need.
5. Rotation of journals, job folders and the audit log.
