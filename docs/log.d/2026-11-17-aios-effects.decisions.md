# Decisions: AIOS program, EFFECTS workstream: C1.1, C1.2, C1.3, C1.5 (branch aios/effects, 2026-11-17)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's instruction for the night: "Just make it voice to
action — effect model." The design implemented is `docs/gios/phase-c/C1_ACTION_REGISTRY.md` (approved on a condition,
2026-11-16) with RFC-01 §11; the program's design is `docs/aios/GENERAL_OS_DESIGN.md` §7. Base `0733483` (main
`4cb28e9` plus the program design). Nothing here is merged or pushed.

## Counts at the base (`0733483`), restated after I-1

The C1 document gives its counts at `8fbc3bb`; I-1 (merged in `4cb28e9`) changed some. Measured here by importing the
worktree's `src` (commands in this batch's test log):

- **Capabilities:** 146 (`installcap.browser_capabilities()`: `registry.CAPABILITIES` 145, of them 70 from packs, plus
  `install_extension`); base tier 0/1/2/3 = 64/60/15/7; method read 47, subprocess 38, file 20, keys 15, model 10,
  click 8, speech 4, atspi 4; 6 with `stores` (the forgets and corrections).
- **Rising capabilities:** 23 (17 at `8fbc3bb`): 21 with `tier_of` (the I-1 six now have `cloudsend.route_tier`)
  plus `click_control` and `run_command`, whose tier `registry.tier_for` computes itself. 62 golden argument rows pin
  the tiers they reach.
- **Direct phrases:** 406 of the 759 command phrases act without her name (415 at `8fbc3bb`; I-1 took the nine that
  reach the four choice capabilities). The 12 `_DIRECT_CONTROLS` and the "help with" phrases are among them.
- **Gate table:** the C0.x cells (48 for `policy.gate`, 7 × 4 for the actor questions) as `tests/test_c0_ratchets.py`
  pins them; the decision table is 146 × 4 at the base tiers plus the 62 golden rows.
- **C0.x counts:** 26 broker changes, 8 question sites, 9 hand-written audit records, 48 mode checks, 32 acting
  capabilities without an effect check (24 of base tier ≥ 1).

## C1.1 — `voice_os.authz`, `Capability.effects`, `stores` becomes the `memory` effect

