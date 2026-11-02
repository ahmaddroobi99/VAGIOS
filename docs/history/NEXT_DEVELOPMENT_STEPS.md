# Next development steps

> **History.** Superseded by [docs/SYSTEM_DESIGN_HANDOFF.md](../SYSTEM_DESIGN_HANDOFF.md) and [docs/STATUS.md](../STATUS.md). Kept unchanged below as a record.

## After the agent-engine session (2026-11-01 afternoon, branch `feat/agent-engine-2026-11-01`, local)

| Phase (brief) | State | Evidence | Not done |
|---|---|---|---|
| 2 Model integration | COMPLETE | one llm.py chain, spares, cost/latency log, cloud_files; tests | GPT-4o needs account credit |
| 3 Structured planner | COMPLETE | taskplan.py; completeness/steps/dependencies checked by code; live runs | plan quality varies with the model (3 weak GPT-4o plans) |
| 4 Execution engine | COMPLETE on fakes | test_engine 14, target sentence end to end on fakes | real desktop |
| 5 Browser intelligence | EXISTING + PR #4 (YouTube 1–10, reports) | earlier tests | DOM bridge not installed; form filling needs values from you |
| 6 Desktop intelligence | EXISTING | earlier tests | dialogs beyond menus and forms |
| 7 Verification/recovery | COMPLETE | capability verify + evidence check; retry/replan/skip | screenshots are not sent to the model (cloud_screen_text off) |
| 8 Coding agent | EXISTING + fix job as a plan step | target scenario on fakes | ClassroomOS not approved here |
| 9 Testing | 701 tests | TESTLOG 2026-11-01 | microphone, live desktop |

**Live checks once the account has credit (≈ 15 min, you at the desk):**
1. `./voice-os run "autopilot open youtube and play the second kalman filter tutorial"`: expect the plan said first, then the second result playing.
2. Approve ClassroomOS in `config/approved-roots.txt`, open its folder, then: `./voice-os run "autopilot open GitHub, find my ClassroomOS repository, inspect its current status, open it in VS Code, run the tests, fix the failures, and tell me what changed"`. Approve twice. Expect the outcome check's answer and "Every part … checked".
3. `./voice-os run "autopilot organize my downloads folder"`: expect "cannot" or "Not done …", never a false "done".

**Next five priorities**
1. Human acceptance: MIC-06–12, guide steps 21–40, and the live checks above.
2. Persist the engine's session (plan, parts, position) so "continue the task" after a restart resumes the whole plan, not only the last run of steps.
3. A per-purpose router: a cheap model for plans and checks, GPT-4o for code changes; measure plan quality on a fixed goal set (scratchpad `plan_eval.py` as a script in the repo).
4. Browser: the DOM bridge (add-on install is your decision) for reliable clicks and form fields; screenshots to the model only with consent.
5. Review the merge: PR #4's command allowlist and autopilot defaults against AGENTS.md before main.

---

## Earlier: after the 2026-11-01 roadmap session (branch `feat/aios-roadmap-2026-11-01`)

Evidence: docs/TESTLOG.md (2026-11-01), docs/ACCEPTANCE_REPORT.md, docs/PERFORMANCE_REPORT.md, docs/SECURITY_REVIEW.md.

