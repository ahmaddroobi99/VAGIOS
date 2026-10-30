"""Drive the stand-in player with Voice OS's Media class. Run under dbus-run-session.

Prints one JSON line with what Media read and did, plus raw gdbus output.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.media import Media, run_tool  # noqa: E402

player = subprocess.Popen(
    [sys.executable, str(Path(__file__).with_name("fake_mpris.py"))],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
)
try:
    assert player.stdout is not None
    ready = player.stdout.readline().strip()
    media = Media()
    found = media.current()
    assert found is not None, "no player found"
    name = found.name
    report: dict[str, object] = {
        "ready": ready,
        "players": media.players(),
        "status": found.status,
        "title": found.title,
        "raw_metadata": run_tool(
            ["gdbus", "call", "--session", "--dest", name, "--object-path", "/org/mpris/MediaPlayer2",
             "--method", "org.freedesktop.DBus.Properties.Get", "org.mpris.MediaPlayer2.Player", "Metadata"]
        ),
        "raw_position": run_tool(
            ["gdbus", "call", "--session", "--dest", name, "--object-path", "/org/mpris/MediaPlayer2",
             "--method", "org.freedesktop.DBus.Properties.Get", "org.mpris.MediaPlayer2.Player", "Position"]
        ),
        "can_seek": media.can(name, "CanSeek"),
        "position_before": media.position(name),
    }
    report["seek_back_ok"] = media.call(name, "Seek", "int64 -10000000")
    report["position_after_back"] = media.position(name)
    report["seek_ahead_ok"] = media.call(name, "Seek", "int64 120000000")
    report["position_after_ahead"] = media.position(name)
    report["pause_ok"] = media.call(name, "Pause")
    report["status_after_pause"] = media.wait_status(name, {"Paused"})
    report["next_ok"] = media.call(name, "Next")
    report["title_after_next"] = media.wait_title(name, found.title)
    print(json.dumps(report))
finally:
    if player.stdin is not None:
        player.stdin.close()
    try:
        player.wait(timeout=3)
    except subprocess.TimeoutExpired:
        player.kill()
    time.sleep(0)
