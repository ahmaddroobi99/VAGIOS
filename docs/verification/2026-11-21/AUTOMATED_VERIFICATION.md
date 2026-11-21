# Automated verification — main `19b68814`

Run 2026-11-20 23:37 – 2026-11-21 00:04 MST in the worktree `.claude/worktrees/post-consolidation` (branch
`verify/post-consolidation`, created at `19b68814`, nothing changed in it during the runs; the gitignored `models`
link to the main checkout's speech models was added so the model tests run). Interpreter
`/home/ahmad/Desktop/OS/.venv/bin/python` (3.14). Each command's exit status was written to its own `.rc` file; no
output was piped. Evidence: `state/verification/post-consolidation/` (`chain-steps.tsv` lists each step's start, end,
exit status and commit).

**Result: the whole suite PASSES (no failure, error or skip). The development gate FAILS 2 of its 14 checks**
(`commits`, `secrets`) over the whole consolidation (`4336587c..19b68814`). Both failures are in historical commits
that the octopus merge imported, not in the code on `main`. They cannot be fixed without rewriting published
history, so they are recorded as an exception for Ahmad, not as a pass. The other 11 checks pass, the targeted tests
included, and `base` is an advisory.

## Commands and results

| # | What | Command | Exit | Result | Time, memory |
|---|---|---|---|---|---|
| 1 | Whole suite | `flock -w 3600 state/pytest.lock /usr/bin/time -v .venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=…/suite-main.xml` | 0 | **3571 passed, 0 failed, 0 errors, 0 skipped**; 9761 subtests passed; 3 warnings | pytest 925.8 s; wall 15:43; peak RSS 1,334,388 KiB (1.27 GiB) |
| 2 | Development gate, whole consolidation as committed, with targeted tests | `scripts/gate.py --committed --base 4336587c94981c76c4a60d0f5768a87017a80dbd --targeted --json` | 1 | **FAIL**: 11 pass, `secrets` and `commits` fail, `base` advisory; targeted 1,873 passed, 6,739 subtests | wall 10:27; peak RSS 1,259,764 KiB (1.20 GiB) |
| 3 | The two failing checks again, without `--committed` | `scripts/gate.py --base 4336587c… --checks secrets,commits,mic,append_only --json` | 1 | the same two violations; `mic` and `append_only` pass | seconds |

The three warnings are the system `gi` package's deprecation and version notices (`GLib.unix_signal_add_full`;
Pango and PangoCairo imported without `gi.require_version`), not test outcomes.

**Skipped tests: none.** The consolidation's run skipped three (`test_editorext`/`test_ossettings` `PhraseTests`,
`test_voice_regression` `VocabularyTests`) because its worktree had no speech model; here they ran and passed. The
case count is the same as the consolidation's (3568 passed + 3 skipped = 3571).

## The gate's checks

| Check | Status | Detail |
|---|---|---|
| base | advisory | `4336587c` has no green whole-suite run recorded in the repository's logs (its green run, 3,531 cases with 0 failures, is recorded only under `state/backups/program/aios-2026-11-18-phase3/`) |
| mypy | pass | `--strict`, no issues in 185 source files |
| ruff | pass | |
| catalog | pass | `docs/CAPABILITIES.md` matches the registry |
| contracts | pass | 56 passed, 1,483 subtests (`test_c1_contracts`, `test_c1_owners`, `test_c0_ratchets`) |
| size | pass | `autopilot.py` 1,090 and `ptt.py` 1,822 lines, at their budgets |
| append_only | pass | no on-main log file changed |
| categories | pass | 176 test files, each in one category |
| **secrets** | **fail** | one key-shaped value, in imported commit `e691027` (see below) |
| **commits** | **fail** | 4 of 34 imported non-merge commits do not end with the trailer (see below) |
| mic | pass | no line marks a microphone step settled |
| revert | pass | the 3 commits revert onto the base |
| logs | pass (strict) | plus 14 advisories: the batch log and status files of the merged branches are named for their own batches, as expected on an integration |
| targeted | pass | 76 test files: 1,873 passed, 6,739 subtests, 564.6 s |

### Why `secrets` and `commits` fail

Both failures come from history, not from the code on `main`. The consolidation's octopus merge `11dd422c` made the
tips of 14 old branches its parents. Any gate run over `4336587c..19b68814` therefore judges the 34 non-merge commits
of those branches that were not already in `main`. The same two checks fail without `--committed`
(`gate-main-net.out`, exit 1). The consolidation's own gate pass judged the staged tree, before those commits were in
HEAD's history.

