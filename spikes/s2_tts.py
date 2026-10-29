"""S2: time until espeak produces audio, and spd-say's wait time. No new packages."""

from __future__ import annotations

import shutil
import subprocess
import time

PHRASE = "uBlock Origin is installed."


def _cpu_during(argv: list[str]) -> tuple[float, float]:
    started = time.perf_counter()
    proc = subprocess.run(argv, capture_output=True, check=False)
    elapsed = time.perf_counter() - started
    return elapsed, proc.returncode


def espeak_first_audio() -> None:
    samples = []
    for _ in range(5):
        started = time.perf_counter()
        proc = subprocess.Popen(
            ["espeak", "--stdout", "-s", "155", PHRASE],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        assert proc.stdout is not None
        header = proc.stdout.read(44)
        first = time.perf_counter() - started
        rest = proc.stdout.read()
        done = time.perf_counter() - started
        proc.wait(timeout=10)
        samples.append((first, done, len(header) + len(rest)))
    firsts = sorted(item[0] for item in samples)
    dones = sorted(item[1] for item in samples)
    print(f"espeak_stdout_first_byte_s min {firsts[0]:.3f} median {firsts[len(firsts)//2]:.3f} max {firsts[-1]:.3f}")
    print(f"espeak_stdout_done_s min {dones[0]:.3f} median {dones[len(dones)//2]:.3f} max {dones[-1]:.3f}")
    print(f"espeak_stdout_bytes {samples[-1][2]}")
    elapsed, code = _cpu_during(["espeak", "-s", "155", PHRASE])
    print(f"espeak_speaker_s {elapsed:.3f} exit {code}")


def spd_say() -> None:
    if not shutil.which("spd-say"):
        print("spd-say MISSING")
        return
    elapsed, code = _cpu_during(["spd-say", "-w", PHRASE])
    print(f"spd_say_wait_s {elapsed:.3f} exit {code}")


if __name__ == "__main__":
    espeak_first_audio()
    spd_say()
