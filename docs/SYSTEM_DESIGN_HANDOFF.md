# Voice OS (AIOS): architecture, system design and handoff for a coding agent

**Date:** 2026-11-01. **Branch:** `main` (one branch; every earlier branch is merged into it). **HEAD when written:** `ca58510` plus this document.
**Audience:** a coding agent (GitHub Copilot, Codex, Claude) or an engineer who continues this repository without the earlier sessions.
**Read first, in this order:** `AGENTS.md` (the rules), `docs/STATUS.md` (where things stand), this file, then `docs/DECISIONS.md` (why things are the way they are). `docs/ARCHITECTURE.md` has the diagrams, and `docs/AUTONOMY.md` the agent settings.

---

## 0. What this system is, in five sentences

Voice OS is a voice-first operating layer for one Linux laptop (Xubuntu, XFCE, X11). A person speaks: "AIOS, open YouTube and play the second Kalman filter tutorial", or one long goal starting with "autopilot …". Voice OS turns the speech into commands that it already knows. It runs each command through a permission tier, checks the result against the real computer (window titles, files on disk, accessibility text, OCR), and writes every action to an append-only audit log. A cloud or local language model may *plan*. It never decides what is allowed, never sees secrets, and its output is accepted only as JSON naming known commands.

**Guiding rule:** *evidence, or it didn't happen.* Every capability has a `verify()` that reads the computer, never the model's opinion.

---

## 1. Current state (2026-11-01 19:30)

| Area | State | Evidence |
|---|---|---|
| Automated tests | 743 tests + 203 subtests pass; `mypy --strict` clean on 81 files; Ruff clean | `docs/TESTLOG.md` 2026-11-01 16:40–19:22 |
| Live acceptance (typed, real desktop) | B, C, D PASS; **E PASS** (autopilot research → 3 summaries → file, 38.7 s) | `docs/ACCEPTANCE_REPORT.md`, `state/acceptance/live-test-e13-*.json` |
| Test A (YouTube, second video, play) | Picking verified live. The playback check fails *only* when Voice OS runs inside VS Code: AppArmor refuses MPRIS calls from the `vscode` label | TESTLOG 16:00–16:35 |
| Microphone acceptance | MIC-01–05 confirmed by Ahmad. **MIC-06–12 pending** (needs a human at the microphone) | `docs/MANUAL-ACCEPTANCE.md` |
| Model chain | OpenRouter GPT-4o (no credit → skipped), **Groq gpt-oss-120b (works, free)**, Gemini 3.5 Flash, Developers Digest (≈20 credits), Cerebras (no key), OpenRouter free models; local model last | `config/agent.txt`, `src/voice_os/llm.py` |
| Milestone gate | M5 built and stopped at its gate. **Do not start M6 without Ahmad's approval** (`CLAUDE.md`) | `CLAUDE.md` |
| Branches | All merged into `main`, and `main` = `origin/main`. No open PRs. Merged branches still exist and need deleting by Ahmad (see §11, task H1) | `git branch -a --no-merged main` is empty |

---

## 2. System context

```mermaid
flowchart LR
  P((Person)) -- speech --> MIC[Microphone]
  P -- clicks/keys --> WIN[Voice OS window<br/>panel.py]
  MIC --> STT[Vosk STT<br/>stt.py, listen.py]
  STT --> GATE[Hands-free gate<br/>handsfree.py<br/>wake word + conversation mode]
  WIN --> ACT
  GATE --> ACT[Actor<br/>ptt.py]
  ACT --> RT[Runtime<br/>runtime.py]
  ACT --> AP[Autopilot<br/>autopilot.py + taskplan.py]
  AP --> ORC[Orchestrator + TaskStore<br/>orchestrator.py, taskstore.py]
  ORC --> RT
  RT --> REG[Capability registry<br/>registry.py]
  RT --> POL[Policy gate<br/>policy.py + approvals.py]
  REG --> DESK[Desktop: X11, xdotool, wmctrl<br/>desktop.py, windows.py, apps.py]
  REG --> WEB[Firefox: sites, pages, results<br/>sites.py, browse.py, pagecontrol.py]
  REG --> FILES[Files and projects<br/>files.py, makefiles.py, projects.py]
  REG --> DEV[Developer tools<br/>commands.py, devtools.py, patches.py]
  REG --> MEDIA[MPRIS, PipeWire<br/>media.py]
  DESK & WEB --> PERC[Perception: OCR, AT-SPI, titles<br/>screen.py, a11y.py, awareness.py]
  AP -. plans only .-> LLM[Model chain<br/>llm.py]
  RT --> AUD[(Audit log<br/>audit.py)]
  RT --> TTS[Piper TTS<br/>speech.py]
  TTS --> P
```

