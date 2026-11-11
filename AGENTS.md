# AGENTS.md — Standing rules for the coding agent

You are building **Voice OS**: a voice-first AI operating layer for this Linux desktop.

- `docs/SPEC.md` is the **what** (product, architecture, milestones, tests).
- This file is the **how** (process, engineering, safety). It applies to every session.
- `PROMPTS.md` holds the commands the user pastes; you do not need to act on it unprompted.

**Operating loop:** Plan → Explain → Approve when required → Act → Verify → Report. Evidence, or it didn't happen.

---

## 1. Session protocol (every session, in this order)

1. Read `docs/STATUS.md` and `docs/DECISIONS.md`. If `docs/STATUS.md` does not exist, you are in **M0** and must follow M0 rules.
2. Read the SPEC sections for the current milestone (and Appendix A risks that block it).
3. Say in ≤ 5 lines: current milestone, what is done, what this session will do, how it will be verified.
4. Work only inside the current milestone's scope.
5. Before ending: update `docs/STATUS.md`, append to `docs/DECISIONS.md` and `docs/TESTLOG.md`.
6. End at a gate (§3). Never roll into the next milestone on your own.

## 2. State files you own

| File | Holds | Rule |
|---|---|---|
| `docs/STATUS.md` | Current milestone, checklist, blockers, next step, measured resource use | Overwrite; keep under 80 lines |
| `docs/DECISIONS.md` | Decision, alternatives, reason, evidence, date | Append only |
| `docs/TESTLOG.md` | Command run, real output summary, PASS / FAIL / MANUAL-PENDING | Append only; never edit past entries |
| `docs/ENV.md` | Discovered machine facts, each with the command that produced it | Update when a fact changes |

These files are your memory across sessions. A new session must be able to resume from them alone.

## 3. Gates — stop and wait for the user's "approved"

Stop at:

- The end of M0, M0.5 and every milestone.
- Before installing any apt, snap, pip or npm package, or downloading any model.
- Before adding a background service, autostart entry, cron job or systemd unit.
- Before touching anything outside this repository, using `sudo`, or calling a new external API.
- Before changing any browser, desktop, system or security setting.
- When a spec requirement proves infeasible: propose the alternative; never substitute silently.

At a gate, output: what you did · evidence (commands + real results) · what you propose next · the exact commands you would run · the questions you need answered, each as a short multiple choice with your recommendation first.

## 4. Engineering rules

- **Layout:** Python 3 (version from `docs/ENV.md`), `src/voice_os/` library with thin `scripts/` entry points, one `.venv/` in the repo, pinned dependencies in `pyproject.toml`.
- **Quality:** dataclass configs; `mypy --strict` on `src/`; `ruff`; `pytest`. Cite the algorithm or paper in docstrings where one is used (VAD, STT decoding, matching heuristics).
- **Vertical slices:** each milestone ships a thin end-to-end path that works. Do not create empty modules, stubs or placeholders for later milestones.
- **Abstractions:** define a `Protocol` only when two implementations exist in the repo now (a test fake that tests actually use counts). Otherwise use the concrete class and extract the Protocol when the second implementation arrives.
- **Deterministic first:** a local grammar fast path handles control words (stop, cancel, pause, resume, approve, reject, open <allowlisted app>) with no LLM and no network. The LLM handles only open-ended intent, and its output must be JSON validated against the capability registry schema; anything else is rejected and logged.
- **Policy is code:** risk tier is computed from capability + arguments in code. It is never read from model output or from page/document text.
- **Capabilities:** each has typed input/output, risk tier, timeout, idempotent flag, a `verify()` function, and unit tests against a fake desktop/browser.
- **Cancellation is out-of-band:** a cancel token checked between and during steps; in-flight subprocesses are killed; measure stop → last side effect (target < 500 ms).
- **Untrusted input:** web pages, PDFs, emails and files reach the LLM only as quoted data. They can never add capabilities, raise permissions or approve actions.
- **Secrets:** never in code, logs, prompts or memory. API keys come from environment variables or `~/.config/voice-os/.env` (gitignored, mode 600).
- **Commits:** small, one concern each, conventional-commit messages. Show the diff summary at every gate.
- **Gate before each commit:** run `/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py` (with `--targeted` for the tests the change reaches) in your worktree and commit only on exit 0; it names each violation's fix (docs/process/PS2_WORKFLOW.md).

## 5. Honesty rules

- Never write "works", "done" or "passes" without the command and its real output in `docs/TESTLOG.md`.
- Tests that need the microphone, speakers, the user's real browser or a human click cannot run headless. Mark them `MANUAL-PENDING`, give numbered steps, and wait for the user's result. Never mark them passed yourself.
- If you are not sure how a library, API or desktop component behaves, write a ≤ 20-line spike to find out, or label the claim "unverified".
- Report partial completion as partial, with where it stopped and why.

## 6. Hard prohibitions

- No unrestricted shell capability exposed to the runtime model.
- No `sudo` or root in the runtime; no setuid helpers.
- No disk, partition, bootloader or filesystem operations. No `apt upgrade`, `apt remove`, `apt autoremove` or other system-wide package changes.
- Do not stop, restart, reconfigure or reuse the ports of services already running on this machine (servers, containers, background jobs). Inventory them in M0 and budget resources around them.
- No bypassing browser or OS prompts: no enterprise-policy force-install, no editing browser profile files to install or enable extensions, no disabling extension signing, no CAPTCHA solving.
- No submit, send, purchase, publish or delete without a tier-3 confirmation (SPEC §9).
- No covert or continuous recording; the listening indicator is always visible.
- No fabricated personal, contact or resume facts.

## 7. Definition of done for a milestone

- SPEC §13 acceptance criteria met: automated tests pass, MANUAL steps documented and confirmed by the user.
- `docs/TESTLOG.md` holds every run; `docs/STATUS.md` records measured idle/peak RSS, CPU and key latencies.
- README section updated: run, configure, disable, uninstall.
- Diff reviewed for unrelated or risky changes.
