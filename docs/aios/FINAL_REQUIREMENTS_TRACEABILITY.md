# Final requirements traceability

**Date:** 2026-11-22. **Code judged:** the eight reviewer tables were judged against main `19b68814`; this synthesis re-checked them against the integration base `integrate/finish-2026-11-22` = `250b2449` (main + chore/finish-2026-11-21 + feat/aios-guard@267598e2 + test/ws-gap-coverage@31dceef0 + docs/final-aios). **Branch:** `docs/requirements-final`. Nothing was run against the live desktop; no pytest run was made for this document.

This file **supersedes `docs/TRACEABILITY.md`** (2026-11-03, integration head 663e4fa), which mapped only AIOS_DETAILED_REQUIREMENTS against older code. That file is left untouched as a historical record; use this one.

**Status words:** VERIFIED (code and a test that asserts the behaviour and would fail if it broke; the test exists, it was not run for this document), IMPLEMENTED_UNTESTED (code, no asserting test), PARTIAL (what is missing is named in the row), MISSING, MANUAL_PENDING (code exists; acceptance needs Ahmad or real hardware), SUPERSEDED (an owner decision changed or cut it; cited), OUT_OF_SCOPE (the document itself or an owner decision puts it outside Voice OS).

## 1. The requirement documents and their authority

| key | document | what it is | authority | rows | table |
|---|---|---|---|---|---|
| base | `requirements/REQUIREMENTS.md` (all) and `docs/SPEC.md` §1–§10 | Ahmad's first requirements (2026-10) and the product spec's functional and safety sections. SPEC governs where the two differ (DECISIONS 2026-10-28 "Adopt the kit as the governing spec"); owner decisions since (Layla as wake word, "safe direct" tier 0–1, throwaway Firefox profile, Enter never pressed by dictation) are SUPERSEDED rows with their decision cited. | Binding for Voice OS | 192 | [requirements/base.md](requirements/base.md) |
| spec-milestones | `docs/SPEC.md` M0–M7 (§13), §14–§18 and the appendices | Milestone acceptance, failure cases, definition of done, scenarios and risks. The SPEC milestones and Ahmad's phase briefs are numbered separately ("Phase 7" is not SPEC M7). | Binding for Voice OS | 132 | [requirements/spec-milestones.md](requirements/spec-milestones.md) |
| detailed-a | `docs/AIOS_DETAILED_REQUIREMENTS.md` v2.0 §1–§10 | The detailed requirements of 2026-11-01: scope, flows, voice, integration, context, desktop, web, developer work, planning. | Binding for Voice OS | 99 | [requirements/detailed-a.md](requirements/detailed-a.md) |
| detailed-b | `docs/AIOS_DETAILED_REQUIREMENTS.md` v2.0 §11–§22 | Models, memory, security, UI, non-functional, acceptance tests A–P, phases, definition of done, release gates, hand-off and deliverables. | Binding for Voice OS | 98 | [requirements/detailed-b.md](requirements/detailed-b.md) |
| next-steps | `docs/AIOS_NEXT_STEPS_REQUIREMENTS.md` | The staged next-steps brief (stages A–I, gates, deliverables). | Binding for Voice OS | 106 | [requirements/next-steps.md](requirements/next-steps.md) |
| p7-p8 | `docs/AIOS_REQUIREMENTS_PHASE7_8.md` and `docs/PHASE8_REQUIREMENTS.md` | Ahmad's Phase 7 (Bridge, memory) and Phase 8 (observed state, plans, recovery, audit) briefs. | Binding for Voice OS | 148 | [requirements/p7-p8.md](requirements/p7-p8.md) |
| aios-spec | `/home/ahmad/Desktop/OS-req-Claudi/inbox/AIOS — Voice-First AI Operating Layer Build Specification.md` (phases 0–15) and `docs/aios-requirements/` CAP-0001..0005 | **A different product** (the `aios` repository), mapped against Voice OS for reference. Its 16-phase run is **not started**: CLAUDE.md says not to start it from this tree unless Ahmad says to. Its gaps do not block a Voice OS release. | Reference only; gated on Ahmad's explicit start | 87 | [requirements/aios-spec.md](requirements/aios-spec.md) |
| gios | `docs-GIOS/` (README.md, 1.md master directive, 2_adv.md architecture argument, the 50 diagrams) | The AIOS-X / GIOS **2031 vision**: generations 1–5 of a general intelligent OS. Generation 1 rows are compared with today's code; later generations are roadmap. | Vision / roadmap; not a release requirement | 56 | [requirements/gios.md](requirements/gios.md) |

