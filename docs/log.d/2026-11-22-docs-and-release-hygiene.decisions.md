# Decisions: docs-and-release-hygiene (2026-11-22)

Batch 6 of `state/verification/finish-2026-11-21/requirements/BATCHES.md` (main checkout). Branch
`feat/docs-and-release-hygiene`, base `250b2449` (integrate/finish-2026-11-22). Documents, two test files and the
`pyproject.toml` version line; no product code. Started 2026-11-22 10:22 MST; the first agent was stopped by a usage
limit before it committed; continued and committed 2026-11-23 from its staged work and drafts (notes folder
`state/verification/finish-2026-11-21/req-docs-and-release-hygiene/`), each fact re-checked at `250b2449`.

## D1. The cited-test check reads the requirement tables when they are in the tree, and skips with the reason when not

- **Decision:** `tests/test_traceability_refs.py::CitedTestsTests::test_every_test_cited_by_a_verified_row_exists`
  reads `docs/aios/requirements/*.md`. At `250b2449` that folder does not exist: the tables were committed on
  `docs/requirements-final` (`f4995730`) and merged into integrate/finish-2026-11-22 after this branch's base
  (`fef6b137`). So on this branch the test skips with the reason, and it runs once this branch is merged into the
  integration branch, which has the tables. The checker itself is tested on rows written in the test file
  (`CheckerTests`: a missing method, class and file are found; PARTIAL rows are not read; continuations and inherited
  methods resolve), so the file never only skips.
- **Alternatives:** fail when the folder is missing (the gate of this branch could never pass); copy the tables into
  this branch (they belong to docs/requirements-final; two branches adding the same files conflict at the merge);
  merge the integration head into this branch (a merge, which this batch does not make); check `docs/TRACEABILITY.md`
  instead (superseded, and the batch leaves it as written).
- **Evidence:** the checker run outside pytest (a script in the session scratchpad that imports the test module from
  the worktree root) over the eight tables of integrate/finish-2026-11-22 at `9f53bcfe` (`git archive` of
  `docs/aios/requirements` and `tests`): 1,363 citations in 450 VERIFIED rows, **0 missing**, both against the
  tests of `9f53bcfe` and against the tests of this branch. 17 VERIFIED rows cite no test (process rows such as
  M0.1–M0.3 and the whole-suite rows); they are not checked. The synthesis's 1,097 counted fewer citations (no
  continuations or class-only citations). The first version of the checker flagged 3: `::name` after a module-level
  test function (tests/test_bound_targets.py, tests/test_prepared_specs.py) names another function of the file; the
  checker now accepts a class or a module-level function there too.
- **Before-evidence:** none can fail for this item: the test is new, it changes no product code, and every citation
  exists (BATCHES.md: "the test starts green; it fails when evidence goes stale"). Its failing case is shown by
  `CheckerTests::test_a_citation_that_names_nothing_is_found` on written rows.

## D2. Citation grammar

- `tests/<file>.py::<Class>::<test>`, `tests/<file>.py::<Class>`, `tests/<file>.py::<function>`; after one of those
  in the same row, `::name` is a method of the same class or another class or function of the same file (both forms
  occur: "`::RetentionTests`", "`::test_...`"), and `::Class::test` is the same file. Methods inherited from a base
  class of the same file count. A citation is looked up by AST; the tests are not run.
- Registered in `scripts/test_report.py` CATEGORIES under "integration", beside `gate` (a repository-process check).

## D3. One version: pyproject.toml says 1.0.0, as the code does

- **Decision:** `pyproject.toml` `version` 0.1.0 → 1.0.0, the number `voice_os.__version__` has said since it was
  written, and the one the changelog names (detailed-b NFR-010; the mismatch was GIOS-A-D13 / AIOS_MASTER E-3).
  `tests/test_release_docs.py::VersionTests` compares the two files (read, not imported).
- **Not done:** reinstalling the package (an install). The `.venv`'s editable install keeps
  `voice_os-0.1.0.dist-info` (`direct_url.json`: editable, the main checkout) until `pip install -e .` is run with
  Ahmad's word; nothing in `src/` or `scripts/` reads that metadata (grep for `importlib.metadata` and
  `__version__`). Said in CHANGELOG "Upgrading".

## D4. CHANGELOG.md: one version, then the merges by day, and the persisted formats tied to the code