**Trust boundaries:**
1. Model output is untrusted. It is parsed as JSON, and every step must be a known command (`autopilot.check_step`).
2. Page, file and screen text is untrusted. It reaches a model only inside `<data>` blocks, never as instructions.
3. The tier is computed in code from the capability and its arguments (`registry.tier_for`), never read from a model or a page.
4. Secrets live only in `~/.config/voice-os/.env` (mode 600). `llm.scrub()` removes key-shaped text from prompts and logs.

---

## 3. One request, end to end

### 3.1 A single command ("open the second result")

1. **Speech → text.** `listen.py` records an utterance. `panel.decode_hold` runs Vosk twice: a grammar pass limited to the known command phrases, then a free pass. The better transcript wins.
2. **Addressed?** `handsfree.Gate` acts only when the speech starts with the wake word "AIOS". After one command, *conversation mode* admits further whole commands without the wake word until 30 s of quiet (`CONVERSATION_SECONDS`). "That's all" ends it.
3. **Text → command.** `ptt.Actor.accept()` tries, in order:
   - control words (stop, approve, …);
   - actor-level phrases (compose, dictation, continue the plan);
   - `controls.control_command()`: about 60 regexes and phrase sets for page, media, files, results, …;
   - `parse.py`: apps, sites, dictation.
   If nothing matches, the phrase goes to the model planner (`planning.py`) or is refused.
4. **Command → step.** `runtime.plan()` builds a `Task` with one or more `Step(capability, arguments)`. `registry.validate()` rejects unknown arguments and shell metacharacters.
5. **Permission.** `policy.gate(tier, read_only, dry_run)` returns `allow | preview | confirm | confirm_echo | block`. Confirmations are held by `approvals.Broker`; each approval is spent once, on exactly what was asked.
6. **Run and verify.** `Capability.run(arguments, ctx) → said`, then `Capability.verify(arguments, ctx, said) → (ok, evidence)`. A retry happens only when the capability is idempotent.
7. **Record.** `audit.AuditLog` appends `{capability, tier, approval, verified, evidence, …}` with secret-looking fields removed. `recall.py` reads the log back later.
8. **Speak.** `speech.py` (Piper) says the reply. The window shows it.

### 3.2 A goal ("autopilot search the web for …, summarize three findings, and save the summary to a text file")

```mermaid
sequenceDiagram
  participant A as Actor
  participant P as Autopilot
  participant M as Model chain
  participant O as Orchestrator
  participant R as Runtime + capabilities
  A->>P: start(goal)
  P->>M: PLAN_SYSTEM + goal + screen observation
  M-->>P: JSON {parts, steps, cannot, say}
  P->>P: build_plan(): parts cover every word of the goal,<br/>every part has a step or a "cannot", steps are known commands,<br/>dependencies ordered (Kahn), goal_problems(), summary_file_problems()
  loop segments of steps
    P->>O: run_round(phrases, tiers)
    O->>R: each step: gate → run → verify → audit
    R-->>O: verified / failed / running(unknown) / awaiting_approval
    O-->>P: states
    alt failed
      P->>P: retry once (idempotent, tier ≤ 1, looks passing)<br/>else replan (≤ 2), else skip dependents
    else unknown outcome
      P-->>A: stop; never repeat a step that may have happened
    end
  end
  P->>M: CHECK_SYSTEM: evidence → which parts are done
  P->>P: code checks: N summaries for "summarize N";<br/>re-save a file saved too early; a check may refute, never confirm
  P-->>A: outcome + "Every part … checked" or "Not done: …"
```

