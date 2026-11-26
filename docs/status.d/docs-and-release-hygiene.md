# docs-and-release-hygiene (batch 6 of 2026-11-22)

Branch `feat/docs-and-release-hygiene` (worktree `.claude/worktrees/req-docs-and-release-hygiene`), base `250b2449`.
Not pushed, not merged. Documents, two test files and the `pyproject.toml` version line; no product code.

- [x] DOD-6, DEL-4, AIOS-L3, DEV-013: `tests/test_traceability_refs.py` (skips on this branch until the tables of
      docs/requirements-final are in the tree; over them at `9f53bcfe`, 0 of 1,363 citations missing).
- [x] NFR-010 + packaging: `pyproject.toml` 1.0.0 = `voice_os.__version__`; `CHANGELOG.md` with "Upgrading"
      (`VersionTests`, `ChangelogTests`). The venv's metadata says 0.1.0 until a reinstall (Ahmad's word).
- [x] DL-4, I-5 (docs part): README "Prerequisites" and "Supported desktop"; USER_GUIDE "1. Start" (`ReadmeTests`).
      The check line for the session type is batch 3's (feat/startup-check-and-speech-health).
- [x] AIOS-L4: `docs/runbooks/`, five pages and an index (`RunbookTests`); each "Confirm" is MANUAL-PENDING.
- [x] E-3 (the frame limit recorded and pinned), DEL-10: KNOWN_LIMITS rewritten at 250b2449 (`BridgeFrameTests`,
      `KnownLimitsTests`).
- [x] DEL-P8: `docs/PHASE8_RISK_REGISTER.md`, 15 risks (`RiskRegisterTests`).
- [x] REQ-DONE-2 (procedure part): HW-2.12 in the hardware checklist, pending (`ChecklistTests`); the live run is
      Ahmad's.

For the integrator: `RunbookTests::test_every_check_failure_has_a_runbook` pins `_check`'s five exit-1 branches; a
batch that adds one (batch 3) needs a runbook page and a CHECK_FAILURES entry at the merge. KNOWN_LIMITS and
CHANGELOG describe `250b2449`; the batches merged after it are named there for the integrator to fold in.

Resource use: file-reading tests only (under 0.5 s per file); the time went to waiting for the shared test lock.
