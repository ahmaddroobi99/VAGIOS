"""Open fixed sites in Firefox one at a time and check each title token, then close the tab again.

    .venv/bin/python scripts/check_sites.py [site key ...]      # no keys: every site in voice_os.sites.SITES

Live, on the real desktop: each site opens in a new tab through the same voice_os.sites.open_https that "open
<site>" uses, the window title is read, and the tab is closed with Ctrl+W only when Firefox is in front and its
title is no longer the one it had before (so a tab of yours is never closed). The result per site goes to
state/acceptance/sites-<time>.json and is printed. Nothing is typed and nothing is clicked.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.cancel import CancelToken  # noqa: E402
from voice_os.desktop import Desktop  # noqa: E402
from voice_os.paths import write_private  # noqa: E402
from voice_os.sites import SITES, _firefox_window, open_https  # noqa: E402


def _front_title(desktop: Desktop) -> tuple[str, bool]:
    active = desktop.active_window()
    if active is None:
        return "", False
    return active.title or "", _firefox_window(desktop, active)


def main() -> int:
    keys = sys.argv[1:] or list(SITES)
    desktop = Desktop()
    results = []
    for key in keys:
        site = SITES.get(key)
        if site is None:
            print(f"{key}: no such site")
            continue
        before, _firefox = _front_title(desktop)
        start = time.monotonic()
        said = open_https(site.url, site.label, site.title_token, desktop, CancelToken(), reuse=False)
        title, firefox = _front_title(desktop)
        ok = said == f"{site.label} is open."
        results.append({"key": key, "url": site.url, "token": site.title_token, "ok": ok, "said": said,
                        "title": title, "seconds": round(time.monotonic() - start, 1)})
        print(f"{'ok  ' if ok else 'FAIL'} {key}: {title[:90]!r}")
        if firefox and title and title != before:
            desktop.key("ctrl+w")
            time.sleep(0.6)
    out = ROOT / "state" / "acceptance" / f"sites-{time.strftime('%Y%m%d-%H%M%S')}.json"
    # Mode 600, in folders made 700 when they are missing (voice_os.paths), as every file of state/.
    write_private(out, json.dumps(results, indent=1))
    failed = [item["key"] for item in results if not item["ok"]]
    print(f"{len(results) - len(failed)} of {len(results)} verified; failed: {', '.join(failed) or 'none'}; record {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