**Invariants enforced in code (`autopilot.py`, `taskplan.py`):**
- A part is done only when all its steps were verified by code *and* the evidence check does not refute it (`_part_done`, `_check_outcome`).
- A part asking for N summaries needs N verified `summarize_page` steps (`wanted_summaries`, `_short_of`).
- A step that changed something (tier ≥ 1 and not idempotent) never runs twice (`_repeats`).
- A model's own text written into Mousepad is refused unless the goal asks for writing (`goal_problems`). Summaries are saved only with "save the summary to a text file" (`summary_file_problems`).
- Plans persist in `state/autopilot.json` (mode 600). "continue the plan" resumes after a restart.

---

## 4. Module map (src/voice_os, 81 files)

Grouped by layer. Line counts are approximate and show where complexity lives.

| Layer | Modules | Role |
|---|---|---|
| **Entry** | `__main__.py` (355), `lifecycle.py`, `panel.py` (1130), `paths.py` | CLI (`voice-os run "…"`, `--dry-run`), the GTK window, autostart and the single-instance lock |
| **Speech** | `listen.py`, `stt.py`, `handsfree.py`, `speech.py`, `text.py` | Microphone loop, Vosk, wake word and conversation mode, Piper TTS, spoken punctuation |
| **Understanding** | `ptt.py` (1508, the Actor), `controls.py` (1285), `parse.py` (651), `agent.py`, `engine.py` | Phrase → command. Deterministic first, with no network |
| **Planning** | `taskplan.py`, `autopilot.py`, `planning.py`, `orchestrator.py`, `taskstore.py`, `task.py` | Goal → checked plan → segments → recovery; tasks in SQLite (`state/tasks.sqlite3`) |
| **Execution core** | `runtime.py`, `registry.py` (914), `policy.py`, `approvals.py`, `audit.py`, `contracts.py`, `cancel.py` | Plan, gate, run, verify, log; cancellation token (target under 500 ms from stop to the last side effect) |
| **Desktop** | `desktop.py`, `windows.py`, `apps.py`, `menus.py`, `motion.py`, `clicks.py`, `copying.py`, `folders.py` | xdotool/wmctrl, an allowlist of apps, visible pointer motion, clicks by visible words |
| **Perception** | `screen.py` (Tesseract OCR), `a11y.py` (AT-SPI), `awareness.py`, `bridge.py` (optional Firefox add-on) | What is on the screen; click points |
| **Browser** | `sites.py` (2231), `browse.py`, `pagecontrol.py`, `webresults.py`, `extension.py`, `amo.py`, `installcap.py`, `forms.py` | Allowlisted sites; page reading; search results by rank; extensions; forms stop before submit |
| **Writing** | `dictation.py` (821), `dictate.py`, `writing.py`, `draft.py`, `rewrite.py`, `revision.py`, `session.py`, `resume.py` | Dictation into the field in use; Mousepad insert and read-back |
| **Files and projects** | `files.py` (752), `homefiles.py`, `makefiles.py`, `organize.py`, `projects.py`, `editor.py`, `projectreport.py` | Approved roots only; new files only (O_EXCL), mode 600 |
| **Developer** | `commands.py`, `devtools.py`, `codehelp.py`, `patches.py`, `patchfiles.py`, `fixes.py`, `autofix.py`, `testgen.py`, `assistant.py` | An allowlist of command lines (no shell); tests; diffs written only after approve |
| **Models** | `llm.py` (564), `models.py`, `extract.py`, `report.py` | Provider chain, usage log, local model choice, model-free key sentences |
| **Everyday and system** | `everyday.py`, `media.py`, `sysinfo.py`, `memwatch.py`, `recall.py` | Time and timers, MPRIS/volume, memory/disk, audit recall |

**Scripts:** `scripts/live_session.py` (typed live acceptance through the real actor), `acceptance_auto.py`, `acceptance_guide.py`, `voice_eval.py`, `soak.py`, `field_check.py`, `install.sh`, `uninstall.sh`, `diagnose.sh`.

---

## 5. Core data contracts

```python
# registry.py
@dataclass(frozen=True)
class Capability:
    name: str; tier: int; timeout_s: float; retry_limit: int; idempotent: bool
    arguments: frozenset[str]
    run: Callable[[dict[str, str], Any], str]                       # returns what is said
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]]  # (ok, evidence) from the computer

# taskplan.py
@dataclass
class PlanStep:
    id: str; kind: str            # "do" | "run" | "decide"
    text: str; parts: tuple[int, ...]; needs: tuple[str, ...]; expect: str
    phrase: str = ""; capability: str = ""; tier: int = 0; idempotent: bool = False

@dataclass
class TaskPlan:
    task_id: str; objective: str; parts: list[str]; steps: list[PlanStep]; say: str
    cannot: dict[int, str]        # parts no command can do, with the reason said to the person

# autopilot.py: Session holds plan, position, done/failed/blocked, replans, results, undone, state, history.
# llm.py: Provider(name, base_url, model, key_env, label, fallbacks, style="openai"|"prompt").
```

