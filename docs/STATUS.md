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

## Latest verification (2026-11-01, HEAD a680609 + docs)

- pytest **624 passed / 169 subtests**, 1 existing GLib warning, 58 s.
- Strict mypy: **no issues, 72 files**. Ruff (correctness set): clean.
- Synthetic W1–W5 (acceptance_auto 3): 5/6, 6/6, 6/6, 1/6, 5/6;
  dictation punctuation 2/4 ("comma" misheard). voice_eval x3: commands
  435/444, page 425/444, searches 22/24, sentences 2/6.
- Live (typed, by mistake): W2 and W4 verified on the real desktop 16:02
  and 16:05 UTC. Not voice acceptance.

## Human acceptance

- MIC-01–05 confirmed by Ahmad 2026-10-31. MIC-06–12 and guide steps 21–40
  open. The short help is new and MIC-01 has not been re-confirmed with it.

## Machine and remaining limits

- 1.5 GiB available, 7.6 GiB swap free (09:40); qwen3:4b needs about 3.6 GiB,
  so no local model can answer; no Claude key.
- The small Vosk model lacks "classroom": repository names in long sentences
  are lost (W4 1/6). "comma" in dictation is misheard.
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