| Area | Status | Proven | Not proven |
|---|---|---|---|
| Dry runs from the command line | COMPLETE (bug fixed) | flag tests; a two-step dry run starts nothing | — |
| Page summary without a model | COMPLETE (fallback) | tests; live W4 summary 16:05 UTC | quality on OCR text of long pages is weak |
| W4 "… and summarize its read me" | COMPLETE in plan and typed live | 4 verified steps live; dry run | by voice 1/6 ("classroom" unheard) |
| W5 project summary in Mousepad | COMPLETE on fakes with real git | tests | live Mousepad |
| Short help with topics | COMPLETE | tests; synthetic 12/12 | MIC-01 with the microphone |
| Memory headroom before Firefox / VS Code | COMPLETE | tests on fake /proc | a real near-OOM moment |
| Wake word before a sentence; "AIOS, start dictation" | COMPLETE (synthetic) | tests; synthetic 6/6 | microphone |
| Automated acceptance harness | COMPLETE | scripts/acceptance_auto.py records | not human acceptance |
| Spoken names in the grammar; "which to vs code" slip | COMPLETE (synthetic) | W4 by voice 6/6, voice_eval sentences 6/6 | microphone |
| Dictation punctuation (n-best) | IMPROVED | synthetic 24/32 exact (was 19/32); acceptance 10/12 | microphone; word errors remain |
| Move a download / move it back | COMPLETE on scratch folders | tests (approval names the file, never over a file, inode-checked undo) | live |
| Retry hint after a failed step | COMPLETE | tests | — |

**Live checks to run (≈ 10 min, you at the desk):**
1. W5: `./voice-os run "open a text editor and write a summary of my current project"`. Expect Mousepad in front with `voice-os-summary-….md`, and the file in `state/reports/`.
2. W3: click into a scratch text box, then say "AIOS, start dictation", "hello world period", "stop dictation".
3. W1: "AIOS, what can I say?" (short overview), then "help with code".
4. W4 by voice: "AIOS, open GitHub, find my classroom os repository, and summarize its read me". Expect the name to be misheard (known; see priority 2).

**Next five priorities**
1. **Human acceptance**: MIC-06–12, guide steps 21–40, and the live checks above (also "move my newest download to my documents folder" → approve → "move it back" → approve).
2. **Better summaries without a model**: take the README or article lead from the page structure (bridge add-on or accessibility text) instead of OCR lines; or a model once memory allows.
3. **earlyoom avoid list** (needs approval) and an hours-long soak (`scripts/soak.py 120`) with Firefox, VS Code and the panel listening.
4. **Reconcile with PR #4**: `git merge-tree` shows one code conflict, in `codehelp.py` (summarize_page: PR #4 sends page text to the agent model, this branch falls back to key sentences), plus the docs. Review PR #4's cloud and command-allowlist parts against AGENTS.md first.
5. **Names not listed in spoken-names.txt**: offer to add a repository name when "find my … repository" fails twice. Measure the grammar size and accuracy cost before adding many names.

---

## Earlier: after the 2026-10-31 autonomous session

### Where each area stands

| Area | Status | What is proven | What is not |
|---|---|---|---|
| Adaptive local model selection | COMPLETE (code) / BLOCKED (real model) | Stub-server tests; live read-only discovery against this Ollama | No installed model fits in free memory (qwen3:4b needs ≈ 3.6 GB) |
| One approval broker | COMPLETE | Unit + actor tests; Stop-drops-plan bug reproduced and fixed | — |
| Multi-file fixes (propose → diff → approve → all-or-none apply → tests → undo) | COMPLETE with stub model | Real pytest runs on disposable projects; rollback, conflict, Stop tests | Real model edit quality unknown |
| Orchestrator validation before run; tiers stored | COMPLETE | Tests; "open git hub and run apt upgrade" bug reproduced and fixed | — |
| Keyboard menus | PARTIALLY COMPLETE | Fake-desktop tests | Live check in Mousepad/Firefox/VS Code (procedure below) |
| Firefox page bridge (DOM) | PARTIALLY COMPLETE | Loopback protocol, auth, schema, click integration tests; JS syntax-checked | Add-on not installed; never run in Firefox |
| Voice regressions | COMPLETE for synthetic voices | Piper→Vosk eval; vocabulary check | Real microphone MIC-06–12 |
| Strict typing / lint | COMPLETE | mypy strict 0 errors; Ruff (correctness set) clean | Ruff style rules not adopted |
| Developer scenario end to end | COMPLETE on fakes | GitHub → repo → VS Code → tests (approve) → explain → fix → apply → tests pass | Live desktop + real model |
| Fix-the-tests job (lease), propose tests, open file at line, explain file, why tests failed, what changed, questions, page summary, timers/reminders, folders | COMPLETE in automated tests | Fakes, stand-in model, real pytest/git on disposable projects | Live desktop; a real model |
| Resource stability | PARTIALLY COMPLETE | 20-minute soak on fakes (see log) | Hours-long soak with Firefox, VS Code and a loaded model |

