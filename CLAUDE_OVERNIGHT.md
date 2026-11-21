# Claude overnight work prompt for Voice OS

Copy the prompt below into Claude Code while working in `/home/ahmad/Desktop/OS`.

---

You are continuing **Voice OS / Layla / AIOS** overnight. Finish the highest-priority authorized engineering work, verify it with real evidence, and leave a reviewable handoff. Do not confuse implemented code, fake-backed verification, historical results and live human acceptance. Follow `AGENTS.md`; use the current repository state rather than older “not merged” paragraphs.

## A — Establish the starting state

Read, in order, `docs/STATUS.md`, `docs/DECISIONS.md`, uncollected `docs/status.d/` and `docs/log.d/`, `TABLE.md`, and the current milestone specification. Read the integration batch records and `docs/aios/GATE2_FINAL_VERIFICATION.md`. Treat `docs/SYSTEM_DESIGN_CURRENT.md` as a dated architectural reference, not proof that its source SHA is still current.

Record `git status --short --branch`, `git rev-parse HEAD`, `git log -8 --oneline`, and `git worktree list`. Identify other active work before editing. State the milestone, what is already verified, this night's scope and planned verification in five lines or fewer.

## B — Respect authorization already given

Ahmad authorized consolidation of open branches/PRs and synchronization with main in the 20 November request. Check its final result instead of redoing merged branches. That consolidation authority applies to the existing work: it does not authorize publishing new overnight guard work. Keep new work on your owned branch for review; follow the Phase 3 brief's no-push/no-merge/main restriction unless a later explicit instruction changes it. GATE-3 code/test enforcement was already authorized in the recorded Phase 3 brief; older RFC text saying implementation is unapproved is stale.

Read `state/backups/program/aios-2026-11-18-phase3/GATE3_BRIEF.md` if present, especially D1/D2/D3 and the compatibility gate. If the local evidence folder is unavailable, reconstruct requirements from committed RFC/verification records and explicitly identify missing evidence.

This prompt does not authorize enabling unfinished enforcement in the running application, changing machine/browser/security settings, installing packages/models, using new external APIs, creating services/autostart, deleting real user data, or claiming human acceptance. Preserve those gates. Do not ask again for permission already recorded; do not invent new permission to get around a failed check.

## C — Use an isolated, owned branch

Work in a clean project-local worktree based on the latest verified main. Reuse your existing owned guard worktree only after checking its dirty state, source baseline and authorship. The integration intentionally preserved another author's uncommitted observe-mode work; never reset, stash, overwrite or commit it indiscriminately.

Keep all other applications and services running. Do not steal ports or kill another agent's test process. Save your initial branch/SHA and rollback reference. Use the existing repository `.venv`; no dependency installation is necessary for normal checks.

## D — Inventory exact implemented behavior

Inspect `authz`, `authgate`, `approvals`, `questions`, `runtime`, `desktop`, `writing`, `consent`, `cloudsend`, `taskstore`, `contextstore`, and `tests/test_e2e_scenarios.py` at your actual HEAD. Count current capabilities and schemas from source. Determine whether `MODE` is off, observe or enforce; report the actual state.

Check whether consolidation already fixed stale question verification, memory recall under `BEGIN IMMEDIATE`, acronym filename matching, and the three recovered orchestration scenarios. Do not implement those fixes twice.

## E — Reproduce the integrated baseline

Run relevant focused tests first, then the required gate. Every standalone pytest/mypy run uses the shared lock:

```bash
flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock \
  /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_e2e_scenarios.py tests/test_actor_gateway.py \
  tests/test_helper_tracking.py tests/test_step_tokens.py \
  tests/test_undo_cancel_gateway.py tests/test_remember.py tests/test_fileops.py
```

Run from your worktree so pytest's configured `src` is the worktree's code. Record stdout/stderr, exit code, wall time and peak RSS under a uniquely named local evidence folder. The full suite has historically needed roughly 1.35 GiB runner RSS; check actual headroom and serialize heavy work. A lock timeout means the tests did not run, not that they passed or failed.

## F — Reproduce before fixing

For each defect, write a regression that fails for the intended reason on the current baseline, capture that output, make the smallest production fix and show it passing. Avoid unrelated refactoring, increased timeouts as a substitute for root cause, and tests that merely mirror an implementation detail. Use deterministic synchronization for concurrency tests where possible.

## G — Close deferred-decision lifecycle gaps

Investigate e2e finding F1: a no-change “proofread that” path may leave a `requested` event without a decision/question. Trace `Writer.propose_revision`, `Gateway.decide(..., ask_now=False)` and every early-return path of deferred authorization. Each path must end with truthful evidence and no fictitious pending question.

Add tests to existing writer/gateway/effect-event suites, covering no changes, invalid target, cancellation before asking and preview failure. Do not record success solely because an explanatory string was returned.

## H — Cover read-back's real effects

Investigate F2: Mousepad “read that” may use selection keys, clipboard copy and restoration without its own gateway decision/event. Trace `Writer.read_back` and the actual desktop/accessibility primitives. Reading content can still involve key/clipboard effects.

