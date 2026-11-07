"""Browser navigation trials: verified success, false successes, latency, fallback and retries.

    .venv/bin/python scripts/browser_trials.py --simulated
    .venv/bin/python scripts/browser_trials.py --live --yes-drive-my-desktop [--trials 20]

--simulated runs the twenty scripted trials of tests/test_browser_trials.py through the real pick path on fakes
(no browser): it shows the verifier's decisions against known truth; its times are the logic's, not a browser's.

--live drives the real Firefox on this desktop through the same actor the window uses (scripts/live_session.py):
for each trial it searches DuckDuckGo for a query, says "open the Nth result", and records the reply, the time,
the audit record and the verifier's signals; then, three seconds later, it observes the page again (the bridge
add-on's report when it is paired, else the window title) as a second, later reading. It takes the keyboard and
mouse for several minutes, so it runs only with --yes-drive-my-desktop. Whether a success was false needs a
person's look for trials without the add-on (the record lists the window title and the result picked).

Records go to state/acceptance/browser-trials-<mode>-<time>.json. Nothing here invents a number: every figure in
the summary is computed from the trials in the record.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

QUERIES = [
    ("ros 2 simulation tutorial", 1), ("kalman filter explained", 1), ("gazebo harmonic install", 2),
    ("python asyncio tutorial", 1), ("linux xdotool examples", 2), ("tesseract ocr page segmentation", 1),
    ("rust ownership guide", 3), ("pid controller tuning", 1), ("sqlite secure delete pragma", 1),
    ("firefox webextension tabs api", 2), ("numpy broadcasting", 1), ("isaac sim getting started", 2),
    ("moveit 2 tutorials", 1), ("slam toolbox ros 2", 2), ("opencv aruco detection", 1),
    ("whisper speech recognition", 3), ("vosk python example", 1), ("xubuntu keyboard shortcuts", 2),
    ("systemd user service", 1), ("kalman filter pdf introduction", 3),
]


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    seconds = sorted(float(row["seconds"]) for row in rows)
    if not seconds:
        return {"trials": 0}
    p95 = seconds[min(len(seconds) - 1, round(0.95 * (len(seconds) - 1)))]
    claimed = [row for row in rows if row["claimed"]]
    return {
        "trials": len(rows),
        "claimed_success": len(claimed),
        "verified_success": sum(1 for row in claimed if row["verified"]),
        "verified_success_rate": round(sum(1 for row in claimed if row["verified"]) / len(rows), 3),
        "uncertain": sum(1 for row in rows if row["said"].startswith("A page opened")),
        "median_seconds": round(statistics.median(seconds), 2),
        "p95_seconds": round(p95, 2),
        "max_seconds": round(seconds[-1], 2),
        "fallback_rate": round(sum(1 for row in rows if row["fallback"]) / len(rows), 3),
        "retries": sum(int(row.get("retries", 0)) for row in rows),
    }


def simulated() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from tests.test_browser_trials import run_all, summary

    outcomes = run_all()
    rows = [{"trial": item.trial.name, "truth": item.trial.truth, "said": item.said, "claimed": item.claimed,
             "verified": item.verified, "correct": item.correct, "false_success": item.false_success,
             "seconds": round(item.seconds, 3), "fallback": item.fallback, "retries": item.attempts - 1}
            for item in outcomes]
    return rows, {**summary(outcomes), "note": "simulated: fakes, known truth; times are the logic's, not a browser's"}


def _with_bridge(actor: Any) -> None:
    """Read pages through the bridge add-on, as the window does, when it is turned on and paired; else OCR. The
    window holds the bridge's port while it runs, so quit the Voice OS window first for a run with the add-on."""
    from voice_os import bridge
    from voice_os.paths import STATE
    from voice_os.lifecycle import load_settings

    if not bridge.wanted(load_settings(STATE / "settings.json")):
        print("The browser bridge is off: these trials read pages by OCR.")
        return
    started = bridge.start()
    if isinstance(started, str):
        print(f"{started} These trials read pages by OCR.")
        return
    deadline = time.monotonic() + 25
    while not started.connected and time.monotonic() < deadline:
        time.sleep(0.5)
    print("The add-on is connected." if started.connected else "The add-on did not connect in 25 s; OCR is used.")
    actor.runtime.screen = bridge.BridgedScreen(actor.runtime.screen, started, actor.runtime.desktop)


def live(count: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from voice_os.__main__ import build_actor

    actor = build_actor()
    _with_bridge(actor)
    rows: list[dict[str, Any]] = []
    ordinals = {1: "first", 2: "second", 3: "third"}
    for query, index in QUERIES[:count]:
        searched = str(actor.accept(f"search the web for {query}"))
        time.sleep(2.0)
        mark = actor.runtime.audit.mark()
        start = time.monotonic()
        said = str(actor.accept(f"open the {ordinals[index]} result"))
        seconds = time.monotonic() - start
        records = [record for record in actor.runtime.audit.since(mark) if record.get("capability") == "pick_result"]
        record = records[-1] if records else {}
        notes = actor.runtime.notes
        check = notes.get("pick_check")
        time.sleep(3.0)
        later: dict[str, Any] = {}
        screen = actor.runtime.screen
        active = actor.runtime.desktop.active_window()
        if active is not None:
            later["title"] = active.title
            reader = getattr(screen, "page_snapshot", None)
            snapshot = reader(active.id) if callable(reader) else None
            if snapshot is not None:
                from voice_os.pagecontrol import source_link

                later["address"] = source_link(snapshot.url)
        rows.append({
            "query": query, "index": index, "search_said": searched, "said": said, "seconds": round(seconds, 2),
            "claimed": said.startswith("Opened "), "verified": bool(record.get("verified")),
            "evidence": str(record.get("evidence", ""))[:600], "picked": notes.get("pick"),
            "fallback": "results_page" not in notes, "retries": max(0, int(record.get("attempts", 1) or 1) - 1),
            "judgement": check.evidence() if check is not None and hasattr(check, "evidence") else "",
            "three_seconds_later": later,
        })
        notes.pop("results_page", None)
        print(f"[{seconds:5.1f}s] {query!r} #{index}: {said}")
    return rows, {**_summary(rows), "note": "live on the real desktop; false successes need a person's review"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--simulated", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--yes-drive-my-desktop", action="store_true")
    parser.add_argument("--trials", type=int, default=20)
    args = parser.parse_args()
    if args.live and not args.yes_drive_my_desktop:
        print("--live takes the keyboard and mouse for several minutes; add --yes-drive-my-desktop to run it.")
        return 2
    rows, report = simulated() if args.simulated else live(max(1, min(args.trials, len(QUERIES))))
    out = ROOT / "state" / "acceptance"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"browser-trials-{'simulated' if args.simulated else 'live'}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"summary": report, "trials": rows}, indent=1), encoding="utf-8")
    for row in rows:
        mark = "ok " if row.get("correct", True) else "BAD"
        print(f"{mark} {row['seconds']:6.2f}s {row.get('trial') or row.get('query')}: {row['said'][:110]}")
    print(json.dumps(report, indent=1))
    print(f"Record: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
