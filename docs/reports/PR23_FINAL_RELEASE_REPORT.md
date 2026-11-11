# PR #23 final release report

Written 2026-11-10 22:30–23:00 MST (times from `date`) by Claude Code, for Ahmad's release decision. Every number
below comes from a run or a file named next to it. Nothing here was tested on the live desktop, the microphone or a
paired Firefox Bridge.

**Decision: READY FOR HUMAN MERGE** (one-sentence reason: every release gate the automated suite can check is green, all eight
workstreams are integrated as reviewed, and no open item is a regression that this PR introduces). The open items in
section C and F stay open after the merge and are listed so the merge is made knowingly.

## A. Integration summary

- Branch `integrate/aios-all` (worktree `.claude/worktrees/integrate-all`), PR #23 into `main`
  (https://github.com/ahmaddroobi99/voice-os/pull/23).
- Base: `origin/main` = `b6d6c64`. The branch was built from that clean commit, not from the main checkout
  (which holds OpenAI Codex's uncommitted files and was not touched).
- Final commit: see section E (gate run at `dcffd0a`; the next commit adds only this report).
- Before this session PR #23 already held reviewed work: `feat/p8-contract` (M8.1 part 2, merged `b90df9b`),
  `fix/p7-form-submit` (`3d9554f`) and `docs/next-cycle` (`7633417`, `58b3d70`, `5fb899b`).

### The eight workstreams of this session

These are the eight pieces of work the usage limit stopped on 2026-11-08 at about 21:49 MST, finished and reviewed on
2026-11-10. Each review file is under `state/backups/program/` (not in git: `state/` is local).

| # | Workstream (branch) | Reviewed head | Merge commit | Tests it added or changed | Review |
|---|---|---|---|---|---|
| 1 | Old `voice-os listen` (`fix/sec-s1-legacy-cli-entry-points`): never presses Enter or writes into a terminal; the command line leaves the window's plan alone | `1adba08` | `e5ce2e8` | test_voice_os, test_autonomy | approve, round 1 (`security/batch-sec-s1-legacy-cli-entry-points.review.json`) |
| 2 | Developer command tiers (`fix/sec-s1-dev-command-tiers`): git fetch remotes, publish/install targets, `rev:path` secrets, links, `NAME=value` | `6b61d69` | `3ba2972` | test_commands (new), test_autonomy | approve, round 1 |
| 3 | Form press scope (`fix/sec-s1-form-press-scope`): read, fill, press only in the window and tab in front; one submit button bound | `c17785c` | `b983274` | test_form_target, test_form_fill_target, test_form_submit | approve, round 1 |
| 4 | Propose a change (`fix/sec-s1-propose-change-runner-files`): the model never changes files the tests or build run | `3376e13` | `8f7c203` | test_patches, test_patch_safety, test_fixes, test_autofix, test_devtools | approve, round 1 |
| 5 | Keys and menus (`fix/sec-s1-keys-and-menu-tiers`): Delete/Alt+letter tier 3, no Enter or Space in VS Code, no menu keys in dialogs, click anyway tier 3, bound chords allowlisted | `e26ecf0` | `65764fc` | test_keyactions, test_menus, test_click_tiers | approve, round 1 |
| 6 | Click tiers (`fix/sec-s1-click-tier-before-ask`): risky labels tier 3, confirm labels carry the dialog's words, browser file choosers refused | `2e60698` | `46b1fa6` | test_click_context (new), test_click_tiers, test_clicks | approve, round 1 |
| 7 | Context and project memory (`feat/p8-context-memory`): Codex's snapshot `887215c` ported onto M8.1 part 2 with every reviewed defect fixed | `2d29d85` | `2cbcc63` | test_contextstore, test_remember, test_contracts, test_capability_contract | approve, round 3 (`p8-context-memory.review3.json`; round 2 found a scope leak and a forget regression, both fixed) |
| 8 | S0 cloud secret withholding (`fix/sec-s0-cloud-secret-withholding`) | `da4d13c` | `1e6b2de` | test_secret_withholding (new), test_autonomy | approve, round 3 (`security/batch-sec-s0-cloud-secret-withholding.review.json`; rounds 1 and 2 each found a leak, both fixed) |

Every merge's second parent is exactly the reviewed head (checked with `git log --merges` and
`git merge-base --is-ancestor`). One commit was added after the merges: `dcffd0a` puts the three new security test
files into the safety category of `scripts/test_report.py` (the script refuses an uncategorised file).

### Conflict resolutions (merge `1e6b2de`)

Two files conflicted. Both were append-at-the-same-place conflicts: workstreams 7 and 8 each added text after the
same line. The resolution keeps the integration side first, then the S0 side, with no line changed.

- `docs/DECISIONS.md`: every line that `2cbcc63` added since `58b3d70` (61) and every line `da4d13c` added (62) is in
  the result. The entries read in date order: the two memory-port entries, then the S0 entry.
- `tests/test_autonomy.py`: all 82 lines from the integration side (`_command_line`, `CommandLinePlanTests`) and all
  26 from S0 (`ObserveTests`) are present as separate top-level definitions; ruff, mypy and the full suite pass.
- `ptt.py` stays at 1987 lines (its budget) and `autopilot.py` at 1092; neither grew.

Working tree: clean apart from the untracked `models` symlink to `/home/ahmad/Desktop/OS/models` (needed by the
speech-model tests, never committed).

## B. Quality assurance

| Metric | Evidence |
|---|---|
| Full suite at `1e6b2de` | 2020 passed, 0 failed, 0 errors, 0 skipped, 6079 subtests passed, 1 warning (a GLib deprecation), 187.74 s. `state/backups/program/fullrun-all-1e6b2de.txt` |
| Full suite at `dcffd0a` with a JUnit report (release gate) | 2020 passed, 0 failed, 0 errors, 0 skipped, 6079 subtests passed, 1 warning, 194.80 s, exit 0. `state/backups/program/release-pr23/fullrun-dcffd0a.txt`, `junit-dcffd0a.xml` |
| Earlier full runs on this branch today | `46b1fa6`: 1964 passed; `2cbcc63`: 1996 passed; 0 failed in both |
| Type checking | `mypy --strict src`: no issues in 118 source files |
| Linting | `ruff check src tests scripts`: all checks passed |
| Capability catalog | `scripts/capability_catalog.py --check`: docs/CAPABILITIES.md is up to date (146 capabilities) |
| Speech models present | yes (`models` symlink); the vocabulary tests ran, not skipped |
| CI | none: the repository has no `.github/workflows`, so GitHub reports no checks |

Per-category results (`scripts/test_report.py` over the JUnit report, `release-pr23/categories-dcffd0a.txt`):

| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 39 | 622 | 0 | 0 | 0 |
| integration | 9 | 158 | 0 | 0 | 0 |
| speech | 9 | 207 | 0 | 0 | 0 |
| browser | 12 | 203 | 0 | 0 | 0 |
| memory | 3 | 69 | 0 | 0 | 0 |
| safety | 31 | 586 | 0 | 0 | 0 |
| agents | 7 | 175 | 0 | 0 | 0 |
| **all** | 110 | 2020 | 0 | 0 | 0 |

JUnit totals: 8099 tests including subtests (2020 test cases, 6079 subtests), 0 failures, 0 errors, 0 skipped, 194.792 s.

What the categories cover, from `scripts/test_report.py`: *safety* holds approvals, target binding, cancel and Stop,
file operations, patches, forms, send and save verification, prepared specs, injection, secret withholding;
*browser* holds the Bridge protocol and results, page verification and the add-on; *memory* holds the context store,
recall and remember; *agents* holds agent jobs and pipelines, autofix, autonomy; *integration* holds the engine,
orchestrator, reliability, scenarios and schedules (crash, restart and recovery cases live in reliability, step
tokens, faults and target faults).

All of this is automated, against fakes of the desktop, browser, toolkit and models. It is not evidence about the
real desktop, the microphone or a paired Bridge (section D).

## C. Security assessment

### Third-review approval of the S0 fix (preserved)

From `state/backups/program/security/batch-sec-s0-cloud-secret-withholding.review.json` (round 3, approve). These
are review findings on the inputs tried, not a proof for all inputs:

- 31 secret shapes from round 2 pass on four routes: `_withhold` then scrub, scrub alone, `Assistant.ask` through a
  fake anthropic transport, and "explain the file" through a fake Groq model. Round 1's probes (paren, assist,
  variants) show no leaks.
