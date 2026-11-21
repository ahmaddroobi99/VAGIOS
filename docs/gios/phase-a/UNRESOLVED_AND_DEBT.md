# Unresolved work, compatibility constraints and technical debt (Phase A)

**Code described:** `main` `99666f5`. **Written:** 2026-11-11 by Claude Code. Records were re-read on 2026-11-11
between 15:40 and 16:10 UTC; the S3 branches were still moving then. Items marked *(unverified)* were taken from a
record and not checked against the code or the machine.

## 1. Unresolved work

### 1.1 Live checks (MANUAL-PENDING: only Ahmad can run and mark them)

Everything below was built and tested on fakes; none of it has been accepted live (AGENTS.md §5).

| What | Steps / where | Source |
|---|---|---|
| S2 live checks: hands-free "Say Layla, approve submit" hint; add-on 0.2.2 in Firefox (covered controls, older Firefox, profile titles, private windows, prompt fields on chat sites and Gmail); OCR of the real install prompt's "Add" and the address bar in the throwaway profile; real Tesseract stopped mid-read; DeepSeek via OpenRouter on a real request | S2 report "Your steps" 1–3 | `docs/reports/S2_SECURITY_2026-11-11_REPORT.md` |
| MIC-06 … MIC-12 (Stop during several steps, no name no action, focus change while dictating, risky action needs approval, pause turns the mic off, a target in VS Code, restart and history) | `scripts/acceptance_guide.py MIC-06 … MIC-12` | `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` |
| M8.1 acceptance: live desktop, form, Firefox Bridge, microphone/Stop and coding-agent steps 1–7 | 7 steps | `docs/PHASE8_M8_1_ACCEPTANCE.md`; STATUS line 69 |
| Layla: her voice and name at the microphone, the spoken hands-free switch; `./voice-os install --autostart` to rename the menu and login entries | | STATUS line 13 |
| Add-on 0.2.1 and 0.2.2 in live Firefox | | STATUS lines 146, 156 |
| `./voice-os check` names DeepSeek; one autopilot goal and one "propose a change" answered by it | | STATUS line 181 |
| Benchmark suite run live (research task T12) | 36 workflows | `docs/reports/PHASE8_BENCHMARK.md`; `docs/research/autonomy_tasks.json` T12 |
| Human steps of the older integration (MANUAL-ACCEPTANCE.md: 121 numbered steps across 18 sections), Test A from the menu, Test E five times | | `docs/MANUAL-ACCEPTANCE.md`; KNOWN_LIMITS §3 item 2 *(may be partly done; no result recorded found)* |
| Phase 7 final acceptance (8 steps), hardware checklist (6) | | `docs/PHASE7_FINAL_ACCEPTANCE.md`, `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` |
| Live app idle/peak RSS, CPU and spoken Stop latency | | STATUS "Evidence and measurements" |

### 1.2 Decisions that are Ahmad's

From `docs/reports/S2_SECURITY_2026-11-11_REPORT.md` "Decisions that are yours":

1. **Add-on install tier.** Implemented as tier 3 ("approve submit", `installcap.py:192`); SPEC §9 lists "install an
   extension" at tier 2. To go back: `git revert --no-edit 7924f7b 8636a23` (proved clean: 886 tests on the reverted
   tree). The directive says to keep `approve submit` unless repository policy decides otherwise, so this stays a
   decision, not a Phase C item.
2. **OpenRouter host pinning.** OpenRouter may run a model at another company's host; pinning is stricter but fails
   over when the host is busy.
3. **One approval for a whole cloud fix job.** On a cloud route "fix the failing tests" stops after round 1 because
   its lease does not cover sending files (STATUS line 193).
4. **Title-only success.** A page checked only by its title still counts as a likely success (kept; author and
   reviewer recommend it).
5. **Branch and worktree clean-up.** The `fix/sec-s2-*`, `backup/sec-s2-*`, `tmp/sec-s2-addon-tier2-proof` branches
   and `s2-*` worktrees may be deleted. 90 worktrees are registered today (`git worktree list | wc -l`) and 24 local
   branches are not merged into `99666f5`.

Older open items still listed in the records *(status unverified)*: a one-time `chmod 700 state/` (MEM-001); the
earlyoom avoid list (needs sudo; SECURITY_REVIEW.md §4); rotating the API keys pasted in chat (handoff H2);
whether numeric token counts in private audit records are private (STATUS "Known limits"); tier 2 for unreadable
download destinations without the Bridge (STATUS "Known limits"); deleting old `state/debug/*.png` files (STATUS).

