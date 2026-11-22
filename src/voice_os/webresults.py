"""Search results by rank from the page's own data, not from OCR: "play the second video", "open the third result".

OCR of a results page mis-reads titles and finds no list on YouTube's 2026 layout (live, 2026-11-01: 0 of
the visible videos found), so the ordered results come from the same search the browser shows:

- YouTube: the results page's ``ytInitialData`` JSON, the ``videoRenderer`` entries in order (ads, Shorts,
  channels and playlists are other renderers and are skipped).
Web results are not fetched: a separate request to DuckDuckGo met its robot check on 2026-11-01, and robot
checks are never worked around. They are read from the results page Firefox shows
(voice_os.pagecontrol.find_web_results) and the title is clicked there, like a person would.

Only the query the person spoke is sent, and only to YouTube; nothing else from this computer goes with it. A
video is then opened in Firefox and checked by the page title. Fetching can be turned off with
``page_fetch no`` in config/agent.txt; then picking falls back to reading the screen.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable
from voice_os.authgate import require

FETCH_SECONDS = 10.0
MAX_RESULTS = 10
_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
Fetch = Callable[[str], str]


@dataclass(frozen=True)
class Found:
    title: str
    url: str


def fetch_text(url: str) -> str:
    require("network", "webresults.fetch_text")
    request = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "en"})
    with urllib.request.urlopen(request, timeout=FETCH_SECONDS) as response:  # noqa: S310 - fixed https hosts only
        data: bytes = response.read(3_000_000)
    return data.decode("utf-8", errors="replace")


def _initial_data(page: str) -> Any:
    found = re.search(r"(?:var\s+ytInitialData|window\[\"ytInitialData\"\])\s*=\s*(\{.*?\});\s*</script>", page, re.DOTALL)
    if found is None:
        return None
    try:
        return json.loads(found.group(1))
    except ValueError:
        return None


def _videos(node: Any, out: list[Found]) -> None:
    if len(out) >= MAX_RESULTS:
        return
    if isinstance(node, dict):
        renderer = node.get("videoRenderer")
        if isinstance(renderer, dict) and isinstance(renderer.get("videoId"), str):
            runs = ((renderer.get("title") or {}).get("runs") or [{}])
            title = "".join(str(run.get("text", "")) for run in runs if isinstance(run, dict)).strip()
            video = renderer["videoId"]
            if title and re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video):
                out.append(Found(title, f"https://www.youtube.com/watch?v={video}"))
            return
        for value in node.values():
            _videos(value, out)
    elif isinstance(node, list):
        for value in node:
            _videos(value, out)


def youtube_results(query: str, fetch: Fetch = fetch_text) -> list[Found]:
    """The videos YouTube lists for ``query``, in order; [] when the page cannot be read."""
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query})
    try:
        data = _initial_data(fetch(url))
    except (OSError, ValueError):
        return []
    found: list[Found] = []
    _videos(data, found)
    return found


def fetch_allowed() -> bool:
    from voice_os.report import AGENT_FILE, setting_line

    try:
        for line in AGENT_FILE.read_text(encoding="utf-8").splitlines():
            parts = setting_line(line)  # "page-fetch: no" as "page_fetch no" (fix round 3, R2-2)
            if len(parts) >= 2 and parts[0] == "page_fetch":
                return parts[1] not in {"no", "off", "false"}
    except OSError:
        return True
    return True
