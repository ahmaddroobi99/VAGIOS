# Runbook: the host's CPU or memory could not be read

Written 2026-11-26 against `1dccb53b`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints one of these lines, with `CPU: unreadable` or `RAM: unreadable` above it, and exits 1:

```text
Tier: none (the CPU model could not be read)
Tier: none (the memory total could not be read)
```

Only `check` reads the host tier at `1dccb53b` (`src/voice_os/__main__.py` `_check`): this line stops no command of
the assistant, but the check does not pass until the host can be read.

## Cause

`sysinfo.inspect_host()` (`src/voice_os/sysinfo.py`) only reads. It takes the CPU's name from `/proc/cpuinfo`
("model name") and, when that file does not have it, from `lscpu` ("Model name"); it takes the memory from
`/proc/meminfo` ("MemTotal"). It assigns no tier when:

- neither `/proc/cpuinfo` nor `lscpu` gives a model name ("the CPU model could not be read"): `/proc/cpuinfo` cannot
  be read or has no "model name" line, and `lscpu` is missing, fails, or takes too long;
- `/proc/meminfo` cannot be read, or has no "MemTotal" line with a number ("the memory total could not be read").

On an ordinary desktop both files are there. The likely cause is running `check` somewhere that hides `/proc`: a
sandbox, a container, or a confined terminal (not seen on this laptop; `docs/ENV.md` has its CPU and memory).

A graphics card that cannot be read is a different line and not a failure: `Tier: C (the VRAM could not be read)`.

## Fix

1. Read what the system gives (reads only):

   ```bash
   grep -m1 "model name" /proc/cpuinfo
   lscpu | grep "Model name"
   grep MemTotal /proc/meminfo
   ```

2. If these print nothing here but do in an ordinary terminal, run `./voice-os check` from the ordinary terminal.
3. If `lscpu` is missing and `/proc/cpuinfo` has no "model name" (some ARM machines): `lscpu` is in `util-linux`,
   which a desktop installation already has. Installing a package is a gate: it needs Ahmad's word.

## Confirm

`./voice-os check` prints `CPU: <name>`, `RAM: <number> GiB` and `Tier: A`, `B` or `C` with its reason, and no other
failure. (MANUAL-PENDING: not run for this page; the lines are pinned on canned readings by
`tests/test_host_tier.py`.)
