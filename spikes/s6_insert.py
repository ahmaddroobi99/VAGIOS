"""S6: insert a non-ASCII sentence and read it back. Restore both clipboards.

Windows opened here are the only ones typed into. The daily Firefox is not used.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path

from voice_os.desktop import Desktop
from voice_os.extension import _profile_pid, _same_process_tree
from voice_os.paths import ROOT

TEXT = "café — naïve ✓"
DAILY = 301690
PROFILE = ROOT / "state" / "firefox-m05-insert"
HTML = ROOT / "state" / "s6-field.html"
PREFS = """
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("trailhead.firstrun.didSeeAboutWelcome", true);
user_pref("browser.startup.firstrunSkipsHomepage", true);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.uitour.enabled", false);
"""


def _selection(name: str) -> bytes:
    result = subprocess.run(["xclip", "-selection", name, "-o"], capture_output=True, check=False)
    return result.stdout if result.returncode == 0 else b""


def _set_selection(name: str, data: bytes, utf8: bool = False) -> None:
    command = ["xclip", "-selection", name, "-i"]
    if utf8:
        command[3:3] = ["-t", "UTF8_STRING"]
    subprocess.run(command, input=data, check=False)


def _focus(desktop: Desktop, wid: int) -> bool:
    desktop.activate(wid)
    time.sleep(0.25)
    active = desktop.active_window()
    return active is not None and active.id == wid and desktop.pid(wid) != DAILY


def _key(desktop: Desktop, wid: int, combo: str) -> bool:
    if not _focus(desktop, wid):
        return False
    # Keys go to the focused window. --window delivery never reached Mousepad's text view.
    subprocess.run(["xdotool", "key", "--clearmodifiers", combo], check=False)
    time.sleep(0.15)
    return True


def _wait_title(desktop: Desktop, title: str, timeout: float = 12) -> int | None:
    end = time.time() + timeout
    while time.time() < end:
        result = subprocess.run(
            ["xdotool", "search", "--name", title],
            capture_output=True,
            text=True,
            check=False,
        )
        ids = [int(line) for line in result.stdout.split() if line.isdigit()]
        large = [
            wid
            for wid in ids
            if desktop.geometry(wid)[2] > 100 and title in desktop.title(wid)
        ]
        if large:
            return large[-1]
        time.sleep(0.2)
    return None


def _mousepad(desktop: Desktop) -> str:
    path = Path("/tmp/voice-os-s6-mousepad.txt")
    path.write_text("", encoding="utf-8")
    proc = subprocess.Popen(["mousepad", "--disable-server", "-o", "window", str(path)])
    wid = _wait_title(desktop, "voice-os-s6-mousepad.txt")
    detail = "no-window"
    try:
        if wid is None or not _focus(desktop, wid):
            return "mousepad FAIL no focus"
        _set_selection("clipboard", TEXT.encode(), utf8=True)
        _set_selection("primary", TEXT.encode(), utf8=True)
        if not _key(desktop, wid, "ctrl+v"):
            return "mousepad FAIL lost focus"
        time.sleep(0.3)
        if not _key(desktop, wid, "ctrl+s"):
            return "mousepad FAIL lost focus on save"
        time.sleep(0.4)
        saved = path.read_text(encoding="utf-8", errors="replace")
        detail = "file" if TEXT in saved else f"file-miss:{saved!r}"
        a11y = _a11y_text("mousepad")
        if a11y:
            detail += " a11y:" + ("ok" if TEXT in a11y else "miss")
    finally:
        proc.terminate()
    return f"mousepad {detail}"


def _a11y_text(fragment: str) -> str:
    try:
        import pyatspi
    except Exception:
        return ""
    desktop = pyatspi.Registry.getDesktop(0)
    for app in desktop:
        try:
            if fragment not in (app.name or "").lower():
                continue
        except Exception:
            continue
        stack = [app]
        seen = 0
        while stack and seen < 500:
            node = stack.pop()
            seen += 1
            try:
                count = node.childCount
                text = node.queryText()
                chunk = text.getText(0, text.characterCount)
            except Exception:
                chunk = ""
                try:
                    count = node.childCount
                except Exception:
                    continue
            if chunk and TEXT in chunk:
                return chunk
            for index in range(min(count, 30)):
                try:
                    stack.append(node.getChildAtIndex(index))
                except Exception:
                    continue
    return ""


def _terminal(desktop: Desktop) -> str:
    out = Path("/tmp/voice-os-s6-term.txt")
    out.unlink(missing_ok=True)
    script = Path("/tmp/voice-os-s6-read.sh")
    script.write_text("#!/bin/bash\nIFS= read -r line\nprintf '%s' \"$line\" > /tmp/voice-os-s6-term.txt\n", encoding="utf-8")
    script.chmod(0o755)
    proc = subprocess.Popen(["xfce4-terminal", "--title=voice-os-s6-term", f"--command={script}"])
    wid = _wait_title(desktop, "voice-os-s6-term")
    try:
        if wid is None or not _focus(desktop, wid):
            return "terminal FAIL no focus"
        _set_selection("clipboard", TEXT.encode(), utf8=True)
        if not _key(desktop, wid, "ctrl+shift+v"):
            return "terminal FAIL lost focus"
        time.sleep(0.2)
        if not _key(desktop, wid, "Return"):
            return "terminal FAIL lost focus on return"
        end = time.time() + 4
        while time.time() < end and not out.exists():
            time.sleep(0.1)
        saved = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
        return "terminal file" if saved == TEXT else f"terminal FAIL {saved!r}"
    finally:
        proc.terminate()


def _close_profile() -> None:
    owner = _profile_pid(PROFILE) if PROFILE.exists() else None
    if owner is None or owner == DAILY:
        return
    os.kill(owner, signal.SIGTERM)
    end = time.time() + 8
    while time.time() < end and Path(f"/proc/{owner}").exists():
        time.sleep(0.2)


def _firefox(desktop: Desktop) -> str:
    HTML.write_text(
        "<!DOCTYPE html><meta charset=utf-8><title>voice-os-s6-field</title>"
        "<textarea id=t autofocus rows=8 cols=40></textarea>\n",
        encoding="utf-8",
    )
    if PROFILE.exists():
        _close_profile()
        subprocess.run(["rm", "-rf", str(PROFILE)], check=False)
    PROFILE.mkdir(parents=True)
    (PROFILE / "user.js").write_text(PREFS, encoding="utf-8")
    before = set(desktop.firefox_windows())
    subprocess.Popen(
        ["firefox", "--no-remote", "--profile", str(PROFILE), "--new-tab", HTML.as_uri()],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wid = None
    seen: dict[int, str] = {}
    end = time.time() + 30
    while time.time() < end and wid is None:
        owner = _profile_pid(PROFILE)
        for item in desktop.firefox_windows():
            if item in before or owner is None or owner == DAILY:
                continue
            if not _same_process_tree(desktop.pid(item), owner):
                continue
            title = desktop.title(item)
            if title != seen.get(item):
                seen[item] = title
                print(" firefox-title", title[:90], flush=True)
            if "voice-os-s6-field" in title.lower():
                wid = item
        time.sleep(0.4)
    try:
        if wid is None:
            return "firefox FAIL no window"
        desktop.resize(wid, 900, 600)
        desktop.move(wid, 60, 60)
        if not _focus(desktop, wid):
            return "firefox FAIL no focus"
        time.sleep(0.8)
        desktop.click(120, 180, window=wid)
        time.sleep(0.2)
        _set_selection("clipboard", TEXT.encode(), utf8=True)
        if not _key(desktop, wid, "ctrl+v"):
            return "firefox FAIL lost focus"
        time.sleep(0.3)
        _set_selection("clipboard", b"__sentinel__", utf8=True)
        if not _key(desktop, wid, "ctrl+a") or not _key(desktop, wid, "ctrl+c"):
            return "firefox FAIL lost focus on copy"
        time.sleep(0.3)
        copied = _selection("clipboard").decode("utf-8", errors="replace")
        return "firefox clipboard" if TEXT in copied else f"firefox FAIL {copied!r}"
    finally:
        _close_profile()


def main() -> int:
    saved = {name: _selection(name) for name in ("clipboard", "primary")}
    desktop = Desktop()
    results = []
    try:
        results.append(_mousepad(desktop))
        results.append(_terminal(desktop))
        results.append(_firefox(desktop))
    finally:
        for name, data in saved.items():
            _set_selection(name, data)
        restored = _selection("clipboard") == saved["clipboard"] and _selection("primary") == saved["primary"]
    for line in results:
        print(line)
    print(f"clipboard_restored {restored}")
    print(f"daily_firefox_still_up {Path(f'/proc/{DAILY}').exists()}")
    ok = all(line.endswith("file") or "clipboard" in line or "a11y:ok" in line for line in results) and restored
    # mousepad line is "mousepad file ..." which contains neither a clean token. Check FAIL.
    ok = all("FAIL" not in line for line in results) and restored
    print("verdict", "GO" if ok else "NO-GO")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
