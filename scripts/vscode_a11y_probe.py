"""Can accessibility tell VS Code's editor from its terminal, search box and command palette?

    .venv/bin/python scripts/vscode_a11y_probe.py            # both runs
    .venv/bin/python scripts/vscode_a11y_probe.py plain      # default VS Code
    .venv/bin/python scripts/vscode_a11y_probe.py forced     # --force-renderer-accessibility
    .venv/bin/python scripts/vscode_a11y_probe.py dictate    # forced, then dictation with no question
    .venv/bin/python scripts/vscode_a11y_probe.py argv       # no flag; argv.json in a throwaway HOME asks for it

Each run starts a separate VS Code with its own throwaway profile and
extension folder under state/vscode-a11y, extensions disabled, on a scratch
file. Your VS Code windows, settings and extensions are not used or changed.
Keys go only to the probe's own window, after checking it is in front. It
prints the focused accessible object after each key and closes its window.
It stops when memory runs low.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from field_check import EFFECTS, free_gb, memory_refusal, wait_window  # noqa: E402
from voice_os.approvals import Broker  # noqa: E402
from voice_os.a11y import focused_in  # noqa: E402
from voice_os.authgate import Gateway  # noqa: E402
from voice_os.desktop import Desktop  # noqa: E402
from voice_os.dictation import FieldDictation, describe  # noqa: E402
from voice_os.paths import STATE  # noqa: E402

WORK = STATE / "vscode-a11y"
SCRATCH = "a11y_probe_scratch.py"
FLOOR_GB = 1.6
STEPS = (
    # A fresh profile opens a "Continue with GitHub" sign-in prompt that holds focus.
    ("after Escape on the start prompt", "Escape"),
    ("editor (ctrl+1)", "ctrl+1"),
    ("terminal (ctrl+`)", "ctrl+grave"),
    ("editor (ctrl+1)", "ctrl+1"),
    ("search (ctrl+shift+f)", "ctrl+shift+f"),
    ("editor (ctrl+1)", "ctrl+1"),
    ("command palette (ctrl+shift+p)", "ctrl+shift+p"),
    ("editor (Escape)", "Escape"),
)


def focused(pid: int) -> str:
    """Role and name of the focused accessible object in the application with this pid."""
    import pyatspi

    desktop = pyatspi.Registry.getDesktop(0)
    for index in range(desktop.childCount):
        app = desktop.getChildAtIndex(index)
        try:
            if app is None or app.get_process_id() != pid:
                continue
        except Exception:
            continue
        found = _find_focused(app, 0)
        return found or "nothing focused in the tree"
    return "application not in the accessibility tree"


def _find_focused(node, depth: int) -> str:
    import pyatspi

    if node is None or depth > 60:
        return ""
    try:
        if node.getState().contains(pyatspi.STATE_FOCUSED):
            return f"{node.getRoleName()}: {node.name!r}"
        count = node.childCount
    except Exception:
        return ""
    for index in range(min(count, 400)):
        try:
            found = _find_focused(node.getChildAtIndex(index), depth + 1)
        except Exception:
            continue
        if found:
            return found
    return ""


def run(desk: Desktop, mode: str) -> list[str]:
    folder = WORK / mode
    (folder / "user" / "User").mkdir(parents=True, exist_ok=True)
    (folder / "extensions").mkdir(exist_ok=True)
    settings = {
        "workbench.startupEditor": "none",
        "telemetry.telemetryLevel": "off",
        "security.workspace.trust.enabled": False,
        "chat.disableAIFeatures": True,
    }
    (folder / "user" / "User" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    scratch = folder / SCRATCH
    scratch.write_text("print('scratch file for the accessibility probe')\n", encoding="utf-8")
    before = set(desk.stacking())
    argv = ["code", "--user-data-dir", str(folder / "user"), "--extensions-dir", str(folder / "extensions"),
            "--disable-extensions", "--new-window"]
    env = None
    if mode in {"forced", "dictate"}:
        argv.append("--force-renderer-accessibility")
    if mode == "argv":
        # VS Code reads ~/.vscode/argv.json at start; a throwaway HOME keeps yours untouched.
        home = folder / "home"
        (home / ".vscode").mkdir(parents=True, exist_ok=True)
        (home / ".vscode" / "argv.json").write_text('{"force-renderer-accessibility": true}\n', encoding="utf-8")
        env = {**os.environ, "HOME": str(home)}
    subprocess.run([*argv, str(scratch)], capture_output=True, timeout=30, check=False, env=env)
    wid = wait_window(desk, SCRATCH, 40)
    lines: list[str] = []
    if wid is None or wid in before:
        return [f"{mode}: no new window of its own; nothing pressed"]
    try:
        time.sleep(4.0)
        pid = desk.pid(wid)
        if mode == "dictate":
            return lines + dictate(desk, wid)
        for label, combo in STEPS:
            if free_gb() < FLOOR_GB:
                lines.append(f"{mode}: stopped, {free_gb():.2f} GB free")
                break
            desk.activate(wid)
            active = desk.active_window()
            if active is None or active.id != wid:
                lines.append(f"{mode}: the probe window lost focus; stopped")
                break
            if combo is not None:
                desk.key(combo)
                time.sleep(1.5)
            lines.append(f"{mode}: {label:<32} -> {focused(pid)}")
        lines.append(f"{mode}: memory of this VS Code            -> {_tree_rss(folder) // 1024} MiB")
    finally:
        subprocess.run(["wmctrl", "-i", "-c", hex(wid)], check=False)
        time.sleep(3.0)
        # A terminal opened in the probe asks nothing: its window has no unsaved work.
        if wid in desk.stacking():
            lines.append(f"{mode}: the probe window is still open; close it by hand")
    return lines


def dictate(desk: Desktop, wid: int) -> list[str]:
    """Dictation decides editor or terminal from accessibility alone; the file is saved before closing."""
    lines = []
    desk.activate(wid)
    desk.key("Escape")
    desk.key("ctrl+1")
    time.sleep(1.0)
    started = time.monotonic()
    found = focused_in(desk.pid(wid))
    lines.append(f"dictate: focused lookup {time.monotonic() - started:.2f} s -> {found}")
    field = FieldDictation(desk, code_focus=focused_in, gateway=Gateway(Broker(), effects=EFFECTS))
    desk.key("ctrl+End")
    opened = field.start(describe(desk, wid))
    lines.append(f"dictate: start, no question       -> {opened.said} (verified {opened.verified})")
    if opened.verified:
        wrote = field.insert("a dictated line period")
        lines.append(f"dictate: insert in the editor     -> {wrote.said}")
        desk.key("ctrl+grave")
        time.sleep(1.5)
        stopped = field.insert("echo this must not be typed")
        lines.append(f"dictate: insert after terminal    -> {stopped.said} (drafting {field.drafting})")
        desk.key("ctrl+1")
        time.sleep(0.5)
        refused = field.start(describe(desk, wid))
        lines.append(f"dictate: start again in editor    -> {refused.said}")
        field.abandon()
        desk.key("ctrl+s")
        time.sleep(0.5)
    text = (WORK / "dictate" / SCRATCH).read_text(encoding="utf-8")
    lines.append(f"dictate: scratch file now         -> {text!r}")
    return lines


def _tree_rss(folder: Path) -> int:
    """KiB of every process started with this probe's own user-data-dir."""
    total = 0
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if str(folder / "user") not in (entry / "cmdline").read_bytes().decode("utf-8", "replace"):
                continue
            for line in (entry / "status").read_text(encoding="ascii").splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
        except (OSError, ValueError):
            continue
    return total


def main() -> int:
    modes = sys.argv[1:] or ["plain", "forced"]
    desk = Desktop()
    for mode in modes:
        refusal = memory_refusal()
        if refusal or free_gb() < FLOOR_GB + 0.6:
            print(f"STOP  {refusal or f'only {free_gb():.2f} GB free'}; {mode} not run")
            return 2
        for line in run(desk, mode):
            print(line, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
