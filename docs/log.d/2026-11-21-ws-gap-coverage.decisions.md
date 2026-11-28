# Decisions — ws-gap-coverage — 2026-11-21

Branch `test/ws-gap-coverage` from `main` 19b68814, worktree `.claude/worktrees/ws-gaps`. Tests only: no file under
`src/` changed. Brief: the Testing Agent of Ahmad's Master Engineering Directive (2026-11-21).

## D1. The gap map is per scenario, with honest PARTIAL

- **Decision:** `docs/verification/2026-11-21/WS_GAP_MAP.md` has one row per directive scenario (WS03-WS09), naming
  `file::Class::test` for what covers it, PARTIAL with what is missing, or GAP; NEW for a row this branch's tests
  cover, DEFECT for a row whose new test fails on the product.
- **Alternatives:** extend `docs/TEST_MATRIX.md` (its rows are Ahmad's ten categories, written 2026-11-08 at `b6d6c64`,
  and would need rewriting); one row per test file (does not answer "is this scenario covered").
- **Reason:** the directive's scenarios are the unit Ahmad asked about. Every cited `file::Class::test` was checked
  to exist in this tree with a grep loop (the file, the class, the test inside that class; its command and count
  are in the testlog).

## D2. New tests drive the real actor through the e2e harness

- **Decision:** the new tests subclass `tests/test_e2e_scenarios.py::ScenarioCase` (sandboxed HOME, state and config;
  an audit hook refusing processes and connections and failing writes outside the sandbox; the RFC-01 T6 sentinel)
  wherever an actor is involved, and reach every capability through the actor, runtime, orchestrator and gateway.
  Store-level tests (retention, a transaction that fails part way) use the real `TaskStore` over a temporary file; the
  replan bound uses the real `Autopilot` with tests/test_engine.py's round stand-in; the studio tests call the scanner
  and the diagram builders, which have no effect primitive.
  Three more do not use `ScenarioCase`, each for a reason: the browser tests run on tests/test_bridge.py's fixture
  (the real bridge on 127.0.0.1 in-process and its Python add-on stand-in; the scenario harness has no bridge) with
  tests/test_controls.py's actor; the listening-honesty tests call the window's own readiness check and speaking
  (`Panel._hands_free_ready`, `Panel._speak`) on a stand-in of its fields, as tests/test_layla.py does; the
  migration test opens the real `ContextStore` over a file in a temporary folder.
- **Alternatives:** call capabilities or desktop primitives directly (faster to write; would fail once the effect
  guard enforces grants in the test session, as the brief warns).
- **Reason:** the brief; and the harness's guards make "nothing left the sandbox" part of every test.

## D3. A crash is a copy of the state folder at a named instant

- **Decision:** `tests/test_ws_recovery.py::CrashHarness` wraps `EffectLog.write` and `TaskStore.mark_step` so that,
  right after the named event of step 2 reaches the disk, the state folder is copied and the process "ends"
  (`_Died`, a BaseException); a new actor starts on the copy. Points: before the request (step marked running),
  requested, authorized, attempted, completed, verified, and after the task store marked the step verified.
- **Alternatives:** killing a child process at each point (real, but needs a subprocess and an actor in it; slow and
  the e2e harness refuses process starts); only the effect-log level (misses the task store and the resume path).
- **Reason:** scenario 9 already uses the copy method for "attempted"; extending it to every point is deterministic
  and runs in well under a second per point.

## D4. Read-only SQLite URIs are not writes (test harness refinement, local to the new file tests)

- **Decision:** `tests/test_ws_files.py::FileCase` removes, before the harness's guard check, only the recorded
  `sqlite3.connect` entries that are `file:<path>?mode=ro` URIs inside the sandbox. A read-only or dry-run session
  reads existing stores that way (voice_os.sessiononly); the shared harness reads the URI as a relative path and
  records it as a write outside the sandbox.
- **Alternatives:** change `tests/test_e2e_scenarios.py` (shared by other branches; out of this brief's scope).
- **Reason:** the entries are reads by construction (`mode=ro`); anything else still fails the test.

## D5. Defects stay out of the committed tests

- **Decision:** a test that fails because the product does the wrong thing is kept in
  `state/verification/ws-gaps/defects/ws_defects_probe.py` with its output beside it, and recorded in the map's
  Defects section with file:line, scenario, observed and expected, and severity. The committed tests assert only what
  the product does right; no assertion was weakened to pass.
- **Reason:** the brief: defects are fixed on the right branch by the integrator.

## D6. The tests lost in the 08:11 reboot were rebuilt from the recorded edits, then run before any commit

- **Decision:** `tests/test_ws_{files,persistence,voice,browser,studio}.py` and the map's last three sections were lost
  with `/tmp` and the uncommitted work of the previous agent (session f41fd76d). The coordinator rebuilt them by
  replaying that agent's recorded Write and heredoc edits in order (`state/verification/ws-gaps/recovered/`,
  `SHA256SUMS`, all 13 files checked OK at 08:30 and again after the copy into `tests/`). The rebuild was checked
  against that agent's transcript: it used no Edit tool, and the four commands not replayed wrote none of these files
  (two pytest runs, one pytest and probe run, one commit). Every rebuilt file was then run focused, under the lock,
  before its commit (testlog). One test had been rewritten after that agent's last run and had never run:
  `RecognitionRetryTests::test_a_request_heard_twice_while_it_waits_is_not_asked_again_and_one_approve_runs_it_once`.