Each table lists every requirement of its document with the code and test evidence (file:line, `tests/file.py::Class::test`) and, for each gap, a proposal with files, effort, risk and whether it is feasible today (no hardware, install, network, credential, paid API or owner decision). The tables were written by eight read-only reviewers on 2026-11-22 and are copied here unchanged except where §3 says.

## 2. Totals

| document | VERIFIED | IMPL_UNTESTED | PARTIAL | MISSING | MANUAL_PENDING | SUPERSEDED | OUT_OF_SCOPE | rows | feasible-today gaps |
|---|---|---|---|---|---|---|---|---|---|
| base | 111 | 15 | 42 | 3 | 13 | 8 | 0 | 192 | 53 |
| spec-milestones | 95 | 0 | 22 | 0 | 13 | 2 | 0 | 132 | 18 |
| detailed-a | 57 | 0 | 31 | 3 | 7 | 0 | 1 | 99 | 31 |
| detailed-b | 33 | 4 | 40 | 0 | 19 | 0 | 2 | 98 | 42 |
| next-steps | 67 | 5 | 17 | 0 | 14 | 1 | 2 | 106 | 20 |
| p7-p8 | 87 | 2 | 49 | 2 | 5 | 1 | 2 | 148 | 45 |
| aios-spec | 13 | 0 | 38 | 11 | 2 | 9 | 14 | 87 | 22 |
| gios | 4 | 7 | 38 | 4 | 1 | 1 | 1 | 56 | 18 |
| **Voice OS documents (first six)** | **450** | **26** | **201** | **8** | **71** | **12** | **7** | **775** | **209** |
| **all eight** | **467** | **33** | **277** | **23** | **74** | **22** | **22** | **918** | **249** |

For the six Voice OS documents: 450 of 775 rows (58 %) are VERIFIED, 19 are superseded or out of scope by decision, 71 wait for Ahmad at the machine, and 235 have a named gap (8 MISSING). Feasible-today gap counts are the reviewers' own (spec-milestones is 18 after the R6 correction; base counts 53 although some of its gaps share one change).

## 3. How this was checked, and corrections

