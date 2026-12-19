# Batch aios-v1 (release/aios-v1)

- Milestone: Ahmad's brief of 2026-12-19 ("finish, certify and launch"): an intelligent opening and closing, a
  confirmed shutdown, and interrupting her while she speaks.
- Checklist:
  - [x] Opening: one short greeting after start (`Panel._start_up`, `_greet`, `voice_os.presence.opening`) that fits
        the hour and names only what is wrong (no speech model, no microphone, no cloud model) and what a restart
        left unfinished. `"greeting": false` in settings.json keeps the start silent.
  - [x] Closing: "go to sleep", "goodbye", "good night" (with her name) put her to sleep, which listens only for "Hey
        Layla" / "Layla, wake up" with the small paused grammar; waking after an hour or more greets the part of the
        day. "hello", "how are you" are answered. The orb and the window say "Sleeping".
  - [x] "Shut down the computer", "restart the computer", "log out of this computer": the capability `power_off`
        (pack `voice_os.power`, tier 2): she says what ends and waits for approve; only the running window starts
        the session tool (`lifecycle.start_power`: `xfce4-session-logout --halt|--reboot|--logout`, else logind's).
        These phrases were refused before (`controls.refusal_line`); the golden phrase changed with the owner's brief.
  - [x] Barge-in: a stop word said while she speaks a reply ends it (`Panel._stop_ready`, `_hear_stop`); words of
        her own reply heard back are dropped; `"barge_in": false` restores the older rule.
  - [x] New stop words: "stop everything", "stop what you're doing", "stop what you are doing".
  - [x] `voice-os quit`: the running window takes a request file and quits as Quit Layla does (no process signalled).
  - [x] A question about the world ("what is a Kalman filter") is answered in words also with the autopilot on
        (`planning.knowledge_question`); it was planned as steps and refused ("no registered capability").
- Changed files: `src/voice_os/presence.py` (new), `src/voice_os/power.py` (new), `panel.py`, `ptt.py` (net -1 line),
  `handsfree.py`, `parse.py`, `orb.py`, `lifecycle.py`, `runtime.py`, `packs.py`, `controls.py`, `fuzzy.py`, tests.
- Verification: after fixing the full-suite findings, 4162 passed, 30 skipped, 11012 subtests, 0 failures/errors;
  targeted suites 145 passed and 528 subtests. Ruff and `git diff --check` passed. CPU and peak RSS were not measured;
  see docs/log.d/2026-12-19-aios-v1.testlog.md and docs/log.d/2026-12-19-main.testlog.md.
- Live checks: the greeting, sleep and wake with the real microphone and the person's own voice are MANUAL-PENDING;
  the real shutdown is never run by a test (it would end the session).
- Publication: another agent in this checkout found GitHub push authentication unavailable, so nothing was pushed to
  `ahmaddroobi99a/VAGIOS` (empty) or `ahmaddroobi99/voice-os`; `61d4d88` (on `fix/n-run-17`, already pushed) lacks the
  commit trailer, so the gate is judged with `--base 4fa4874b`.
- Merged into the local `main` as `9b784df5` (Ahmad, 2026-12-19: "push to remote, make all open PRs merged, then
  repull all in one branch"); whole suite 4176 passed, 30 skipped; launched from `main` and left running.
- Next step: push `main` once this computer has a GitHub login (no `gh`, SSH key or credential store here);
  `ahmaddroobi99a/VAGIOS` has no open PRs, and the private `ahmaddroobi99/voice-os` cannot be read without a login.