- The literal prefilter gave identical output to the full pattern on 332 repository texts plus 20,000 random
  secret-shaped lines; it about halves the withholding time (10.1 s against 19.3 s in that comparison).
- Over-withholding is at the base level: patches, testgen and fixes refuse 37 of `src`'s 118 files, as on `58b3d70`.
- Real credential files stay refused (token.json, id_ed25519, .ssh/config, secrets/prod.env, credentials/aws.ini,
  keys/server.pem, .docker/config.json, kubeconfig); ordinary source files such as token.py are read.
- Probe scripts: `state/backups/program/security/s0-probes/`.

### Resolved in this PR (by workstream)

S0: quoted JSON keys, PEM bodies, URL passwords, token prefixes, values on later lines, plural names and Claude
prompts reaching cloud models; secret lines in the autopilot's screen text; credential files read aloud or matched by
search. S1: listen mode pressing Enter and typing into terminals; git fetch from any remote; publish and install
targets at tier 1–2; Delete and Alt+letter at tier 2; Enter or Space in VS Code confirming an unrelated picker; menu
keys into dialogs; click anyway at tier 2; risky click labels at tier 1; confirm buttons in push/delete dialogs at
tier 1; browser file choosers; form approvals bound only to the Firefox process; the model changing conftest.py and
other runner files. Memory: one project's items leaking into another, forget leaving copies, nothing restored after
a restart (each fixed and tested in workstream 7).

