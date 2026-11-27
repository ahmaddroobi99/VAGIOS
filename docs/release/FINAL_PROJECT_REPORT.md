# Final project report

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: **release candidate; automated checks pass at `520d5234`; human acceptance pending.** It is not a release:
no live test has been run, one P1 security finding is open, and every approval of section 8 is still yours. This
report is written from the six other documents of this folder; where it gives a figure, the figure is theirs and the
link says where it was read.

## 1. What the candidate is

| | |
|---|---|
| Product | Voice OS, a voice-first assistant for this Linux desktop; the assistant is called Layla |
| Candidate | `520d5234fb4cbdc499c1f60d6b68af4d57154c07`, merged 2026-11-26 17:05 MST, on the local branch `integrate/finish-2026-11-22` |
| Base | `main` `19b68814` (2026-11-20), the same as `origin/main`; 68 commits lie between them, 49 of them not merges |
| Version | 1.0.0 (`pyproject.toml`, `voice_os.__version__`, `CHANGELOG.md`) |
| Size | 159 capabilities, 84 of them from capability packs (`docs/CAPABILITIES.md`, generated from the code); 197 test files, 3,782 test cases |
| Merged into `main` or pushed | no |
| The Voice OS you run | the main checkout, at `main` 19b68814: not this candidate |

## 2. In five lines

- Lint, `mypy --strict`, the catalogue check, the development gate and the whole suite pass at `520d5234`: 3,782
  passed, 0 failed, 0 skipped, 10,153 subtests ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §1).
