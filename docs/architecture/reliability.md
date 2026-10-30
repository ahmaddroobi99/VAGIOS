# Reliability and resources

## The 2026-10-30 memory incident

Evidence (`journalctl`, details in docs/ENV.md and docs/TESTLOG.md):

- 12:05:09 earlyoom: 392 MiB memory and 37 MiB swap free, below its 10%/10%
  limits. It killed Firefox content processes, then small session services,
  and at 12:06:28 the session's D-Bus daemon. lightdm closed the session and
  logged in again at 12:06:32. Voice OS was never sent a signal: it was a
  **victim of the session ending, not a target and not a measured cause.**
- `/etc/default/earlyoom` protects Xorg, xfwm4, the XFCE session processes,
  lightdm, systemd and `code`, but not `dbus-daemon`. You approved adding it;
  the edit needs sudo and was left for you to run (docs/DECISIONS.md has the
  command). earlyoom measures against “user memory” (4,823 MiB here), so it
  acts when available memory falls to about 480 MiB while swap is under 10%.
- Two later exits (12:07 after use; 13:11 after use) left no error, kill or
  crash record. Their cause is unknown. Since then every start and stop is
  logged with its reason.

Measured use:

| Process | Memory |
|---|---|
| Voice OS window (Python, one Vosk small model, GTK) | 233–241 MiB RSS, flat 13:34–13:51 |
| Piper voice process (kept while the window is open) | 136–187 MiB |
| Tesseract, xdotool, xclip, xprop | Per call; exit at once |
| VS Code (two windows and extensions) at 13:00 | about 3.3 GiB |
| Firefox (daily profile) at 13:00 | about 1.4 GiB |
| `~/Desktop/AIOS-main (2)` runtime + `llama-server`, from 13:14 | 813 + 826 MiB at start |

There is one speech model instance and one voice process; nothing is loaded
twice. The window refuses a second copy of itself (`state/panel.lock`).

## Watching

| What | Where |
|---|---|
| One line a minute: Voice OS RSS, its helpers, memory and swap left | `state/logs/memory.log` (rolls at 256 KB) |
| Summary, plus other Voice OS copies and assistant runtimes (only reported) | `./voice-os memory` |
| “Memory is low” in the window under 400 MiB | `panel._hint` |
| Start and stop with the reason (window closed, SIGTERM, SIGHUP, error) | `state/logs/panel.log` |
| Live checks refuse to open windows under 1.5 GB, or swap under 10% with less than 2 GB | `scripts/field_check.py`, `scripts/vscode_a11y_probe.py` |

Long sessions: the in-memory audit list is capped at 2,000 records
(`audit.KEEP`); a soak test runs 900 commands and checks that live objects do
not grow (`test_reliability`).

There is no watchdog and no automatic restart. After an out-of-memory event a
restart loop would make things worse; you start Voice OS again yourself.

## Failure modes

| Failure | Effect | Detection | Handling today | Status |
|---|---|---|---|---|
| Session ends (logout, D-Bus killed) | Voice OS exits | panel.log “stopped: signal SIGHUP/SIGTERM” | Start again; autostart at next login | Built |
| Killed outright (SIGKILL) | Exits | “started” without “stopped” in panel.log | Same | Built |
| Misheard command | Wrong or no action | Only listed phrases act; near-tie rule; free pass only when it parses | Spoken reply says what was done; approvals for tier 2–3 | Partial: no confidence scores |
| Focus moves while dictating | Text in the wrong place | Window and title checked before each phrase | Stop; nothing typed | Built, live |
| Page loads slowly | Wrong page taken as the result | Wait for a title that matches; ignore “Mozilla Firefox” | Bounded waits, then a spoken failure | Built, live |
| OCR misreads | Wrong click or a missed word | Click only a matching name; title checked after | Spoken failure | Built, live |
| Step times out | Unknown effect | `timeout` evidence | UNKNOWN; never retried; run stops | Built |
| Enter pressed but the page did not change | Unknown submit | `title unchanged` | UNKNOWN; you check the page | Built |
| Window manager ignores a request | Window unchanged | EWMH state read back | “did not change” | Built, live |
| A program asks to save on close | Window stays | Window still in the stacking order | Reported; Voice OS does not answer it | Built, live |
| Repeated approval | Double send | Single-use pending | “There is nothing to approve.” | Built |
| Low memory | Slow, or the session dies | Memory log and hint | Warns; refuses live checks | Partial |

## Metrics

| Metric | Measured | Not yet |
|---|---|---|
| Recognition | Synthetic voices: commands 197/204, page 193/204, searches 23/24, topics left alone 60/60; decode median 0.155 s (`scripts/voice_eval.py`) | Real-voice word error rate |
| Latency | Synthetic “AIOS, open Firefox”: heard 176 ms, done 297 ms (`scripts/slice_demo.py`); VS Code focus lookup 0.13 s | p50/p95 from real use |
| Memory | Window 233–241 MiB, voice 136–187 MiB | Peak over a day of real use |
| Verification coverage | Every registered capability has `verify` | Coverage counted per session |
| Unintended actions | None seen in the live checks | Rate over real sessions |

`./voice-os hear` shows level, clipping and what each recognizer pass heard
for one spoken command; it is the first tool for a real-microphone problem.
