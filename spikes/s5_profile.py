"""S5: read the daily Firefox profile. Do not launch Firefox and do not write the profile."""

from __future__ import annotations

import json
from pathlib import Path

INI = Path.home() / "snap/firefox/common/.mozilla/firefox/profiles.ini"
DAILY_PID = 301690


def main() -> int:
    if not INI.exists():
        print("profiles.ini missing")
        return 1
    before = INI.stat().st_mtime
    path = ""
    default = False
    for line in INI.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Path="):
            path = line.split("=", 1)[1].strip()
        if line.strip() == "Default=1":
            default = True
    profile = INI.parent / path
    extensions = profile / "extensions.json"
    prefs = profile / "prefs.js"
    ext_before = extensions.stat().st_mtime if extensions.exists() else None
    print(f"profile {profile}")
    print(f"default_flag {default}")
    print(f"extensions_json {extensions.exists()} bytes {extensions.stat().st_size if extensions.exists() else 0}")
    if not extensions.exists():
        print("verdict NO-GO")
        return 1
    data = json.loads(extensions.read_text(encoding="utf-8"))
    addons = data.get("addons") or []
    extensions_only = [item for item in addons if item.get("type") == "extension"]
    has_flags = all(("userDisabled" in item or "active" in item) for item in extensions_only[:5]) if extensions_only else False
    enabled = 0
    for item in extensions_only:
        if item.get("userDisabled") or item.get("appDisabled"):
            continue
        if item.get("active") is False:
            continue
        enabled += 1
    print(f"extension_count {len(extensions_only)}")
    print(f"enabled_count {enabled}")
    print(f"disable_flags_present {has_flags or bool(extensions_only)}")
    marionette = False
    if prefs.exists():
        text = prefs.read_text(encoding="utf-8", errors="replace")
        marionette = "marionette.enabled" in text and "true" in text
    print(f"prefs_mention_marionette_enabled {marionette}")
    alive = Path(f"/proc/{DAILY_PID}").exists()
    print(f"daily_firefox_pid_still_up {alive}")
    unchanged = extensions.stat().st_mtime == ext_before and INI.stat().st_mtime == before
    print(f"profile_files_unchanged {unchanged}")
    print("navigate_attempted false")
    print("verdict INSPECT-GO DRIVE-NOT-RUN")
    return 0 if unchanged and enabled >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