- **Alternatives:** write the five files again from the map (slower, and a second author's tests would not match the
  prepared commit messages); commit the rebuild without running it (no evidence).
- **Reason:** the edits were recorded; replaying them gives the same text, and running each file proves it.

## D7. Map rows written before their tests were updated to cite them

- **Decision:** the map's tables were drafted (14:03 UTC) before `JournalTamperTests`, `FailedWriteTests` (14:04) and
  `MigrationTests` (14:05) were written, so rows WS08-01, WS08-06, WS08-09 and WS06-01 still said "Not written". Once
  those tests passed here, the rows were set to NEW and cite them; what each row still leaves (an absolute source path,
  the journal's own write failing part way, an unreadable source for patches and summaries, a newer schema) is said in
  the row and listed under Left.
- **Reason:** a map that calls written, passing tests "not written" understates the coverage it was made to state.

## D8. How the map counts

- **Decision:** the counts at the top of the map take each scenario row once, by its status word: COVERED (covered
  before this branch), NEW (this branch's tests close it; a part they leave open is named in the row and under Left),
  PARTIAL, GAP. A row with a mixed status (WS06-03: covered for tasks, effects and the trail, partial for the others)
  counts as PARTIAL. DEFECT counts the rows whose new test fails on the product; those rows are also counted under
  their status (WS05-13 and WS07-03 as NEW, WS09-05 as PARTIAL).
- **Alternatives:** count tests instead of scenarios (does not answer "is this scenario covered"); count a row with a
  part left open as PARTIAL (hides what the branch closed; the part left is listed instead).
- **Reason:** one number per scenario, with nothing counted as closed that a row says is open.

## D9. O-6 is the coordinator's finding F1; its fix is cited as read, not as run

- **Decision:** the map's O-6 says it is finding F1, fixed on branch `chore/finish-2026-11-21` (da844438), and says what
  was checked: the commit was read (`git show da844438`), not run here. Its `Gateway.withdraw` ends a decision that is
  never asked while the process lives; it adds no step at start, so the crash matrix's `requested` point (a process
  that dies at that instant) is not what it changes. The matrix asserts only what holds either way.
- **Reason:** evidence, not confidence: this branch did not run that one, and must not claim more than it read.

## D10. The three defects are fixed elsewhere, test first

- **Decision:** D1-D3 are fixed on branch `fix/ws-defects`, made on top of this branch after it is finished, by another
  agent: each probe test in `state/verification/ws-gaps/defects/ws_defects_probe.py` becomes the failing test of its
  fix. The probe is not committed here, and this branch changes no file under `src/`.
- **Reason:** the brief: tests only on this branch; a product change needs its own failing test first, on its own
  branch.

## D11. Finished on 2026-11-22 under the 2026-11-21 names, one area per commit

- **Decision:** the batch, cut on 2026-11-21 by a reboot and then a network outage, was finished on 2026-11-22. Its
  entries keep the 2026-11-21 names (`docs/log.d/2026-11-21-ws-gap-coverage.*`, `docs/verification/2026-11-21/`):
  the batch started then and none of them is on main. The test files not yet committed were set aside and brought
  back one per commit, each checked against its recorded checksum first, so each commit holds one area and its
  category line, behind its own gate. A gate killed by a session restart (exit 137, no output) was run again, not
  taken as a pass.
- **Alternatives:** new 2026-11-22 file names (two names for one batch); one commit for the five areas (the prepared
  messages are per area, and a revert of one area would take the others).
- **Reason:** one batch, one set of entries; small commits of one concern each (AGENTS.md §4).

## D12. The map's DEFECT word agrees with its counts

- **Decision:** the map's definition of DEFECT said a row "stays PARTIAL or GAP until the fix lands", while its rows
  WS05-13 and WS07-03 read NEW + DEFECT and the counts (D8) take them as NEW. The definition now says the row keeps
  the status of what its committed tests assert (NEW for WS05-13 and WS07-03, whose committed tests pass and whose
  defect is a part they leave open; PARTIAL for WS09-05). The top's sentence on the reference check no longer
  quotes `tests/...` in code marks, which the check itself read as a reference to a missing file.
- **Reason:** a map whose words and numbers disagree cannot be checked; the reference check must pass on the
  committed text (testlog, 09:58).
