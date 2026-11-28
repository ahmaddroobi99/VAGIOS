# Test log — aios-guard (GATE-3), A9: the guard enforced per kind in the test session, 2026-11-22

Branch `feat/aios-guard` from `267598e2`. Python: /home/ahmad/Desktop/OS/.venv/bin/python (the worktree has no .venv;
pyproject sets pythonpath=src); every pytest and mypy run outside the gate under
`flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`, from the worktree's root; the gate takes the lock itself.
`g3a9/` is `state/verification/finish-2026-11-21/g3-a9/`; `gate3/` is
`state/backups/program/aios-2026-11-18-phase3/gate3/`. Decisions: `2026-11-22-aios-guard-a9.decisions.md` (23-29).
In every run below the tests' limit is "enforce" (`tests/conftest.py`): each kind's primitives refuse outside a live
grant. `authgate.LIMIT` ships "off", so none of this reaches the running Voice OS.

## The change and its tests

| When | Command | Result |
|---|---|---|
| applying the prepared work | `patch -p1 --dry-run < gate3/drafts/a9.patch`, then the patch and `gate3/drafts/a9-after-patch.py` | applied cleanly on `267598e2` (offsets only, 41 files) |
| lint and types | `ruff check src tests scripts`; `mypy --strict src` | PASS: all checks passed; no issues in 185 source files (`g3a9/mypy-1.txt`) |
| before: A9's tests on `267598e2`'s src (the src change reverted in the worktree, saved as `g3a9/a9-src.patch`, then put back) | `pytest -q -p no:cacheprovider tests/test_effect_enforce.py` | FAIL as meant: 94 failed, 5 passed, 6 subtests (no primitive refused outside a grant: the code's mode was "observe"; no `MODES`; no `media.is_read`; `agents._spawn` unguarded) (`g3a9/a9-before.txt`) |
| focused 1: the 37 test files the patch changed plus the media tests and the tests of `agents` and `lifecycle` (46 files, `g3a9/focus-files.txt`) | `pytest -q -p no:cacheprovider $(cat g3a9/focus-files.txt)` | stopped by me at 24%: every `@with_grant` test failed. `tests/grants.py` (drafted 2026-11-21) asked for a 3600 s grant, which the gateway refuses (`seconds`: `authz.ALLOWED_SECONDS` is 15 and 30 s); now 15 s (`g3a9/focus-1.txt`, `g3a9/NOTES.md`) |
| focused 2: the same 46 files | as above | 10 failed, 13 errors, 1364 passed, 4528 subtests, 654.6 s (wall 11:16, peak RSS 1,299,668 KiB). Every one test-side, none a production path: `test_patch_safety.py`'s fixture saved its preview with no grant (13 errors); the tear-downs of `test_agentjobs.py` and `test_agentpipes.py` ended their fake jobs with no grant (5), which left watcher threads that failed `SaveFailureTests`' wait for none (1; it passes alone: `g3a9/diag-savefailure.txt`, 2 passed); `test_cancel_safety.py`'s `in_thread` ran the work on a thread without the test's context (3); `test_effect_guard.py`'s Stop during a model's answer sent with no grant (1). Each given the smallest test grant (decisions entry 24) (`g3a9/focus-2.txt`) |
| focused 3: the five files that failed | `pytest -q -p no:cacheprovider tests/test_agentjobs.py tests/test_agentpipes.py tests/test_cancel_safety.py tests/test_effect_guard.py tests/test_patch_safety.py` | PASS: 148 passed, 819 subtests, 54.9 s (`g3a9/focus-3.txt`) |

## The whole suite, enforced

| When | Command | Result |
|---|---|---|
| whole suite 1, under both recorders (measurement 4, enforce) | `VOICE_OS_GUARD_RECORD=g3a9/measure-4.json /usr/bin/time -v flock … pytest -q -p no:cacheprovider` | 1 failed, 3607 passed, 3 warnings, 9953 subtests, 910.3 s (wall 15:31, peak RSS 1,477,308 KiB). The failure: `test_cloud_disclosure.py::TruthfulReplyTests::test_a_real_cloud_model_is_recorded_as_cloud_whether_it_answers_or_fails` calls `options.choose` with a real `CloudModel` itself (measurement 3 listed it; the grant plan, made from measurement 2, did not), refused at `llm.CloudModel._ask_model`; given `@with_grant("cloud_send")`, the file passes: 41 passed, 36 subtests (`g3a9/focus-4.txt`). Measurement 4 (`gate3/drafts/classify_measure.py`, `g3a9/measure-4-summary.txt`): guarded calls 1805 granted, 147 no grant, 8 not live, 4 of a kind not granted; **production refusals 0**; the 159 refused calls are `tests/test_effect_enforce.py` asking for them (158) and that one test. The audit hook: no site outside a primitive and an internal entry that measurement 3 did not have; three of measurement 3's are gone (they now run under their tests' grants) (`g3a9/whole-suite-a9.txt`) |
| whole suite 2, the brief's command, after that grant | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3608 passed, 0 failed, 0 skipped, 3 warnings, 9953 subtests, 914.9 s** (wall 15:54, peak RSS 1,457,036 KiB, user 276.1 s, system 47.0 s, exit 0) (`g3a9/whole-suite-a9-2.txt`) |

