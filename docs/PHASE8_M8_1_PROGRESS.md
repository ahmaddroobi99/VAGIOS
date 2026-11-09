# M8.1 part 2 progress — plan: docs/PHASE8_ROADMAP.md

Base: main `4b3efc8`; branch `feat/p8-contract`, existing worktree `p8-contract`.
Digest fix `ad661c1` and uncommitted contract fields inherited on 2026-11-08.
Original edits saved in main's `state/backups/program/p8-contract-resume/`.

- Task 2: required fields inherited; unify the capability type, apply privacy on
  failed records, explain validation failures, gate download results, regenerate catalog.
- Task 5: bind and revalidate targets; retain Phase 7 target protections.
- Verification: focused tests, full suite under shared pytest lock, mypy, Ruff,
  catalog and size budgets; independent final review.
- Live acceptance remains MANUAL-PENDING; no desktop driving or service restart.

Pre-flight: task 5 consumes task 2's target kind and bind hooks; the canonical
capability must preserve pack validation, tier, preview, privacy and bind callbacks.
Existing runtime copies pack entries and loses those callbacks, then looks them up
separately. Replace that split before introducing target revalidation.

Baseline: focused inherited tests: 47 passed, 551 subtests in 5.27s.


## 2026-11-08 18:14 MST — focused implementation evidence and review follow-up

Task 5.7 now binds form submission to an immutable snapshot digest plus application/window identity, selected
submit label and process identity where available. The focused form run reached **77 passed, 16 subtests**, with
one existing PyGI warning; focused Ruff and strict mypy were clean. That run predates subsequent concurrent review
fixes and is not certification of the current integrated tree. Exact commands, intermediate failures and log names
are appended in `TESTLOG.md` under the matching date/heading.

Task 2's actor-only plan refusals are now asserted before any effects or stored runnable task. Direct form/fix-job
approvals remain covered. The voice-condition fake has a specific Firefox window with the desktop observations
needed by real target binders; a new test refuses sending to a replacement window. The locked focused plan/probe
run reached **80 passed, 51 subtests** (`plan-compat-green-final.log`), with Ruff clean. Opening a known site still
reuses its tab; search/result-pick steps remain non-idempotent and must replan rather than retry automatically.

### Independent review ledger — six findings, fixes WIP

The coordinator supplied these six independent-review findings. The implementations and regressions below are
being integrated in this worktree. **All six remain WIP pending the coordinator's final regression run and review;
this ledger does not mark them independently accepted or the full suite passing.** Evidence files are in main's
`state/backups/program/p8-contract-resume/`; a filename containing `green` is not a verdict.

| # | Finding | Fix being integrated | Regression/evidence to check before closure |
|---|---|---|---|
| 1 | Window ID/title/class alone let a reused PID or a new lifetime inherit authority. | Bind the window's PID and Linux process-start identity, and refuse loss/replacement of identity when rechecking; an explicitly supplied process table must be readable. | `test_bound_targets.py`: changed PID, same-PID/new-lifetime, and unreadable explicit process-table cases. `review-red.log`, `targets-review-red.log`; final follow-up pending. |
| 2 | Lower-tier browser steps could retain a window while silently following a different Bridge tab. | Include available Bridge tab ID, browser-window ID and URL for every tab-bound action at tier 1 or above, then revalidate them before execution. | `test_tier_one_steps_also_keep_the_browser_tab_identity`; `review-red.log`, `targets-review-red.log`; final follow-up pending. |
| 3 | A contextual pack claim could replace a task and discard an already bound specification. | Refuse a new claim that changes an already bound/prepared action; preserve the actual claimed action identity for stored steps. | `test_prepared_specs.py::test_a_bound_spec_cannot_be_reclaimed_for_another_windows_hints`; `prepared-red.log`; final follow-up pending. |
| 4 | Agent approval could start in a different repository directory recreated at the same path. | Fingerprint the concrete repository directories used by jobs/pipelines; recheck directory identity and exclude unused `none`/`-` pipeline slots. | `test_agent_approval_cannot_start_in_a_replacement_repository` and unused-slot cases in `test_bound_targets.py`; final follow-up pending. |
| 5 | Quit/restart approval could act on an app's replacement or expanded process set. | Bind the exact process set and each process lifetime; refuse added, removed or replaced processes before any signal/restart effect. | `test_app_targets_keep_the_exact_process_set_and_lifetimes` and `test_process_replacement_while_app_approval_waits_signals_nothing`; `targets-review-red.log`; final follow-up pending. |
| 6 | Approval/storage could describe a mutable step instead of the actual prepared action, and a preview with unchanged word count could hide changed content. | Carry the immutable prepared `ActionSpec`, include the preview digest in the approved specification, recheck the full digest, and call `Runtime.on_prepared`/`Orchestrator.prepared` to persist the actual bound spec before asking or acting. Bind exact private summary content without logging it. | `test_prepared_specs.py`: persistence-before-approval, changed goal, and same-length changed summary; exact-text summary cases in `test_bound_targets.py`. `prepared-red.log`; `prepared-green.log` still contains failures at the time of this note, so final follow-up remains pending. |

The coordinator will append the final root test history, resolve remaining failures, and record the final review
verdict separately. No new tests were run solely for this documentation update.

### Remaining acceptance and limitations

- **MANUAL-PENDING:** live desktop/form target switching, microphone acceptance and Stop/approval phrases, paired
  Firefox Bridge tab-switch checks and P7-1–4/live trials, and one explicitly approved live agent job. Numbered
  manual steps are in the matching `TESTLOG.md` entry; no headless result is substituted for human confirmation.
- Form submission still has the pre-existing REQ-P7-002 false-success issue: a button press is reported as submitted.
  The separate `p7-form-submit` worktree was inspected but not merged. Form inspection also retains its existing
  2,000-character read limit and omission of unlabeled-field values; binding protects the observed snapshot only.
- No final full-suite pass or M8.1 completion is claimed here. No live desktop driving, microphone use, service
  restart, install, model download or new external API call was performed for these subtasks.


## Final automated verification — 2026-11-08

Source recorded as `679b436`. The earlier WIP labels above describe intermediate runs; all six independent
review findings are now covered by the final suite: **1840 passed, 5549 subtests, zero failures/errors/skips**,
184.40 s (`full-4.log` / XML). Strict mypy (118 source files), Ruff, catalog and diff checks are clean.
The coordinator checked the integrated diff and the regression assertions after the single independent review.
The original reviewer did not issue a second verdict; these are the coordinator's verified fix dispositions.

The branch remains separate from main, which acquired overlapping uncommitted observed-context work. No push,
merge, service restart or human acceptance occurred. This is an automated implementation gate, not complete
M8.1 acceptance. See STATUS for the next integration decision and PHASE8_M8_1_ACCEPTANCE for human checks.
