# Security review

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md));
human acceptance pending. This document collects the security reviews that exist and gives every finding of medium
severity or higher its status at `520d5234`. It is not a new penetration test. No security property here was shown on
the live desktop, the real microphone or the real Firefox: all evidence is automated tests on fakes.

## 1. In five lines

- One P1 finding is open at `520d5234`: asked "which is the official one", the add-on store answer can name a
  look-alike listing (SEC-1). Its fix is on a branch that is not merged (section 9).
- Also open in the code at `520d5234`: SEC-2, SEC-3, R2, R3 and R4 (P2), S3 and S8 (Medium), and the Bridge add-on
  trusting any local listener (Phase 7, S2). SEC-3 and S8 matter only once the effect guard is switched on; R3 and R4
  are fixed after this SHA. No Critical finding is known.
- Nothing installs, submits, sends or publishes without the words "approve submit", and tier 4 never runs. These
  rules are code, and the tests below pin them. Known exception: five memory forgets delete at tier 0 (section 4).
- The effect guard (the second line of defence) ships off. Turning it to observe or enforce is the owner's decision.
- No safety property has been shown live: Stop, approvals, rejection, changed targets, rollback and the Bridge wait
  for the owner's sitting ([docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md)).

## 2. The reviews

| review | who, when | code reviewed | verdict | record |
|---|---|---|---|---|
| Security review (dependency alerts, new code) | an autonomous Claude session, 2026-11-01 | `main` at `a249da6` | one High fixed in `c53feb7`; one Medium system recommendation left to the owner | [docs/SECURITY_REVIEW.md](../SECURITY_REVIEW.md) |
| Phase 7 security review | a Claude session, 2026-11-08 | `main` at `4b3efc8` | controls "at most automatically tested"; Bridge findings left open | [docs/PHASE7_SECURITY_REVIEW.md](../PHASE7_SECURITY_REVIEW.md), [docs/PHASE7_AUDIT_FINDINGS.md](../PHASE7_AUDIT_FINDINGS.md) |
| GATE-2 certification: authorisation, consent, effect log; three independent reviews, four mutation rounds | review agents of the GATE-2 run, 2026-11-18 to 2026-11-19 | certified at `7bf83ef`; re-check 4 at `0147375` | all three PASS; every finding above Low fixed with a test | [docs/aios/GATE2_FINAL_VERIFICATION.md](../aios/GATE2_FINAL_VERIFICATION.md) |
| GATE-3 review of the effect guard in observe mode (PR #69), three reads | the post-consolidation verification and two independent reviewers, 2026-11-21 | `52c6ef8` against `main` 19b68814 | CONDITIONAL GO for isolated use; NO-GO to merge as it stood or run live | [docs/verification/2026-11-21/GATE3_REVIEW.md](../verification/2026-11-21/GATE3_REVIEW.md) |
| Final integration certification | the post-consolidation verification, 2026-11-20 to 2026-11-21 | `main` 19b68814 | NOT CERTIFIED (no live acceptance; gate exception) | [docs/verification/2026-11-21/FINAL_INTEGRATION_CERTIFICATION.md](../verification/2026-11-21/FINAL_INTEGRATION_CERTIFICATION.md) |
| Final security review (collects the above; findings S1 to S19) | the finish run's documents batch, 2026-11-21 (`accff00a`) | `main` 19b68814 | authorisation design implemented and reviewed; safety not shown live; guard off | [docs/aios/FINAL_SECURITY_REVIEW.md](../aios/FINAL_SECURITY_REVIEW.md) |
| Phase 9 review, security lens | a review agent of the coordinator session of 2026-11-25, read-only | `git diff 19b68814 9f53bcfe -- src/` and four batches on `250b2449` | PASS-WITH-FIXES: one P1, two P2, two P3 | `state/verification/finish-2026-11-21/phase9/security.md` (main checkout; `state/` is not in the repository) |
| Phase 9 review, architecture and reliability | a review agent, 2026-11-25, read-only | the same range | PASS-WITH-FIXES: no P0 or P1, four P2, nine P3 | `state/verification/finish-2026-11-21/phase9/architecture-reliability.md` (same place) |

The two Phase 9 reviews read the code that is now in the candidate except four merges made after them:
chore/gate-claude-trailers (`918741f0`, the gate's `commits` check), fix/test-host-memory (`c8acafbd`, a test
fixture), and fix/integration-green (`69e13bd1` a test, `08e6ddf9` a runbook page). None of the four changes product
code under `src/`; none was read by a security reviewer.

## 3. Findings of medium severity or higher, and their status at `520d5234`

Severity is the reviewer's own word (High, Medium; P1, P2; S2). "Open" means: the code at `520d5234` still has it.
A fix on a branch that is not merged is not in the candidate.

### 3.1 From the Final security review (2026-11-21) and the GATE-3 review

| # | severity | finding | status at `520d5234` |
|---|---|---|---|
| S1 | High (process) | No safety property shown on the live desktop: Stop, approvals, rejection, changed targets, rollback, the Bridge | **Open.** 0 of 38 hardware checks run ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §7). Needs the owner's sitting. |
| S2 | Medium | Stop-to-last-effect latency never measured live (target under 500 ms) | **Open.** On fakes: `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second`. Live: HW-4.1, HW-4.2. |
| S3 | Medium | A spoken Stop is not heard while a step runs or while she speaks; only the Stop button, Escape and a typed stop are independent | **Open.** Planned in wave 4, batch W4-D stop-while-working (not started). |
| S4 | Medium | The effect guard is off: an effect reached outside the gateway is not refused | **Open by design.** The guard ships off (section 7); the mode is the owner's decision. |
| S5 (GATE-3 finding 2) | Medium | Observations shared `state/approvals.jsonl` and could push the approval history off disk | **Closed** at `b65eb86c` (merged with `ff150957`): observations go to their own bounded file `state/effect_guard.jsonl`. Test: `tests/test_effect_guard.py::ObserveContainmentTests::test_the_approvals_trail_keeps_its_retention`. |
| S6 (GATE-3 finding 3) | Medium | Trail writes before the effect, under the lock Stop needs (`Pipelines._lock`) | **Partly closed.** Observations never wait (`b65eb86c`; `tests/test_effect_guard.py::ObserveContainmentTests::test_stop_is_not_held_up_by_observations_while_the_trail_locks_are_held`). But A9 (`bbccd457`) added effect-log writes under the same lock on a pipeline's later step (Phase 9 R7, P3): **being fixed** in batch W2-0a. |
| S7 (GATE-3 finding 5) | Medium (for enforce) | The guard was not at every spawn: `agents._spawn`, `lifecycle.raise_window` | **Closed** at `bbccd457` (merged with `2e72f367`): `agents._spawn` is a primitive, `lifecycle.raise_window` an internal entry with its reason. Tests: `tests/test_effect_guard.py::PrimitiveTests::test_every_primitive_calls_require_first_with_its_kinds_and_its_where`, `tests/test_effect_guard.py::InternalEntryTests::test_the_internal_entries_are_pinned_by_literal`. |
| S8 (GATE-3 finding 6) | Medium (for enforce) | "Live" ignores the grant's expiry and the step's time limit, so an overdue worker's effects read as granted | **Open** (`authgate.py`, `live()` checks only the block, Stop and revocation). **Being fixed** in batch W2-0a. Must close before enforce is offered. |
| GATE-3 finding 4 | Medium | The live rate of observations is unknown | **Open: the owner's.** GATE-3 condition 6: his word to run observe mode for a stated period, with the trail tallied afterwards. |

