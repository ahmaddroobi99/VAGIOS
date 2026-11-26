"""Download a Firefox extension in three clicks, then finish the install."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlsplit

from voice_os.amo import Addon
from voice_os.authgate import Unauthorised, current
from voice_os.paths import DEBUG, STATE, append_private, open_private, private_dir
from voice_os.desktop import Desktop
from voice_os.screen import (
    Screen,
    Shot,
    Word,
    choose_page_add_button,
    find_phrase,
    find_phrases,
)
from voice_os.authgate import require

HOME = "https://addons.mozilla.org/en-US/firefox/extensions/"
SEARCH = "https://addons.mozilla.org/en-US/firefox/search/?q="
AMO_HOST = "addons.mozilla.org"
# A throwaway profile is a folder firefox-<something> directly in this one (safe_profile): an allowlist.
PROFILE_ROOT = STATE
PROFILE_PREFIX = "firefox-"
THROWAWAY_PROFILE = PROFILE_ROOT / "firefox-m3-profile"
_DAILY_CMDLINE = "stage-desk/index.html"


class ActionError(RuntimeError):
    pass


# Said when a stage of the install stops on what the page showed (SPEC-7.7): the step is the person's now, in the
# throwaway window, which is left open for it.
HAND_OVER = "You can press Add to Firefox yourself in the throwaway window."


class StageFailed(ActionError):
    """A stage of the install that stopped because the store's page did not show what it waits for (its title, its
    search results, its Add to Firefox button, the add-on in extensions.json). The person can finish it by hand in the
    throwaway window (HAND_OVER). A refusal (a page off the store, a profile or window that is not the throwaway one)
    is an ActionError, never this, and its window is closed."""


class ExtensionInstaller:
    def __init__(self, desktop: Desktop, screen: Screen, speaker: Callable[[str], Any], profile: str | None = None):
        self.desktop = desktop
        self.screen = screen
        self.speaker = speaker
        self.profile = profile
        self.cancel = None
        self.proc: subprocess.Popen[bytes] | None = None
        self.wid: int | None = None
        self.addon: Addon | None = None

    def install_addon(self, addon: Addon) -> str:
        """Install ``addon`` (GATE-2's E9: the only way in; the unchecked ``install(query)`` that looked an add-on up and
        installed it with no question is gone). Only inside the grant of its approved step, the tier-3
        ``install_extension`` of voice_os.installcap ("approve submit"): anything else is refused here before anything
        is opened, the effect guard being off (RFC-01 §4.6; GATE-3 generalises this)."""
        held = current()
        if held is None or held[0].scope.capability != "install_extension" or held[0].tier < 3:
            raise Unauthorised("an add-on is installed only by its approved install_extension step")
        self._check()
        if not (addon.publisher or "").strip():
            raise ActionError(f"I will not install {addon.name} without a publisher.")
        if not addon.guid:
            raise ActionError(f"I will not install {addon.name} without an id.")
        safe = safe_profile(self.profile)
        if safe is None:
            raise ActionError(profile_refusal(self.profile))
        if not allowed_page(addon.page_url):
            raise ActionError("I will not open that page.")
        self.profile = safe
        self.addon = addon
        try:
            self._open()
            self._search(addon)
            self._download(addon)
            self._settle(addon)
        except StageFailed as stage:
            # Handed over (SPEC-7.7): the throwaway window stays open, as after an install, and nothing more is pressed.
            raise ActionError(f"{stage} {HAND_OVER}") from stage
        except Exception:
            self._stop_ours()
            raise
        return f"{addon.name} is installed."

    def finish(self, pending: dict[str, Any] | None) -> str:
        # Do not click a Firefox window that is already open. That window may be the daily one.
        if not pending:
            return "There is no extension waiting to finish."
        return "Say approve submit to install the extension."

    def _check(self) -> None:
        if self.cancel is not None:
            self.cancel.check()

    def _require_focus(self) -> None:
        assert self.wid is not None
        self._check()
        self.desktop.activate(self.wid)
        active = self.desktop.active_window()
        if active is None or active.id != self.wid:
            raise ActionError("The throwaway Firefox window did not take focus.")

    def _open(self) -> None:
        require("spawn", "extension.ExtensionInstaller._open")
        safe = safe_profile(self.profile)
        if safe is None:
            raise ActionError(profile_refusal(self.profile))
        self.profile = safe
        self._check()
        self.speaker("Opening the browser to extensions.")
        before = set(self.desktop.firefox_windows())
        private_dir(Path(self.profile))
        command = launch_command(self.profile)
        log = os.fdopen(open_private(DEBUG / "firefox.log"), "ab")
        try:
            self.proc = subprocess.Popen(command, stdout=log, stderr=log, start_new_session=True)
        except Exception:
            log.close()
            raise
        if self.cancel is not None:
            self.cancel.track(self.proc)
        try:
            self.wid = self._wait_for_window(before)
            self._assert_profile(self.wid)
        except Exception:
            self._stop_ours()
            raise
        if self.profile:
            self.desktop.resize(self.wid, 1280, 820)
            self.desktop.move(self.wid, 40, 30)
        self.desktop.activate(self.wid)
        # Let the launch URL paint before any key is sent. A new profile is slow.
        if not self._wait_title("add-ons for firefox", timeout=40):
            self._go(HOME)
            if not self._wait_title("add-ons for firefox", timeout=20):
                self._note("open failed")
                raise StageFailed(f"The extensions page did not open. The window said: {self.desktop.title(self.wid)}")

    def _search(self, addon: Addon) -> None:
        self._check()
        self.speaker(f"Searching for {addon.name}.")
        assert self.wid is not None
        self._require_focus()
        words = self._read()
        box = find_phrase(words, "search for add ons") or find_phrase(words, "search add ons")
        box = (
            find_phrase(words, "search for addons")
            or find_phrase(words, "search addons")
            or box
        )
        if box is not None:
            self.desktop.click_word(self.wid, box)
            time.sleep(0.15)
            self.desktop.key("ctrl+a")
            self.desktop.type_text(addon.name)
            self.desktop.key("Return")
        else:
            self._go(SEARCH + _query(addon.name))
        if not self._wait_title(addon.name, timeout=20):
            self._note("search failed")
            raise StageFailed(f"The search for {addon.name} did not show up.")

    def _download(self, addon: Addon) -> None:
        self._check()
        self.speaker(f"Downloading {addon.name}.")
        assert self.wid is not None
        self.desktop.activate(self.wid)
        if self._installed(addon):
            return
        # Open the listing that was named at approve. A search-result click can hit the
        # publisher link, or a longer name such as uBlock Origin Lite.
        if not allowed_page(addon.page_url):
            raise ActionError("I will not open that page.")
        self._go(addon.page_url)
        if not self._wait_addon_page(addon):
            self._note("download failed")
            raise StageFailed(f"The page for {addon.name} did not open.")
        # The button is white on blue. Give the page a few paints before falling back. The address is read again
        # before each try: the page may move off the site while it paints.
        for _ in range(4):
            self._require_amo_address(addon)
            if self._click_add_button():
                return
            time.sleep(0.6)
        if addon.download_url and allowed_page(addon.download_url):
            self._go(addon.download_url)
            return
        self._note("download failed")
        raise StageFailed(f"Could not find the download for {addon.name}.")

    def _settle(self, addon: Addon) -> None:
        """Click Add on the install prompt that names this add-on, then wait for extensions.json to show it.

        Only the prompt is clicked: a window of the throwaway profile (_find_prompt) whose heading names the approved
        add-on, on its OCR-read Add beside Cancel (_click_prompt). Nothing on the page is clicked as a confirmation,
        and no blue shape is clicked by its place. With no prompt in sight, the page's Add to Firefox is pressed
        once more, only while the window is still that add-on's page.
        """
        self.speaker(f"Finishing setup for {addon.name}.")
        assert self.wid is not None
        deadline = time.time() + 40
        clicked_confirm = 0
        clicked_page = 0
        # The page click already happened. Let the install prompt paint before clicking again.
        page_wait_until = time.time() + 3
        while time.time() < deadline:
            self._check()
            if self._installed(addon):
                self._dismiss_done()
                return
            # The install prompt is its own small window. It is not drawn inside the page.
            prompt = self._find_prompt()
            if prompt is not None:
                if clicked_confirm < 3 and self._click_prompt(prompt, addon):
                    clicked_confirm += 1
                    time.sleep(1.2)
                    continue
            elif clicked_page < 1 and time.time() >= page_wait_until:
                clicked_page += 1
                if self._on_addon_page(addon) and self._require_amo_address(addon) and self._click_add_button():
                    page_wait_until = time.time() + 3
                    time.sleep(1.2)
                    continue
            time.sleep(0.6)
        if self._installed(addon):
            self._dismiss_done()
            return
        self._note("settle failed")
        raise StageFailed(f"{addon.name} was not installed.")

    def _require_amo_address(self, addon: Addon) -> bool:
        """The page's final address, read from the address bar, is still on addons.mozilla.org; else ActionError.

        The title alone does not prove it: a redirect after load, or another site's page titled with the add-on's
        name, would pass. Read with pagecontrol.read_address (the clipboard is put back); an address that cannot
        be read refuses too.
        """
        from voice_os import pagecontrol
        from voice_os.cancel import CancelToken

        assert self.wid is not None
        ctx = SimpleNamespace(desktop=self.desktop, screen=self.screen, cancel=self.cancel or CancelToken())
        address, problem = pagecontrol.read_address(ctx, self.wid)
        if not address:
            self._note(f"address not read: {problem}")
            raise ActionError(f"I could not read the address of the page for {addon.name} ({problem}), "
                              "so I did not press Add to Firefox.")
        if not allowed_page(address):
            self._note("address left addons.mozilla.org")
            raise ActionError(f"The page for {addon.name} is not on addons.mozilla.org any more, "
                              "so I did not press Add to Firefox.")
        return True

    def _on_addon_page(self, addon: Addon) -> bool:
        assert self.wid is not None
        title = _fold(self.desktop.title(self.wid))
        return "search results" not in title and _fold(addon.name) in title and "extension" in title

    def _dismiss_done(self) -> None:
        words = self._read()
        for label in ("okay", "ok"):
            for word in words:
                if word.text.lower() == label and word.top < 500 and self.wid is not None:
                    self.desktop.click_word(self.wid, word)
                    return

    def _find_prompt(self) -> int | None:
        owner = _profile_pid(Path(self.profile)) if self.profile else None
        if owner is None or is_daily_firefox_pid(owner):
            return None
        for wid in self.desktop.firefox_windows():
            if wid == self.wid:
                continue
            window_pid = self.desktop.pid(wid)
            if is_daily_firefox_pid(window_pid):
                continue
            if not _same_process_tree(window_pid, owner):
                continue
            _, _, width, height = self.desktop.geometry(wid)
            if 280 <= width <= 700 and 200 <= height <= 620:
                return wid
        return None

    def _click_prompt(self, wid: int, addon: Addon) -> bool:
        """Click the prompt's Add, only when its words name ``addon`` and OCR read an Add right of Cancel."""
        # The install prompt is an override-redirect window. A window-relative click misses it.
        self._check()
        shot = self.screen.shot(wid)
        if not names_addon(shot.words, addon.name):
            self._note(f"prompt {wid} did not name the approved add-on")
            return False
        confirm = _confirm_add(shot.words)
        if confirm is None:
            self._note(f"prompt {wid} had no Add button")
            return False
        # xwininfo's origin was 0,0 for this prompt, so a "screen" click landed on the page.
        # xdotool's window position is the origin that reached the prompt before.
        local = Word(
            text=confirm.text,
            left=confirm.left,
            top=confirm.top,
            width=confirm.width,
            height=confirm.height,
            conf=confirm.conf,
            line=confirm.line,
        )
        geometry = self.desktop.geometry(wid)
        point = prompt_screen_point(local, geometry)
        if point is None:
            self._note(f"prompt {wid} point fell outside {geometry}")
            return False
        self._note(f"prompt absolute {wid} {point[0]},{point[1]} from {geometry[0]},{geometry[1]}")
        self._check()
        self.desktop.click(point[0], point[1])
        time.sleep(0.4)
        return True

    def _click_add_button(self) -> bool:
        assert self.wid is not None
        self._check()
        shot = self._look()
        hits = [hit for hit in find_phrases(shot.words, "add to firefox") if hit.conf >= 20]
        button = None
        if hits:
            _, _, _, height = self.desktop.geometry(self.wid)
            upper = [hit for hit in hits if hit.top < height * 0.6] or hits
            button = sorted(upper, key=lambda item: item.top)[0]
        if button is None:
            button = choose_page_add_button(shot.buttons(), shot.height())
        if button is None:
            self._note("add button not found")
            return False
        self._note(f"add click {button.left},{button.top} {button.width}x{button.height}")
        self.desktop.activate(self.wid)
        self.desktop.click_word(self.wid, button)
        time.sleep(0.4)
        return True

    def _note(self, text: str) -> None:
        append_private(DEBUG / "install.log", text + "\n")

    def _go(self, url: str) -> None:
        assert self.wid is not None
        self._check()
        if not allowed_page(url):
            raise ActionError("I will not open that page.")
        self._require_focus()
        self.desktop.key("ctrl+l")
        time.sleep(0.1)
        self.desktop.type_text(url)
        time.sleep(0.1)
        self.desktop.key("Return")

    def _wait_addon_page(self, addon: Addon, timeout: float = 18) -> bool:
        assert self.wid is not None
        end = time.time() + timeout
        name = _fold(addon.name)
        while time.time() < end:
            title = _fold(self.desktop.title(self.wid))
            if "search results" not in title and name in title and "extension" in title:
                time.sleep(0.5)
                return True
            time.sleep(0.35)
        return False

    def _wait_title(self, needle: str, timeout: float) -> str:
        assert self.wid is not None
        end = time.time() + timeout
        wanted = _fold(needle)
        while time.time() < end:
            title = self.desktop.title(self.wid)
            if wanted in _fold(title):
                time.sleep(0.4)
                return title
            time.sleep(0.35)
        return ""

    def _wait_for_window(self, before: set[int]) -> int:
        end = time.time() + 40
        fallback = None
        while time.time() < end:
            fresh = [wid for wid in self.desktop.firefox_windows() if wid not in before]
            if not fresh:
                time.sleep(0.3)
                continue
            ready = [wid for wid in fresh if _is_page_title(self.desktop.title(wid))]
            fallback = max(fresh, key=self.desktop.area)
            if ready:
                return max(ready, key=self.desktop.area)
            time.sleep(0.4)
        if fallback is not None:
            return fallback
        raise ActionError("Firefox did not open a window for that profile.")

    def _assert_profile(self, wid: int) -> None:
        if not self.profile:
            raise ActionError("I will not install into the daily Firefox profile.")
        owner = _profile_pid(Path(self.profile))
        window_pid = self.desktop.pid(wid)
        deadline = time.time() + 15
        while owner is None and time.time() < deadline:
            self._check()
            time.sleep(0.3)
            owner = _profile_pid(Path(self.profile))
        if is_daily_firefox_pid(window_pid) or (owner is not None and is_daily_firefox_pid(owner)):
            raise ActionError("Refusing to control the daily Firefox window.")
        if owner is None or not _same_process_tree(window_pid, owner):
            raise ActionError("Refusing to control a Firefox window that is not the requested profile.")

    def _stop_ours(self) -> None:
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        if is_daily_firefox_pid(proc.pid):
            return
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except OSError:
            return

    def _read(self) -> list[Word]:
        assert self.wid is not None
        return self.screen.words(self.wid)

    def _look(self) -> Shot:
        """The window's words and its picture, held in memory: the screenshot is deleted as soon as it is read."""
        assert self.wid is not None
        return self.screen.shot(self.wid)

    def _installed(self, addon: Addon) -> bool:
        # Only the requested profile. Never the daily profile's extensions.json.
        if not addon.guid or not self.profile:
            return False
        return _extension_active(Path(self.profile), addon.guid)


