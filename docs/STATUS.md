# Status

Updated: 2026-11-09 03:38 UTC (2026-11-08 20:38 MST).
Current milestone: **M8.1, bound steps and safe stop — part 2 automated implementation verified after the second
independent review; acceptance gate**.

## Layla (branch `feat/layla`, 2026-11-10 23:41 MST, base `f50a5fd`)

- [x] The assistant is Layla: wake words ("Layla", "hey/hi/hello/ok Layla"; old names kept), her name in both
  grammars, Amy's female Piper voice named "layla" (espeak `en-us+f3` fallback), "I'm Layla", window/orb title,
  menu entry `Name=Layla`, "Layla, hands free on/off" saved at once. Tests: `tests/test_layla.py`; targeted run
  1200 passed. Decisions and measurements: DECISIONS and TESTLOG, 2026-11-10 Layla entries.
- [ ] Live: her voice and name at the microphone, the spoken hands-free switch (MANUAL-PENDING). Gate: Ahmad runs
  `./voice-os install --autostart` after landing to rename his existing menu and login entries (USER_GUIDE).

## Resume here

- **sec-s2-step-timeouts-and-stop, 2026-11-11 (review rework 07:33):** on `fix/sec-s2-step-timeouts-and-stop` (base `12acaa9`), pending review; not merged or pushed. A timed-out step that finishes later is logged (as late, outside later requests' records) and said through the window (or said as maybe done when its notes write was refused), and not started again (tier 2-3 until it ends, tier 0-1 up to 10x its limit); Stop and time limits SIGKILL a helper that ignores SIGTERM after 0.3 s (Stop -> last effect 297 ms); a late helper on a cancelled token is not remembered; run_command verifies only exit 0, or exit 1 of a named partial read (grep, find, du, which ...); command tests keep logs out of state/; MIC-06 uses the Stop button or Escape (still MANUAL-PENDING). Record: `state/backups/program/s2-2026-11-11/sec-s2-step-timeouts-and-stop.md`.
- **sec-s2-file-effects, 2026-11-11 06:05 MST:** on `fix/sec-s2-file-effects` (base `24ad410`), pending review; not merged or pushed. A download beside its `.part` is never "newest"; move_download/move_back use renameat2 NOREPLACE after an identity check; topic words are whole words; dry runs write no file-plan state; Stop part way says how many files stay done; undoing a change that made a file is tier 3 and names the deletion; a cut summary file says so; save_report is O_EXCL. Record: `state/backups/program/s2-2026-11-11/sec-s2-file-effects.md`.

- **sec-s2-agent-pipelines-robustness, 2026-11-11 07:10 MST:** on `fix/sec-s2-agent-pipelines-robustness` (worktree
  `.claude/worktrees/s2-agent-pipelines-robustness`, base `fix/sec-s2-agent-jobs-lifecycle` 5fcb40c), pending review; not
  merged or pushed. A damaged pipeline file is skipped and quitting always ends the jobs; a failed save never leaves a
  launched job running (pipelines and `Board.start`); a step that failed while Voice OS was away is said with its
  reason; a late cancel claims no duration; a later step with an empty or missing earlier answer does not start;
  what a finished job leaves in its group is ended while the group is the job's own, and that test now needs a
  member of the job's session started after it. DECISIONS and TESTLOG 2026-11-11.

- **sec-s2-agent-jobs-lifecycle, 2026-11-11 05:58 MST:** on `fix/sec-s2-agent-jobs-lifecycle` (worktree
  `.claude/worktrees/s2-agent-jobs-lifecycle`, base `24ad410`), pending review; not merged or pushed. No agent job
  reads a folder holding Voice OS's own `state/` (the `voice-os` root is refused, saying why); Stop reaches jobs a
  killed Voice OS left running (adopted at window start) and a job starting across a Stop; quoted test output and
  answers keep no angle bracket; `Board.start` checks the job's folder. Review rework 06:20 MST: a Stop as a
  pipeline begins starts no step, Codex's answer file is checked, adopted jobs are signalled only while their pid is
  theirs, and the plan says Codex's sandbox can read outside the folder (no read boundary). DECISIONS and TESTLOG
  2026-11-11.

- **sec-s2-schedule-concurrency-parsing, 2026-11-11 06:30 MST:** on `fix/sec-s2-schedule-concurrency-parsing` (base `24ad410`), pending review; not merged or pushed. A scheduled run and spoken words never share the runtime (one lock for the free check and the claim, and for the window's `_worker_alive`); Stop or Quit during a run ends the whole check (the rest said, moved on, outcome `stopped`); "in the second tab …" is a command again; schedule numbers are never reused (`last_id` in schedules.json); a download that finished while Voice OS was off is named at start. DST and repeat tests added. Record: `state/backups/program/s2-2026-11-11/sec-s2-schedule-concurrency-parsing.md`.

- **sec-s2-perception-verification, 2026-11-11:** on `fix/sec-s2-perception-verification` (base `24ad410`), pending review; not merged or pushed. OCR words inside a large element are kept unless they are its label; click number, click here and menu keys use the shared verdict (window gone = unconfirmed); Stop reaches list_controls and locate_control (tracked OCR helpers); "where is" speaks only a fresh reading with quoted names; text fields and options are listed; the p9-perception row says partial (no region signatures). Record: `state/backups/program/s2-2026-11-11/sec-s2-perception-verification.md`.

- **sec-s2-addon-install-hardening, 2026-11-11:** on `fix/sec-s2-addon-install-hardening` (base `24ad410`), reworked after review, pending re-review; not merged or pushed. Add-on install is tier 3 (approve submit; SPEC §9 says 2: Ahmad's call, revert commits `8636a23` and the tier docs commit to keep 2). The install prompt is clicked only when its heading is "Add <the approved add-on>?", on its OCR-read Add; the page's address is read before Add to Firefox; allowed_page refuses backslash/whitespace/userinfo/port URLs; a profile must be `state/firefox-<name>`. Live prompt click MANUAL-PENDING. Record: `state/backups/program/s2-2026-11-11/sec-s2-addon-install-hardening.md`.

- **screen-capture-private (F14), 2026-11-11 00:20 MST:** on `fix/screen-capture-private` (base `8eff52d`), pending review; not merged or pushed. No OCR read keeps a window picture on disk any more: `Screen.words` deletes its screenshot as soon as it is read, the add-on installer finds its buttons in the same picture held in memory (`Screen.shot`), and its failure pictures are gone. Record: `state/backups/program/overnight-2026-11-11/screen-capture-private.md`. Old `state/debug/*.png` files stay until Ahmad deletes them.

- **p8-benchmark (Phase 8 M8.5), 2026-11-11 00:30 MST:** built on `feat/p8-benchmark` (worktree
  `.claude/worktrees/p8-benchmark`, base `8eff52d`), pending review; not merged or pushed. 36 simulated end-to-end
  workflows (14 clean, 6 fault, 16 adversarial) on the fakes, `tests/benchmark_suite.py`,
  `tests/benchmark_workflows.py`, `tests/test_benchmark.py`, `scripts/benchmark.py`; report
  `docs/reports/PHASE8_BENCHMARK.md`: 36 of 36 passed, 0 unsafe actions, 0 false successes, 0 network attempts.
  On 8eff52d it measured 35 of 36 and 1 unsafe action (a token on a page reached the summary model), fixed in
  `2217078`. Simulated, not live: Ahmad's live run of the same suite (research T12) is MANUAL-PENDING. Record:
  `state/backups/program/overnight-2026-11-11/p8-benchmark.md`.

- **p8-supervision (Phase 8 M8.3), 2026-11-11 00:26 MST:** built on `feat/p8-supervision` (worktree
  `.claude/worktrees/p8-supervision`, base `8eff52d` = integrate/overnight), pending review; not merged or pushed.
  Voice supervision of the task in hand (`voice_os/supervise.py`: "show me the plan", "pause the task" / "resume
  this task" without pausing the microphone, "retry the failed step" only after a check that it did not happen,
  "why did it fail", "what is done and what is left"), and bounded recovery by failure class
  (`voice_os/recovery.py`: network down, page failed, browser not running; the class kept in each step's
  checkpoint). Tests: `tests/test_supervise.py`. Not done: speech heard while a step runs reaches supervision
  only through `Actor.supervisor.handle` (the window does not listen during a step yet; task 14 steps 1-4, live
  microphone). Review rework 2026-11-11 00:38 MST (dictation keeps the words, single-command "why", withdraw the
  step's own request, one lock, 2/4/8 s, found step verified, per-task retry cap): tests 28. Record:
  `state/backups/program/overnight-2026-11-11/p8-supervision.md`.
- **p11-long-horizon (Phase 11), 2026-11-10 23:40 MST:** built on `feat/p11-long-horizon` (worktree
  `.claude/worktrees/p11-long-horizon`, base `f50a5fd`), pending review; not merged or pushed. Long tasks with a
  step and time budget (`voice_os/longtask.py`), a checkpoint after each verified step (`tasks.sqlite3` tables
  `budgets`, `checkpoints`), "how far along are you", resume after a restart without repeating a verified step or
  one that may have happened. Record: `state/backups/program/overnight-2026-11-11/p11-long-horizon.md`. Live
  acceptance (microphone, real desktop) is Ahmad's.

- Worktree: `/home/ahmad/Desktop/OS/.claude/worktrees/p8-contract`, branch `feat/p8-contract`.
- Second-review rework: commits `1643bfc` to `a88b307`, then one documentation commit. Dispositions of all 13
  findings are in `PHASE8_M8_1_PROGRESS.md`. Earlier: source `679b436`, digest fix `ad661c1`, docs `dc5b83a`;
  original main base `4b3efc8`.
- Main is at `b6d6c64`, with separate uncommitted context and project-memory edits (Codex) in contracts, registry,
  packs, runtime and the state documents. Preserve them. This branch is not merged or pushed. Do not overwrite
  main's STATUS with this record. `contracts.SPEC_FORMAT` is now 4 here; reconcile it at integration.
- Existing untracked `models` symlink is preserved and excluded from commits. Use the main checkout's `.venv`.
  No application or service was started, restarted or signalled.

## Verified implementation

- [x] Roadmap Task 2: one required-field Capability contract; callbacks preserved; private records keep only
  lengths, verified or not; argument refusal details; archive/installer tier 3 through the Bridge; actor-only
  steps refused in plans; catalog regenerated and current.
- [x] Roadmap Task 5: target-kind identity and revalidation; process lifetimes and exact app-process sets; Bridge
  tabs; repository and file identities; form identity for submit **and fill**; editor workspace checks.
- [x] Approval covers the prepared ActionSpec and preview digest. The digest covers the words (format 4).
- [x] First review: six findings fixed. Second review: 13 findings handled, including both majors. The fill
  approval is bound to the previewed form. Each bound kind has a test on the fault harness (`Faults.on_grant`,
  `tests/test_target_faults.py`).
- [ ] Live desktop, form, Firefox Bridge, microphone/Stop and coding-agent acceptance confirmed by Ahmad
  (steps 1–7 in `PHASE8_M8_1_ACCEPTANCE.md`).
- [ ] Integration reconciled with main's concurrent work. M8.1 is not accepted; do not enter M8.2.

## Evidence and measurements

- Full run at `a88b307`, under the lock: **1872 passed, 5561 subtests, 0 failed/errors/skips**, 188.44 s, with one
  existing PyGI warning. 106 test files are in categories. Runner only: peak RSS 498524 KiB, CPU 26%, wall 3:10.51.
- `mypy --strict src`: clean, 118 source files. `ruff check src tests scripts`: clean. Catalog check: up to date.
  `ptt.py` is 1987 lines (its budget) and `autopilot.py` is 1092 lines, both unchanged.
- Earlier full run at `679b436`: 1840 passed, 5549 subtests, 184.40 s. Headless planning probe from then (not
  re-run): median 307.6 µs, RSS 39.4 MiB. Live app idle/peak RSS, CPU and spoken Stop latency: MANUAL-PENDING.
- Commands and outputs: `docs/TESTLOG.md`. Raw logs: main `state/backups/program/p8-contract-rework/`.

## Known limits (for Ahmad at the gate)

- **Downloads without the Bridge.** Tier 3 for an installer or archive result needs the Bridge. On the
  screen-read path, a link whose address line hides the extension is clicked at tier 1. The alternative, tier 2
  for unreadable destinations, is in DECISIONS.
- **Plans with actor-only steps.** A plan or autopilot goal with an actor-only step ("fix the failing tests",
  "fill the form", "submit the form") is refused before anything runs. So the 2026-11-01 target sentence no longer
  runs as one plan; the direct spoken commands still work. This capability loss lasts until the fix loop and
  form steps are registered capabilities. Their in-plan crash tests were replaced; the generic "may have
  happened" crash tests remain (`tests/test_engine.py`).
- **Private audit records.** These keep only lengths (REQ-P8-001.9), so Claude's token counts for
  `explain_with_claude` are no longer logged anywhere. Whether numeric usage metadata is private is Ahmad's call.
- **Same-title tabs.** Without the Bridge, two Firefox tabs with the same title are not told apart (acceptance
  step 2).
- **Windows without a pid.** A window without `_NET_WM_PID` is refused for tier-1-or-higher steps (step 7).
- **Sending without the add-on** (2026-11-10, `fix/sec-s1-field-send-proof`): `send it` on ChatGPT, Claude or Grok
  needs the browser add-on's page address; the title no longer counts. A terminal agent's box must show exactly
  the dictated words, read between the lines above and below it as they were at the start, so a paste the agent
  folds into "[Pasted text …]" is not sent, and a change to the lines under the box (a hint line) stops a send.
  The field is bound by up to 24 characters before the cursor at the start; two fields holding the very same text
  are still not told apart. In a field that was empty at the start, clear and select all need a phrase first.
- **Approvals and audit** (2026-11-11, `fix/sec-s2-approvals-and-audit`): `forget my tasks` is tier 3 and deletes
  only the tasks it counted; hands-free `approve submit` needs "Layla" or the button; audit values are scrubbed
  with the shared secret predicate; "what failed" skips waiting records. Not merged.
- **Memory write and forget** (2026-11-11, `fix/sec-s2-memory-write-and-forget`, on the approvals branch): a write
  or forget `state/context.sqlite3` refused is retried with the next write-through; forget replies say when the file
  kept it and are not verified then (the forget-context check reads the file); forget replies are private in the
  audit log; restored results and summary are labelled remembered for the autopilot, summary gated by
  `cloud_page_text`; the command line's forget says "for this run only". Review should-fixes done: forgets that wait
  survive a crash (`state/context-forgets.json`, keys only), the queue is merged per item, result titles follow
  choose.py's cloud rule, expired names go wherever a file is forgotten. Not merged.
- Older stored specs (format below 4) need a fresh plan; history is retained. The separate Phase 7 form
  effect-verification issue remains open. Binding protects only the observed form snapshot.

## Gate / next step

Keep the branch for review while main's overlapping work is reconciled, then complete the human checks in
`docs/PHASE8_M8_1_ACCEPTANCE.md`. Await `approved` for the integration or live-test path. After the owner closes
the running app, the proposed worktree launch is `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m
voice_os`, from the worktree. Limits retained: no installs or downloads, sudo, new services, live desktop or
microphone driving, new external APIs, or deletion of user content.

## 2026-11-10 — Phase 8 context and project memory port (`feat/p8-context-memory`)

- Worktree `/home/ahmad/Desktop/OS/.claude/worktrees/p8-context-memory`, branch `feat/p8-context-memory` from
  `b90df9b`: Codex's 887215c ported file by file, its reviewed defects fixed test-first (DECISIONS 2026-11-10).
  Not merged or pushed; it needs an independent review, then Ahmad's word. Schema 2 is one-way: back up
  `state/context.sqlite3` before running it. Results: TESTLOG 2026-11-10.

## 2026-11-10 — Schedule runs bound to what was approved (`fix/sec-s1-schedule-fire-binding`)

- Worktree `/home/ahmad/Desktop/OS/.claude/worktrees/sec-s1-schedule-fire-binding`, branch
  `fix/sec-s1-schedule-fire-binding` from `f50a5fd`. Security batch items s1, s2 and s3 were reproduced on
  `f50a5fd` and fixed test-first (DECISIONS and TESTLOG 2026-11-10). Not merged or pushed. A schedule file written
  before this change has no capability recorded for its commands, so those commands are refused when they fall due
  and must be scheduled again. Reminders are unaffected.

## 2026-11-11 — Bridge add-on snapshot (`fix/sec-s2-bridge-addon-snapshot`, base `24ad410`)

- [x] Nine Bridge findings fixed test-first (covered/hidden controls, view clipping, results filter, page identity,
  private windows, dead poll, file: history, hidden/div text, gating tests); add-on 0.2.2 (`7cc9259`, `729c98c`,
  `64810c4`); review rework `2b989da`, `c264a60` (profile suffix, old checkVisibility names, window bindings).
  Not merged or pushed.
- [ ] Live Firefox with add-on 0.2.2: MANUAL-PENDING.

## 2026-11-10 — Click resolution by page names (`fix/sec-s1-click-resolution-page-names`)

- [x] s1-click-target-from-page-controlled-name: a control found by accessible name is judged by what it shows, where
  its link leads and its dialog or form; those words raise the click to tier 3 and are named in the ask (`3eccd15`).
- [x] bridge/editor-text-sent-as-control-name: editors and selects are named only by their label (`e83f112`), add-on
  0.2.1.
- [x] Review rework: form owners and formaction, run-together path words, editor-safe labelledby, alt/title and
  words past the cut (`76c81e5`, `51c736b`).
- [ ] Live Firefox with add-on 0.2.1: MANUAL-PENDING. Not merged or pushed.

## 2026-11-10 — Phase 8 M8.2 observed effects and checkpoints (`feat/p8-observed`)

- Worktree `/home/ahmad/Desktop/OS/.claude/worktrees/p8-observed`, branch `feat/p8-observed` from `f50a5fd`.
  Built, pending review; not merged or pushed. Commits `3e67bc4` (snapshot, freshness refusal, read-only plan
  check) and `b02a3e9` (checkpoints, plan validation), then docs.
- `voice_os.snapshot.ContextSnapshot`; tier 2 and 3 steps not acting on a window or tab are refused when the window
  in use changed between the question and the run ("What I saw is out of date; say it again."). `tasks.sqlite3` is
  now schema 3 (a `results` column; one-way: back up `state/tasks.sqlite3` first). Plans are refused whole for a
  bad dependency, a mismatched permission, an acting step in read-only mode, or no declared verification.
- Evidence: TESTLOG 2026-11-10 (1771 related tests passed; mypy and ruff clean). Pending: panel poll sharing the
  cache, `expects` compared with the after-snapshot, restart re-establishing the produced URL (REQ-P8-004.4),
  live checks.

## 2026-11-10 — DeepSeek through OpenRouter (`feat/deepseek-routes`)

- Worktree `/home/ahmad/Desktop/OS/.claude/worktrees/deepseek-routes`, branch `feat/deepseek-routes`, base `f50a5fd`.
  Not merged or pushed.
- DeepSeek v4.1 flash (OpenRouter) answers plans, checks, summaries and code first. GPT-4o is behind it, then the
  old providers, with the local model last. DeepSeek v4 pro (`openrouter-pro`) answers code changes, fixes and new
  tests first (new purpose `change`). Reasoning-only replies are retried once with more room and never used as
  answers. Labels name the model. DECISIONS and TESTLOG 2026-11-10; who sees what: docs/AUTONOMY.md.
- Review rework: one code-change ask is bounded by its step's time limit less 15 s and by Stop (`within_step`).
  Pro is the last cloud provider on the providers line. A model without credit is skipped for 10 minutes.
- [ ] Live check (MANUAL-PENDING): `./voice-os check` names "OpenRouter deepseek/deepseek-v4.1-flash", and one
  autopilot goal and one "propose a change" answer from DeepSeek (`state/logs/model-usage.jsonl`).

## 2026-11-11 — Cloud route consent (`fix/sec-s2-cloud-route-consent`)

- Worktree `/home/ahmad/Desktop/OS/.claude/worktrees/s2-cloud-route-consent`, branch `fix/sec-s2-cloud-route-consent`
  from `24ad410`. Not merged or pushed.
- [x] s2-local-model-is-cloud-chain: screen words and drafts stay on the local model unless `cloud_screen_text yes`;
  project files reach a cloud model only after "approve" (tier 2 from the bound route), and the question names the
  provider. Review rework: the question names every cloud model the run may reach, the route is checked again
  before the run, schedules and rewrites ask. Round 2: fallback models are named and bound, routers never get
  routed text, the question is grouped by maker. DECISIONS and TESTLOG 2026-11-11.
- [ ] Follow-up for Ahmad: on a cloud route "fix the failing tests" stops at its first fix step's own question
  (the job lease does not cover sending files).

## 2026-11-11 — Browser navigation proof (`fix/sec-s2-browser-navigation-proof`, base `047f22a`)

- [x] Seven findings fixed test-first: Return after a bar read-back, own-site-only "open <name>" checked by address,
  PageDraft clicks only Bridge-reported fields, pick after the glide, title-only picks read the bar, downloads not
  opened at tier 1, "open it again" without query (`92f87a4`, `40cb127`, `aab46c4`, `76dccc6`, `f7afb40`).
  Not merged or pushed.
- [ ] Ahmad: title-only SUCCESS policy (DECISIONS 2026-11-11). Live Firefox checks: MANUAL-PENDING.
