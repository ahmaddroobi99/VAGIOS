# Phase C, C1: Action Registry — design for approval (main at `8fbc3bb`)

**Status: design, approved by Ahmad on a condition (2026-11-16, §9).** The condition: a third independent review of
the changes since the second review, before this document merges. Nothing in `src/` or `tests/` changes with it.
C1's implementation starts only after the five critical safety fixes are approved and merged (§9, Q6); each step is
its own PR, merged on Ahmad's word. Conventions as in the C0 baseline: *fact* = from a command named here or code at
the cited `file:line`; *inference* = my reading, not tested; *proposal* = what this design asks to build. Nothing here
was tried live.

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

| Class | Paths | Ask, at least in part | Registered twin | No `audit.jsonl` row for the class's effect | Examples |
|---|---:|---:|---:|---:|---|
| desktop-input | 14 | 1 | 7 | 2 | Mousepad writing (type, scratch, read back, revision apply and undo); field dictation; VS Code and terminal agent dictation; second-launch raise; the prototype's dictation |
| browser-input | 5 | 2 | 2 | 0 | page field click and typing; "apply the notes"; form fill; form submit |
| network-cloud | 7 | 3 | 1 | 6 | rewrite; compose; write into a field; free question answer; model plan; autopilot; add-on lookup while planning |
| file-write | 7 | 0 | 1 | 6 | resume draft save; autostart entries (window and CLI); window lock and log; bridge token; memory log; file-plan lists before approval |
| memory-store | 1 | 0 | 1 | 1 | the context store's write-back after every step: changed notes kept, expired items removed (runtime housekeeping, in no step's contract) |
| task-state | 7 | 3 | 0 | 7 | sentences of several commands and long tasks; resume or retry; cancel; pause; forget tasks; continue plan; start-up store maintenance |
| schedule | 4 | 1 | 0 | 1 | create, cancel, fire; in-memory timers |
| settings | 6 | 0 | 0 | 6 | spoken and window hands-free switches; voice choice; pause and resume listening; window start setting; `voice-os bridge` |
| process | 4 | 1 | 4 | 4 | Stop ending agent jobs; Quit; pipeline steps 2..n; job watch, adopt and prune |
| approval-state | 5 | 4 | 2 | 3 | revision preview; form fill preview; fix-loop lease; a question's deadline restarted after speech; the prototype's own broker |
| **all** | **60** | **15** | **18** | **36** | |

- "Ask, at least in part": the model plan asks before its steps but after the model request; autopilot asks only
  under `autonomy plan` or for a tier ≥ 2 step (the default is `auto`, `report.py:51`); the rewrite asks only on a
  cloud route; "continue the plan" asks only when a step above tier 0 may have run; pipeline steps 2..n ride on the
  pipeline's one "approve submit". The other 45 ask nothing, most by design: Stop, Quit, the window's own switches,
  timers, typing dictated words.
- 36 have no `audit.jsonl` row for the effect of their class (the model request, the change to stored tasks, plans,
  settings or processes, the approval state); the steps a path hands to the runtime are logged by `Runtime._log`
  either way and do not count. The first count, 32, applied this unevenly: it left out the fix-loop lease, the
  sentences of several commands, compose and write-into-a-field, whose model requests have no row (third review).
  Several of the 36 leave a related event in the approvals trail instead: every question asked writes one
  (`approvals.py:126`), and so do the fix-loop lease, a question's restarted deadline, and task cancel and pause when
  they refuse a waiting request; the prototype keeps an in-memory log. Most of the other 24 paths write hand-written
  records (`ptt.Actor._logged`, `FormSession._log`, the schedule rows) rather than `Runtime._log`.
- No path outside the registry opens an address or moves or deletes the person's files (the pass). What they delete
  is Voice OS's own (stored tasks, schedules, `state/autopilot.json`, job folders, expired context, its own autostart
  entry). What they replace, without asking, is text in the field or draft in use: "clear it", and a phrase after
  "select all", replace the whole field (`dictation.py:753-763`, `800-810`); the revision undo replaces the whole
  Mousepad draft (`writing.py:257-299`); "scratch that" removes the last phrase.
- One of the 60 runs inside the runtime: the context store's write-back, in `Runtime._run`'s `finally`
  (`runtime.py:674-683`; `682` → `contextstore.py:1107-1126`): the page a step opened and every note it changed are
  written through, and expired items removed. It is listed because no step's contract covers it.

## 3. The registry: proposed architecture

### 3.1 Principle

One authoritative set of action contracts, **built from what exists**: the 146 `contracts.Capability` entries stay
the runtime's actions, and the 60 acting paths outside the runtime (§2.2) get owner-action entries with the same
fields (category, tier, effects, approval, audit, rollback, reversibility). No new execution engine and no
replacement policy engine (Ahmad, 2026-11-16), no folder moves (ADR-0003), no new dependency. Three rules:

1. **A field lands only with its runtime reader** (ADR-0001). Data that only a test reads (conformance) lives in a
   test-held table, as ADR-0001's conformance clause allows when the design says so, as this one does (§3.3).
2. **Decisions stay where they are.** `policy.gate`, the plan-time read-only check of `Runtime.spec_for`,
   `question_refusal` and `handsfree.direct` keep deciding. They read contract data only where the mapping is one to
   one: `stores` becomes the `memory` effect, and the actor's questions, the forms and the writer read their tiers
   from the owner table.