def pending_payload(addon: Addon) -> dict[str, Any]:
    return {
        "name": addon.name,
        "slug": addon.slug,
        "guid": addon.guid,
        "page_url": addon.page_url,
        "download_url": addon.download_url,
        "publisher": addon.publisher,
    }


def launch_command(profile: str) -> list[str]:
    return ["firefox", "--no-remote", "--profile", profile, "--new-tab", HOME]


def prompt_point(word: Word, origin: tuple[int, int]) -> tuple[int, int]:
    """Absolute screen point. The install prompt ignores a window-relative click."""
    if word.origin_x or word.origin_y:
        return word.cx, word.cy
    origin_x, origin_y = origin
    return origin_x + word.left + word.width // 2, origin_y + word.top + word.height // 2


def prompt_screen_point(word: Word, geometry: tuple[int, int, int, int]) -> tuple[int, int] | None:
    """Screen point from xdotool's window position plus the image center.

    The image origin is ignored. On this prompt it was 0,0, and the click hit the page.
    """
    origin_x, origin_y, width, height = geometry
    if width <= 0 or height <= 0:
        return None
    x = origin_x + word.left + word.width // 2
    y = origin_y + word.top + word.height // 2
    if not (origin_x <= x < origin_x + width and origin_y <= y < origin_y + height):
        return None
    return x, y


