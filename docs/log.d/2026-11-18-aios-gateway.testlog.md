# Test log — aios-gateway (RFC-01 A1–A5, C2 events), 2026-11-18

Branch `feat/aios-gateway` from `3651fb2`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Every pytest and mypy run
outside the gate under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`; `scripts/gate.py --targeted` takes
the lock itself.

| When | Command | Result |
|---|---|---|
| unit 0, inventory (docs only) | `scripts/gate.py --targeted` | PASS (exit 0; 55 advisories: other batches' record names, uncertified base) |
| A1, before the gate | `pytest tests/test_authz.py tests/test_m2.py tests/test_approvals.py tests/test_c0_ratchets.py` | FAIL as found: 1 failed, 57 passed — the mode ratchet counted `authz:verdict_for` (gate's body, moved to the leaf) as a new mode check; `CENTRAL_RULE` names it as the policy's own rule |
| A1 | same files plus `tests/test_c1_owners.py tests/test_c1_contracts.py` | PASS, 96 passed, 1525 subtests |
| A1 | `mypy --strict src/voice_os/authz.py src/voice_os/policy.py` | PASS |
| A1 | `scripts/gate.py --targeted` | first FAIL (categories: `tests/test_authz.py` in no category of `scripts/test_report.py`; added to "safety"), then PASS (exit 0, every check) |
| C2, first run | `pytest tests/test_effect_events.py tests/test_authz.py tests/test_c0_ratchets.py tests/test_readonly_strict.py` | FAIL as found: 10 subtests — the test's helper `_outcome` shadowed unittest's own attribute; renamed |
| C2 | same files plus `tests/test_c1_contracts.py tests/test_c1_owners.py` | PASS, 118 passed, 1605 subtests (incl. a child process killed with `os._exit` after its effect: recovered once as `recovered_unknown`, outcome "unknown") |
| C2 | `mypy --strict src/voice_os/authz.py src/voice_os/authgate.py src/voice_os/policy.py` | PASS |
| C2 | `scripts/gate.py --targeted` | FAIL on one check only (categories: "authgate" named before `tests/test_authgate.py` exists; every other check PASS, targeted pytest PASS); the name removed until A2 |
| C2, after that fix | `scripts/gate.py --checks categories,ruff,append_only,logs` | PASS (exit 0) |
| A2 | `mypy --strict src` | PASS (182 files) |
| A2 | `pytest tests/test_authgate.py tests/test_effect_events.py tests/test_authz.py` | PASS, 53 passed, 154 subtests |
| A2, before the ratchet updates | `pytest tests/test_c0_ratchets.py tests/test_c1_owners.py tests/test_c1_contracts.py tests/test_size_budget.py` | FAIL as expected: 4 (the gateway's broker calls, `gateway=` not taken as handing on, `Gateway._decide` reading the owner table, the boundary's sites) |
| A2, after | same plus `tests/test_authgate.py` | PASS, 84 passed, 1491 subtests |
| A2 | `pytest` test_m2 approvals task_approvals prepared_specs target_binding autonomy handsfree form_submit form_fill_target revision schedules longtask cancel_safety size_budget readonly_strict controls autofix | PASS, 410 passed, 398 subtests |
| A2 | `scripts/gate.py --targeted` | PASS (exit 0, every check, the targeted tests of the changed modules) |
| A3 | `mypy --strict src` | PASS (182 files) |
| A3 | `pytest` test_m2 task_approvals prepared_specs target_binding autonomy schedules approvals cancel_safety step_tokens controls (the T6 suites, sentinel on) | PASS, 267 passed, 234 subtests; the sentinel saw 169 capability runs, 0 violations (debug count in a scratch copy: m2 9, task_approvals 63, prepared_specs 0, target_binding 10, autonomy 7, schedules 9, approvals 3, cancel_safety 4, step_tokens 17, controls 47) |
| A3, **mutation check** | scratch copy of the worktree (the session scratchpad, `/tmp/claude-1000/…/scratchpad/mutation`, not the repo) with `with self.gateway.executing(...)` deleted from `Runtime._once`, the same ten suites | **FAIL as meant: 88 errors** (each "RFC-01 T6: a capability ran outside Gateway.executing"), 267 passed. The first run of this check passed (177 passed): the sentinel's suites were keyed `tests.test_m2`, which pytest never names a module; fixed to file names, then the real code PASS and the mutation FAIL as above |
| A3 | `pytest tests/test_authgate.py` (with the runtime's tests: allowed step, asked step, expiry before execution, a desktop changed after approval, no record no effect, unhealthy log, stop part way, undo after its action, the sentinel itself) | PASS, 36 passed, 35 subtests |
| A3 | `pytest` readonly_strict handsfree longtask form_submit form_fill_target revision autofix fileops send_verification dictation engine c0_ratchets c1_owners c1_contracts lifecycle_states audit_log size_budget | PASS, 437 passed, 1704 subtests |
| A3 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| **whole suite at 46cfaff (A3)** | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **FAIL: 1 failed, 3193 passed, 9170 subtests, 408 s**; peak RSS 1,089,264 KiB; output `state/backups/program/aios-2026-11-18-phase3/suite-46cfaff.txt`. The failure is mine: `tests/test_session_temp.py` runs a copy of `tests/conftest.py` alone, where the T6 fixture's `from tests.gateway_sentinel import …` cannot import (`No module named 'tests'`) |
| T6 fix | the suite list moved into `tests/conftest.py`, the helper imported only inside a T6 suite; `pytest tests/test_session_temp.py tests/test_m2.py tests/test_authgate.py` | PASS, 57 passed |
| T6 fix, mutation check again | the scratch copy (executing deleted) with the fixed conftest, the ten T6 suites | FAIL as meant: 88 errors, 267 passed |
| T6 fix | `scripts/gate.py` (every check; the reached tests run by hand above) | PASS (exit 0) |
| A4, first run | `pytest tests/test_authgate.py` form_submit form_fill_target c0_ratchets c1_owners c1_contracts readonly_strict form_target | FAIL as found: 1 — the fill's `requested` had no effects (the owner contract was applied after it was written); applied first |
| A4 | same | PASS, 209 passed, 1535 subtests |
| A4 | `pytest tests/test_authgate.py` form_submit form_fill_target form_target c1_owners handsfree task_approvals layla | PASS, 227 passed, 345 subtests |
| A4 | `mypy --strict src` | PASS |
| A4 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| A5 | `mypy --strict src` | PASS |
| A5 | `pytest tests/test_authgate.py` revision c0_ratchets c1_owners c1_contracts readonly_strict | PASS, 151 passed, 1527 subtests |
| A5 | `pytest` cloud_route readonly_confirm_gap autonomy m4 layla draft handsfree size_budget | PASS, 192 passed, 340 subtests |
| A5 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| **whole suite at c807252 (A5, the head)** | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3202 passed, 0 failed, 9176 subtests, 422.6 s** (base 3133 + the 69 new tests); peak RSS 1,093,456 KiB, wall 7:09; output `state/backups/program/aios-2026-11-18-phase3/suite-c807252.txt` |
| live checks | microphone, the real window, Mousepad, Firefox forms, a real disk failure | MANUAL-PENDING: none of these units changes a spoken line, but the gateway sits under every approval; Ahmad's live run of an approve, an approve submit, a form fill and a proofread after merge |
| records | `scripts/gate.py` (every check) | PASS (exit 0) |

## Review round (2026-11-18)

| When | Command | Result |
|---|---|---|
| H1 | `pytest tests/test_authgate.py` + the reached suites (m2 task_approvals form_submit form_fill_target revision cancel_safety step_tokens approvals autonomy schedules controls prepared_specs target_binding c0_ratchets c1_owners handsfree longtask effect_events) | PASS, 484 passed, 669 subtests |
| H1, against `b804423` | the new `StopTests` copied into an export of `b804423` | FAIL as meant: 6 of 6 (the step ran, the button was pressed, the fill typed, a grant survived Stop, an allow was issued during Stop, a stopped grant read `forged`) |
| H1 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| M1, M2 | `pytest tests/test_authgate.py` | PASS, 54 passed |
| M2, mutation | the reviewer's bypass appended to `forms.py` in a scratch copy (`_issue` minted grant, `Broker.grant(...)`, press under it) | FAIL as meant: `test_no_module_but_authgate_touches_the_gateway_s_private_names`, `test_t1_…` (2 failed, 89 passed); with `tier_source="registry"` in it, `test_only_the_runtime_asks_for_a_registry_tier…` fails too. The reviewer saw 81 passed with the same bypass at `b804423` |
| M1, against `b804423` | `test_a_registry_tier_is_the_runtime_s_alone_and_never_below_the_registry` | FAIL as meant (forms got an auto grant at tier 0) |
| M1, M2 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| M3 | `pytest tests/test_authgate.py` form_submit form_fill_target revision m2 cancel_safety step_tokens c1_contracts supervise | PASS, 218 passed, 1318 subtests |
| M3, against `b804423` | `GuardTests` copied into the export | FAIL as meant: 7 of 10 (the literal pin, the off-mode check and one test's parent pass there, as pins do) |
| M3 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| lows | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 92 passed, 98 subtests (two earlier tests now expect the abandoned grant's `denied changed`) |
| lows | the T6 suites and the reached ones (m2 … fileops, 23 files) | PASS, 602 passed, 1883 subtests |
| lows, against `b804423` | `LowFindingTests` copied into the export | FAIL as meant: 10 of 10 |
| lows | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2-1 | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 93 passed, 98 subtests |
| C2-1, against `b804423` | the three new tests | FAIL as meant: 3 of 3 (the scroll rolled the site back; an undo named nothing) |
| C2-1 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2-2, C2-9, first run | `pytest tests/test_authgate.py tests/test_effect_events.py` | FAIL as found: import cycle (`audit` → `files` → … → `forms` → `audit.redact`); `redact` now imported where the default is built. Then 1 failed: the old "synced before the body" test built an unbound log, which now fails closed; it now asserts the fsync order (C2-13) |
| C2-2, C2-9 | same | PASS, 100 passed, 98 subtests |
| C2-2, C2-9 | `pytest` m1 m2 voice_os addon_prompt autonomy readonly_strict c0_ratchets c1_owners c1_contracts cli_flags controls handsfree task_approvals prepared_specs target_binding schedules approvals cancel_safety step_tokens form_submit form_fill_target revision engine session_temp size_budget | PASS, 589 passed, 1900 subtests |
| C2-2, C2-9, against `b804423` | `DurableLogTests` copied into the export | FAIL as meant: 7 of 7 (the effect ran with no file, the roots gave none, the second writer's rotation lost the first's file, a live writer's attempt was recovered) |
| C2-2, C2-9 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2-3 | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 103 passed, 98 subtests |
| C2-3 | `pytest` m2 task_approvals autonomy schedules cancel_safety step_tokens controls approvals prepared_specs target_binding form_submit revision supervise longtask | PASS, 344 passed, 251 subtests |
| C2-3, against `b804423` | `AttemptTests` copied into the export | FAIL as meant: 3 of 3 (a retry read as a conflict; the crash in the second try read `verification_failed` and was not recovered) |
| C2-3 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2-4, C2-5 | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 107 passed, 98 subtests |
| C2-4, C2-5 | `pytest` m2 task_approvals cancel_safety step_tokens controls autonomy schedules approvals lifecycle_states | PASS, 279 passed, 254 subtests |
| C2-4, C2-5, against `b804423` | `TornLineTests`, `AfterTheLimitTests` copied into the export | FAIL as meant: 4 of 4 (the attempted after a fragment read `not_attempted`; the late work read `cancelled`) |
| C2-4, C2-5 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| mediums | `pytest tests/test_authgate.py tests/test_effect_events.py` m2 task_approvals readonly_strict approvals autofix cancel_safety controls form_submit revision | PASS, 308 passed, 214 subtests (the writer test now heals only on a synced write) |
| mediums, against `b804423` | `MediumFindingTests` copied into the export | FAIL as meant: 4 of 4 (tier 1 allowed and tier 2 asked after a failed fsync; `authorization` written `[redacted]`; the folder never synced; the digest of the arguments in the file) |
| mediums | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2 lows, first run | `pytest tests/test_authgate.py tests/test_effect_events.py` | FAIL as found: 1 — the private-name test found `authgate._line` also a local name in `browse`; renamed `_event_line` |
| C2 lows | same | PASS, 118 passed, 97 subtests (with the real child-process tests: Stop, time limit, outside SIGKILL) |
| C2 lows | `pytest` the T6 suites + c0_ratchets c1_owners c1_contracts readonly_strict form_submit form_fill_target revision lifecycle_states engine voice_os | PASS, 525 passed, 1764 subtests |
| C2 lows, against `b804423` | `LowRecordTests`, `ChildProcessTests` copied into the export | `LowRecordTests` FAIL as meant, 4 of 4 (the start hung on a FIFO, a sentence kept as words, an attempt lost in two rotations, recovery reported an event it had not written); `ChildProcessTests` pass there too (the coverage C2-13 asked for) |
| C2 lows | `scripts/gate.py` (the full default gate, before the last commit) | PASS (exit 0, every check) |
| C2 lows | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| after the last fix (`e0372ba`) | `pytest` the touched modules' suites and the T6 suites (32 files) | PASS, 823 passed, 2092 subtests |
| **whole suite at `e0372ba`** | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3256 passed, 0 failed, 9177 subtests, 422.9 s** (3202 before the review round + 54 new tests); peak RSS 1,152,460 KiB, wall 7:13; output `state/backups/program/aios-2026-11-18-phase3/suite-e0372ba.txt` |
| records | `scripts/gate.py` (every check) | PASS (exit 0) |

## Review round 2 (2026-11-18)

| When | Command | Result |
|---|---|---|
| Stop no-wait (N1/N3), first run | `pytest tests/test_authgate.py -k StopNeverWaits` | FAIL as found: the actor's registry has no `open_app` (the probe step now uses `launch_application`, tier 1) and the fill reply names its fields (asserted with `assertIn`) |
| Stop no-wait | same | PASS, 4 passed, 10 subtests (real holder processes, asleep and SIGSTOPped) |
| Stop no-wait, against `51d79ae` | `StopNeverWaitsTests` copied into an export of `51d79ae` | FAIL as meant: 4 of 4 tests, 9 of 10 subtests (halt left the token, the jobs and the keys untouched while the holder held the lock; each owner's reject and the listen path's Stop waited; a write and an attempted waited with no limit). The one that passes there, halt with nothing waiting, writes no record in Stop |
| Stop no-wait, against `51d79ae` | a probe (`scratchpad/probe_ran.py`): halt with a fill waiting, a step's attempted waiting for the lock | at `51d79ae` the step **ran after Stop** (`['ran']`); at the fix it does not (`Unrecorded`) |
| Stop no-wait | `pytest tests/test_authgate.py tests/test_effect_events.py tests/test_authz.py tests/test_size_budget.py tests/test_c0_ratchets.py tests/test_c1_owners.py` | first FAIL as found (the C0 ratchet saw the broker's cancel move to `Gateway.stop_now`; `stop_now` joined `GATEWAY_CHANGES`), then PASS, 160 passed, 386 subtests |
| Stop no-wait | `pytest` addon_prompt agentpipes agentjobs cross_safety m1 m2 reliability schedules voice_os controls form_submit form_fill_target revision cancel_safety step_tokens handsfree approvals task_approvals | PASS, 458 passed, 980 subtests |
| Stop no-wait | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| auth items (L6, N1, N2, N4, M1 positional) | `pytest tests/test_authgate.py -k "AuthRecheck or StaticTests"` | PASS, 11 passed |
| auth items | `mypy --strict src`; `pytest` authgate effect_events authz c0_ratchets c1_owners revision step_tokens cancel_safety m2 task_approvals longtask controls | PASS (182 files); 315 passed, 448 subtests |
| auth items, against `51d79ae` | `AuthRecheckTests` and the positional-source test copied into the export | FAIL as meant: N1 ("I cannot do that.", `gateway stopped`), N2 (the `RuntimeError` left the attempt with no end), N4 (`stopped` for the time limit); the L6 pin and the positional-source test pass there, as pins do |
| L6, mutation | `fill_form` registered at tier 3 (table 2) in a scratch copy | at the fix the L6 pin FAILS as meant (`{'forms:fill_form': (3, 2)}`); at `51d79ae` the same plant passes test_authgate, test_authz, test_c1_owners and test_c0_ratchets (157 passed) and the forms suites (79 passed): only `test_c1_contracts`' capability-set pins fail, as any new capability makes them |
| M1 positional, mutation | `AuthorisationRequest("forms", "submit_form", 0, "registry", …)` appended to `forms.py` in a scratch copy | at the fix `test_only_the_runtime_asks_for_a_registry_tier…` FAILS as meant; at `51d79ae` all 6 static tests pass with it |
| auth items | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| C2 lows, first run | `pytest tests/test_authgate.py tests/test_effect_events.py` | FAIL as found: the composition-root pin, now over the scripts, found a tenth part in `field_check` (its menu check's `Runtime`); it gets the log too |
| C2 lows | same | PASS, 132 passed, 109 subtests |
| C2 lows | `mypy --strict src`; `pytest` authgate effect_events authz m2 voice_os cli_flags session_temp action_specs autonomy readonly_strict c0_ratchets c1_owners c1_contracts controls reliability cross_safety; private_state m1 m3 m6 contextstore editorext addon_prompt | PASS (182 files); 417 passed, 1852 subtests; 243 passed, 173 subtests |
| C2 lows, against `51d79ae` | `C2RecheckTests` and the composition-root pin copied into the export | FAIL as meant: N3 (ten parts in field_check and slice_demo with the memory default), N2 (two `recovered_unknown` for one attempt), N5 (3 recoveries for 3 apps), N6 (the write that made the file reported success with its folder unsynced), N7 (wrote while another writer held the replaced, and the removed, lock file); N4 passes there, as a pin does |
| N4, mutation | the runtime's step id made `"<capability> #1"` (outside its shape) in a scratch copy | at the fix the N4 test FAILS as meant (`step_id` written as `""`); at `51d79ae` the same plant passes test_authgate, test_effect_events, test_action_specs and test_authz (152 passed) |
| C2 lows | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| numbering, residuals | `git grep BC-8 -- src docs/status.d docs/aios` | none left (BC-12 in the `PART_WAY` comment and the status file; entry 16 stays, corrected by entry 28) |
| numbering, residuals | `scripts/gate.py` (the full default gate, before the last commit) | PASS (exit 0, every check) |
| numbering, residuals | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| whole suite at `298e7c2` | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | PASS: 3270 passed, 0 failed, 9189 subtests, 425.2 s (3256 + 14 new tests); peak RSS 1,256,048 KiB, wall 7:15; `state/backups/program/aios-2026-11-18-phase3/suite-298e7c2.txt` |
| the re-checks' probes at `298e7c2` | the auth re-check's `test_zz_recheck.py` and the C2 re-check's `test_review_c2_recheck.py` in an export | auth: 30 passed; the 4 failing are PROBE tests that asserted N1, N2, N3 and N4 as they were, now fixed (L6's PROBE still passes: the fix is the pin). C2: 25 passed, 2 failed: A8 (holds the lock 0.2 s, the bound itself; its kept event lands with the next write; passes with the bound raised) and B4 (one writer's events all rotated out in some runs: entry 30) |
| lock polling (entry 30) | B4 at the old polling (0.5 ms doubling to 10 ms), at a 1 ms cap, and at the finer polling (0.1 ms rising to 2 ms); `b4_robust.py` (15 runs); a probe timing each writer's waits for the lock | old: B4 failed 2 of 4 runs, waits up to 16–26 ms; 1 ms cap: failed 2 of 6 (not taken); finer: passed 18 of 21, waits 2.5–5.0 ms; `51d79ae`: passed 6 of 6; judged without the finish-together assumption, 15 of 15 clean (no torn line, no gap; a writer with none kept had ended before the oldest kept event) |
| lock polling | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 132 passed, 109 subtests |
| lock polling | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| lock polling | `scripts/gate.py` (the full default gate, before the last code commit) | PASS (exit 0, every check) |
| **whole suite at `749bd61`** (the last code commit) | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3270 passed, 0 failed, 9189 subtests, 425.6 s** (3256 before round 2 + 14 new tests); peak RSS 1,256,068 KiB, wall 7:16; output `state/backups/program/aios-2026-11-18-phase3/suite-749bd61.txt` |
| records | `scripts/gate.py` (every check) | PASS (exit 0) |

## Review round 3 (2026-11-18)

| When | Command | Result |
|---|---|---|
| R6, R2-1 | `pytest tests/test_authgate.py -k "StopFirstPart or StopNeverWaits or StopTests"` | PASS, 13 passed, 10 subtests |
| R6, R2-1, against `d24bb36` | `StopFirstPartTests` copied into an export of `d24bb36` | FAIL as meant: 3 of 3 (halt left the token, the jobs and the keys untouched while its trail write waited on a FIFO; the trail's open waited on the FIFO for 2 s; a raising hook left the token, the jobs and the keys untouched) |
| R6, R2-1 | `pytest` authgate effect_events authz approvals task_approvals readonly_strict readonly_confirm_gap c0_ratchets c1_owners size_budget controls handsfree revision form_submit form_fill_target cancel_safety step_tokens m2 agentpipes agentjobs schedules autonomy; `mypy --strict src` | PASS, 663 passed, 1527 subtests; mypy no issues |
| R6, R2-1 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| R3, R1, R2, R4 | `pytest tests/test_authgate.py tests/test_effect_events.py` | PASS, 139 passed, 111 subtests |
| R3, R1, R2, R4, against `d24bb36` | `KeptAndCarriedTests` copied into the export | FAIL as meant: 4 of 4 (5 of 5 with R3's two subtests: a child whose `completed` was kept read `attempted` after it exited, and after it closed its log; the carrying rotation synced no file; no count of the 3 dropped; the start whose recovery met the lock left `gone` attempted after the next decision) |
| R3, R1, R2, R4 | `pytest` authz approvals task_approvals readonly_strict c0_ratchets c1_owners c1_contracts controls revision form_submit form_fill_target cancel_safety step_tokens m2 voice_os session_temp action_specs lifecycle_states engine; `mypy --strict src` | PASS, 435 passed, 1691 subtests; mypy no issues (182 files) |
| R3, R1, R2, R4 | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| **whole suite at `24f5627`** (the last code commit) | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3277 passed, 0 failed, 9191 subtests, 426.1 s** (3270 before round 3 + 7 new tests); peak RSS 1,247,700 KiB, wall 7:16; output `state/backups/program/aios-2026-11-18-phase3/suite-24f5627.txt` |
| records | `scripts/gate.py` (the full default gate, before the last commit) | PASS (exit 0, every check) |

## GATE-2 (2026-11-18)

| When | Command | Result |
|---|---|---|
| residuals | `pytest tests/test_authgate.py -k StopFirstPart` | PASS, 6 passed (4 new: a raising hook skips none of halt's resets and is recorded; the broker contains it on supersede and Stop; a short write leaves a whole line; a write that fails part way ends its half line and never raises) |
| residuals, against `b9c1201` | the same file copied into an export of `b9c1201` | FAIL as meant: 4 of 4 new (halt raised `RuntimeError`; supersede raised `ValueError`; the trail held a torn line after 7-byte writes; the line after a failed write was glued to the half line) |
| residuals | `scripts/gate.py --targeted` | PASS (exit 0, every check: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs, targeted) |
| A6, E4 first | `pytest tests/test_actor_gateway.py -k E4Tests` against an export of `34b7061` | the E4 test PASSES at once (F1's own check in `offer_forget`), recorded as GATE-1 foresaw; the gateway-refuses-and-records test FAILS as meant (no actor event in the effect log) |
| A6, against `34b7061` | the whole new file in the export | FAIL as meant: 23 of 27 (counting subtests): no actor decision recorded, no grant held by the question's action, no `open_lease` on the gateway; the 4 that pass are E4's first and the checks that already held |
| A6 | `pytest tests/test_actor_gateway.py` | PASS, 13 passed, 20 subtests |
| A6 | `pytest` actor_gateway authgate c0_ratchets c1_owners c1_contracts authz effect_events size_budget | PASS, 216 passed, 1651 subtests |
| A6 | `pytest` c1_owners m2 approvals task_approvals prepared_specs target_binding autonomy handsfree form_submit form_fill_target revision schedules longtask cancel_safety supervise autofix orchestrator readonly_confirm_gap readonly_strict dictation_commands controls (T6 over the actor's suites now); cloud_disclosure cloud_route | PASS, 497 passed, 580 subtests; 61 passed, 34 subtests |
| A6 | `mypy --strict src`; `ruff check src tests scripts` | PASS (183 files); all checks passed |
| A6 | `scripts/gate.py --targeted` | FAIL, one check: categories (the new `tests/test_actor_gateway.py` in no category of `scripts/test_report.py`); every other check PASS, targeted tests PASS |
| A6 | `actor_gateway` added to the safety category; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` (the targeted tests had passed on the same code) | PASS (exit 0) |
| A7, A7+ | `pytest tests/test_typing_gateway.py tests/test_pagedraft.py` | PASS, 20 passed, 4 subtests (14 new) |
| A7, A7+, against `1a42803` | the new file in an export of `1a42803` (its `phrases` import and the page's new arguments taken out so it collects) | FAIL as meant: 16 of 18 (counting subtests): no field, writer or page decision recorded, no grant held while typing; the page draft clicked the text field in read-only and dry-run mode ("Writing in Claude. I clicked the text field…": F-2) |
| A7, A7+ | `pytest` action_specs aios capability_contract copying equivalent_tiers dictation_commands dictation fuzzy m1 layla handsfree m4 send_verification voice_os reliability planned_steps m3 draft pagedraft revision browse controls m2 c0_ratchets c1_owners authgate authz c1_contracts actor_gateway typing_gateway bridge cross_safety | PASS, 702 passed, 3537 subtests |
| A7, A7+ | `mypy --strict src`; `ruff check src tests scripts` | PASS (184 files); all checks passed |
| A7, A7+ | `scripts/gate.py --targeted` | PASS (exit 0, every check) |
| Q2 | `pytest tests/test_listen_gateway.py` | PASS, 7 passed, 1 subtest (7 new) |
| Q2, against `90808b9` | the new file in an export (needs `Engine(approvals_log=…)`, so it fails at construction there); a probe in the export | FAIL as meant, 7 of 7; the probe: `Engine(dry_run=True)` typed `['Hello.']` (F-3) and the listen runtime's broker had no trail (`None`, BC-5) |
| Q2 | `pytest` m1 m2 voice_os addon_prompt authgate effect_events cli_flags c0_ratchets c1_owners c1_contracts authz listen_gateway typing_gateway actor_gateway engine | PASS, 379 passed, 1723 subtests |
| Q2 | `mypy --strict src`; `ruff check src tests scripts` | PASS (184 files); all checks passed |
| Q2 | `scripts/gate.py --targeted` | FAIL, targeted only: 2 failed, 3145 passed, 8980 subtests (426 s): `test_readonly_strict`'s Dictator test built the dictator with no gateway (now a required keyword); every other check PASS |
| Q2 | the test gives the dictator a memory-log gateway (and `tests/live_flow.py`, a live script never run here, gets one on the durable log); `pytest tests/test_readonly_strict.py`; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS, 38 passed, 32 subtests; gate exit 0 |
| step 4 | `pytest tests/test_cloud_consent.py` | PASS, 9 passed, 6 subtests (9 new) |
| step 4, against `6e011a9` | a probe in an export: a read-only actor's free question to a stand-in cloud model | at the base it was sent with no grant held (`[None]`) and no actor decision recorded (`[]`); now each send is a consent decision, sent inside its grant |
| step 4 | `pytest` cloud_consent c1_owners authz c0_ratchets authgate autonomy engine cloud_disclosure cloud_route | PASS, 343 passed, 539 subtests |
| step 4 | `pytest` on the 45 files that use the model senders, the autopilot or the planner (action_specs … windows) | 2 failed, 990 passed: `test_contextstore`'s planner-note tests patched `ptt.agent_settings`, which the moved observation no longer reads; they patch `voice_os.report.load_settings` now (as `test_autonomy`'s screen-text test) |
| step 4 | `pytest tests/test_contextstore.py tests/test_autonomy.py`; `mypy --strict src`; `ruff check src tests scripts` | PASS, 136 passed, 183 subtests; mypy no issues (185 files); all checks passed |
| step 4 | `scripts/gate.py --targeted` | FAIL, targeted only: 1 failed, 3193 passed, 9202 subtests (436 s): `test_step_tokens`' `test_the_refusal_to_start_it_again_expires` (a 0.05 s time limit and a 0.55 s sleep, under the full run's load); every other check PASS |
| step 4 | `pytest tests/test_step_tokens.py` alone, then `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS, 20 passed (the timing test is unrelated to the change: it never reaches a model request); gate exit 0 |
| step 5 | `pytest tests/test_undo_cancel_gateway.py` | PASS, 10 passed, 7 subtests (10 new: the undo with all four conditions, and each failing; cancel all asked, rejected, partly gone, a failed atomic write, one schedule unasked under its own decision, read-only and dry-run words) |
| step 5, against `e2e0597` | the new file in an export | FAIL as meant: 12 of 15 (counting subtests): the undo ran with no decision and no `rolled_back`; a stale or unidentified undo was not refused by the gateway; cancel all cancelled at once ("Cancelled 4 schedules." with no question); the restricted-mode words and one check held there already |
| step 5 | `pytest` schedules revision c1_owners c0_ratchets authz authgate actor_gateway readonly_strict readonly_confirm_gap dictation_commands effect_events undo_cancel_gateway c1_contracts longtask supervise handsfree; `mypy --strict src`; `ruff check` | PASS, 430 passed, 1914 subtests; mypy no issues (185 files); all checks passed |
| step 5 | `scripts/gate.py --targeted` | FAIL, targeted only: 1 failed, 3203 passed, 9219 subtests (436 s): the same timing test as at step 4 (`test_step_tokens`' `test_the_refusal_to_start_it_again_expires`: its second step must come within 0.5 s of a 0.05 s time-out, which the full run's load exceeds); every other check PASS |
| step 5 | that test alone, three times; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS 3 of 3 (2.3 s each; it never reaches a path step 5 changed: a bare runtime with a memory log); gate exit 0. For the whole-suite run: noted as load-sensitive |
| E1 | `pytest` addon_lookup_gateway addon_prompt c1_owners authz c0_ratchets m2 voice_os; `mypy --strict src`; `ruff check` | PASS, 113 passed, 350 subtests (4 new); mypy no issues; all checks passed |
| E1, against `aff5186` | the new file in an export | FAIL as meant: 4 of 5 (counting subtests): read-only and the dry run called `amo.search` (the patched lookup answered, "No extension matched ublock origin."), and an unwritable record did not stop it |
| E1 | `scripts/gate.py --targeted` | FAIL, targeted only: 3 failed, 3204 passed, 9222 subtests (433 s): two `test_m3` cases pinned the old dry-run and read-only add-on replies, which BC-8 (approved) changes ("I would install uBlock Origin by Raymond Hill. The browser would not open." → "I would look up ublock origin in the add-on store, then ask before installing it."; "Read only mode will not install uBlock Origin." → "… ublock origin."); the step-tokens timing test as before |
| E1 | the two `test_m3` cases updated to BC-8's words; `pytest tests/test_m3.py tests/test_step_tokens.py`; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS, 66 passed, 18 subtests; gate exit 0 |
| E9, E10 | `pytest` dormant_paths readiness addon_prompt m3; `mypy --strict src`; `ruff check` | PASS, 95 passed, 64 subtests (4 new); mypy no issues; all checks passed |
| E9, E10, against `b55ab27` | the new file in an export | FAIL as meant: 4 of 4 (`install` and `_download_with_python` still there, `stt` imported `urllib`; `install_addon` also called from `extension.install`; a direct `install_addon` call went on to open the browser) |
| E9, E10 | `scripts/gate.py --targeted` | FAIL, targeted only: 1 failed, 3210 passed, 9222 subtests (438 s): the step-tokens timing test again; it passes alone and with every `tests/test_s*.py` suite in one process (231 passed), so it fails only under the whole run's load |
| E9, E10 | `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS (exit 0) |
| M1, M7 | `pytest tests/test_non_effects.py` | PASS, 2 passed (2 new: no module imports the developer gate; binding from spoken words in a temporary home writes nothing outside the state folder and starts only read-only probes, with set_os_setting bound, the others refused or unplanned there: partial, decisions entry 42) |
| M1, M7 | `scripts/gate.py --targeted`; then `--checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | targeted: 1 failed (the step-tokens timing test), 3212 passed; the other checks PASS, exit 0 |
| step 9 | `pytest tests/test_gateway_concurrency.py`; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` (a tests-only change; the step's tests run here, the whole suite at the end) | PASS, 3 passed (3 new); gate exit 0 |
| A10 | core suites (authgate c0_ratchets c1_owners m1 m2 form_submit form_fill_target revision controls voice_os effect_events) after the rewrite | PASS, 331 passed, 399 subtests |
| A10 | `scripts/gate.py --targeted` | FAIL, targeted only: 2 failed, 3251 passed, 9222 subtests (437 s): `test_benchmark`'s own stand-in class named `Actor` had been given `effects=` by the rewrite (undone), and the step-tokens timing test |
| A10 | `pytest tests/test_benchmark.py tests/test_step_tokens.py`; `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` | PASS, 36 passed, 44 subtests; gate exit 0 |
| step 11 | `scripts/gate.py --checks base,mypy,ruff,catalog,contracts,size,append_only,categories,secrets,commits,mic,revert,logs` (documents only) | PASS (exit 0) |
| **whole suite at `72e7456`** | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **1 failed, 3344 passed, 9269 subtests, 442.3 s**; peak RSS 1,316,880 KiB, wall 7:38; output `state/backups/program/aios-2026-11-18-phase3/suite-gate2.txt`. The one failure is `test_step_tokens`' `test_the_refusal_to_start_it_again_expires` (a timing test: the second step must start within 0.5 s of a 0.05 s time-out) |
| the failure, probed | `pytest tests/test_step_tokens.py` alone; with every `tests/test_s*.py`; with `tests/test_a*.py tests/test_c*.py` before it; with `tests/test_cloud_consent.py` before it; with `-k` subsets of both | PASS alone (20 passed, three runs) and with the s-suites (231 passed); FAIL after the a- and c-suites (1 failed, 1129 passed) and after `test_cloud_consent.py` alone (1 failed, 28 passed); PASS with either half of `test_cloud_consent` and only `LateCompletionTests`. Order- and time-dependent; root cause not found. Not marked passing: OPEN, for the coordinator |
| the failure, found (the coordinator, verifying GATE-2) | `pytest tests/test_cloud_consent.py tests/test_step_tokens.py`, with a timing probe (a scratch pytest plugin, not committed: live threads, the collector's counts and `gc.callbacks`, the times of the runtime's `execute` and `_once`) | Reproduced: 1 failed, 28 passed. One thread alive at the test's start, so nothing was left running. The collector tracked 1,073,374 objects; importing `tests/test_step_tokens.py` alone leaves 45,580. The rest come from `tests/test_authgate.py`, which `test_cloud_consent` imports for `SRC` and `_folder`: its module-level parsed trees of every source and script (`_MODULES`, `_SCRIPTS`, GATE-1 round 2, `b1a58bc`), about 1.04 M objects. A 139 ms collection ran inside the first step's `_once` before its worker started. The refusal runs 0.5 s from that start, so it lasted to 0.641 s, past the test's fixed `began + 0.55`. In the whole suite that module is always loaded; whether a collection lands in the test's 50 ms of slack depends on what ran before |
| a first fix, rejected | the test measured from the report, keeping the 0.05 s limit; `pytest` the pair 3 times, and `scripts/gate.py --targeted` | the pair PASS 3 of 3; the gate's targeted run FAIL (1 failed, 2846 passed, 8532 subtests): there a pause came after the worker's start, and the refusal (0.05 s left at the report) was over before the second ask. Both sides need wider margins |
| the fix | a 0.1 s limit and a 2 s worker, measured from the report, sleeping to 0.51 s past it, the first worker asserted unfinished; the tier-2 sibling's worker 1.2 s → 2 s (decisions entry 46) | see the next rows |
| the fix | `pytest tests/test_cloud_consent.py tests/test_step_tokens.py`, three runs; `pytest tests/test_step_tokens.py` | PASS 3 of 3 (29 passed, 11 subtests); PASS (20 passed) |
| the fix, under injected pauses | a scratch plugin sleeps 0.3 s before, or after, each step worker's start in the two timing tests; the new tests, then the old ones in an export of `e965bd1` | new: PASS 2 of 2 with the pause before, 2 of 2 after; old: FAIL, 1 of 2 with the pause before (the refusal still on), 2 of 2 after (the refusal over at the second ask; the tier-2 worker ended before it) |
| the fix, against mutants | the new tests in that export with `runtime.py` changed: `OVERDUE_FACTOR` 20; the refusal measured from the report; a read's refusal never expiring; a tier-2 refusal expiring | each mutant FAILS one of the two tests (4 of 4 caught); the unchanged export PASSES both |
| the fix | `scripts/gate.py --targeted --base 3651fb2` with the commit message | PASS (exit 0, every check, the targeted tests included); after this row, the non-test checks again before the commit |
| fix H-1 | the new `tests/test_consent_fixes.py` (ReplyKinds) and the reviewer's `tests/test_review_consent_findings.py` (h1) against `2701eee` | FAIL as meant: 5 of 6 (no table; page and screen text sent under words and titles) |
| fix H-1 | `pytest` consent_fixes cloud_consent gateway_concurrency autonomy contextstore engine; review h1; mypy; ruff | PASS, 199 passed, 212 subtests; review h1 1 passed, 2 subtests; mypy no issues; all checks passed |
| fix H-1 | `scripts/gate.py --targeted` | targeted: 2 failed, 3257 passed, 9232 subtests: only the reviewer's H-2 and H-3 tests, adopted early (they join with their fixes; held back from this commit); every other check PASS; the two H-1 files then 4 passed, 10 subtests; `--checks` (all but targeted) exit 0 |
| fix H-2 | the new StopTests and the reviewer's h2 test against `2701eee` | FAIL as meant: 4 of 5 (Gemini asked after Stop; the reply was the answer; the action read completed; the runtime send not bounded) |
| fix H-2 | `pytest` consent_fixes review_consent_findings cloud_consent codehelp choose assistant cloud_disclosure cloud_route revision; mypy; ruff | PASS, 169 passed, 61 subtests; mypy no issues; all checks passed |
| fix H-2 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix H-3 | the new SettingsNowTests (6), the reviewer's h3 test and the changed settings-parse test against `2701eee` | FAIL as meant: 8 of 8 (Groq asked after "providers local"; route lines not read; a provider gone after the decision still sent; malformed switches kept their defaults; explain_with_claude bound a cloud route and asked with cloud_files no; Ollama's cloud models picked as local; "maybe" kept yes) |
| fix H-3 | `pytest` assistant autonomy choose cloud_consent cloud_disclosure cloud_route codehelp consent_fixes deepseek_routes models review_consent_findings routes gateway_concurrency handsfree c1_contracts bound_targets; mypy (6 modules); ruff | PASS, 368 passed, 1583 subtests; mypy no issues; all checks passed |
| fix H-3 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix M-1 | the new ForgedConsentTests (4) and StopInsideTheDecisionTests against `2701eee` | FAIL as meant: 5 of 5 (each of five forgeries granted in each of three modes, 15 subtests; no policy needed; nothing pins `Consent` beyond calls; no `Gateway.consent`; a Stop inside the decision let round 2 go) |
| fix M-1 | `pytest` authgate cloud_consent consent_fixes review_consent_findings gateway_concurrency typing_gateway readonly_strict dormant_paths autonomy planning controls actor_gateway engine listen_gateway cloud_disclosure cloud_route choose codehelp; mypy (4 modules); ruff | PASS, 511 passed, 388 subtests; mypy no issues; all checks passed |
| fix M-1 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix E7 | the new UndoFixTests (6) against `2701eee` | FAIL as meant: 6 of 6 (the undo derived from the first revision and recorded it rolled back; derived after Stop from the earlier approval; an undo that changed nothing spent the derivation in each of 4 ways; "The draft is unchanged." after a part-way undo; two undos at once both granted; `Revision` has no decision) |
| fix E7 | `pytest` authgate actor_gateway undo_cancel_gateway revision draft pagedraft dictation typing_gateway c1_contracts effect_events lifecycle_states non_effects dictation_commands controls; mypy (4 modules); ruff | PASS, 361 passed, 1446 subtests; mypy no issues; all checks passed |
| fix E7 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix E8 | the new CancelAllTests (2) and the changed single-cancel test against `2701eee` | FAIL as meant: 3 of 3 (no row for a failed write or a schedule gone, and the decision read "completed"; the single cancel ended at "completed"; the question did not name the timer) |
| fix E8 | `pytest` schedules actor_gateway c0_ratchets c1_owners undo_cancel_gateway controls authgate codehelp planning dictation_commands autonomy; mypy (3 modules); ruff | PASS, 378 passed, 530 subtests; mypy no issues; all checks passed |
| fix E8 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix C2 M1 | the new OutcomeTests in test_typing_gateway (2) and test_actor_gateway (1), and the three phrase tests' expected events, against `2701eee` | FAIL as meant: 4 of 4 new (a paste that did not land read completed; a phrase Stop ended read completed, twice; the stopped lease job read completed); the changed expectations fail there too (no verified event) |
| fix C2 M1 | `pytest` the 25 files that assert `completed` events, typing_gateway actor_gateway included; mypy (5 modules); ruff | PASS, 600 passed, 563 subtests; mypy no issues; all checks passed |
| fix C2 M1 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix C2 M2 | the new HelperTests (4: Stop, time limit and SIGKILL on the field, writer, page and listen paths, 12 subtests; typing's limit) against `2701eee` | FAIL as meant: 4 of 4 (no time limit and no tracking there: `Desktop._run` takes no limit and ends nothing; the C2 review's P2c at 2701eee: a killed helper read completed, Stop left it running) |
| fix C2 M2 | `pytest` typing_gateway (HelperTests run 3 more times, 2.4 s each) actor_gateway dictation dictation_commands pagedraft revision draft listen_gateway readiness file_window_targeting keyactions voice_os engine undo_cancel_gateway cancel_safety gateway_concurrency non_effects m6 controls; mypy (8 modules); ruff | PASS, 413 passed, 904 subtests; mypy no issues; all checks passed |
| fix C2 M2 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix auth M-1 | the new NoWindowForwardTests (writer, page draft, field, listen dictator; read-only, dry run, revoked, unrecorded with an activate spy) and the tightened listen test against `2701eee` | FAIL as meant: 13 subtests (each refused phrase brought its window forward there); the writer's dry run and the dictator's read-only, which never reached a window, pass there as controls |
| fix auth M-1 | `pytest` typing_gateway listen_gateway dictation dictation_commands pagedraft revision draft readonly_strict voice_os engine controls; ruff | PASS, 259 passed, 112 subtests; all checks passed |
| fix auth M-1 | `scripts/gate.py --targeted` | FAIL, 1 failed, 3325 passed, 9305 subtests: `test_agentjobs RetentionTests::test_a_job_that_prints_without_end_is_stopped_failed_and_its_output_cut`, whose last reply differed once under the full run (it passes alone, 4 of 4 in 3.4 s; agentjobs is not touched by this fix); every other check PASS. Run again. |
| fix auth M-1 | `scripts/gate.py --targeted` (again) | PASS (exit 0, every check, targeted tests included; the agentjobs test passed) |
| fix auth M-3 | the new CallerModeTests (4: E4's real phrases, create, the lease, spec_for) and the changed restricted cancel test against `2701eee` | FAIL as meant: 11 subtests (no decision recorded for any of them; the dry run named nothing) |
| fix auth M-3 | `pytest` actor_gateway schedules undo_cancel_gateway autofix fixes longtask readonly_strict readonly_confirm_gap action_specs bound_targets c0_ratchets authgate controls; mypy (6 modules); ruff | PASS, 411 passed, 367 subtests; mypy no issues; all checks passed |
| fix auth M-3 | `scripts/gate.py --targeted` | FAIL: contracts and 2 targeted tests (test_c1_owners): `questions:refused` reads the owner table and is a new site, so the owner tables (READERS, ASKED) were updated; then test_c1_owners c0_ratchets c1_contracts PASS, 56 passed, 1483 subtests. Run again. |
| fix auth M-3 | `scripts/gate.py --targeted` (again) | PASS (exit 0, every check, targeted tests included) |
| fix C2 M5-M7, I1, I2 | the C2 reviewer's mutation runner (`probes/mutate.py`, its test lists given the new tests) on an export of this tree, HOME a temporary folder | each mutant now FAILS a new test: X14 and X18 (StopOrderMarkerTests), X25 (the thread test's sequences), X26 and X27 (BindTests: the planted file is recorded), X4 (the copy_context test, the P8 test), X21 and X22 (TestQualityTests); nothing was written under the real home |
| fix C2 M5-M7, I1, I2 | `pytest` authgate consent_fixes gateway_concurrency non_effects actor_gateway cloud_consent; ruff | PASS, 176 passed, 143 subtests; all checks passed (these tests assert behaviour the code already had: their evidence is the mutants they kill) |
| fix C2 M5-M7, I1, I2 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| fix lease L-1 | the new LeaseBlockTests (3) against `2701eee`; the reviewer's mutation X15 on this tree | FAIL as meant: 2 of 3 (the lease stayed open after its block; revoking its own scope left it working, 3 subtests); the revoked question's record passes there (asserted now, as C2 L1 asks); X15 is killed |
| fix lease L-1 | `pytest` actor_gateway autofix authgate; ruff | PASS, 154 passed, 92 subtests; all checks passed |
| fix lease L-1 | `scripts/gate.py --targeted` | FAIL: contracts and 1 targeted test (test_c0_ratchets: the gateway's new `end_lease` call is a broker change site), so BROKER_CALLS lists it (46); then c0_ratchets c1_owners c1_contracts PASS. Run again. |
| fix lease L-1 | `scripts/gate.py --targeted` (again) | PASS (exit 0, every check, targeted tests included) |
| fix trail L3 | the new TrailTwoWritersTests (P6 and P4c shapes, with a second broker as the other writer) and the changed L-a test against `2701eee` | FAIL as meant: 2 of 2 new (kept3-kept5 lost when two writers rotated; the other writer's line landed inside a continued one); the changed L-a test fails there too (the line was continued); the new tests pass 3 times in a row here (1.4 s) |
| fix trail L3 | `pytest` approvals authgate actor_gateway listen_gateway engine effect_events private_state; mypy approvals; ruff | PASS, 262 passed, 163 subtests; mypy no issues; all checks passed |
| fix trail L3 | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included); then the trail's lock file is named among the restricted modes' audit sinks (`policy.AUDIT_SINKS`, `approvals.jsonl.lock`) and the two pins of that list are updated: c0_ratchets readonly_strict effect_events approvals PASS. Run again. |
| fix trail L3 | `scripts/gate.py --targeted` (again) | PASS (exit 0, every check, targeted tests included) |
| fix consent lows | the new LowsTests (3: the record's route and kinds, read-only compose and write-here, the free question's row) and the changed answer test (test_codehelp) against `2701eee` | FAIL as meant: 4 of 4 (no route or kinds on the events; compose and write-here sent the words in read-only; the row said tier 0) |
| fix consent lows | `pytest` consent_fixes cloud_consent effect_events authgate codehelp review_consent_findings actor_gateway autonomy planning gateway_concurrency readonly_strict; mypy (4 modules); ruff | PASS, 343 passed, 371 subtests; mypy no issues; all checks passed |
| fix consent lows | `scripts/gate.py --targeted` | FAIL: contracts and 1 targeted test (test_c0_ratchets: the gateway's read-only rule for typed sends is a new mode read), so MODE_CHECKS lists `authgate:Gateway._consented` with why; then c0_ratchets c1_owners c1_contracts PASS. Run again. |
| fix consent lows | `scripts/gate.py --targeted` (again) | PASS (exit 0, every check, targeted tests included) |
| fix infos | the new InfoFixTests (2) against `2701eee` | FAIL as meant: the dry-run listen session wrote `session.json` (read-only did not: the control); `effect_log` did not exist (a real `Desktop()` got a memory log, the C2 review's P11b) |
| fix infos | `pytest` authgate autonomy listen_gateway engine voice_os readonly_strict cli_flags; mypy (3 modules); ruff | PASS, 311 passed, 232 subtests; mypy no issues; all checks passed |
| fix infos | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
| **whole suite at `38dd7f3`** (fix round 1) | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **3403 passed, 0 failed, 9366 subtests, 450.4 s**; peak RSS 1,350,556 KiB, wall 7:46; output `state/backups/program/aios-2026-11-18-phase3/suite-38dd7f3.txt` |
| fix round 1 records | `scripts/gate.py --targeted` (docs only: the status file, the testlog) | PASS (exit 0, every check) |
| **fix round 2:** H-1 redesigned | the reviewer's `test_recheck_consent_findings` n1–n3 (copied in as written; n4 waits for its fix) and the new `PartsTests` (5) against `397af7b` | FAIL as meant: 8 of 8 (the screen text after approve sent undeclared; "diabetic" left after its run was taken out; "metformin", written by the local model, sent to the cloud check; no labelled parts there) |
| fix round 2: H-1 redesigned | `pytest` the 32 files that touch the autopilot and every file that names consent (size budget included: `autopilot.py` 1,091 lines, budget 1,092; `ptt.py` 1,822); mypy (5 modules); ruff | PASS, 814 passed, 1797 subtests; mypy no issues; all checks passed |
| fix round 2: H-1 redesigned | `scripts/gate.py --targeted` | PASS (exit 0, every check, targeted tests included) |