- **Automated citation check:** every `tests/…py::Class::test` cited in a VERIFIED row of the eight tables (1,095 citations, 1,097 after the R6 correction) was looked up by AST (class and method) in the 250b2449 tree: **all exist**. This proves the evidence is real and current; it does not prove the tests pass today (the last whole-suite results are in `docs/verification/2026-11-21/` and `scripts/test_all.sh`'s summary).
- **Manual spot-check: 33 rows** re-read against the code at 250b2449, favouring VERIFIED and MISSING claims and the gaps planned for today: base REQ-W-1b, REQ-W-3b, REQ-RS-2b, REQ-RS-3b, REQ-W-5 (VERIFIED; assertions read), SPEC-1.5, SPEC-2.2.3, SPEC-2.2.6, SPEC-2.4.7, SPEC-2.5.3, SPEC-4.3.1, SPEC-4.4.4, SPEC-6.12, SPEC-7.7, SPEC-8.2; spec-milestones R6, T14.5; detailed-a VOI-008, WEB-012, DEV-012; detailed-b NFR-010; next-steps A-1, F-5, I-5, DL-4; p7-p8 REQ-P8-004.7, REQ-P8-005.8, NFR-002.3, NFR-006.2; aios-spec CAP-0001, AIOS-L4, AIOS-L1-TTS, AIOS-15A.
- **Corrected: 1 status.** spec-milestones **R6** ("hearing itself: no capture while speaking") IMPLEMENTED_UNTESTED → **VERIFIED**: the missing test landed with test/ws-gap-coverage on 250b2449 (`tests/test_ws_voice.py::ListeningHonestyTests::test_the_microphone_is_off_whenever_voice_os_acts_or_speaks`, `::test_speaking_holds_the_microphone_off_while_it_plays_and_for_the_echo_after`). The spoken Stop while she speaks stays open under SPEC-4.2.2 / M1.5.
- **Narrowed, status unchanged:** next-steps F-5 (forgotten task goals gone from the raw file and the 200-task trim are now tested by `tests/test_ws_persistence.py::ForgetTests` and `::RetentionTests`; an explicit `secure_delete` and a retention setting remain); p7-p8 REQ-P8-004.7 (the replan bound is tested by `tests/test_ws_recovery.py::ReplanBoundTests`; holding the session without a model remains); base SPEC-4.4.4, SPEC-4.3.3, SPEC-4.2.2 cite test/ws-gap-coverage evidence that is now on the integration base, and what they name as missing is still missing. aios-spec CAP-0001 stays MISSING: `src/voice_os/sysinfo.py` answers memory and disk questions, but nothing reports CPU, GPU or a tier.
- **Rows whose gap is landing a branch** (detailed-b DOD-1, R1, R4, DEL-1, DEL-7, AT-P, DOD-4; detailed-a S2-HARNESS, FLOW-003; next-steps A-2): the branch is now on the integration base 250b2449; what remains is the coordinator's release fill-in (§5) or, for the effect guard's enforce mode, Ahmad's word after the A9 work in progress.

## 4. MANUAL_PENDING: what needs Ahmad at the machine

74 rows (71 in the Voice OS documents) have code and automated tests on fakes but need a person, the microphone, the speakers, the real Firefox profile or a provider key to accept. Each points at a step of **[docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md)** (HW-n.n sections; sittings 1–5) or a MIC-xx voice step, and at the live matrix rows (A1–E7) carried into **[FINAL_ACCEPTANCE_MATRIX.md](FINAL_ACCEPTANCE_MATRIX.md)**. An agent never marks them passed (AGENTS.md §5; `devgate.check_mic`).

| table | rows (checklist / voice steps; live-matrix rows) |
|---|---|
| base | REQ-IN-2 (live A2, A4); REQ-OUT-3 (live B3); REQ-DONE-1 (MIC-05; live A9, B2); REQ-DONE-2 (pending MIC-08; live A9); REQ-DONE-3; SPEC-1.2 (MIC-01; live A3); SPEC-1.13 (live C5); SPEC-2.1.10 (HW-2.2, MIC-02; live B1, C1, C2, C4); SPEC-4.1.1 (MIC-02; live A3); SPEC-4.1.2b (HW-2.1, pending MIC-07; live A2, A5, A8); SPEC-4.1.3 (HW-2.1, HW-2.3; live A11, A4); SPEC-4.4.1 (HW-2.1, HW-2.3; live A11, A4); SPEC-7.1 (HW-1.1; live D1) |
| spec-milestones | M3.E; M4.E (MIC-05; live B2); M5.E (HW-4.5); M7.3; D15.1 (MIC-01; live A2, A4); D15.9 (live B3); D15.15; S17.1-E; S17.2 (HW-4.5, HW-5.3); R2a (live D1); R3 (HW-1.1); S1; S5 (live D1) |
| detailed-a | S1-VISION (live A13, A2, B1, B5); S2-REVIEWER; S2-MODE-IDLE-CONV (live A2, A4, A5, A8); VOI-001 (live A11, A3, A4); VOI-002 (MIC-01, MIC-07; live A2, A5, A8); VOI-CORPUS; CTX-007 |
| detailed-b | UI-001; UI-002; UI-003; UI-007 (live A4); AT-A (HW-1.3); AT-B (HW-2.4, HW-3.5, MIC-11; live A12); AT-D (HW-2.9); AT-E (HW-2.10, HW-2.9); AT-F (live C2, C4); AT-H (live B4, C5); AT-L (MIC-01, MIC-02, MIC-06, MIC-12; live A13, A7); AT-O; PH-2 (MIC-01, MIC-06, MIC-12; live A13, A2, B1, B5, C1, C5); PH-3 (live D1, D5); PH-5 (MIC-12; live A13); DOD-3 (live A6, D1, D5); R2 (MIC-06; live A13, A2, B3); R3; DEL-6 (MIC-06) |
| next-steps | E2E-01; MIC-06 (HW-4.2, MIC-06; live A7); MIC-08 (HW-2.4, MIC-08; live A9); MIC-09 (HW-2.5, MIC-09; live A10); MIC-10 (HW-2.3, MIC-10; live A11); MIC-11 (HW-2.4, MIC-11; live A12); MIC-12 (HW-2.11, MIC-12; live A13); GATE-B (live C1, C4, D2, D3); GATE-C; GATE-E (live D1, D4); GATE-G; GATE-H; I-3; GATE-I |
| p7-p8 | REQ-P7-007.EV2 (HW-1.1, HW-1.5; live D1, D5); REQ-P7-007.ACC; TCAT-LIVE; GATE-B (live D1, D5); GATE-C |
| aios-spec | AIOS-G2; AIOS-P4 |
| gios | GIOS-README-2 (MIC-06, MIC-12; live C0) |

Rows without a checklist step (e.g. REQ-DONE-3, M3.E, M7.3, S17.1-E, UI-001…UI-003, AT-O, GATE-C, GATE-G, GATE-H, I-3) are owner sign-offs or visual checks described in their row; the docs batch below adds a checklist item for REQ-DONE-2.

## 5. Closed on 2026-11-22

@@FINAL:requirements-closed@@

Planned today (deadline 14:45 MST), six test-first batches over feasible gaps, none touching the files in progress (A9 enforcement on feat/aios-guard, fix/ws-defects) and no two editing the same source file; the plan with each batch's files, items and failing tests is `state/verification/finish-2026-11-21/requirements/BATCHES.md` in the main checkout:

1. **addon-store-choices**: base SPEC-1.5, SPEC-1.6, SPEC-2.2.2, SPEC-2.2.3 (MISSING), SPEC-2.2.6 (MISSING), SPEC-7.7, REQ-EXT-2, REQ-EXT-3, SPEC-1.4 (stretch SPEC-2.2.1, SPEC-2.2.4); spec-milestones S17.1-8.
2. **form-review-and-checks**: base SPEC-8.1, SPEC-8.2, SPEC-2.4.2, SPEC-2.4.7, SPEC-2.5.6 (stretch SPEC-2.4.3); spec-milestones T14.10.
3. **startup-check-and-speech-health**: next-steps A-1, I-5 (check line); aios-spec CAP-0001 (MISSING); base SPEC-4.3.1, SPEC-6.12; spec-milestones T14.5, T14.1.
4. **developer-answers**: detailed-a DEV-012; detailed-b AT-N; base SPEC-10.4, SPEC-10.9; next-steps SR-10 (naming part).
5. **dictation-and-listening-coverage**: base REQ-W-1b, REQ-W-3b, REQ-RS-2b, REQ-RS-3b, REQ-RS-4, REQ-RS-6b, REQ-RS-8, SPEC-4.4.2, SPEC-2.3.3 (bullet point); spec-milestones M4.5, T14.20; detailed-b NFR-003; next-steps F-3a; p7-p8 REQ-P8-001.2.
6. **docs-and-release-hygiene**: pyproject version 0.1.0 → 1.0.0 to match `voice_os.__version__` (with detailed-b NFR-010 CHANGELOG); next-steps DL-4, I-5 (docs), E-3; detailed-b DEL-10, DOD-6/DEL-4; p7-p8 DEL-P8; aios-spec AIOS-L4 (MISSING), AIOS-L3; detailed-a DEV-013; base REQ-DONE-2 (procedure).

The coordinator replaces the placeholder with the ids each merged batch closed (and their test ids), and the release fill-ins done on the integration branch (detailed-b DOD-1, R1, R4, DEL-1, DEL-2, DEL-3, DEL-7, DEL-8, HND-1; next-steps A-2, A-4, DL-1, DL-3; spec-milestones M7.E).

## 6. What stays open, and why

- **Needs Ahmad at the machine** (§4): every MANUAL_PENDING row, and the live half of many PARTIAL rows (voice recognition of new words, the Bridge pairing, a real provider answer).
- **Owner decisions:** approval-tier changes (I-8: SPEC-2.6.8, SPEC-9.T3, T14.18, M7.4, GIOS P10 — Ahmad decided "fix all nine", but a tier change is not made in a same-day batch without his review of the exact list); consent design I-2; spend-cap amounts (AIOS-G3, LLM-004, NFR-012); task-history retention default (MEM-006, F-5); the effect guard's enforce mode in production (FLOW-003, M2.E); agent worktree coordination (DEV-011: Phase 7 made agents read-only); `.grok/GROK.md` (A16); state-folder permissions (MEM-001 b); the separate AIOS build run and its CI, deployment and brainstorming phases (AIOS-13A-CI, AIOS-13A-DEPLOY, AIOS-P9, AIOS-P13, AIOS-E5).
- **Security boundary or live behaviour, kept for a reviewed change:** the Bridge HMAC challenge (NFR-002.3, MISSING), the payment/private field classifier (H-3, SPEC-2.4.8), orb Approve/Reject buttons (UI-004), an out-of-process stop command (SEC-007), re-asking on low recognition confidence (VOI-006, AT-I), a stop heard while she works or speaks and barge-in (SPEC-4.2.2, M1.5, T14.3, AIOS-L1-BARGE, VOI-003), holding replies while the person speaks (SPEC-4.3.3).
- **In progress today on other branches:** model fall-through on malformed bodies and the time-limit account (fix/ws-defects: LLM-002, LLM-008, FLOW-006, D-8), the A9 enforcement in tests (S2-HARNESS); gaps whose files are in that work (orchestrator, taskstore, llm, assistant; the A9 test files) wait for it to land.
- **Feasible, next round:** the remaining feasible gaps (mostly Phase 8 runtime and audit depth in p7-p8, the developer and web items of detailed-a, the AIOS-spec L-items and GIOS Generation-1 units); BATCHES.md lists them by table.
- **MISSING rows** (23): base SPEC-2.2.3, SPEC-2.2.6 (batch 1), SPEC-2.5.3 (resume tailoring: model and review, larger than a batch); detailed-a VOI-008 ("no, I meant …": next round), WEB-012 (publisher/date: next round), DEV-011 (owner); p7-p8 REQ-P8-005.8 (retention from last use: next round, schema change), NFR-002.3 (security boundary); aios-spec CAP-0001 (batch 3), AIOS-L4 (batch 6), AIOS-L1-TTS, AIOS-15A (next round), AIOS-L7, AIOS-L1-BARGE, AIOS-13A-CI, AIOS-13A-DEPLOY, AIOS-P9, AIOS-P13, AIOS-E5 (other product / owner / live); gios GIOS-1-§2-P11, GIOS-1-§7-G3, GIOS-1-§7-G5 (later generations), GIOS-2ADV-§13 (counted under GIOS-1-§3).
- **Other product and vision:** the AIOS build specification (87 rows) belongs to the `aios` product whose run has not started; GIOS (56 rows) is the 2031 vision. Neither is a Voice OS release requirement; their rows are kept so the overlap (CAP-0001, AIOS-L4, the GIOS Generation-1 units) is visible.