- **`secrets`:** `tests/test_injection.py:93` at `e691027` (2026-11-07, branch `fix/p7-safety`, #33). The value is
  the scrubber test's fake OpenSSH private key: a standard header and two 42-character pieces joined at run time, far
  shorter than a real key. Its twin commit `e1cb6795` put the same fixture into `main` before the consolidation
  (`4336587c` already contains it). So the merge added no new key-shaped value to the tree; it only brought a second
  commit that adds it into the history.
- **`commits`:** these four imported commits do not end with the trailer:
  - `1f68652` (#66, the 2026-11-02 handoff);
  - `c9c5fb6` and `e345fba` (#41's two reverts);
  - `7e9467b` (`docs/system-design-current`).

  The consolidation kept historical attribution on purpose (`docs/log.d/2026-11-20-consolidate-main.decisions.md`,
  entry 9).

**Neither failure can be fixed without rewriting `main`'s published history,** which the brief and AGENTS.md forbid.
It will not recur: later batches are judged from a base at or after `19b68814`, which already contains these commits.
This is recorded as an open exception for Ahmad to accept. It is not counted as a pass.

## By area

From the JUnit file of run 1 (`suite-main.xml`); one test file belongs to one area. These are test cases; subtests
are counted only in the totals.

| Area | Test files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| Consent and approval | 23 | 517 | 0 | 0 | 0 |
| Stop and cancellation | 8 | 139 | 0 | 0 | 0 |
| Capability registry | 8 | 124 | 0 | 0 | 0 |
| Browser integration | 15 | 298 | 0 | 0 | 0 |
| Memory and persistence | 6 | 172 | 0 | 0 | 0 |
| Recovery and rollback | 10 | 211 | 0 | 0 | 0 |
| End-to-end scenarios (fakes) | 1 | 16 | 0 | 0 | 0 |

The files in each area (`tests/test_<name>.py`):

- Consent and approval: approvals, task_approvals, cloud_consent, consent_fixes, review_consent_findings,
  recheck_consent_findings, recheck2_consent_findings, recheck3_consent_findings, readonly_confirm_gap, bound_targets,
  target_binding, equivalent_tiers, click_tiers, form_submit, send_verification, authz, authgate, actor_gateway,
  cloud_disclosure, cloud_route, typing_gateway, listen_gateway, addon_lookup_gateway.
- Stop and cancellation: cancel_safety, undo_cancel_gateway, step_tokens, single_schedule_cancel,
  single_schedule_cancel_more, helper_tracking, procctl, gateway_concurrency.
- Capability registry: contracts, c1_contracts, c1_owners, capability_contract, c0_ratchets, action_specs,
  prepared_specs, planned_steps (plus the gate's `catalog` and `contracts` checks above).
- Browser integration: the `browser` category of `scripts/test_report.py` (addon_js, addon_prompt, bridge,
  bridge_protocol, bridge_results, browse, browser_trials, m3, m5, pagedraft, pageverify, sourcelinks, webcatalog,
  webplace, webresults).
- Memory and persistence: contextstore, recall, remember, taskstore_transitions, effect_events, audit_log.
- Recovery and rollback: reliability, longtask, orchestrator, resume, fileops, organize, ossettings, patches,
  patch_safety, lifecycle_states.

By the repository's own categories (`scripts/test_report.py suite-main.xml`):

| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 51 | 816 | 0 | 0 | 0 |
| integration | 19 | 458 | 0 | 0 | 0 |
| speech | 10 | 248 | 0 | 0 | 0 |
| browser | 15 | 298 | 0 | 0 | 0 |
| memory | 3 | 117 | 0 | 0 | 0 |
| safety | 70 | 1397 | 0 | 0 | 0 |
| agents | 8 | 237 | 0 | 0 | 0 |
| **all** | 176 | 3571 | 0 | 0 | 0 |

## What these runs do not show

They use fakes for the desktop, the browser, the microphone, the speakers and the cloud models. They say nothing
about hearing, speaking, the real X11 desktop, the real Firefox or live Stop latency; those are in
`LIVE_ACCEPTANCE_MATRIX.md`. The same runs on main with #69 merged are in `GATE3_REVIEW.md`.
