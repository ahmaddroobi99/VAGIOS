# Decisions — completion-run-6 — 2026-11-27

Branch `integrate/finish-2026-11-22`, the integrator's entries for the certification written after the run's
deadline. It continues `2026-11-27-completion-run-5.decisions.md`.

## D13. A new directive after the deadline: the evidence is inspected, nothing is tested or fixed

- What happened: at about 22:08 MST Ahmad pasted a directive for a final release certification with six gates, six
  documents under `docs/` and a final report in a fixed format (saved verbatim as
  `state/verification/mission-2026-11-25/DIRECTIVE_6_V1_READINESS.md`). The run's deadline was 20:17 MST.
- The directive's own section 14: "If the deadline has already passed, do not begin another long-running
  verification workflow. Instead: inspect available evidence, identify completed verification, identify missing
  verification, document the provisional release status, produce exact next actions."
- Decision: no fix, no test run, no installation and nothing live after the deadline. The fix for the two
  release-blocking defects stays for a next run, on Ahmad's word. What was done instead:
  - Five independent readers, each with one part of the directive's requirements (voice, tasks, controllers,
    security, install), checked 118 requirement rows against the code of the tested commit `4c8b5aa6`, its tests
    and the runs recorded for it. They ran nothing. Brief: `plan/GATES_BRIEF.md`; results: `gates/<slice>/result.json`.
  - A generator (`certify.py`) wrote the documents from those rows. A row whose cited tests are not in the recorded
    run as passed becomes unknown (none was).
  - Three more independent checkers (numbers, commands, claims) compared the documents with the code and the
    evidence: 46 findings, 15 of them false statements. All were corrected. Brief: `plan/GATES_FACTCHECK_BRIEF.md`;
    results: `gates/factcheck-<lens>/result.json`. A fourth checker then went through the corrected documents
    (`gates/factcheck-recheck/result.json`).
- The tested commit stays `4c8b5aa6` (whole suite 19:12 to 19:29: 3857 passed, 0 failed, 0 skipped). This commit
  adds documents only and has no whole-suite run of its own: section 14 rules that out, and the gate's targeted
  run covers the documents' own tests.

## D14. The gates and the decision rule

- The directive gives two lists of six gates that overlap. The certification evaluates their union as seven:
  repository integrity, installation, automated verification, live desktop acceptance, microphone acceptance,
  reliability and security, daily-use handoff.
- Rule, written into `certify.py`: a gate fails when an open defect fails one of its criteria or a criterion is not
  implemented, is pending when a criterion waits for a person or is unknown, and passes only when every criterion
  has evidence. The decision is FAIL when a gate fails, CONDITIONAL when none fails and one is pending, PASS
  otherwise.
- Choices that keep unknowns from counting as passes:
  - A live acceptance item (the ten desktop workflows, MIC-06 to MIC-12) counts only with a live result on the
    tested commit. A workflow whose file operation is verified by tests on real files is still pending there.
  - A defect that no reader could look up again at the tested commit counts as open.
  - A simulated step that cannot fail is an unknown, not a pass: `voice_auto` and `voice_eval` end with exit 0
    whatever they score.
- Result: **FAIL**. Six gates fail and live desktop acceptance is pending. 23 open defects fail a requirement row:
  the two rated release-blocking, and 21 others that no second reviewer was asked to reproduce. PASS cannot come
  from an automated run: the desktop and the microphone need Ahmad.

## D15. Verdicts changed after the fact check

- A reader's verdict is lowered whenever the evidence is weaker than the row says. It was raised in two cases, each
  on a checker's evidence, and both are listed in the matrix:
  - MIC-07, from failed to "not run; it cannot be run as written". Its procedure says simple commands without the
    name must do nothing; "safe direct", Ahmad's decision of 2026-11-14 (`src/voice_os/handsfree.py`,
    `docs/AIOS_MASTER.md`), makes them act. The procedure is stale; the product did not fail. Nothing was changed
    in the procedure: rewriting it is work for the next run.
  - T03, the end-to-end suite, from failed to "the suite passes". All 41 cases passed. That no test composes the
    window (A7) is a gap in what the suite covers.
- Lowered: MG7 (stop and cancellation by voice) to failed, because a spoken stop is not heard while a step runs
  (S3); W07 to "live check pending", because an acceptance workflow counts only with a live run.

## D16. What the readers and the checkers found that the earlier documents did not say

- The two release-blocking defects (B1, B2) are in `main` too: `autopilot.py`, `consent.py` and `stepcheck.py` are
  the same in `19b68814` and in `4c8b5aa6` (`git diff --stat` empty). They are not regressions of the candidate.
- What limits them until the fix, said more exactly than before: with the shipped `autonomy auto` any request the
  fixed commands do not understand goes to the autopilot, so B1 does not need the word "autopilot"; the control run
  that stopped B2 had both `cloud_command_output no` and `cloud_files no`.
- D1 is reached only when the install is run another way than through the launcher, or when `.venv` is removed
  afterwards: `./voice-os install` itself is refused without `.venv`. The recorded install check ran the module with
  the main checkout's `.venv`, not the launcher.
- A refused start (no graphical session, GTK missing) prints its reason before the log file is opened, so after a
  start from the menu it is seen nowhere (register entry FC-1, found by a checker).
- The readers' own findings are in the register with ids `N-<slice>-<n>`, found by reading and not reproduced. The
  ones that fail a requirement row: 24 acting capabilities are reported successful on their own return and the
  effect log calls it "proved" (N-tasks-2); an autopilot step may name an irreversible forget that runs with no
  question (N-security-1); a Stop during a running step is logged as cancelled, never as "may have acted"
  (N-tasks-1).
- Wrong in the first edition of the reports (commit `4c8b5aa6`) and corrected here: the control that quits is
  labelled "Quit Layla", not "Quit Voice OS"; five batches have commits on branches, not six; the README and the
  user guide do not give a phrase for every one of the ten workflows (the ROS documentation search has none).

## D17. Not done, and what each needs

- The package installation in a clean checkout (`python3 -m venv --system-site-packages .venv && .venv/bin/pip
  install -r requirements.txt`): AGENTS.md section 3 makes it a gate that waits for Ahmad's "approved".
- Every live check: the ten workflows, MIC-06 to MIC-12, Stop during a task, a lost microphone, a lost browser, a
  measurement of the running product. Starting Voice OS needs Ahmad's word.
- The fixes: untrusted-steps (B1, B2, B3) has nothing committed; first-run, mic-lost, review-fixes-security and
  confirm-forgets are built on branches and stopped in review or in a fix round. A next run needs Ahmad's word.