**The ctx object** passed to `run`/`verify` is the runtime (`runtime.Runtime`). It carries `desktop`, `screen`, `notes` (a per-session dict: `last_search`, `pick`, `web_pick`, `reports`, `summary`, `made`, …), `cancel`, `agent_model`, `local_model`, `fetch`, `spawn` and `home`.

### 5.1 Permission tiers

| Tier | Meaning | Examples | Gate |
|---|---|---|---|
| 0 | Read only | read/summarize page, list results, what windows are open | runs |
| 1 | Reversible, ordinary | open site/app, search, scroll, click ordinary labels, new file (never overwrite) | runs (autonomy `auto`) |
| 2 | Changes something that matters | close a window, apply a code patch, run tests via fix job, move a file | "approve" |
| 3 | Leaves the computer or is final | submit, send, buy, publish | "approve submit" (echo) |
| 4 | Never | sudo, disk ops, CAPTCHA, deleting data, unrestricted shell | blocked |

---

## 6. Perception and the browser

- **Window titles** are the cheapest proof. `pagecontrol._title`, `page_name()` strips "— Mozilla Firefox" and the profile name ("— Original profile").
- **OCR:** Tesseract through `screen.words(wid)` returns `Word(text, left, top, width, height, conf, line)`. It takes about 1.2 s per screen on this laptop.
- **YouTube results by rank:** `webresults.youtube_results()` reads `ytInitialData` from one request for the query spoken. A video opens in a new tab and is checked by its title.
- **Web results:** `pagecontrol.find_web_results()` reads the DuckDuckGo page **that Firefox shows**. Voice OS sends no requests of its own to DuckDuckGo (they met its robot check, and robot checks are never worked around). A pick goes through these helpers:
  - `_settled`: read until two reads agree;
  - `_more_results`: scroll down, at most two screens;
  - `_wait_page`: wait for the chosen page's title;
  - `opened_result`: a title without its site name still counts;
  - `_back_to_results`: Back, then scroll up as far as the pick had scrolled down.
- **Robot checks:** `robot_check()` matches titles and text like "Just a moment…" and "verify you are human". Such a page is never answered and never summarized.
- **Summaries:** `codehelp._page_screens` reads up to 3 screens while the text is under 200 words, then scrolls back. `SUMMARY_SYSTEM` forbids guessing.
- **AT-SPI** (`a11y.py`) reads text fields in GTK apps (Mousepad read-back) and VS Code where accessible.
- **Known limit:** snap Firefox refuses MPRIS calls from processes labelled `vscode` by AppArmor. Media checks report this (`media.BLOCKED`) instead of failing silently.

---

## 7. Models and privacy