def safe_profile(requested: str | None) -> str | None:
    """A throwaway profile: a folder named firefox-<something> directly inside PROFILE_ROOT (the state folder).

    An allowlist. Any other folder is refused: the daily Firefox roots, the rest of the state folder (backups,
    debug) and a link named firefox-... that leads out of it (the path is resolved first).
    """
    path = Path(requested).expanduser() if requested else THROWAWAY_PROFILE
    try:
        resolved = path.resolve()
        root = PROFILE_ROOT.resolve()
    except (OSError, RuntimeError):
        return None
    if resolved.parent != root or not resolved.name.startswith(PROFILE_PREFIX) or resolved.name == PROFILE_PREFIX:
        return None
    text = str(resolved)
    if any(mark in text for mark in ("\n", ";", "|", "&", "$", "`")):
        return None
    return text


def profile_refusal(requested: str | None) -> str:
    """Why safe_profile refused ``requested``, in words that are true for that folder."""
    home = Path.home()
    daily = (home / ".mozilla", home / "snap/firefox", home / ".config/mozilla", home / ".var/app/org.mozilla.firefox")
    try:
        resolved = Path(requested).expanduser().resolve() if requested else THROWAWAY_PROFILE
    except (OSError, RuntimeError):
        resolved = Path("/")
    if any(resolved.is_relative_to(root) for root in daily):
        return "I will not install into the daily Firefox profile."
    return "I will only install into a throwaway Firefox profile: a folder named firefox- something in the state folder."


