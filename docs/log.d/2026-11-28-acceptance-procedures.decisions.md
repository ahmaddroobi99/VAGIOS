# Decisions, batch acceptance-procedures (2026-11-28)

## D1. MIC-07 tests the owner's "safe direct" decision, with "search the web for cats" as the named-only command

- Decision: MIC-07 (docs/PHASE7_MICROPHONE_ACCEPTANCE.md), HW-2.1 part B (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md) and
  STEPS["MIC-07"] (scripts/acceptance_guide.py) now give the same six numbered steps: a long Firefox page in front and
  40 s of quiet; "scroll down" without her name (a simple command: it scrolls); the audit line count; "search the web
  for cats" without her name (nothing happens, the Heard line ends with panel.NOT_FOR_ME, no audit line); the count
  again; "Layla, search the web for cats" (the search opens). The old procedure ("open firefox" and "scroll down"
  without the name must do nothing) contradicted handsfree.direct (Ahmad, 2026-11-14, pinned by
  tests/test_handsfree.py::GateTests::test_a_simple_command_needs_no_name_and_nothing_else_does).
- Alternatives: "search for robotics" (the intro's example; through runtime.plan it asks "Name the project" without a
  page in view, so its named result depends on what is in front); "minimize this window" (refused without the name,
  but a person cannot tell it from a simple command); "go to amazon" (a site, could be taken for a simple open).
- Reason: "search the web for cats" carries words of the person's own, so it is clearly not a fixed phrase; it is the
  phrase README step 8 already teaches; with her name it plans search_web at tier 1 (no approval), visible in Firefox.
  The wait is 40 s, not the old 10 s: a named command starts a conversation that lasts until 30 s of quiet
  (handsfree.CONVERSATION_SECONDS), in which (b) would act.
- Evidence: Mic07Tests red at BASE (notes mic07-red-at-base.txt), green on the branch (mic07-green.txt). HW-2.1 part A's
  expected reply is corrected too: "what can I say" begins "I'm Layla. Simple commands such as open firefox need no
  name" (sites._HELP_OPENING), not "You can say AIOS first".
