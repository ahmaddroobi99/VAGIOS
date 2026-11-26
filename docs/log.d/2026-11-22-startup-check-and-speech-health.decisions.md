# Decisions: startup-check-and-speech-health (2026-11-22)

Batch 3 of `state/verification/finish-2026-11-21/requirements/BATCHES.md`, branch `feat/startup-check-and-speech-health`
from `integrate/finish-2026-11-22` (250b2449). Owned files only: `src/voice_os/{__main__,sysinfo,speech,apps,listen}.py`,
four new test files, `scripts/test_report.py` (registration), these entries.

## D1. The tier thresholds are decimal gigabytes (CAP-0001)

- Decision: Tier A when a discrete GPU reports at least 16 x 10^9 bytes of VRAM, Tier B at least 8 x 10^9, else C
  (`sysinfo.TIER_A_BYTES`, `TIER_B_BYTES`).
- Alternatives: binary GiB (16 x 2^30).
- Reason: drivers report a little less than the card's size (nvidia-smi: a 16 GB card about 16,376 MiB, an 8 GB card
  about 8,188 MiB). Binary thresholds would put every 16 GB card in Tier B and every 8 GB card in Tier C. Decimal keeps
  them in their tier, and a 12 GiB card (12.9 x 10^9) stays below A, a 6 GiB card (6.4 x 10^9) below B.
- Evidence: `tests/test_host_tier.py::TierTests::test_a_discrete_gpu_with_enough_vram_is_tier_a` (16,376 MiB is A),
  `::test_a_discrete_gpu_with_8_to_16_gb_is_tier_b` (8,188 and 12,282 MiB are B).

## D2. What counts as a discrete GPU, and where VRAM is read

- Decision: display controllers (PCI class 03xx) from `lspci -Dnn`; NVIDIA (10de) and AMD (1002) count as discrete,
  Intel (8086) only an Arc card. VRAM: `nvidia-smi --query-gpu=pci.bus_id,memory.total --format=csv,noheader,nounits`
  (only when an NVIDIA GPU is listed and nvidia-smi is installed), else amdgpu's sysfs `mem_info_vram_total` for that
  PCI address. CPU model from `/proc/cpuinfo`, `lscpu` only when it has no model name (ARM); RAM from `/proc/meminfo`.
- Alternatives: names from sysfs only (no lspci; needs the pci.ids database to name the card); a name list for AMD APUs.
- Reason: the batch names these readers; each is a listing with a fixed argv, no shell, `LC_ALL=C` and a 5 s limit, so
  the whole inspection ends inside REQ-0001.06's 30 s, downloads nothing, and starts no tool that is not installed.
- Known limit: an AMD APU's integrated graphics count as discrete; their carve-out VRAM (or an unreadable one) still
  gives Tier C, so the tier is right but the line says "Discrete GPU". A large configurable carve-out (16 GB+) would
  read as Tier A.

## D3. An unreadable CPU or memory fails `check`; a missing speaker or a Wayland session does not

- Decision: no tier (REQ-0001.07) makes `voice-os check` exit 1, like a missing tool. No speaker prints "Speaker: No
  speaker is available; replies are shown only." and Wayland prints a warning line; neither changes the exit code.
- Reason: AT-0001.07 calls an unreadable host a failure. Without a speaker the window still shows every reply, so Voice
  OS still works; the I-5 proposal asks for a warning on Wayland, and XWayland windows still answer xdotool.
- Evidence: `tests/test_cli_check.py::CheckTests::test_the_host_tier_is_printed_and_an_unreadable_host_exits_1`,
  `::test_no_speaker_is_said`, `::test_wayland_is_warned_and_x11_is_not`.

## D4. Speakers: pactl's sinks, else aplay's list

- Decision: `listen.playback_devices()` asks `pactl list short sinks`; when pactl is missing or no server answers it
  reads `aplay -l`. A server that answers with only the dummy sink (`auto_null`) has no speaker.
- Reason: the sound server is what plays a reply (aplay's default device is PipeWire here), so its answer wins when it
  gives one. This machine has no pactl (docs/ENV.md), so `aplay -l` is what it reads. Both only list.
- Not done: the "and at start" half of SPEC-4.3.1 (saying it when the window starts) needs `panel.py`, which this batch
  does not own: deferred.

## D5. `speak()` returns whether the words played; "could not speak" goes to stderr without the words

- Decision: `speech.speak` returns True when the reply played to the end (or there was nothing to say), False when Stop
  came first or no engine played it; only the last case prints `speech: could not speak: neither Piper nor espeak
  played the reply` to stderr (the window's log). A Popen OSError for aplay or espeak is now a failed engine, so Piper's
  missing player falls back to espeak as a failed aplay already did, instead of raising out of the speaking thread.
- Reason: SPEC-6.12. The words are the person's, so the log never holds them. What is spoken and when is unchanged;
  callers that ignore the value (the window, the command line's `_speak`) work as before.
- Not done: showing "could not speak" in the window (SPEC-6.12's "show") needs `panel.py`: deferred.

## D6. A program that cannot be started is said by name

- Decision: `apps._spawn` catches OSError (not installed, not executable) and returns False; `focus_or_launch` says
  "<App> could not be started." (T14.5). The effect guard's refusals are RuntimeErrors (`authgate.Refused`), never
  caught here.
- Observation: a start that shows no window ("Firefox did not open.") is a passing failure and is tried once more
  (`autopilot._PASSING`, C2-3), so the no-window test allows one or two starts.

## D7. T14.1 was met in code; only the test was missing

- `listen.pick_device()` with an empty `arecord -l` and a default device that gives no sound returns None; the actor
  says "No microphone is available." and starts nothing; `voice-os hear` loads no model; listen mode stops before it
  speaks. The new test passed on its first run at 250b2449 (recorded in the testlog); no product change.

## D8. The continuation kept the first agent's change as it was (2026-11-23)

- Decision: the first agent stopped at a usage limit with the whole change uncommitted. Its diff was read against the
  brief and the batch items and kept unchanged: the owned files only, every subprocess in the new tests faked, the
  effect guard's `require("spawn", ...)` still in `apps._default_spawn` (a fake spawn never reaches it, as in
  `tests/test_m1.py`), and each caller of `focus_or_launch` (registry, procctl's restart, agents) already handles a
  returned sentence. `verify_window` accepts only "<App> is open.", so "Firefox could not be started." is recorded as
  a failed step, as "did not open." was.
- The before-evidence was taken again in a detached worktree at 250b2449 with only the four new test files (no
  `git stash`), because the first agent's red runs were in the batch worktree itself.
- AT-0001.01 and .06 were run read-only on this laptop (`inspect_host()` from the worktree's `src/`: /proc, `lspci`;
  no nvidia-smi or pactl here): CPU and RAM match `lscpu` and `free -h`, no discrete GPU, Tier C, in 0.60 s, no model
  file written.
