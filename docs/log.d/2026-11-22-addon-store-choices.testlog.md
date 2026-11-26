# Test log — addon-store-choices — 2026-11-22

Branch `feat/addon-store-choices` from `integrate/finish-2026-11-22` 250b2449, worktree
`.claude/worktrees/req-addon-store-choices`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree
root (pyproject's `pythonpath = src`, so the worktree's own `src/` is imported). Every pytest ran under
`flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock` (the gate takes the lock itself). Times are MST. Raw outputs:
`state/verification/finish-2026-11-21/req-addon-store-choices/` (local, ignored state). Every test runs on fakes and
temporary folders: the store's search is patched, Firefox is a fake window and a fake process; nothing here is a live
browser, network or desktop result.

## 2026-11-22 (first agent, stopped by a usage limit before it committed)

| When | Command | Result |
|---|---|---|
| 10:41 | `pytest -q tests/test_addon_store.py` on a copy of the tree at 250b2449 with the new test file (`red-import.txt`) | FAIL as intended, exit 2: collection error, `ImportError: cannot import name 'AddonTie' from 'voice_os.amo'` |
| 10:43 | same, with only the new names added to that copy (`red-shimmed.txt`) | FAIL as intended: 18 failed, 5 passed, 1 subtest passed. The 5 that passed are the installer's open and search stages (REQ-EXT-2, REQ-EXT-3, SPEC-1.4: implemented, untested until now) |

## 2026-11-23 (continuation)

The first agent's uncommitted work was reviewed against the brief and kept (decisions D1-D6). The test file now reaches
the three names this batch adds (`amo.AddonTie`, `extension.HAND_OVER`, `installcap.CHOICE_SECONDS`) through their
modules, so it collects at the base and each test fails on its own there; no assertion changed.

| When | Command | Result |
|---|---|---|
| 02:20-02:33 | in a worktree at 250b2449 (`.claude/worktrees/req-addon-store-before`, detached, left in place) with only `tests/test_addon_store.py` copied in: `pytest tests/test_addon_store.py -q -p no:cacheprovider` (`red-before-worktree.txt`) | FAIL as intended, exit 1: 17 failed, 5 passed, 2 subtests passed. Failing: both ApprovalLineTests (`'Addon' object has no attribute 'users'`), all four TieTests (the tie says only "… : Example and Example Plus.", no `amo.AddonTie`), all three OfficialTests (the question reaches no answer: "No command does that, …"), TierTests (no choice: `None` has no steps), and two InstallerStageTests (no `extension.HAND_OVER`; "The search for uBlock Origin did not show up." without the hand-over). Passing at the base, as the brief expects for implemented-but-untested items: `test_open_waits_for_the_title_and_fails_with_action_error`, `test_search_uses_the_box_when_seen_and_the_address_when_not` (REQ-EXT-2, REQ-EXT-3, SPEC-1.4); three of the 5 counted are subtest parents whose subtests failed |
| 02:37-02:51 | advisory, A9 compatibility: in a worktree at the integration head 9f53bcfe (`integrate/finish-2026-11-22`, with GATE-3 A9's enforcing guard; `.claude/worktrees/req-addon-store-a9check`, detached, left in place) with this batch's `src/` and `tests/` diff applied: `pytest tests/test_addon_store.py tests/test_m3.py tests/test_addon_prompt.py tests/test_addon_lookup_gateway.py tests/test_consent_fixes.py -q -p no:cacheprovider` (`a9check-integration-head.txt`) | PASS, exit 0: 143 passed, 370 subtests passed, 3 warnings (PyGI deprecation and version warnings from the system's `gi` package, not from Voice OS) |
| 02:34-03:22 | `scripts/gate.py --targeted --message-file msg1.txt` on the staged change (`gate1.txt`; base 19b6881, the fork point from main, so its targeted pytest is the 131 test files the whole integration reaches, 15 min 41 s) | FAIL, exit 1, two violations. mypy: `amo.py:254: Returning Any from function declared to return "int"` (`_count`), fixed (`return int(value)`). targeted: 25 failed, 2802 passed, 8560 subtests passed; the gate's tail names 11 of them, none in `tests/test_addon_store.py`: `tests/test_m3.py::MisheardFollowTests` (2, YouTube and Maps opening, which do not reach the add-on code), `tests/test_ws_persistence.py` ForgetTests and DamagedStoreTests (2), `tests/test_ws_recovery.py::CrashPointTests` (7 subtests); the run was made while the machine had 8.5 GiB of swap in use and 1.7 GiB available. The same `tests/test_m3.py` passed at 02:37-02:51 with this change (the A9 row above). The next gate run decides; the failing files are run alone on the branch and at the base (`diag2*.txt`) |

## MANUAL-PENDING (needs Ahmad: the real window, voice and a throwaway Firefox; not run, not passed)

1. Start Voice OS as usual. In its window type (or say) "download the ublock origin extension". Expect, before
   anything opens: "uBlock Origin: rated … out of 5, … users. Its listing says: "…" Say approve submit to install
   uBlock Origin by Raymond Hill." Say "reject". Expect "Rejected." and no Firefox window.
2. Type "which add-on is the official one for ublock origin". Expect an answer that starts "The official one is uBlock
   Origin by Raymond Hill", names the other listings found with why they are not it, and ends "I opened nothing."; no
   window opens. (This question is not a grammar phrase, so by voice it depends on the speech model hearing it.)
3. A tie needs two listings named exactly alike in the live store, which cannot be arranged by hand; if one is met,
   check that the reply lists them as "the first is … by …; the second is … by …", that "the second one" is answered
   "Say approve submit to install … by <its publisher>.", and that nothing opens before "approve submit".
4. Hand-over: when a real approved install stops at a stage (the store slow to show its search results is the usual
   case), expect the reply to end "… did not show up. You can press Add to Firefox yourself in the
   throwaway window." and that throwaway window stays open; close it by hand afterwards.