### Residual limitation A: unquoted credentials (accepted for this release, P1 next)

Observed 2026-11-10 22:3x on `1e6b2de` with a direct probe of `files._withhold` and `files.scrub_text`:

| Line | Withheld | Reaches a model |
|---|---|---|
| `password = hunter2` | yes | no |
| `password: hunter2` | yes | no |
| `passwords = hunter2` | no | yes |
| `api_keys = abcdef123456` | no | yes |

Only a plural name with an unquoted value after `=` gets through; the singular form and the colon form are caught,
and values with a known prefix (ghp_, sk-ant-, AKIA …) are caught whatever their name. In code the line is
indistinguishable from `tokens = parts`, which is why no global rule was added. Who controls the input: the person's
own project files. It is a credible disclosure path for an INI or `.properties` file that keeps a plural-named
unquoted value, and only when that file is sent to a cloud model ("explain the file", project bundles, patches) with
cloud file help on. `.env` files are refused by name. Not a regression (`b6d6c64` leaked far more), so it does not
block this PR. Next: count the shape in non-code files only (`.ini .cfg .conf .properties`), with a false-positive
corpus.

### Residual limitation B: Unicode look-alikes (accepted for this release, P2 next)

Observed with the same probe: `sessıon_ıd = "…"` (dotless ı) matches the full pattern but the prefilter skips the
line, so it is not withheld; `apı_key = "…"` is still caught (another needle hits); `pаssword = "…"` (Cyrillic а)
is missed by the full pattern too, so the look-alike problem is wider than the prefilter. Who controls the input:
for a secret to be missed this way, the *label next to the secret* must be written with look-alike letters. That
label is written by whoever wrote the secret, normally the person; a hostile page or file can only hide its own
text, not relabel the person's secret. Values with known prefixes are caught regardless. OCR of a screen produces
ASCII letters. So there is no credible path for an attacker to disclose the person's credential through it; the risk
is accidental, from the person's own unusual files. Next: fold ı/İ/ſ/K to ASCII and map common Cyrillic and Greek
look-alikes before both the prefilter and the full pattern, with tests.

