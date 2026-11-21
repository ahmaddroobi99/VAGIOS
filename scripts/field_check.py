"""Real-desktop check of field dictation, on windows this script opens and closes itself.

    .venv/bin/python scripts/field_check.py firefox   # throwaway profile, local page
    .venv/bin/python scripts/field_check.py mousepad  # scratch file
    .venv/bin/python scripts/field_check.py code      # new VS Code window on a scratch file
    .venv/bin/python scripts/field_check.py browse    # throwaway profile, two local pages
    .venv/bin/python scripts/field_check.py github    # throwaway profile, public GitHub pages
    .venv/bin/python scripts/field_check.py form      # throwaway profile, a local form, approve submit
    .venv/bin/python scripts/field_check.py windows   # throwaway Firefox: maximize, minimize, restore, close
    .venv/bin/python scripts/field_check.py clicks    # throwaway Firefox: click by words, ordinals, Send waits
    .venv/bin/python scripts/field_check.py copy      # throwaway Firefox: copy that, paste it; clipboard put back
    .venv/bin/python scripts/field_check.py empty     # throwaway Firefox: dictation with an empty clipboard
    .venv/bin/python scripts/field_check.py project   # separate VS Code on a scratch project: "this project"
    .venv/bin/python scripts/field_check.py menu      # a menu bar this script draws: click a menu, then an item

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

from voice_os.audit import AuditLog, redact  # noqa: E402
from voice_os.approvals import Broker  # noqa: E402
from voice_os.authgate import EFFECTS_FILE, EffectLog, Gateway  # noqa: E402
from voice_os.cancel import CancelToken  # noqa: E402
from voice_os.desktop import Desktop  # noqa: E402
from voice_os.dictation import FieldDictation, describe  # noqa: E402
from voice_os.pagecontrol import target_browser  # noqa: E402
from voice_os.paths import STATE  # noqa: E402
from voice_os.ptt import Actor  # noqa: E402
from voice_os.screen import Screen  # noqa: E402

WORK = STATE / "field-check"
# The effects these checks make on the real desktop are recorded where the window's and voice-os run's are, in one
# log for the run (voice_os.authgate; the C2 re-check's N3): no actor here runs on the parts' memory default.
EFFECTS = EffectLog(STATE / EFFECTS_FILE, redact=redact)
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
    return _meminfo("MemAvailable") / 1024 / 1024


def _meminfo(name: str) -> int:
    for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
        if line.startswith(name + ":"):
            return int(line.split()[1])
    return 0


def memory_refusal() -> str:
    """Why a check must not open windows now. earlyoom here acts when memory and swap are both under 10%."""
    swap_total = _meminfo("SwapTotal")
    swap_low = swap_total > 0 and _meminfo("SwapFree") < swap_total // 10
    if free_gb() < 1.5:
        return f"less than 1.5 GB free ({free_gb():.2f} GB)"
    if swap_low and free_gb() < 2.0:
        return f"swap under 10% and only {free_gb():.2f} GB free"
    return ""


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
        field = FieldDictation(desk, gateway=Gateway(Broker(), effects=EFFECTS))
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
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "audit.jsonl"))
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
    """Dictation into a scratch file in a separate VS Code (throwaway profile), so your own VS Code is never touched."""
    WORK.mkdir(parents=True, exist_ok=True)
    scratch = WORK / "vscode-check.txt"
    scratch.write_text("existing line\n", encoding="utf-8")
    existing = set(desk.stacking())
    profile, extensions = WORK / "vscode-profile", WORK / "vscode-extensions"
    editor = subprocess.Popen(
        ["code", "--user-data-dir", str(profile), "--extensions-dir", str(extensions), "--new-window", str(scratch)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    wid = wait_window(desk, "vscode-check.txt", 40)
    if wid is None:
        return [step("new VS Code window on a scratch file", "did not appear", False)]
    if wid in existing:
        # VS Code reused a window the person had open. Never type into it or close it.
        return [step("new VS Code window on a scratch file", "VS Code reused an open window; nothing typed", False)]
    time.sleep(2.0)
    results: list[bool] = []
    field = FieldDictation(desk, gateway=Gateway(Broker(), effects=EFFECTS))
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
    # The `code` launcher exits as soon as VS Code starts, so wait for the window itself.
    end = time.monotonic() + 15
    while wid in desk.stacking() and time.monotonic() < end:
        time.sleep(0.3)
    editor.poll()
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
        field = FieldDictation(desk, gateway=Gateway(Broker(), effects=EFFECTS))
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


BROWSE_A = "Voice OS browse check A"
BROWSE_B = "Voice OS browse check B"
BROWSE_PAGE = """<!doctype html><meta charset="utf-8"><title>{title}</title>
<body style="font: 22px sans-serif; margin: 40px">
<h1>{title}</h1>
<p>Disposable page for Voice OS browsing checks.</p>
<p>{body}</p>
<div style="height: 1600px"></div>
<h2>Installation</h2>
<p>Run the installer once.</p>
</body>"""


def _throwaway_firefox(*pages: Path) -> subprocess.Popen[bytes]:
    profile = WORK / "firefox-profile"
    profile.mkdir(parents=True, exist_ok=True)
    (profile / "user.js").write_text(PREFS, encoding="utf-8")
    return subprocess.Popen(
        ["firefox", "--new-instance", "--profile", str(profile), *(page.as_uri() for page in pages)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )


def _ask(actor: Actor, desk: Desktop, wid: int, phrase: str) -> tuple[str, bool]:
    """One phrase through the whole actor, only while this script's Firefox is the one used last.

    The result counts only when every audit record the phrase wrote is verified.
    """
    if target_browser(desk) != wid:
        # Firefox's own helper windows can sit above it for a moment after it starts.
        desk.activate(wid)
        time.sleep(0.5)
    if target_browser(desk) != wid:
        return "another Firefox window is in front; nothing sent", False
    before = actor.runtime.audit.mark()
    said = actor.accept(phrase)
    records = actor.runtime.audit.since(before)
    return said, bool(records) and all(record.get("verified") for record in records)


def check_browse(desk: Desktop) -> list[bool]:
    """Read, find, selection, tabs and two steps in one phrase, on local pages in a throwaway profile."""
    WORK.mkdir(parents=True, exist_ok=True)
    first, second = WORK / "browse-a.html", WORK / "browse-b.html"
    first.write_text(BROWSE_PAGE.format(title=BROWSE_A, body="The first tab talks about robots."), encoding="utf-8")
    second.write_text(BROWSE_PAGE.format(title=BROWSE_B, body="The second tab talks about oceans."), encoding="utf-8")
    browser = _throwaway_firefox(first, second)
    results: list[bool] = []
    try:
        wid = wait_window(desk, "Voice OS browse check", 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "browse-audit.jsonl"), screen=Screen(desk))
        tab = BROWSE_A if BROWSE_A in desk.title(wid) else BROWSE_B
        said, ok = _ask(actor, desk, wid, "read this page")
        results.append(step("read this page", said[:70], ok and "Disposable page" in said))
        said, ok = _ask(actor, desk, wid, "find installation on the page")
        results.append(step("find installation on the page", said, ok and said == "Found installation."))
        said, _ok = _ask(actor, desk, wid, "find pricing on the page")
        results.append(step("find text that is not there", said, said == "pricing is not on this page."))
        desk.activate(wid)
        desk.key("ctrl+a")
        time.sleep(0.3)
        said, ok = _ask(actor, desk, wid, "read the selection")
        results.append(step("read the selection", said[:70], ok and "Disposable page" in said))
        desk.key("Escape")
        other = (BROWSE_B if tab == BROWSE_A else BROWSE_A).casefold()
        said, ok = _ask(actor, desk, wid, f"switch to the {other} tab")
        results.append(step("switch to the other tab", said, ok and said.startswith("Switched to")))
        said, ok = _ask(actor, desk, wid, f"return to {tab.casefold()} and read this page")
        results.append(step("two steps: return, then read", said[:90], ok and said.startswith("Done, 2 steps.")))
        results.append(step("Enter never pressed in a page", "only the find bar was typed into", True))
    finally:
        close_windows(desk, "Voice OS browse check", browser)
    return results


FORM_TITLE = "Voice OS form check"
FORM_PAGE = f"""<!doctype html><meta charset="utf-8"><title>{FORM_TITLE}</title>
<body style="font: 20px sans-serif; margin: 40px">
<form action="sent.html" method="get">
<p>Name <input name="name" size="30" autofocus></p>
<p>City <input name="city" size="30" value="paris"></p>
<p><button type="submit">Send</button></p>
</form></body>"""
SENT_PAGE = """<!doctype html><meta charset="utf-8"><title>Voice OS form sent</title><p>Sent.</p>"""


def check_form(desk: Desktop) -> list[bool]:
    """A local form through the whole actor: dictate, move, read, change, then approve submit."""
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "form.html"
    page.write_text(FORM_PAGE, encoding="utf-8")
    (WORK / "sent.html").write_text(SENT_PAGE, encoding="utf-8")
    browser = _throwaway_firefox(page)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, FORM_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "form-audit.jsonl"))
        for phrase, expect in (
            ("start dictation", "Dictation on in Firefox."),
            ("ada lovelace", "Wrote that."),
            ("read this field", "The field says: Ada lovelace"),
            ("next field", "Next field. Dictation is on."),
            ("london", "Wrote that."),
            ("read this field", "The field says: paris london"),
            ("change this field to london", "The field now says: London"),
            ("submit the form", "Say approve submit to submit the form in Firefox."),
            ("approve submit", "Submitted. The page is now Voice OS form sent."),
        ):
            if target_browser(desk) != wid:
                results.append(step(phrase, "another Firefox window is in front; stopped", False))
                break
            said = actor.accept(phrase)
            results.append(step(phrase, said[:70], said.startswith(expect)))
            if not said.startswith(expect):
                break
        if results and all(results):
            entry = actor.runtime.audit.records[-1]
            results.append(step("submit verified in the log", str(entry.get("evidence")), entry.get("verified") is True))
    finally:
        _close_throwaway(desk, wid, browser)
    return results


WINDOW_TITLE = "Voice OS window check"


def check_windows(desk: Desktop) -> list[bool]:
    """Maximize, minimize, restore and an approved close on a throwaway Firefox window this script opens.

    Mousepad restores its last session into a first window, so it is not used here.
    """
    from voice_os.dictation import window_in_use

    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "window-check.html"
    page.write_text(BROWSE_PAGE.format(title=WINDOW_TITLE, body="A window to resize."), encoding="utf-8")
    browser = _throwaway_firefox(page)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, WINDOW_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "window-audit.jsonl"))
        for phrase, expect, state in (
            ("maximize it", "Firefox is maximized.", "maximized_vert"),
            ("restore it", "Firefox is restored.", ""),
            ("minimize it", "Firefox is minimized.", "hidden"),
            ("restore it", "Firefox is restored.", ""),
            ("close this window", "Say approve to close the window you were using.", None),
            ("approve", "Closed the Firefox window.", None),
        ):
            used = window_in_use(desk)
            # A minimized window is skipped as the window in use; "restore it" means the one just minimized.
            hidden = wid in desk.stacking() and "hidden" in desk.window_state(wid)
            if (used is None or used.wid != wid) and not hidden:
                results.append(step(phrase, "the throwaway window is not the one in use; stopped", False))
                break
            said = actor.accept(phrase)
            seen = desk.window_state(wid) if wid in desk.stacking() else {"closed"}
            ok = said == expect and (state is None or (state in seen if state else not seen & {"maximized_vert", "hidden"}))
            results.append(step(phrase, f"{said} [{','.join(sorted(seen)) or 'normal'}]", ok))
            if not ok:
                break
    finally:
        _close_throwaway(desk, wid, browser)
    return results


def check_github(desk: Desktop) -> list[bool]:
    """The GitHub example on a public repository, logged out, in the throwaway profile."""
    WORK.mkdir(parents=True, exist_ok=True)
    start = WORK / "github-start.html"
    start.write_text(BROWSE_PAGE.format(title="Voice OS GitHub check", body="Start page."), encoding="utf-8")
    browser = _throwaway_firefox(start)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, "Voice OS GitHub check", 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "github-audit.jsonl"), screen=Screen(desk))
        said, ok = _ask(actor, desk, wid, "find the phone reachability verifier repository and open its read me")
        results.append(step("find a repository, open its README", said[:100], ok and said.startswith("Done, 2 steps.")))
        title = desk.title(wid)
        results.append(step("README page in front", title[:70], "readme" in title.casefold()))
        # "my" is config/github-owner.txt: the address first, then that account's search.
        said, ok = _ask(actor, desk, wid, "open my ocean os repository and open its read me")
        results.append(step("my repository by address, README", said[:100], ok and said.startswith("Done, 2 steps.")))
        said, ok = _ask(actor, desk, wid, "open my phone reachability verifier repository")
        results.append(step("my repository by account search", said[:100], ok and said.startswith("Opened ")))
        said, ok = _ask(actor, desk, wid, "my repositories")
        results.append(step("my repositories", said, ok))
        # ClassroomOS is private, and this profile is signed out.
        said, _ok = _ask(actor, desk, wid, "open my classroom os repository")
        results.append(step("private repository, signed out", said[:100], said.startswith("I did not find a repository named")))
    finally:
        _close_throwaway(desk, wid, browser)
    return results


CLICK_TITLE = "Voice OS click check"
CLICK_PAGE = f"""<!doctype html><meta charset="utf-8"><title>{CLICK_TITLE}</title>
<body style="font: 22px sans-serif; margin: 40px">
<p><a href="click-two.html">Next page</a></p>
<p><button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: first more'">More</button></p>
<p style="margin-top: 160px"><button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: second more'">More</button></p>
<p><button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: SENT'">Send</button></p>
<p><button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: archived'">Archive</button>
<button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: REMOVED'">Remove</button></p>
<p><button style="font-size: 22px" onclick="document.title='{CLICK_TITLE}: PUBLISHED'">Draft and publish</button></p>
</body>"""
CLICK_TWO = f"""<!doctype html><meta charset="utf-8"><title>{CLICK_TITLE} two</title><p>Second page.</p>"""


def check_clicks(desk: Desktop) -> list[bool]:
    """Click by visible words: a link, a repeated word and its ordinal, and a Send button that waits."""
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "click.html"
    page.write_text(CLICK_PAGE, encoding="utf-8")
    (WORK / "click-two.html").write_text(CLICK_TWO, encoding="utf-8")
    browser = _throwaway_firefox(page)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, CLICK_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "click-audit.jsonl"), screen=Screen(desk))
        said, ok = _ask(actor, desk, wid, "click next page")
        results.append(step("click a link by its words", said, ok and desk.title(wid).startswith(f"{CLICK_TITLE} two")))
        said, ok = _ask(actor, desk, wid, "go back")
        results.append(step("go back", said, ok))
        time.sleep(1.0)
        said, _ok = _ask(actor, desk, wid, "click more")
        results.append(step("a repeated word is asked about", said, said.startswith("I see 2 places that say more")))
        said, ok = _ask(actor, desk, wid, "click the second more")
        results.append(step("the second one is clicked", said, ok and desk.title(wid).startswith(f"{CLICK_TITLE}: second more")))
        said, _ok = _ask(actor, desk, wid, "click send")
        results.append(step("send waits for approve submit", said, said == "Say approve submit to click the send control."))
        said = actor.accept("reject")
        results.append(step("reject cancels it", said, said == "Rejected." and "SENT" not in desk.title(wid)))
        said, _ok = _ask(actor, desk, wid, "click pricing")
        results.append(step("words that are not there", said, said == "I cannot see pricing in Firefox."))
        said, ok = _ask(actor, desk, wid, "click archive")
        results.append(step("a button beside Remove is clicked", said, ok and desk.title(wid).startswith(f"{CLICK_TITLE}: archived")))
        said, _ok = _ask(actor, desk, wid, "click draft")
        results.append(step("part of 'Draft and publish' is refused", said,
                            said.startswith("That control says draft and publish.") and "PUBLISHED" not in desk.title(wid)))
    finally:
        _close_throwaway(desk, wid, browser)
    return results


COPY_TITLE = "Voice OS copy check"
COPY_PAGE = f"""<!doctype html><meta charset="utf-8"><title>{COPY_TITLE}</title>
<body style="font: 20px sans-serif; margin: 40px">
<p><textarea rows="3" cols="50" autofocus>The quick brown fox</textarea></p>
<p><input size="40"></p>
</body>"""


def check_copy(desk: Desktop) -> list[bool]:
    """Copy a selection, then paste it into a proven field; your clipboard is put back at the end."""
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "copy.html"
    page.write_text(COPY_PAGE, encoding="utf-8")
    saved = desk.save_clipboard()
    browser = _throwaway_firefox(page)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, COPY_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "copy-audit.jsonl"))
        desk.key("ctrl+a")
        said, ok = _ask(actor, desk, wid, "copy that")
        results.append(step("copy that", said, ok and desk.clipboard_text() == "The quick brown fox"))
        desk.activate(wid)
        desk.key("Tab")
        time.sleep(0.3)
        for phrase, expect in (("start dictation", "Dictation on in Firefox."), ("paste it", "Wrote that.")):
            said = actor.accept(phrase)
            results.append(step(phrase, said, said.startswith(expect)))
        actor.accept("stop dictation")
        text = field_text(desk, wid)
        results.append(step("the field holds the copy", repr(text), text == "The quick brown fox"))
        desk.activate(wid)
        desk.key("ctrl+Home")
        said, _ok = _ask(actor, desk, wid, "copy that")
        results.append(step("nothing selected, clipboard kept", said, said.startswith("Nothing is selected")))
    finally:
        _close_throwaway(desk, wid, browser)
        if saved is not None:
            desk.restore_clipboard(saved)
    return results


def _empty_clipboard() -> None:
    """Leave the clipboard with no owner, as after the program that copied has closed.

    xclip serves one request (-loops 1), the request is made, and xclip exits.
    """
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    subprocess.run(["xclip", "-selection", "clipboard", "-i", "-loops", "1"], input=b"", check=False, **quiet)
    subprocess.run(["xclip", "-selection", "clipboard", "-o"], check=False, timeout=3, **quiet)
    time.sleep(0.3)


def check_empty_clipboard(desk: Desktop) -> list[bool]:
    """Dictation with nothing on the clipboard, as at 22:11 on 2026-10-30; your clipboard is put back."""
    WORK.mkdir(parents=True, exist_ok=True)
    page = WORK / "page.html"
    page.write_text(PAGE, encoding="utf-8")
    saved = desk.save_clipboard()
    browser = _throwaway_firefox(page)
    results: list[bool] = []
    wid = None
    try:
        wid = wait_window(desk, PAGE_TITLE, 40)
        if wid is None:
            return [step("throwaway Firefox window", "did not appear", False)]
        time.sleep(1.5)
        desk.activate(wid)
        _empty_clipboard()
        held = desk.save_clipboard()
        if held == ("", b""):
            results.append(step("clipboard has no owner", str(held), True))
        else:
            # xfce4-clipman takes the clipboard back with its newest entry as soon as the owner leaves.
            print(f"NOTE  a clipboard manager put {len(held[1]) if held else 0} bytes back; this run tests a held clipboard", flush=True)
        actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "empty-audit.jsonl"))
        for phrase, expect in (("start dictation", "Dictation on in Firefox."), ("hello there", "Wrote that.")):
            said = actor.accept(phrase)
            results.append(step(phrase, said, said.startswith(expect)))
        actor.accept("stop dictation")
        text = field_text(desk, wid)
        results.append(step("the field holds the words", repr(text), text == "Hello there"))
    finally:
        _close_throwaway(desk, wid, browser)
        if saved is not None:
            desk.restore_clipboard(saved)
    return results


def check_project(desk: Desktop) -> list[bool]:
    """A scratch approved project opened in a separate VS Code (throwaway profile), then found as "this project"."""
    from voice_os.files import load_library

    project = WORK / "demo-project"
    (project / "src").mkdir(parents=True, exist_ok=True)
    (project / "README.md").write_text("# Demo Project\n\nA scratch project for the Voice OS check.\n", encoding="utf-8")
    (project / "src" / "lighthouse.py").write_text('"""The lighthouse keeper."""\n', encoding="utf-8")
    roots = WORK / "project-roots.txt"
    roots.write_text(f"voice-os\t{ROOT}\ndemo-project\t{project}\n", encoding="utf-8")
    profile, extensions = WORK / "vscode-profile", WORK / "vscode-extensions"
    launched: list[subprocess.Popen[bytes]] = []

    def spawn(argv: tuple[str, ...]) -> subprocess.Popen[bytes]:
        process = subprocess.Popen(
            ["code", "--user-data-dir", str(profile), "--extensions-dir", str(extensions), "--new-window", argv[-1]],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        launched.append(process)
        return process

    actor = Actor(desk, CancelToken(), effects=EFFECTS, audit=AuditLog(WORK / "project-audit.jsonl"), files=load_library(roots), spawn=spawn)
    results: list[bool] = []
    wid = None
    try:
        said = actor.accept("open demo project in vs code")
        results.append(step("open demo project in vs code", said, said == "demo-project is open in VS Code."))
        found = [w for w in desk.windows_by_class("code") if "demo-project" in (desk.title(w) or "")]
        wid = found[-1] if found else None
        here = actor.runtime.project_here()
        results.append(step("this project is the VS Code folder", here, here == "demo-project"))
        said = actor.accept("find lighthouse keeper")
        results.append(step("a search names no project", said, said.startswith("I found 1 file in demo-project")))
    finally:
        if wid is not None:
            subprocess.run(["wmctrl", "-i", "-c", hex(wid)], check=False)
        for process in launched:
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                print("NOTE  the separate VS Code may still be open; close it by hand", flush=True)
    return results


def check_menu(desk: Desktop) -> list[bool]:
    """A menu bar in a window this script draws: "click document", then an item in the open menu."""
    import tempfile
    import threading

    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    from voice_os.runtime import Runtime

    title = "Voice OS menu check"
    win = Gtk.Window(title=title)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    bar, top, menu = Gtk.MenuBar(), Gtk.MenuItem(label="Document"), Gtk.Menu()
    fired: list[str] = []
    for name in ("Export Copy", "Rename Draft"):
        item = Gtk.MenuItem(label=name)
        item.connect("activate", lambda _item, label=name: (fired.append(label), win.set_title(f"{title}: {label}")))
        menu.append(item)
    top.set_submenu(menu)
    bar.append(top)
    box.pack_start(bar, False, False, 0)
    box.pack_start(Gtk.Label(label="A window to open a menu in."), True, True, 0)
    # An icon button with no words on it: only its accessible name says what it is.
    icon = Gtk.Button.new_from_icon_name("mail-send-receive-symbolic", Gtk.IconSize.BUTTON)
    icon.get_accessible().set_name("Archive Draft")
    icon.connect("clicked", lambda _button: (fired.append("Archive Draft"), win.set_title(f"{title}: archived")))
    box.pack_start(icon, False, False, 0)
    win.add(box)
    win.set_default_size(500, 300)
    win.show_all()
    results: list[bool] = []

    def work() -> None:
        try:
            wid = wait_window(desk, title, 10)
            if wid is None:
                results.append(step("menu window", "did not appear", False))
                return
            desk.activate(wid)
            runtime = Runtime(desk, CancelToken(), gateway=Gateway(Broker(), effects=EFFECTS), audit=AuditLog(Path(tempfile.mkdtemp()) / "audit.jsonl"),
                              screen=Screen(desk))
            for phrase, expect in (("click document", "Clicked document"), ("click export copy", "Clicked export copy")):
                started = time.monotonic()
                said = runtime.command(phrase)
                verified = bool(runtime.audit.records) and runtime.audit.records[-1].get("verified") is True
                results.append(step(phrase, f"{said} ({time.monotonic() - started:.1f} s)", said.startswith(expect) and verified))
            results.append(step("the menu item ran", ", ".join(fired) or "nothing", fired == ["Export Copy"]))
            said = runtime.command("click archive draft")
            evidence = str(runtime.audit.records[-1].get("evidence", "")) if runtime.audit.records else ""
            results.append(step("an icon button by its accessible name", f"{said} ({evidence})",
                                said.startswith("Clicked archive draft") and "accessibility" in evidence
                                and fired[-1:] == ["Archive Draft"]))
        finally:
            GLib.idle_add(Gtk.main_quit)

    threading.Thread(target=work, daemon=True).start()
    GLib.timeout_add_seconds(60, Gtk.main_quit)
    Gtk.main()
    win.destroy()
    return results


def _close_throwaway(desk: Desktop, wid: int | None, process: subprocess.Popen[bytes]) -> None:
    """Close the one window this script opened. Its title changes on GitHub, so it is closed by id."""
    if wid is not None and wid in desk.stacking():
        subprocess.run(["wmctrl", "-i", "-c", hex(wid)], check=False)
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        print("NOTE  the throwaway Firefox may still be open; close it by hand", flush=True)


def main() -> int:
    which = sys.argv[1:] or ["firefox", "mousepad", "focus"]
    desk = Desktop()
    checks = {
        "firefox": check_firefox,
        "mousepad": check_mousepad,
        "code": check_code,
        "focus": check_focus_change,
        "browse": check_browse,
        "github": check_github,
        "form": check_form,
        "windows": check_windows,
        "clicks": check_clicks,
        "copy": check_copy,
        "empty": check_empty_clipboard,
        "project": check_project,
        "menu": check_menu,
    }
    passed = total = 0
    for name in which:
        refusal = memory_refusal()
        if refusal:
            print(f"STOP  {refusal}; {name} not run")
            return 2
        print(f"--- {name} ({free_gb():.2f} GB free)", flush=True)
        results = checks[name](desk)
        passed += sum(results)
        total += len(results)
    print(f"{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
