# Batch startup-check-and-speech-health (feat/startup-check-and-speech-health)

- Milestone: requirements batch 3 of 2026-11-22 (`state/verification/finish-2026-11-21/requirements/BATCHES.md` §3),
  from `integrate/finish-2026-11-22` (250b2449). Test first; owned files only. One commit (the check: CAP-0001, A-1,
  SPEC-4.3.1, I-5; speech and apps: SPEC-6.12, T14.5, T14.1), gated with `--base 250b2449`.
- Checklist:
  - [x] next-steps A-1: `tests/test_cli_check.py` pins every `check` line and exit code, every probe faked; no key value
    printed (real model chain and Claude key reader with a sentinel key).
  - [x] aios-spec CAP-0001: `check` prints CPU, RAM, graphics, discrete GPU VRAM and one tier A/B/C; unreadable VRAM is
    C and said; unreadable CPU or RAM assigns none and fails the check (`tests/test_host_tier.py`). AT-0001.01/.06 run
    read-only on this laptop: Tier C in 0.60 s.
  - [x] base SPEC-4.3.1, check part: speakers listed (`pactl list short sinks`, else `aplay -l`); none says "No speaker
    is available; replies are shown only." Deferred: saying it at the window's start (`panel.py`, not this batch's).
  - [x] next-steps I-5, check part: `XDG_SESSION_TYPE` read, Wayland warned (README/USER_GUIDE text is batch 6's).
  - [x] base SPEC-6.12: `speak()` returns whether the reply played; "could not speak" logged without the words.
    Deferred: showing it in the window (`panel.py`).
  - [x] spec-milestones T14.5: a program that cannot start says "Firefox could not be started."; no-window case tested.
  - [x] spec-milestones T14.1: already met in code; test added (passed at the base).
- MANUAL-PENDING (needs the live session, a speaker or a person; never run by the agent):
  1. In the main checkout, run `./voice-os check`; confirm the Speaker, Desktop session, CPU, RAM, GPU and Tier lines
     match `aplay -l`, `echo $XDG_SESSION_TYPE`, `lscpu`, `free -h` and `lspci`, and the exit code is 0.
  2. Mute or remove the output device, ask Layla something; confirm the reply shows in the window and the log has
     "speech: could not speak" without the words.
- Finding: this laptop's MemTotal is now 7,267,968 kB (6.9 GiB, kernel 7.0.0-44); docs/ENV.md still says 7.4 GiB
  (not this batch's file).
- Blockers: none. Not pushed, not merged.
- Next: the integrator merges; the two `panel.py` halves above go to whoever owns `panel.py` next.
