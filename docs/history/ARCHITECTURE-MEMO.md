# Voice OS / AIOS — architecture memo and what is left

> **History.** Superseded by [docs/SYSTEM_DESIGN_HANDOFF.md](../SYSTEM_DESIGN_HANDOFF.md) and [docs/STATUS.md](../STATUS.md). Kept unchanged below as a record.

**For:** Ahmad, to decide the completion instructions (also readable by Codex and later sessions).
**As of:** 2026-10-31 13:00 PDT, branch `feat/end-to-end-readiness` at `c401f27` (83 commits ahead of GitHub, not pushed).
**Evidence:** 460 automated tests + 113 subtests pass; strict type check 84 errors (was 210 on 2026-10-30); live desktop checks in throwaway windows pass; **microphone acceptance not done yet.**

---

## 1. What the system is, in one paragraph

Voice OS is a local, voice-first assistant for this Linux laptop (X11, XFCE, 7.4 GB RAM). It listens all the time and acts only on speech that starts with “AIOS” (or “computer”). It turns speech into text on the computer (Vosk), decides what was meant with fixed rules first and a local language model only when those rules do not cover the request, checks every step against a permission tier, does the action through desktop tools (xdotool, wmctrl, xclip, accessibility, OCR), checks that the action really happened, logs it, and answers aloud (Piper). Nothing leaves the computer unless you approve it (Claude explanations). It never runs a shell command that a model, a page or a file wrote.

## 2. The pipeline

```text
 Microphone (hands-free, default)            Optional: hold the button / Space
        │
        ▼
 listen.py / handsfree.py   loudness segments speech; Gate admits only “AIOS …”, stop words,
        │                    approval answers, dictation, and an 8 s follow-up window
        ▼
 stt.py + panel.decode_hold  Vosk small model: command grammar pass (listed phrases) → free pass
        │
        ▼
 ptt.Actor.accept            routing: stop/approve/reject, dictation, task commands, site follow-ups
        │
        ├── several commands in one breath ──► agent.split_steps ──► orchestrator.Orchestrator
        │                                                              (task state machine, limits,
        │                                                               approval continuation, store)
        ▼
 runtime.plan                files.interpret → parse.heard_slips → parse/controls → Task (1 step)
        │                    (not understood, ≥4 words) ──► planning.plan_request (local model →
        │                     command phrases only → each re-planned and checked) ──► approve plan
        ▼
 registry.tier_for + validate   tier from capability + arguments, never from a model or a page
        ▼
 policy.gate                 0–1 run · 2 “approve” · 3 “approve submit” · 4 never
        ▼
 Capability.run              apps · windows · browse/pagecontrol · clicks · copying · dictation/writing
        │                    · forms · media · projects · devtools · patches · assistant · recall …
        ▼
 Capability.verify           observed state (title, focus, read-back, thumbnail, audit) → contracts
        ▼
 audit.AuditLog              state/audit.jsonl (secrets redacted; page text and dictation never stored)
        ▼
 speech.py (Piper Ryan)      spoken reply; panel lamp: Hands-free · Working · Done · Failed · Approval …
```

## 3. The parts (57 source files, about 19,400 lines)

| Layer | Modules | What they do |
|---|---|---|
| Window and lifecycle | `panel.py` (1,066), `lifecycle.py`, `__main__.py`, `memwatch.py` | The GTK window, single instance lock, start at login, `./voice-os check`, `run`, memory log |
| Hearing | `listen.py`, `handsfree.py`, `stt.py`, `parse.py` (grammars, wake sounds, slips) | Microphone, wake word gate, two-pass Vosk decoding, mishearing fixes |
| Understanding | `ptt.py` (1,170, the Actor), `controls.py` (1,066, phrases), `parse.py`, `agent.py` (step splitting), `sites.py` (2,177, site rules) | Turns words into one command, several steps, or dictation |
| Planning and tasks | `runtime.py`, `task.py`, `planning.py`, `orchestrator.py`, `taskstore.py` | Fixed planner, checked model plans, task state machine, SQLite task store |
| Safety | `registry.py` (capabilities, tiers, argument checks), `policy.py`, `contracts.py`, `cancel.py`, `audit.py` | Every action is a registered capability; outcomes judged from audit records; Stop kills process groups |
| Desktop actions | `desktop.py` (xdotool/xprop/xclip), `apps.py`, `windows.py`, `clicks.py`, `a11y.py`, `screen.py` (OCR), `copying.py`, `awareness.py` | Open/focus/maximize/close, click by accessible name or OCR words, copy, read the screen |
| Browser | `browse.py`, `pagecontrol.py`, `forms.py`, `extension.py`, `installcap.py`, `amo.py`, `media.py` | Open sites, search, scroll, tabs, find, read pages, GitHub repos/README, forms, YouTube, add-ons |
| Writing | `dictation.py` (field dictation with proof), `writing.py` (Mousepad), `revision.py`, `rewrite.py`, `resume.py`, `draft.py`, `text.py` | Dictation into proven fields only, read-back, undo, previews, model rewrites |
| Projects and developer | `files.py` (approved roots, secrets withheld), `projects.py` (project in view), `assistant.py` (local model + Claude), `devtools.py` (declared tests), `patches.py` (code changes) | Read, search, explain, run tests, propose/apply/undo code changes |
| Memory | `recall.py`, `session.py`, `taskstore.py` | “what was i doing”, session notes, task history and resume |

