# Test log — review-fixes-security — 2026-11-26

Branch `fix/phase9-security` from `integrate/finish-2026-11-22` = 6a0f4532, worktree
`.claude/worktrees/m-review-fixes-security`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, pytest run from the
worktree root with `-q -p no:cacheprovider` under the shared lock (`flock -w 3600 state/pytest.lock`). Times are MST.
Raw outputs: `state/verification/mission-2026-11-25/review-fixes-security/` (local, ignored state). Fakes only: the
store's search is patched, the installer is a fake; nothing left the machine and nothing was installed.

| When | Command | Result |
|---|---|---|
| 11-25 23:17 | spike, the base's `amo.verdict` with the reviewer's Bitwarden and uBlock listings (`sec1-base-spike.txt`) | SEC-1 confirmed at the base: "The official one is Bitwarden by bw-team: … Not it: Bitwarden Password Manager by Bitwarden Inc. (its name only starts the same)."; the uBlock case likewise |
| 11-26 08:10 | `pytest tests/test_addon_store.py -k OfficialTests` (SEC-1 tests, before the change) | FAIL as intended: 18 failed (4 tests, 14 subtests), 3 passed, 5 subtests passed in 0.81 s. The four: `test_a_name_match_alone_is_never_called_official_…` (through its subtests), `test_the_store_s_own_mark_is_said_in_the_store_s_terms`, `test_the_other_listings_are_said_most_used_first_and_the_rest_counted`, `test_a_listing_matched_by_its_store_address_is_not_said_to_be_named_so`, and the changed pin `test_which_is_the_official_one_names_the_exact_listing_…` (`sec1-fail-all.txt`) |
| 11-26 08:10 | `pytest tests/test_addon_store.py tests/test_m3.py tests/test_addon_prompt.py tests/test_addon_lookup_gateway.py tests/test_dormant_paths.py`, after the change to `src/voice_os/amo.py` | PASS: 101 passed, 86 subtests passed in 6.09 s (`sec1-pass.txt`) |
| 11-26 08:11 | `mypy --strict src/voice_os/amo.py src/voice_os/installcap.py` | PASS: no issues found in 2 source files (`sec1-mypy.txt`) |
| 11-26 08:11–08:12 | `scripts/gate.py --targeted --base 6a0f4532 --message-file msg1.txt` on the staged SEC-1 change (`gate1.txt`) | PASS, exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs and targeted all PASS; advisories only (the base has no recorded whole-suite run; these record files are named for the batch, the branch for the phase). Committed as a8373039 |
| 11-26 08:13 | `pytest tests/test_addon_store.py -k TieTests` (SEC-2 tests, before the change) | FAIL as intended: 30 failed (3 tests and their subtests), 5 passed, 3 subtests passed in 1.00 s. Through the actor: `'Say approve submit to install uBlock Origin by Neither.' != 'I installed nothing.'` and the same for "Never Mind", "No Thanks", "None Of Them", "Forget It"; the planner alone planned the install of the listing named "Not Now" for the words "not now" (`sec2-fail.txt`) |
| 11-26 08:13 | the five add-on test files as above, after the change to `src/voice_os/installcap.py` | 1 subtest FAILED, 104 passed: a decline typed with a comma ("No, thanks!") was not read as one (`sec2-pass.txt`); the planner now reads the words without punctuation |
| 11-26 08:14 | the same five files again; `mypy --strict src/voice_os/amo.py src/voice_os/installcap.py` | PASS: 104 passed, 114 subtests passed in 4.58 s (`sec2-pass2.txt`); mypy: no issues found in 2 source files (`sec2-mypy.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged SEC-2 change (`gate2.txt`) | PASS, exit 0 (advisories only, as for SEC-1). Committed as badf3e7e |
| 11-26 | `pytest tests/test_addon_store.py -k outlive_stop` (R12 test, before the change) | FAIL as intended: 1 failed: after "stop", "the second one" was answered `'Say approve submit to install uBlock Origin by Copy Cat.'` (`r12-fail.txt`) |
| 11-26 | `pytest tests/test_addon_store.py tests/test_addon_prompt.py tests/test_addon_lookup_gateway.py tests/test_m3.py tests/test_effect_guard.py tests/test_effect_enforce.py tests/test_size_budget.py`; `mypy --strict src/voice_os/authgate.py src/voice_os/installcap.py`, after the R12 change | PASS: 137 passed, 307 subtests passed in 8.59 s; mypy: no issues found in 2 source files (`r12-pass.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged R12 change (`gate3.txt`) | PASS, exit 0 (advisories only). Committed as bc4e634e |
| 11-26 | `pytest tests/test_addon_store.py -k ListingTextTests` (SEC-5 tests, before the change) | FAIL as intended: 2 failed: `amo.NAME_MOST` missing; the tie's offer said the publisher with its newline, U+202E, U+200B and 200 "x" (`sec5-fail.txt`) |
| 11-26 | `pytest tests/test_addon_store.py tests/test_addon_prompt.py tests/test_addon_lookup_gateway.py tests/test_m3.py tests/test_dormant_paths.py`; `mypy --strict src/voice_os/amo.py`, after the SEC-5 change | PASS: 107 passed, 116 subtests passed in 4.36 s; mypy: no issues found (`sec5-pass.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged SEC-5 change (`gate4.txt`) | PASS, exit 0 (advisories only). Committed as 21c69b50 |
| 11-26 | `pytest tests/test_effect_guard.py tests/test_cli_check.py -k "GuardSettingTests or CheckTests"` (SEC-3 tests, before the change) | FAIL as intended: 10 failed (the 5 unreadable guard values had no settings problem; the pin "this is no setting" + "effect_guard enforce" read "off"; `check` printed no guard line, for each of the 3 modes and in the full listing), 11 passed (`sec3-fail.txt`) |
| 11-26 | `pytest tests/test_effect_guard.py tests/test_cli_check.py tests/test_consent_fixes.py tests/test_effect_enforce.py tests/test_recheck_consent_findings.py tests/test_recheck2_consent_findings.py tests/test_recheck3_consent_findings.py tests/test_review_consent_findings.py tests/test_cloud_consent.py tests/test_routes.py`; `mypy --strict src/voice_os/report.py src/voice_os/__main__.py`, after the SEC-3 change | PASS: 125 passed, 528 subtests passed in 52.85 s; mypy: no issues found in 2 source files (`sec3-pass.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged SEC-3 change (`gate5.txt`) | PASS, exit 0 (advisories only). Committed as a1e45b50 |
| 11-26 | SEC-4 (a comment in `src/voice_os/authgate.py`, no test): `scripts/gate.py --targeted` on the staged change, which runs the tests that reach authgate (`gate6.txt`) | PASS, exit 0 (targeted PASS; advisories only). Committed as 5f58269c |
| 11-26 | `pytest tests/test_agentpipes.py -k "effect_log_waits or lands_as_a_later_step"` (R7 tests, before the change) | FAIL as intended: 2 failed: `stop_all` took 1.01 s (it waited on Pipelines._lock while step 2's `attempted` write was held; < 0.1 s expected); a Stop marked while step 2's job started left that job running to the end (steps `['done', 'done']`, expected `['done', 'cancelled']`) (`r7-fail.txt`) |
| 11-26 | `pytest tests/test_agentpipes.py tests/test_effect_guard.py tests/test_effect_enforce.py tests/test_agentjobs.py`; `mypy --strict src/voice_os/agentpipes.py`, after the R7 change | 1 FAILED, 137 passed: the pin of `Board._cancel`'s callers (`test_effect_guard.py::InternalEntryTests`) did not name the new caller `agentpipes.Pipelines._start` (`r7-pass.txt`); the pin was updated on purpose (D7) |
| 11-26 | the same four files and mypy again, after the pin change | PASS: 137 passed, 905 subtests passed in 41.29s; mypy: no issues found in 1 source file (`r7-pass2.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged R7 change (`gate7.txt`) | PASS, exit 0 (advisories only). Committed as 8dab7314 |
| 11-26 | `pytest tests/test_effect_guard.py -k LiveTests` (guard readiness (a), before the change) | FAIL as intended: 3 failed, 1 passed: past its expiry the grant still read granted (no Unauthorised); after the token answered "timed_out" no refusal; after it answered a Stop, Stopped not raised (`guard-a-fail.txt`) |
| 11-26 | `pytest tests/test_effect_guard.py tests/test_effect_enforce.py tests/test_authgate.py tests/test_agentpipes.py tests/test_actor_gateway.py`; `mypy --strict src/voice_os/authgate.py`, after the change | PASS: 225 passed, 319 subtests passed in 41.65 s; mypy: no issues found in 1 source file (`guard-a-pass.txt`) |
| 11-26 | `scripts/gate.py --targeted` on the staged guard (a) change (`gate8.txt`) | PASS, exit 0 (advisories only). Committed as e2a1785d |
| 11-26 | Guard readiness (c), FINAL_SECURITY_REVIEW S7, re-checked at the base by reading: `agents._spawn` in `authgate.PRIMITIVES` (`authgate.py:747`, its `require` at `agents.py:70`), `lifecycle.raise_window` in `authgate.INTERNAL` (`authgate.py:788`), both pinned by `tests/test_effect_guard.py` | ALREADY MET: no change |
| 11-26 | `pytest tests/test_effect_enforce.py -k InstallerEffectsTests` (guard readiness (b), before the change) | FAIL as intended: 1 failed: the real `install_addon` under its own tier-3 grant was refused at its first key: `Unauthorised: desktop.Desktop.key: keys without a live grant` (`guard-b-fail.txt`) |
| 11-26 | the same, after `INSTALL_EXTENSION.effects` gained clipboard, keys, type | PASS: 1 passed (`guard-b-one.txt`) |
| 11-26 | `pytest tests/test_effect_enforce.py tests/test_effect_guard.py tests/test_addon_store.py tests/test_addon_prompt.py tests/test_m3.py tests/test_dormant_paths.py tests/test_c1_contracts.py tests/test_c1_owners.py tests/test_c0_ratchets.py`; `mypy --strict src/voice_os/installcap.py`; `scripts/capability_catalog.py --check` | PASS: 199 passed, 1795 subtests passed in 17.11 s; mypy: no issues found in 1 source file (`guard-b-pass.txt`); catalog: "docs/CAPABILITIES.md is up to date" (install_extension is not in it) |

## MANUAL-PENDING

1. The store's own mark, read from the live store (SEC-1; no network call was made in this batch). Steps, for a
   person with a network connection:
   1. Run `curl -s 'https://addons.mozilla.org/api/v5/addons/search/?q=ublock+origin&type=extension&page_size=3&lang=en-US'`
      and look at the first result's `promoted` value.
   2. Expected: an object with `"category": "recommended"` and `"apps"` naming `firefox`, or a list holding such an
      object. Either is read (`amo._marked`). Any other shape reads as no mark: the answer then ends "The store alone
      does not tell which one is official.", which is true but says less than the store does; report the shape seen.
   3. In Voice OS, ask "which add-on is the official one for ublock origin". Expected: "The only listing named exactly
      uBlock Origin is uBlock Origin by Raymond Hill, with … users, which the store recommends. …", the other listings
      with their publishers and users, and "I opened nothing."; no browser window opens.