### 1.3 Work in progress on other branches (not touched)

Snapshot 2026-11-11 15:50 UTC (`git rev-parse`, `git log`, the batch records under
`state/backups/program/s2-2026-11-11/`). All three are based on `integrate/s2` `2983a55`.

| Branch | Tip | Items | State |
|---|---|---|---|
| `fix/sec-s3-autopilot-reporting` | `541f9bf` | size budgets lowered to 1945/1092; the check model's remark follows the code-made record and is labelled; a skipped step is not done and a missing run record is unknown; target app exit/reopen between steps (T8) | earlier tip reviewed "approve"; live check of the reply order MANUAL-PENDING |
| `fix/sec-s3-memory-durability-retention` | `4f0af71` | damaged row no longer stops the start; deleted memory file recreated private; damaged copies kept 7 days / 3 max; job folders 30 days / 50 max, output capped; page summaries expire after 7 days; credential-shaped addresses not kept; test gaps | "Batch complete, pending review"; targeted run 1033 passed (record) |
| `fix/sec-s3-process-and-git-hardening` | `1ec5b25` | force quit tier 3 with terminal work named; tier-0 git reads run nothing the repository config names (new `readgit.py`) | review "request_changes": `format.pretty` with `%G?` still makes `git log`/`git show` run `gpg.program` |

Also: `fix/p7-save` (`052c2cc`, "wip … do not merge as is", touches `makefiles`), and `feat/ps2-dev-gate`
(`eefa1f0` = PR #28 merged on GitHub on top of `99666f5`, no file change; the local `origin/main` was not fetched,
so whether `origin/main` is now `eefa1f0` is *unverified*).

### 1.4 Functional gaps still recorded

From `docs/KNOWN_LIMITS.md` §1.2 (dated 2026-11-02, `663e4fa`; re-checked here where a code location is given):

| ID | Gap | Re-checked at `99666f5` |
|---|---|---|
| FLOW-003, SEC-001 | `policy.gate` only in `Runtime._begin_step` | yes: one call site, `runtime.py:587` |
| FLOW-002, PLN-009 | no goal deadline or failure-behaviour field; fixed limits | partly closed: `longtask` budgets (Phase 11); ordinary plans still fixed (`orchestrator.py:59-60`, `autopilot.py:76-78`) |
| PLN-005 | several state vocabularies | yes, four (debt D5) |
| VOI-003 | no interrupting a spoken reply | no `interrupt`/`barge` code found |
| LLM-004, NFR-012 | credits logged, never capped; no CI | yes: no `.github/` |
| MEM-006 | `audit.jsonl` never rotated, no export | yes: no rotation in `audit.py`; S3 notes `tasks.sqlite3`, `schedules.json`, `audit.jsonl` still have no time limit |
| NFR-005 | no trace id across layers | yes: no `trace_id`/`span` in `src/` |
| INT-002, INT-008 | capabilities have no description, argument types, preconditions or version; packs unversioned | partly: the contract now requires `verify_level`, `method`, `expects`, `target_kind` (`contracts.py:214-241`); still no argument types or version |
| DEV-010, DEV-011 | no common coding-agent adapter, no worktree per agent task | agents are read-only jobs; no worktree per job (`agentjobs.py`) |
| CTX-006, CTX-010 | no source/confidence per observation; no account of uncertainty | partly closed: `ContextSnapshot.sources`, `perception.UIElement.confidence` |

Phase-programme gaps (`docs/PROGRAM_PHASES_8_12.md`): p9 region signatures not built and fused elements feed only
"what can i click" and "where is"; p8 supervision mid-step listening needs a live microphone session.

## 2. Compatibility constraints

What a Phase B/C change must keep working, or migrate explicitly.