- **Decision:** one numbered section (1.0.0, 2026-11-22, the integration base), then one section per day of merges
  (newest first), each pull request with its branch and merge commit, from `git log --first-parent 250b2449` and the
  merge messages; the 250 first-parent commits before 2026-11-03 are one section, which names its six merges
  (Dependabot #2 and #3, PR #4, three recorded branches). "Upgrading" names each persisted format ADR-0009 lists at
  the number the code has now (tasks schema 4, context schema 2, autopilot format 2, schedules format 1, stored specs
  format 4) and says which migrate in place (the two SQLite files) and which are refused or removed (the specs, the
  plan file), each with the test that pins it. `ChangelogTests` reads the numbers from the code, so a schema bump
  fails the test until the changelog says it.
- **Checked:** every commit the changelog names exists, and each merge it gives a PR number or branch is on the
  first-parent line of `250b2449` with that PR number or branch in its subject (a script over `git log -1`); all 64
  first-parent merges of `250b2449` are named. The batches merged into the integration branch after `250b2449` are
  listed by merge commit as belonging to 1.0.0, for the integrator to fill in.
- **Alternatives:** one section per PR with no grouping (about 60 sections, most of them one line); a section per
  phase (the merges do not map one-to-one onto phases).
- **Honesty:** the migrations do not copy the file aside first (ADR-0009 asks for that; `taskstore.py`,
  `contextstore.py` do not), so "Upgrading" tells the person to copy `state/` aside.

## D5. README: Prerequisites and Supported desktop under "Run"; no test counts

- **Decision:** "## Run" now begins with "### Prerequisites" (every tool `_check` looks up, with its package; GTK;
  pyatspi optional; the two Vosk models; the `.venv`; the optional Piper voice, model and Bridge) and "### Supported
  desktop" (X11 on Ubuntu 26.04 with Xfce; Wayland not supported, because xdotool, wmctrl and xprop need the X
  server), then "### Start" over the existing text. USER_GUIDE "1. Start" gets the same "Supported desktop"
  (next-steps DL-4, I-5 docs part). The stale counts (756 and 1216 passed, 2026-11-02) and the 2026-11-08 "where this
  work stands" paragraph are replaced by a pointer to `docs/TESTLOG.md` and `docs/log.d/*.testlog.md`; `ReadmeTests`
  fails on any "<n> passed" in README. The superseded `docs/TRACEABILITY.md` link says so (the file itself is left as
  written).
- **Checked:** the packages with `dpkg -S` on this machine (2026-11-23: `import` is in `imagemagick-7.q16`, which
  `imagemagick` installs; `/usr/bin/firefox` is the deb that installs the snap); Python 3.14.4 and
  `include-system-site-packages = true` in the venv; the session facts in `docs/ENV.md`.
- **Test kept honest:** the tool list is read from `_check`'s own loop, the model names are checked against
  `paths.py`.

## D6. Runbooks: one page per failure, keyed to the code's own words

- **Decision:** `docs/runbooks/` with an index and five pages: speech model missing, no microphone, a tool or GTK
  missing, Bridge not paired, model chain empty (aios-spec AIOS-L4). Each has Symptom, Cause, Fix, Confirm. Commands
  that install, download or change a setting are marked "needs Ahmad's word" or "your setting" (AGENTS.md section 3),
  and every "Confirm" is MANUAL-PENDING (no page was tried by breaking what it fixes). The Vosk download address in
  the speech-model page is marked as not checked (no network).
- **Finding:** `./voice-os check` does not report the Bridge at all; the Bridge page says so and uses
  `./voice-os bridge status` ("not paired yet", `__main__._bridge`). The model chain is in `_check_optional`, whose
  lines never change the exit code.
- **Corrected from the first draft:** the index said `check` exits 1 for "the first four pages" (it is three: the
  Bridge has no check line); the unmute example now uses `@DEFAULT_AUDIO_SOURCE@`, the alias form `docs/ENV.md` uses;
  the `xclip` row names the uses the code has (pasting, reading what Voice OS copied).
- **Test:** `RunbookTests` counts the `ok = False` branches of `_check` (5 at 250b2449) and checks each failure's words
  appear in `_check` and in its page. A batch that adds an exit-1 failure to `_check` (for example
  feat/startup-check-and-speech-health, which had not changed `__main__.py` in a commit when this was written) makes
  this test fail until a page and a CHECK_FAILURES entry are added: that is the point, and the coordinator should
  expect it at the merge if that batch adds one.

## D7. KNOWN_LIMITS rewritten at 250b2449; the 2026-11-02 list left to git

- **Decision:** the page now names its base (250b2449), links FINAL_REQUIREMENTS_TRACEABILITY and its tables (not
  copied), lists the 8 MISSING rows of the six Voice OS documents, the limits a person meets grouped by area with their
  row ids, the Bridge's top-frame limit (next-steps E-3, pinned by `BridgeFrameTests` reading `manifest.json`), what was
  never tried live, what needs Ahmad, and the next milestones (detailed-b DEL-10 asks for all three). The old list
  (663e4fa, 380 lines) is replaced, with `git show 250b2449:docs/KNOWN_LIMITS.md` to read it; its rows were not
  re-checked one by one.