### Open security findings this PR does not fix (pre-existing on main, still open after the merge)

The 2026-11-08 sweep planned 25 batches (114 items). Seven are done here. Open:

- **S1, three batches:** `sec-s1-click-resolution-page-names` (a click resolves against a page-supplied accessible
  name and the tier is not recomputed from the control found); `sec-s1-field-send-proof` (before the approved Enter
  the target field is proved only by window id and title; send and submit approvals carry empty arguments, so their
  digests do not name the text or box); `sec-s1-schedule-fire-binding` (a scheduled generic click fires unattended at
  tier 1 against whatever window is in front; schedules keep only words and are marked run before they run).
- **S2, twelve batches; S3, three batches:** listed in section F.

Records: `state/backups/program/security/batches.json`, `candidates.json`, `SWEEP_SUMMARY.md`.

## D. Operational readiness

| Area | Automated (fakes) | Simulated interaction | Real hardware or live | Human acceptance |
|---|---|---|---|---|
| Browser (Bridge, pages, forms) | pass (browser and safety categories) | synthetic Bridge protocol tests pass | **not done**: Bridge unpaired, no live Firefox run this session; the hidden-tab rule is unverified on real Firefox | pending (P7-1–4) |
| Persistent memory | pass (memory category) | restart and project-switch scenarios pass on temporary stores | the real `state/context.sqlite3` is already schema 2 (written 2026-11-10 21:02, most likely by the running Voice OS with Codex's edits); this branch never opened it | pending |
| Filesystem safeguards | pass (fileops, organize, patches, private_state, undo tests) | temporary folders only | not run on real folders | pending |
| Desktop autonomy (approvals bound to target and action, Stop, verified saves and sends, no silent repeats) | pass (safety, integration, agents) | KeyDesk/Desk fakes | not run on the live desktop | pending |
| Microphone | speech category passes (synthetic audio, golden phrases, Vosk vocabulary with models present) | synthetic-speech results only | **MIC-01–05 confirmed by Ahmad 2026-10-31; MIC-06–12 MANUAL-PENDING** (docs/KNOWN_LIMITS.md) | pending |
| Stability (two-hour run, memory pressure, earlyoom) | not run | not run | not run | pending |

No live desktop, microphone or Bridge action was performed. None of the automated passes above is evidence of
real-device acceptance.

## E. GitHub status

- PR: https://github.com/ahmaddroobi99/voice-os/pull/23, `integrate/aios-all` into `main`, mergeable (GitHub, 2026-11-10 22:3x).
- Final pushed commit: the commit that adds this report, on top of `dcffd0a` (the gate run's commit; the report
  commit changes only this file). Confirm with `git ls-remote origin integrate/aios-all`.
- CI: none configured (no workflows; GitHub reports no checks). The evidence is the local gate run in section B.
- Reviewers: the independent agent reviews listed in section A. No human review yet; Claude does not approve or merge.
- Merge readiness: ready for Ahmad's review and merge. Marked ready for review (no longer a draft).

## F. Phase 8 roadmap from here

Ordering principle: close the open S1 findings first (they are consequential-action gaps), then the residual secret
shapes, then the human gates that the code is waiting on, then the S2 batches by dependency. Existing plans:
docs/PHASE8_ROADMAP.md and docs/PROGRAM_PHASES_8_12.md; this list re-prioritises them on today's evidence.

### Follow-ups from the eight reviews (`state/backups/program/resume-2026-11-10/FOLLOWUPS.md`), classified

None is release-blocking: none is a regression this PR introduces and none is an open path to a consequential
action that main does not already have. Usability costs of the stricter tiers are listed as P2 so they are decided,
not forgotten.

| # | Finding | Component | Sev | Evidence | Correction | Size | Tests needed | Blocks? |
|---|---|---|---|---|---|---|---|---|
| F1 | "Continue", "Next", "Save" beside "Pay now" on an ordinary web page stay tier 1 (only ok/okay/yes carry the window's words outside dialogs) | clicks.py | P1 | click review (round 1) | carry page words for confirm labels on browser pages, using Bridge page text where paired | M | page-level checkout fixtures by words and by number | no (pre-existing) |
| F2 | Click word list gaps: destroy, terminate, withdraw, wire, bid, purge, drop table, invite, add card; confirm set lacks finish, run, start, go, retry, close | clicks.py | P1 | click review | extend CONSEQUENTIAL and the confirm set; golden checks for ordinary labels | S | WordlistGapTests extension | no |
| F3 | Plural unquoted credential (limitation A) | files.py | P1 | probe in section C | non-code-file rule | S–M | explain-file and Claude-path tests, false-positive corpus | no |
| F4 | Unicode look-alikes (limitation B) | files.py | P2 | probe in section C | fold look-alikes before both checks | S | look-alike corpus on four routes | no |
| F5 | A timed-out worker that kept a list or dict from the notes can still change it in place after its time limit | runtime.py, contextstore.py | P2 | review 3 probe `exports/p8cm-review2-probes/test_probe_nested.py` | on a project switch carry only items changed since the switching step began | M | the probe as a regression test | no (no production write of this kind found) |
| F6 | Two submit-like buttons refuse the form with no voice route | forms.py | P2 | form review | "approve submit <label>" bound in `_FormTarget` | M | form tests | no |
| F7 | Hidden-tab guard covers only document web/frame roles | forms.py | P2 | form review | treat any non-showing ancestor as hidden; check on live Firefox | S + live check | AT-SPI fixture | no |
| F8 | The spoken ask does not name the button | forms.py | P3 | form review | name it; update golden replies | S | golden tests | no |
| F9 | Listen mode types into non-terminal fields without field proof | dictate.py | P2 | listen review | withdraw `listen`, or require field proof (Ahmad's decision) | S | — | no |
| F10 | Runner deny-list misses .coveragerc, sitecustomize.py, Justfile, Taskfile, build.gradle, pom.xml | devtools.py | P2 | propose review | extend the list | S | DetectTests | no |
| F11 | Target names matched by substring (make installer-test, npm run release-notes, upload_test.py over-escalate) | commands.py | P2 | dev-command review | whole-word match | S | NamedEffectTests | no |
| F12 | Ahmad's own chords (Super+Up/Down → ~/.local/bin/win-up/down, Orca, Calculator, Music) refused when pressed by name | keyactions.py | P2 | keys review | allow by exact path (Ahmad's decision) | S | CustomCommandBindingTests | no |
| F13 | KP_Space uncaught; keys above tier 1 no longer repeat; file-manager Delete uses a name list | keyactions.py | P3 | keys review | add KP_Space; decide repeat policy; detect file managers by role | S | keyaction tests | no |
| F14 | Screen.words still writes DEBUG/latest.png for the add-on installer | screen.py | P2 | S0 report | use words_private there too | S | private-state test | no |
| F15 | Click tiers have no DECISIONS entry | docs | P3 | click report | write it | S | — | no |

### Task list

**P0 — consequential-action safety (before more autonomy)**

1. `sec-s1-field-send-proof` (4 items). Objective: prove the focused field before an approved Enter, and bind send and
   submit approvals to the text and box. Depends on M8.1 (in). Acceptance: each item reproduced on the base, fixed,
   independent review approve. Automated: send-verification, dictation and task-approval tests. Human: send a test
   message in a chat page with the Bridge paired. Deliverable: reviewed branch merged into the next combined branch.
2. `sec-s1-click-resolution-page-names` (2 items). Objective: recompute the tier from the control actually found;
   page-supplied names never lower it. Depends on workstream 6 (in). Automated: clicks, Bridge protocol, add-on JS
   harness. Human: one paired-Bridge click on a test page.
3. `sec-s1-schedule-fire-binding` (3 items). Objective: a schedule fires only the bound, prepared spec; generic clicks
   are not schedulable unattended; mark run after the run. Automated: schedules, action specs. Human: one scheduled
   harmless action observed.

**P1 — security hardening and correctness**

4. Secret detection: F3, then a regression corpus (real-world config shapes, false-positive corpus from this repo and
   two open-source projects), measured on the four routes. Acceptance: no leak in the corpus, refused-file count not
   above 37/118.
5. Clicks: F1, F2.
6. S2 batches in dependency order (from batches.json): cloud-route-consent; approvals-and-audit; step-timeouts-and-stop;
   file-effects; agent-jobs-lifecycle then agent-pipelines-robustness; schedule-concurrency-parsing (after P0-3);
   bridge-addon-snapshot then browser-navigation-proof; perception-verification; addon-install-hardening;
   memory-write-and-forget (after workstream 7, now in).

**P1 — human gates the code is waiting on (Ahmad)**

7. Firefox Bridge: pair it, run P7-1–4 and the browser trials (docs/PHASE7_BROWSER_TRIALS.md); then connection
   recovery and in-page verification on the live page; a long-running reliability run.
8. Microphone: MIC-06–12 and Test I (docs/PHASE7_MICROPHONE_ACCEPTANCE.md); then wake-word and command-accuracy
   measurements with recorded results; recovery after unplugging the microphone.
9. Memory on the real store: back up, run the branch, check that items return after a restart and that "forget that"
   removes them.

**P2 — stability, performance, usability**

10. Two-hour endurance run with `scripts/soak.py`, memory-pressure and earlyoom logging, leak detection (RSS and fds
    over time); crash-safe recovery checks. Acceptance: no growth beyond an agreed bound, no session logout.
11. Performance against the Stage 0 baseline (355 µs per phrase planning, 39.5 MiB, docs/NEXT_DEVELOPMENT_BASELINE.md):
    command latency, Bridge response latency, startup time, secret-withholding cost (1.49 s over 231 files after the
    prefilter). `scripts/perf_probe.py`.
12. F4–F14 above; S3 batches (memory-durability-retention, autopilot-reporting, process-and-git-hardening).

## G. Human acceptance checklist (Ahmad; not done on your behalf)

Run these from a terminal. None of them was run by Claude.

1. Back up the memory store before running the branch (schema 2 is one-way):
   `cp -a /home/ahmad/Desktop/OS/state/context.sqlite3 /home/ahmad/Desktop/OS/state/context.sqlite3.bak-$(date +%F)`
2. Review and merge PR #23 on GitHub (https://github.com/ahmaddroobi99/voice-os/pull/23). It merges cleanly into
   `main`. Codex's uncommitted files are still in the main checkout; decide what to do with them before
   `git pull` there (the branch `codex/p8-context-memory` = `887215c` is a snapshot of them, and workstream 7 ports
   that work). `git -C /home/ahmad/Desktop/OS status` shows them.
3. After pulling main, run the suite once: `cd /home/ahmad/Desktop/OS && .venv/bin/python -m pytest -q -p no:cacheprovider`
   (expect about 2020 passed).
4. Restart Voice OS from main (stop the running one first; SIGTERM is the clean stop), then try, with harmless targets:
   - "click continue" in a dialog that mentions push: it must ask "approve submit".
   - "press delete" in Mousepad: it must ask "approve submit"; in Thunar it must refuse.
   - "explain the file" on a test file holding `"api_key": "invented"`: the reply must not contain the value.
   - In a project, open a file, switch project, then "what was I doing": nothing from the first project.
5. Microphone: `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`
   and record the results in docs/PHASE7_MICROPHONE_ACCEPTANCE.md.
6. Bridge: pair it, then P7-1–4 from docs/PHASE7_MICROPHONE_ACCEPTANCE.md and the trials in
   docs/PHASE7_BROWSER_TRIALS.md.
7. Decisions only you can make: F9 (keep or withdraw `listen`), F12 (allow your own chords), and whether the stricter
   tiers in section F's P2 rows cost too much in daily use.