| Constraint | Value at `99666f5` | Where enforced / read |
|---|---|---|
| `ptt.py` line budget | 1,945 lines; test cap **1,987** on `main`, **1,945** on the S3 branch and in the program rule | `tests/test_size_budget.py:14`; `S3_ADDENDUM.md` "neither may grow" |
| `autopilot.py` line budget | 1,092 lines; test cap **1,159** on `main`, **1,092** on S3 | same |
| `state/tasks.sqlite3` | schema **4** (`taskstore.py:49`, `PRAGMA user_version`); migrations are one-way (STATUS: "back up first") | `taskstore.TaskStore` |
| `state/context.sqlite3` | schema **2** (`contextstore.py:54`); one-way; `state/context-forgets.json` (names only, 600) | `contextstore` |
| Stored `ActionSpec` | `SPEC_FORMAT = 4` (`contracts.py:264`); older specs are refused and need a fresh plan | `ActionSpec.from_dict` (`contracts.py:406-411`) |
| `state/autopilot.json` | `FORMAT = 2` (`autopilot.py:96`) | `Autopilot.save` / load |
| `state/schedules.json` | `FORMAT = 1` (`schedules.py:66`); files from before S1 have no capability recorded and their commands are refused at fire time | `schedules` |
| `state/audit.jsonl` record | fields `task_id, goal, step_id, capability, arguments, tier, approval, outcome, verified, evidence, dry_run, read_only` (+ `action_id`, `target_identity`, `late`) (`runtime.py:845-875`) | read back by `recall.py`, `contracts.classify`/`result_from_records` (`contracts.py:515-548`), `supervise`, "what failed": **the audit format is an internal interface** |
| `state/approvals.jsonl` | ids, owner, capability, tier, digest; never arguments | `approvals.Broker._write` |
| Firefox add-on | **0.2.2** (`browser-extension/voice-os-bridge/manifest.json:4`), gecko id `voice-os-bridge@localhost`, Firefox ≥ 115; loopback HTTP on 127.0.0.1 with the token in `state/browser-bridge.token` (600) | `bridge.py` docstring; no protocol version constant found in `bridge.py` (grep) |
| Spoken grammar | every grammar word must be in the small Vosk model; phrase meanings fixed by `tests/fixtures/parse-golden.json` | `tests/test_voice_regression.py`, `tests/test_parse_golden.py` (do not run `scripts/parse_golden.py`) |
| Capability catalog | 145 capabilities, names stable; `docs/CAPABILITIES.md` must match `scripts/capability_catalog.py --check` | catalog script |
| Pack import rule | pack modules import only leaves at load time | `packs.py:13-16`, `tests/test_packs.py` |
| Config files | `config/agent.txt` line format (`name value`, `route <purpose> <providers…>`), `approved-roots.txt`, `cloud-models.txt`, `local-model.txt`, `spoken-names.txt`, `github-owner.txt`; `state/settings.json` | `report.load_settings`, `lifecycle` |
| CLI | `voice-os panel|listen|check|memory|hear|install|uninstall|autostart|bridge|run` | `__main__.py:32-45` |
| Package and names | package stays `voice_os`; the assistant is Layla; old wake names still work | `layla.py` docstring |
| Toolchain | Python ≥ 3.14 (`pyproject.toml`), pinned `vosk==0.3.45`, `anthropic==1.15.0`; `mypy --strict` on `src`, ruff rule set `E4 E7 E9 F B PLE`, line length 110 | `pyproject.toml` |
| Platform | X11 only (xdotool, wmctrl, xprop, override-redirect overlay); snap Firefox outside AT-SPI | ARCHITECTURE §14 |

## 3. Technical-debt register

Severity: **H** blocks or endangers the directive's next steps; **M** raises the cost of each change; **L**
housekeeping. Each row names its evidence and the plane it affects.

