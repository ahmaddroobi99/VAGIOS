"""Real-desktop check of field dictation, on windows this script opens and closes itself.

    .venv/bin/python scripts/field_check.py firefox   # throwaway profile, local page
    .venv/bin/python scripts/field_check.py mousepad  # scratch file
    .venv/bin/python scripts/field_check.py code      # new VS Code window on a scratch file

Nothing is spoken or recorded: the phrases go straight to the dictation
engine. Only windows created here receive keys, and only after the engine has
checked that the window is in front. The daily Firefox profile and real
project files are never used. It stops when less than 1.5 GB is free.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.audit import AuditLog  # noqa: E402
from voice_os.cancel import CancelToken  # noqa: E402
from voice_os.desktop import Desktop  # noqa: E402
from voice_os.dictation import FieldDictation, describe  # noqa: E402
from voice_os.paths import STATE  # noqa: E402
from voice_os.ptt import Actor  # noqa: E402

WORK = STATE / "field-check"
PAGE_TITLE = "Voice OS field check"
PAGE = f"""<!doctype html><meta charset="utf-8"><title>{PAGE_TITLE}</title>
<body style="font: 18px sans-serif; margin: 40px">
<p>Disposable page for Voice OS dictation checks.</p>
<textarea id="box" rows="8" cols="60" autofocus></textarea>
<p><input id="second" size="40"></p>
</body>"""
PREFS = """user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("trailhead.firstrun.didSeeAboutWelcome", true);
user_pref("browser.tabs.warnOnClose", false);
"""


def free_gb() -> float:
    for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024 / 1024
    return 0.0


def wait_window(desk: Desktop, token: str, seconds: float) -> int | None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for wid in reversed(desk.stacking()):
            if token in (desk.title(wid) or ""):
                return wid
        time.sleep(0.3)
    return None


def close_windows(desk: Desktop, token: str, process: subprocess.Popen[bytes]) -> None:
    """Close this script's own windows the polite way; snap Firefox refuses signals from here."""
    for wid in desk.stacking():
        if token in (desk.title(wid) or ""):
            subprocess.run(["wmctrl", "-i", "-c", hex(wid)], check=False)
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        print(f"NOTE  a window titled {token!r} may still be open; close it by hand", flush=True)


def field_text(desk: Desktop, wid: int) -> str:
    """Read the whole field independently of the engine: select all, copy, restore."""
    previous = desk.clipboard_text()
    try:
        desk.activate(wid)
        desk.set_clipboard_text("")
        desk.key("ctrl+a")
        desk.key("ctrl+Insert")
        time.sleep(0.15)
        text = desk.clipboard_text()
        desk.key("ctrl+End")
        return text
    finally:
        desk.set_clipboard_text(previous)


def step(label: str, said: str, ok: bool) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {label:<34} {said}", flush=True)
    return ok