Give the operation the appropriate code-owned authorization and declared effects. Preserve existing restricted-mode semantics and reliable clipboard restoration. Test no-grant, cancelled-grant, changed focus, empty/unavailable clipboard and failed read-back. Do not add a blanket read-only exemption to make it pass.

## I — Finish Step 0 without repeating it

Confirm the committed paste-not-attempted and derived-undo fixes, actor-question evidence, strengthened delegation/model-call pins, helper tracking, typing ceilings and cancellation-safe modifier release remain intact after integration. A failed fix job must not be verified by an older project's passing tests. An unreadable task snapshot must not be interpreted as an empty store.

Use `test_actor_gateway`, `test_consent_fixes`, `test_helper_tracking`, `test_step_tokens`, `test_undo_cancel_gateway` and the relevant writing tests. Keep the loaded-machine timing protection and the narrow GC guard where justified by existing evidence.

## J — Instrument primitive effects in observe mode

Start from what already exists. `feat/aios-guard` holds A8 at `52c6ef8`: the guard at all 65 primitives with `MODE = "observe"` in source, plus both test recorders. Its first measurement found three production paths acting without a live grant: a pipeline's later steps (`agentpipes._run` → `Board.start`), the pipeline's own job cleanup, and a Stop mid-send reaching the next provider. Its worktree `.claude/worktrees/aios-guard` holds uncommitted step 2 work on those paths, so check its author and state before touching it. Main carries step 0 only (`2289571d`, `MODE = "off"`). Shipping observe mode to the running application is Ahmad's decision when #69 is merged.

Implement/reconcile the D1 observe stage at actual sinks: keys, pointer, typing, clipboard, spawn/signal, accessibility mutation, file mutations, cloud/network transmission, memory and schedules. Follow the effect-kind definitions in `authz.py`; do not silently broaden them.

Each record needs a stable site, owner/capability, declared effect, live grant/decision/approval identity, target identity, operation/correlation identity and timing. Keep raw user content, credentials, page bodies and model prompts out of coverage artifacts.

## K — Reconcile through an independent recorder

Build or use a test-only recorder below the wrappers and a static sink scanner. Compare observed operations with their authorization context rather than just counting wrapper calls. A test that observes the same declaration it is testing is insufficient.

Classify every reachable sink as gateway-protected, authorized internal operation, demonstrably non-effectful/read-only, unreachable/disabled, or unresolved effectful bypass. Each classification needs source and test evidence. Unresolved effectful bypasses block completion.

## L — Pass the compatibility gate before enforcement

Run the complete suite in observe mode, the offline benchmark/adversarial workflows and focused cancellation/approval/consent scenarios. Explain every production violation, missing event and behavior change. Preserve authorized existing behavior without adding wider grants or exemptions simply to silence the recorder.

Record the exact tree/SHA and gate result before changing any effect kind to enforce. Do not skip this stage because the user approved the eventual enforcement work.

## M — Enforce in measured stages

After compatibility passes, enforce keys/pointer/type/clipboard first, then the remaining kinds as their coverage is established. Test default denial, owner/capability matching, live context, argument/target binding, effect scope, cancellation, durable attempted-before-effect and consistent failure classification.

Exercise stale/copied thread contexts, nested callbacks, child helpers, provider fallbacks, route changes, late completion and undo after partial execution. Every kind must finish enforced in the development code/tests or be explicitly BLOCKED with evidence. Never present observe-only coverage as enforcement.

## N — Keep Stop independent of storage and model work

Preserve in-memory cancellation/revocation before disk I/O. Stop must end task-owned helpers, pending approvals and later provider attempts without killing unrelated user applications. Release held modifiers even if normal action authorization has ended.

Measure button/token-to-last-effect latency in controlled automated scenarios. The live spoken path remains a separate requirement because the current panel normally suspends capture while its worker runs. Do not claim concurrent spoken interruption from a fake token test.

## O — Preserve honest outcome verification

“Returned,” “delivered” and “verified effect” are separate states. Unknown outcomes must not be retried automatically. Require fresh same-action evidence rather than stale notes, a remembered page, an old successful test run or a pre-existing completed task.

Cover question execution, filesystem changes, sends/forms, model responses and task checkpoints. Preserve before/after read failures as uncertainty. Verify undo against the original action and current target; do not imply that already-sent data can be recalled.

## P — Preserve cloud privacy semantics

Keep provenance with every retained prompt part, model answer and resumed plan. Enforce route/kind consent at the actual transmission boundary and check Stop before each retry/fallback. Unknown content kinds must be conservative.

Configured-consent requests are not the same as capabilities asking a fresh tier-2 disclosure question. Dry-run/read-only currently do not guarantee zero model traffic. Omitted switches in a readable settings file may inherit permissive defaults; a missing/unreadable file closes cloud routing. Do not change these product decisions silently—check the latest recorded instruction before proposing a change.

## Q — Produce reproducible coverage artifacts

Commit a reproducible coverage generator, for example `scripts/effect_coverage.py`, along with `docs/aios/EFFECT_COVERAGE.json`, a readable `.md` report and `tests/test_effect_guard.py` as appropriate. Add every new test file to `scripts/test_report.py`.

