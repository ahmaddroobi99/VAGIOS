"""S4: read Mousepad, a terminal, and Firefox's install prompt. Click Cancel, never Add.

The Firefox window is a throwaway profile. The daily Firefox pid is never signaled.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path

from voice_os.desktop import Desktop
from voice_os.extension import _profile_pid, _same_process_tree
from voice_os.paths import DEBUG, ROOT
from voice_os.screen import Screen, choose_page_add_button, find_photon_buttons

DAILY = 301690
PROFILE = ROOT / "state" / "firefox-m05-profile"
URL = "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/"
PREFS = """
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("trailhead.firstrun.didSeeAboutWelcome", true);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("browser.startup.firstrunSkipsHomepage", true);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.uitour.enabled", false);
"""


def _apps() -> list[str]:
    try:
        import pyatspi
    except Exception as exc:
        print(f"pyatspi {exc}")
        return []
    names = []
    desktop = pyatspi.Registry.getDesktop(0)
    for app in desktop:
        try:
            names.append(app.name or "")
        except Exception:
            continue
    return names


def _named_controls(limit: int = 40) -> list[str]:
    try:
        import pyatspi
    except Exception:
        return []
    found = []
    desktop = pyatspi.Registry.getDesktop(0)
    for app in desktop:
        try:
            app_name = app.name or ""
        except Exception:
            continue
        stack = [app]
        seen = 0
        while stack and seen < 800 and len(found) < limit:
            node = stack.pop()
            seen += 1
            try:
                role = node.getRoleName()
                label = node.name or ""
                count = node.childCount
            except Exception:
                continue
            interesting = role in {"push button", "entry", "terminal"} or any(
                word in label.lower() for word in ("cancel", "add", "mousepad")
            )
            if interesting and label:
                found.append(f"{app_name} | {role} | {label}")
            for index in range(min(count, 40)):
                try:
                    stack.append(node.getChildAtIndex(index))
                except Exception:
                    continue
    return found


def _prepare() -> None:
    if PROFILE.exists():
        _close()
        subprocess.run(["rm", "-rf", str(PROFILE)], check=False)
    PROFILE.mkdir(parents=True)
    (PROFILE / "user.js").write_text(PREFS, encoding="utf-8")


def _close() -> None:
    owner = _profile_pid(PROFILE) if PROFILE.exists() else None
    if owner is None or owner == DAILY:
        return
    os.kill(owner, signal.SIGTERM)
    end = time.time() + 8
    while time.time() < end and Path(f"/proc/{owner}").exists():
        time.sleep(0.2)


def _our_firefox(desktop: Desktop, before: set[int], needle: str) -> int | None:
    owner = _profile_pid(PROFILE)
    if owner is None or owner == DAILY:
        return None
    for wid in desktop.firefox_windows():
        if wid in before:
            continue
        if desktop.pid(wid) == DAILY or not _same_process_tree(desktop.pid(wid), owner):
            continue
        title = desktop.title(wid).lower()
        if needle in title and title not in {"firefox", "mozilla firefox"}:
            return wid
    return None


def _prompt(desktop: Desktop, page: int) -> int | None:
    owner = _profile_pid(PROFILE)
    if owner is None:
        return None
    for wid in desktop.firefox_windows():
        if wid == page or desktop.pid(wid) == DAILY:
            continue
        if not _same_process_tree(desktop.pid(wid), owner):
            continue
        _x, _y, width, height = desktop.geometry(wid)
        if 280 <= width <= 700 and 200 <= height <= 620:
            return wid
    return None


def _gray_cancel(path: Path, blue) -> tuple[int, int] | None:
    """Cancel is an outline button. Its label is the light text just left of the blue Add button."""
    from PIL import Image

    image = Image.open(path).convert("RGB")
    pixels = image.load()
    _width, height = image.size
    y0 = max(0, blue.top - 6)
    y1 = min(height, blue.top + blue.height + 6)
    x1 = max(0, blue.left - 8)
    x0 = max(0, x1 - 180)
    points = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            red, green, blue_ch = pixels[x, y]
            if red > 200 and green > 200 and blue_ch > 200:
                points.append((x, y))
    if len(points) < 8:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2


def main() -> int:
    desktop = Desktop()
    screen = Screen(desktop)
    print("apps_before", ", ".join(_apps()))
    mouse = subprocess.Popen(["mousepad", "--disable-server", "-o", "window", "/tmp/voice-os-s4.txt"])
    term = subprocess.Popen(
        ["xfce4-terminal", "--title=voice-os-s4", "--command=bash -c 'sleep 30'"],
    )
    time.sleep(1.2)
    print("apps_with_editors", ", ".join(_apps()))
    controls = _named_controls()
    print(f"named_controls {len(controls)}")
    for line in controls:
        if any(word in line.lower() for word in ("mousepad", "terminal", "xfce4-terminal", "cancel", "entry")):
            print(" control", line)
    mouse.terminate()
    term.terminate()

    _prepare()
    before = set(desktop.firefox_windows())
    DEBUG.mkdir(parents=True, exist_ok=True)
    log = open(DEBUG / "s4-firefox.log", "ab")
    subprocess.Popen(
        ["firefox", "--no-remote", "--profile", str(PROFILE), "--new-tab", URL],
        stdout=log,
        stderr=log,
    )
    page = None
    end = time.time() + 45
    while time.time() < end and page is None:
        page = _our_firefox(desktop, before, "ublock")
        time.sleep(0.4)
    if page is None:
        print("firefox_page missing")
        _close()
        print("verdict NO-GO")
        return 1
    desktop.resize(page, 1280, 820)
    desktop.move(page, 40, 30)
    desktop.activate(page)
    button = None
    for _ in range(10):
        screen.words(page)
        button = choose_page_add_button(find_photon_buttons(DEBUG / "latest.png"), 820)
        if button:
            break
        time.sleep(0.5)
    print("add_button", None if button is None else (button.left, button.top, button.width, button.height))
    if button is None:
        _close()
        print("verdict NO-GO")
        return 1
    active = desktop.active_window()
    if active is None or active.id != page or desktop.pid(page) == DAILY:
        print("refusing_click", active)
        _close()
        return 1
    desktop.click_word(page, button)
    prompt = None
    end = time.time() + 12
    while time.time() < end and prompt is None:
        prompt = _prompt(desktop, page)
        time.sleep(0.3)
    print("prompt", prompt)
    role_hit = [line for line in _named_controls() if "cancel" in line.lower() or "firefox" in line.lower()]
    print(f"a11y_prompt_lines {len(role_hit)}")
    for line in role_hit[:15]:
        print(" a11y", line)
    firefox_in_tree = any(name.lower() == "firefox" for name in _apps())
    print(f"firefox_in_atspi {firefox_in_tree}")
    cancelled = False
    if prompt is not None and desktop.pid(prompt) != DAILY:
        screen.words(prompt)
        buttons = find_photon_buttons(DEBUG / "latest.png")
        blue = max(buttons, key=lambda item: item.width) if buttons else None
        point = _gray_cancel(DEBUG / "latest.png", blue) if blue is not None else None
        print("gray_cancel", point)
        if point is not None:
            desktop.click(point[0], point[1], window=prompt)
            time.sleep(0.8)
            if _prompt(desktop, page) is None:
                cancelled = True
                print("cancel_method window-relative")
            else:
                origin_x, origin_y, width, height = desktop.geometry(prompt)
                abs_x = origin_x + point[0]
                abs_y = origin_y + point[1]
                inside = origin_x <= abs_x < origin_x + width and origin_y <= abs_y < origin_y + height
                print(f"prompt_still_up absolute {abs_x},{abs_y} inside {inside}")
                if inside:
                    desktop.click(abs_x, abs_y)
                    time.sleep(0.8)
                    if _prompt(desktop, page) is None:
                        cancelled = True
                        print("cancel_method absolute")
        print(f"prompt_closed {cancelled}")
    installed = "uBlock0@raymondhill.net" in (PROFILE / "extensions.json").read_text(encoding="utf-8", errors="replace") if (PROFILE / "extensions.json").exists() else False
    print(f"installed_after_cancel {installed}")
    print(f"daily_firefox_still_up {Path(f'/proc/{DAILY}').exists()}")
    _close()
    role_ok = any("cancel" in line.lower() and "push button" in line.lower() for line in role_hit)
    go = role_ok and cancelled and not installed
    print("verdict", "GO" if go else "NO-GO")
    return 0 if go else 1


if __name__ == "__main__":
    raise SystemExit(main())
