# Next development steps — after the 2026-10-31 autonomous session

Branch `feat/autonomous-2026-10-31` (local, not pushed). Evidence for every line
below is in `docs/AUTONOMOUS_DEVELOPMENT_LOG.md` and `docs/TESTLOG.md`.

## Where each area stands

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
