# AIOS General OS — RC1 release-readiness report

**For:** Ahmad, to decide what happens to the branch. **Branch:** `feat/aios-general-os` (base main `4cb28e9`; nothing
pushed or merged). **Refactor:** a separate branch, `refactor/aios-packages`, reported on its own (§7).

**Verdict: not ready to release.** Every automated gate is green and the independent review has approved, with its
conditions met. The mandatory human acceptance (§5) has not been run, and RC1 is not ready until it passes.
Nothing here was tested live.

## 1. What RC1 contains

| Area | What it does now | Where |
|---|---|---|
| Voice to action, effect model (C1.1, C1.2, C1.3, C1.5) | Each of the 160 capabilities declares its effects, category, reversibility and the action that undoes it. These go into every audit record of its step. An owner action missing from the owner table is refused in every mode. The development gate checks the contracts. | `voice_os.authz`, `contracts.Capability`, `runtime._log`, `devgate` `contracts` check |
| Critical safety fixes | I-4: a fix proposal is bound to its project. I-5: task commands typed while dictating are written as words, not run. I-9: every planned step goes through the runtime's gate. I-3: equivalent operations get equal tiers, none lowered. Plus the review's pre-existing hands-free hole, now closed. | `docs/gios/phase-c/I{4,5,9,3}_*.md` |
| Console | A local web console that only reads: a live voice → action → effect log, a dashboard, and the capability catalogue with effects. It is reached only from this computer, needs a token, answers only GET requests, has a strict content policy, and is opened through a private launch file. | `voice-os console`; "open the console" |
| System Design Studio | Imports any project inside your home folder. Draws its architecture, dependency, class and sequence diagrams for each git version, and shows what changed between versions. Reads git through the hardened reader. | `voice-os studio`; console → Studio |
| Theater | One hour at a fictional company's desk, as a coding, general or staff agent, generated from a Studio version. Shows that version's real files, folders, browser tabs, editor, extensions, settings, terminal and chat, inside a 20-quarter lifecycle labelled as a projection. Each episode is kept as a memory you can replay. | `voice-os theater`; Studio → "Watch this version" |
| Editor extensions | Lists your extensions; describes each one's properties, settings and commands; opens an extension's page or the settings editor. Changes an editor setting only with "approve", only for safe settings, never for coding agents' or AI extensions' settings, and can undo the change. | "list my editor extensions", "set editor setting …" |
| Desktop settings | Reads any desktop setting. Changes one from a 21-setting allow-list (appearance, keyboard, display power, notifications) only with "approve", and reads it back. Can undo the change. | "what is my icon theme", "turn on do not disturb" |
| One master document | Every document summarised in one place, with each requirement's status and the work breakdown. | [docs/AIOS_MASTER.md](../AIOS_MASTER.md) |

## 2. Capability matrix (from the registry at `c58b4c8`)

160 capabilities (159 in the registry, plus the add-on install), 84 of them in 23 packs.

| Tier | Count | Asks |
|---:|---:|---|
| 0 | 71 | nothing (reads) |
| 1 | 63 | nothing; reversible actions |
| 2 | 19 | "approve" |
| 3 | 7 | "approve submit", with her name or the button in hands-free |

22 capabilities raise their tier at run time depending on their arguments (`tier_of`; for example closing a tab is
tier 2). 46 keep their replies private in the audit log. Hands-free acts on 429 phrases without her name, all below
tier 3.

| Category | Tier 0 | Tier 1 | Tier 2 | Tier 3 | Total |
|---|---:|---:|---:|---:|---:|
| desktop-app-control | 14 | 26 | 3 | 1 | 44 |
| search-information | 18 | 10 | 1 | – | 29 |
| filesystem | 17 | 4 | 7 | – | 28 |
| browser-navigation | – | 14 | – | – | 14 |
| system-configuration | 7 | 1 | 3 | 2 | 13 |
| agent-orchestration | 4 | 4 | – | 2 | 10 |
| persistent-memory | 8 | – | – | – | 8 |
| recovery-rollback | – | – | 5 | – | 5 |
| browser-interaction | 2 | 1 | – | 1 | 4 |
| approval-cancellation | 1 | 2 | – | – | 3 |
| clipboard | – | 1 | – | – | 1 |
| email-communication | – | – | – | 1 | 1 |

**Effects declared:** pointer 60 · spawn 42 · keys 31 · network 29 · file_write 25 · cloud_send 17 · clipboard 13 ·
type 8 · memory 6 · signal 5. 51 capabilities have no effect (they only read or compute).

| Reversible | Count |
|---|---:|
| yes | 109 |
| partial | 32 |
| no | 19 |

54 capabilities name the action that undoes them.

| Verified by | Count |
|---|---:|
| the effect itself | 84 |
| delivery only | 9 |
| its own reply | 67 |

The full per-capability table is the generated [CAPABILITIES.md](../CAPABILITIES.md).

## 3. Evidence

