"""S3: an out-of-band cancel kills the worker and no further step is recorded."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

OUT = Path("/tmp/voice-os-s3-effects.txt")
CHILD = r"""
import time
from pathlib import Path
path = Path("/tmp/voice-os-s3-effects.txt")
for i in range(40):
    with path.open("a") as handle:
        handle.write(f"{time.time():.6f} {i}\n")
    time.sleep(0.1)
"""


def main() -> int:
    OUT.unlink(missing_ok=True)
    proc = subprocess.Popen([sys.executable, "-c", CHILD], start_new_session=True)
    time.sleep(0.35)
    cancelled_at = time.time()
    os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=2)
    dead_at = time.time()
    lines = OUT.read_text().splitlines() if OUT.exists() else []
    stamps = [float(line.split()[0]) for line in lines]
    late = [stamp for stamp in stamps if stamp > cancelled_at + 0.02]
    stop_ms = (dead_at - cancelled_at) * 1000
    last_delta_ms = (max(stamps) - cancelled_at) * 1000 if stamps else 0
    print(f"effects {len(lines)}")
    print(f"stop_to_process_dead_ms {stop_ms:.1f}")
    print(f"stop_to_last_effect_ms {last_delta_ms:.1f}")
    print(f"effects_after_cancel {len(late)}")
    ok = stop_ms < 500 and not late and proc.returncode is not None
    print("verdict", "GO" if ok else "NO-GO")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