| # | Debt | Evidence | Plane | Sev | Suggested handling (Phase B decides) |
|---|---|---|---|---|---|
| D1 | `ptt.Actor` is the hub of everything: 1,945 lines, 46 imports, its own approvals and Stop | DEPENDENCY_GRAPH §3; `ptt.py:1070`, `1191` | P01/P07 | H | keep the budget; extract only by moving code *out*, behind tests, never into it |
| D2 | `registry` is the composition root: 38 module-level imports of implementations, 145 capabilities assembled at import | `tools/import_graph_output.md` | P06/P05 | M | a capability manifest (data) beside the registry, generated from it first, checked by test |
| D3 | Runtime import tangle: one 62-module strongly connected component; 174 deferred imports; 29 mutually dependent boundary pairs | DEPENDENCY_GRAPH §2, §4 | X | H | new contracts as a true leaf; no package moves |
| D4 | `contracts.py` is not a leaf (defers into `dictation`, `pagecontrol`, `targets`) and only `ActionSpec` is versioned | `contracts.py:451-478`; `SPEC_FORMAT` | X | M | new versioned contracts in a separate leaf module; `contracts.py` adapts to them |
| D5 | Four state vocabularies for the same lifecycle: `Task.status` (`awaiting_confirmation`, `verified`, `blocked`, `preview`, `expired`, `rejected`, `failed`, `cancelled`; `runtime.py`), `taskstore.STATUSES` (`created … awaiting_approval, running, verifying, completed, failed, cancelled, interrupted`; `taskstore.py:52-60`), `contracts.Outcome` (`succeeded, failed, blocked, cancelled, waiting_approval, unknown`; `contracts.py:51-58`), autopilot `done/failed/blocked` (`autopilot.py:306`) | grep | P07/P09/P12 | H | one typed execution state machine with mappings from each, tested; the directive's Phase B "execution state machine" |
| D6 | One `policy.gate` call site; four broker askers and the field-send path decide on their own | SECURITY_BOUNDARY_MAP §3 | P06 | M | a single authorisation decision function every path calls; tests that count call sites |
| D7 | Untrusted-data quoting is re-implemented per caller (`autopilot._data`, `agentjobs._as_data`, `supervise.quoted`, prompt rules in `taskplan`) | SECURITY_BOUNDARY_MAP §2 | P06/P03 | M | one `QuotedData` type that the model client accepts, with the strongest of the current rules |
| D8 | 60 of 145 capabilities verify by `self_reported` | `docs/CAPABILITIES.md` | P09 | M | an evidence interface; raise the effect-verified share, start with tier ≥ 1 |
| D9 | Configuration is untyped text: unknown keys and bad values silently fall back; no version, schema, validation report or precedence; limits are constants spread through code | `report.py:64-95`; `runtime.py:47`, `ptt.py:119`, `orchestrator.py:59-60`, `autopilot.py:76-78` | P03/P12 | M | a typed, versioned parameter schema that *reads* today's files and reports what it ignored; no behaviour change at first |
| D10 | No observability backbone: no `logging`, no trace/correlation id, no metrics, `audit.jsonl` never rotated, no tamper evidence | grep; `audit.py` | P12 | M | a correlation id carried by `ActionSpec` into the audit record; rotation; hash chain later |
| D11 | No CI; every gate is a local run serialised by a lock (277.7 s full suite) | no `.github/`; S2 report | X | M | Ahmad's decision (a new service is a gate) |
| D12 | Stale architecture records: `ARCHITECTURE.md` is "as of 663e4fa" (98 modules, 102 capabilities; now 123 files and 145), `KNOWN_LIMITS.md` dated 2026-11-02, `STATUS.md` 202 lines (AGENTS.md §2 says under 80) with a 2026-11-09 M8.1 header | the files' headers; `wc -l` | doc | M | Phase B rewrites the architecture page from this inventory; STATUS trimmed by its owner |
| D13 | Version strings disagree: `voice_os.__version__ = "1.0.0"`, `pyproject` `version = "0.1.0"` | `__init__.py:3`; `pyproject.toml:7` | X | L | one version source |
| D14 | Prototype `voice-os listen` path (`engine`, `dictate`, `session`) has no tiers, approvals or field proof | `dictate.py` docstring; `__main__.py:200` | P01/P06 | M | Ahmad decides: keep (documented) or retire |
| D15 | Interfaces only where AGENTS.md allowed a second implementation: one `Protocol` (`llm.ChatModel`); ASR, TTS, desktop, browser are concrete | grep `Protocol` | P01/P08 | L | add when the second implementation exists (AGENTS.md §4) |
| D16 | Hand-kept maps: test categories (`scripts/test_report.py`), `TRACEABILITY.md`, `tools/planes.tsv` (this phase) | | X | L | a test that every module has a plane and every test file a category |
| D17 | Agent jobs are read-only by instruction, not by an OS sandbox; refusing `state/` is not a read boundary for Codex | S2 known limits | P05/P06 | H | stays read-only; an isolation design is Phase B's, with Ahmad |
| D18 | Process escapes: a process that changes group or session escapes Stop | S2 known limits | P07 | M | documented risk; regression test of containment per directive P07 |
| D19 | Repository housekeeping: 90 worktrees, 24 unmerged branches, several superseded integration branches | `git worktree list`, `git branch --no-merged` | X | L | Ahmad's decision 5 |
| D20 | No measurement of coverage (no coverage tool installed), so "a test imports it" is the only per-module test signal | `python -c "import coverage"` fails | X | L | installing is a gate |
