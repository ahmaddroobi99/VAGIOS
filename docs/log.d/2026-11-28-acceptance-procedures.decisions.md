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

## D2. MIC-10 says what paused hands-free does: the microphone stays on

- Decision: MIC-10, HW-2.3 and STEPS["MIC-10"] are retitled "Pause listens only for Layla, resume" and give the same
  four steps (pause by voice, "Layla, open firefox" while paused, Resume by the button, pause and "Layla, resume" by
  voice). They say plainly that Pause does not turn the microphone off: in hands-free each utterance is still recorded
  into memory and decoded locally with the paused grammar (parse.PAUSED_PHRASES: her name with resume, and the stop
  words); every other word is dropped by handsfree.Gate.admit and HandsFree.once (not acted on, not shown on the Heard
  line, not written to disk); the lamp is orange and reads Paused with panel.PAUSED_LINE beside it; the Pause button
  reads Resume. "Layla, hands free off" is what turns the microphone off.
- Alternatives: keep the title and only fix the purpose (the title is what the owner reads first, and it is false).
- Reason: the code (panel.toggle_pause, panel._decode_mode "paused", handsfree.Gate.admit) keeps recording while
  paused; the old pass criterion (no open while paused, the lamp both ways) still matches and is kept.
- Finding for the owner, not changed here (outside this batch's sentences): README.md:300 ("the Pause button turns
  the microphone off"), docs/USER_GUIDE.md:355 ("pause listening, or the Pause button, turns the microphone off") and
  the window's own intro line, src/voice_os/panel.py:170 ("click Pause to turn the microphone off"), say the opposite
  of panel.PAUSED_LINE ("The microphone is on.").
- Evidence: Mic10Tests fail at the branch's previous commit 94759d6d, as expected (notes mic10-red.txt), and run
  without failure on the branch (notes mic10-green.txt).

## D3. The checklist and the changelog name the controls as the window shows them (D6 rest)

- Decision: every "Quit Voice OS" in docs/HARDWARE_ACCEPTANCE_CHECKLIST.md (five places) and CHANGELOG.md ("Upgrading")
  now reads Settings → **Quit Layla** (panel.py: `Gtk.Button(label="Quit Layla")`); "Turn Listen on" reads
  Settings → **Hands-free: listen for commands** (the CheckButton's label); section 0.1 says the applications-menu entry
  is **Layla** (lifecycle.entry_text, `Name=Layla`). Where "Voice OS" names the program (start Voice OS again), it is
  kept: the program and its folder keep that name (README).
- Alternatives: a list of controls in the checklist's preface (more to read, and the steps would still be wrong).
- Reason: the owner follows these steps at the desktop and must find each control by the words on the screen.
- Evidence: ControlNameTests reads the labels from panel.py and the entry name from lifecycle.entry_text; it fails at
  d1cdfdfe (notes d6-red.txt) and runs without failure after the change (notes d6-green.txt).

## D4. KNOWN_LIMITS and HW-1.4 describe the Bridge as bridge.py has it (N-controllers-1)

- Decision: the "Missing" item "The Bridge server proving it holds the token ... there is no challenge" is removed
  from docs/KNOWN_LIMITS.md section 1; section 2.2 now says what the code does since `b1741c3b` (the add-on's nonce,
  `POST /v1/challenge`, the HMAC proof) and keeps what is still true: the token is a mode-600 file, so another
  program running as the same user could read it and answer the challenge; the challenge has no live run with the
  real add-on (HW-1.1a, MANUAL-PENDING); at most 32 connections at once (MAX_CONNECTIONS); the add-on counts as
  connected for 45 s after its last poll (CONNECTED_SECONDS), and the first request after it has gone waits up to
  its timeout and is answered "did not answer in time", after which it counts as not connected until it polls again.
  HW-1.4 drops "Wait 60 seconds" and "audit finding dead-poll-and-stale-connection is open", and expects the two
  audit reasons in that order.
- Alternatives: keep the 60 s wait in HW-1.4 as harmless (it would no longer test the first request's fallback,
  which is the behaviour the fix changed).
- Reason: a reader was told a security boundary that exists was missing, and a fixed defect was open.
- Evidence: BridgeLimitTests reads MAX_CONNECTIONS and CONNECTED_SECONDS from bridge.py; it fails at 910e6d2c (notes
  bridge-red.txt) and runs without failure after the change (notes bridge-green.txt), with tests/test_faults.py.

## D5. Workflow 02, "search ROS 2 documentation", has its phrase in README and USER_GUIDE (N-controllers-3)

- Decision: README.md (section "Sites and apps by name", after the catalog paragraph) and docs/USER_GUIDE.md (the
  "Sites and apps by name" table) give `Layla, search the ros docs for launch files` and `Layla, open ros docs`, say
  both need her name, and say "docs", not "documentation". No capability was added: the catalog site `ros_docs`
  (webcatalog.py:119-120, searchable by a DuckDuckGo search limited to docs.ros.org) already plans both.
- Dry runs through runtime.plan (notes spike/spike1.py, spike2.py): "search the ros docs for nodes", "search ross docs
  for launch files" -> search_web_site {site: ros_docs}; "open ros docs", "open ross docs" -> open_site {site: ros_docs};
  tier 1. "search ros documentation for nodes" and "search ros two docs for nodes" are not taken as this search
  (they ask to name a project), "open ros documentation" goes to the web fallback: hence "docs".
- Alternatives: add "ros documentation" as an alias (product code, outside this batch); write the phrase without the
  name (the hands-free gate does not admit it: it is not on the safe direct list).
- Evidence: WorkflowTests::test_the_ros_documentation_phrase_plans_a_search drives each phrase through the hands-free
  gate (handsfree.Gate.admit) and runtime.plan; it passes at 926c6f5d (the behaviour exists).
  test_the_guides_give_the_ros_documentation_phrases fails at 926c6f5d (notes ros-red.txt) and passes after the change
  (notes ros-green.txt). The voice run stays MANUAL-PENDING.

## D6. README step 8 says what "what can I say" speaks (docs-first-run-r1-C2)

- Decision: step 8 now says Layla speaks a short overview (who she is, what she can do) and then quotes the topics
  sentence of sites.help_speech() word for word; `help with sites` speaks one topic, `Layla, list every command` speaks
  them all, and the details window lists every phrase. The name is written on "list every command" because
  handsfree.direct does not admit it without the name, while "help with sites" is admitted (handsfree._HELP_WITH).
- Alternatives: quote the whole reply (it is long and would go stale with every wording change of the opening).
- Reason: the owner checks step 8 at the desktop against what he hears.
- Evidence: FirstRunTests compares the actor's reply to "what can i say" with help_speech() and holds step 8 to its
  topics sentence; it fails at 358b142b (notes firstrun-red.txt) and passes after the change (notes firstrun-green.txt).