## The coverage report

| When | Command | Result |
|---|---|---|
| the auditor's scanner and classifier on this tree's src (they parse it; they never import it) | `python -I -B sinks/scan_sinks.py <worktree>/src g3a9/coverage/sinks.json`; `python -I -B sinks/classify.py g3a9/coverage/sinks.json g3a9/coverage/classes.json g3a9/coverage/tables.md` | 1054 sites (15.0 s, 240,920 KiB). The auditor's classes: A 377, B 224, C 224, P 101, D 92, E 14, E? 22 (its static rules date from `3651fb2`) (`g3a9/coverage/scan.txt`, `classify.txt`) |
| the report | `python scripts/effect_coverage.py g3a9/coverage/sinks.json g3a9/coverage/classes.json gate3/measure-3.json docs/aios` | PASS (exit 0): 1054 sites: gateway-protected 532, authorised internal operation 291, explicitly exempt read-only operation 124, unreachable or disabled 107, **unresolved effectful bypass 0**; generated at `bbccd457` (`docs/aios/EFFECT_COVERAGE.json`, `.md`). The per-kind call counts are measurement 3's (whole suite at `dc2f609`, observe mode), as the brief asks; measurement 4 (enforce, above) adds no site and no production refusal |

Against the historical inventory (982 sites at `3651fb2`, 18 of them class E, E1-E10): 72 more sites (function-level comparison of the two scans). `desktop` +15, `extension` +11, `screen` +10, `choose` +4, `folderpick` +3 and `dictation` +2: the desktop helpers' program calls (xdotool, xclip and the window queries) are now counted as spawn sites in each method that makes them, where the 3651fb2 scan counted many as one desktop_input site; `authgate` +11 (the gateway's effect log, `state/effects.jsonl`, C2); `approvals` +5 (the trail's lock and its writes); `a11y` +4 (the AT-SPI calls that act: `activate_action`, `grab_focus`, `press_action`, `set_text_contents`); `agentpipes` +2 (`Pipelines._launch`), `assistant` +2 (`_create`, `_explain`), `commands` +2 (`_start`, `_start_fetch`), `consent` +2 (`Gated.ask`, `run_round`), `media` +2 (`read_tool`), `termagents`, `writing` and `makefiles` +1 each; `stt` -4 (`_download_with_python` is gone) and `orchestrator` -2 (`Orchestrator._run`'s memory writes). The 36 sites the auditor's 3651fb2 rules still read as E or E? are each placed by a rule of the
script with its evidence: 18 gateway-protected (the consented model requests of GATE-2's E items, the revision's
replacement, `amo.search` and the AT-SPI primitives), 15 authorised internal (the effect log, `Board._cancel`,
the autopilot's task record), 3 read-only (`choose._lists`, `media.read_tool`). One placement is coarse: of
`media.read_tool`'s two sites, the `run_tool(argv)` hand-off (S0696) is reached only for a call that is not a read
and lands in the guarded primitive, so it is protected rather than a read; the rule places both as the read.

## The commits and their gates

| When | Command | Result |
|---|---|---|
| commit 1 (src, tests, `scripts/test_report.py`) | `scripts/gate.py --targeted --message-file g3a9/msg-1.txt` (default base `19b6881`) | first run: every check PASS (targeted PASS) but `categories`: `tests/test_effect_enforce.py` was in no category of `scripts/test_report.py`; added to "safety" (`g3a9/gate-1.txt`). Second run: every check PASS (ADVISE base: no recorded green run on `19b6881`), exit 0 (`g3a9/gate-1b.txt`); committed `bbccd457` |
| commit 2 (`scripts/effect_coverage.py`, `docs/aios/EFFECT_COVERAGE.*`) | `scripts/gate.py --targeted --message-file g3a9/msg-2.txt` | every check PASS (ADVISE base), exit 0 (`g3a9/gate-2.txt`); committed `15d86d6d` |
| commit 3 (these records) | `scripts/gate.py --targeted --message-file g3a9/msg-3.txt` | logged in `g3a9/gate-3.txt` and `g3a9/NOTES.md` (a log cannot hold its own commit's gate) |
