# Test log: overnight SAFETY workstream (branch aios/safety, 2026-11-17)

All pytest runs under `flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock` with
`/home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider`, from the worktree
`.claude/worktrees/aios-safety` (base `0733483`, whose `src/` is `main`'s `4cb28e9`). `scripts/gate.py` takes the lock
itself. Every model, desktop, window and browser in these tests is a fake; the projects are scratch folders.

## 2026-11-17 — I-4, before the fix (no production code changed)

- `pytest tests/test_project_binding.py --runxfail` (the marked tests as ordinary ones): 4 failed, 3 passed in 3.74 s.
  Each failure is a `Gap` showing the send, for example "said 'Proposed change to 2 files: calc/ops.py: 1 line added,
  1 removed; …'; the model got 1 request(s): 'Failing tests: tests/test_calc.py::test_add, …'" (notes in view); "asked
  'Say approve to send project files to OpenRouter deepseek/deepseek-v4.1-flash, a cloud model, to propose a fix for
  the failing tests, across the files they point to.' for notes; then approve sends calc's files"; and, after a notes
  run replaced the calc run between the question and "approve", "the model got 1 request(s): 'Failing tests:
  tests/test_plan.py::test_steps. …'". The gap reproduced (expected FAIL before the fix).

## 2026-11-17 — I-4, the fix

- `pytest tests/test_project_binding.py tests/test_fixes.py tests/test_autofix.py tests/test_cloud_route.py
  tests/test_patch_safety.py tests/test_task_approvals.py`: 100 passed, 27 subtests passed in 14.07 s. PASS.
- Mutations of the fix, each run on `tests/test_project_binding.py` and reverted: (M1) the binder's check removed:
  1 failed (the cloud-route test: asked before refusing); (M2) the handler's check removed and the run's project used
  again: 2 failed (the handler test, and the run replaced after the question). Both caught. PASS.
- Whole suite, `pytest tests/` (fix applied, before the I-5 files existed): 2787 passed, 1 warning, 7027 subtests
  passed in 384.32 s. PASS.
- Live checks of the write-up §5: MANUAL-PENDING (need Ahmad).

## 2026-11-17 — I-5, before the fix (no production code changed)

- Probe (a scratch script with the fakes of `tests/test_dictation.py`: a Firefox field, a stored task that stopped
  part way, then "start dictation"): "cancel the task" → "Cancelled the task what windows are open then minimize this
  window. Nothing more of it will run."; "forget my tasks" → "Say approve submit to delete 1 stored task …"; "long task
  what windows are open then minimize this window" → "Long task, with a budget of 4 steps and 30 minutes. Wrote that.
  Dictation is on, so I did not run: minimize this window.", with the field holding "What windows are open" and the
  new task stored as completed (its first step typed and counted as done: I-9). Expected FAIL before the fix.
- `pytest tests/test_dictation_commands.py --runxfail`: 10 failed, 2 passed in 0.31 s; each failure a `Gap` with what
  was said instead of typing ("'Cancelled the task what windows are open …' != 'Wrote that.'", "'There is no paused
  plan.' != 'Wrote that.'", "Writer: said 'Cancelled the task …'"). The gap reproduced.
- `pytest tests/test_dictation_commands.py`: 2 passed, 10 xfailed in 0.31 s. PASS.

## 2026-11-17 — I-5, the fix

- `pytest tests/test_dictation_commands.py` after the markers came off: 2 failed on the test's own helper (it
  expected each phrase capitalised, and the field joins a later phrase uncapitalised: "'Cancel my task' not found in
  'Drop the task cancel my task'"); the helper now compares without case. Then:
  `pytest tests/test_dictation_commands.py tests/test_task_approvals.py tests/test_supervise.py tests/test_longtask.py
  tests/test_dictation.py tests/test_handsfree.py tests/test_size_budget.py tests/test_c0_ratchets.py
  tests/test_autonomy.py tests/test_orchestrator.py`: 277 passed, 350 subtests passed in 23.92 s. PASS.
- `wc -l src/voice_os/ptt.py`: 1882 (was 1943; "cancel the task" moved to `longtask.LongTasks.cancel_task`); the
  budget in `tests/test_size_budget.py` lowered to 1882. PASS.
- Whole suite, `pytest tests/` (I-5 fix applied; the I-9 files held outside the worktree): 2799 passed, 1 warning,
  7027 subtests passed in 372.91 s. PASS.
- Live checks of the write-up §5: MANUAL-PENDING (need Ahmad).

## 2026-11-17 — I-9, before the fix (no production code changed)

- Probe (a scratch script with the fakes of `tests/test_fixes.py`: calc's two failing tests, a Firefox text box):
  "fix the failing tests" → the job's question; "start dictation" while it waits → "Dictation on in Firefox. …";
  "approve" → "I could not run the tests of calc: Wrote that.", the box holding "Run the tests of calc", and the audit
  records `start_dictation`, `insert_text`: the job's first step was typed and its typing record taken as the step's
  result. Expected FAIL before the fix.
- `pytest tests/test_planned_steps.py tests/test_equivalent_tiers.py --runxfail` (one run for I-9's and I-3's tests,
  under one hold of the lock): 11 failed, 3 passed in 6.63 s. I-9's three marked tests failed with a `Gap` showing
  the step taken by dictation: "'Run the tests of calc' != ''", "'What windows are open' != ''", "'Wrote that.'
  unexpectedly found in 'Wrote that. Dictation is on, so I did not run: what windows are open.'". The gap reproduced.
  The fourth failure was I-9's own pin, wrong as written: "what windows are open then what windows are open" is not
  split into two steps (it was answered as a question); the pin now runs the same two steps through the orchestrator
  with dictation off and expects "Done, 2 steps.".
- Hands-free probe, read only, over `parse.command_phrases()`: 759 fixed phrases, 406 act without her name
  (`handsfree.direct`), both on this branch's I-5 commit and in a scratch copy with the I-9 and I-3 changes applied.

## 2026-11-17 — I-9, the fix

- `pytest tests/test_planned_steps.py tests/test_orchestrator.py tests/test_autofix.py tests/test_longtask.py
  tests/test_task_approvals.py tests/test_supervise.py tests/test_autonomy.py tests/test_phase7_flow.py
  tests/test_engine.py tests/test_dictation_commands.py tests/test_project_binding.py`: 245 passed, 161 subtests passed
  in 23.09 s. PASS.
- `wc -l src/voice_os/ptt.py`: 1882, within its budget (the `_run_one` body shrank by the lines its docstring grew).
- Whole suite, `pytest tests/` (I-9 fix applied; the I-3 files held outside the worktree): 2803 passed, 1 warning,
  7027 subtests passed in 370.39 s. PASS.
- Live checks of the write-up §5: MANUAL-PENDING (need Ahmad).

## 2026-11-17 — I-3, before the fix (no production code changed)

- Probe of `runtime.plan` and `registry.tier_for` (read only): "click close", "click quit", "click exit", "click
  save", "click close window", "click exit fullscreen", "click don't save" 1; "close this tab", "close the tab" 1;
  "close this window", "press alt f4", "press control q", "press control s", "save the file", "press control w",
  "undo", "press control z" 2; "click cancel", "click ok", "click minimize", "click closed", "click saved", "reopen the
  tab", "press escape" 1; "click log out", "click close account" 3. From the pointer: "click here" 1, "double click"
  2, "click anyway" 3.
- `pytest tests/test_planned_steps.py tests/test_equivalent_tiers.py --runxfail` (the run recorded for I-9 above): I-3's
  seven marked tests failed with a `Gap` showing the lower tier: "{'click close': 1, 'click close window': 1, 'click
  quit': …} != {'click close': 2, …}", "(1, 1) != (2, 2)" (close this tab), "'I clicked close in Mousepad, but nothing
  …' != 'Say approve to click the close control.'", "'I clicked number 2, save, in Mousepad, …' != 'Say approve to
  click number 2, save.'", "'I clicked quit in Firefox, …' != 'The pointer is on quit. …'", "'Closed the tab.' != 'Say
  approve to close this tab.'" and "'ctrl+z' unexpectedly found in [...]" (the field's undo). Its three pins passed.
  The gap reproduced. (The close-tab question was then corrected to the runtime's existing form, "Say approve to Close
  this tab.": the goal line read inside the question.)
- A scratch copy of this branch (outside the worktree, the I-9 and I-3 changes applied) ran the whole suite under the
  lock to find the tests I-3 changes before its own run: 33 failed, 2784 passed. 14 were `tests/test_addon_js.py`,
  which reads `browser-extension/`, not copied (the copy's own gap); the other 19 pinned the old tiers (a "save" or
  "close" label at tier 1, "close this tab" acting at once) or the field's undo after its own "clear this field", which
  the first version of the fix refused (corrected: Voice OS's own clear or select-all is still undone).

## 2026-11-17 — I-3, the fix

- In the scratch copy (outside the worktree), after the tests that pinned the old tiers were adapted: the I-3-affected
  files (`test_equivalent_tiers test_clicks test_hints test_click_tiers test_controls test_bridge_protocol test_fuzzy
  test_perception test_voice_conditions test_dictation test_engine test_schedules test_handsfree test_c0_ratchets
  test_click_context test_keyactions test_capability_contract test_planned_steps test_perception_paths
  test_bound_targets test_browse test_target_faults test_voice_regression`): 7 failed, 704 passed; the 7 were two more
  pins of the old tier (a hint record's tier, the polite "click number two" phrases, and `voice_eval`'s "click save"
  tier), corrected the same way.
- In the worktree, the same files: 703 passed, 2970 subtests passed in 84.34 s. PASS.
- `scripts/capability_catalog.py --check`: "docs/CAPABILITIES.md is up to date" (regenerated: "click save (2)", "close
  the tab (2)", "close this tab (2)"). PASS.
- Hands-free probe (above): 406 of 759 phrases act without her name, unchanged. PASS.
- Whole suite, `pytest tests/` (I-3 fix applied; the run started 23:19:53 on the tree last changed at 23:18:16 and
  ended 23:26:17): 2814 passed, 1 warning, 7027 subtests passed in 380.06 s. PASS.
- Live checks of the write-up §5: MANUAL-PENDING (need Ahmad).
