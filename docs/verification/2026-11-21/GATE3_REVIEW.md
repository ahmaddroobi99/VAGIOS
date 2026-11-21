# GATE-3 safety review — PR #69 at `52c6ef8` (observe mode)

Reviewed 2026-11-21 against `main` `19b68814`. Three reads: this verification's own (merge mechanics, tests, a
benchmark, spot checks) and two independent reviewers who were given the code and the questions, not this review's
conclusions: one on execution authority and control flow, one on data, privacy, logging, resources, failure
handling and rollback. Their full reports: `state/verification/post-consolidation/gate3-review-authority.md` and
`gate3-review-data.md`. Line numbers are at `52c6ef8`.

**Decision: CONDITIONAL GO for isolated use; NO-GO for merging #69 as it stands or activating it in the live
session.** Observe mode never executes anything of its own and never changes authority, and it writes no argument's
value; both reviewers and this review agree. But it is not strictly non-blocking, it would push the real approval
history off disk, its live write rate is unknown, it has no operator off switch, and #69 cannot merge as it stands
under the append-only rule. Section 6 lists the conditions.

## 1. What #69 would add to main

#69's other commits (`2c26f743`, `52d50d2a`, `17812ed9`, `2289571d`, GATE-3 step 0) are already in `main` through
the consolidation. Merging #69 now adds exactly one commit, `52c6ef8` (2026-11-20 20:49): 39 files, +842/−54.

- `authgate.MODE` changes from `"off"` to `"observe"` (`src/voice_os/authgate.py:700`).
- `authgate.PRIMITIVES`: 65 effect primitives ("module.function" → kinds: keys, pointer, type, clipboard, spawn,
  signal, file_write, cloud_send, network, schedule, memory). Each calls `require(kind, where)` as its first
  statements; `tests/test_effect_guard.py` pins the list and the call sites.
- `EXEMPT` shrinks to Stop's key release (`desktop.Desktop.release_modifiers`); `procctl.send_signal` becomes a
  primitive; Stop's own actions and Voice OS's own helpers are listed in `INTERNAL` with reasons and pinned callers.
- In observe mode an effect with no live grant of its kind goes on, and the gateway's broker writes one
  `unauthorised_effect` line to `state/approvals.jsonl`.
- Test-only recorders (`tests/guard_recorder.py`, `tests/conftest.py`, on only with `VOICE_OS_GUARD_RECORD`).
- It appends GATE-3 decisions 7–12 and a test-log section to `docs/log.d/2026-11-19-aios-guard.decisions.md` and
  `.testlog.md`.

## 2. Observation, recommendation, approval request, execution

