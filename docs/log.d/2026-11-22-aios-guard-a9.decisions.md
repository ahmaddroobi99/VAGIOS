# Decisions — aios-guard (GATE-3), A9: the guard enforced per kind in the test session, behind the person's switch, 2026-11-22

Branch `feat/aios-guard`. Sources: the GATE-3 brief §1 step 3 (A9, BC-6, BC-7, D3); the Master Directive's Stage E
(shadow enforcement in tests); measurements 2 and 3 and their compatibility gate
(`2026-11-21-aios-guard-step2.testlog.md`: the whole suite passes in observe mode, production paths without a live
grant 0); Ahmad's decision of 2026-11-21 (main ships the guard off; observe or enforce in the running Voice OS is his
product decision, the review's condition 6). Entries go on from `2026-11-21-aios-guard-step2.decisions.md`. The work
was prepared on 2026-11-21 (`gate3/drafts/a9.patch`, `a9-after-patch.py`) and finished on 2026-11-22. "For Ahmad to
confirm" marks a reading of mine.

23. **Every kind is enforced in the code's own table; nothing is enforced in the running Voice OS** (`authgate.MODES`,
    every one of `authz.EFFECT_KINDS` "enforce"; `authgate.MODE`, for a kind the table does not name, "enforce").
    `require` takes the kind's mode from `MODES` and caps it by `LIMIT`, the person's setting (entry 19). `LIMIT` still
    ships "off" (pinned from the source by `tests/test_effect_guard.py`), and config/agent.txt's `effect_guard` line is
    still the only switch: neither the tracked config/agent.txt nor the main checkout's has the line, so it reads "off",
    and merged into main the guard neither observes nor refuses. Only `tests/conftest.py` raises the limit to
    "enforce", so the whole test session runs every primitive enforced. D3's and Q4's order (keys, pointer, type and
    clipboard first, then the rest once measured clean) is met by measurements 2 and 3: every kind's production calls
    were granted (0 without a grant), so every kind is enforced together. Rollback, one line: a kind's mode back to
    "observe" (measured, never refused) or "off". Pinned in `tests/test_effect_enforce.py`
    (`test_every_kind_is_enforced_and_its_mode_is_pinned`) and `tests/test_authgate.py`. For Ahmad to confirm, and for
    him to say when, if ever, his config/agent.txt says `effect_guard observe` or `enforce` (entry 28).
24. **The tests that call a handler, a part or a primitive themselves hold a real grant** (`tests/grants.py`:
    `granted`, `with_grant`, and `run_granted`, which no test uses yet). Measurement 2 listed each test that reached a
    guarded primitive with no grant without going through Voice OS's own entry points; 168 tests in 34 files now carry
    `@with_grant(...)` for exactly the kinds the measurement saw them use. The grant comes from a gateway of the tests'
    own (`tests/gateways.py`), authorised as the runtime authorises a tier-0 step of a test-only capability
    (`test_effect`, 15 s, one of `authz.ALLOWED_SECONDS`) and held through `Gateway.executing`: no backdoor in src, and
    the guard checks it as it checks any other. Finishing it on 2026-11-22 found five places the plan had not reached,
    each given the smallest grant in tests only: the drafted grant asked for 3600 s, which the gateway refuses
    (`seconds`), so it asks 15 s; `test_patch_safety.py`'s `proposal` fixture saves its preview (`file_write`); the
    tear-downs of `test_agentjobs.py` and `test_agentpipes.py` end the fake jobs a test left running (`signal`);
    `test_cancel_safety.py`'s `in_thread` runs the work in a copy of the test's context, as the runtime's worker runs
    a step (without it the thread held nothing, BC-7, and the command was refused); `test_effect_guard.py`'s Stop
    during a model's answer sends under `cloud_send`. The guard's own tests (`tests/test_authgate.py`,
    `tests/test_effect_guard.py`) call `require` with no grant on purpose; their observe-mode cases now lower the
    limit (`LIMIT` "observe") instead of the code's mode.
25. **D3's eight requirements, BC-7 and the alternate paths each have a test** (`tests/test_effect_enforce.py`):
    default deny at every primitive's check and before its effect (one real primitive of each kind, its effect patched
    and never reached); the grant held names its owner and capability and permits only its kinds; a forged, used,
    expired, revoked or stopped grant lets nothing act; an approval for one action lets no other act; an undeclared
    kind and a wider scope are refused; Stop inside the block refuses the next effect as Stop and a revocation part way
    (BC-12, entry 17); with no `attempted` record nothing acts; a step that reaches an undeclared effect fails part way
    with the usual words; a thread started without `copy_context` loses the grant (BC-7); a direct call of the
    installer, a key, a signal or a file move outside a grant raises before its effect. On 267598e2's src (A9's
    tests, the src change reverted) the file fails: 94 failed, 5 passed.
26. **Two spawns the guard did not see** (the review's finding 5). `agents._spawn` (the `code --open-url` that opens a
    coding agent's panel, under the open_agent capability, whose declared effects hold `spawn`) is a primitive
    (`authgate.PRIMITIVES`, `require` first). `lifecycle.raise_window` (a second start of the window brings Voice OS's
    own running window forward with `xdotool windowactivate`, before any capability exists) is `INTERNAL`, its one
    caller (`panel.run_panel`) pinned in `tests/test_effect_guard.py`.
27. **The media reads are reads** (the review's finding 4, its first item). "What is playing" (the PLAYING
    capability, which declares no effect), the volume asked, the actor's player status (`ptt.py`
    `_player_status`, `media.current()`, whose broad `except` would have read a refusal as "no player") and a media capability's check after its grant's block read the player and the
    volume through `media.run_tool`, the guarded spawn primitive: enforced, each would be refused. `Media` and `Volume`
    read through `media.read_tool` now, which admits only fixed reads (`media.is_read`: gdbus `ListNames` and
    `Properties.Get` with one method and nothing after its arguments, `wpctl get-volume` of the default output) and
    hands anything else to `run_tool`. With the real programs it runs the same `subprocess.run` call (same arguments,
    3 s limit) as `run_tool` did, so with the guard off nothing the person hears changes; a runner a test gives still
    answers both. Reads are tier 0 and not the guard's (RFC-01 §4.6); the coverage report places the site as an
    explicitly exempt read with this evidence (`MediaReadTests`).
28. **Enforce must not be turned on in Ahmad's session yet** (for Ahmad to decide; the code's table is complete, the
    switch is his). Besides the review's condition 6 (observe live first, for a stated period, the file tallied), the
    review's finding 4 names live paths the suite's fakes do not reach that would act with no grant: the actor brings a
    terminal agent's window (the handoff to a terminal agent) and Mousepad (before dictation into it) to the front
    before any phrase grant (`ptt.py`, `desktop.activate`, the review's lines 862 and 1502), and, in the review's
    reading, the PICK capability's address read uses the clipboard (not re-read here). Enforced, the first two would be
    refused. Each needs its own gateway decision, or a reading that it is internal, before `effect_guard enforce`. Not
    changed in this round: no live code path is changed by guesswork, and the suite cannot see them.
29. **Not in this round** (each a finding of the review or a line of the brief): cloud sends bound to the grant's route
    (the brief's "cloud sends are scoped"; a draft exists, `gate3/drafts/apply_a9_llm.py`, but a route's entries leave
    out OpenRouter's free router, so a routed send through it would be refused: it needs its own reading first);
    "live" still ignores a grant's expiry and a step's time limit (finding 6); nested primitives count twice in the
    measurement (finding 9); who may call `assistant._create` is not pinned (finding 10).
