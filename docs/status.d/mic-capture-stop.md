# Batch mic-capture-stop (branch fix/mic-capture-stop, base all-in-one)

Milestone: make spoken commands work on this desktop again. Hands-free had been turned on and the app restarted,
but no spoken phrase produced a response.

Diagnosis (real output): `./voice-os hear` failed with
`Command '['arecord', '-D', 'plughw:0,7', ...]' timed out after 1.5 seconds`; `pgrep -af arecord` showed six stale
capture children. `_stop()` in `src/voice_os/listen.py` sends SIGTERM and waits twice; `arecord` ignores SIGTERM here,
so the process survives, keeps the device, and later captures get no sound. After killing the stale children,
`arecord -d 1` on plughw:0,6 / 0,7 / 0,0 / default each returned exit 0 and 32000 bytes.

Checklist:
- [ ] `_stop()` escalates to SIGKILL and never lets a second wait raise.
- [ ] A regression test pins the escalation with a fake process.
- [ ] Gate (`--targeted`) passes; the app restarts with hands-free on and the real microphone path is retested by Ahmad.

Blockers: the spoken path needs Ahmad's voice; it is MANUAL-PENDING until he tests it.

Next step: run the gate, commit, merge into `all-in-one`, push, restart the app, ask Ahmad to speak.

Resource use: idle RSS about 26 MiB before start; after start about 144-161 MiB with helper peak about 1.3 GB during
model load (state/logs/memory.log, 12:06-12:07). Not re-measured after the fix yet.
