"""S7: resident memory after the Vosk model loads, with the desktop already in use."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from voice_os.stt import Transcriber


def _rss_kb() -> int:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return 0


def main() -> None:
    free = subprocess.run(["free", "-m"], capture_output=True, text=True, check=False)
    print(free.stdout.strip())
    before = _rss_kb()
    started = time.perf_counter()
    Transcriber()
    load_s = time.perf_counter() - started
    after = _rss_kb()
    print(f"rss_before_kb {before}")
    print(f"rss_after_load_kb {after}")
    print(f"model_load_s {load_s:.3f}")
    print(f"delta_mb {(after - before) / 1024:.1f}")
    go = after < 1024 * 1024
    print("verdict", "GO" if go else "NO-GO")


if __name__ == "__main__":
    main()
