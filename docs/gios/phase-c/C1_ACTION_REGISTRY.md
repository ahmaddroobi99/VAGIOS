# Phase C, C1: Action Registry — design for approval (main at `8fbc3bb`)

**Status: design only.** Nothing in `src/` or `tests/` changes with this document. Implementation starts only after
Ahmad approves this design (directive of 2026-11-15, "Stop at the Phase C1 design approval gate"). Conventions as in
the C0 baseline: *fact* = from a command named here or code at the cited `file:line`; *inference* = my reading, not
tested; *proposal* = what this design asks to build. Nothing here was tried live.

**Inputs:** the directive's `ActionContract` and categories; Phase B unit 4 (`CapabilityManifest`,
`docs/gios/phase-b/DATA_CONTRACTS.md:61`, `MIGRATION_STRATEGY.md:53`); RFC-01 (unified authorisation gateway:
`authz.EffectKind`, `OWNER_TIERS`, `authgate`) with the answers Ahmad made final on 2026-11-14 (RFC-01 Q2, Q3, Q6;
RFC-03 Q2; D1; D2, its spoken-words question still open); ADR-0001 (a type lands only with a runtime caller), ADR-0005
(new contracts are leaf modules), ADR-0009 (persisted formats change only by migration); the C0 baseline and the C0.x
ratchets (`tests/test_c0_ratchets.py`).

## 0. Stage 0: the verified baseline