The Low findings of the Final security review (S9 to S19) are listed there. Two changed since: S9's F1 is fixed at
`da844438` (`tests/test_e2e_scenarios.py::FindingF1NeverAskedDecisionTests::test_withdraw_ends_only_a_never_asked_decision_and_only_once`),
F2 was not re-checked for this edition; S18, the gate's `commits` and `secrets` failures over the consolidation range
`4336587c..19b68814`, was accepted as a one-time exception in the finish run's decisions of 2026-11-21
(`docs/log.d/2026-11-21-finish-2026-11-21.decisions.md`, item 2), taken in the owner's name under his directive of
that morning; his own line in [docs/aios/REMAINING_OWNER_ACTIONS.md](../aios/REMAINING_OWNER_ACTIONS.md) §4 is not
filled. The candidate's own range passes both checks ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §1.2).

### 3.2 From the Phase 9 reviews (2026-11-25)

| # | severity | finding | status at `520d5234` |
|---|---|---|---|
| SEC-1 | **P1** | "The official one" means "the only listing named exactly as said": an impostor under the short name is called official and the real add-on is ruled out | **Open.** Today's behaviour is pinned by `tests/test_addon_store.py::OfficialTests::test_which_is_the_official_one_names_the_exact_listing_and_its_publisher_and_opens_nothing`. The install itself still needs "approve submit". **Being fixed** in batch W2-0a. |
| SEC-2 | P2 | After a tie, saying "never mind" can pick a listing whose publisher is named "Never Mind"; the next question is the tier-3 install of that listing | **Open.** Nothing installs without "approve submit". **Being fixed** in batch W2-0a. |
| SEC-3 | P2 | The guard switch fails open with no message: an unknown `effect_guard` value, or any unrelated bad line in `config/agent.txt`, reads as off, and no surface says the guard's mode | **Open** (`report.read_guard`; pinned as off by `tests/test_effect_guard.py::GuardSettingTests::test_the_setting_reads_off_unless_it_says_observe_or_enforce`). Matters once the owner turns the guard on. **Being fixed** in batch W2-0a. |
| R1 | P2 | Tests read the machine's real free memory and swap when a fake Firefox starts | **Closed** at `c8acafbd` (merged with `1dccb53b`), test side only: `tests/test_host_isolation.py::HostMemoryTests::test_no_large_start_is_refused_for_the_hosts_memory`. The optional code-side follow-up (pass the test's `proc` in six `open_https` calls) is not done. |
| R2 | P2 | A connection cut mid-answer (`IncompleteRead`, `BadStatusLine`) raises out of the model chain; no reply, and the next provider is not asked | **Open.** **Being fixed** in batch W2-F budget-and-guards. |
| R3 | P2 | A spoken fill ("my address is 12 main street") can propose Firefox's own address bar as the field | **Open at `520d5234`.** Fixed in batch W2-0b (`3f37b6e1`), merged into the integration branch after this SHA, at `66cb05fa` on 2026-11-27. |
| R4 | P2 (plausible) | On a long form the 500-node walk reads Firefox's toolbars first; the last fields and the submit button can fall outside it (nothing is pressed) | **Open at `520d5234`.** Fixed in batch W2-0b (`589fc176`), merged at `66cb05fa` as R3. |