- Of the 775 requirement rows of Voice OS's six tables, 450 are VERIFIED and 33 more are closed in the candidate,
  483 (62 %); 72 wait for a person at the machine ([REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §2.2).
- Nothing has been tried live: 0 of the 38 hardware checks are run; every result is on fakes.
- Open in the candidate: SEC-1 (P1), five P2 findings, two Medium (S3, S8) and the Bridge add-on trusting any local
  listener ([SECURITY_REVIEW.md](SECURITY_REVIEW.md) §1). Fixes for R2, R3, R4 and the add-on are merged after this
  SHA; the fix for SEC-1 is not merged.
- The integration branch has moved on (three batches merged on 2026-11-27; its head `35652896` passed its own
  whole-suite run at 15:45, 3,857 passed); eight batches are on their own branches and waves 3 to 5 are planned
  (section 9).

## 3. What changed since `main` 19b68814

Seventeen merges, in order. Each batch's own record is `docs/status.d/<batch>.md` and its `docs/log.d` entries.

| merge | batch (branch) | commits | what it brought |
|---|---|---:|---|
| `8f868b0b` | chore/finish-2026-11-21 | 4 | `scripts/test_all.sh` (every automated check on a clean export); F1: a decision that is never asked ends with denied (`da844438`); the post-consolidation verification documents |
| `ff150957` | feat/aios-guard (GATE-3 A8 and step 2) | 3 | the effect guard at every effect primitive, in observe mode, shipping off; the review's conditions 1 to 5 (`52c6ef8f`, `b65eb86c`) |
| `c0a9aeaa` | test/ws-gap-coverage | 8 | tests only: the reliability scenarios of WS03 to WS09 (recovery, models, files, persistence, voice, browser, studio) and their map |
| `250b2449` | docs/final-aios | 11 | `docs/aios/FINAL_*` (architecture, capabilities, tests, security, acceptance matrix, readiness, owner actions) and `scripts/arch_inventory.py` |
| `fef6b137` | docs/requirements-final | 1 | the eight requirement tables (918 rows) and `docs/aios/FINAL_REQUIREMENTS_TRACEABILITY.md` |
| `43ca981b` | feat/form-review-and-checks | 2 | "review all fields", format checks before submit, the submit record, "my <words> is" matched to the form's labels |
| `2e72f367` | feat/aios-guard (GATE-3 A9) | 3 | the guard enforced per kind in the test session, behind the person's switch (`bbccd457`); the coverage report of effect sites |
| `2bd73294` | fix/ws-defects | 5 | the defects the gap tests found: D1 with O-7 (`3f43cd26`), D2, D3, and O-4 (the task store zeroes deleted rows) |
| `9f53bcfe` | feat/dictation-and-listening-coverage | 2 | tests pinning dictation and listening; the spoken "bullet point" |
| `59ef0bed` | feat/developer-answers | 2 | "what changed in the project" says commits not pushed and the merged state; test command, frameworks and remaining risks |
| `87d349e3` | feat/startup-check-and-speech-health | 1 | `./voice-os check` says the host tier, the speakers and the desktop session; a reply or an app that failed is said |
| `9984cfe6` | feat/addon-store-choices | 1 | the add-on listing said before the tier-3 question; a tie offered as a choice; "which is the official one" answered |
| `4fe4014d`, `6a0f4532` | chore/gate-claude-trailers | 2 | the gate's `commits` check takes the trailer of any Claude model (`918741f0`), then its test log's gate row |
| `4354f779` | feat/docs-and-release-hygiene | 1 | version 1.0.0, `CHANGELOG.md`, `docs/runbooks/`, `docs/KNOWN_LIMITS.md`, the Phase 8 risk register, a check of cited tests (`b27d1d82`) |
| `1dccb53b` | fix/test-host-memory | 1 | tests never read the machine's real free memory (`c8acafbd`) |
| `520d5234` | fix/integration-green | 2 | the two tests that failed when the batches met: a `cloud_send` grant (`69e13bd1`) and the runbook `host-not-read.md` (`08e6ddf9`) |

Commits per merge are counted with `git rev-list --count --no-merges <merge>^1..<merge>^2`; they add up to 49.

## 4. The fifteen areas of the mission

The mission's §2 names fifteen areas. "On fakes" means automated tests with a fake desktop, browser, add-on,
provider or process. No area has a live result on this candidate.

| # | area | honest state at `520d5234` | evidence |
|---|---|---|---|
| 1 | Voice recognition, speech, hands-free | Built: offline recognition (Vosk), Piper voice with espeak as fallback, hands-free with her name, push-to-talk, dictation. 281 speech tests on synthetic input. A spoken "stop" is not heard while a step runs (S3). A microphone lost mid-session is never noticed (panel finding C1/A1, high, found on `820742e3`; the files it names are unchanged since `520d5234`). Live: MIC-01 to MIC-05 were confirmed by you on 2026-10-31 on an older build (`docs/TESTLOG.md`); nothing since. | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §2; [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §2 |
| 2 | Desktop and windows | Built on X11 (`xdotool`, `wmctrl`, `xprop`): open, focus, maximize, minimize, close with approval. No Wayland, no half-screen tiling, no moving between workspaces. 24 acting capabilities report success without checking the effect. | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §3 |
| 3 | Firefox and the browser | Built: search, navigation, reading, numbered clicks, the add-on store; the Bridge add-on (top frame only) when paired. Open: SEC-1 (P1) and SEC-2; the add-on trusts whatever listens on its port (fixed after this SHA by W2-C). Firefox only. | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §4; [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §3 |
| 4 | Terminal, command line, processes | Plain questions become argument lists Voice OS makes or allowlists; the model never gets a shell. "Is firefox responding", restart and quit (tier 2), force quit (tier 3). A terminal is never typed into. Opening a terminal in a folder has no capability (panel A2, high). Stop ends the helpers a step started; on Quit a helper that ignores SIGTERM is left running (panel C2). | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §8; [USER_MANUAL.md](USER_MANUAL.md) §5 |
| 5 | Files and documents | Built: find, open, create, move and organize with a journal and "put everything back"; forms with review and format checks; resumes drafted from your written facts. Copying a file has no capability (panel A2). Open at this SHA: R3, R4 (form fills; fixed after it by W2-0b). | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §5; [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6 |
| 6 | Coding agents | Codex and Claude Code run as read-only jobs, tier 3 to start; answers, board, cancel. No real agent ran in any test; what Codex's sandbox may read was never verified (S15). Agents never edit. | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §6 |
| 7 | Multi-agent orchestration | Pipelines of at most three steps, one at a time; a fourth step or a second pipeline is refused before anything starts. Two real agents were never run together. | [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6, row 11 |
| 8 | Memory and context | Remembered context with project scopes, task history (newest 200 tasks). The memory forgets delete at once with no question (I-8; W2-A, not merged); retention counts from writing, not last use. | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §7 |
| 9 | LLM, VLM, multimodal | A chain of cloud providers with a local model (Ollama) last; five consent switches; usage logged per request. No image is sent to any model: the screen is read by OCR and accessibility (next-steps E-6). The local model often does not fit in 7.4 GiB. Open at this SHA: R2 (a cut answer is not handed on) and no spend cap, both fixed after it by W2-F. | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §5; [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §6 |
| 10 | Tool calling and capabilities | 159 capabilities, each with a contract (tier, effects, timeout, rollback); the tier is computed in code, never from model output; the catalogue is generated and checked. Model and page text cannot add a capability or raise a tier. | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §4; [docs/CAPABILITIES.md](../CAPABILITIES.md) |
| 11 | Long tasks and resumable workflows | Tasks in SQLite (schema 4); after a crash nothing runs by itself and a step that may have happened is asked about. A step that timed out and may have finished is classified failed (panel A5). Plan recovery depth is wave 3 (W3-B), not started. | [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6, rows 8 and 9 |
| 12 | Approval, security, privacy, rollback | Tiers 0 to 4 in code; "approve submit" for anything final; tier 4 never; grants once, bound and expiring; undo where supported. The effect guard ships off. Not shown live. | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) |
| 13 | Monitoring and diagnostics | `./voice-os check` (tools, models, microphone, speakers, session, host tier), `./voice-os memory`, `./voice-os console` (read only), six runbooks. `check` exits 0 when the recognizer cannot be imported (panel D2, high) and gives no status per line (D3). | [USER_MANUAL.md](USER_MANUAL.md) §9; [docs/runbooks/](../runbooks/README.md) |
| 14 | UI, accessibility, interaction | The orb (never takes the keyboard) and the details window with Stop, Pause and Settings. Never seen on the screen at this candidate: tested with fakes only. Whether the window works with a screen reader was not checked for this edition. The documents and the screen name some controls differently (section 7). | [USER_MANUAL.md](USER_MANUAL.md) §3; [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §3 |
| 15 | CAD, robotics, simulation | Not required for this release: the specifications mark them out of scope and separately gated (detailed-b PH-6 and ROB-1, detailed-a S1-OOS). `docs/ROBOT_PROGRAM_DESIGN.md` is a design only. Nothing is built. | [detailed-b](../aios/requirements/detailed-b.md), [detailed-a](../aios/requirements/detailed-a.md) |

## 5. Verification in five lines

- Gate `--committed --base 19b68814`: 12 checks pass, 0 violations; ruff, `mypy --strict` (185 files) and the
  catalogue check pass.
- Whole suite: 3,782 passed, 0 failed, 0 skipped, 10,153 subtests, 963.58 s, on 2026-11-26 17:05 to 17:22 MST;
  `main` had 3,571 on 2026-11-25.
- The run before it (`1dccb53b`) failed two tests where two batches met; `fix/integration-green` fixed both without
  changing product code.
- Each of the eleven failure scenarios of the mission has tests on fakes; each row also names what no test covers
  (for example a microphone unplugged while listening, a real reboot, two real agents at once).
- Not run at this SHA: the simulated workflows, synthetic speech, soak and timing steps of `scripts/test_all.sh`; no
  person has run anything. Details: [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6 to §8.

## 6. Security in five lines

- Eight reviews are collected, the last two independent ones of 2026-11-25; no Critical finding is known.
- Open at `520d5234`: SEC-1 (P1, the add-on store's "official" answer); SEC-2, SEC-3, R2, R3, R4 (P2); S3, S8
  (Medium); the add-on trusting any local listener.
- Nothing is submitted, sent, installed, published or deleted without "approve submit", and tier 4 never runs; five
  memory forgets and `discard_change` delete at tier 0 (I-8).
- The effect guard ships off; its mode is your decision; enforce waits for S8 and SEC-3.
- Not reviewed: anything live, the add-on's JavaScript, `scripts/`, the dependency alerts since 2026-11-01.
  Details: [SECURITY_REVIEW.md](SECURITY_REVIEW.md).

## 7. Unresolved issues

At `520d5234` (fixed after it where the column says so):

| issue | severity | where it stands |
|---|---|---|
| No live acceptance: 0 of 38 hardware checks | blocks any release label (S1) | your sittings, [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) §3 |
| "Which is the official one" can name a look-alike add-on (SEC-1) | P1 | W2-0a, not merged |
| SEC-2, SEC-3, S8 | P2, P2, Medium | W2-0a, not merged |
| A spoken stop is not heard while a step runs (S3); Stop latency never measured live (S2) | Medium | wave 4 (W4-D); your sitting |
| R2 (cut model answer), the add-on trusting any listener, no spend cap | P2, S2 | fixed after this SHA (W2-F `080bf045`, W2-C `b1741c3b`) |
| R3, R4 (form fills) | P2 | fixed after this SHA (W2-0b `66cb05fa`) |
| Memory forgets delete with no question (I-8) | the owner's decision of 2026-11-16 | W2-A, in review |
| A microphone lost mid-session is never noticed (C1/A1) | high (panel) | W5-B, building |
| `./voice-os install` writes entries that cannot start without `.venv` and says it succeeded (D1); `check` exits 0 without the recognizer (D2) | high (panel) | W5-A, building |
| Opening a terminal in a folder and copying a file have no capability, and the limits do not say so (A2) | high (panel) | documents half in W5-E (building); capabilities in W5-H (planned) |
| Pages that describe an older commit: `docs/KNOWN_LIMITS.md`, `docs/USER_GUIDE.md` "Status", README names of controls | documents | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §9; W5-E |
| The requirement tables still show the `19b68814` statuses; `@@FINAL` placeholders in `docs/aios/` are unfilled | documents | [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §6 |

The panel findings were made on `820742e3`; the source files they name (`panel.py`, `handsfree.py`, `__main__.py`,
`ptt.py`, `cancel.py`, `runtime.py`, `keyactions.py`, `lifecycle.py`) are the same at `520d5234` (`git diff --stat
520d5234 820742e3` lists none of them; `listen.py` changed only in `capture_devices`, R11), so they hold for this
candidate too.

## 8. Approvals required

Only you can give these; the commands that follow each are in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) §2.

1. Merge the candidate into `main` (after the final edition names the final commit).
2. Push `main`.
3. Quit, start or restart Voice OS, and run the live sittings.
4. The effect guard's mode (off, observe or enforce).
5. Install or reload the Bridge add-on in Firefox, and turn the Bridge on.
6. Delete worktrees or branches.
7. Any package install or model download.
8. The decisions recorded in your name (the gate exception S18) or waiting for you (22 requirement rows, the earlyoom
   setting, the cost of the coding-agent sitting).

## 9. Not in this candidate yet

State read on 2026-11-27 at 15:32 MST (the run of `35652896` at 15:50) from `git`, `merged.txt`, `round_state.py` (saved as
`release-docs/round-state-C.txt`) and `CHECKPOINT.md` of the mission folder (`state/verification/mission-2026-11-25/`
in the main checkout; `state/` is not in the repository).

### 9.1 Merged into the integration branch after `520d5234`

| commit | what | its whole-suite run |
|---|---|---|
| `66cb05fa` | merge of W2-0b review-fixes-reliability: R3, R4, R5 (in part), R6, R10, R11 | – |
| `820742e3` | the integrator: `CHANGELOG.md` upgrade notes on the log files (R8) | PASS: 3802 passed, 10157 subtests, 987.59 s (`verify-820742e3/`) |
| `b1741c3b` | merge of W2-C bridge-challenge: the server proves the pairing token (add-on 0.3.0), a cap on the Bridge's connections, the pairing audit | – |
| `8ae433ac` | the integrator: the Bridge runbook for add-on 0.3.0 | stopped before the suite finished (by the coordinator) |
| `080bf045` | merge of W2-F budget-and-guards: R2, a per-day spend cap per provider, tests that may not reach the network or change `state/`, a capability coverage ratchet | – |
| `688296d0` | the integrator: `docs/AUTONOMY.md` describes the spend cap | FAIL: 1 failed, 1 error, 3855 passed (W2-F's network-guard test failed and a listening-honesty test of the WS03 voice file errored; the names are in `verify-688296d0/test-all/suite.log`) |
| `35652896` | "test(guards): the probe's socket fits any temp path; six order-dependent capabilities are never counted as run" | PASS: gate `--committed` exit 0; 3857 passed, 0 failed, 10273 subtests, 951.26 s, finished 15:45 (`verify-35652896/`) |

### 9.2 On their own branches, not merged

| batch | branch | what it holds | stage at 15:32 |
|---|---|---|---|
| W2-0a review-fixes-security | `fix/phase9-security` | SEC-1 to SEC-5, S8, R7, R12, R13; the installer's effects under enforce | fixing its first review's findings; 10 commits |
| W2-A confirm-forgets | `authz/confirm-forgets` | forgets ask first (I-8); retention from last use | in review, round 1; 7 commits |
| W2-G task-history | `feat/task-history-controls` | "export my task history" (its other items deferred) | in review, round 1; 2 commits |
| W2-B private-fields | `authz/private-fields` | card, CVV, IBAN and other private fields kept from AI processing | building; no commit yet |
| W2-D stop-anywhere | `feat/stop-anywhere` | `voice-os stop`, a Stop on the orb, `voice-os status` | started from `35652896`; no commit yet |
| W5-A first-run | `fix/first-run` | panel D1, D2, D8, A4 | building; 2 commits |
| W5-B mic-lost | `fix/mic-lost` | panel C1/A1, A6 | building; 3 commits |
| W5-E docs-first-run | `docs/first-run` | panel D4 to D7, A2's documents half | building; 3 commits |
| W2-E heard-right | (none) | the recognizer's confidence in decisions | deferred on 2026-11-27: its floor ships at 0 until you calibrate it at the microphone |

### 9.3 Planned, not started

- Wave 5, rest of the panel's findings: W5-C honest-outcomes (A3, A5), W5-D quit-cleanly (C2, C5), W5-F
  check-by-area (D3), W5-G composition-root-test (A7), W5-H (A2's capabilities; C3, C4, C6).
- Wave 3, runtime depth: W3-A1 step-outcomes, W3-A2 action-contracts, W3-B plan-recovery, W3-C targets-and-windows.
- Wave 4, everyday capabilities: W4-A web-research, W4-B dev-workflows, W4-C voice-ux, W4-D stop-while-working,
  W4-E documents-and-resume, W4-F orb-and-hints, W4-G measurements, W4-H route-by.
- The panel's lenses B (security) and E (release quality); a fact check of these documents.

The requirement rows of each batch are in [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §5. Every
merge changes the commit a release would have: these documents are refreshed, and the whole suite run again, at the
final commit.

## 10. How this report was made

From the six documents of this folder (edition 1, all describing `520d5234`), the batch records in `docs/status.d/`,
`git log` of `19b68814..35652896`, the mission folder's `merged.txt`, `CHECKPOINT.md`, `plan/WAVES.md`,
`panel/<lens>/result.json` and the `verify-<sha8>/` runs. Every commit named here was checked with `git cat-file`.
Nothing was run on the desktop, the microphone, the speakers or Firefox.
