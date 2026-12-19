# Decision: kill stuck capture children (mic-capture-stop, 2026-12-19)

Decision: `voice_os.listen._stop` now tries SIGTERM with a 0.5 s wait, then SIGKILL with a 1.5 s wait, and never lets a
second wait timeout escape. The stop path itself must not raise or leave a child holding the microphone.

Alternatives:
1. Tell the person to close VS Code or force Voice OS onto the `default` device. Rejected: it treats one symptom on this
   desktop and leaves every other user with the same leak; the raw devices all capture once the stale children are gone.
2. Leave hands-free off and use push-to-talk. Rejected by Ahmad: he wants spoken commands.
3. Disable the microphone check or swallow the exception in the caller. Rejected: the child would keep the device and
   later turns would still hear nothing.

Reason: `./voice-os hear` failed with `arecord ... timed out after 1.5 seconds` and six stale `arecord` children were
alive. After killing them, each device captured 32000 bytes in one second. The cause is the child surviving SIGTERM,
not the microphone or the speech model.

Evidence: `docs/log.d/2026-12-19-mic-capture-stop.testlog.md`.

Date: 2026-12-19.