- **The leaf** `src/voice_os/authz.py` (ADR-0005: standard library only, a test parses it): `EffectKind` is a
  `Literal` of the ten kinds (RFC-01's eight, `memory`, `network`), `EFFECT_KINDS` its set, `CONTRACT_SCHEMA = 1`.
  A `Literal`, as RFC-01 §4.2 writes it, so mypy refuses a misspelt kind where it is written and `contract_problem`
  refuses it at run time; the audit record holds the plain strings. `settings` and `schedule` are not added: nothing in
  `src/` produces them yet (ADR-0001; RFC-01 §11).
- **`Capability.effects: frozenset[EffectKind]`**, keyword-only with no default, on all 146 (the registry's `_spec`
  takes it as a required keyword too). `contract_problem` refuses a value that is not a frozenset or names an unknown
  kind. `tests/test_capability_contract.py` adds `effects` to the fields that may have no default.
- **`stores` removed.** Its readers read `"memory" in capability.effects`: `Runtime._begin_step` (handing it to
  `policy.gate`'s keyword `stores`, which keeps its name so the C0.x gate table is untouched), `Runtime.spec_for`'s
  plan-time read-only check, `handsfree.direct`, and the tests that read `stores` (`test_c0_ratchets._acts`,
  `test_readonly_confirm_gap`, `test_handsfree`). `memory` is declared by exactly the six that had `stores`.
- **The audit keys.** `Runtime._log` adds `contract_keys(capability)` (`voice_os.contracts`): `effects` (sorted list)
  and `contract_schema`, on every record of a registered capability's step, a blocked, previewed or refused one too.
  A record with no step or an unknown capability keeps today's keys. Keys are only added (ADR-0009's rule for the
  audit log); no reader changes.
- **How the 146 were declared.** From each run function's effect primitives (an AST walk from the run function through
  the calls it reaches, then a reading of each) checked against the C1 inventory's side-effect and "leaves the
  machine" columns. The rules, written into `authz`'s docstring:
  - a kind for any use, a passing one included (a clipboard saved and put back is `clipboard`);
  - the union over arguments for a capability whose effects depend on them;
  - **decided overnight, for Ahmad to confirm:** a window-manager request (bring a window to the front, maximize,
    minimize, close) is `pointer`, the UI kind a person would use for it; RFC-01's guard lists only click, point,
    click_word and press_button as pointer primitives. So a read that raises its window first (`read_page`,
    `list_here`) declares `pointer`: I-6's "reads that act", now visible in the contract.
  - **decided overnight, for Ahmad to confirm:** `spawn` excludes the desktop layer's own helpers (xdotool, wmctrl,
    xclip, OCR, xprop), which are the means of keys, pointer, clipboard and reading; it includes the helper that
    changes a player or the volume (`media_control`, `media_seek`, `set_volume`).
  - **decided overnight, for Ahmad to confirm:** `file_write` covers a file written as the action's result, Voice
    OS's own included when writing it is the purpose (a report, a proposal's diff, the discard's history line), and
    not the records every step keeps (audit, context write-back, job and test logs).
  - **decided overnight, for Ahmad to confirm:** `send_message` declares `cloud_send`, not `network`: it sends only to
    ChatGPT, Claude, Grok or a coding agent (`FieldDictation.can_send`), which are model providers. `start_agent_job`
    and `start_agent_pipeline` declare `cloud_send` and `spawn` but not `file_write`: the agents run read-only
    (`agentjobs`' flags).
  - Counts: pointer 60, spawn 38, keys 30, network 29, file_write 21, cloud_send 17, clipboard 13, type 8, memory 6,
    signal 5; 44 declare the empty set.
- **The conformance test** `tests/test_c1_contracts.py` (§4.4, §7):
  - the kinds that bear on a decision are pinned by name: `memory` (6), `signal` (5: the three app stops and the two
    job cancels), `cloud_send` (17: the routed seven, the I-1 six, `explain_with_claude`, the two agent starts,
    `send_message`);
  - `DECISIONS`: the step gate's four decisions for each of the 146 at its base tier, generated at the base before any
    change and identical after; `GOLDEN_TIERS`: the 62 golden rows of the 23 rising capabilities, generated the same
    way. A new capability fails with the row to add;
  - the direct phrases pinned as `tests/fixtures/direct-phrases.txt` (406, generated at the base; identical after);
  - handsfree's lists against the declared effects, both ways. **Named exceptions** (three): `copy_selection`
    (standing, Ahmad to decide), `discard_change` (I-8) and `page_control`'s `close_tab` (a per-action rule). The four
    I-1 exceptions of the C1 document are gone: I-1 bound those capabilities' tier at run time;
  - the audit keys, and the audit readers (`recall.recent_actions`, `contracts.classify`, `result_from_records`,
    `Supervisor.single_failure`, `AuditLog.last_failure` and `latest`) on a pre-C1 file and a new one.
- **Not changed:** no decision, spoken line, approval sentence or wake-word rule; `ptt.py` untouched; `runtime.py` +3
  lines.
- **Reversibility differs from the inventory in two rows** (for C1.2): `choose_option` and `describe_screen` are
  "partial", not "yes": what they may send to a cloud model cannot be taken back, as the inventory already says of
  `find_folder` and the explanations. Decided overnight, for Ahmad to confirm.

## C1.2 — `category`, `rollback`, `reversible`; `CONTRACT_SCHEMA` 2; `step_tier`

- **`authz`** gains `Category` (a `Literal` of the twelve categories the registry has; text entry and dictation, and
  task scheduling, wait for a producer in `src/`, ADR-0001) with `CATEGORIES`, and `Reversible` ("yes", "partial",
  "no") with `REVERSIBLE`. `CONTRACT_SCHEMA = 2`.
- **`Capability.category`, `rollback`, `reversible`**: keyword-only, no default, on all 146 (and `_spec`).
  `contract_problem` refuses a category or reversibility outside the sets, a rollback that is not `""` or a name-shaped
  string, an irreversible action that names a rollback, and an action with no effects that is not reversible (a read
  needs no undo). That the rollback names a *registered* capability is the conformance test's check (the registry is
  not complete while a capability is made).
- **Values** from the C1 inventory (its category, "Rev." and "Undo (as found)" columns): a rollback names a capability
  only where the inventory names one as the undo; "none (… by hand)" is `""`. Counts: reversible yes 95, partial 32,
  no 19; categories as the inventory (desktop-app-control 41, filesystem 28, search-information 26, browser-navigation
  14, agent-orchestration 10, persistent-memory 8, system-configuration 7, browser-interaction 4,
  approval-cancellation 3, recovery-rollback 3, clipboard 1, email-communication 1). Two rows differ from the inventory
  (C1.1 above: `choose_option`, `describe_screen` "partial"); **decided overnight, for Ahmad to confirm.**
- **`step_tier`**: `Step.computed_tier` (new field of `voice_os.task.Step`, never stored: steps are not persisted) is
  set by `Runtime._begin_step` right after `registry.tier_for` (one line), and `Runtime._log` passes it to
  `contract_keys`, which adds `step_tier` only when it is set. So a record written before the tier is computed (a
  stored spec refused as stale, `run_spec`) carries the other contract keys and no `step_tier`. The audit record of a
  registered capability's step now carries `effects`, `category`, `reversible`, `rollback`, `contract_schema` and
  `step_tier`; none holds the person's words. `runtime.py` +2 lines over C1.1.
- **Tests:** the irreversible set (19) is pinned by name, the twelve categories pinned and each produced, every
  rollback names a registered capability, an action that may send content to a model provider is not "yes"; the audit
  tests check the four new keys, `step_tier` equal to the computed tier when the task said less (a dry-run Ctrl+S: task
  0, step 2), and its absence on a stale spec's record; the readers' test runs on records with all six keys.
