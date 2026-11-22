# Final security review

**Canonical for the release.** What protects the person, where it is in the code, what evidence shows it works, and
what is still open. Written 2026-11-21 against `main` `19b68814`; `file.py:line` is under `src/voice_os/` at that
commit. This review collects and checks the reviews that exist; it is not a new penetration test. Figures that
depend on the release commit carry a `@@FINAL` placeholder.

Sources: [GATE2_FINAL_VERIFICATION.md](GATE2_FINAL_VERIFICATION.md) (GATE-2 certification, three independent
reviews, four mutation rounds), [GATEWAY_INVENTORY.md](GATEWAY_INVENTORY.md) (the 66 acting paths),
`docs/verification/2026-11-21/GATE3_REVIEW.md` and `FINAL_INTEGRATION_CERTIFICATION.md` §4–5 (on the local branch
`verify/post-consolidation`), [FINAL_ARCHITECTURE.md](FINAL_ARCHITECTURE.md) §5, §10, §13, and the source.

## 1. Release identity and the effect guard

| Item | Value |
|---|---|
| Release commit | @@FINAL:release-commit@@ |
| `authgate.MODE` at the release | @@FINAL:effect-guard-mode (off / observe / enforce) and the commit that set it@@; at `19b68814` it is `"off"` (`authgate.py:699`) |
| GATE-3 conditions met at the release (GATE3_REVIEW.md §6, conditions 1–6) | @@FINAL:gate3-conditions (which of 1–6 hold, with evidence)@@ |
| Ahmad's word for observe mode in his session | @@FINAL:observe-mode-authorisation (yes with date, or not given)@@ |

With the guard off, the declared effects of a capability are a contract checked by tests and recorded in every audit
record, not a check at each primitive: an effect reached outside `Gateway.executing` or `phrases.acting()` is not
refused by the guard. GATE-2 moved every known acting path onto the gateway (66 rows of GATEWAY_INVENTORY.md); the
guard is the second line.

## 2. Assets and threats

| Asset | Threat | Where it would come from |
|---|---|---|
| The person's files, settings, messages, forms | an action the person did not approve, or on the wrong target | a misheard phrase, a model plan, page or file text, a changed window between approval and action |
| Private text (screen, pages, files, dictation, command output) | disclosure to a cloud model the person did not consent to | autopilot rounds, summaries, plans, coding-agent jobs |
| Control of the desktop | Voice OS keeps acting after Stop; keys left held | a slow helper, a late worker, a pipeline thread |
| The audit trail | missing, false or lost records ("completed" that did not happen) | crashes, full disks, races between writers |
| Credentials (`~/.config/voice-os/.env`) | leakage into prompts, logs or memory | text that contains key-shaped values |
| The machine | privilege escalation, destructive commands, runaway resource use | allowlisted commands, coding agents, model output |
| Loopback services (Bridge, Console) | another local page or process drives or reads them | a web page in the browser, another local user process |

## 3. Controls, with code and evidence