| Gate | Result | Where |
|---|---|---|
| Whole suite, under the shared lock | **3133 passed, 0 failed, 9016 subtests**, 394 s, runner peak 0.94 GiB, at `c58b4c8`. Earlier runs: `fb898c3` 3110, `0139db7` 3126. | `state/backups/program/aios-2026-11-17/suite-*.txt`, the branch's test logs |
| `mypy --strict src`, `ruff`, the catalogue, the `contracts` check, size budgets, secrets, append-only logs | every check passes on every commit | `scripts/gate.py` |
| Rendering in headless Chrome | console (Live, Dashboard, Capabilities, Apps), Studio and Theater pages: 0 console errors, on a scratch copy of the state | the integration test log |
| Isolation | Studio and Theater cannot import desktop or keyboard code. Only two read-only git readers and the browser opener start processes. Every git command is a literal read-only subcommand. A planted violation fails the test. | `tests/test_aios_isolation.py` |
| Hostile repositories | A signed commit with a planted signature program, a partial clone with a planted ssh command, a borrowed object store outside home, and a config that reads stdin: none runs or reads anything. These tests fail on the reviewed code. | `tests/test_hostile_repos.py` |
| Decision equivalence | Every phrase planned at base and head: no tier lowered, no approval removed. 4 tiers raised by I-3; 33 new pack phrases. | review-auth (its probe) |

## 4. Independent review

Four reviewers worked on `fb898c3`: authorisation and effects, the web surface, editor and desktop settings, and
architecture. They found 4 high-severity issues (1 pre-existing) and no critical one. Every high one is fixed, each
with a test that fails on the reviewed code. The same reviewers then re-checked `0139db7`:

| Reviewer | Verdict |
|---|---|
| auth | **approve** |
| web, nav, arch | **approve with fixes**; their conditions are done (`544760c`, `8d67845`, and the master-document refresh) |

Findings left open for you, each accepted as non-blocking by its reviewer, are listed in
`docs/log.d/2026-11-18-aios-general-os.decisions.md` (item 12).

## 5. Release gates

| Gate (Ahmad's RC1 plan) | State |
|---|---|
| All seven workstreams committed, with tests and reports | done |
| Integrated into one branch without silently dropping anything | done (the reviewers checked every merge) |
| Full automated suite, static checks, rendering | done |
| Unknown actions fail closed; approvals, rollback and audit records complete | done (C1.3 conformance and owner tests; the auth review) |
| Studio and Theater cannot bypass execution permissions | done (isolation and hostile-repository tests) |
| Independent review approved, critical and high issues fixed | done |
| **Real-world acceptance** (microphone, Bridge, desktop settings, approvals and Stop, file undo, two-hour run, Stop never closes your apps) | **pending: [RC1_ACCEPTANCE_CHECKLIST.md](RC1_ACCEPTANCE_CHECKLIST.md)** |
| Refactor on a separate branch, equivalent behaviour | see §7 |
| Rollback procedure | [RC1_ROLLBACK.md](RC1_ROLLBACK.md) |
| Your approval to push or merge | **waiting** |

## 6. Known limitations and technical debt

- **Live behaviour is unknown:** no sitting of the checklist has been run. The I-1 cloud-disclosure checks are still
  pending too, so hands-free should stay off until sitting 1 passes.
- **Decisions taken overnight, for you to confirm:** each workstream's decisions file lists its own. The main ones:
  - I-3's raised tiers for close, quit, exit and save.
  - I-5 types task commands while dictating.
  - I-9's scope, in which the fix job's steps go through the runtime.
  - The effect declarations, including treating a desktop-setting change as `spawn` + `file_write`, because there is
    no "setting" effect kind.
  - The editor-setting guard, which refuses 441 of the 1,074 settings on this machine.
- **Open review items:** item 12 of the integration decisions. The main ones:
  - Unnamed "compose" during Mousepad dictation (decide it with I-2).
  - "clear this field" at tier 1.
  - Effect declarations that differ from `authz`'s own definitions.
  - The fix-job lease's literal tier.
  - The console's head deadline.
  - Dashboard and tail performance on large logs.
  - Studio analysis running inside Voice OS when the console is embedded.
- **Debt:**
  - The web plumbing is repeated in three packages (console, Studio, Theater).
  - Snapshots are untyped dictionaries.
  - `editorext.py` (1,117 lines), `scenes.py` and `player.js` are large.
  - `ptt.py` sits at its line budget.
  - There is no CI.
- **Still to come from the C1 plan:**
  - C1.4 (argument specs).
  - C2–C5.
  - I-8, I-2, I-6, I-7.
  - The deferred phases 16–25 in the master document's work breakdown.

## 7. The refactor branch

`refactor/aios-packages` starts at `c58b4c8` and moves the flat modules into your packages: core, voice, agents,
effects, safety, computer, web, fs, memory, console, studio, theater, navigation, dev, observability. It keeps
`python -m voice_os` and every phrase. Its own report gives the equivalence proof and its suite count. Merging it
means taking the feature branch first, then rebasing the refactor branch onto it.

## 8. What I need from you

1. Run [RC1_ACCEPTANCE_CHECKLIST.md](RC1_ACCEPTANCE_CHECKLIST.md) sections 1–6, at the machine, and record the
   results.
2. Confirm or change the overnight decisions (§6).
3. Decide whether to push `feat/aios-general-os` and open one PR, merge it, take the refactor branch, and restart
   Voice OS on the result. Nothing is pushed, merged or restarted until you say so.
