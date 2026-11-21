# Test log — consolidate-main, push and sync — 2026-11-20

Follows `2026-11-20-consolidate-main.testlog.md`, which is on main unchanged (entry files are append-only).
Evidence directory: `/home/ahmad/Desktop/OS/state/verification/consolidate-main/`.

## Push, synchronization and rerun

| Command | Actual result | Evidence |
|---|---|---|
| `git commit -F merge-message-2.txt` in the worktree, then the 14 tips and `4336587c` checked with `git merge-base --is-ancestor` | `11dd422c`, 15 parents; every tip is an ancestor | |
| `git push origin HEAD:main`, `git fetch`, `gh pr view` | `4336587c..11dd422c`, fast-forward; `origin/main` = `11dd422c`; #33–#42, #66, #68 MERGED; #69 OPEN (its branch is at A8) | |
| `kill -TERM 3130` (Ahmad's word), then in the root checkout `git checkout main`, `git pull --ff-only origin main` | `panel.log`: "Voice OS stopped: signal SIGTERM" at 21:55:16; root checkout clean on `main` at `11dd422c` | `state/logs/panel.log` |
| `./voice-os check` (host) | PASS, exit 0: both speech models, arecord/xdotool/tesseract/xclip/espeak/firefox/import, 3 microphones, GTK, accessibility, hands-free off, start at login on; Claude API key unset (as before). Wall 0.65 s, peak RSS 69 MiB | `check-host.log`, `.time` |
| `./voice-os run --dry-run "open mousepad"` | PASS, exit 0: "heard: open mousepad", "Mousepad would be opened." Wall 4.83 s, peak RSS 44 MiB | `dry-run.log`, `.time` |
| `setsid -f ./voice-os` (session DISPLAY, XAUTHORITY, DBus) | Started: `panel.log` "Voice OS started, pid 243318" at 21:55:31; process alive, Layla window listed by `wmctrl` | startup only; no spoken command or speaker check |

## Correction

`353d1276` appended the section above to `2026-11-20-consolidate-main.testlog.md` after that file was already on main.
The gate's `append_only` check reported it (1 violation), but the command chain that ran the gate went on to commit and
push, because the gate's exit status was hidden behind a pipe. The next commit restores that file byte for byte from
`11dd422c` and moves the section here. Nothing else in `353d1276` is affected; no history is rewritten.