def is_daily_firefox_pid(pid: int) -> bool:
    """Protect daily/default Firefox and any process whose identity is unreadable.

    PIDs are recycled. Read the current command line and apply the same profile
    path protection as ``safe_profile``; a Firefox without an explicit safe
    profile is protected too. This is a refusal predicate, not ownership proof:
    the installer also checks the requested profile lock and process ancestry.
    """
    if pid <= 0:
        return True
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return True
    try:
        args = raw.decode("utf-8").rstrip("\x00").split("\x00")
    except UnicodeDecodeError:
        return True
    if not args[0] or any(_DAILY_CMDLINE in part for part in args):
        return True
    profiles = []
    for index, argument in enumerate(args[1:], 1):
        if argument in {"--profile", "-profile"}:
            profiles.append(args[index + 1] if index + 1 < len(args) else "")
        elif argument.startswith(("--profile=", "-profile=")):
            profiles.append(argument.split("=", 1)[1])
        elif argument in {"-P", "--ProfileManager", "-ProfileManager"}:
            return True
    if profiles:
        return any(not Path(profile).is_absolute() or safe_profile(profile) is None for profile in profiles)
    return "firefox" in Path(args[0]).name.casefold()


def allowed_page(url: str) -> bool:
    """An https page on exactly addons.mozilla.org, read the same way by urlparse and by Firefox.

    urlparse and a WHATWG URL parser disagree on some strings: Firefox reads a backslash as a slash, so in
    ``https://evil.example\\@addons.mozilla.org/`` its host is evil.example, and the address bar takes a newline typed
    after a URL as Return. So the URL must be printable ASCII with no backslash or whitespace, and its whole netloc
    (no userinfo, no port, no trailing dot) must be the host.
    """
    if not url or not url.isascii() or any(ch == "\\" or ch.isspace() or not ch.isprintable() for ch in url):
        return False
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    return parsed.scheme == "https" and parsed.netloc == AMO_HOST