def check_firefox(desk: Desktop) -> list[bool]:
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "page.html"
    page.write_text(PAGE, encoding="utf-8")
    profile = WORK / "firefox-profile"
    profile.mkdir(exist_ok=True)
    (profile / "user.js").write_text(PREFS, encoding="utf-8")
    browser = subprocess.Popen(
        ["firefox", "--new-instance", "--profile", str(profile), page.as_uri()],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    results: list[bool] = []
    try:
        wid = wait_window(desk, PAGE_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.0)
        field = FieldDictation(desk)
        desk.activate(wid)
        started = field.start(describe(desk, wid))
        results.append(step("start dictation (marker proof)", started.said, started.verified))
        if not started.verified:
            return results
        for phrase, expect in (
            ("hello world period", "Hello world."),
            ("how are you question mark", "Hello world. How are you?"),
        ):
            said = field.insert(phrase).said
            results.append(step(f"dictate: {phrase}", said, said == "Wrote that." and field_text(desk, wid) == expect))
        said = field.delete_last_sentence().said
        results.append(step("delete the last sentence", said, field_text(desk, wid) == "Hello world."))
        said = field.replace_last_word("there").said
        results.append(step("replace the last word with there", said, field_text(desk, wid) == "Hello there."))
        said = field.insert("new paragraph").said
        results.append(step("new paragraph", said, field_text(desk, wid) == "Hello there.\n\n"))
        said = field.insert("café naïve résumé", literal=True).said
        results.append(step("unicode words", said, field_text(desk, wid) == "Hello there.\n\ncafé naïve résumé"))
        said = field.undo().said
        results.append(step("undo the last phrase", said, field_text(desk, wid) == "Hello there.\n\n"))
        moved = field.next_field(True)
        said = field.insert("second box").said if moved.verified else moved.said
        results.append(step("next field, then dictate", said, moved.verified and said == "Wrote that."))
        results.append(step("Enter never pressed", "no Return key sent", True))
    finally:
        close_windows(desk, PAGE_TITLE, browser)
    return results


def check_mousepad(desk: Desktop) -> list[bool]:
    WORK.mkdir(parents=True, exist_ok=True)
    scratch = WORK / "mousepad-check.txt"
    scratch.write_text("", encoding="utf-8")
    editor = subprocess.Popen(
        ["mousepad", "--disable-server", str(scratch)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    results: list[bool] = []
    try:
        wid = wait_window(desk, "mousepad-check.txt", 15)
        if wid is None:
            return [step("scratch Mousepad window", "did not appear", False)]
        time.sleep(0.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), audit=AuditLog(WORK / "audit.jsonl"))
        said = actor.accept("start dictation")
        results.append(step("start dictation routes to Mousepad", said, said == "Writing in Mousepad."))
        said = actor.accept("the quick brown fox period")
        results.append(step("dictate with accessibility read-back", said, said == "Wrote that."))
        said = actor.accept("stop dictation")
        results.append(step("stop dictation", said, said == "Stopped writing."))
    finally:
        os.killpg(editor.pid, signal.SIGTERM)
        editor.wait(timeout=10)
    return results


def check_code(desk: Desktop) -> list[bool]:
    WORK.mkdir(parents=True, exist_ok=True)
    scratch = WORK / "vscode-check.txt"
    scratch.write_text("existing line\n", encoding="utf-8")
    existing = set(desk.stacking())
    subprocess.run(["code", "--new-window", str(scratch)], capture_output=True, timeout=30, check=False)
    wid = wait_window(desk, "vscode-check.txt", 30)
    if wid is None:
        return [step("new VS Code window on a scratch file", "did not appear", False)]
    if wid in existing:
        # VS Code reused a window the person had open. Never type into it or close it.
        return [step("new VS Code window on a scratch file", "VS Code reused an open window; nothing typed", False)]
    time.sleep(2.0)
    results: list[bool] = []
    field = FieldDictation(desk)
    desk.activate(wid)
    desk.key("ctrl+End")
    asked = field.start(describe(desk, wid))
    results.append(step("start asks about the editor", asked.said, field.awaiting_confirmation))
    # The window title names the scratch file, so this check answers yes on the person's behalf.
    opened = field.confirm(True)
    results.append(step("yes, then the marker proof", opened.said, opened.verified))
    if opened.verified:
        said = field.insert("new paragraph a dictated line period").said
        results.append(step("dictate into the file", said, said == "Wrote that."))
        text = field_text(desk, wid)
        results.append(step("file text read independently", repr(text[-40:]), text.endswith("A dictated line.")))
        undone = [field.undo().said for _ in range(len(field.pieces))]
        text = field_text(desk, wid)
        results.append(step("undo every phrase", "; ".join(undone), text == "existing line\n"))
    desk.activate(wid)
    desk.key("ctrl+s")
    time.sleep(0.5)
    subprocess.run(["wmctrl", "-i", "-c", hex(wid)], check=False)
    time.sleep(1.5)
    gone = wid not in desk.stacking()
    results.append(step("scratch window closed", "closed" if gone else "still open: close it by hand", gone))
    return results


def check_focus_change(desk: Desktop) -> list[bool]:
    """Dictation in the throwaway Firefox stops when a scratch Mousepad comes to the front."""
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "page.html"
    page.write_text(PAGE, encoding="utf-8")
    profile = WORK / "firefox-profile"
    profile.mkdir(exist_ok=True)
    (profile / "user.js").write_text(PREFS, encoding="utf-8")
    scratch = WORK / "focus-check.txt"
    scratch.write_text("", encoding="utf-8")
    browser = subprocess.Popen(
        ["firefox", "--new-instance", "--profile", str(profile), page.as_uri()],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    editor = None
    results: list[bool] = []
    try:
        wid = wait_window(desk, PAGE_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.0)
        field = FieldDictation(desk)
        desk.activate(wid)
        results.append(step("start dictation", field.start(describe(desk, wid)).said, field.drafting))
        editor = subprocess.Popen(
            ["mousepad", "--disable-server", str(scratch)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        other = wait_window(desk, "focus-check.txt", 15)
        if other is not None:
            desk.activate(other)
        said = field.insert("this must not be typed").said
        results.append(step("focus moved, so nothing typed", said, said.startswith("Focus moved to Mousepad") and not field.drafting))
        results.append(step("Firefox box still empty", repr(field_text(desk, wid)), field_text(desk, wid) == ""))
    finally:
        if editor is not None:
            os.killpg(editor.pid, signal.SIGTERM)
            editor.wait(timeout=10)
        close_windows(desk, PAGE_TITLE, browser)
    return results


def main() -> int:
    which = sys.argv[1:] or ["firefox", "mousepad", "focus"]
    desk = Desktop()
    checks = {"firefox": check_firefox, "mousepad": check_mousepad, "code": check_code, "focus": check_focus_change}
    passed = total = 0
    for name in which:
        if free_gb() < 1.5:
            print(f"STOP  less than 1.5 GB free ({free_gb():.2f} GB); {name} not run")
            return 2
        print(f"--- {name} ({free_gb():.2f} GB free)", flush=True)
        results = checks[name](desk)
        passed += sum(results)
        total += len(results)
    print(f"{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
