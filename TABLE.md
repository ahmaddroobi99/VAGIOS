# Voice OS development and verification table

Updated 20 November 2026 (America/Vancouver). This is the consolidation report for the local Voice OS/Layla project, including the AIOS Console, Studio and Theater.

The integration starts from remote `main` at `4336587c94981c76c4a60d0f5768a87017a80dbd`. It was prepared in an OpenAI Codex session and finished, verified and pushed in a Claude Code session the same evening. The verification and synchronization results are in the integration record below. Historical test counts are explicitly labeled; a feature being implemented does not mean its real microphone/browser/desktop acceptance is complete.

## Integration and current verification

| Item | Result | Evidence / remaining step |
|---|---|---|
| Original documentation preserved | Five files copied with hashes before integration | `state/verification/consolidate-main/original-docs/manifest.json` |
| Branch inventory | 284 local/origin references; 13 distinct tips not yet ancestors of the initial remote main, plus `docs/system-design-current` (`7e9467b7`, pushed after the inventory) | Read-only ancestry/patch review; most historical work is already implemented through reviewed replacement commits. Rechecked before commit: the only local or GitHub branch not contained in the merge is `feat/aios-guard` at `52c6ef8` (A8), left out on purpose |
| Open PRs at start | #33–42, #66, #68, #69 | All belong to `ahmaddroobi99/voice-os`; exact tips recorded below |
| Current code carried forward | Committed guard Step 0 and fake-backed end-to-end scenarios | #69 `2289571d`, #68 `a0f8e386`; active uncommitted guard work is excluded |
| Conflict resolution | Current main timing slack combined with guard GC protection; newer memory/security/runtime retained | `tests/test_step_tokens.py`; old source replacements assessed individually |
| Step 0 × e2e interaction | First integrated whole suite: 2 failed (#68's Scenario 9 and 10 pinned a bare `completed`; step 0's N-5 now ends actor questions at `verified`) | The two pins now expect `verified` with its proof level; e2e file 16 passed + 42 subtests. Decisions entry 10 |
| Integration regressions | Focused regressions passed: memory 42 + 19 subtests; file operations 61 + 26; question proof 7 + 16 | Final red/green results in the batch test log |
| Recovered orchestration tests | Research restart before save approval; real timeout in automatic and approved autopilot steps | Adapted from #35 to current child-token behavior; 3 passed in 3.37 s |
| Full automated suite | PASS on the final code tree: 3568 passed, 3 skipped, 0 failed, 9761 subtests in 859.84 s; peak RSS 1.32 GiB | The 3 skips needed the small speech model, which the worktree lacked; with it linked they pass (6 passed, 26 subtests). Earlier run: 2 failed, fixed above |
| Pre-commit gate | PASS: `--integrator --targeted` passed every check but `mic` (targeted 1873 passed, 6739 subtests); after the wording fix the final staged tree passed all 12 checks | `base` is advisory: the base's green run (3531 cases, 0 failures) is recorded only outside the repository logs |
| Local main equals remote main | PASS: `4336587c..11dd422c` pushed as a fast-forward; GitHub shows #33–#42, #66 and #68 merged, #69 open | The root checkout switched from `docs/system-design-current` to `main` and fast-forwarded; clean, `main` = `origin/main` = `11dd422c`. This record is a docs-only commit on top, pushed the same way |
| Project rerun | PASS for startup and a dry run; not live acceptance. Voice OS stopped by SIGTERM (pid 3130, old `9096ede6` code) and started on `11dd422c` (pid 243318, the Layla window is up) | `./voice-os check` exit 0: speech models, tools, 3 microphones, GTK and accessibility; hands-free off, start at login on (0.65 s, 69 MiB). `./voice-os run --dry-run "open mousepad"` exit 0: "Mousepad would be opened." (4.83 s, 44 MiB) |
| Current live acceptance | MANUAL-PENDING | A human must confirm voice, speaker, browser, real actions and Stop |

## What is developed, tested, and left

| Area | Developed | Test evidence available | What is left |
|---|---|---|---|
| Voice and Layla UI | Local Vosk recognition, Piper/Amy speech, orb/details window, push-to-talk and optional hands-free | Speech/UI fake suites; earlier host startup check found models/tools and three microphones | Human transcript/voice checks; reliable recognition and measured latency in normal use |
| Deterministic commands | Local grammar, direct safe phrases, wake/conversation rules, typed registry dispatch | Grammar/golden/hands-free tests | Maintain phrase compatibility; direct unnamed commands are a narrow tier-0/1 subset |
| Capabilities and risk | Registry contracts, argument validation, code-computed tiers, targets, preview, run/verify | C1 contract/owner tests and tier ratchets | Full typed `argspec` migration (C1.4) remains separate planned work |
| Approvals | Single-use bound approvals, target/preview checks, scoped leases, tier-3 confirmation | Approval/target/form/route fault suites | Human approval rejection and changed-target checks; resolve only still-open owner choices |
| GATE-2 authorization | Shared gateway across capability, writing, question, schedule and consent paths | **Historical:** `7bf83ef`, 3,522 passed / 9,674 subtests; [certification](docs/aios/GATE2_FINAL_VERIFICATION.md) | Primitive coverage and newer end-to-end findings; historical certification is not final integration certification |
| GATE-3 Step 0 | Paste outcome/undo corrections, stronger consent pins, helper tracking, question evidence | **Historical:** guard batch targeted 307 passed / 134 subtests; integration regressions being added | Recheck exact merged implementation and new evidence-freshness fixes |
| GATE-3 effect guard | Grant context and guard infrastructure exist; committed mode remains `off` | Source review; committed Step 0 is not enforce mode | Observe actual primitives, independent reconciliation, compatibility gate, then approved code/test enforcement |
| Cloud disclosure | Classified prompt parts, configured route/content consent, bound explicit disclosure actions, cancellation across retries | Consent, privacy, independent reviewer and adversarial suites | Complete primitive cloud-send guard; retain configured-consent behavior, not a false “every call asks” promise |
| Local inference | Existing Ollama discovery and memory-headroom model selection | Model-manager tests; earlier host check found installed `qwen3:4b` but insufficient headroom | Re-measure headroom; no model download or local service restart without approval |
| Desktop/window control | X11 adapters, accessibility/OCR, window identity, keys/pointer/clipboard helpers | Desktop/target/key/pointer fake tests | Real app/accessibility compatibility; no general Wayland claim |
| Firefox Bridge | Paired loopback structured observations; private-window/password exclusions; tab/geometry checks | Browser/add-on/protocol/hostile snapshot suites | Human pairing and real Firefox verification; weak same-title fallback without Bridge |
| Browser navigation | Search/results, navigation proof, page reading and target revalidation | Browser flow, result and page-verification tests | Site changes, ambiguous destinations and real browser acceptance |
| Add-on installation | Native browser prompt flow, exact add-on checks, tier-3 approval | Installer/prompt fake suites and tier pins | Human browser installation checks; old tier-2 rollback is deliberately not restored |
| Dictation and rewriting | Bound field entry, revision previews, read-back and supported undo | Dictation/revision/typing/send tests | Human field/editor coverage; F1 no-change revision decision lifecycle and F2 read-back authorization review |
| Forms and sending | Prepared form values and bound submit/send confirmation | Form-target, fill, send-proof and failure tests | Real page success evidence; unknown results must remain unknown |
| Files and organization | Previewed journaled move/rename/undo, identity checks, bounded selectors | Fileops/organize/no-overwrite/cancel tests; recovered acronym regression | Correlate file undo with original effect event or document separate journal evidence; no real-file deletion overnight |
| Project/code assistance | Approved roots, hardened Git reads, proposed changes, bounded commands/tests and coding agents | Project/patch/command/agent suites | Build scripts still execute project-controlled code; no unrestricted shell capability |
| Persistent memory | Context schema 2, project scopes, provenance, seven-day expiry and durable forget queue | Context/remember tests; readable stale-row regression recovered during integration | Honest durability under write contention; coherent migration/rollback and retention policies |
| Task orchestration | Prepared specs, task schema 4, checkpoints, budgets, bounded replanning and explicit resume | Orchestrator/task/timeout/recovery tests; recovered crash-before-save and runtime-timeout cases | Current-head crash/recovery certification; never replay uncertain consequential effects |
| Schedules | In-panel scheduler, durable state, bound command/tier, missed-run handling and cancellation | Schedule/concurrency/Stop tests and new e2e scenario | Human timing checks; new recurrence/editing syntax is separate scope |
| Cancellation | Child tokens, owned-helper termination, grant revocation, modifier release before log I/O | Cancel/timeout/helper-tracking/concurrency tests | Spoken Stop cannot be assumed during a busy panel worker; measure button and voice paths separately |
| Audit and effect records | Action audit, approval trail, durable attempted-before-effect events and dead-writer recovery | Effect-event/durability/concurrency tests | Complete all early-return lifecycle records and primitive coverage; nonuniform log retention |
| E2E scenarios | 16 fake-backed tests across ten acceptance scenarios; subprocess/network/write isolation hook | **Historical:** 90 selected tests / 65 subtests at `39780ea5`. Integrated tree: 16 passed, 42 subtests, after the N-5 alignment | F1/F2; physical-device checks remain manual |
| Console | Local token-protected dashboard, catalog, SSE activity and app hosting | Console server/live/dashboard/app/security suites | Request-head deadlines, bounded large-log readers, stream cleanup and human browser checks |
| Studio | Deterministic code/Git analysis, diagrams, version snapshots/diffs and standalone report | Studio/history/web/hostile-repository suites | Bound/cancel heavy analysis, retention policy, CLI consistency and human diagram review |
| Theater | Deterministic fictional one-hour episodes, lifecycle scenarios, memories and HTML player | Theater lifecycle/episode/store/CLI and Studio-to-Theater tests | Human playback check, derived-write UX, retention and errors; simulation is not executed work |
| Editor and OS settings | Manifest/property discovery, supported setting changes, read-back and journaled undo | Editor/XFCE settings fake tests | Reproduce remaining CRLF/BOM/chord/identity/backup issues before fixing; human settings acceptance |
| Local-app isolation | Hardened Git configuration, path bounds, launch-token protection and memory index locks | Isolation/hostile-repository/integration tests | Preserve through guard work and refactoring; app analysis/generation writes derived stores |
| Package organization | Working flat runtime plus app/nav packages | Existing import and size-budget tests | Broad package refactor has no unique implementation on its old branch; do only after stable certification |
| RFC-02 / RFC-03 | Current provenance and strict setting readers already exist | Existing consent/settings tests | Proposed typed untrusted-data and versioned configuration migrations remain separate designs |
| Human release acceptance | Procedures and historical isolated checks exist | Current broad release remains unconfirmed | Refresh stale RC1 expectations; microphone/browser/Stop/restart/soak and visual acceptance |

## PR disposition ledger

The objective is to incorporate outstanding work and reconcile historical ancestry while retaining later reviewed protections. A historical merge does not mean replacing current code with an older snapshot.

| PR | Initial tip | Integration treatment |
|---|---|---|
| [#33](https://github.com/ahmaddroobi99/voice-os/pull/33) safety | `1c691548` | Retain newer secret/whole-word matching; recover acronym-boundary case |
| [#34](https://github.com/ahmaddroobi99/voice-os/pull/34) memory | `a0b04814` | Retain schema 2/durable-forget implementation; recover stale readable-row recall case |
| [#35](https://github.com/ahmaddroobi99/voice-os/pull/35) orchestration | `406cc817` | Carry three missing complete-flow tests; preserve child-token timeout semantics and existing isolated command logs |
| [#36](https://github.com/ahmaddroobi99/voice-os/pull/36) context snapshot | `887215cc` | Reviewed replacement port already landed through `2cbcc63c`; retain that implementation |
| [#37](https://github.com/ahmaddroobi99/voice-os/pull/37) keys | `bd73b1ac` | Retain later `10dba998`, close/save proof and cross-safety replacements |
| [#38](https://github.com/ahmaddroobi99/voice-os/pull/38) memory backup | `cfa5abc4` | Retain reviewed `26b27940` and subsequent fixes; connect historical ancestry |
| [#39](https://github.com/ahmaddroobi99/voice-os/pull/39) cancel | `d1b7b70b` | Aggregate patch is identical to landed `c235a44f`; retain existing implementation |
| [#40](https://github.com/ahmaddroobi99/voice-os/pull/40) file-effects backup | `d6f52150` | Retain split/reviewed file, dry-run and partial-Stop replacements |
| [#41](https://github.com/ahmaddroobi99/voice-os/pull/41) tier-2 proof experiment | `e345fba4` | Historical ancestry only; installer stays tier 3, with its current tests |
| [#42](https://github.com/ahmaddroobi99/voice-os/pull/42) send | `e6ba7876` | Retain expanded `2d140489` and later send hardening/cross-safety tests |
| [#66](https://github.com/ahmaddroobi99/voice-os/pull/66) old handoff | `1f686527` | Preserve dated report under `docs/history/` and import historical logs with disclaimers; retain current status |
| [#68](https://github.com/ahmaddroobi99/voice-os/pull/68) e2e | `a0f8e386` | Carry committed tests, categories and records |
| [#69](https://github.com/ahmaddroobi99/voice-os/pull/69) guard Step 0 | `2289571d` | Carry committed fixes, resolve timing overlap and repair stale-evidence verification; mode stays off. The PR stays open: its branch moved on to A8 (`52c6ef8`, observe mode in source), which waits for Ahmad's MODE decision |
| `docs/system-design-current` (no PR) | `7e9467b7` | Fourteenth parent; its system-design snapshot was already carried file for file, and main's text replaces the stray "enforceV" it added to a log |

The active guard worktree also contains uncommitted observe-mode work. It is preserved for its author, not silently captured into this consolidation. Other sessions' worktrees and backup references are not deleted.

## Recommended next work

1. Decide whether #69's A8 (`52c6ef8`, observe mode in source) may ship to the running Voice OS, or whether main needs a setting that keeps the guard `off` until enforcement is certified; then merge #69.
2. Close the e2e decision/read-back findings, then complete the already-authorized GATE-3 observe → reconcile → compatibility → enforce sequence in code/tests.
3. Reproduce and fix bounded Console/Studio/NAV defects without changing permissions or deleting real data.
4. Refresh human acceptance instructions and gather actual live results.
5. Keep broad package/schema migrations separate from the safety-boundary work.

Use [CLAUDE_OVERNIGHT.md](CLAUDE_OVERNIGHT.md) for the detailed overnight handoff. The earlier [system design](docs/SYSTEM_DESIGN_CURRENT.md) is a dated `9096ede6` snapshot; this table and the integration records describe subsequent changes.
