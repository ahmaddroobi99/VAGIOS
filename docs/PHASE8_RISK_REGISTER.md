# Phase 8 risk register

**Date:** 2026-11-22. **Code described:** `integrate/finish-2026-11-22` at `250b2449`. **Sources:** the open rows
(PARTIAL, MISSING, MANUAL_PENDING) of the Phase 7 and Phase 8 requirements table
([aios/requirements/p7-p8.md](aios/requirements/p7-p8.md), on branch `docs/requirements-final` until it is merged) and
[KNOWN_LIMITS.md](KNOWN_LIMITS.md). This is the RISK_REGISTER deliverable the Phase 8 brief lists (p7-p8 DEL-P8). The
plan, test strategy and acceptance criteria it lists with it are covered per requirement by
[PHASE8_ROADMAP.md](PHASE8_ROADMAP.md) and [PHASE8_REQUIREMENTS.md](PHASE8_REQUIREMENTS.md); whether those stand in for
the three other files is your decision (the row says so), not recorded here.

Likelihood and impact are judged from each row's evidence (low, medium, high); nothing was measured or run for this
page. **Owner** is who acts next: **Ahmad** (a decision, a live check or a system change only you can make), **agent**
(code and tests on fakes, in a batch you approve), or **integrator** (landing a branch).

| id | risk | from | likelihood | impact | mitigation | owner |
|---|---|---|---|---|---|---|
| P8-R1 | Observation, plans, supervision and recovery behave differently on the real desktop than on the fakes they are tested with | TCAT-LIVE, GATE-B, REQ-P7-007.EV2, OBJ-1 | high | high | Nothing is claimed live; the sittings of HARDWARE_ACCEPTANCE_CHECKLIST.md and FINAL_ACCEPTANCE_MATRIX.md rows A–F, recorded by scripts/acceptance_guide.py | Ahmad |
| P8-R2 | An acting step is reported as done without a check of its effect (24 capabilities pinned as known) | REQ-P8-006.4 + §8.4, REQ-P8-006.11 | medium | high | The pinned list cannot grow (tests/test_c0_ratchets.py); apply the §8.4 outcome table so a tier 2 or 3 step below the effect level says it could not confirm | agent |
| P8-R3 | A Stop after a step began is logged without the step and counted as cancelled, so a partial effect is not reported | REQ-P8-006.10 | medium | medium | The gateway records a stopped effect as may-have-acted; log the step as UNVERIFIED with its capability and arguments once tests/test_cancel_safety.py is free of the A9 work | agent |
| P8-R4 | A page reached only by its title counts as success, so a step can act on a look-alike page | REQ-P8-006.8, REQ-P8-001.6 | medium | medium | A paired Bridge gives the tab id and address; choose between keeping title-only success and calling it unverified | Ahmad |
| P8-R5 | A local program on the Bridge port could pose as Voice OS and receive page snapshots (no server proof) | NFR-002.3 | low | medium | Loopback only, a token, Origin and Host checks, the add-on only reads and is off until paired; an HMAC challenge changes the add-on and needs a live reload | Ahmad |
| P8-R6 | A remembered item expires by age while a running task still needs it, or untrusted page text reaches a model outside the one quoting helper | REQ-P8-005.8, REQ-P8-005.9, NFR-002.2 | low | medium | Memory written only from verified results; page text quoted as data and tiers computed in code; retention from last use and one quoting helper once contextstore and assistant are free of the A9 work | agent |
| P8-R7 | After a restart or a browser crash a plan cannot pick up where it was (the produced page is not reopened; no crash class) | REQ-P8-004.4, REQ-P8-004.5, REQ-P8-004.2 | low | medium | Interrupted tasks wait for you and nothing re-runs on its own; a verified step is never repeated; reopen the produced address as an idempotent tier 1 step | agent |
| P8-R8 | A long plan spends more model calls, time or money than intended | REQ-P8-002.8, REQ-P8-004.7 | low | medium | Step time limits, Stop, a replan bound of two, usage logged and said in "model status"; spend caps per provider are your amounts | Ahmad |
| P8-R9 | A truncated, overlapping or misheard command is taken as a different command | REQ-P7-006.3, REQ-P7-006.4, REQ-P7-006.ACC, REQ-P7-006.COND | medium | medium | Tier 2 needs approve and tier 3 approve submit, the name rule for anything beyond simple commands, did-you-mean asks; a measured voice set needs your recordings | Ahmad |
| P8-R10 | Supervision while a step runs is partial: a spoken stop or pause is not heard mid-step | REQ-P8-003.1, REQ-P8-003.11 | medium | medium | The Stop button and Escape in the details window cancel at once (tested on fakes); a stop-only recognizer while working is a live-audio change | agent |
| P8-R11 | Per-step overhead, idle CPU or memory exceed what this 7.4 GiB laptop can spare, and earlyoom ends the session | NFR-003.1, NFR-003.2, NFR-003.3 | medium | high | Launch headroom checks before Firefox and VS Code, the memory log, the 2 h idle observation; a measured baseline, and the earlyoom avoid-list change (sudo) | Ahmad |
| P8-R12 | Asked "why", the audit trail cannot answer fully (no plan id, failure class or before and after summary in the record) | REQ-P8-006.9, NFR-004.1, NFR-001.1 | high | low | tasks.sqlite3 checkpoints and state/effects.jsonl hold most of it; add the missing keys to the record | agent |
| P8-R13 | An acting path that skips the gateway is not stopped at run time, because the effect guard ships off | (feat/aios-guard, KNOWN_LIMITS §4) | low | high | Every acting path goes through the gateway (tests/test_c1_owners.py and the contract tests); observe or enforce in the live Voice OS needs your word | Ahmad |
| P8-R14 | Under a Wayland session the X11 helpers cannot read or drive windows, so observation and every desktop action fail | REQ-P8-001.10, KNOWN_LIMITS §2.1 | low | high | X11 is required and documented (README "Supported desktop"); a check line that warns on Wayland is planned | agent |
| P8-R15 | Merged work is taken as accepted, or a branch lands without its whole-suite run | GATE-A, GATE-C, NFR-006.1 | low | medium | The development gate before every commit; merges, pushes and worktree removal need your word; live rows stay MANUAL-PENDING until you answer | integrator |

Rows of the table that are not here are either closed by a test since (the table's VERIFIED rows) or are single-test
gaps with no separate risk (for example REQ-P8-001.2, a task id on a single command, planned on
`feat/dictation-and-listening-coverage`).