| | Fact |
|---|---|
| `main` | `8fbc3bb` "Merge pull request #58 …", tree `0ecff00`; `origin/main` the same; the main checkout is on `main`, clean |
| Reported baseline | matches: #55, #56, #57, #58 merged (`e5053bd`, `0062d10`, `f50bf1a`, `8fbc3bb`), each merged tree equal to the tree tested before the merge |
| Checks at `8fbc3bb` | `ruff check src tests scripts`: all passed; `mypy --strict src`: no issues in 130 source files; `scripts/capability_catalog.py --check`: up to date; `scripts/gate.py`: OK, 1 advisory (no recorded green whole-suite run at `8fbc3bb`: #55's record names `c9aed30`, and #56–#58 changed `tests/` and `src/` after it; this branch's test log records the run below) |
| Whole suite at `8fbc3bb` | **2744 passed, 0 failed**, 0 errors, 0 skipped, 7000 subtests, 388.29 s, 128 test files (unit 641, integration 404, speech 247, browser 298, memory 114, safety 803, agents 237); 0 entries left in its `TMPDIR` (#52), no `state/fileops` written (#56) |
| Running app | Voice OS restarted on `8fbc3bb` on 2026-11-15 at 23:14 (pid 1934476, about 212 MiB, no error in `state/logs/panel.log`); `state/settings.json` has `hands_free: false`, set by Ahmad at 23:09:39, left as it is |
| Open PRs | #29–#42 (older Phase 7, memory, orchestration and security branches), untouched as directed |

**Known regressions and limitations (facts unless marked):**

- D-3 (C0): a crash between a pipeline cancel's save and its settle leaves step 1 `cancelled` on disk (low).
- D-5 (C0): a SIGKILL during a read-only read of a WAL database can leave its private temporary copy (low).
- D-6 (C0): `panel._spoken_hands_free` and `panel._watch_memory` in restricted modes have no automated test
  (MANUAL-PENDING).
- D-7 (C0): earlyoom's avoid list lacks the session bus and the XFCE settings daemon (needs sudo; not applied).
- D-8 (C0): live acceptance not run (MIC-06 to MIC-12, Bridge pairing, the two-hour run); now also safe direct
  (#58) with the real microphone.
- D-9 (C0): `ptt.py` (1,943 lines) and `autopilot.py` (1,092) are at their size budgets.
- **New, microphone (fact):** Voice OS records with `arecord -D plughw:0,6` (the app's child process, seen
  2026-11-15 22:55), which holds the ALSA capture device; at 23:09:28 PipeWire logged "capture open failed: Device or
  resource busy" for the same device (`journalctl --user`), and hands-free was switched off 11 s later. Inference:
  while Voice OS listens, other applications cannot use the microphone through PipeWire.
- **README, explain routing (fact):** `README.md` says `explain the project architecture` uses a model on this
  computer; `registry.ROUTED` routes it through `llm.route_label`, which takes the cloud route whenever the first
  ready model of the configured chain is a cloud model (`config/agent.txt`: `providers openrouter …`), and the step is
  then tier 2. To correct in Stage 5.
- **Memory (fact):** at 23:13 the machine had about 0.8 GiB available of 7.4 GiB, most held by Firefox content
  processes; earlyoom reported 30-40 % available memory at its hourly checks that evening.

## 1. How actions run today (facts)

```mermaid
flowchart TD
  IN["speech (handsfree.Gate.admit, handsfree.direct)<br/>or push to talk, typed text"] --> ACT["ptt.Actor._accept<br/>ptt.py:404"]
  ACT -->|"most commands"| CMD["Runtime.command (runtime.py:339)<br/>plan → Task of Steps (runtime.py:345)"]
  CMD --> BIND["Runtime._bind (runtime.py:430)<br/>targets bound before approval"]
  BIND --> BEGIN["Runtime._begin_step (runtime.py:555)<br/>registry.tier_for (registry.py:313) → policy.gate (policy.py:71)<br/>the Step becomes an ActionSpec (runtime.py:615)"]
  BEGIN -->|"confirm / confirm_echo"| BROKER["approvals.Broker.ask (approvals.py:105)<br/>approve / approve submit, digest-bound, single use"]
  BEGIN -->|"allow (or a live lease)"| RUN["Runtime._run (runtime.py:674)<br/>Capability.run → verify → targets.changed"]
  BROKER -->|"grant (approvals.py:153)"| RUN
  RUN --> LOG["Runtime._log (runtime.py:845) → audit.jsonl"]
  ACT -->|"before the runtime"| OWN["owner paths: actor questions (_ask_confirm, ptt.py:1190),<br/>forms, writer, field dictation, schedules, settings,<br/>autopilot and recipes, the prototype engine"]
  OWN -->|"own question, own mode checks,<br/>own audit lines"| BROKER
```

- **The registry (fact, introspection at `8fbc3bb`):** `installcap.browser_capabilities()` = `registry.CAPABILITIES`
  (`registry.py:759`, packs merged at `:1110`) plus `install_extension`: **146 capabilities**, 70 of them from 20
  capability packs, run by functions in 50 modules. Base tier 0: 64, 1: 60, 2: 15, 3: 7. Method: read 47, subprocess
  38, file 20, keys 15, model 10, click 8, speech 4, atspi 4. Target kind: window 32, none 27, project 23, folder 15,
  tab 15, app 12, site 12, job 5, file 5. 29 have no fixed spoken phrase (reached through plans, intents or the
  actor); 78 have at least one phrase that acts without her name (`handsfree.direct`, 415 phrases).
- **Each capability is a `contracts.Capability`** (`contracts.py:214`) validated at construction by `contract_problem`
  (`contracts.py:188`): closed sets for `verify_level`, `method`, `target_kind`; a tier-3 step is never idempotent;
  retries only for idempotent tier ≤ 1 steps.
- **Each step becomes an `ActionSpec` before it runs** (`contracts.py:324`, `SPEC_FORMAT = 4` at `:267`; made in
  `_begin_step`, `runtime.py:615`, or by `Runtime.spec_for` for orchestrated tasks and schedules): typed, digested,
  kept with the task; tier and approval come from the registry and are checked again before the step runs.
- **Policy is central for runtime steps** (`policy.gate`, one caller, `Runtime._begin_step`, `runtime.py:587`), with
  one hand-copied rule: while a plan is made in read-only mode, `Runtime.spec_for` refuses a step above tier 0 or one
  that keeps something (`runtime.py:293`). The actor's own questions use `policy.ACTOR_QUESTIONS` and
  `question_refusal`; hands-free's no-name rule is `handsfree.direct`.

## 2. Action inventory

Everything in Voice OS that acts, in two parts: the registered capabilities, which run as runtime steps (§2.1), and
the acting paths outside the runtime (§2.2). Row by row, each with the `file:line` of its run function or path:
[`C1_ACTION_INVENTORY.md`](C1_ACTION_INVENTORY.md).

**How it was built.** *Facts:* introspection of `installcap.browser_capabilities()` at `8fbc3bb`, imported from this
worktree's `src`, nothing run (tier, how the tier rises, verify level, method, the phrases that act without the
name). *Classification:* three code-reading passes on 2026-11-15 over every run and verify function and every effect
call not reached through `Runtime._run` (category, side effect, whether data can leave the machine, reversibility,
undo; for the paths outside the runtime also approval, mode handling and audit). Classification is reading, not
testing. The findings of §5 marked **verified** I checked again myself, with a probe (the planner, `tier_for`,
`validate`, `handsfree.direct`) or a second reading of the cited lines.

### 2.1 The 146 registered capabilities

| Category | Capabilities | Base tier 0/1/2/3 | Tier rises at run time | Not effect-verified | Reversible yes/partial/no | Data can leave the machine | Act without the name |
|---|---:|---|---:|---:|---|---:|---:|
| desktop-app-control | 41 | 14/23/3/1 | 7 | 20 | 29/6/6 | 9 | 30 |
| browser-navigation | 14 | 0/14/0/0 | 1 | 1 | 10/4/0 | 13 | 12 |
| browser-interaction | 4 | 2/1/0/1 | 0 | 3 | 3/0/1 | 1 | 2 |
| filesystem | 28 | 17/4/7/0 | 1 | 12 | 24/3/1 | 4 | 12 |
| clipboard | 1 | 0/1/0/0 | 0 | 0 | 0/0/1 | 0 | 0 |
| text-entry-dictation | 0 | – | – | – | – | – | – |
| email-communication | 1 | 0/0/0/1 | 0 | 0 | 0/0/1 | 1 | 0 |
| search-information | 26 | 15/10/1/0 | 4 | 18 | 17/8/1 | 16 | 12 |
| persistent-memory | 8 | 8/0/0/0 | 0 | 3 | 2/1/5 | 0 | 2 |
| task-scheduling | 0 | – | – | – | – | – | – |
| agent-orchestration | 10 | 4/4/0/2 | 3 | 9 | 5/5/0 | 5 | 4 |
| system-configuration | 7 | 3/1/1/2 | 0 | 3 | 5/2/0 | 2 | 4 |
| approval-cancellation | 3 | 1/2/0/0 | 0 | 0 | 0/0/3 | 0 | 0 |
| recovery-rollback | 3 | 0/0/3/0 | 1 | 0 | 2/1/0 | 0 | 0 |
| **all** | **146** | 64/60/15/7 | 17 | 69 | 97/30/19 | 51 | 78 |

- **Protected (fact):** 22 ask first at their base tier, 15 at tier 2 and 7 at tier 3 (`force_stop_app`,
  `install_extension`, `install_option`, `send_message`, `start_agent_job`, `start_agent_pipeline`, `submit_form`).
  17 have a tier set at run time, 16 of them below tier 2 at base: the 7 routed explanations and proposals reach 2 on
  a cloud route (`registry.ROUTED`, `registry.py:1127`); the three clicks reach 3 on a consequential label
  (`clicks.tier_for_label`, `clicks.py:149`), and a confirming label ("ok", "save", "continue" …) reaches 2 in a
  dialog and 3 when the window around it carries consequential words (a dialog, or any window for "ok", "okay" and
  "yes"; `clicks.context_tier`, `clicks.py:154-160`, `237-243`);
  `run_command` takes the tier of the command line (a test run is 2); `key_action`, `press_keys` and `cli_answer`
  take theirs from the words (Ctrl+S is 2); `pick_result`, `open_option` and `undo_change` from what is bound.
- **Modes (fact):** 58 have base tier 0 and keep nothing, so read-only mode allows them unless their computed tier
  rises: `explain_file` and `explain_failures` become tier 2 on a cloud route (as the shipped config routes them),
  and `run_command` runs only tier-0 lines. 6 change what Voice OS keeps (`stores`: the forget and correct
  capabilities) and are blocked there like tier ≥ 1. A dry run only previews every step, but binding comes first,
  and two binders start processes (`bind_start` and `bind_pipeline` run an agent's `--version` and help through
  `agentjobs.exact`; §5.3, smaller items).
- **Verification (fact):** 69 carry no effect check (60 `self_reported`, 9 `delivered`), 28 of them acting ones (the
  count the C0.x ratchet pins).
- **Off the machine, reversibility (classification):** 51 can send data off the machine, 24 always (web pages and
  searches, the Claude API, the Firefox and VS Code add-on stores, a coding agent's provider, a sent message or
  form) and 27 depending on `config/agent.txt` or on what is run; 19 cannot be undone and 30 only in part.
- **Wake word (fact):** 78 are reached by at least one of the 415 fixed phrases that act without the name
  (`handsfree.direct`; 19 of the 415 plan no step: help, "what can i say", "help with" a topic, pause listening and
  the hands-free switches); 29 have no fixed phrase at all (reached through plans, pack claims or the actor).
- Two of the directive's categories are empty in the registry: text entry and dictation, and task scheduling, are done
  by the actor outside the runtime (§2.2). Four category choices were judgement calls (inventory §1).

### 2.2 The 60 acting paths outside the runtime

| Class | Paths | Ask, at least in part | Registered twin | No `audit.jsonl` row | Examples |
|---|---:|---:|---:|---:|---|
| desktop-input | 14 | 1 | 7 | 2 | Mousepad writing (type, scratch, read back, revision apply and undo); field dictation; VS Code and terminal agent dictation; second-launch raise; the prototype's dictation |
| browser-input | 5 | 2 | 2 | 0 | page field click and typing; "apply the notes"; form fill; form submit |
| network-cloud | 7 | 3 | 1 | 4 | rewrite; compose; write into a field; free question answer; model plan; autopilot; add-on lookup while planning |
| file-write | 7 | 0 | 1 | 6 | resume draft save; autostart entries (window and CLI); window lock and log; bridge token; memory log; file-plan lists before approval |
| memory-store | 1 | 0 | 1 | 1 | context expiry after every step (runtime housekeeping, in no step's contract) |
| task-state | 7 | 3 | 0 | 6 | sentences of several commands and long tasks; resume or retry; cancel; pause; forget tasks; continue plan; start-up store maintenance |
| schedule | 4 | 1 | 0 | 1 | create, cancel, fire; in-memory timers |
| settings | 6 | 0 | 0 | 6 | spoken and window hands-free switches; voice choice; pause and resume listening; window start setting; `voice-os bridge` |
| process | 4 | 1 | 4 | 4 | Stop ending agent jobs; Quit; pipeline steps 2..n; job watch, adopt and prune |
| approval-state | 5 | 4 | 2 | 2 | revision preview; form fill preview; fix-loop lease; a question's deadline restarted after speech; the prototype's own broker |
| **all** | **60** | **15** | **18** | **32** | |

- "Ask, at least in part": the model plan asks before its steps but after the model request; autopilot asks only
  under `autonomy plan` or for a tier ≥ 2 step (the default is `auto`, `report.py:51`); the rewrite asks only on a
  cloud route; "continue the plan" asks only when a step above tier 0 may have run; pipeline steps 2..n ride on the
  pipeline's one "approve submit". The other 45 ask nothing, most by design: Stop, Quit, the window's own switches,
  timers, typing dictated words.
- 32 write no `audit.jsonl` row (two of them write only the approvals trail or the prototype's in-memory log); most
  of the others write hand-written records (`ptt.Actor._logged`, `FormSession._log`, the schedule rows) rather than
  `Runtime._log`.
- No path outside the registry opens an address or moves or deletes the person's files (the pass). What they delete
  is Voice OS's own (stored tasks, schedules, `state/autopilot.json`, job folders, expired context, its own autostart
  entry). What they replace, without asking, is text in the field or draft in use: "clear it", and a phrase after
  "select all", replace the whole field (`dictation.py:753-763`, `800-810`); the revision undo replaces the whole
  Mousepad draft (`writing.py:257-299`); "scratch that" removes the last phrase.
- One of the 60 runs inside the runtime: the context expiry, in `Runtime._run`'s `finally` (`runtime.py:674-683`).
  It is listed because no step's contract covers it.

## 3. The registry: proposed architecture

### 3.1 Principle

One authoritative set of action contracts, **built from what exists**: the 146 `contracts.Capability` entries stay
the runtime's actions, and the 60 acting paths outside the runtime (§2.2) get owner-action entries with the same
fields (category, tier, effects, approval, audit, rollback, reversibility). No new execution engine, no folder moves
(ADR-0003), no new dependency. Three rules:

1. **A field lands only with its runtime reader** (ADR-0001). Data that only a test reads (conformance) lives in a
   test-held table, as ADR-0001's conformance clause allows when the design says so, as this one does (§3.3).
2. **Decisions stay where they are.** `policy.gate`, the plan-time read-only check of `Runtime.spec_for`,
   `question_refusal` and `handsfree.direct` keep deciding. They read contract data only where the mapping is one to
   one: `stores` becomes the `memory` effect, and the forms and the writer read their tiers from the owner table.
3. **The data is checked against the rules; a difference is a named exception.** A conformance test compares each
   contract with the rules that decide for it and fails on any difference that is not listed by name with its reason
   (§4.4). The exceptions are inconsistencies of §5.3, kept until Ahmad decides them (§9, Q6). So C1 changes no
   decision, no spoken sentence and no wake-word rule.

Phase B unit 4 (`CapabilityManifest`, a generated and checked view of the registry, `MIGRATION_STRATEGY.md:53`) is
the catalog: C1's fields appear in the generated `docs/CAPABILITIES.md`, checked by `capability_catalog.py --check`.
No separate manifest type is added; it would have no runtime reader. One authorisation gateway (RFC-01 A2 onward),
the effect guard and lifecycle states are later work (§8).

### 3.2 The directive's `ActionContract`, field by field

| `ActionContract` field | Today (fact) | Proposal | Runtime reader |
|---|---|---|---|
| `action_id` | `Capability.name` | unchanged | – |
| `version` | `SPEC_FORMAT = 4` for every stored spec; tier and arguments are checked again before every step (`runtime.py:555-565`) | nothing now (§9, Q4): a per-action `revision` in `ActionSpec` is a `SPEC_FORMAT` bump (older stored specs are then planned again, `MIGRATION_STRATEGY.md:23`) and adds little while the tier is computed again at each step | – |
| `description` | `expects` (the postcondition sentence); the generated `docs/CAPABILITIES.md` | unchanged; no new prose field | – |
| `category` | none | `Capability.category`, one of the 14, a closed set in the new leaf module (§3.3), checked by `contract_problem` | §9, Q2: `Runtime._log` writes it into each audit record |
| `input_schema` | argument names; `registry.validate` (`registry.py:157`: names, privileged keys, forbidden characters, per-capability rules); 70 `valid` callbacks | `Capability.argspec: Mapping[str, ArgSpec]` (`kind` ∈ text / name / number / path / url / choice, `max_len`, `required`, `choices`; `ArgSpec` in the new leaf module), one family at a time | `registry.validate` |
| `output_schema` | `expects`, `verify_level`, `verify() -> (bool, str)` | unchanged: a spoken sentence and a verified postcondition | `Runtime._run` |
| `permission_tier` | `tier`, raised by `tier_of` (from the words) or bound at run time (`bind`, `bound_arguments`); two special cases in `registry.tier_for` (`registry.py:323-330`): a click's label and context, a command line's tier (`commands.tier_of`) | unchanged; no new field. A test pins the tiers each of the 17 rising capabilities reaches over golden arguments: a new tier needs a reviewed change, and no tier may fall (RFC-01's rule I-A5, extended to the registry) | `registry.tier_for` |
| `wake_word_policy` | derived by `handsfree.direct` from the planned tier, three lists (`_CLICKS`, `_CHANGES_DATA`, `_CHANGES_DATA_ACTIONS`) and `stores` | unchanged, with `stores` read as the `memory` effect; the conformance test checks the lists against the declared effects (§4.4) | `handsfree.direct` |
| `approval_required` | derived: `policy.gate` from the tier; the words from `approvals.PHRASES` | unchanged | `policy.gate` |
| `read_only_policy`, `dry_run_policy` | derived: `policy.gate(tier, stores=…)` (`runtime.py:587`) and the plan-time check of `Runtime.spec_for` (`runtime.py:293`); owner actions: `question_refusal` and their own checks | unchanged; both read the `memory` effect instead of `stores`; owner actions keep their checks (RFC-01 Q3, final) | `policy.gate`, `Runtime.spec_for`, `question_refusal` |
| `reversible`, `rollback_strategy` | none in the contract; undo commands exist (files, code changes, tabs, media, windows, volume, jobs) | `Capability.rollback: str` (the capability or command that undoes it; `""` = none) and `Capability.reversible` (yes, partial or no, declared: a read needs no undo, and "partial" cannot be derived); neither is spoken in an approval unless Ahmad says so (§9, Q3) | §9, Q2: `Runtime._log`; C3's undo later |
| `execution_timeout` | `timeout_s` | unchanged | `Runtime._run` |
| `retry_policy` | `retry_limit`; retries only for idempotent steps of tier ≤ 1 | unchanged | `Runtime._run` |
| `idempotency_policy` | `idempotent` (never at tier 3, `contract_problem`) | unchanged | `Runtime._run` |
| `verification_strategy` | `verify`, `verify_level`, `expects` | unchanged; the C0.x ratchet pins the 28 acting capabilities without an effect check | `Runtime._run` |
| `audit_policy` | `Runtime._log` for every step (a private capability keeps lengths only); hand-written records outside it | unchanged for capabilities; each owner entry names its audit writer; D1 (final) later puts every writer behind one append-only interface | `Runtime._log` |
| *(added)* `effects` | implied by `method` and `stores` | `Capability.effects: frozenset[EffectKind]`. RFC-01's eight kinds of primitive the action may use, a passing use included (`keys`, `pointer`, `type`, `clipboard`, `spawn`, `signal`, `file_write`, `cloud_send`), so that RFC-01's guard could later take the same declaration; plus `memory` (an action whose purpose is to change what Voice OS keeps about the person: exactly today's six `stores`), `settings`, `schedule` and `network` (a site reached with the person's words) (§9, Q5). `signal` is a signal to a process the action did not start: ending its own helper on a timeout is not one (as RFC-01's guard exempts `cancel.py`). A capability whose effects depend on its arguments (`page_control`, `key_action`, `press_keys`, `window_control`, `media_control`) declares the union | `Runtime._begin_step` (for `policy.gate`), `Runtime.spec_for` and `handsfree.direct` read `memory`; `Runtime._log` the rest (Q2 a); otherwise the conformance test only |

### 3.3 Owner actions: one schema, two homes

- **In `src/`:** the 10 actions that ask today (§4.5: seven actor questions, form fill and submit, the writer's
  revision), each with its tier, read where they ask: the actor's questions, the forms and the writer take their tier
  from the entry instead of a literal, and `question_refusal` keeps reading `ACTOR_QUESTIONS`. This is RFC-01's
  `OWNER_TIERS` with `rewrite_draft` added. RFC-01 blocks a code-tier request whose pair is not listed (RFC-01 §4.3
  and §7), and its unit A7 makes field dictation `("field", "dictate_text")` at tier 1, so that entry stays in the
  test-held table until A7 gives it a reader.
- **In a test-held table:** every one of the 60 paths of §2.2, with the module that acts, its category, tier,
  effects, approval ("question", "runtime" or "none"), audit writer, rollback and reversibility. A non-asking path
  gets the tier its effect would have as a capability, set in C1.3 and reviewed; a path of tier 2 or more that asks
  nothing is a named exception (the writer's revision undo, I-3). Only a test reads this table (ADR-0001's
  conformance clause).
- **What the build refuses.** The test-held table comes with a ratchet over the four C0.x site kinds: a new broker
  change, actor question, hand-written audit record or mode check outside `policy` fails the build until its path has
  an entry. About 20 of the 60 paths have none of those (the settings switches, autostart, the bridge token, timers,
  Quit, job watch, context expiry …), so a new path like them is caught only by review until RFC-01's ratchets and
  effect guard exist (its T1–T5 and unit A8). A refusal at run time is §9, Q7.

The new types (the two closed sets, `ArgSpec`, the owner entries) go into one new leaf module that imports only the
standard library, with its leaf test (ADR-0005); `contracts`, `policy` and `registry` import it. Whether that module
is RFC-01's `authz.py` (RFC-01 §4.2; unit A1 in §6 pins `OWNER_TIERS` by literal) is part of the RFC-01 amendment of
§9, Q5. `ptt.py` is at its line budget (1,943, ADR-0002): C1's edits there replace literals, net zero or fewer lines.
A tier in the owner table never falls in a commit that does not name the change (RFC-01 I-A5).

### 3.4 Where it is enforced (unchanged by C1)

C1 moves no decision. The new data is read by `Runtime._begin_step` for `policy.gate`, by `Runtime.spec_for` and by
`handsfree.direct` (the `memory` effect); by the actor's questions, the forms and the writer (the owner table's
tiers); by `registry.validate` (`argspec`); and by `Runtime._log` (category, effects, rollback, reversible, per Q2).
The conformance test reads everything and pins each named exception.

```mermaid
flowchart LR
  subgraph Registry["Registry data (C1)"]
    CAP["146 Capability contracts<br/>+ category, effects, rollback,<br/>reversible, argspec"]
    OWN["Owner table in src:<br/>the 10 asking actions"]
    CONF["Test-held table:<br/>all 60 owner paths"]
  end
  CAP --> GATE["policy.gate, Runtime.spec_for<br/>(memory effect)"]
  CAP --> VALID["registry.validate (argspec)"]
  CAP --> AUDIT["Runtime._log<br/>(category, effects, rollback)"]
  CAP --> DIRECT["handsfree.direct<br/>(memory; its lists unchanged)"]
  OWN --> QREF["actor questions,<br/>forms, writer"]
  CAP -.-> TEST["Conformance test with<br/>named exceptions (§5.3)"]
  CONF -.-> TEST
  TEST -.-> DIRECT
  GATE --> RT["Runtime step path (unchanged)"]
  QREF --> OWNERS["owner paths (unchanged)"]
```

### 3.5 The directive's safety requirements

| Requirement | Today (fact) | With C1 |
|---|---|---|
| Unknown actions are refused | an unregistered capability: refused while planning (`runtime.py:288-290`) and before a step ("I cannot do that.", `runtime.py:557-561`); an unknown actor question in restricted modes (`policy.py:86`) | unchanged at run time; a new owner path of the four C0.x kinds fails the build without an entry, others are caught by review (§3.3) |
| Every executable action has a permission tier | the 146 capabilities (`contract_problem`); outside the runtime, the 10 asking actions pass literal tiers and the other paths declare none | the asking actions read their tier from the owner table; every path has an entry with a tier in the test-held table |
| Authorisation is enforced at execution time | the tier is computed again before each step (`runtime.py:555-557`) and gated (`runtime.py:587`); a changed prepared action or preview is refused (`runtime.py:616-621`); a grant is single-use and bound to capability, argument digest and tier (`approvals.py:1-22`) | unchanged |
| Model output cannot bypass policy | tiers never come from a model (`policy.py:1`); a model's plan is a list of fixed commands, planned again and gated one by one (`ptt.py:1040-1049`); a step's own route cannot lower its tier (`registry.py:1121-1124`). But a planned or orchestrated step re-enters `Actor.accept` (`ptt.py:1377-1387`), where an actor branch can take its words outside the gate (I-9) | unchanged (acceptance 7); the model *requests* themselves are not gated: I-1, I-2 |
| Approval is tied to the exact action and target | the digest above and the bound target's identity in the prepared spec; whether every tier-3 question names action and target is D2's open check (`DECISIONS_NEEDED.md:115-121`) | unchanged; I-4 is the one mismatch found |
| Read-only and dry-run follow the RFC decisions | RFC-01 Q3 (final) for actor questions (`question_refusal`); restricted stores keep nothing on disk (`policy.persists`) | unchanged; the gaps of §5.2 are listed, each fix its own decision |
| Approval wording unchanged unless authorised | – | unchanged; undo wording only with §9, Q3 |
| Destructive operations follow approval and recovery | file moves, renames and code changes ask (tier 2) and keep a journal or snapshot for undo; tier-3 sends, submits and installs ask "approve submit"; five irreversible forgets of kept memory, and the discard of a proposed change, ask nothing (I-8) | unchanged; each action's undo recorded (Q2) |
| No action silently acquires privileges | tiers only from the registry and code; clicks and routes only raise | the tier pins of the 17 rising capabilities; the C0.x ratchets; effects declared and checked |
| Wake-word restrictions stay intact | `handsfree.direct` (415 phrases); tier 3 only with the name or the button | the 415 phrases, the 19 controls included, pinned (acceptance 3) |

## 4. Permission matrix (facts at `8fbc3bb`; C1 changes none of it)

### 4.1 Tier and mode (`policy.gate`, `policy.py:71`; the runtime's question at `runtime.py:631-644`)

| Tier (base or computed) | Ordinary | Read-only | Dry run | What grants it |
|---|---|---|---|---|
| 0 | runs | runs; blocked if it changes what Voice OS keeps (`stores`) | previewed, nothing runs | – |
| 1 | runs | blocked | previewed | – |
| 2 | asks: the preview, if any, then "Say approve to ⟨goal⟩." | blocked | previewed | "approve" or "approve step" (`approvals.PHRASES`, `approvals.py:41`), once, for the capability, argument digest and tier asked, before the deadline; or a live lease: tier 2 only, `LEASABLE` = `run_tests`, `apply_change`, `undo_change`, one project, counted uses, until its deadline or Stop |
| 3 | asks: the preview, if any, then "Say approve submit to ⟨goal⟩." | blocked | previewed | "approve submit" only, never leased; hands-free only with her name or the Talk button (§4.3) |
| ≥ 4 | blocked | blocked | blocked | nothing |

- The tier is computed again before every step (`Runtime._begin_step`, `runtime.py:555-557`) and gated
  (`runtime.py:587`), never read from a model; a prepared action or preview that changed since it was asked is
  refused (`runtime.py:616-621`). One request waits at a time; a new one supersedes it; Stop cancels it
  (`approvals.py:1-22`).
- **Actor questions** (`policy.ACTOR_QUESTIONS`, `policy.py:54`): the 5 whose approval acts by itself (`EFFECT`:
  `forget_tasks` at tier 3, `create_schedule`, `lease`, `resume_task`, `rewrite_draft` at tier 2) are refused in
  read-only and dry-run mode before they are asked; the 2 that only hand steps to the runtime (`DELEGATED`:
  `run_plan`, `resume_plan`) are asked, and each step meets the gate; a name not in the table is refused in both
  restricted modes (`question_refusal`, `policy.py:86`). In ordinary mode `question_refusal` refuses nothing.
- **Other askers** pass literal tiers to the same broker: form fill 2 and submit 3 (`forms.py`), the writer's revision
  2 (`writing.py:217-220`). RFC-01 lists these pairs as `OWNER_TIERS` (proposed, not in code).
- **Restricted modes keep nothing on disk** (`policy.persists`, `policy.py:41`): task history, context memory, the
  autopilot plan, schedules and the agent jobs board change in memory only; `AUDIT_SINKS` and the owner's named
  exceptions are still written (`policy.py:23-38`).

### 4.2 By category (registry facts)

| Category | Capabilities | Tier 0, keep nothing (read-only allows them unless the tier rises) | Ask first at base tier (2 / 3) | Tier rises at run time (base < 2) | Act without the name | No phrase acts without the name |
|---|---:|---:|---|---:|---:|---:|
| desktop-app-control | 41 | 14 | 3 / 1 | 7 | 30 | 11 |
| browser-navigation | 14 | 0 | 0 / 0 | 1 | 12 | 2 |
| browser-interaction | 4 | 2 | 0 / 1 | 0 | 2 | 2 |
| filesystem | 28 | 17 | 7 / 0 | 1 | 12 | 16 |
| clipboard | 1 | 0 | 0 / 0 | 0 | 0 | 1 |
| email-communication | 1 | 0 | 0 / 1 | 0 | 0 | 1 |
| search-information | 26 | 15 | 1 / 0 | 4 | 12 | 14 |
| persistent-memory | 8 | 2 | 0 / 0 | 0 | 2 | 6 |
| agent-orchestration | 10 | 4 | 0 / 2 | 3 | 4 | 6 |
| system-configuration | 7 | 3 | 1 / 2 | 0 | 4 | 3 |
| approval-cancellation | 3 | 1 | 0 / 0 | 0 | 0 | 3 |
| recovery-rollback | 3 | 0 | 3 / 0 | 0 | 0 | 3 |
| **all** | **146** | **58** | **15 / 7** | **16** | **78** | **68** |

### 4.3 Wake word (hands-free, `handsfree.Gate.admit`)

| Heard | Without the name | With the name, the Talk button held, or typed |
|---|---|---|
| a stop word ("stop", "cancel", "cancel everything" …) | acts | acts |
| anything while paused | only stop words; "resume" needs the name | resume and stop only |
| "approve submit" (grants tier 3) | never; while a tier-3 request waits, a hint is said once ("Say Layla, approve submit. Nothing has been sent.") | grants, but not within 2.5 s after the hint (an echo of it) |
| an answer while an approval waits ("approve", "reject", "yes", "no", the actor's own yes and no words) | taken: **tier 2 can be approved without the name** | taken |
| anything else while an approval waits | ignored ("that's all" still ends a conversation) | taken |
| words while dictating into a field, Mousepad or a page | taken (typed, unless a control or task command: §5.3, I-5) | taken |
| any words within 8 s after a named command or the name alone (follow-up) | taken | taken |
| a command, a sentence of commands or an autopilot goal within 30 s of the last (conversation) | taken | taken |
| one of the 415 fixed phrases `handsfree.direct` admits (tier ≤ 1 from the words, no click, no writing, no recipe, no data change, no tier bound at run time except keys) | acts | acts |
| anything else | ignored | acts |

19 of the 415 phrases plan no step: help, "what can i say", "help with" a topic, pause listening and the
hands-free switches (allowed without the name since #58). Pause listening and the switches change Voice OS's own
listening and write no `audit.jsonl` row; the help phrases only speak.

### 4.4 Contract data against the rules: what C1 checks (proposal)

C1 does not derive these decisions anew; it checks the contracts against the rules that make them. A conformance
test reads each capability's declared data next to the rule that decides for it, and fails on any difference that is
not a named exception:

| Rule | What it reads after C1 | What the test checks |
|---|---|---|
| `policy.gate`, `Runtime.spec_for` | the tier and the `memory` effect (today `stores`: the same six capabilities) | the C0.x gate table (48 cells) and a 146 × 4 table of today's decisions, with golden arguments for the 17 rising capabilities, both unchanged |
| `handsfree.direct` | unchanged: the planned tier, `_CLICKS`, `_CHANGES_DATA`, `_CHANGES_DATA_ACTIONS`, and `memory` for `stores` | a direct capability declares none of `memory`, `signal`, `cloud_send`; a capability the lists exclude declares one of them, is a click, or has a tier bound at run time; the 415 phrases are unchanged. `clipboard` cannot decide: most typing pastes through the clipboard and puts it back (`Desktop.paste_text`) |
| `question_refusal`, the actor's questions, the forms, the writer | the owner table's tiers; `ACTOR_QUESTIONS` | the 7 actor classes as the C0.x table pins them (`tests/test_c0_ratchets.py:504`); the forms' and the writer's tiers equal to today's literals (`forms.py:298`, `578`; `writing.py:218`), pinned by a new equality test |

Differences found so far, checked in both directions; they are the named exceptions C1.1 starts with:

- **Direct today, but may send to a cloud model:** `choose_option`, `open_best`, `find_folder`, `open_folder_for`
  (I-1).
- **Excluded today by name, with none of those effects:** `copy_selection` (it replaces the clipboard, which the
  `clipboard` kind cannot tell from a passing use), `discard_change` (drops the pending proposal and appends a
  history line, `patches.py:675-683`) and `page_control`'s `close_tab` (a per-action rule).
- **Keys:** `press_keys` and `key_action` declare `keys`. What a key does inside the app (Ctrl+C copies, Ctrl+W
  closes) is the app's doing, and their tiers come from the keys said (`_TIER_FROM_WORDS`; Ctrl+C is tier 1 outside
  VS Code and terminals, `keyactions.py:502-503`, `536`).

The context store's retention runs after every step of every capability (`Runtime._run` → `ContextStore.after` →
`sync` → `expire`, `runtime.py:682`, `contextstore.py:1107-1126`). It is housekeeping, not an effect of the step, so
`recall_context` declares no `memory`. Replacing the lists with a rule derived from effects is a later step, once Q6
has removed or accepted these exceptions.

### 4.5 Owner actions (paths outside the runtime)

| Owner (RFC-01 `Owner`) | Actions that ask today | Tier | Restricted modes today | Audit today |
|---|---|---:|---|---|
| actor | `forget_tasks` | 3 | refused before asking (`EFFECT`) | approvals trail only |
| actor | `create_schedule`, `lease`, `resume_task`, `rewrite_draft` | 2 | refused before asking (`EFFECT`) | hand-written rows or none (§2.2) |
| actor | `run_plan`, `resume_plan` | 2 | asked; each step gated (`DELEGATED`) | steps by `Runtime._log` |
| forms | `fill_form`, `submit_form` | 2, 3 | refused before asking, in their own words (`forms.py:487-493`, `572-575`), and again at the grant (`324-326`, `380-382`) | `FormSession._log` |
| writer | `replace_text` (revision) | 2 | refused before asking (`writing.py:194-196`) | `ptt.Actor._logged` |
| field, writer, page | typing dictated words | – (RFC-01 proposes `dictate_text` at 1) | own checks, some after acting (§5.2) | `ptt.Actor._logged` |
| the other 45 paths | none | none declared | §5.2 | §2.2 |

## 5. Missing contracts and authorisation inconsistencies

### 5.1 What no capability contract says today (all 146)

| `ActionContract` part | Declared today | Missing |
|---|---|---|
| category | nothing | all 146 |
| what it changes or sends (`effects`) | implied by `method` (8 values) and `stores` (6 capabilities) | all 146; `method` names one mechanism, not the effect (a `read` can press keys, §5.3 I-6) |
| reversible, rollback | nothing in the contract; undo capabilities exist (files, code changes, tabs, media, pointer, windows, volume, jobs) | all 146 |
| typed input schema | argument names (146), a `valid` callback (70), per-capability rules in `registry.validate` and `_control_arguments_ok` | a declared kind, length and choice set: all 146 |
| version | one `SPEC_FORMAT = 4` for every stored spec | per action (§9, Q4) |
| description, output, tier, timeout, retry, idempotency, verification, audit | present for all 146 (§3.2) | – |

### 5.2 Acting paths with no contract (the 60 of §2.2)

None has a contract. The 7 actor questions have a class in `ACTOR_QUESTIONS`; forms and the writer pass literal tiers
(§4.5); the other paths act with no declared tier, effect or audit rule. Gaps the pass found (cited in the inventory,
§3 there; **verified** where marked):

- **No mode check of their own:** page click and page typing (kept out of restricted modes only indirectly,
  `ptt.py:1399-1404`, `1537`); the free question answer (`ptt.py:1052-1069`); the add-on lookup while planning
  (`installcap.py:56` → `amo.py:51`).
- **The model is asked in every mode:** compose, write-into-a-field, the model plan and autopilot planning ask the
  model before any mode check (`ptt.py:914`, `941`, `1040`; `autopilot.py:596`).
- **Act before their check:** `Writer.insert` brings Mousepad to the front before its read-only refusal
  (`writing.py:115-118`, `324`); the agent dictation brings the terminal to the front first (`ptt.py:872`).
- **No `audit.jsonl` row:** 32 paths, among them task cancel and pause, every settings path, Stop, Quit, and the
  pipeline's steps 2..n, started from a background thread (`agentpipes.py:333-360`, **verified**).
- **The prototype `voice-os listen`** keeps its broker and audit in memory only (`engine.py:184-190`, `222-230`):
  the known debt D14, RFC-01 Q2 (final: give it the gateway).

### 5.3 Authorisation inconsistencies

Ordered by consequence. **Verified** = I re-checked it with a probe or a second reading of the cited lines; otherwise
as a classification pass reported it, with its citation. C1 fixes none of them, since C1 changes no decision: each
is listed by name where it bears on a rule (§4.4), with a test that pins it, until Ahmad decides it (§9, Q6).

**I-1. Data sent to cloud models at tier 0–1 with no question, some without the name (verified).**
- `choose_option` (tier 0, method `read`), `open_best` (1), `find_folder` (0) and `open_folder_for` (1) ask the
  model of the "plan" route (`choose.py:372-382`, `folderpick.py:176-178`), which `config/agent.txt` sends to
  OpenRouter, Groq and Gemini first (`route plan openrouter groq gemini …`). The person's words always go
  (`options.py:565`); the list of options goes too (`options.py:492`) when `_shares_options` allows it: a cloud
  model with `cloud_choice_text` (default no, not set in the config) or search results with `cloud_page_text` (yes)
  (`choose.py:385-393`).
- 9 fixed phrases reach them **without the name** (probe of `handsfree.direct`): "choose for me", "pick the best one
  for me", "which one should i choose", "which one is about robots", "open the one about robots", "play the one about
  robots", "where do i keep my notes", "which folder has my projects", "open the folder for my projects". Their words
  are grammar words; but with search results in front, "choose for me" said by anyone, a video included, sends the
  visible results to a cloud model.
- `summarize_page` and `summarize_it` (tier 0, method `model`) use the "summary" route (`codehelp.py:218-224`), cloud
  only in the config (`route summary openrouter groq gemini openrouter-free`), with `cloud_page_text yes`: the page's
  text goes to a cloud model with no question. Hands-free they need the name (`_CHANGES_DATA` lists them as sending
  something). The module's docstring still says "nothing leaves the computer" (`codehelp.py:11-13`).
- Contrast: the 7 routed capabilities bind the route first and become tier 2 on a cloud route, with a question that
  names the provider (`registry.py:1121-1150`); `explain_with_claude` is tier 2.

**I-2. The person's words go to the configured model chain without a question (verified in part).** The free
question answer (`ptt.py:1052-1069`), compose (`ptt.py:941`) and write-into-a-field (`ptt.py:914`) ask the chain
(verified); the model plan asks its question after the model request (`ptt.py:1031-1050`), and autopilot planning
under the default `autonomy auto` sends window titles, the window list, notes and command output and runs tier 0–1
steps unasked (`ptt.py:983-1009`, reported). `runtime.local_model` is the whole chain while `cloud_files` is yes
(`panel.py:341`, `llm.files_model`), so "local" in these names means "configured", which is cloud-first. Only the
rewrite asks before a cloud send (`rewrite.py:57-73`). This is the configured design; it is listed because no
contract says it, and the README calls an explanation local (§0).

**I-3. The same operation has different tiers on different paths (verified).**
- "click close", "click quit" and "click exit" plan as `click_control` at tier 1, in a dialog too (only a confirming
  label takes a dialog's tier, `clicks.py:237-243`), and "click save" at tier 1 outside a dialog
  (`clicks.tier_for_label`); "save the file", "press control s", "press control q", "press alt f4" and "close this
  window" are tier 2 (probe of `tier_for`). All need the name hands-free.
- `page_control` "close this tab" is tier 1 and `close_window` tier 2. Inference: on the last tab Firefox's default
  closes the window too.
- Ctrl+Z: `key_action` "undo" is tier 2 (`keyactions.py:228-230`); dictation's "scratch that" (`Writer.scratch`) and
  the field's undo press it unasked, undoing the typing they did themselves (reported).
- The writer's undo of a revision replaces the whole draft with a record of tier 2 and approval `not_required`
  (`writing.py:257-299`, `ptt.py:1908`): a tier-2 record that asked nothing (the revision it undoes was approved).
- Cancelling a schedule asks nothing (`actorschedules.py:387-399`, approval `not_required`); creating one asks.

**I-4. `propose_fix` sends the last test run's project, not the project bound and approved (verified).**
`run_propose_fix` takes the project of the last test run (`fixes.py:151-162`) and ignores its `project` argument,
which target binding resolves to the project in view (`targets.py:123-126`). Inference: after the tests of project
A, with project B in view, the step is bound and approved for B while A's files are sent (both approved projects).

**I-5. Task commands act during dictation, without the name (verified).** While dictating into a field, Mousepad or a
page, hands-free takes every word without the name (`Gate.admit`), and the actor tries its task commands before it
types (`Actor._task_command`, `ptt.py:602`, before the field at `607` and Mousepad and the page after it). Heard
during dictation, from anyone: "cancel the task" cancels the task in hand; "continue the plan" goes on with a stopped
plan, asking only when a step above tier 0 may already have run (reported); "long task …" starts one; "resume the
task", "forget my tasks" and "fix the failing tests" ask; "task history" is answered. None is typed. Only the
supervision phrases ("pause the task", "why did it fail") stand aside while dictating (`supervise.py`, `handle`).
Ahmad's rule of 2026-11-14 is that a cancel needs the name.

**I-6. Reads that act or keep (verified unless marked).**
- `list_here` (tier 0, `read`) brings the file manager to the front and may press Ctrl+L (`folderpick.py:289-303`).
- `recall_context` (tier 0, `read`) calls the context store's expiry (`remember.py:201` → `contextstore.py:1163-1174`),
  which removes items whose time is up. So does every step of every capability, after it runs (`runtime.py:682` →
  `contextstore.py:1107-1126`), in restricted modes on the in-memory copy: retention, not an effect of the action,
  and in no contract.
- Reported: `summarize_page` and `summarize_it` scroll the page and may press Ctrl+L, Ctrl+Insert and Escape around
  the clipboard (`codehelp.py:272-292`, `pagecontrol.py:1234-1279`); `read_selection`, `Writer.read_back`, the
  revision preview and `read_field` copy through the clipboard and put it back; `list_results` and
  `list_first_results` navigate, scroll or fetch while labelled `read`.

**I-7. Privacy flags differ for the same words (verified).** `read_report` is not private, so the summary it reads
aloud is written in full to `audit.jsonl` (`Runtime._log` keeps the outcome unless the capability is private,
`runtime.py:845-855`); `summarize_page` and `summarize_it` are private and leave only a length.

**I-8. Irreversible forgets ask nothing (verified).** `forget_context`, `forget_last`, `forget_project_context`,
`clear_task_context` and `correct_wrong_memory` delete kept memory (the store runs with `secure_delete`,
`contextstore.py:657`, `669`) at tier 0, and `discard_change` drops a proposed change at tier 0; none asks in
ordinary mode (they need the name hands-free, and the five forgets are blocked in read-only as `stores`). "Forget my
tasks" asks "approve submit" at tier 3 (`longtask.py:355-356`). This is today's policy; whether forgetting memory
should ask is Ahmad's call.

**I-9. A planned step can be taken by the actor outside the gate (verified in part).** The steps of a model's plan,
a long task or a sentence of several commands run as speech: the orchestrator calls `Actor._run_one` (`ptt.py:324`),
which calls `self.accept(step)` (`ptt.py:1377-1387`), the path of a spoken phrase (verified). So an actor branch that
comes before the runtime (dictation, a task command, a waiting question's answer) can take a step's words, and the
record it writes by hand counts as the step's result (reported). The orchestrator stops before a later step while
dictation is on or a question waits (`orchestrator.py:322`, `337`), so the dictation case arises mainly from a task
started during dictation (I-5's "long task …").

**Smaller items.**

| Item | Status |
|---|---|
| `run_command`: `pip list --outdated` is tier 0 (`commands.py:215`), so it asks the package index over the network, in read-only mode too; `git fetch` is tier 1 | verified (the rule lines) |
| `explain_with_claude` always uses the Claude API (`panel.py:339`), so `cloud_files no` does not stop it; it still asks every time (tier 2) | verified |
| `explain_architecture` is tier 1 on a local route (blocked in read-only) while `explain_file` and `explain_failures` are tier 0; it is marked idempotent though a cloud run sends the files again | verified (registry facts); reported |
| "explain it" (`fileagent.claim`, `fileagent.py:654`) names the project and file, which `validate` refuses (`registry.py:247-248`; probe: "bad argument"): it fails closed | verified (a defect, not a safety gap) |
| `cancel_agent_job` and `cancel_agent_pipeline` are tier 1, so blocked in read-only (Stop still ends jobs) | verified |
| Before approval, in every mode: binding an agent job or a pipeline (`bind_start`, `bind_pipeline`) runs the agent's `--version` and help (`agentjobs.exact` → `detect`, `agentjobs.py:1221`, `228`), in a dry run and in read-only mode too; a file plan's list is written to `state/` before its approval, in ordinary mode only (`fileops.py:196-209`) | verified |
| `verify_level` claims more than the check: `run_command` (exit code, `commands.py:655-673`), `open_coding_agent` for Codex and Copilot, `discard_change`, `open_again` on a file; from the desktop pass `plan_change`, `explain_project`, `search_approved_files`, `read_document`, page reload; `install_option` (tier 3) has no effect check at all | reported |
| `move_download`'s undo lives in the session only (`contextstore.py:16`), unlike the file journal of organize, move and rename | reported |
| `media_control` acts on whichever player answers | reported |
| `runtime._SPOKEN_ONLY` names `answer_question`, which is no capability (`runtime.py:917`) | reported |
| `explain_failures` says "explained from local model" on a cloud route (`codehelp.py:198`); the audit keeps only its length (private) and the step's bound route, so the audit is right | checked: not a defect in the audit |

**Totals.** The 146 capabilities lack three of the directive's parts (category, reversibility and rollback, a typed
input schema), the added `effects`, and a version per action; the 60 acting paths have no contract; 9
inconsistencies (I-1 to I-9) and 11 smaller items are reported, none fixed by C1.

## 6. Migration strategy (behaviour-preserving; one branch and one PR per step)

Each step lands with its runtime reader or, for conformance data, its test (ADR-0001), a failing-first test where it
changes a rule's input, the full suite, an independent review and Ahmad's word before merge. None changes a spoken
line, an approval sentence, a wake-word rule or a decision; each keeps or lowers the C0.x counts.

| Step | What | Reader | Proof of no behaviour change |
|---|---|---|---|
| C1.1 | the new leaf module (§3.3); `effects` on all 146, checked by `contract_problem`; `stores` replaced by the `memory` effect; the conformance test of §4.4 with its named exceptions; the tier pins of the 17 rising capabilities | `Runtime._begin_step` for `policy.gate` (`runtime.py:587`), `Runtime.spec_for` (`runtime.py:293`) and `handsfree.direct` (`handsfree.py:168`) read `memory`, as do the tests that read `stores` today (the C0.x `_acts` helper, `test_readonly_confirm_gap`, `test_handsfree`); the conformance test | the C0.x gate table (48 cells) and the 146 × 4 table unchanged; the 415 direct phrases identical; each exception pinned by name |
| C1.2 | `category`, `rollback` and `reversible` on all 146 (§9, Q2) | Q2 (a): `Runtime._log` adds them, and the effects, as keys (the audit log's rule: keys only added, never renamed, `MIGRATION_STRATEGY.md:26`); Q2 (b): test-held tables | the audit readers (`recall`, `classify`, `supervise`, "what failed") pass on a pre-C1 file and on a new one; no spoken line changes |
| C1.3 | the owner table in `src/` (the 10 asking actions) and the test-held table of the 60 paths, with its ratchet over the C0.x sites | `question_refusal`, the forms and the writer (their tiers); the ratchet test | the C0.x counts and tables unchanged; the restricted-mode suites unchanged; `ptt.py` lines not above 1,943 |
| C1.4 | `argspec`, one family per PR, files first | `registry.validate` | the golden phrases plan identically; every validation refusal unchanged |
| C1.5 | `revision`, only if Ahmad chooses Q4 (a): a `SPEC_FORMAT` bump under ADR-0009 | `ActionSpec`, the task store's resume | a test with a spec of the previous format; tasks stored before C1.5 are planned again |

## 7. Acceptance criteria for C1

1. **Complete contracts:** the 146 capabilities with `category`, `effects`, `rollback` and `reversible` set and valid
   (`contract_problem`); the 10 asking actions in the owner table; each of the 60 paths of §2.2 in the test-held
   table. A test enumerates all three and fails on a missing or malformed entry.
2. **Unknown actions refused:** an unregistered capability is refused while planning and before a step, in ordinary,
   read-only and dry-run mode (tests); a new acting path outside the runtime of the four C0.x kinds fails the build
   without an entry (the others are caught by review until RFC-01's ratchets exist, §3.3).
3. **No behaviour change:** the full suite passes; the C0.x tables (gate, actor questions, approval constants) are
   unchanged; the 415 direct phrases, the 19 controls included, are unchanged; no approval sentence changes without
   Ahmad's word.
4. **Decisions equal today's:** for every capability and the four mode combinations, with golden arguments for the
   17 rising capabilities, the decision is today's (a 146 × 4 table test); every difference between the declared
   data and a rule is a named exception with its reason (§4.4).
5. **No silent privilege:** the C0.x counts do not rise; the test-held table covers every pinned site; a rising
   capability reaches only its pinned tiers, and no tier falls without a named, reviewed change.
6. **Malformed entries refused** at import (`contract_problem`) or by tests: a duplicate name, an unknown category
   or effect, a `rollback` that names no action, a tier-3 action marked idempotent (refused today).
7. **Model output cannot bypass the registry:** a model's plan is a list of fixed commands, each planned again by the
   fixed planner and run through the runtime's gate, and a step that names its own route cannot lower its tier (the
   existing tests, named in the PR). I-9, a step taken by an actor branch, stays listed until Ahmad decides it.
8. **The directive's eleven conditions** (normal run, invalid parameters, missing permission, pending approval,
   read-only, dry run, cancellation, timeout, repeated execution, partial failure, recovery) are covered by tests for
   each migrated family, existing or new, listed in the PR; fixtures only, nothing destructive or externally visible.
9. **Documentation:** `docs/CAPABILITIES.md` (generated) shows category, effects, rollback and reversibility;
   `docs/ARCHITECTURE.md` describes the data, the conformance test and the exceptions.
10. **Evidence in each PR:** the commands, the full-suite count, the review, the exact tested commit; merged only on
    Ahmad's word.

## 8. After C1 (proposed milestones, not approved work)

The directive's C2–C5 are proposals; each needs its own design and approval.

| Milestone | Proposed content | Depends on | Needs |
|---|---|---|---|
| C1 implementation (Stage 2) | C1.1–C1.5 (§6), each its own PR | this design | Ahmad's approval and the answers of §9 |
| Safety fixes (§5.3) | each fix Ahmad chooses, in its own PR outside C1, failing test first; may land before C1.1 | Q6 | his word per item, before merge |
| C2 execution lifecycle | the directive's states mapped onto `lifecycle_states.State` (ADR-0004); RFC-01 A1–A3 if its implementation is approved | C1 | a C2 design; RFC-01 implementation approval |
| C3 recovery and persistence | `rollback` read by a spoken undo; `move_download`'s undo on the file journal; D-3 | C1.2 | a C3 design |
| C4 browser reliability | Bridge pairing, reconnection, window and tab targeting, failure handling | – | live acceptance with Ahmad |
| C5 controlled autonomous workflows | autopilot only through registered capabilities and owner actions | C1, C2 | a C5 design |
| Stability and security validation | live acceptance D-8: MIC-06 to MIC-12, safe direct and background speech with the real microphone, dictation and pending-approval isolation, the two-hour run, memory pressure; D-7 (earlyoom, needs sudo) | – | Ahmad at the machine; sudo only with his separate approval |
| Stage 5 documentation | README explain routing (§0), the `codehelp` docstring (I-1), the permission tables of the user guide | – | a docs-only PR |

## 9. Decisions for Ahmad

C1 answers no open RFC question. It needs one amendment to RFC-01 (§3.3): `EffectKind` gains four kinds, and
`OWNER_TIERS` becomes the owner table (one table: `rewrite_draft` added; `dictate_text` kept for unit A7), possibly in
the new leaf module. RFC-01 Q4, the guard's scope, is unaffected: C1's effects use RFC-01's kind names and count a
passing use, as RFC-01's guard would.

- **Q1. Approve the design?** One set of contracts: the 146 `Capability` contracts with the fields of §3.2, and owner
  entries for the 60 paths outside the runtime (the 10 that ask in `src/`, all 60 in a test-held table); no new
  engine, no folder moves; the steps of §6, each its own PR; C1 changes no decision, no spoken sentence and no
  wake-word rule. *Recommendation: approve.*
- **Q2. What reads `category`, `rollback`, `reversible` and most of `effects`?** ADR-0001 lets a field into `src/`
  only with a runtime reader. (a) `Runtime._log` adds them as keys of each audit record (the audit log's rule allows
  added keys, never renamed ones, `MIGRATION_STRATEGY.md:26`; a test feeds a pre-C1 file to `recall`, `classify`,
  `supervise` and "what failed"); (b) they stay in test-held tables that fail on a capability without an entry, and
  enter `src/` with C3's undo and a later audit change. *Recommendation: (a): the directive's category and audit
  policy get a real reader, and nothing spoken changes.*
- **Q3. Should an approval question say how to undo?** ("… You can undo it by saying …") It changes approval
  wording, which stays as it is unless you authorise it. *Recommendation: not in C1; reconsider with C3.*
- **Q4. A version per action?** (a) `revision`, recorded in the audit and in `ActionSpec` (a `SPEC_FORMAT` bump,
  so a task stored under an older contract is planned again, `MIGRATION_STRATEGY.md:23`); (b) not now: tiers and
  arguments are already checked again before every step, and `SPEC_FORMAT` stays the one version.
  *Recommendation: (b) now, (a) with C2.*
- **Q5. The effect kinds and the RFC-01 amendment:** RFC-01's eight (`keys`, `pointer`, `type`, `clipboard`, `spawn`,
  `signal`, `file_write`, `cloud_send`) plus `memory`, `settings`, `schedule` and `network`; `OWNER_TIERS` as the one
  owner table; and is the new leaf module RFC-01's `authz.py`? *Recommendation: yes to all three.*
- **Q6. The inconsistencies of §5.3:** fix each in its own safety PR, outside C1 (a behaviour change, failing test
  first, your word before merge), or keep it as a documented exception. *Recommendation:*
  - Fix first, in separate PRs that may land before C1.1: I-1 (choices and summaries that send to a cloud model:
    either ask like `ROUTED`, or at least need the name and send the option list only with `cloud_choice_text`),
    I-4 (`propose_fix` uses the bound project), I-5 (task commands during dictation need the name) and I-3's click
    labels (close, quit, exit and save at tier 2, like their keys).
  - Decide: I-8 (should forgetting memory ask?) and I-9 (should a planned step skip the actor's branches?).
  - Keep, documented: I-2, the configured behaviour, with the README corrected (Stage 5); I-6, which needs no change
    once the contracts declare the effects.
  - I-7 needs `read_report` made private, which changes what the audit keeps: only with your word.
- **Q7. Refuse unknown owner actions at run time?** Today `question_refusal` refuses an unknown name only in
  restricted modes, and the C0.x tests pin that (`tests/test_c0_ratchets.py:512`), so a refusal in ordinary mode is a
  behaviour change, and Stop, halt and Quit would have to stay exempt. *Recommendation: not in C1.* C1 refuses an
  unlisted path at build time (§3.3); a run-time default deny comes with RFC-01's gateway.