def _is_page_title(title: str) -> bool:
    folded = _fold(title)
    if folded in {"", "firefox", "mozilla firefox", "firefox_firefox"}:
        return False
    return True


def _fold(text: str) -> str:
    for dash in ("-", "–", "—", "‑"):
        text = text.replace(dash, " ")
    return " ".join(text.lower().split())


def _query(name: str) -> str:
    from urllib.parse import quote_plus

    return quote_plus(name)


def names_addon(words: list[Word], name: str) -> bool:
    """True when the prompt's heading is "Add <name>?": a line that starts with Add, then exactly the name's words,
    the last one ending with a question mark ("Add uBlock Origin?", not "Add uBlock Origin Lite?", not a permission
    line that ends with the name). A heading Firefox wrapped onto the next OCR line counts as one line, only when the
    two look like one heading (_continues)."""
    wanted = ["add"] + [_bare(part) for part in name.split() if _bare(part)]
    if len(wanted) < 2:
        return False
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.conf >= 30 and _bare(word.text):
            lines.setdefault(word.line, []).append(word)
    ordered = sorted((sorted(group, key=lambda item: item.left) for group in lines.values()),
                     key=lambda group: min(item.top for item in group))
    for index, first in enumerate(ordered):
        candidates = [first]
        if index + 1 < len(ordered) and _continues(first, ordered[index + 1]):
            candidates.append(first + ordered[index + 1])
        for heading in candidates:
            if [_bare(item.text) for item in heading] == wanted and heading[-1].text.rstrip().endswith("?"):
                return True
    return False