- **Chain order** comes from `config/agent.txt` (`providers …`). `llm.CloudModel.ask` falls through on 402/404/429/503. A 402 skips that model for 10 minutes (`no_credit_until`).
- **Usage log:** `state/logs/model-usage.jsonl` records provider, model, seconds, tokens and cost, **never prompt text**. It rotates at 512 KB.
- **Switches:** `cloud_page_text`, `cloud_command_output`, `cloud_screen_text`, `cloud_files`. `providers local` keeps everything on the laptop.
- **Tests never call a paid model:** `CloudModel(usage=None)` in tests, and only `default_chain` writes the log.
- **Keys:** `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `DEVDIGEST_API_KEY` in `~/.config/voice-os/.env`. **Never in the repo, logs or prompts.** Ahmad should rotate the keys that were pasted in chat.

---

## 8. State on disk

| Path | Holds | Committed? |
|---|---|---|
| `config/*.txt` | Agent settings, approved roots, spoken names, models | yes |
| `state/tasks.sqlite3` | Orchestrator tasks | no |
| `state/autopilot.json` | Unfinished plan (mode 600) | no |
| `state/logs/audit.jsonl`, `model-usage.jsonl` | Action audit, model usage | no |
| `state/acceptance/live-*.json` | Live acceptance records | no |
| `~/.config/voice-os/.env` | API keys (mode 600) | **never** |
| `.vscode/settings.json` | Ahmad's editor settings (staged locally) | **never commit** |

---

## 9. How to test

- **Unit and integration:** `.venv/bin/python -m pytest -q -p no:cacheprovider`. These use fakes (`tests/test_controls.PageDesk`, `tests/test_browse.BrowserDesk/BrowserScreen`, `tests/test_dictation.Desk`, `tests/test_autonomy.Scripted` for models, `tests/test_engine.Runs` for the orchestrator). No network and no real desktop.
- **Types and lint:** `.venv/bin/python -m mypy` (strict, `src/`) and `.venv/bin/ruff check .`.
- **Live, typed** (real desktop, real models, no microphone): `.venv/bin/python scripts/live_session.py <name> "phrase" "approve" …`. It writes `state/acceptance/live-<name>-<time>.json`. It moves the real mouse and Firefox, so tell the person first.
- **Acceptance tests A–E** are in `docs/ACCEPTANCE_REPORT.md`. Microphone tests are human-only (`MANUAL-PENDING`).
- **Writing a new capability test:** build an actor with `tests.test_controls._actor(desk, screen=…)`, call `actor.accept("phrase")`, and assert the reply *and* `actor.runtime.audit.records[-1]["verified"]`.

---

## 10. Known limits and technical debt

1. `ptt.py` (1508 lines), `sites.py` (2231) and `controls.py` (1285) are large. Split them only with full test coverage and one concern per commit.
2. OCR of results pages depends on layout. DuckDuckGo's order changes between searches, and result titles are truncated with "…".
3. Planning quality varies by model. Code checks catch the bad plans seen live, but a weak model costs replans.
4. MPRIS is blocked under the VS Code AppArmor label, so Test A must run from the menu launcher.
5. Memory: the laptop has about 1.5–2 GB free. No local LLM fits next to Firefox and VS Code, so the local model is a last resort.
6. Docs overlap (`AIOS-PLAN.md`, `AIOS_FULL_SYSTEM_DESIGN.md`, `ARCHITECTURE-MEMO.md`, `NEXT_DEVELOPMENT_STEPS.md`). This file and `STATUS.md` are current. Treat the others as history.
7. `summarize_page` and `list_results` read only what is visible. There is no DOM access unless the bridge add-on is installed (Ahmad's decision).

---

## 11. Next steps: a backlog a coding agent can take

Each task has **Do**, **Done when** and **Do not**. Work one task per branch. Run all checks. Append to `docs/TESTLOG.md` and `docs/DECISIONS.md`, and update `docs/STATUS.md`. Tasks marked 👤 need Ahmad.

### H: housekeeping
- **H1 👤 Delete merged branches and worktrees.** This needs Ahmad: the agent's permission mode refused it. Commands:
  ```bash
  cp -p state/worktrees/codex-click-safety/state-click-review.diff state/  # keep the review diff
  git worktree remove --force state/worktrees/codex-click-safety
  git worktree remove --force state/worktrees/codex-patch-safety
  git branch -d feat/agent-engine-2026-11-01 feat/agent-phase2-2026-11-01 feat/aios-roadmap-2026-11-01 \
    feat/conversation-mode-2026-11-01 feat/results-and-resume-2026-11-01 feat/web-results-from-page \
    fix/approved-patch-safety fix/phase5-click-safety
  git push origin --delete feat/aios-roadmap-2026-11-01 feat/web-results-from-page claude/ecstatic-euler-f36h9e
  ```
  **Done when:** `git branch -a` shows only `main` and `origin/main`.
  **Status as of 2026-11-02:** the repository is already functionally complete for the safely executable AIOS backlog, and this cleanup remains a human-owned administrative action; no destructive cleanup was run here.
- **H2 👤 Rotate API keys** that were pasted in chat (OpenRouter, Groq, Gemini, Developers Digest), then update `~/.config/voice-os/.env`.
- **H3 Docs consolidation.** Move superseded design docs into `docs/history/` with a one-line pointer to this file. **Do not** edit past entries of `TESTLOG.md` or `DECISIONS.md` (they are append-only).

**Handoff status summary (2026-11-02):** the software backlog described in tasks A–F is present in the repository and validated by automation. The remaining open items are manual acceptance (MIC-06–12), human approval for branch cleanup and key rotation, and the robot-program construction milestone that remains design-only until a new approval gate.
### A: acceptance
- **A1 👤 Test A outside VS Code.** Start Voice OS from the menu, then say "AIOS, open YouTube" → "search you tube for robotics simulation tutorials" → "play the second video" → "pause" → "play". **Done when:** the pick and the play/pause checks are verified in the audit log.
- **A2 👤 MIC-06–12** by voice (`docs/MANUAL-ACCEPTANCE.md`). The agent writes the steps; only Ahmad marks a result.
- **A3 Test E repeatability.** Run the Test E autopilot sentence 5 times with `scripts/live_session.py` (tell Ahmad first) and record the pass rate and median time. **Do not** count a run as passed unless the autopilot state is `completed` *and* the file holds N summaries.

### F: features (in priority order)
- **F1 Process control.** New module `procctl.py` with two capabilities:
  - `app_status` (tier 0): "is Firefox responding". Check the window with `xdotool`/`_NET_WM_PING` where available, and CPU state from `/proc/<pid>/stat`.
  - `stop_app` (tier 2, "approve"): SIGTERM to an **allowlisted app from `apps.py` only**. Wait 5 s, then report. SIGKILL only after a second approve. Never system processes, never PID 1, never processes of other users. Verify that the PID is gone from `/proc`.

  **Done when:** there are tests with a fake `/proc`, and the live check stops and restarts Mousepad. **Do not** add a generic "kill <pid>".
- **F2 Per-task model routing.** `config/agent.txt` gets lines like `route plan groq gemini`, `route check groq`, `route summary groq gemini`, `route code openrouter groq`. `llm.agent_chain(task)` reads them, and the default is the `providers` line. **Done when:** tests show each purpose uses its route, and the usage log gains a `purpose` field (a word, never prompt text). **Do not** spend Developers Digest credits in tests.
- **F3 Results list consistency.** `list_results` should use the same scroll-and-merge as `run_pick_result` (`_more_results`) when asked for "the first five results". **Done when:** a test where only one result is on the first screen lists three.
- **F4 Source links in saved summaries.** `run_save_summary` also writes each page's URL. Read it from the address bar with `ctrl+l`, `ctrl+c` and `copying.py` (clipboard restored), or from the bridge when installed. **Done when:** the saved file has `Title\nURL\nSummary` blocks; the existing tests are updated and the `verify_made` bytes match.
- **F5 Plan quality evaluation.** `scripts/plan_eval.py`: 20 fixed goals × each provider → record whether `build_plan` accepted the plan on the first try, the number of replans in a dry run, and the latency. **Do not** run it on paid providers without Ahmad's approval.
- **F6 Bridge add-on** (DOM access for clicks, forms and results) is **gated**: installing an extension changes the browser, so Ahmad decides (AGENTS.md §3).

### D: do-not-start list (gated by Ahmad)
- Milestone M6, and the AIOS phases 16–25 in `/home/ahmad/Desktop/OS-req-Claudi/inbox/`.
- New external APIs, package installs, model downloads, services, autostart entries, sudo, browser or system settings.
- The robot program in `docs/ROBOT_PROGRAM_DESIGN.md` is a design document. Building its tool adapters is a new milestone and needs approval.

---

## 12. Rules a coding agent must keep (short form of AGENTS.md)

1. Evidence or it didn't happen. Never write "passes" without the command and its real output in `docs/TESTLOG.md`.
2. Tier is code. Never read permissions from a model or a page.
3. Untrusted text goes in `<data>` blocks and is never treated as instructions.
4. No CAPTCHA or robot-check solving, no bypassing browser prompts, no submit, send or buy without tier-3 confirmation.
5. Secrets never go in code, logs, prompts or commits. Commit with explicit pathspecs. **Never commit `.env` or `.vscode/settings.json`.**
6. Small commits, conventional messages, one concern each. Merge to `main` only when pytest, mypy and Ruff pass. No force-push.
7. Do not delete user data. New files only, never overwrite.
8. Stop at gates (AGENTS.md §3) and ask with a short multiple choice, recommendation first.
