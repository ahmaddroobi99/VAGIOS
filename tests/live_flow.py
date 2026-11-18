"""Drive the real desktop: dictation across fields and sheets, then an extension install.

The extension install uses a throwaway Firefox profile, so the daily browser is never controlled.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from voice_os.a11y import A11y
from voice_os.approvals import Broker
from voice_os.audit import redact
from voice_os.authgate import EFFECTS_FILE, EffectLog, Gateway
from voice_os.desktop import Desktop
from voice_os.dictate import Dictator
from voice_os.engine import Engine
from voice_os.extension import _profile_pid
from voice_os.paths import ROOT
from voice_os.screen import Screen
from voice_os.session import Session

PROFILE = ROOT / "state" / "firefox-test-profile"
FORM = ROOT / "tests" / "fixtures" / "fields_gtk.py"
FORM_STATE = Path("/tmp/voice-os-fields-state.txt")
PREFS = """
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("trailhead.firstrun.didSeeAboutWelcome", true);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("browser.startup.firstrunSkipsHomepage", true);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.uitour.enabled", false);
user_pref("browser.tabs.warnOnClose", false);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("app.normandy.enabled", false);
"""


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    failed = 0
    if which in {"all", "dictation"}:
        failed |= _dictation()
    if which in {"all", "extension"}:
        failed |= _extension()
    return failed


def _dictation() -> int:
    desktop = Desktop()
    screen = Screen(desktop)
    FORM_STATE.unlink(missing_ok=True)
    process = subprocess.Popen([sys.executable, str(FORM)])
    try:
        wid = _wait_named(desktop, "voice-os-fields", timeout=15)
        desktop.resize(wid, 760, 420)
        desktop.move(wid, 80, 80)
        desktop.activate(wid)
        time.sleep(0.4)
        active = desktop.active_window()
        if active is None or active.id != wid:
            raise SystemExit(f"Form did not keep focus. Active: {active}")
        session_path = ROOT / "state" / "dictation-session.json"
        session_path.unlink(missing_ok=True)
        session = Session.load(session_path)
        # The real desktop's phrases are decided and recorded on the durable log (RFC-01 Q2, C2-2).
        gateway = Gateway(Broker(), effects=EffectLog(ROOT / "state" / EFFECTS_FILE, redact=redact))
        dictator = Dictator(desktop, A11y(), screen, session, gateway=gateway)
        dictator.start(fresh=True)
        dictator.write("hello period")
        if not _wait_state("Hello.", timeout=6):
            raise SystemExit(f"Typing missed the first field. State: {_state()}")
        dictator.next_field()
        dictator.write("world")
        if not _wait_state("World", timeout=6):
            raise SystemExit(f"Next field missed the text. State: {_state()}")
        said = dictator.next_sheet(name="Budget")
        print("sheet:", said, flush=True)
        if not _wait_state("budget|", timeout=6):
            screen.capture(wid, ROOT / "state" / "debug" / "sheet-failed.png")
            raise SystemExit(f"Sheet click did not register. State: {_state()}")
        resumed = dictator.resume(field=1)
        text = session.target.typed if session.target else ""
        if "Resumed" not in resumed or "Hello." not in text:
            raise SystemExit(f"Resume lost the first field: {resumed} {text}")
        print(f"dictation ok {_state().strip()}", flush=True)
        return 0
    except SystemExit as exc:
        print(exc, flush=True)
        return 1
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()


def _extension() -> int:
    _prepare_profile()
    spoken: list[str] = []
    engine = Engine(spoken.append, profile=str(PROFILE),
                    effects=EffectLog(ROOT / "state" / EFFECTS_FILE, redact=redact))  # the durable log (A10)
    try:
        outcome = engine.handle("download extension ublock origin", follow=True)
        print("INSTALL:", outcome.say, flush=True)
        for line in spoken:
            print(" ", line, flush=True)
        if "is installed" not in outcome.say:
            return 1
        if "uBlock0@raymondhill.net" not in (PROFILE / "extensions.json").read_text(encoding="utf-8", errors="replace"):
            print("extensions.json does not list uBlock Origin", flush=True)
            return 1
        print("extension ok", flush=True)
        return 0
    finally:
        _close_profile()


def _wait_named(desktop: Desktop, name: str, timeout: float) -> int:
    end = time.time() + timeout
    while time.time() < end:
        result = subprocess.run(
            ["xdotool", "search", "--name", f"^{name}$"],
            capture_output=True,
            text=True,
            check=False,
        )
        ids = [int(line) for line in result.stdout.split() if line.isdigit()]
        if ids:
            return ids[-1]
        time.sleep(0.2)
    raise SystemExit(f"Window {name} did not open")


def _state() -> str:
    try:
        return FORM_STATE.read_text(encoding="utf-8")
    except OSError:
        return ""


def _wait_state(needle: str, timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if needle in _state():
            return True
        time.sleep(0.2)
    return False


def _prepare_profile() -> None:
    _close_profile()
    if PROFILE.exists():
        subprocess.run(["rm", "-rf", str(PROFILE)], check=False)
    PROFILE.mkdir(parents=True)
    (PROFILE / "user.js").write_text(PREFS, encoding="utf-8")


def _close_profile() -> None:
    owner = _profile_pid(PROFILE) if PROFILE.exists() else None
    if owner is None:
        # The last test run may still be the process we started.
        return
    subprocess.run(["pkill", "-TERM", "-P", str(owner)], check=False)
    try:
        os.kill(owner, signal.SIGTERM)
    except ProcessLookupError:
        return
    end = time.time() + 8
    while time.time() < end and Path(f"/proc/{owner}").exists():
        time.sleep(0.2)
    if Path(f"/proc/{owner}").exists():
        try:
            os.kill(owner, signal.SIGKILL)
        except ProcessLookupError:
            pass


if __name__ == "__main__":
    sys.exit(main())