| Stage | What observe mode does |
|---|---|
| Observation | yes: for a call with no live grant of its kind it builds a record (site, kind, decision, owner, capability, grant ids; never an argument's value) and the trail writes it |
| Recommendation | none: nothing is proposed to the person or to the model |
| Approval request | none: it never asks, never creates, widens or spends a grant |
| Execution | unchanged: the primitive runs exactly as before, granted or not; only enforce mode (A9, not in #69) would refuse |

Both reviewers traced `require` (`authgate.py:854-878`) and its callers. It returns `None` and is called only as a
bare statement (AST pins, `tests/test_effect_guard.py:41-72`); only `Gateway.executing` sets the grant context
(`1273`, `1315`); it touches no gateway state (no authorise, ask, confirm, tier or lease); `Broker.unauthorised`
only appends a line; nothing in `src` reads the trail to decide anything. `MODE`, `EXEMPT`, `PRIMITIVES`,
`observer` and `witness` are reachable from no setting, environment variable, model output or page text
(`VOICE_OS_GUARD_RECORD` is read only by `tests/conftest.py`). The recorders load only in the test session.

## 3. Evidence

### Tests

The tests ran in a detached worktree at `19b68814`, with `git merge --no-commit --no-ff 52c6ef8` staged (git
reported no conflict; `git merge-tree` agreed). No merge commit was made.

| Run | main `19b68814` | main + #69 |
|---|---|---|
| Whole suite (same command, same lock) | 3,571 passed, 0 failed, 0 skipped; 9,761 subtests | **3,578 passed, 0 failed, 0 skipped; 9,832 subtests** (the 7 new `test_effect_guard` cases included) |
| pytest time; wall | 925.8 s; 15:43 | 857.2 s; 14:36 |
| Peak RSS of the test process | 1,334,388 KiB | 1,520,044 KiB |
| Major page faults; lowest free memory during the run | 1,067,820; 325 MiB | 214,517; 1,055 MiB |
| Gate | `--committed` over `4336587c..19b68814`: `commits`, `secrets` fail on imported history | `--base 19b68814` on the staged merge: **FAIL on `append_only` only** (the two on-main log files); mypy (185 files), ruff, catalog, contracts (56 + 1,483 subtests), size, categories, secrets, commits, mic, revert and logs pass; targeted not run (the whole suite ran) |

The main run was paging heavily (five times the major faults, a third of the free memory), so its time is not a fair
baseline and its peak RSS was capped by eviction. The A8 author's own run with recorders measured 1,525,288 KiB
(`docs/log.d/2026-11-19-aios-guard.testlog.md` on #69's branch). So the A8 test session probably uses some
0.15–0.2 GiB more than main's; the cause was not isolated. That is the test process, not the app. In the app, the guard's state
is a few module constants and bounded deques (finding 6 of the data review).

### The author's measurement (not repeated here)

`state/backups/program/aios-2026-11-18-phase3/gate3/measure-1.json` and `measure-1-summary.txt` (2026-11-20 20:07):
the whole suite under both recorders saw 1,782 guarded calls: 1,252 granted, 523 with no grant, 5 not live, 2 of a
kind the grant did not hold. Most of the 523 are unit tests calling a primitive directly. The author identified three
production paths that act without a live grant (`agentpipes._run` → `Board.start`, a pipeline's job clean-up, Stop
reaching the next cloud provider mid-send); step 2 (uncommitted in `aios-guard`, archived as
`archive/wt-aios-guard-2026-11-21`) gives them decisions. The data reviewer reported these files missing; they exist
at the path above.

### Cost per primitive call (micro-benchmark)

`authgate.require` timed in a separate process against the main + #69 tree, with a temporary trail
(`bench-guard-1.json`; median of 5 runs):

| Case | Per call |
|---|---|
| `MODE = "off"` | 68 ns |
| observe, live grant of the kind | 197 ns |
| observe, no grant, no observer (record built only) | 4.0 µs |
| observe, no grant, the real `Broker` trail (record written) | 62 µs |

The granted case used a stand-in `live()`; the real one also takes the gateway's lock (`authgate.py:1269-1271`),
which adds well under a microsecond when nobody else holds it. A trail line is about 240 bytes (237–314 with a
grant). Writing 10,000 lines left 1,496: the trail renames itself to
`approvals.old.jsonl` past 256,000 bytes and keeps one old copy.

## 4. The twelve review areas

| # | Area | Finding | Status |
|---|---|---|---|
| 1 | Execution privileges | no path grants, widens, substitutes or refuses authority; no question, tier or lease changes; arguments and return values pass through unchanged (authority reviewer Q2, Q3) | OK |
| 2 | Read-only guarantees | observe mode writes only the trail line; it changes no argument, return value or exception of the primitive (except as row 9 notes) | OK |
| 3 | Action interception | every listed primitive calls `require` first; reads stay unguarded by design (tier 0) | OK, coverage pinned by test |
| 4 | Data collection | one line per ungranted call: `where`, `kind`, `guard` decision, `owner`, `capability`, grant and approval ids, local time | OK |
| 5 | Privacy | names, closed sets and ids only; mode 600; links and FIFOs refused; no typed text, paths, URLs, titles or prompts. The in-memory record's `target` fingerprint is not written; keep it that way | OK |
| 6 | Memory | the broker keeps at most 200 history lines and 256 unwritten lines; no growth | OK |
| 7 | CPU | 0.13 µs extra per granted call, about 60 µs per ungranted call (benchmark) | OK |
| 8 | Logging behaviour | shares `state/approvals.jsonl` with the approval audit; at 1,600–2,200 observations nothing older survives; the live rate is unknown and the reviewers found frequent ungranted paths (pause/resume and media/volume status, every capability's `verify`, two window activations, PICK's clipboard read) | **RISK** (Medium) |
| 9 | Failure handling | the observer's errors are suppressed; building the record and the test witness are not wrapped; the trail lock may wait up to 0.2 s before the effect | Low risk |
| 10 | Stop and cancellation | Stop's own actions reach no guarded primitive (key release exempt; `CancelToken.cancel`, `_kill`, `Board.stop_all` → `_cancel` unguarded by design), and after Stop every held grant reads `not_live`, so later effects are recorded and run, never sooner. But a pipeline's later step writes two trail lines while holding `Pipelines._lock` (`agentpipes.py:305`, `319`; `agentjobs.py:891-892`), which Stop's `Pipelines.stop_all` also takes (`agentpipes.py:211`, `398`): with the trail lock busy, Stop can wait up to about 0.4 s more, on the GTK thread | **RISK** (Medium) |
| 11 | Crash recovery | recovery reads only `effects.jsonl`, which observe mode never writes; the trail's half lines are ended before the next | OK |
| 12 | Disable and rollback | a source constant only: edit `authgate.py:700`, restart every Voice OS process, change two test pins (`tests/test_authgate.py:2053`, `2812`); no setting or environment switch; the source rollback is untested | **RISK** (Low) |

## 5. Findings, most severe first

Severity is the effect if #69 merged with observe on in the live session. "Checked" means this review re-read the
cited lines at `52c6ef8` (or ran the benchmark) and found them as reported.

| # | Severity | Finding | Evidence | Source | Checked |
|---|---|---|---|---|---|
| 1 | **Blocker** (process) | Merging #69 as it stands edits two `docs/log.d` files that are on `main` (decisions 7–12 and a test-log section appended to `2026-11-19-aios-guard.*`), which AGENTS.md §2 forbids | `git diff 2289571d 52c6ef8 -- docs/log.d`; `scripts/gate.py --base 19b68814` on main + #69: `append_only` fails on exactly these two files (`gate-main-a8.out`) | this review | yes |
| 2 | Medium | Observations share `state/approvals.jsonl` with the approval audit; the trail keeps 256,000 bytes plus one old copy, so 1,600–2,200 observations leave no older approval record | `approvals.py:53`, `247-256`, `390-391`; benchmark: 10,000 writes left 1,496 lines | data F1, authority F6, benchmark | yes |
| 3 | Medium | Trail writes are synchronous, before the effect: about 60 µs, up to 0.2 s per call when the trail lock is busy, longer on a disk stall; on a pipeline's later step this happens under the lock Stop needs | `approvals.py:357-416`, `421`; `agentpipes.py:305`, `319`, `211`, `398` | authority F1, F2; data F3 | yes |
| 4 | Medium | The live write rate is unknown. The suite's fakes bypass most primitives, and real ungranted paths exist: pause/resume and media/volume status call `media.run_tool`; every capability's `verify` runs after its grant's block; two window activations come before a phrase grant; PICK's address read uses the clipboard | `ptt.py:438`, `441`, `1401-1409`; `runtime.py:897` vs `961`; `registry.py:926-945`; `ptt.py:862`, `1502` | data F2, authority F5 | partly (ptt, runtime) |
| 5 | Medium (for A9) | The guard is not at every spawn: `agents._spawn` (`subprocess.Popen`, reached by `run_open_agent` under OPEN_AGENT) and `lifecycle.raise_window`'s `xdotool windowactivate` are in neither `PRIMITIVES` nor `INTERNAL`; observe never records them | `agents.py:70-71`, `92-94`; `lifecycle.py:220-235` | authority F4 | yes |
| 6 | Medium (for A9) | "Live" ignores the grant's expiry and the step's time limit, so an overdue worker's effects still read `granted` | `authgate.py:1269-1271`, `1602-1604`; `runtime.py:911-926` | authority F3 | yes |
| 7 | Low | No operator off switch: `MODE` is a source constant; rollback is an edit of line 700, a restart of every Voice OS process and two test pins; the rollback is untested | `authgate.py:700`; `tests/test_authgate.py:2053`, `2812` | data F7, authority F9 | yes |
| 8 | Low | Containment is partial: the observer's errors are suppressed, but `live()`, `observation()` and the test witness are not wrapped (none can raise with today's grants) | `authgate.py:862`, `868-870`, `875` | data F4, authority F7 | yes |
| 9 | Low | The saved line drops D1 fields (`ts`, `mode`, `effects`, `correlation_id`, `verdict`, `target`), writes local time without a zone and always `tier: 0`; nested primitives count twice (`click_word`→`click`, `_ask_model`→`_ask_prompt`); `voice-os run` keeps its observations only in memory | `approvals.py:251-255`; `desktop.py:166-168`; `llm.py:397-502`; `__main__.py:292-316` | data F5, F6; authority F6 | partly |
| 10 | Low | `assistant._create` (the SDK send) is pinned where it is, but nothing pins who calls it | `assistant.py:149`, `186-189`; `tests/test_consent_fixes.py:676-694` | authority F8 | no |
| 11 | Info | Privacy: no defect. Names, closed sets and ids only; mode 600; links and FIFOs refused. Keep the in-memory `target` fingerprint (an unkeyed SHA-256) out of any file | `approvals.py:251-255`, `392-399`; `contracts.py:344-347` | data F8 | yes |

The reviewers' A9 notes (cleanup kills through the guarded `Board.cancel`, `_paste` and `type_text` calling the
guarded `key`, broad `except Exception` blocks that would hide enforce refusals) do not matter in observe mode and are
left to step 2.

## 6. Decision and conditions

By the brief's rules: observe mode cannot bypass approvals, perform an unauthorised action or expose sensitive data,
so it is not a NO-GO on those grounds. It *can* lengthen Stop on one path and it degrades the approval audit trail,
and no live activation has been authorised. Hence:

- **Isolated use: GO.** Running #69 in a worktree, its tests and its measurement is safe (section 3).
- **Merging #69 as it stands, or activating observe mode in the running Voice OS: NO-GO.** A merge changes the live
  behaviour at the next restart, because `MODE = "observe"` is in the source.

Conditions before observe mode runs live:

1. Move A8's decisions and test-log sections into new `docs/log.d` files (finding 1).
2. Make the observer non-blocking: one non-blocking lock try or a background queue, never a wait on the effect path;
   add a timed Stop test with the trail lock held (finding 3).
3. Give observations their own bounded file, or aggregate them, so the approval history keeps its retention
   (finding 2).
4. Add an off switch that can only lower the mode (a setting or an environment variable read once), with a test, or
   ship with `MODE = "off"` and turn observe on through that switch (finding 7).
5. Wrap the whole observe branch so it can never fail an effect, with tests for a raising observer and a raising
   record (finding 8).
6. Ahmad's explicit word to run observe mode in his session for a stated period, with the trail growth tallied by
   `where`, `kind` and `decision` afterwards (finding 4).

Findings 5, 6, 9 and 10 belong to step 2 and A9; they do not block observe mode.

### The merge decision for Ahmad

| Option | What happens | Recommendation |
|---|---|---|
| A. Keep #69 open | GATE-3 step 2 resumes in `aios-guard` (its uncommitted work is archived) and meets conditions 1–5 first | **recommended** |
| B. Merge with `MODE = "off"` | after condition 1 and a one-line change, the `require` calls and their pins land with no live change; observe is switched on later as its own decision | acceptable |
| C. Merge as it stands | observe mode runs in the live Voice OS from its next restart, with findings 2–4 open | not recommended |

No option is taken without Ahmad's explicit choice.