The P3 findings: SEC-4 (a rollback comment names the wrong switch), SEC-5 (listing names and publishers shown
unsanitized) and R7, R12, R13 are in batch W2-0a; R5, R6, R10, R11 were fixed in W2-0b (merged at `66cb05fa`, after
this SHA); R8 was fixed by the integrator in `820742e3` (after this SHA); R9 (pages that describe `250b2449`) is open
(section 9 of [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)).

### 3.3 From earlier reviews

| finding | severity | status at `520d5234` |
|---|---|---|
| `voice-os --dry-run run "…"` ran for real (2026-11-01) | High | **Closed** at `c53feb7`: `tests/test_cli_flags.py::FlagTests::test_flags_before_or_after_run_are_kept`. |
| earlyoom can end the desktop session by killing the session D-Bus daemon (2026-11-01) | Medium (system) | **Open: the owner's.** A system setting that needs `sudo`; the proposed change is in [docs/SECURITY_REVIEW.md](../SECURITY_REVIEW.md) §4. |
| `addon-trusts-any-listener`: the Bridge add-on hands its token and page contents to whatever listens on 127.0.0.1:47863 (Phase 7) | S2 by the auditor, S3 after confirmation | **Open** (p7-p8 NFR-002.3, MISSING). **Being fixed** in batch W2-C bridge-challenge. |
| `addon-js-and-gating-untested` (Phase 7) | S2 (test gap) | **Narrowed:** `tests/test_addon_js.py` exists at `520d5234`; whether it covers all the gating was not judged for this edition. |
| The running instance carried VS Code's AppArmor label (FINAL_INTEGRATION_CERTIFICATION R3) | Medium | A process note, not code: start Voice OS from the applications menu. The label of the instance running now was not read for this edition. |

## 4. Approval tiers

The tier of every step is computed in code from the capability and its arguments (`registry.tier_for`,
`authz.verdict_for`); a model, a page or a file never sets it. Tiers are SPEC §9's:

| tier | what | what happens |
|---|---|---|
| 0 | reads | runs |
| 1 | ordinary, reversible (open, scroll, an ordinary click) | runs, with visible status |
| 2 | a change on this computer that matters (save, close, run the project's tests, move files) | waits for "approve" |
| 3 | leaves the computer or is final (submit, send, publish, purchase, delete, install, a coding-agent job) | waits for "approve submit" |
| 4 | privileged (`sudo`, `su`, `pkexec`, security settings) | never runs: no words grant it |

The words are `approvals.PHRASES`: "approve" or "approve step" for tier 2, "approve submit" for tier 3, nothing for
tier 4. "yes" never approves. A grant is for one request, used once, bound to the capability, its arguments, its target
and its preview, and it expires (a step's question after 15 seconds, `runtime._APPROVAL_SECONDS`). The target is
checked again just before the action; if the window, tab, file or process changed, nothing runs.

Never done without a tier-3 "approve submit": submit a form, send a message or a chat, publish, purchase, delete
important data, install an add-on or an editor extension, press Enter or Space as a key, click a control whose label or
link names such an effect, force-quit a program, start a coding-agent job or pipeline, forget the task history.

Tests (all on fakes): `tests/test_approvals.py::BrokerTests::test_the_tier_decides_the_words`,
`tests/test_approvals.py::BrokerTests::test_a_grant_is_spent_once`,
`tests/test_approvals.py::BrokerTests::test_a_grant_cannot_be_moved_to_other_arguments_another_capability_or_a_higher_tier`,
`tests/test_approvals.py::BrokerTests::test_time_runs_out`,
`tests/test_approvals.py::RuntimeBindingTests::test_tier_four_is_never_asked`,
`tests/test_m2.py::RuntimeTests::test_privileged_argument_is_blocked`,
`tests/test_bound_targets.py::test_changed_window_cannot_receive_an_approved_click`,
`tests/test_target_binding.py::KeyTargetTests::test_enter_approved_after_another_window_came_into_use_is_not_pressed`,
`tests/test_click_tiers.py::CrossSliceTierTests::test_by_words_and_by_number_the_label_waits_for_approve_submit`,
`tests/test_commands.py::NamedEffectTests::test_a_publishing_name_waits_for_approve_submit_by_voice_and_in_a_plan`.
Live: HW-2.5, HW-4.4, HW-4.5, HW-5.1 to HW-5.3, all pending.

Known gaps at `520d5234`: five memory forgets and `discard_change` delete at tier 0 with no question (C1 finding I-8;
batch W2-A confirm-forgets, not merged); a repeated tier 0 or 1 command runs twice by design.

Untrusted text: web pages, files, OCR, model answers and coding-agent answers reach a model only as quoted data and
cannot add a capability, raise a tier or approve: `tests/test_injection.py::PageTextTests::test_commands_read_from_a_page_are_only_spoken`,
`tests/test_injection.py::ModelAnswerTests::test_a_model_answer_with_orders_is_spoken_and_runs_nothing`,
`tests/test_autonomy.py::LoopTests::test_text_on_screen_cannot_raise_what_the_agent_may_do`.

## 5. Cloud sends and consent

- Text leaves the computer only to a cloud model, and only when a provider key is present: keys come from the
  environment or `~/.config/voice-os/.env`. No key is in the repository. `providers local` in `config/agent.txt`
  keeps everything on this computer; the local model is always last in the chain.
- What may be sent is set by five switches in `config/agent.txt` (`report.SWITCHES`). As shipped in the repository:
  `cloud_page_text yes`, `cloud_command_output yes`, `cloud_screen_text no`, `cloud_files yes`, and
  `cloud_choice_text` absent (off). Project files and screen text go only after "approve", and the question names
  every model they may reach, in order.
- A part whose switch is off is withheld whole; if the route changed since the decision, nothing is sent; a
  `config/agent.txt` that cannot be read as written consents to nothing (`report.CLOSED`).
- Secret-looking lines are withheld and key-shaped values scrubbed from every cloud prompt (`llm.scrub`).
- Each cloud request adds a line to `state/logs/model-usage.jsonl`: provider, model, purpose, seconds, tokens and
  cost; never the prompt or the answer.
- Other network use: the add-on store lookup (addons.mozilla.org, tier 0, opens nothing), the YouTube results fetch
  (only the spoken query; `page_fetch no` turns it off), and the pages Firefox itself opens.

Tests: `tests/test_cloud_consent.py::RefusalTests::test_content_a_switch_does_not_let_go_is_not_sent_and_says_why`,
`tests/test_cloud_consent.py::RefusalTests::test_a_route_that_changed_since_the_decision_sends_nothing`,
`tests/test_cloud_consent.py::SendTests::test_providers_local_runs_on_the_local_model_with_nothing_sent`.
No live provider call was checked for this candidate.

Open: no spend cap at `520d5234` (batch W2-F adds one; it counts only the cost a provider reports). OpenRouter may
serve a model from a host other than its maker; nothing pins hosts (owner's choice). Whether audio may go to a cloud
speech provider is the owner's decision; recognition is local today.

## 6. Secrets

- Provider keys: from the environment or `~/.config/voice-os/.env`. A key file that group or others can read is not
  used, and Voice OS says why (`assistant.py`; `tests/test_autonomy.py::CloudModelTests::test_the_key_file_must_be_private`).
  `./voice-os check` says whether a key is found, never the key.
- Prompts and logs: key-shaped values are scrubbed and secret-looking lines withheld before any cloud request
  (`tests/test_secret_withholding.py::SharedPatternTests::test_each_shape_is_withheld_counted_and_scrubbed`,
  `tests/test_injection.py::SecretShapeTests::test_a_cloud_model_never_receives_a_token_a_key_or_a_password_in_an_address`).
- State files Voice OS creates are mode 600 and its folders 700
  (`tests/test_private_state.py::HelperTests::test_a_new_file_is_600_and_an_existing_file_keeps_its_mode_and_its_lines`);
  files and folders that already existed keep their mode.
- The gate's `secrets` check (`scripts/gate.py`, `voice_os.devgate`, pattern `voice_os.files.KEY_SHAPE`) scans every
  added line of every commit of a branch, the index, the working tree and the commit messages. At `520d5234` it
  passes over `19b68814..520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §1.2). It scans changes, not the
  whole tree.
- A scan of the whole tree, made for this document: the same pattern over all 815 files tracked at `520d5234`
  (`release-docs/B_key_scan.py`, output `release-docs/B-key-scan.txt` in the run's notes folder) found 47 key-shaped
  values: 46 in 16 test files (fixtures of the secret-withholding tests) and 1 in `docs/SECURITY_REVIEW.md`, which
  names the 2026-11-01 fixture. None is in `src/`, `config/` or `scripts/`. No test in the suite makes this scan
  (base SPEC-7.5, open).

## 7. The effect guard

What it is: the second line of defence behind the gateway (GATE-3). Every effect primitive (keys, pointer, typing,
clipboard, process start, signal, file write, cloud send, network, memory, schedule) calls `authgate.require` first.
In enforce mode an effect without a live grant of its kind is refused before it happens; in observe mode it is
recorded in `state/effect_guard.jsonl` (names and ids only, mode 600, bounded) and goes on; off does nothing.

How it ships: off. `authgate.LIMIT = "off"`; each composition root (`__main__`, `panel`, `engine`) passes the
person's setting, the line `effect_guard off|observe|enforce` in `config/agent.txt`, to `authgate.limit` once at
start. The shipped `config/agent.txt` has no such line, so the running Voice OS neither observes nor refuses. The test
suite raises it to enforce in every test (`tests/conftest.py`), so every test runs with the guard enforcing.

Tests: `tests/test_effect_guard.py::GuardSettingTests::test_the_shipped_limit_is_off_by_literal`,
`tests/test_effect_guard.py::GuardSettingTests::test_each_composition_root_passes_the_person_s_setting_on`,
`tests/test_effect_guard.py::ObserveContainmentTests::test_the_observe_branch_never_fails_an_effect`,
`tests/test_effect_enforce.py::EveryKindTests::test_1_default_deny_before_the_effect_itself`.

The mode is the owner's decision. Before enforce can be offered: S8 must close (W2-0a), SEC-3 must close (W2-0a), and
the real add-on installer must run under enforce (the Phase 9 security review found that `install_extension` does not
declare the key and typing effects its installer uses, so under enforce every real install would be refused; W2-0a).
Before observe runs live: the owner's word for a stated period (GATE-3 condition 6). Rollback: remove the line or set
`effect_guard off`, then restart Voice OS.

## 8. Other controls

| control | tests (on fakes) |
|---|---|
| No unrestricted shell: the model never gets a shell; command lines are argument lists Voice OS makes or allowlists (`commands.parse_line`) | `tests/test_clispeak.py::CapabilityTests::test_run_refuses_a_line_it_did_not_make_without_running_anything`, `tests/test_commands.py::NamedEffectTests::test_an_install_is_refused_by_name` |
| Coding agents run read-only (Claude Code in plan mode, Codex in a read-only sandbox), tier 3 to start | `tests/test_agentjobs.py::CommandLineTests::test_the_last_check_refuses_any_argument_list_that_could_write` |
| Hardened git for project reads: hooks, signature programs and transports disabled | `tests/test_hostile_repos.py::HostileRepositoryTests::test_a_signed_commit_does_not_run_the_repositorys_signature_program` |
| Bridge server: loopback only, pairing token, Host and Origin checks | `tests/test_bridge.py::BridgeTests::test_requests_without_the_token_from_a_web_page_or_for_another_host_are_refused`, `tests/test_bridge.py::BridgeTests::test_the_server_listens_on_loopback_only`, `tests/test_bridge.py::BridgeTests::test_the_pairing_token_is_private_and_kept` |
| Console: a token per run, Host and origin checks, GET only | `tests/test_console_server.py::test_every_api_route_needs_the_token` |
| Read-only mode changes only the audit records | `tests/test_readonly_strict.py::WholeSessionTests::test_a_read_only_session_changes_only_the_audit_sinks` |
| Stop: the step cancelled, helpers ended, grants revoked, held keys released | `tests/test_cancel_safety.py::StubbornHelpers::test_stop_ends_a_command_that_ignores_sigterm_and_its_last_effect_is_within_half_a_second` |

The controls with their code places are in [docs/aios/FINAL_SECURITY_REVIEW.md](../aios/FINAL_SECURITY_REVIEW.md) §3
(line numbers at `19b68814`).

## 9. What was not reviewed

- Nothing was reviewed live: no attack on the running Voice OS, the real Bridge, the real Firefox or a real provider.
- No penetration test and no fuzzing. Mutation testing was done for GATE-2 only.
- Dependencies: the last check of the dependency alerts was 2026-11-01 ([docs/SECURITY_REVIEW.md](../SECURITY_REVIEW.md)
  §1); no audit tool is installed and no network call was made for this edition.
- The Phase 9 reviews read `src/` only: the add-on JavaScript under `browser-extension/`, `scripts/` (the gate
  included, and its change `918741f0`) and `config/` were not in their scope.
- The 26 gateway exemptions (spec-milestones M2.E) have not been re-reviewed.
- Codex's read-only sandbox: what it may read was never verified (Final security review S15).
- The wave-2 fixes are reviewed on their own branches by their batch's reviewers; none is in this candidate, so none
  is judged here.

## 10. Not in this candidate yet

The security work below is on branches that are not merged into `520d5234` (state read on 2026-11-27 from
`state/verification/mission-2026-11-25/COORDINATOR_NOTES.md` and `merged.txt`):

| batch | branch | security findings it holds | state |
|---|---|---|---|
| W2-0a review-fixes-security | `fix/phase9-security` | SEC-1 to SEC-5, R7, R12, R13; S8; the installer's effects under enforce | 9 commits on its branch; R13 and the start-log line of SEC-3 left (its `result.json`: not done); not merged |
| W2-0b review-fixes-reliability | `fix/phase9-reliability` | R3, R4 (and R5, R6, R10, R11) | reviewed and merged into the integration branch at `66cb05fa` on 2026-11-27, after this SHA; its whole-suite run is not read yet |
| W2-A confirm-forgets | `authz/confirm-forgets` | forgets and `discard_change` ask first (I-8); `read_report` private in the audit log (I-7) | 6 commits on its branch; not merged |
| W2-C bridge-challenge | `feat/bridge-challenge` | `addon-trusts-any-listener` (NFR-002.3) | 4 commits on its branch; its round-1 reviews were cut off |
| W2-F budget-and-guards | `feat/budget-and-test-guards` | R2; a spend cap; tests never write the live `state/` | 7 commits on its branch; not merged |
| W2-B private-fields | `authz/private-fields` | passwords, payment and private fields kept from AI processing | not started at 10:09 MST on 2026-11-27 |

Each merge changes the commit this document describes. The statuses in section 3 hold for `520d5234` only.
