# Status

**Updated:** 2026-11-03 19:40 MST, on branch `feat/reasoning-layer` (worktree `.claude/worktrees/reasoning`,
built on main 9c975f5). **Not merged into main and not pushed: landing waits for Ahmad's word.**

## Resume here

- Ahmad asked (2026-11-03) for: dictation into any text field; search and browsing by voice; an interactive pick in
  VS Code ("browse extensions", "search themes", then his preferred theme picks one); then the same reasoning on
  the desktop, folders and subfolders, the terminal and its agents, and later the browser.
- Built on this branch (TESTLOG 2026-11-03 18:50–19:35, DECISIONS same date):
  - `choose.py` + `options.py`: read, choose, search, open, install, use options; VS Code's extensions list, its
    quick picks (color themes), and GTK lists through accessibility (`a11y.lists_in`, `press_in`).
  - `folderpick.py`: folders by meaning on the desktop and in home, one level down; subfolders by number.
  - Dictation into any text box accessibility shows with the keyboard (VS Code's search boxes and agents' boxes,
    other programs' entries), still proved by the marker; terminals refused.
  - New privacy switch `cloud_choice_text` (default **no**): off, a cloud model gets only your words.
- Verified: full pytest 1276 passed, 3753 subtests; mypy clean (101 files); Ruff clean. Live typed in VS Code:
  search themes, I like dark themes with blue colors, open it: PASS. Folders by meaning read live: PASS.
- MANUAL-PENDING: install it and use it (they change Ahmad's VS Code), dictation into VS Code's other boxes,
  folder opening, everything by microphone.

## Running app

Voice OS was started for Ahmad at 18:50 from main (pid 134418, `vscode` AppArmor label). See the final report of
the 2026-11-03 evening session for whether it was switched to this branch's build.

## Next gate (Ahmad)

1. Try it by voice; then approve or not: merge `feat/reasoning-layer` into main.
2. `cloud_choice_text yes`? (the model then sees the option names and can use what it knows about them).
3. Terminal agents: allow dictation into a terminal only at a known agent's prompt (claude, codex), Enter still
   approve submit? It is refused by design now.
4. Next slice: browser results by meaning ("open the one about simulation"), on the same `options.choose`.

## Older open items (unchanged)

- Microphone acceptance MIC-06–12; earlyoom avoid list (SECURITY_REVIEW §4); merged branches and worktrees to
  delete (docs/SYSTEM_DESIGN_HANDOFF.md §11 H1); `feat/copilot-handoff-completion` left for review.
