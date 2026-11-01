"""Live acceptance on the real desktop: typed phrases through one long-lived actor, with a record of what happened.

    .venv/bin/python scripts/live_session.py <name> "phrase one" "approve" "phrase two" ...

The phrases go, in order, to the same actor the Voice OS window uses (real desktop, screen, players and model
chain), so approvals given as a later phrase apply. Nothing is spoken and the microphone is not used: this is a
typed live run, not voice acceptance. For each phrase it records the reply, seconds, and the audit records
written (capability, tier, approval, verified, evidence); the autopilot's plan and step history when one ran.
The record goes to state/acceptance/live-<name>-<time>.json. Replies are printed in full.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.__main__ import build_actor  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    name, phrases = sys.argv[1], sys.argv[2:]
    actor = build_actor()
    began = time.monotonic()
    steps = []
    for phrase in phrases:
        mark = actor.runtime.audit.mark()
        start = time.monotonic()
        said = str(actor.accept(phrase))
        seconds = round(time.monotonic() - start, 1)
        records = [{key: record.get(key) for key in ("capability", "tier", "approval", "verified", "evidence")}
                   for record in actor.runtime.audit.since(mark)]
        print(f"\n> {phrase}\n  [{seconds}s] {said}")
        for record in records:
            print(f"    {record['capability']} tier {record['tier']} {record['approval']} verified={record['verified']}"
                  f" ({str(record['evidence'])[:90]})")
        steps.append({"phrase": phrase, "said": said, "seconds": seconds, "records": records})
    session = actor.autopilot.last
    plan = None
    if session is not None and session.plan is not None:
        plan = {"state": session.state, "parts": session.plan.parts, "steps": session.plan.describe(),
                "history": session.history, "replans": session.replans, "retried": sorted(session.retried)}
        print(f"\nAutopilot: {session.state}; {actor.autopilot.progress()}")
    total = round(time.monotonic() - began, 1)
    out = ROOT / "state" / "acceptance"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"live-{name}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"name": name, "seconds": total, "phrases": steps, "autopilot": plan,
                                "note": "typed live run on the real desktop; not microphone acceptance"}, indent=1),
                    encoding="utf-8")
    print(f"\nTotal {total}s. Record: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
