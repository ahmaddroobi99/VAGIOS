# Status

**Current gate:** human voice acceptance (Phase 4.5): MIC-01–05 confirmed,
MIC-06–12 pending. No milestone is accepted without Ahmad. M6 has not started.
**Branch:** `feat/aios-roadmap-2026-11-01`, from `main` at a249da6 (= origin/main).
Pushed for review, not merged; merging needs Ahmad's approval. Another session's
draft PR #4 (`claude/ecstatic-euler-f36h9e`: autopilot, cloud providers, a
command allowlist) is open and is not part of this branch.
**Running app:** none since the 22:39 reboot (memory.log ends at 22:50).

## Done this session (2026-11-01)

- Environment: Python 3.14.4 venv; pytest 9.0.3 and setuptools 84.1.0 installed
  into the venv; wheel built with setuptools 84.1.0 (70 modules, imports).
- Security: all 3 Dependabot alerts are **fixed** (pytest 9.0.3, setuptools
  84.1.0). No secrets in tracked files. docs/SECURITY_REVIEW.md.
- **Bug fixed:** `voice-os --dry-run run …` lost the flag and acted for real
  (it moved the open Firefox tab to the ClassroomOS README). c53feb7.
- Page summaries without a model (Luhn key sentences); "summarize its read
  me" becomes two checked steps; W4 runs as four steps.
- "write a summary of my current project": a new file in state/reports from
  the project's facts, opened in Mousepad, verified by bytes and title (W5).
- Help: a short overview, "help with <topic>", "list every command".
- Reliability: a new Firefox or VS Code start (also a page that would
  start Firefox) is refused when memory and swap are both nearly used up;
  root cause of the session loss documented (earlyoom killed the session
  D-Bus, 2026-10-30). docs/PERFORMANCE_REPORT.md.
- Voice: the name before a sentence of several commands wakes; "AIOS,
  start dictation" heard 6/6 (was 0/4).
- scripts/acceptance_auto.py automates what can be automated of W1–W5;
  docs/ACCEPTANCE_REPORT.md. New docs/ARCHITECTURE.md (Mermaid, per module).
- Later: spoken names (config/spoken-names.txt) in the grammar; "which to
  vs code" slip; lone "ios" wakes; retry hint after a failed step; "move my
  newest download to …" (approve, never over a file) and "move it back";
  dictation prefers spoken punctuation (n-best); summaries skip OCR fragments.

## Latest verification (2026-11-01 10:30, HEAD 4f555d2)

- pytest **636 passed / 169 subtests**, 1 existing GLib warning, 61 s.
- Strict mypy: **no issues, 73 files**. Ruff (correctness set): clean.
- Synthetic W1–W5 (acceptance_auto 3): 6/6, 5/6, 5/6, 6/6, 6/6; dictation
  10/12. voice_eval x3: commands 433/444, page 433/444, searches 24/24,
  sentences 6/6.
- Soak `scripts/soak.py 20`: 1,296 rounds, 0 problems, no memory growth,
  no leaked threads, fds or children.
- Live (typed, by mistake): W2 and W4 verified on the real desktop 16:02
  and 16:05 UTC. Not voice acceptance.

## Human acceptance

- MIC-01–05 confirmed by Ahmad 2026-10-31. MIC-06–12 and guide steps 21–40
  open. The short help is new and MIC-01 has not been re-confirmed with it.

## Machine and remaining limits

- 1.5 GiB available, 7.6 GiB swap free (09:40); qwen3:4b needs about 3.6 GiB,
  so no local model can answer; no Claude key.
- Names not in config/spoken-names.txt are still lost in long sentences;
  2 of 12 synthetic "comma"s are still misread.
- earlyoom does not avoid dbus-daemon: a system change, proposed with exact
  commands in SECURITY_REVIEW §4, not made.
- Branch deletion was refused by the permission mode. Two Codex worktree
  branches remain (merged); state-click-review.diff is copied to
  state/backups/ (same sha256).
- X11 only; the Firefox bridge add-on is not installed.

## Next gate (Ahmad)

1. MIC-06–12: `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07
   MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`; re-check MIC-01 with the short help.
2. Review this branch's PR; decide on PR #4 separately.
3. Approve or decline the earlyoom avoid-list change; model choice (free
   about 3.6 GB, a smaller model, or a Claude key).
