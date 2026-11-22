# requirements-final (docs/requirements-final, 2026-11-22)

- **What:** `docs/aios/FINAL_REQUIREMENTS_TRACEABILITY.md`: the eight requirement documents, their authority, totals (918 rows: 467 VERIFIED, 33 untested, 277 PARTIAL, 23 MISSING, 74 MANUAL_PENDING, 22 SUPERSEDED, 22 OUT_OF_SCOPE; Voice OS's own six documents 775 rows, 450 VERIFIED), the per-document tables in `docs/aios/requirements/`, the manual checks, what stays open. Supersedes `docs/TRACEABILITY.md` (left as written).
- **Checked:** all 1,097 test ids cited by VERIFIED rows exist at 250b2449 (AST lookup); 33 rows re-read by hand; 1 corrected (spec-milestones R6 → VERIFIED by tests/test_ws_voice.py).
- **Planned:** six test-first batches for today (deadline 14:45 MST) in `state/verification/finish-2026-11-21/requirements/BATCHES.md`; 192 feasible gaps deferred with reasons there.
- **Open for the coordinator:** fill `@@FINAL:requirements-closed@@` (§5) with what the merged batches closed. No code changed; no pytest run.
