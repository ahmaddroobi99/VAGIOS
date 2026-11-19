"""Measure a build of Voice OS without starting it: import time, actor setup, planning time, memory.

    .venv/bin/python scripts/perf_probe.py [--tree PATH] [--runs 5]

Each figure comes from fresh subprocesses that import the code of ``--tree`` (default: this checkout) with
PYTHONPATH=<tree>/src: nothing runs on the desktop, no window opens, no microphone, no network, and nothing is
written to that tree's state (the actor's audit log goes to a temporary folder). Run it on two trees (main and a
branch) on the same machine, close together, to compare. Prints JSON.

- import_s: importing voice_os.panel (the window, with GTK) — median of --runs fresh processes.
- actor_ms: building an Actor on a stand-in desktop (registry, packs, grammar) — median.
- plan_median_us / plan_p95_us / plan_max_us: voice_os.runtime.plan on every phrase of
  tests/fixtures/parse-golden.json (as the parser sees it), one warm process; per phrase.
- rss_mib: resident memory of that process after the import, the actor and the planning.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_IMPORT = "import time; t = time.perf_counter(); import voice_os.panel; print(time.perf_counter() - t)"

_WORK = r"""
import json, statistics, tempfile, time
from pathlib import Path
t = time.perf_counter()
from voice_os.audit import AuditLog
from voice_os.authgate import EffectLog
from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.ptt import Actor
from voice_os.runtime import plan
from voice_os.parse import strip_aios
from voice_os.ptt import _words

class Desk:
    def __init__(self):
        self.window = Window(7, "Notes", "mousepad")
    def active_window(self):
        return self.window
    def __getattr__(self, name):
        return lambda *args, **kwargs: None

folder = tempfile.mkdtemp()
start = time.perf_counter()
actor = Actor(Desk(), CancelToken(), audit=AuditLog(Path(folder) / "audit.jsonl"), effects=EffectLog.memory())
actor_ms = (time.perf_counter() - start) * 1000
phrases = list(json.loads(Path("tests/fixtures/parse-golden.json").read_text(encoding="utf-8")))
times = []
for phrase in phrases:
    text = strip_aios(_words(phrase))
    began = time.perf_counter_ns()
    plan(text)
    times.append((time.perf_counter_ns() - began) / 1000)
times.sort()
rss = 0
for line in Path("/proc/self/status").read_text().splitlines():
    if line.startswith("VmRSS:"):
        rss = int(line.split()[1]) / 1024
print(json.dumps({"actor_ms": round(actor_ms, 1), "phrases": len(times),
                  "plan_median_us": round(statistics.median(times), 1),
                  "plan_p95_us": round(times[min(len(times) - 1, round(0.95 * (len(times) - 1)))], 1),
                  "plan_max_us": round(times[-1], 1), "rss_mib": round(rss, 1)}))
"""


def _run(tree: Path, code: str) -> str:
    env = {**os.environ, "PYTHONPATH": str(tree / "src")}
    done = subprocess.run([sys.executable, "-c", code], cwd=tree, env=env, capture_output=True, text=True,
                          timeout=300, check=True)
    return done.stdout.strip().splitlines()[-1]


def measure(tree: Path, runs: int) -> dict[str, object]:
    imports = sorted(float(_run(tree, _IMPORT)) for _ in range(runs))
    work = [json.loads(_run(tree, _WORK)) for _ in range(runs)]
    result: dict[str, object] = {"tree": str(tree), "runs": runs, "import_s": round(statistics.median(imports), 3)}
    for key in ("actor_ms", "plan_median_us", "plan_p95_us", "plan_max_us", "rss_mib"):
        result[key] = round(statistics.median(float(item[key]) for item in work), 1)
    result["phrases"] = work[0]["phrases"]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", type=Path, default=ROOT)
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(measure(args.tree.resolve(), max(1, args.runs)), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