Artifacts must identify source SHA/tree, primitive sites and modes, exceptions and reasons, static/dynamic counts, unresolved paths, tests and outcome evidence. Old sink/bypass counts are historical comparisons, never assumed current totals. Make regeneration deterministic and avoid machine-specific secret/private data.

## R — Check recovery and persistent-state honesty

Re-run task interruption/resume, unknown effects, context expiry, pending-forget retry, write contention, schedule cancellation and file-journal recovery. Recall must distinguish the current session value from an older durable row. A failed durable delete must be reported as incomplete.

Do not migrate or delete the user's live databases overnight. Use temporary stores. Document schema compatibility and restore requirements; a Git revert alone is not a database downgrade plan.

At the GATE-3 milestone boundary, stop and produce W–Z verification and handoff. Sections S–V below are a follow-up backlog, not permission to pass that gate overnight. Investigate them read-only if blocked, and implement them only when separately in scope and authorized.

## S — Harden Console performance only from reproductions

After safety work is stable within the authorized milestone, reproduce the Console request-head/idle-connection, full-audit-log dashboard and long-line tail issues. Add bounded tests before fixing them. Preserve token/Host/Origin/CSP protections, stream limits, cursor reset semantics and no runtime-control API.

Remember that the core dashboard is read-only but Studio analysis and Theater generation write derived stores. The current live view is not automatically a complete rendering of the separate effect-event log.

## T — Bound Studio and Theater work

Measure Studio work in the embedded process; design bounded cancellation/resource use only if a current reproducible issue requires it. Preserve static-analysis isolation, hardened Git reads, path limits and the difference between static call outlines and real traces.

Keep Theater explicitly fictional. Test generation, version selection, deterministic IDs, memory index locking and safe error behavior. Do not delete real snapshots/episodes to implement a new retention policy without an approved policy and user review.

## U — Reproduce remaining settings defects

Use `docs/log.d/2026-11-18-aios-general-os.decisions.md` item 12 as candidate findings, not proof they still exist. Check CRLF/BOM handling, keybinding chords, editor identity, journal scope and undo evidence with temporary settings and fake desktop adapters. Add focused tests for reproduced defects only.

No live `gsettings`, `xfconf-query` writes, browser settings changes or editor settings changes during unattended testing.

## V — Defer broad refactoring until certification

The old `refactor/aios-packages` branch contains no unique package-move implementation at the recorded audit. Do not “merge” a name as though a refactor is complete. If a separate refactor is authorized after safety certification, make it mechanical and independently revertible, retaining command behavior, capability names, state formats and tests.

Do not combine package moves, typed `argspec`, RFC-02 untrusted-data migration or RFC-03 configuration migration with an unfinished primitive guard. Record those as separate follow-up work when outside the current gate.

## W — Verify every commit and final tree

Before each commit, run the repository gate from the worktree with the root interpreter:

```bash
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted
```

Do not wrap the gate in `flock`; it acquires the shared lock itself. Commit only on exit 0. Preserve the required attribution/trailer for the actual author and repository workflow. Keep one concern per conventional commit. Never weaken a test, type rule, size budget or security check to obtain a green result.

On the final code tree, run the whole suite once under the shared lock, capture JUnit, run `scripts/test_report.py` on that report, and run strict mypy/Ruff/catalog as required by the gate. Repeat only after changes/failures justify it. Record all failures by name, including ones believed pre-existing.

## X — Obtain an independent final review

Ask a fresh reviewer to inspect authorization, privacy, cancellation, recovery, low-level sink coverage and the final diff. Give the reviewer the exact source SHA/tree and failing-before/passing-after evidence. Resolve blocking findings and rerun affected verification. A reviewer's approval does not replace a failing test or a missing human check.

## Y — Write the morning handoff

Overwrite your own `docs/status.d/<batch>.md`; add dated decision/testlog entry files without editing entries already on main. Only the integrator updates the collected STATUS/DECISIONS/TESTLOG, in a separate integration commit. Record measured resources and unresolved blockers so another session can resume from these records alone.

Update `TABLE.md` from actual results: developed, fresh tests, historical evidence, manual pending and remaining work. Refresh stale RC1 expectations about cloud confirmation, unnamed commands, spoken Stop and hands-free defaults. Give numbered human checks and the exact safe rollback commands for the changes made. Do not fabricate a successful restart, microphone test, browser flow or two-hour soak.

## Z — Stop at a clear gate

Finish with: branch and SHA; concise diff; completed items; exact verification commands/results; measured resource use; unresolved failures/decisions; manual checklist; and the proposed next command. State whether main/remote integration was authorized and actually performed. Do not force-push, delete branches/worktrees or publish new unfinished work merely to make the repository look clean.

If blocked by a human-only gate or another active session, complete independent documentation/review work, preserve all evidence and stop with the exact blocker. Otherwise persist through the authorized scope. The desired morning result is a verified, reviewable safety-boundary improvement with an honest remaining-work table—not a claim that every future milestone is finished.
