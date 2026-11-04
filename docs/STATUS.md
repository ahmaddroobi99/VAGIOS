# Status

**Updated:** 2026-11-03 20:50 MST. `main` holds the reasoning layer (merged and pushed at 834054e, approved by Ahmad:
"approve everything"). The next three slices are on `feat/reasoning-layer-2` (worktree
`.claude/worktrees/reasoning2`) and are merged and pushed in the same session when their suite passes.

## Resume here

- Built 2026-11-03 for Ahmad's request (voice-dictated): dictation into any text field; search and browsing by
  voice; an interactive pick ("I like dark themes with blue colors"); the same reasoning for folders, the terminal and
  its agents, and the browser.
- On main now:
  - `choose.py` + `options.py`: read, choose, search, open, install, use options; VS Code's extensions list, its
    quick picks (color themes), GTK lists, and Firefox's search results ("which one is about …",
    "open the one about …").
  - `folderpick.py`: folders by meaning (desktop and home, one level down), subfolders by number, and moving the
    file manager window itself ("what folders are here", "go into robotics sim").
  - `termagents.py`: dictation into Claude Code or Codex in Xfce Terminal, only at its message box; Enter only after
    approve submit.
  - Dictation into any text box accessibility shows with the keyboard.
- Evidence: TESTLOG 2026-11-03 18:50–20:45 (live typed runs: VS Code search, choose, open, theme use and restore;
  folders; web results; Claude Code's box; Thunar moves). Full pytest 1293 passed, 3762 subtests.
- MANUAL-PENDING (Ahmad): everything by microphone; "install it" (refused to this agent as outside code);
  "send it" to a terminal agent (would send a real request).

## Settings Ahmad may change

- `cloud_choice_text yes` in config/agent.txt lets the model read the options it chooses among (extension, theme and
  folder names). This agent's permission system refused to change it. Search results already go to the model under
  `cloud_page_text yes`.

## Running app

Voice OS runs from main (started 20:21 by the agent at Ahmad's request, `vscode` AppArmor label: media checks are
blocked until it is started from the menu).

## Older open items (unchanged)

- Microphone acceptance MIC-06–12; earlyoom avoid list (SECURITY_REVIEW §4); merged branches and worktrees to
  delete (docs/SYSTEM_DESIGN_HANDOFF.md §11 H1); `feat/copilot-handoff-completion` left for review.