def _continues(first: list[Word], second: list[Word]) -> bool:
    """``second`` is the wrapped rest of heading line ``first``: no question mark in ``first``, ``second`` directly
    below it (its top at most 1.5 line heights lower), the same left edge (within 6 px) and the same text height
    (within 20%, at least 3 px)."""
    if any("?" in word.text for word in first):
        return False
    top, second_top = min(word.top for word in first), min(word.top for word in second)
    height, second_height = max(word.height for word in first), max(word.height for word in second)
    left, second_left = min(word.left for word in first), min(word.left for word in second)
    return (0 < second_top - top <= 1.5 * height and abs(second_left - left) <= 6
            and abs(second_height - height) <= max(3, 0.2 * height))


def _bare(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def _confirm_add(words: list[Word]) -> Word | None:
    adds = [word for word in words if word.text.lower() == "add" and word.top < 420 and word.conf >= 30]
    cancels = [word for word in words if word.text.lower() == "cancel" and word.top < 420]
    for add in adds:
        for cancel in cancels:
            if abs(add.top - cancel.top) < 50 and add.left > cancel.left:
                return add
    return None


def _profiles(explicit: str | None) -> list[Path]:
    if explicit:
        return [Path(explicit)]
    found = []
    for ini in (
        Path.home() / "snap/firefox/common/.mozilla/firefox/profiles.ini",
        Path.home() / ".mozilla/firefox/profiles.ini",
    ):
        if not ini.exists():
            continue
        root = ini.parent
        current_path = ""
        default = False
        for line in ini.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("[") and current_path:
                if default:
                    found.append(root / current_path)
                current_path = ""
                default = False
            if line.startswith("Path="):
                current_path = line.split("=", 1)[1].strip()
            if line.strip() == "Default=1":
                default = True
        if default and current_path:
            found.append(root / current_path)
    return found


def _extension_active(profile: Path, guid: str) -> bool:
    path = profile / "extensions.json"
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    for addon in data.get("addons") or []:
        if addon.get("id") != guid:
            continue
        if addon.get("type") not in (None, "extension"):
            continue
        if addon.get("userDisabled") or addon.get("appDisabled"):
            return False
        return True
    return False


def _profile_pid(profile: Path) -> int | None:
    lock = profile / "lock"
    try:
        target = os.readlink(lock)
    except OSError:
        return None
    tail = target.split(":")[-1]
    digits = "".join(ch for ch in tail if ch.isdigit())
    if not digits:
        return None
    return int(digits)


def _same_process_tree(pid: int, ancestor: int) -> bool:
    seen = set()
    while pid and pid not in seen and pid > 0:
        if pid == ancestor:
            return True
        seen.add(pid)
        status = Path(f"/proc/{pid}/status")
        try:
            text = status.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        ppid = 0
        for line in text.splitlines():
            if line.startswith("PPid:"):
                ppid = int(line.split()[1])
                break
        pid = ppid
    return False