- **Checked:** the totals (450 of 775 VERIFIED, 201 PARTIAL, 26 untested, 8 MISSING, 71 MANUAL-PENDING, 19 superseded
  or out of scope) against FINAL_REQUIREMENTS_TRACEABILITY §2; every requirement id on the page and in the risk
  register against the tables at `9f53bcfe` (each exists and is open: PARTIAL, MISSING, IMPLEMENTED_UNTESTED or
  MANUAL_PENDING); 3571 passed against `docs/verification/2026-11-21/AUTOMATED_VERIFICATION.md`; the 24 pinned
  capabilities against `tests/test_c0_ratchets.py`; `authgate.LIMIT = "off"`.
- **Alternatives:** keep the old list below as an archive (most of its counts and branch states are wrong now and
  would be read as current).
- **Note:** the linked `aios/FINAL_REQUIREMENTS_TRACEABILITY.md` and `aios/requirements/` exist on the integration
  branch, not on this branch alone. Batches merged into the integration branch after `250b2449` (forms review
  `43ca981b`, A9 `2e72f367`, WS defects `2bd73294`, dictation `9f53bcfe`) may close rows the page lists; it names
  them and leaves the update to the integrator.

## D8. Phase 8 risk register; HW-2.12

- **Decision:** `docs/PHASE8_RISK_REGISTER.md`, 15 risks from the open p7-p8 rows and KNOWN_LIMITS, each with
  likelihood, impact (judged from the row's evidence, not measured), mitigation and owner (p7-p8 DEL-P8). Whether
  PHASE8_ROADMAP and PHASE8_REQUIREMENTS stand in for the plan, test strategy and acceptance files stays Ahmad's
  decision and is not recorded as made.
- **Decision:** HW-2.12 in the hardware checklist: the live sheet-resume procedure in `./voice-os listen` (start
  writing, next field, sheet budget, restart, resume sheet budget, plain resume), with the replies the code gives
  (`dictate.py` `next_field`, `next_sheet`, `resume`; `parse.py` "resume sheet <name>"; `listen.run_voice`'s
  greeting), status pending (base REQ-DONE-2, procedure part; acceptance is Ahmad's).

## D9. One commit, not two

- **Decision:** the traceability test and the release documents land in one commit. The first gate run, for the
  traceability part alone (2026-11-23 02:49–03:38 MST), exited 1 on checks this batch does not touch (D10). With every
  gate waiting 30–50 minutes for the shared lock, two gated commits would not fit before the 06:00 MST deadline, so
  the two parts are gated and committed together; the commit message names both.
- **Alternative:** two commits with two gates (the plan; dropped for time).
- **Before/after evidence without git stash:** two detached worktrees at `250b2449`, left in place:
  `.claude/worktrees/req-docs-release-before` (only the two new test files) and
  `.claude/worktrees/req-docs-release-after` (the same files plus this commit's documents and the version line, byte
  for byte).

## D10. Why the first gate failed, and which gate this commit stands on

- **Finding (contracts):** "the contract tests failed:" with no output is what `flock -w 1800` gives when it waits
  out its 30 minutes: it exits 1 and prints nothing (`devgate._locked`, `LOCK_WAIT = "1800"`). The gate started at
  02:49 and its first locked step waited behind other agents' 15-minute runs.
- **Finding (targeted):** with the default base `19b6881` the targeted set is every test the four merges on
  `250b2449` reach (2,817 tests). Its 25 failures are tests that launch Firefox or Mousepad through the fake desktop
  while `memwatch.launch_headroom` reads the real `/proc/meminfo`: Firefox needs 800 MiB (`START_MIB`), and a launch is
  refused when less than 15 % of memory would be left while free swap is at or under 25 %. At 03:50 MST this machine
  had `MemAvailable` 1,098,716 kB of 7,267,968 kB and `SwapFree` 2,966,596 of 12,022,264 kB (24.7 %), so every such
  launch is refused, whatever the branch. feat/addon-store-choices, a different change on the same base, had the same
  25 failures in its gate at 03:35 MST; the gates of 00:36 and 01:38 MST on this base passed them. This batch changes
  no file under `src/` and none of those test files.
- **Decision:** gate this commit twice, from the same staged tree and message: the brief's command
  (`scripts/gate.py --targeted --message-file …`, default base), and the same with `--base 250b2449`, this branch's
  fork point, whose targeted set is the tests this change reaches (the gate names `--base` as the way to judge against
  another base). The commit is made on a run that exits 0; both outputs are kept in the notes folder, and the result
  says which run it stands on. The integrator's merge gate runs the whole targeted set again on the integration branch.
- **Not done:** making the launch tests pass by changing them or `memwatch` (other batches' files, and a test that
  pins a real safety rule), freeing memory by stopping anything (other agents' work; AGENTS.md section 6).