**Data on disk:** `config/approved-roots.txt` (what may be read), `config/local-model.txt` (local model), `config/github-owner.txt`; `state/audit.jsonl` (actions), `state/tasks.sqlite3` (tasks, 600), `state/test-runs/` and `state/patches/` (600), `state/settings.json` (hands-free, autostart), `state/logs/`. Keys only from the environment or `~/.config/voice-os/.env` (600).

**Capabilities by tier (53 in all, plus the browser add-on installer in the window):**
- **0, read only:** read page/selection/document, search approved files, list windows/controls/results, screen report, system and volume status, recall, test results, show change.
- **1, reversible:** open apps/sites/sections/repositories/README, focus, page and media control, volume, search, find on page, click (raised to 3 for send/buy/delete/install… labels), copy, window maximize/minimize/restore, open project in VS Code, explain with the local model, propose a code change.
- **2, “approve”:** close a window, run a project's tests, apply or undo a code change, explain with Claude (files leave the computer).
- **3, “approve submit”:** send a message, submit a form, consequential clicks.
- **4, never:** sudo, deleting downloads, upgrades, shutdown and anything privileged.

## 4. Safety rules that are enforced in code

1. Every action is a registered capability with fixed argument shapes; tier comes from the registry, not from a model or a page.
2. Model output can only be command phrases, each re-planned by the fixed planner; one bad step refuses the whole plan; the plan needs “approve”.
3. Text from pages, files, test output and model answers is spoken or summarized, never obeyed (prompt-injection test suite).
4. Typing only into a proven field: focus checked before every insert, read back after, stopped on focus change.
5. Clicks: accessibility first, unique window frame, open menus win, target and window re-checked just before the click, a visible change required, unconfirmed clicks never repeated, partial labels with consequential words refused.
6. Only approved project folders are read; secret files and password-like lines are never read, sent or spoken.
7. Stop cancels the running step and kills its process group; later steps never start.
8. Tasks are written to disk before each step; after a crash they are “interrupted” and resume only after you approve, without repeating verified steps.
9. No git commits or pushes, no installs, no sudo, no settings changes by Voice OS.

## 5. What is done, and how we know

| Area | State | Evidence |
|---|---|---|
| Hands-free listening (default), wake word, follow-ups, pause | Built | Unit tests; real-voice result pending (MIC-01, 07, 10) |
| Apps and windows | Built | Live 6/6 |
| Browser: sites, search, tabs, find, read, GitHub, README | Built | Live browse 7/7, GitHub 6/6 |
| Clicks (accessibility + OCR), menus, icon buttons | Built | Live 13/13 on the final code (10:23) |
| Dictation: Firefox fields, VS Code, Mousepad; copy/paste | Built | Live 10/10, 6/6, 3/3, copy 5/5 |
| Forms (fill after approval, submit only with “approve submit”) | Built | Live 10/10 |
| Project in view, open in VS Code, explain | Built | Live project 3/3; explanation needs a model |
| Several steps per sentence; the brief's 7-step example | Built | Fake-desktop end-to-end test with a real pytest run |
| Model plans (checked phrases, approve) | Built | Stub-model tests only — no model is usable now |
| Task store, history, resume, cancel, forget | Built | Mocked crash/restart tests |
| Run project tests; test results | Built | Real runs on scratch projects and on Voice OS itself |
| Code changes: propose, diff, apply, test, undo | Built | Stub-model tests with real pytest runs |
| Model rewrites (preview, approve) | Built | Stub-model tests |
| “what can i click” | Built | Read-only probe of a real Thunar window |
| Speech robustness for new phrases | Improved | Synthetic voices: 270/294 → 96/100 per sample; full sentence 0/6 → 1/2 |

