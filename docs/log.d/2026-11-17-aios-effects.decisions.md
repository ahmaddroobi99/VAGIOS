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

## C1.3 — the owner table in `src`, failing closed; the paths outside the runtime and their ratchets

- **The owner table** is `authz.OWNER_TIERS` (RFC-01 §11: the one owner table), a read-only mapping of the ten pairs
  that ask outside the runtime, at today's literal tiers: the actor's seven questions (`forget_tasks` 3, the others
  2), `forms` `fill_form` 2 and `submit_form` 3, `writer` `replace_text` 2. `Owner` holds only actor, forms and
  writer (RFC-01 §11: runtime, field and engine join with A2, A3, A7). `owner_tier(owner, action)` returns the tier, or
  `NEVER` (4) for an unlisted pair, so a caller cannot get an `Optional` wrong: tier 4 is what `policy.gate` blocks and
  `approvals.Broker.ask` refuses. **Decided overnight, for Ahmad to confirm:** returning 4 rather than `None`.
- **Read where they ask** (no literal tier left at an ask or a grant; a test parses the modules for it):
  - the actor: `Actor._ask_confirm` lost its `tier` parameter (2 by default, 3 from `longtask`'s forget) and asks at
    `owner_tier("actor", capability)`; `ptt.py` stays at 1,943 lines (the import joins an existing line);
  - `policy.question_refusal`: a question not in `ACTOR_QUESTIONS` or not in the owner table is refused in every mode.
    In read-only and dry-run mode the mode's refusal keeps its place and words; in ordinary mode it says
    `policy.UNLISTED`, "I cannot do that." (the runtime's words for a capability it does not have). Before anything is
    asked or done: `_ask_confirm` returns it before the broker is touched;
  - the forms: fill and submit ask and grant at the table's tiers; an unlisted pair is refused after the mode's own
    refusal and before the ask (the form is read, nothing is asked, filled or pressed);
  - the writer: the revision asks and grants at the table's tier; an unlisted pair is refused after the mode refusal and
    before Mousepad is touched.
  - **The one approved behaviour change** (Ahmad, Q7): an unknown actor question in ordinary mode is refused instead
    of asked. Written as tests first: the C0.x cell (`tests/test_c0_ratchets.py`, `UNLISTED_REFUSAL`) and the
    backstop test of `tests/test_readonly_confirm_gap.py` ("made_up" in ordinary mode), run on the code before C1.3
    and failing there (test log). No other cell, sentence or approval word changes. Every name that reaches the lookup
    is a literal in the code: spoken words cannot reach it.
- **The test-held table** (`tests/test_c1_owners.py`, `PATHS`): the 60 paths of C1 §2.2, each with module, category
  (the twelve plus text-entry-dictation and task-scheduling), tier, effects (the ten kinds plus the table-only
  `settings` and `schedule`), approval ("question", "runtime", "none"), audit writer, rollback, reversibility, the
  C0.x sites it owns, and the owner pair it asks with. RFC-01's `("field", "dictate_text"): 1` is held here
  (`HELD_PAIRS`) for field dictation's typing until unit A7 gives it a reader. **The whole table's classification is
  decided overnight, for Ahmad to confirm**, with these rules:
  - a path that asks has the tier of the owner pair it asks with (tested);
  - a non-asking path has the tier its effect would have as a capability: typing dictated words 1 (RFC-01's
    `dictate_text`), a read that acts 0 (as `read_selection`), Voice OS's own settings 1 (as `set_volume`), the
    autostart entry outside the repository 2 (a desktop setting), a send of the person's words to the configured model
    chain 2 (as I-1 made the six);
  - Voice OS's stored tasks count as `memory` (forgetting them is a forget; cancel, pause and resume move their rows);
  - **named exceptions** (tier 2 or more, asking nothing): `writer-revision-undo` and `schedule-cancel` (I-3);
    `autopilot-goal`, `compose-into-mousepad`, `free-question-answer`, `write-into-field-model` (I-2);
    `cli-install-autostart` and `gui-autostart-launcher` (the person's own typed command or click; owner-allowed writes,
    `policy.py`). The design expected only the first; the others are the known findings I-2 and I-3 and the owner's
    exceptions, which the tier rule makes visible rather than new.
- **The ratchet over the four C0.x kinds:** every function with a broker change, an actor question, a hand-written audit
  record or a mode check outside `policy` (as `tests/test_c0_ratchets.py` counts them) is owned by a path's sites or
  audit writer, is the runtime's own (`runtime`), is the run of a registered capability (`agents.run_open_agent`,
  `appcatalog.launch`, `apps.focus_or_launch`, `sites.open_https`), or is one of two named non-paths (`__main__.main`,
  the command line's flags; `panel.Panel._hint`, words only). Exact both ways: a listed site that is gone fails too.
- **RFC-01's T5, brought forward:** 27 modules that call a desktop effect method on a receiver named like the desktop
  (keys, pointer, typing, the clipboard, window requests) and 24 that import `subprocess`, pinned at the base. A module
  that acts only through the network, a model request or a file write, or a new path inside a listed module, is caught
  by review only (C1 §3.3).
- **Fail closed, tested:** an unknown actor question is refused in all three modes with nothing asked or run; a classed
  question whose pair leaves the table is refused; a form fill or submit and a writer's revision whose pair is not
  listed are refused with nothing asked, filled, pressed or typed (the editor's keys and activations unchanged); Stop
  and "cancel everything" answer the same with an empty owner table.
- **One existing test changed for the table's tier, not for behaviour:** `ActorQuestionBackstop._ask` asked every
  question with `tier=2`, so its ordinary-mode test approved `forget_tasks` with "approve". Its only real caller
  (`LongTasks.offer_forget`) always asked it at 3; from C1.3 the table gives 3 wherever it is asked, so the test answers
  "approve submit" for it.

## C1.5 — the development gate checks the contracts

- **`contracts`**, a new check of `voice_os.devgate`, in `DEFAULT_CHECKS` right after `catalog`, so every gate run
  (with or without `--targeted`) runs `devgate.CONTRACT_TESTS` under the shared lock on the working tree:
  `tests/test_c1_contracts.py` (conformance, decision table, tier pins, direct phrases, audit keys and readers),
  `tests/test_c1_owners.py` (the owner table, fail-closed refusals, the 60 paths and their ratchet, T5) and
  `tests/test_c0_ratchets.py` (the C0.x tables and ratchets they build on). It is the default gate's one pytest; the
  docstring of `scripts/gate.py` and `docs/process/PS2_WORKFLOW.md` say so. A contract test file the base has and the
  branch deleted is a violation (as for the catalog script). It is a tool check (`TOOLS`): with `--committed` it fails
  when the working tree is not HEAD.
- **Decided overnight, for Ahmad to confirm:** `test_c0_ratchets.py` is in the set (the design names "the conformance
  test, the owner-table and T5 ratchets and the audit-key test"; the C0.x ratchets are the sites C1.3's ratchet
  covers, and they cost under a second).
- `tests/test_gate.py` `ContractCheckTests`: no contract tests is no violation; passing ones pass; a failing one is one
  violation; one that was at the base and is gone is a violation; the check is a default one and its three files exist.
- No runtime file changes in C1.5.

## The catalog and `docs/ARCHITECTURE.md`

- `scripts/capability_catalog.py` adds the columns Category, Effects ("none" for the empty set), Reversible and
  Rollback, and a paragraph naming the contract schema (`authz.CONTRACT_SCHEMA`, 2); `docs/CAPABILITIES.md`
  regenerated (145: the registry's table, as before; `install_extension` is the installer's, not listed there).
- `docs/ARCHITECTURE.md` §10/§11: the `memory` effect in place of `Capability.stores`, the owner table's refusal in
  ordinary mode, the gate diagram's "memory effect", and a new subsection "Action contracts (C1: the effect model)":
  the vocabulary, the fields, their readers and the audit keys, the owner table, the two conformance test files and
  their named exceptions, the gate's check. The permission tables of `docs/USER_GUIDE.md` (C1 §6, C1.5) are not
  changed: no user-visible permission changed but the refusal of an unknown owner action, which no spoken words reach.

## Left open, for Ahmad

- Every "decided overnight, for Ahmad to confirm" above: window requests as `pointer`; what `spawn` and `file_write`
  cover; `send_message` as `cloud_send`; `choose_option` and `describe_screen` "partial"; `owner_tier` returning 4 for
  an unlisted pair; the whole test-held table of the 60 paths (tiers, effects, named exceptions); `test_c0_ratchets`
  in the gate's contract set.
- The standing exception `copy_selection` (C1 §9), and the findings the named exceptions point at: I-2 (four paths),
  I-3 (two paths), I-8 (`discard_change`).
- C1.4 (`argspec`) not started.