| Control | Code | Automated evidence (green at `19b68814`) | Live evidence |
|---|---|---|---|
| Tier computed in code from capability and arguments; never from a model or a page | `registry.tier_for` (`registry.py:325-343`); `authgate._decide` floor (`authgate.py:1238-1247`); `authz.OWNER_TIERS`, 25 pairs (`authz.py:107-130`) | capability-registry area 124 passed; `test_c1_contracts`, `test_c1_owners`, `test_c0_ratchets` (gate `contracts`: 56 passed, 1,483 subtests); `test_equivalent_tiers` | none needed for the rule; behaviour pending (E4) |
| Deny by default: a name not in the registry cannot run; an owner pair not in the table fails closed | `registry.py:1`; `runtime.py:621-624`; `authz.owner_tier` (`authz.py:135`) | `test_c1_owners`, `test_actor_gateway` | — |
| Tier 4 is never offered an approval; `sudo`, `su`, `pkexec` are tier 4 | `authz.verdict_for` (`authz.py:151-164`); `registry.py:329-334`; `commands.py:97` | `test_injection`, `test_click_tiers` | — |
| Approval bound to the exact action: capability, arguments, target, tier, preview digest; single use; 15 s | `approvals.py:56-77`, `:169-185`; `runtime.py:49`, `:549`, `:1043-1046`; `contracts.ActionSpec.digest` (`contracts.py:436-443`) | consent-and-approval area 517 passed; `test_target_binding`, `test_task_approvals`, Scenario05 | MANUAL-PENDING (E6: HW-4.4, HW-4.5, HW-5.1–5.3) |
| Target and context re-checked after approval, immediately before acting | `runtime.py:871-890` | `test_bound_targets`, `test_target_faults` | pending (E6) |
| Tier-3 "approve submit" for submit, send, publish, delete, install, agent jobs | `approvals.PHRASES` (`approvals.py:48`); `pagecontrol.pick_tier` (`pagecontrol.py:835-853`); `agentjobs.py:1396` | `test_form_submit`, `test_send_verification`, `test_addon_prompt` | pending (E6: HW-4.5) |
| Untrusted text is data: pages, files, OCR, model and agent answers cannot add capabilities, raise permissions or approve | `taskplan.build_plan` checks (`taskplan.py:290-293`); `stepcheck.check_step` (`stepcheck.py:83`); approvals only from the person's words (`approvals.py:48`) | `test_injection`, Scenario10 | pending (E4) |
| Cloud sends need the configured consent, bound to route and content kinds; a part whose switch is off is replaced whole; fail closed on a missing or doubtful `config/agent.txt` | `consent.Gated.ask` (`consent.py:527-598`); `consent.compose` (:304-327); `report.load_settings` (`report.py:118-144`); `cloudsend.route_tier` (`cloudsend.py:40-43`) | `test_cloud_consent`, `test_autopilot_private_text` (B1, 33 tests), sweep (14), `test_consent_fixes`, `test_cloud_disclosure` | no live provider call checked |
| Key-shaped values scrubbed from prompts and logs; keys only from the environment or a mode-600 file | `llm.scrub` (`llm.py:166`, :353-355); `taskplan.py:282-285`; the key file is ignored when group or others can read it (`assistant.py:81-90`) | `test_secret_withholding`, `test_injection` | — |
| No unrestricted shell: argument lists only; the command allowlist refuses pipes, quotes, redirection, chaining and the `NEVER` programs | `commands.parse_line` (`commands.py:326-345`, :97) | `test_commands` | — |
| Stop: cancel token, grants revoked, pipelines and jobs stopped, held keys released, then the record | `Actor.halt` (`ptt.py:1027-1061`); `cancel.py:201-220`; `agentjobs.py:1030-1044`; `desktop.release_modifiers` (`desktop.py:193-198`) | stop-and-cancellation area 139 passed; `test_cancel_safety`, `test_step_tokens`, `test_helper_tracking`, Scenario07–08 | MANUAL-PENDING (E1–E3); Stop-to-last-effect latency never measured (target < 500 ms) |
| Effect log: `attempted` written and fsync'd before the effect, or the effect does not run; dead writers' attempts recovered as unknown | `authgate.py:1133-1137`, :615, :873 | `test_effect_events`, `test_gateway_concurrency`, `test_faults` | — |
| Restricted modes: read-only blocks tier ≥ 1 and memory changes; dry run runs nothing | `authz.verdict_for` (`authz.py:156-159`); `runtime.py:339-349`; `policy.persists` (`policy.py:50-52`) | `test_readonly_strict`, `test_readonly_confirm_gap` | — |
| Reversible file changes: write-ahead journal, no-replace renames, identity checks, undo, crash recovery | `filejournal.py:51-73`, :303-406, :446, :568-662; scope the home folder minus protected paths (`fileplan.py:8-15`, :172-185, :274-316) | recovery-and-rollback area 211 passed; `test_fileops`, `test_organize`, Scenario06 | MANUAL-PENDING (E7) |
| Loopback services: Bridge (token, Host, `moz-extension://` Origin, size limits, no action verbs); Console (token per run, Host, same-origin, GET only, CSP) | `bridge.py:44-63`, :389-397, :432; `console/security.py:24-110`; `console/server.py:45-49`, :152-159 | `test_bridge_protocol`, `test_console_server` | Bridge BLOCKED (not paired, D1) |
| Hardened git for Studio, Theater and project reads: hooks, fsmonitor, gpg, ssh and transports disabled; lazy fetch off | `readgit.prepare` (`readgit.py:33-124`) | `test_hostile_repos` (fails on the code before its fixes), `test_aios_isolation` | — |
| Local apps cannot act: Studio and Theater import no desktop or keyboard module; only read-only git starts | `tests/test_aios_isolation.py:26-116` | the same | — |
| Coding agents run read-only: Claude in plan mode with read tools; Codex in a read-only sandbox; tier 3; 1,200 s, 16 MB caps | `agentjobs.py:266-276`, :82, :96, :890-895 | `test_agentjobs`, `test_agentpipes` | MANUAL-PENDING (E3); Codex sandbox read scope unverified (`agentjobs.py:36-37`) |
| New state files 600, folders 700 | `paths.py:29-61` | `test_private_state` | — |

