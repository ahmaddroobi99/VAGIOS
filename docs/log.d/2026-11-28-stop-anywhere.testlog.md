# Test log, batch stop-anywhere (feat/stop-anywhere), 2026-11-28

Raw outputs are in `state/verification/mission-2026-11-25/stop-anywhere/` of the main checkout (not in git).

## S1. Stop on a full disk

- Red, at the base code with the new test:
  `flock ... pytest -q -x tests/test_agentjobs.py -k test_stop_on_a_full_disk_ends_every_running_job`
  → 1 failed, 67 deselected (fulldisk-fail.txt): `OSError: [Errno 28] No space left on device` raised from
  `Board._cancel`'s `self.save(live)` up through Stop. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_agentjobs.py tests/test_agentpipes.py`
  → 107 passed, 709 subtests passed in 46.50 s (fulldisk-pass.txt). PASS.

## S2. `voice-os stop` (detailed-b SEC-007)

- Red, at 2af2ad0a with the new test file only: `flock ... pytest -q tests/test_stop_anywhere.py` → 4 failed
  (sec007-fail.txt): `voice_os.panel` has no attribute `STOP_REQUEST`. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_stop_anywhere.py tests/test_cli_flags.py tests/test_orb.py
  tests/test_controls.py tests/test_voice_os.py` → 107 passed, 90 subtests passed in 6.78 s (sec007-pass.txt; one
  PyGIDeprecationWarning from test_orb that is there at the base). PASS.
- Gate (gate2.txt): targeted run 1 failed, 758 passed:
  `tests/test_acceptance_procedures.py::ControlNameTests::test_the_checklist_names_controls_as_the_screen_does`, the
  new HW-4.11 said "Quit Voice OS" (the menu entry's old name). Reworded to "Quit with Settings → **Quit Layla**";
  gate run again (gate2b.txt).
- Live: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.11, a stop from a terminal or a shortcut while a plan runs.
  MANUAL-PENDING.

## S3. The orb's Stop and Reject controls (detailed-b UI-004)

- Red, at 52f2e9b3 with the new and changed tests: `flock ... pytest -q tests/test_orb.py tests/test_stop_anywhere.py`
  → 9 failed, 41 passed (ui004-fail.txt): `OrbWindow.__init__() got an unexpected keyword argument 'on_stop'`,
  `'OrbView' object has no attribute 'control'`, `Panel` has no `reject_now`. FAIL as expected.
- Green, with the change: `flock ... pytest -q tests/test_orb.py tests/test_stop_anywhere.py tests/test_approvals.py
  tests/test_mic_lost.py tests/test_layla.py` → 112 passed, 141 subtests passed in 7.38 s (ui004-pass.txt). PASS.
- Live: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.12, a real mouse click on Stop and on Reject. MANUAL-PENDING.
