# AIOS development roadmap — remote branch checkpoint (2026-10-31)

**Source of truth for local development:** `/home/ahmad/Desktop/OS/AIOS_NEXT_STEPS_REQUIREMENTS.md`. This GitHub branch may lag the local working tree; reconcile first. Stages below are NOT marked complete without full acceptance evidence.

| Phase | Remote inspection | Gate |
|---|---|---|
| A — baseline / automated tests | Read remote README, docs/STATUS.md, docs/TESTLOG.md, code tree and tests; no local suite available | BLOCKED: run actual local suite and device checks |
| B — desktop & browser | One safety slice implemented: AT-SPI password and ambiguity guards; 10 isolated headless mock tests PASS | PARTIAL: integrate with latest laptop source; real XFCE/Firefox/VS Code acceptance pending |
| C — model reasoning | No model runtime verified | NOT VERIFIED |
| D — orchestration | Existing capability runtime in remote tree; no validated open-ended agent workflow | NOT VERIFIED |
| E — screen understanding | Existing OCR module present; no fresh dynamic browser test | NOT VERIFIED |
| F — memory and resume | Existing session/task modules present, no interruption acceptance | NOT VERIFIED |
| G — developer workflows | Remote allowlisted repo reads present; no write/test-run agent gate verified | NOT VERIFIED |
| H — intelligent dictation | Remote dictation modules present; no fresh actual editor acceptance | NOT VERIFIED |
| I — packaging/performance | No full lint/type/performance results this session | NOT VERIFIED |

## Next safe actions on laptop

1. Reconcile `git status`, branch and unstaged source in `/home/ahmad/Desktop/OS` with this remote branch BEFORE applying the patch.
2. Run the local test suite and full checks; do not claim the remote tests represent local acceptance.
3. Evaluate focus/target guards with a real non-secret editor and the microphone acceptance guide if available. A passing UI test requires a recorded real-device outcome.
4. Continue after Stage B gate; preserve policy approvals, fail-closed behavior and offline control.

**No microphone or live GUI tests passed in this remote-only session.**