3. **The data is checked against the rules; a difference is a named exception.** A conformance test compares each
   contract with the rules that decide for it and fails on any difference that is not listed by name with its reason
   (§4.4). The exceptions are inconsistencies of §5.3, plus one standing exception that none of them covers
   (`copy_selection`, §4.4), which stays until Ahmad decides it (§9). Ahmad decided to fix all nine, each in its own
   PR outside C1 (§9, Q6), the five critical ones before C1.1, so such an exception stays listed only until its fix
   merges. C1 itself
   changes one decision, which Ahmad approved (Q7): an actor question whose name is not in the owner table is refused
   in ordinary mode too. Otherwise C1 changes no decision, no spoken sentence and no wake-word rule.

Phase B unit 4 (`CapabilityManifest`, a generated and checked view of the registry, `MIGRATION_STRATEGY.md:53`) is
the catalog: C1's fields appear in the generated `docs/CAPABILITIES.md`, checked by `capability_catalog.py --check`.
No separate manifest type is added; it would have no runtime reader. The development gate runs the contract checks
(C1.5). One authorisation gateway (RFC-01 A2 onward), the effect guard and lifecycle states are later work (§8).

### 3.2 The directive's `ActionContract`, field by field

| `ActionContract` field | Today (fact) | Proposal | Runtime reader |
|---|---|---|---|
| `action_id` | `Capability.name` | unchanged | – |
| `version` | `SPEC_FORMAT = 4` for every stored spec; tier and arguments are checked again before every step (`runtime.py:555-565`) | one version for the contract schema, none per action (§9, Q4): `CONTRACT_SCHEMA` in the new leaf module, raised by every change to the contract fields or to the audit's contract keys (1 with C1.1, 2 with C1.2, 3 with C1.4); written with the contract keys of each audit record (Q2) and shown in the generated catalog. `SPEC_FORMAT` stays the version of stored specs: C1 does not change `ActionSpec` (a per-action `revision` there would be a `SPEC_FORMAT` bump, `MIGRATION_STRATEGY.md:23`) | `Runtime._log` |
| `description` | `expects` (the postcondition sentence); the generated `docs/CAPABILITIES.md` | unchanged; no new prose field | – |
| `category` | none | `Capability.category`, checked by `contract_problem`, from a closed set in the new leaf module (§3.3) that holds the 12 categories registered capabilities have; text entry and dictation, and task scheduling, which only paths outside the runtime have, stay in the test-held table until something in `src/` produces them (ADR-0001: an enum member nothing produces is not added) | `Runtime._log` writes it into each audit record (§9, Q2) |
| `input_schema` | argument names; `registry.validate` (`registry.py:157`: names, privileged keys, forbidden characters, per-capability rules); 70 `valid` callbacks | `Capability.argspec: Mapping[str, ArgSpec]` (`kind` ∈ text / name / number / path / url / choice, `max_len`, `required`, `choices`; `ArgSpec` in the new leaf module), one family at a time | `registry.validate` |
| `output_schema` | `expects`, `verify_level`, `verify() -> (bool, str)` | unchanged: a spoken sentence and a verified postcondition | `Runtime._run` |
| `permission_tier` | `tier`, raised by `tier_of` (from the words) or bound at run time (`bind`, `bound_arguments`); two special cases in `registry.tier_for` (`registry.py:323-330`): a click's label and context, a command line's tier (`commands.tier_of`) | unchanged; no new field. A test pins the tiers each of the 17 rising capabilities reaches over golden arguments: a new tier needs a reviewed change, and no tier may fall (RFC-01's rule I-A5, extended to the registry). The audit record's `tier` is the task's, at least the step's (`runtime.py:563`, `864`); C1.2 adds `step_tier`, the tier `registry.tier_for` computed for this step (`runtime.py:557`), which the gate decides with (`587`), on each record written after that computation (Q2) | `registry.tier_for`; `Runtime._log` (`step_tier`) |
| `wake_word_policy` | derived by `handsfree.direct` from the planned tier, three lists (`_CLICKS`, `_CHANGES_DATA`, `_CHANGES_DATA_ACTIONS`) and `stores` | unchanged, with `stores` read as the `memory` effect; the conformance test checks the lists against the declared effects (§4.4) | `handsfree.direct` |
| `approval_required` | derived: `policy.gate` from the tier; the words from `approvals.PHRASES` | unchanged | `policy.gate` |
| `read_only_policy`, `dry_run_policy` | derived: `policy.gate(tier, stores=…)` (`runtime.py:587`) and the plan-time check of `Runtime.spec_for` (`runtime.py:293`); owner actions: `question_refusal` and their own checks | unchanged; both read the `memory` effect instead of `stores`; owner actions keep their checks (RFC-01 Q3, final) | `policy.gate`, `Runtime.spec_for`, `question_refusal` |
| `reversible`, `rollback_strategy` | none in the contract; undo commands exist (files, code changes, tabs, media, windows, volume, jobs) | `Capability.rollback: str` (the capability or command that undoes it; `""` = none) and `Capability.reversible` (yes, partial or no; required, with no default, so an irreversible action says so, Q5; declared: a read needs no undo, and "partial" cannot be derived); neither is spoken in an approval (Q3: approval sentences stay as they are) | `Runtime._log` (Q2); C3's undo later |
| `execution_timeout` | `timeout_s` | unchanged | `Runtime._run` |
| `retry_policy` | `retry_limit`; retries only for idempotent steps of tier ≤ 1 | unchanged | `Runtime._run` |
| `idempotency_policy` | `idempotent` (never at tier 3, `contract_problem`) | unchanged | `Runtime._run` |
| `verification_strategy` | `verify`, `verify_level`, `expects` | unchanged; the C0.x ratchet pins the 28 acting capabilities without an effect check | `Runtime._run` |
| `audit_policy` | `Runtime._log` for every step (a private capability keeps lengths only); hand-written records outside it | each record `Runtime._log` writes for a registered capability's step gains the contract keys (Q2): `effects` and `contract_schema` from C1.1; `category`, `reversible`, `rollback` and `step_tier` from C1.2, `step_tier` once the step's tier is computed (`runtime.py:557`). Records with no step or with an unknown capability (`runtime.py:478`, `500`, `538`, `560`) keep today's keys. Contract data only, never the person's words or a page's text. Each owner entry names its audit writer; the owner paths' hand-written records gain the same keys with D1 (final), which puts every writer behind one append-only interface, not in C1 | `Runtime._log` |
| *(added)* `effects` | implied by `method` and `stores` | `Capability.effects: frozenset[EffectKind]`, required, with no default: an empty set states that the action only reads or computes on this machine (Q5; how the kinds cover Ahmad's seven effect classes is the table below). RFC-01's eight kind names, a passing use included (`keys`, `pointer`, `type`, `clipboard`, `spawn`, `signal`, `file_write`, `cloud_send`), plus `memory` (an action whose purpose is to change what Voice OS keeps about the person: exactly today's six `stores`) and `network` (§9, Q5). `cloud_send` and `network` are defined by what leaves the machine, whatever the means: `cloud_send` is content (the person's words, a page's text, files, results) sent to a model provider, through `CloudModel.ask`, the Claude API (`assistant.py:57-59`) or a coding agent that sends the repository to its provider; `network` is any other request that leaves the machine (an address, a search, a message, a form, an add-on store, a package index, a git remote). RFC-01's guard sees only some of these at its primitives (§4.6 there: `CloudModel.ask` for `cloud_send`; no primitive for `signal` or `network`). `signal` is a signal to a process the action did not start: ending its own helper on a timeout is not one (RFC-01's guard exempts Stop's signals by name, `cancel.py` among them). `settings` and `schedule` (Voice OS's own settings and schedules) are produced only by paths outside the runtime today, so they are kinds of the test-held table only, until something in `src/` produces them (ADR-0001). A capability whose effects depend on its arguments (`page_control`, `key_action`, `press_keys`, `window_control`, `media_control`, `run_command`) declares the union | `Runtime._log` writes them into each record of the step, from C1.1 (Q2); `Runtime._begin_step` (for `policy.gate`), `Runtime.spec_for` and `handsfree.direct` read `memory` |

Ahmad's effect classes (§9, Q5: "explicit local, external, cloud, filesystem, UI, memory and irreversible effects")
and how a contract states each:

| Effect class | Declared as |
|---|---|
| local computation | `effects` empty, stated (the field has no default): the action only reads or computes here; `spawn` when it starts a local process, `signal` when it signals one it did not start |
| UI interaction | `keys`, `pointer`, `type`, `clipboard` |
| filesystem changes | `file_write` |
| memory changes | `memory` (what Voice OS keeps about the person: today's six `stores`); `settings` and `schedule` for Voice OS's own settings and schedules (kinds of the test-held table, see `effects`) |
| cloud disclosure | `cloud_send`: content sent to a model provider by any means (the definition in `effects`), declared when the route may be a cloud one |
| external communication | `network`: any other request that leaves the machine (an address, a search, a message, a form, an add-on store, a package index, a git remote) |
| irreversible operations | not a kind: `reversible` = "no" (or "partial"), required on every contract and written into each audit record (Q2) |

Two readings in this table are mine, for Ahmad to confirm (§9, Q5): local computation as the stated empty set rather
than a kind, and irreversibility as the required `reversible` field rather than a kind (an action can mix effects that
can and cannot be undone, and a kind would repeat the field).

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
  change, actor question, hand-written audit record or mode check outside `policy` fails the build until its path has an
  entry. The ratchet counts sites per function (`tests/test_c0_ratchets.py:305-311`), and about 26 of the 60 paths add
  no site of those kinds: about 21 have none (the settings switches, autostart, the bridge token, timers, Quit, job
  watch, the context write-back …), and at least 5 more act only through the shared `ptt.Actor._logged` (`ptt.py:1900`:
  field dictation's typing, editing and reading, page click and page typing). C1.3 therefore also brings RFC-01's T5
  forward (RFC-01 §7): pinned lists of the modules that call a `Desktop` effect method or import `subprocess`, so a new
  module that presses keys, clicks, types or starts a process fails the build; one that acts only through the network, a
  model request or a file write does not. A new path inside a listed module is still caught only by review until
  RFC-01's ratchets and effect guard exist (its T1–T5 and unit A8).
- **What fails closed at run time (§9, Q7).** A registered capability already does: an unknown name is refused
  while planning and before a step, in every mode, and arguments that fail `registry.validate` are refused (§3.5;
  `argspec` makes that check typed, C1.4). C1.3 does the same for the owner actions in `src/`: each looks its pair up
  in the owner table where it asks, and a pair that is not listed is refused in every mode, before anything is asked
  or done, with the runtime's existing "I cannot do that." So `question_refusal` refuses an unknown name in ordinary
  mode too. In read-only and dry-run mode the mode refusal keeps its place and its words (`policy.py:88-92`), so of
  the cells `tests/test_c0_ratchets.py:512` pins, only the ordinary-mode cell of the unknown name changes. Every name
  that reaches the lookup is a literal in the code, so the refusal guards against a code change that forgets the
  table; spoken words cannot reach it. Stop, halt and Quit are not owner questions and are never refused. The other
  owner paths are code, not names chosen at run time, so a run-time check would have nothing to look up; they are
  covered at build time as above, until RFC-01's gateway denies by default (A2).

The new types (the two closed sets, `ArgSpec`, `CONTRACT_SCHEMA`, the owner entries) go into one new leaf module that
imports only the standard library, with its leaf test (ADR-0005); `contracts`, `policy` and `registry` import it.
That module is RFC-01's `authz.py` (§9, Q5; RFC-01 §11): C1.1 creates it, and RFC-01's unit A1 later adds the
gateway's types and pins the owner table by literal (RFC-01 §6). `ptt.py` is at its line budget (1,943, ADR-0002):
C1's edits there replace literals, net zero or fewer lines.
A tier in the owner table never falls in a commit that does not name the change (RFC-01 I-A5).

### 3.4 Where it is enforced (no decision moves)

C1 moves no decision. The new data is read by `Runtime._begin_step` for `policy.gate`, by `Runtime.spec_for` and by
`handsfree.direct` (the `memory` effect); by the actor's questions, the forms and the writer (the owner table's
tiers; a pair not listed is refused, Q7); by `registry.validate` (`argspec`); and by `Runtime._log` (the contract
keys of Q2: category, effects, rollback, reversible, `step_tier`, `contract_schema`). The conformance test reads
everything and pins each named exception; the development gate runs it (C1.5).

```mermaid
flowchart LR
  subgraph Registry["Registry data (C1)"]
    CAP["146 Capability contracts<br/>+ category, effects, rollback,<br/>reversible, argspec"]
    OWN["Owner table in src:<br/>the 10 asking actions"]
    CONF["Test-held table:<br/>all 60 owner paths"]
  end
  CAP --> GATE["policy.gate, Runtime.spec_for<br/>(memory effect)"]
  CAP --> VALID["registry.validate (argspec)"]
  CAP --> AUDIT["Runtime._log<br/>(contract keys, Q2)"]
  CAP --> DIRECT["handsfree.direct<br/>(memory; its lists unchanged)"]
  OWN --> QREF["actor questions, forms, writer<br/>(unlisted pair refused, Q7)"]
  CAP -.-> TEST["Conformance test with<br/>named exceptions (§5.3)"]
  CONF -.-> TEST
  TEST -.-> DIRECT
  DEVGATE["scripts/gate.py<br/>(contract check, C1.5)"] -.-> TEST
  GATE --> RT["Runtime step path (unchanged)"]
  QREF --> OWNERS["owner paths (unchanged)"]
```

### 3.5 The directive's safety requirements

| Requirement | Today (fact) | With C1 |
|---|---|---|
| Unknown actions are refused | an unregistered capability: refused while planning (`runtime.py:288-290`) and before a step ("I cannot do that.", `runtime.py:557-561`); an unknown actor question in restricted modes (`policy.py:86`) | capabilities unchanged (refused in every mode); an asking owner action whose pair is not in the owner table is refused in every mode (Q7); a new owner path of the four C0.x kinds fails the build without an entry, others are caught by review (§3.3) |
| Every executable action has a permission tier | the 146 capabilities (`contract_problem`); outside the runtime, the 10 asking actions pass literal tiers and the other paths declare none | the asking actions read their tier from the owner table; every path has an entry with a tier in the test-held table |
| Authorisation is enforced at execution time | the tier is computed again before each step (`runtime.py:555-557`) and gated (`runtime.py:587`); a changed prepared action or preview is refused (`runtime.py:616-621`); a grant is single-use and bound to capability, argument digest and tier (`approvals.py:1-22`) | unchanged |
| Model output cannot bypass policy | tiers never come from a model (`policy.py:1`); a model's plan is a list of fixed commands, planned again and gated one by one (`ptt.py:1040-1049`); a step's own route cannot lower its tier (`registry.py:1121-1124`). But a planned or orchestrated step re-enters `Actor.accept` (`ptt.py:1377-1387`), where an actor branch can take its words outside the gate (I-9) | unchanged by C1 (acceptance 7); I-9's fix comes before C1.1, and the model *requests* themselves, which are not gated, are I-1 (before C1.1) and I-2 (§9, Q6) |
| Approval is tied to the exact action and target | the digest above and the bound target's identity in the prepared spec; whether every tier-3 question names action and target is D2's open check (`DECISIONS_NEEDED.md:115-121`) | unchanged; I-4 is the one mismatch found |
| Read-only and dry-run follow the RFC decisions | RFC-01 Q3 (final) for actor questions (`question_refusal`); restricted stores keep nothing on disk (`policy.persists`) | unchanged; the gaps of §5.2 are listed, each fix its own decision |
| Approval wording unchanged unless authorised | – | unchanged; no undo wording (§9, Q3) |
| Destructive operations follow approval and recovery | file moves, renames and code changes ask (tier 2) and keep a journal or snapshot for undo; tier-3 sends, submits and installs ask "approve submit"; five irreversible forgets of kept memory, and the discard of a proposed change, ask nothing (I-8) | unchanged by C1; each action's undo and reversibility recorded (Q2); I-8's fix requires explicit approval for them (§9, Q6) |
| No action silently acquires privileges | tiers only from the registry and code; clicks and routes only raise | the tier pins of the 17 rising capabilities; the C0.x ratchets; effects declared and checked |
| Wake-word restrictions stay intact | `handsfree.direct` (415 phrases); tier 3 only with the name or the button | the 415 phrases, the 19 controls included, pinned (acceptance 3) |

## 4. Permission matrix (facts at `8fbc3bb`; C1 changes none of it but Q7's refusal of an unlisted owner action, §3.3)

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
| `question_refusal`, the actor's questions, the forms, the writer | the owner table's tiers; `ACTOR_QUESTIONS` | the 7 actor classes as the C0.x table pins them (`tests/test_c0_ratchets.py:504`); the actor questions', the forms' and the writer's tiers equal to today's literals (`ptt.py:1190`, 2 by default; `longtask.py:356`, 3; `forms.py:298`, `578`; `writing.py:218`), pinned by a new equality test, since the C0.x test pins the actor questions' classes only |

Differences found so far, checked in both directions. C1.1 starts with those that no fix merged before it has
removed (§9, Q6: I-1's fix comes first, so its four are expected to go); its PR lists the ones left:

- **Direct today, but may send to a cloud model:** `choose_option`, `open_best`, `find_folder`, `open_folder_for`
  (I-1).
- **Excluded today by name, with none of those effects:** `copy_selection` (it replaces the clipboard, which the
  `clipboard` kind cannot tell from a passing use; a standing exception that none of the nine findings covers, §9),
  `discard_change` (drops the pending proposal and appends a history line, `patches.py:675-683`) and `page_control`'s
  `close_tab` (a per-action rule).
- **Keys:** `press_keys` and `key_action` declare `keys`. What a key does inside the app (Ctrl+C copies, Ctrl+W
  closes) is the app's doing, and their tiers come from the keys said (`_TIER_FROM_WORDS`; Ctrl+C is tier 1 outside
  VS Code and terminals, `keyactions.py:502-503`, `536`).

After every step of every capability the context store writes through the page the step opened and every note it
changed, and removes expired items (`Runtime._run` → `ContextStore.after` → `sync` → `expire`, `runtime.py:682`,
`contextstore.py:1107-1126`). That is the runtime's housekeeping, not an effect a capability declares, so
`recall_context` declares no `memory`. Replacing the lists with a rule derived from effects is a later step, once the
fixes of Q6 have removed these exceptions and Ahmad has decided `copy_selection`.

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
| version | one `SPEC_FORMAT = 4` for every stored spec | a version of the contract schema (§9, Q4: none per action) |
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
- **No `audit.jsonl` row:** 36 paths (the rule of §2.2), among them task cancel and pause, every settings path, Stop,
  Quit, and the pipeline's steps 2..n, started from a background thread (`agentpipes.py:333-360`, **verified**).
- **The prototype `voice-os listen`** keeps its broker and audit in memory only (`engine.py:184-190`, `222-230`):
  the known debt D14, RFC-01 Q2 (final: give it the gateway).

### 5.3 Authorisation inconsistencies

Ordered by consequence. **Verified** = I re-checked it with a probe or a second reading of the cited lines; otherwise
as a classification pass reported it, with its citation. C1 fixes none of them. Ahmad decided to fix all nine, each
in its own reviewed PR outside C1, the five critical ones before C1.1 (§9, Q6, with the order and his requirement for
each); until its fix merges, each is listed by name where it bears on a rule (§4.4), with a test that pins it.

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
contract says it, and the README calls an explanation local (§0). Ahmad's decision (Q6): make remote processing
visible and policy-controlled.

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
tasks" asks "approve submit" at tier 3 (`longtask.py:355-356`). This is today's policy; Ahmad's decision (Q6):
require explicit approval.

**I-9. A planned step can be taken by the actor outside the gate (verified in part).** The steps of a model's plan,
a long task or a sentence of several commands run as speech: the orchestrator calls `Actor._run_one` (`ptt.py:324`),
which calls `self.accept(step)` (`ptt.py:1377-1387`), the path of a spoken phrase (verified); only a step that starts
with "run command" goes straight to the runtime (`ptt.py:1382-1384`). `Runtime.spec_for` says as much: the actor's
own phrases get no spec and "are checked when they run" (`runtime.py:268-270`). So an actor branch that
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
input schema), the added `effects`, and a schema version (Q4); the 60 acting paths have no contract; 9
inconsistencies (I-1 to I-9) and 11 smaller items are reported. C1 fixes none of them: the nine are fixed in their
own PRs (Q6); the smaller items are not among them and stay reported until Ahmad decides each (§9).

## 6. Migration strategy (behaviour-preserving; one branch and one PR per step)

The five critical safety fixes come first (§9, Q6); C1.1 starts after they merge. Each step lands with its runtime
reader or, for conformance data, its test (ADR-0001), a failing-first test where it changes a rule's input, the full
suite, an independent review and Ahmad's word before merge. None changes a spoken line, an approval sentence, a
wake-word rule or a decision, except C1.3's refusal of an unknown owner action in ordinary mode, which Ahmad approved
(Q7); each keeps or lowers the C0.x counts. The counts in this document are at `8fbc3bb`: a fix merged before a step
changes them (I-1's fix may change the direct phrases, for one), so "today" in §4.4 and §7 means the commit the step
starts from, and its PR states the counts it starts from.

| Step | What | Reader | Proof of no behaviour change |
|---|---|---|---|
| C1.1 | the new leaf module (§3.3) with `EffectKind` (the kinds the 146 produce) and `CONTRACT_SCHEMA` 1; `effects` on all 146, checked by `contract_problem`; `stores` replaced by the `memory` effect; the conformance test of §4.4 with its named exceptions; the tier pins of the 17 rising capabilities | `Runtime._log` writes `effects` and `contract_schema` into each record of a registered capability's step, so every kind has a runtime reader from the start; `Runtime._begin_step` for `policy.gate` (`runtime.py:587`), `Runtime.spec_for` (`runtime.py:293`) and `handsfree.direct` (`handsfree.py:168`) read `memory`, as do the tests that read `stores` today (the C0.x `_acts` helper, `test_readonly_confirm_gap`, `test_handsfree`); the conformance test | the C0.x gate table (48 cells) and the 146 × 4 table unchanged; the 415 direct phrases identical; each exception pinned by name; the audit readers (`recall`, `classify`, `supervise`, "what failed") pass on a pre-C1 file and on a new one, and the new keys hold contract data only, never the person's words |
| C1.2 | `category`, `rollback` and `reversible` (required, Q5) on all 146; `CONTRACT_SCHEMA` 2 (Q4) | `Runtime._log` adds them and `step_tier` as keys of each record of a registered capability's step (Q2; the audit log's rule: keys only added, never renamed, `MIGRATION_STRATEGY.md:26`); the conformance test | the audit readers (`recall`, `classify`, `supervise`, "what failed") pass on a pre-C1 file and on a new one; no new key holds the person's words; no spoken line changes |
| C1.3 | the owner table in `src/` (the 10 asking actions), looked up where they ask, failing closed (Q7); the test-held table of the 60 paths, with its ratchet over the C0.x sites; RFC-01's T5 ratchet (§3.3) | `question_refusal`, the forms and the writer (their tiers; an unlisted pair refused); the ratchet test | the C0.x counts and tables unchanged, except the unknown name of `tests/test_c0_ratchets.py:512`, now refused in ordinary mode too (Q7; a failing test first); the restricted-mode suites unchanged; `ptt.py` lines not above 1,943 |
| C1.4 | `argspec`, one family per PR, files first; `CONTRACT_SCHEMA` 3 with the first | `registry.validate` | the golden phrases plan identically; every validation refusal unchanged |
| C1.5 | the development gate checks the contracts: a `contracts` check in `voice_os.devgate` runs the conformance test, the owner-table and T5 ratchets and the audit-key test on every gate run, next to its catalog check. It is the first pytest the default gate runs (today: every check but pytest, `scripts/gate.py:3`, `devgate.py:42-43`), and the gate's docstring says so; `docs/ARCHITECTURE.md` and the permission tables of `docs/USER_GUIDE.md` describe the contracts and the named exceptions (acceptance 11). The earlier C1.5, a per-action `revision`, is dropped (Q4) | `voice_os.devgate` (`scripts/gate.py`) | no runtime file changes; in a scratch copy, the gate fails on a capability without a field, on a new site of the four C0.x kinds or a new module that presses keys, clicks, types or starts a process without an entry, and on a registered step's record without a contract key |

## 7. Acceptance criteria for C1

1. **Complete contracts:** the 146 capabilities with `category`, `effects`, `rollback` and `reversible` set and valid
   (`contract_problem`); the 10 asking actions in the owner table; each of the 60 paths of §2.2 in the test-held
   table: 206 action locations in all. A test enumerates all three and fails on a missing or malformed entry.
2. **Unknown actions refused, at build time and at run time (Q7):** an unregistered capability is refused while planning
   and before a step, in ordinary, read-only and dry-run mode (tests); an owner action whose pair is not in the owner
   table is refused in every mode before anything is asked or done, and Stop, halt and Quit are never refused (tests);
   arguments that fail `registry.validate` are refused; a new acting path outside the runtime of the four C0.x kinds, or
   a new module that presses keys, clicks, types or starts a process (T5), fails the build without an entry (the others
   are caught by review until RFC-01's ratchets exist, §3.3).
3. **No behaviour change but the approved one:** the full suite passes; the C0.x tables (gate, actor questions,
   approval constants) are unchanged, except the unknown actor question in ordinary mode (Q7); the direct phrases
   (415 at `8fbc3bb`), the 19 controls included, are unchanged; no approval sentence changes (Q3).
4. **Decisions equal today's:** for every capability and the four mode combinations, with golden arguments for the
   17 rising capabilities, the decision is today's (a 146 × 4 table test); every difference between the declared
   data and a rule is a named exception with its reason (§4.4).
5. **No silent privilege:** the C0.x counts do not rise; the test-held table covers every pinned site; a rising
   capability reaches only its pinned tiers, and no tier falls without a named, reviewed change.
6. **Malformed entries refused** at import (`contract_problem`) or by tests: a duplicate name, an unknown category
   or effect, a `rollback` that names no action, a tier-3 action marked idempotent (refused today).
7. **Model output cannot bypass the registry:** a model's plan is a list of fixed commands, each planned again by the
   fixed planner and run through the runtime's gate, and a step that names its own route cannot lower its tier (the
   existing tests, named in the PR). I-9, a step taken by an actor branch, is fixed and tested in its own PR before
   C1.1 (Q6).
8. **The directive's eleven conditions** (normal run, invalid parameters, missing permission, pending approval,
   read-only, dry run, cancellation, timeout, repeated execution, partial failure, recovery) are covered by tests for
   each migrated family, existing or new, listed in the PR; fixtures only, nothing destructive or externally visible.
9. **Audit metadata (Q2, Q4):** every record `Runtime._log` writes for a registered capability's step carries
   `effects`, `contract_schema`, `category`, `reversible` and `rollback`, and `step_tier` once the step's tier is
   computed; records with no step or an unknown capability keep today's keys; no new key holds the person's words or
   a page's text; `recall`, `classify`, `supervise` and "what failed" read a pre-C1 file and a new one alike (tests).
10. **The gate checks the contracts (C1.5):** `scripts/gate.py` fails when a capability lacks a field, a site of the
    four C0.x kinds or a new module that presses keys, clicks, types or starts a process has no entry, a difference
    between data and rule is not a named exception, or a registered step's record lacks a contract key (Ahmad's "audit
    metadata").
11. **Documentation:** `docs/CAPABILITIES.md` (generated) shows category, effects, rollback, reversibility and the
    schema version; `docs/ARCHITECTURE.md` describes the data, the conformance test and the exceptions.
12. **Evidence in each PR:** the commands, the full-suite count, the review, the exact tested commit; merged only on
    Ahmad's word.

## 8. After C1 (proposed milestones, not approved work)

The directive's C2–C5 are proposals; each needs its own design and approval.

| Milestone | Proposed content | Depends on | Needs |
|---|---|---|---|
| Safety fixes (§5.3) | all nine (Q6), each in its own PR outside C1: first I-1, I-4, I-5, I-9, then I-3, all before C1.1; then I-8, I-2, I-6, I-7 | Q6 (decided) | before the code of each: its old behaviour, proposed behaviour and regression tests written down; a failing test first; an independent review; Ahmad's word before merge |
| C1 implementation (Stage 2) | C1.1–C1.5 (§6), each its own PR | this design (approved on a condition, Q1) and the five critical fixes merged | Ahmad's word on each step |
| C2 execution lifecycle | the directive's states mapped onto `lifecycle_states.State` (ADR-0004); RFC-01 A1–A3 if its implementation is approved; a per-action version reconsidered (Q4) | C1 | a C2 design; RFC-01 implementation approval |
| C3 recovery and persistence | `rollback` read by a spoken undo; `move_download`'s undo on the file journal; D-3 | C1.2 | a C3 design |
| C4 browser reliability | Bridge pairing, reconnection, window and tab targeting, failure handling | – | live acceptance with Ahmad |
| C5 controlled autonomous workflows | autopilot only through registered capabilities and owner actions | C1, C2 | a C5 design |
| Stability and security validation | live acceptance D-8: MIC-06 to MIC-12, safe direct and background speech with the real microphone, dictation and pending-approval isolation, the two-hour run, memory pressure; D-7 (earlyoom, needs sudo) | – | Ahmad at the machine; sudo only with his separate approval |
| Stage 5 documentation | README explain routing (§0), the `codehelp` docstring (I-1), the permission tables of the user guide | – | a docs-only PR |

## 9. Decisions (Ahmad, 2026-11-16)

Ahmad answered the seven questions on 2026-11-16 ("Voice OS — Stage 1 Approval and C1 Execution Directive"). The
questions as first asked, with their options and recommendations, are in this file at `f7c8a31`. Each row gives his
answer in his words and what it changes in this design; where applying it took a reading of mine, the row says so,
for him to confirm. He added: "Do not introduce a replacement policy engine during C1" (§3.1).

| Q | Asked | Ahmad's answer | What it changes here |
|---|---|---|---|
| Q1 | Approve the design (§3, the steps of §6)? | "Approve conditionally": "Require a third independent review of the latest fixes before merging." | the status line; the third review covered every change since the second (this batch's log); merged only on his word |
| Q2 | What reads `category`, `rollback`, `reversible` and most of `effects`: (a) `Runtime._log`, (b) test-held tables? | "Audit log + validation tooling": "Record category, effects, reversibility and applicable authorization tier." | (a), for every record of a registered capability's step, plus `step_tier`, the tier the step's decision used (§3.2); the validation tooling is `contract_problem`, the conformance test and the gate's contract check (C1.5); acceptance 9 and 10. The records of paths outside the runtime gain the keys with D1, not in C1 (below) |
| Q3 | Should an approval question say how to undo? | "No change": "Preserve existing approval sentences." | none: no approval sentence changes |
| Q4 | A version per action? | "Not yet": "Use schema-level versioning initially." | `CONTRACT_SCHEMA` (§3.2, `version`), raised by C1.1, C1.2 and C1.4 and written into each audit record; the earlier C1.5, a per-action `revision`, is dropped, and C1.5 is now the gate's contract check |
| Q5 | The effect kinds, `OWNER_TIERS` as the one owner table, and the new leaf module as RFC-01's `authz.py`? | "Approve with amendment": "Define explicit local, external, cloud, filesystem, UI, memory and irreversible effects." "Complete the RFC-01 amendment before implementation depends on it." | `effects` and `reversible` required, with no default; the table after §3.2 maps the seven classes; `cloud_send` and `network` defined by what leaves the machine; the amendment is RFC-01 §11, merged with this document. My readings: local computation is the stated empty set and irreversibility the `reversible` field, neither a kind; `settings` and `schedule` stay in the test-held table until something in `src/` produces them (ADR-0001) |
| Q6 | Fix the inconsistencies of §5.3, each in its own PR, or keep them as documented exceptions? | "Fix all nine, prioritized": "Address the highest-risk authorization gaps first." "Remediate all nine identified authorization inconsistencies using separately reviewed changes." | the order below; C1.1 starts after the five critical fixes; each fix removes its named exception (§4.4) |
| Q7 | Refuse unknown owner actions at run time? | "Reject at build time": "Also fail closed at runtime if an unknown action is encountered." | §3.3: the owner-table lookup fails closed in every mode (C1.3), a behaviour change for unknown names in ordinary mode only; RFC-01's T5 ratchet brought forward for the build; acceptance 2. My reading: an unknown action is a name in neither the registry nor the owner table. Words that match no command are not refused by this: they go to the question answer or the model plan (I-2, a fix decided), and each line of a plan is planned again and refused when unknown (§3.5). The build-time net sees the four C0.x site kinds and, with T5, a new module that presses keys, clicks, types or starts a process; a new path inside a listed module, or a module that acts only through the network, a model request or a file write, is caught only by review (§3.3) |

**The fixes (Q6).** Each is its own PR outside C1. Before its code, the PR states the old behaviour, the proposed
behaviour and the regression tests (Ahmad: "For changes affecting user-visible authorization behavior, document the
old behavior, proposed behavior and regression coverage before implementation"). Then come a failing test, an
independent review and his word before merge. Wake-word and approval behaviour stay as they are except where the
approved fix itself requires a change. A fix that changes what is heard or said lists the live checks it needs; they
stay pending until Ahmad runs or authorises them ("Never assume a regression test is sufficient evidence of live
microphone behavior"), and whether such a fix may merge before they run is his call at its merge gate.

| Order | Ahmad's priority | Finding (§5.3) | Ahmad's requirement | When |
|---:|---|---|---|---|
| 1 | P0 | I-1: data sent to cloud models at tier 0–1 | "Require authorization before transmitting user or page content" | before C1.1 |
| 2 | P0 | I-4: `propose_fix` sends the last test run's project | "Bind execution to the exact approved project" | before C1.1 |
| 3 | P0 | I-5: task commands act during dictation | "Ensure dictated content cannot unexpectedly execute commands" | before C1.1 |
| 4 | P0 | I-9: a planned step taken by the actor outside the gate | "Enforce the authorization gate on every execution path" | before C1.1 |
| 5 | P1 | I-3: the same operation at different tiers | "Normalize equivalent UI and keyboard operations" | before C1.1 (his critical sequence) |
| 6 | P1 | I-8: irreversible forgets ask nothing | "Require explicit authorization" | after the five |
| 7 | P1 | I-2: the person's words go to the configured chain | "Make remote processing visible and policy-controlled" | after the five |
| 8 | P1 | I-6: reads that act or keep | "Classify and govern actual effects" | after the five; it needs C1.1's declared effects |
| 9 | P1 | I-7: privacy flags differ for the same words | "Apply appropriate minimization and retention controls" | after the five |

**Still open after these answers:**

- **I-9's scope, for Ahmad.** His requirement, "Enforce the authorization gate on every execution path", is broader
  than the finding, which is about planned steps re-entering the actor's branches. My reading: the I-9 fix makes
  every planned step go through the runtime's gate, before C1.1. One gate for all 60 paths is RFC-01's gateway
  (A2–A10), whose implementation he has not approved. If he means that, RFC-01's implementation needs his approval.
- **How I-1 asks.** The fix's exact behaviour (what is asked, in which words, when) is set in its own PR, before any
  code. Saying the name is not authorization: typed and push-to-talk commands never need it, and a named command
  runs at once. So the choice is how the authorization is given:
  - (a) each time, as the routed capabilities do: tier 2 on a cloud route, with a question that names the provider;
  - (b) an explicit standing consent that the person turns on; today's `cloud_page_text` ships as yes (RFC-03 Q3), and
    the person's words go regardless of it;
  - (c) no cloud model for these at all.

  My recommendation is (a). The same choice applies to I-2's free question answer.
- **The 11 smaller items of §5.3** are not among the nine. Each stays reported until Ahmad decides it, and so does
  the standing exception `copy_selection` (§4.4).
- **When the four later fixes land** relative to C1.1–C1.5. I-6 needs C1.1's declared effects.
- **Q2 for the paths outside the runtime.** Their hand-written records gain the contract keys with D1's one audit
  interface, not in C1. The 36 paths with no record for their own effect get none in C1 (§2.2, §5.2).
- **D2's open question**, whether the spoken words must name a tier-3 action, is not touched by these answers.

**The RFC-01 amendment (Q5)** is RFC-01 §11, merged with this document.
- `EffectKind` gains `memory` and `network` in `src/`. `settings` and `schedule` are used only by C1's test-held table
  until something in `src/` produces them.
- `cloud_send` and `network` are defined by what leaves the machine. The guard still sees only its primitives.
- The seven classes map as in the table after §3.2.
- `OWNER_TIERS` becomes the one owner table: `("actor", "rewrite_draft"): 2` is added, and
  `("field", "dictate_text"): 1` is kept for unit A7. From C1.3, a pair that is not listed is refused in every mode
  (Q7).
- `authz.py` is C1's leaf module. C1 creates it, and A1 adds `Verdict` and `verdict_for`. The request and grant types
  are not part of C1: they land with the gateway's units, A2 and A3, where their first runtime caller is.
- RFC-01 Q4, the guard's scope, is unaffected.
