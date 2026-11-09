# Status

**Updated:** 2026-11-09 18:38 MST.

Current milestone: Phase 8 context and project-memory slice.

Done:
- runtime re-observes stale desktop context before bound-step execution; `Observation` compatibility remains intact;
- context storage uses schema 2 with `(scope, item)` keys, migrates schema 1, and isolates project/session reads and deletes;
- voice corrections resolve an unambiguous visible folder; “that is wrong” forgets the newest item and asks what to remember; “forget this project” removes only the selected scope and refuses when no project is selected;
- remembered rows persist capability, action id, audit task id, verification outcome and update time; recall says the weekday after 24 hours.

Verification:
- `.venv/bin/python -m pytest tests/test_contextstore.py tests/test_remember.py -q --tb=short`: **48 passed, 36 subtests passed**;
- `.venv/bin/python -m pytest tests/test_m2.py tests/test_autonomy.py -q --tb=short`: **72 passed, 118 subtests passed**;
- Ruff on the changed modules and tests: **All checks passed**; VS Code diagnostics: no errors.
- `mypy` was not run: `.venv/bin/mypy` is unavailable.

Next: continue the next Phase 8 roadmap slice; do not claim live acceptance. Bridge/browser and microphone checks remain MANUAL-PENDING.

Hard limits: no installs, no new services, no sudo, no external API calls, and no live desktop/microphone driving without approval.