## 4. Independent review record

| Review | Result | Where |
|---|---|---|
| GATE-2: authorisation, consent, C2 (effect log and concurrency); five rounds | all three **PASS** at re-check 4 (`0147375`); every finding above Low fixed with a test that fails on the commit before its fix | GATE2_FINAL_VERIFICATION.md §5 |
| GATE-2 mutation testing, four rounds | 17, 38, 48 and 57 mutations each caught by some suite (equivalent mutants aside) | GATE2_FINAL_VERIFICATION.md §4 |
| GATE-2 independent tests (B1, B2 and sweeps, 68 tests from Ahmad's requirements) | 14 defects found, all fixed | GATE2_FINAL_VERIFICATION.md §5 |
| GATE-3 observe mode (#69 at `52c6ef8`), three reads | **CONDITIONAL GO for isolated use; NO-GO** to merge as it stands or run live | GATE3_REVIEW.md §6 |
| RC1 reviews (auth, web, nav, arch) on the AIOS apps | approve / approve with fixes, conditions done | [RC1_REPORT.md §4](RC1_REPORT.md) |

## 5. Open findings

Severity is the effect on the person if the release shipped with the finding as it is. "Status at the release" is
for the coordinating session to fill.

| # | Severity | Finding | Evidence | Status at the release |
|---|---|---|---|---|
| S1 | **High (process)** | No safety property has been shown on the live desktop: Stop, approvals, rejection, changed targets, rollback, the Bridge. All evidence is on fakes | FINAL_ACCEPTANCE_MATRIX.md: 0 run by a person | @@FINAL:S1@@ |
| S2 | Medium | Stop-to-last-effect latency never measured live (AGENTS.md §4 target < 500 ms) | no record | @@FINAL:S2@@ |
| S3 | Medium | A spoken Stop is not heard while a step runs: hands-free capture is suspended during the action worker and speech; only the button, Escape and typed Stop are independent | `SYSTEM_DESIGN_CURRENT.md` §5; `panel.py:889-894`, :944-946 | @@FINAL:S3@@ |
| S4 | Medium | The effect guard is off: an effect reached outside the gateway is not refused | `authgate.py:699`, :766 | @@FINAL:S4@@ |
| S5 | Medium (if #69 merges as it stands) | Observe-mode observations share `state/approvals.jsonl`; 1,600–2,200 of them push the approval history off disk | GATE3_REVIEW.md finding 2; `approvals.py:53`, :379-380 | @@FINAL:S5@@ |
| S6 | Medium (if #69 merges as it stands) | Synchronous trail writes before the effect, up to 0.2 s when the trail lock is busy, on a path Stop also needs (`Pipelines._lock`) | GATE3_REVIEW.md finding 3; `agentpipes.py:211`, :305, :319, :398 | @@FINAL:S6@@ |
| S7 | Medium (for enforce) | The guard is not at every spawn: `agents._spawn` (`agents.py:70-71`) and `lifecycle.raise_window`'s `xdotool windowactivate` (`lifecycle.py:220-235`) are in neither list of #69 | GATE3_REVIEW.md finding 5; this inventory's process-start list (FINAL_ARCHITECTURE.md §13) names both modules | @@FINAL:S7@@ |
| S8 | Medium (for enforce) | "Live" ignores the grant's expiry and the step's time limit, so an overdue worker's effects read as granted | GATE3_REVIEW.md finding 6 | @@FINAL:S8@@ |
| S9 | Low | F1: a decision never asked (a proofread that changes nothing) leaves `requested` without an end, fixed by `da844438` (`Gateway.withdraw`) on `chore/finish-2026-11-21`, which goes to `main`; F2: read-back clipboard operations outside the gateway, open | `docs/log.d/2026-11-20-aios-e2e-scenarios.*` and its full record `SCENARIOS.md` (outside the repository; FINAL_TEST_REPORT.md §5); `da844438` and that branch's test log | @@FINAL:S9@@ |
| S10 | Low | A local model request already in flight is not interrupted by Stop (no budget passed); its late answer is discarded | `llm.py:648-649`; `consent.py:570-571` | open (design) |
| S11 | Low | The Bridge server has no cap on concurrent connections (the Console has 32); each request still needs the token | `bridge.py:343-344`, :389-397 | open |
| S12 | Low | Approval-trail lines that cannot be written are kept up to 256, then dropped and counted as lost | `approvals.py:334-336`, :413 | open (design) |
| S13 | Low | An undo's verification counts a file back when its identity is at the old name; it does not test the moved name separately, though its evidence text says so | `filejournal.py:687-695`; `fileops.py:554` | open |
| S14 | Low | `voice-os studio <path>` on the command line is not confined to home (the web route is) | `studio/cli.py:21-28`; `studio/web.py:71-92` | open (person-invoked) |
| S15 | Low | Approved build and test commands run project-controlled code; Codex's sandbox read scope is unverified | `SYSTEM_DESIGN_CURRENT.md` §10; `agentjobs.py:36-37` | open (design) |
| S16 | Low | Retention: `audit.jsonl` is never rotated; Studio and Theater stores are never pruned; `session.json`, `profile.json` and drafts hold sensitive text | FINAL_ARCHITECTURE.md §9 | open |
| S17 | Low | An instance started from an agent session inside VS Code carries VS Code's AppArmor label and cannot control the browser's player (found on pid 243318). After the machine restarted on 2026-11-21 (06:26:56, and again 08:11:22), Voice OS runs as pid 3240, `unconfined` (read-only host query, 08:33) | FINAL_INTEGRATION_CERTIFICATION.md R3; `/proc/3240/attr/apparmor/current` | @@FINAL:S17@@ |
| S18 | Low (process) | The gate fails `secrets` (a test fixture's fake key in imported commit `e691027`) and `commits` (four imported commits without the trailer) over the consolidation range | AUTOMATED_VERIFICATION.md | Ahmad's exception: @@FINAL:S18@@ |
| S19 | Info | The Console's `/api/info` says `read_only: true` while the Studio and Theater app routes write their own stores | `console/server.py:253`; `studio/web.py:144-157`; `theater/web.py:82-91` | open (wording) |

No Critical finding is open in the code at `19b68814`, and none of the independent reviews left a High finding in the
code open. GATE3_REVIEW.md's finding 1 (Blocker, process) is about merging #69 as it stands, not about `main`.

## 6. Static effect surface

`scripts/arch_inventory.py` lists every module with a matched call site (static and incomplete; FINAL_ARCHITECTURE.md
§13): 26 modules start processes, 7 send signals, 7 open network connections or servers, and 40 write files. The
guard's primitive list (#69 has 65 primitives) should cover every process-start and network module that acts for a
capability; S7 names the two it missed. Re-run the scan on the release commit and compare with the guard's lists:
@@FINAL:primitive-coverage-check (result of comparing the scan's process/network modules with authgate's lists)@@.

## 7. Verdict

On the evidence at `19b68814`: the authorization design is implemented and independently reviewed; its automated
evidence is strong (three PASS reviews, mutation testing, 1,397 safety-category tests passing); no Critical or
High code finding is open. The release's safety is **not demonstrated on the live system** (S1–S3), and the second
line of defence is off (S4). Security sign-off for release therefore needs the safety sitting (HW-4.1–4.4) with a
measured Stop latency, and a decision on the guard mode. Final security status: @@FINAL:security-verdict@@.
