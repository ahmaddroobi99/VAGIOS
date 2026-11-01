# Performance and reliability report

**Date:** 2026-11-01. **Machine:** Acer, Xubuntu, X11, 7.4 GiB RAM, swap = 8 GiB `/swapfile` + 3.7 GiB zram. All numbers were measured on this machine today unless a date says otherwise. Where a number comes from a log, the log is named.

## 1. Why the desktop session ended (root cause)

| When | What the journal and `state/logs/memory.log` show |
|---|---|
| 2026-10-30 12:06 | earlyoom (SIGTERM when available memory **and** free swap are both ≤ 10%) killed nine Firefox content processes, then desktop services, then the session `dbus-daemon`; lightdm closed the session (docs/ENV.md). |
| 2026-10-30 14:41–14:52 | Swap was only 3.7 GiB then. Free swap fell to **112 KiB** (14:48) and **84 KiB** (14:52). Processes Voice OS had started counted 1.3–3.5 GiB (`helpers_kib`). That counts everything it launched, e.g. a Firefox it opened stays its child. |
| 2026-10-30 15:04 | earlyoom sent SIGTERM to `dbus-daemon --session` (oom_score 800): the session ended again. |
| after 2026-10-30 | An 8 GiB swap file was added. On 2026-10-31 and today, swap free stayed at 6–11 GiB and earlyoom only logged hourly status lines. No kill since. |
| 2026-10-31 15:00 | Boot ended with no shutdown lines and memory at 56% available at 14:49: a power-off or hang, **not** a memory kill (no earlyoom or kernel OOM lines). |

Conclusion: the session loss was memory pressure on a 7.4 GiB machine with 3.7 GiB of swap, and earlyoom chose the session bus because it is not on the avoid list. Voice OS itself was 40–290 MiB. What it had started, plus Firefox, VS Code, other assistants' runtimes and a local model, filled memory.

## 2. Changes made

- **Launch headroom** (a97c538, `memwatch.launch_headroom`). Before starting a Firefox or VS Code that is not already open, Voice OS reads `/proc/meminfo`. It refuses with the reason when the start (about 800 / 1000 MiB) would leave under 15% of memory while swap is under 25% free. The thresholds mirror earlyoom's 10% / 10%, with a margin. An open window is still brought forward and small programs are not checked. The same check runs before a page starts Firefox (`sites.open_https`). Tests: `tests/test_memwatch.py::HeadroomTests` (4 memory states, the actor refusing and then focusing).
- Already present (2026-10-31): a local model is chosen only if it fits in free memory with 600 MiB to spare, and it is released when memory runs low. One memory line a minute goes to `state/logs/memory.log`, and `voice-os memory` summarizes it.
- **Not changed (needs approval):** earlyoom's avoid list. The exact commands are in `docs/SECURITY_REVIEW.md` §4.

## 3. Measurements (2026-11-01)

| What | Result | How |
|---|---|---|
| Test suite | 622 passed + 169 subtests, 58.5 s, peak RSS 277 MiB | `/usr/bin/time -v .venv/bin/python -m pytest -q` (before the last features: 604 tests, 59.6 s, 277,180 KiB) |
| Import of actor, registry and panel modules | 0.13 s, RSS 30 MiB | in-process timer |
| Vosk small model load | 0.44 s, RSS +150 MiB (to 180 MiB) | `Transcriber(COMMAND_MODEL)` |
| Piper synthesis, first sentence / warm | 2.13 s / 0.08 s | `speech._ENGINE.wav(...)` (separate Piper process) |
| Decoding one command (grammar pass) | 0.16 s median, 1.16 s max over 888 decodes; 0.92 s for one long reply sentence | `scripts/voice_eval.py 3` |
| Plan + dry run of a command, actor already built | 0–3 ms (`scroll down`, `what time is it`, `open firefox and go to github`, `write a summary of my current project`) | `answer_phrase(..., dry_run=True)` on a fake desktop |
| `voice-os --dry-run run "…"` end to end | 3.4–7.3 s wall, RSS 32 MiB; most of it is Piper speaking the reply | `/usr/bin/time` |
| Searching the six home folders for an absent name | 0.10 s warm, 0.25 s cold (50,000–100,000 entries) | 2026-10-31, `homefiles.find_in_home` |
| Project summary of this repository | under 1 s (193 files, three git reads) | `projectreport.compose` |
| Memory now | 1.5 GiB available, 7.6 GiB swap free; Firefox ~2.4 GiB, VS Code ~1.5 GiB, this Claude session 267 MiB | `free -m`, `ps -eo rss,comm` |
| Voice OS window, last session | 257–287 MiB RSS + 184–220 MiB helpers (Piper, OCR) | `state/logs/memory.log`, 2026-10-31 22:48–22:50 |
| 20-minute soak (2026-11-01, with today's read-only commands) | 1,296 rounds, 0 problems, RSS + swap ≤ 94,768 KiB with no growth, threads 1, fds 4–5, no stray children | `scripts/soak.py 20` |
| 20-minute soak (2026-10-31) | 1,374 rounds, 0 problems, +452 KiB RSS, threads 1, fds 4–5, no stray children | `scripts/soak.py 20` |

## 4. Remaining risks

- A local model and the browser cannot run together here. qwen3:4b needs about 3.6 GiB and 1.5–2 GiB is typically free. Model features fall back or say why.
- No hours-long soak with Firefox, VS Code and the panel listening has been run. `scripts/soak.py 120` alongside a working session is the next measurement.
- The launch headroom estimates (800 / 1000 MiB) come from the RSS of the running programs, not from a controlled cold start.
- Every page opened while Firefox is closed (`sites.open_https`: sites, searches, GitHub) now goes through the same headroom check before Firefox starts. A new tab in a running Firefox is not checked, and Firefox's own memory growth from tabs is not limited.
