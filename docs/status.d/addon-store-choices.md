# Batch addon-store-choices (feat/addon-store-choices)

- Milestone: batch 1 of the 2026-11-22 requirements synthesis (SPEC M3, the add-on store), from
  `integrate/finish-2026-11-22` 250b2449. Not pushed, not merged.
- Done (tests in `tests/test_addon_store.py`, red at the base, green on the branch; testlog): SPEC-1.5 the listing's
  summary, rating and users said before the tier-3 question (ApprovalLineTests); SPEC-1.6 + S17.1-8 a tie is a choice
  answered by place, name or publisher, then the same tier-3 "approve submit" (TieTests, TierTests); SPEC-2.2.2 "which
  add-on is the official one for <name>" through the install's tier-1 gateway lookup, nothing opened (OfficialTests);
  SPEC-7.7 the installer's stage stops hand over with "You can press Add to Firefox yourself in the throwaway window."
  (InstallerStageTests); REQ-EXT-2, REQ-EXT-3, SPEC-1.4 the installer's open and search stages tested
  (InstallerStageTests; they passed at the base too: implemented, untested until now).
- Not done here: SPEC-1.5's "tell me more" while the question waits (the actor answers it "Say approve submit.",
  ptt.py, not this batch's file); SPEC-2.2.2 is tier 1 (the approved store lookup; a tier never goes down), not the
  tier 0 the brief named (decisions D2).
- Deferred: SPEC-2.2.3 (open the add-on page), SPEC-2.2.6 (open its settings), stretch SPEC-2.2.1: each needs a new
  capability, which must be named in `consent.REPLY_KINDS` (src/voice_os/consent.py, not this batch's file; pinned by
  tests/test_consent_fixes.py on the A9 list). Decisions D1 says what the owner adds. Stretch SPEC-2.2.4 needs the page
  in view, which the planner is not given (D1).
- Finding F1 (decisions): install_extension declares no keys, type or clipboard effect though the installer uses them.
- A9: the new and neighbouring tests pass at the integration head 9f53bcfe with the enforcing guard (testlog).
- Live checks: MANUAL-PENDING, four numbered steps in the testlog (the approval line, the official question, a tie, the
  hand-over on a real throwaway Firefox). Not run, not passed.
- Resources: no new process or thread; an official question makes the store searches an install's lookup makes (one per
  spelling of the name), through the same gateway decision.
- Next: the coordinator merges; the owner of consent.py decides D1's two entries, then the pack.
