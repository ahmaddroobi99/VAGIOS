# Decisions — completion-run-1 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's entries for the fix run that began on 2026-11-28. It continues
`2026-11-27-completion-run-6.decisions.md`.

## D18. A new run, on Ahmad's answers

- What happened: after the certification of 2026-11-27 (FAIL) Ahmad wrote "make it works as final answer" at about
  00:07 MST. The run's deadline had passed and his words named no limit, so the coordinator asked two questions
  before starting anything. His answers (verbatim in `state/verification/mission-2026-11-25/DIRECTIVE_7_MAKE_IT_WORK.md`):
  - How far may the fix run go: "Until nothing fails": all 23 defects that fail a requirement row, the two
    release-blocking ones first, about 13 to 15 hours spread over three usage windows, three agents at a time.
  - The installation test in a throwaway clean checkout, which downloads the packages of `requirements.txt`:
    "Approved".
- Decision: the run ends when no gate of the certification fails, and at 15:20 MST on 2026-11-28 at the latest
  (15 hours after his answer). It is not extended.
- Not covered by his answers, so not done: merging into `main`, pushing, a release tag, starting Voice OS, any
  live desktop or microphone test, any other download, any setting of his.
- The plan: one batch per group of defects, each built in its own worktree, reviewed by an independent reviewer,
  fixed, re-checked, and merged here only after a review with no blocking finding. New batches for the defects
  that had none: scrubbed-logs (B4, B5, B6), honest-outcomes (A3, A5, N-tasks-1, N-tasks-2), quit-cleanly (C2, C5,
  C6, FC-1), check-by-area (D3, a `status` command, a CPU measurement), acceptance-procedures (the microphone
  procedure that cannot be run as written, and five document defects), after-merge-pins (tests of properties that
  hold only with several batches together). The batch stop-anywhere also gets S3: in hands-free mode a spoken stop
  is heard while a command runs.

## D19. Two batches merged, and where their reviewers' notes went

- `fix/first-run` (12253597) merged as 536f4a98. Its review (full lens) approved with three notes, none blocking.
  The reviewer ran the batch's 55 focused tests, nine probes of his own and 15 mutations of the fixes, each caught
  by a test. What the batch changes for a person: `install` and `autostart on` write nothing and exit 1 when the
  checkout has no working `.venv`; a start from the menu that cannot work leaves a dated line in
  `state/logs/panel.log`; `check` exits 1 when the speech recognizer cannot be imported; `--help` describes what
  starts; the `voice_auto` step of `scripts/test_all.sh` exits 1 on a wrong plan.
  - Note C1 (the launcher's line uses another time form than the window's, so the console shows it without a
    time): an item of the batch quit-cleanly.
  - Note C2 (the plan check cannot fail for the first workflow): an item of the batch after-merge-pins.
  - Note C3 (decision headings reuse finding ids): left as it is; the file cannot be changed once committed.
  - Two things the batch could not reach, because the file belongs to another batch: the window still says "The
    speech model did not load." when the recognizer is missing, and the window's own first-run question still
    writes entries without the `.venv` check. Both are items of quit-cleanly. Until that batch is merged the
    defects D1 and D2 of the register are closed for the command line and open for the window.
  - Done here: `docs/architecture/deployment.md` says what `./voice-os` starts in the words of `--help`.
- `feat/task-history-controls` (a1f1b3bd) merged as d7031079. Round 1 of its review asked for changes (a spoken
  password was written to the export; Stop during the export still wrote the file); the re-check found every
  finding resolved and approved with two notes. What the batch adds: "export my task history" writes the stored
  tasks to a new private file in Documents, with passwords and address tokens redacted as in the audit log.
  - Note R1 (a stored step whose capability is no longer registered still has its words exported): an item of
    after-merge-pins.
  - Note R2 (a sentence of the batch's decisions overstates what one helper is used for): left as it is.
  - The reviewers' finding C3 is Ahmad's decision and is not changed here: the export phrases act without the name
    in hands-free mode, by the "safe direct" rule he decided on 2026-11-14. Recorded for him.

## D20. The capability ratchet met a new capability

- What happened: the whole-suite run of d7031079 ended with 3884 passed and one error, at the end of the session:
  "no test of the runtime's suites runs these capabilities on a fake any more: export_task_history"
  (`tests/conftest.py`, the coverage ratchet of budget-and-guards). The batch task-history was built on a commit
  older than the ratchet, so its new capability is on neither side of it.
- Not a product defect: `tests/test_task_history.py` has 11 tests of the capability, which run it through the actor
  and the gateway. The ratchet only looks at the suites named in `T6_SUITES`.
- Decision: `tests/test_task_history.py` becomes one of those suites. The gateway sentinel then also holds for it
  (every capability run in that file must hold a grant), and the capability is counted as run. The other way,
  putting the name on the ratchet's `NEVER_RUN` list, was not taken: that list may only shrink.
- Evidence: the runtime's suites run whole with the change (the test log has the command and the result).
- This change of a test helper is the integrator's own and has not been reviewed by anybody else yet. The batch
  after-merge-pins reviews the ratchet (it also looks at the `UNSTABLE` set of 2026-11-27) and is asked to check
  this change with it.

## D21. The installation test in a clean checkout, and what it wrote outside its folder

- What was run (script `state/verification/mission-2026-11-25/install_clean.sh`, log
  `gates/install-clean/168128af.txt` in the same folder): a `git archive` of 168128af unpacked into a scratch
  folder, then README's steps 2, 3, 5 and 6 with a throwaway home folder. The models were linked from the main
  checkout, not downloaded. Step 7, the first start, was not run.
- Result: every command gave the exit code README promises. `pip` installed `vosk` 0.3.45, `anthropic` 1.15.0 and
  14 packages they need.
- The mistake: the script moved only `HOME`. This desktop session also sets `XDG_CONFIG_HOME` and
  `XDG_CACHE_HOME`, and both `pip` and `voice_os.lifecycle` follow them. So `pip` put 96 cache files under the real
  `~/.cache/pip`, and `install --autostart` wrote the real `~/.config/autostart/voice-os.desktop`, pointing at the
  scratch checkout. The next command of the test, `uninstall`, removed that entry within the same second. There
  was no such entry before the test (`check` had printed "Start at login: off") and there is none after it. The
  menu entry went to the throwaway home; the real one was not touched.
- Decision: the cache files stay (they are ordinary cache; removing files in Ahmad's home is his decision). The
  script now moves all four folders, as the install checks of `idle_cert.sh` already did. Ahmad is told in the
  next report. The test is run again on the final commit, because first-run changed `install` and `check`.