## 6. What is left undone

### A. Needs you (only you can do or decide these)
1. **Microphone acceptance**, MIC-01–12 and steps 21–40 (`acceptance_guide.py mic`; the guide is open). Nothing is marked passed without it.
2. **A usable model.** `config/local-model.txt` names `qwen3:0.6b`, which is no longer installed; `qwen3:4b` is installed but needs about 3.4 GB free (1.6–2.4 GB is typical with Firefox and VS Code open). Without a model: no model plans, rewrites, code proposals or explanations.
3. **ClassroomOS approval** (`config/approved-roots.txt`) for the ClassroomOS scenarios.
4. **Push** the branch when you are satisfied.
5. **earlyoom** `--avoid dbus-daemon` (sudo; from 2026-10-30).

### B. Engineering not built yet
| Item | Why it matters | Size |
|---|---|---|
| Code changes across several files, reviewed file by file | Real fixes rarely touch one file | Medium |
| Structured browser page access (DOM) | OCR misses icons and hidden structure on web pages; snap Firefox is outside the accessibility tree | Large; needs a browser extension or Playwright (an install decision) |
| Keyboard menu navigation (F10, arrows) with modifier release | Menus in push-to-talk mode and apps without accessibility | Small–medium |
| One approval store | Approvals live in three places (runtime, forms, the actor's questions) | Medium refactor |
| Downloads with chosen folder and safe names | Brief stage E | Medium |
| Model choice that adapts to free memory (pick the largest installed model that fits) | Planning works more often | Small |
| Voice resume after “pause listening” (now needs a click) | Truly hands-free | Small, but a privacy decision |
| Wayland support | X11 only today | Large |

### C. Quality debt
- 84 strict type errors in 13 files (mostly `engine.py`, `panel.py`, `forms.py`, `installcap.py`).
- No linter installed (ruff absent; installing is a gate).
- Real-voice accuracy unknown until the microphone checklist; synthetic voices still bend “click save” → “click say” and lose words in long sentences.
- Long-session resource test (hours, with Firefox, VS Code and a model loaded) not run.

## 7. Decisions I need from you (reply with the numbers and letters)

1. **Model.** (A) Use `qwen3:4b` and accept that it loads only when about 3.4 GB is free *(recommended, safe: Voice OS refuses when memory is short)*; (B) install a small model such as `qwen3:0.6b` or 1.7B again (an install: you do it or approve it); (C) use Claude with a key in `~/.config/voice-os/.env` (requests leave the computer; each one asks for approval).
2. **ClassroomOS.** (A) Approve it *(recommended for the demo)*; (B) keep it out.
3. **Next build, pick up to three, in order:** (a) multi-file code changes; (b) adaptive model choice by free memory; (c) keyboard menus; (d) one approval store; (e) voice resume after pause; (f) structured browser access (needs an install decision); (g) type-error cleanup.
4. **Push.** (A) Push the branch now; (B) after the microphone checklist; (C) I will push myself.
5. **Codex.** (A) Keep the shared file `docs/COLLABORATION.md` and split work by file ownership *(current)*; (B) Codex reviews only; (C) one agent only.

## 8. Suggested completion plan

1. **Gate 1 — real voice (you, ~30 min):** finish `acceptance_guide.py mic`; I fix whatever fails first.
2. **Gate 2 — model (you decide, me wire):** set the model; I add adaptive model choice and run one real model plan, one rewrite and one code proposal live.
3. **Gate 3 — developer flow:** ClassroomOS approved; run the brief's 7-step sentence live, then multi-file code changes.
4. **Gate 4 — hardening:** keyboard menus, one approval store, type errors, a two-hour soak with memory logging.
5. **Gate 5 — release:** README/troubleshooting pass, push, tag.

**How to instruct me:** reply with the decisions in section 7 (for example “1A, 2A, 3 a b g, 4B, 5A”), and anything to add or drop. Details live in `docs/STATUS.md`, `docs/TESTLOG.md`, `docs/DECISIONS.md` and the stage table in `docs/architecture/development-roadmap.md`.