## Needs Ahmad (cannot be done or decided by an agent)

1. **Microphone acceptance MIC-06–12** — `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`.
   New phrases worth saying once: "AIOS, model status", "AIOS, open the file menu" (in Mousepad), "AIOS, close the menu", "approve submit" while a form submit waits on a page.
2. **A model that fits.** Options: (A) keep qwen3:4b and free ≈ 3.6 GB before model features (close tabs); (B) install a small model (`ollama pull qwen3:1.7b`, about 1.4 GB, needs ≈ 2.4 GB free) — an install, your call; (C) Claude with a key in `~/.config/voice-os/.env`. Voice OS now picks whatever is installed and fits, so (B) needs no config change.
3. **ClassroomOS approval** — add `classroomos<TAB>/path/to/ClassroomOS` to `config/approved-roots.txt` for the live scenario.
4. **Firefox bridge** — whether to load the add-on (temporary install via about:debugging is reversible; permanent install needs Mozilla signing). Steps in `browser-extension/voice-os-bridge/README.md`. Turning on the loopback listener: `./voice-os bridge on`.
5. **Merge / push** — done 2026-10-31 at Ahmad's request (main 7ba427d on GitHub). Fully merged branches remain: remote aios/focus-safety-2026-10-31 and feat/end-to-end-readiness; local feat/autonomous-2026-10-31, feat/end-to-end-readiness, and the two Codex worktree branches.
6. **Restart the running app** (PID 70040 from 10:02) so these features take effect; it was not restarted during the session to keep your acceptance session intact.

## Live checks prepared but not run (they take keyboard focus)

**Menus (≈ 3 min, throwaway Mousepad):**
1. `mousepad /tmp/menu-check.txt &` and click into it.
2. `./voice-os run "open the file menu"` → expect "The file menu is open." and Mousepad's File menu visible.
3. `./voice-os run "next menu"` → Edit menu; `./voice-os run "close the menu"` → closed.
4. Same in Firefox (`open the history menu`) and VS Code (`open the selection menu`; VS Code menus are verified by the window picture changing).
Record PASS/FAIL per step in docs/TESTLOG.md.

**Bridge (≈ 10 min, after decision 4):** load the add-on temporarily, pair, restart Voice OS, open a GitHub repository page, say "what can I click" (expect icon buttons such as Star by name), then "click star" only on a repository you are willing to star — or on a local test page (`tests/fixtures/fields.html`).

**Evening features (≈ 15 min, after a model fits or with Claude):** in an approved project with a
failing test, say "fix the failing tests" → approve → listen to the rounds → "undo the change" until
back; "propose tests for <a function>" → "show the change" → approve or discard; "open the file
<name> dot py at line ten"; "what changed in the project"; "set a timer for one minute" (it should
speak after a minute); "open my downloads folder"; "what did i download"; "where is the file <a file you
have> dot pdf" → "open that folder" (Thunar should open the folder it named).

## Next engineering, in order

1. **Live acceptance of menus and bridge** on the real desktop (above), then fix what they show.
2. **Real-model pass** once a model fits: one model plan, one rewrite, one single-file change, one multi-file fix; tune `fixes.SYSTEM` from what a small model actually returns.
3. **Long soak**: `scripts/soak.py 120` alongside Firefox and VS Code, plus `state/logs/memory.log` from the real app over a working session.
4. **Bridge for forms**: the add-on's field list could replace OCR for web form detection (forms.py today needs the accessibility tree, which snap Firefox lacks).
5. **Downloads stage (brief stage E)**: a chosen folder and safe names; not started.
6. **Voice resume after "pause listening"**: still needs a click by design (privacy); a decision, not a bug.
7. **Wayland**: not started; X11 only.
