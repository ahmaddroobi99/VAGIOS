# Stability and resource report

Two parts.

1. **A two-hour, read-only observation of the running Voice OS** (pid 243318, `main` code), from 2026-11-20 23:37:58
   to 2026-11-21 01:38:04 MST: 2 h 0 min 6 s, 240 samples, never more than 31 s apart.
2. **An isolated comparison of GATE-3 observe mode with the consolidated baseline**: whole suites on main and on
   main + #69, and a micro-benchmark of the guard.

Nothing was started, signalled or typed into the running instance, and no second Voice OS was started: it would
contend for the microphone, the window and the state folder. Evidence: `state/verification/post-consolidation/`
(`live-observation.csv`, one row every 30 s; `live-observation-summary.json`; `bench-guard-1.json`; the suites'
`.time` files).

**Result: stable while idle, for the full two hours.** One process with the same start time was alive in all 240
samples. Once the test load ended, its threads, file descriptors, child processes and memory did not grow, and it set
no new memory peak. It used 0.45 % of one core on average and wrote nothing to its error log. Its own once-a-minute
memory check logged all 120 minutes. The test runs loaded the machine heavily for the first 42 minutes
(23:37:58–00:19:30) and the other 78 minutes were quiet, so the window covers both. What it cannot show: action
latency, Stop responsiveness and error frequency in use. Nobody used Voice OS during the window (its audit and effect
files did not change), and those need the live sitting.

## 1. The live observation

Method: every 30 s, `live_sampler.sh` read
- `/proc/243318/{stat,status,fd}` and its children;
- the count of `python -m voice_os` processes;
- the sizes of `state/logs/panel.log`, `state/logs/memory.log`, `state/audit.jsonl` and `state/effects.jsonl`;
- `arecord -l` (capture devices), the Bridge port 47863, the Layla window (`xdotool search --pid`);
- `/proc/meminfo` and `/proc/loadavg`, and whether a test run was going.

The test runs (`chain-steps.tsv`) ran 23:37:58–00:19:30; 81 of the 240 samples saw a test process.

| Measure | Over the 2 h 0 min 6 s | Reading |
|---|---|---|
| Process | alive in all 240 samples; the same start time (`/proc/243318/stat` field 22) in all; one `python -m voice_os` process throughout | no crash, no restart, no second instance |
| CPU (the process itself) | 32.1 CPU-seconds: 0.45 % of one core on average; the busiest 5 minutes 0.5 %; the busiest 30 s 0.16 s | negligible idle cost |
| Resident memory (`VmRSS`) | 38.2 MiB at the start; 12.6 MiB at the lowest, while the tests pushed its pages out; 21.9–22.4 MiB from 00:20 to the end | flat once the load ended; no growth |
| Memory in swap (`VmSwap`) | 160.2–164.3 MiB | most of its memory was already in swap before the window (inference: the first command after a long idle may answer slowly while those pages come back) |
| Peak resident memory (`VmHWM`) | 215.2 MiB throughout | no new peak in the window |
| Threads | 7 in every sample | no thread growth |
| File descriptors | 14 at the start and the end; 16 in four single samples | no descriptor leak |
| Child processes | 0 in every sample; Voice OS's own memory check saw one 0.5 MiB helper at 01:28:31, gone by the next sample | no stray helpers |
| Error log (`state/logs/panel.log`) | unchanged: 20,344 bytes; its last line is the start at 21:55:31 | no warning or error logged |
| Audit and effect files | unchanged since 21:55:26 | no action was taken; the window measured idle behaviour only |
| Voice OS's memory log (`state/logs/memory.log`) | 120 new lines, 60 s apart, none missed | its timer kept running through the loaded stretch |
| Capture devices | three in every sample | unchanged |
| Firefox Bridge (port 47863) | not listening in any sample | not enabled, as at the baseline |
| Layla window | present in every sample | the window stayed up |
| The machine | available memory 325 MiB at the lowest (during the tests) and 2.6 GiB at the end; swap in use 3.4 GiB at the start, 8.3 GiB at the peak, 7.0 GiB at the end; load average up to 6.0 during the tests and at most 1.2 after them | the machine, not Voice OS, was under pressure |

## 2. GATE-3 observe mode against the baseline (isolated)

The same whole-suite command on the two trees, one after the other under the shared lock:

| Measure | main `19b68814` | main + #69 (observe mode in source) |
|---|---|---|
| Result | 3,571 passed, 0 failed, 0 skipped | 3,578 passed, 0 failed, 0 skipped (7 new guard tests) |
| pytest time; wall | 925.8 s; 15:43 | 857.2 s; 14:36 |
| CPU share (`time -v`) | 31 % | 30 % |
| Peak RSS of the test process | 1,334,388 KiB | 1,520,044 KiB |
| Major page faults | 1,067,820 | 214,517 |
| Lowest free memory on the machine during the run | 325 MiB | 1,055 MiB |

The main run ran under heavy memory pressure: five times the major page faults, and the machine was down to 325 MiB
free. That made it slower and capped its RSS, so neither the time nor the memory difference can be read as observe
mode's cost. The A8 author's own run measured 1,525,288 KiB, so the A8 *test session* probably uses 0.15–0.2 GiB
more; the cause was not isolated. Observe mode did not make the suite slower in any way that this measurement can
see.

The per-call cost (benchmark, main + #69 tree, temporary trail; details in `GATE3_REVIEW.md` §3): 68 ns with the
guard off; 197 ns observing a granted call; 62 µs observing and writing an ungranted call. Each written observation
is about 240 bytes, and the shared approvals trail keeps 256,000 bytes plus one old copy. Observe mode's CPU and
memory cost is negligible. Its risks are the trail's retention and a lock wait of up to 0.2 s per ungranted call when
the trail lock is busy, not load.

A live comparison (observe mode in the running session) was not run: activating GATE-3 live is withheld until Ahmad
decides (GATE3_REVIEW.md §6).

## 3. Not measured, and why

| Measure | Why not | Where it will come from |
|---|---|---|
| Action latency | no action was taken in the live session | HW-2.2 and the e2e timings in a live sitting |
| Stop responsiveness (Stop to last effect, target < 500 ms) | needs a running action and a real Stop | HW-4.1, HW-4.2 |
| Microphone availability in use | hands-free is off; the microphone opens only while the button is held | A3–A5 of the matrix |
| Browser connection stability | the Bridge is not enabled | D1, D5 after pairing |
| Error frequency in use | no use during the window | the sitting's panel log |
