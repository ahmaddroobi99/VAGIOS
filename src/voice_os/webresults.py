"""Search results by rank from the page's own data, not from OCR: "play the second video", "open the third result".

OCR of a results page mis-reads titles and finds no list on YouTube's 2026 layout (live, 2026-11-01: 0 of
the visible videos found), so the ordered results come from the same search the browser shows:

- YouTube: the results page's ``ytInitialData`` JSON, the ``videoRenderer`` entries in order (ads, Shorts,
  channels and playlists are other renderers and are skipped).
- The web: DuckDuckGo's HTML results page (html.duckduckgo.com, made for browsers without JavaScript), the
  ``result__a`` links in order, ads (``result--ad``) skipped, each link's target taken from its ``uddg``
  parameter.

Only the query the person spoke is sent, and only to the site that was searched; nothing else from this
computer goes with it. A result is then opened in Firefox and checked by the page title. Only https results
are opened, never a file that would download (an installer, an archive, a document to save). Fetching can be
turned off with ``page_fetch no`` in config/agent.txt; then picking falls back to reading the screen.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

FETCH_SECONDS = 10.0
MAX_RESULTS = 10
_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
# Links that would download something rather than show a page.
_DOWNLOAD = re.compile(r"\.(?:exe|msi|dmg|pkg|deb|rpm|apk|appimage|sh|run|bin|zip|tar|gz|tgz|xz|7z|rar|iso|jar)(?:$|[?#])",
                       re.IGNORECASE)

Fetch = Callable[[str], str]


@dataclass(frozen=True)
class Found:
    title: str
    url: str


def fetch_text(url: str) -> str:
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


_RESULT = re.compile(r'<a[^>]*class="result__a"[^>]*href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>', re.DOTALL)


def web_results(query: str, fetch: Fetch = fetch_text) -> list[Found]:
    """DuckDuckGo's results for ``query`` in order, ads left out; [] when the page cannot be read."""
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    try:
        page = fetch(url)
    except (OSError, ValueError):
        return []
    if "anomaly-modal" in page or "anomaly.js" in page:
        # DuckDuckGo asked to check for a robot (it did after repeated requests on 2026-11-01). Never answered:
        # no challenge solving. The step says so and the screen can still be clicked by words.
        return []
    found: list[Found] = []
    for block in page.split("<div")[1:]:
        opening = block[: block.find(">") + 1]
        classes = re.search(r'class="([^"]*)"', opening)
        names = classes.group(1).split() if classes else []
        if "result" not in names or "result--ad" in names:
            continue
        match = _RESULT.search(block)
        if match is None:
            continue
        target = _target(html.unescape(match.group("href")))
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", match.group("title"))).split())
        if target and title:
            found.append(Found(title, target))
        if len(found) >= MAX_RESULTS:
            break
    return found


def _target(href: str) -> str:
    """The page a DuckDuckGo result link leads to, when it is a plain https page; "" otherwise."""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        href = urllib.parse.parse_qs(parsed.query).get("uddg", [""])[0]
    final = urllib.parse.urlparse(href)
    if final.scheme != "https" or not final.netloc or _DOWNLOAD.search(final.path):
        return ""
    return href


def fetch_allowed() -> bool:
    from voice_os.report import AGENT_FILE

    try:
        for line in AGENT_FILE.read_text(encoding="utf-8").splitlines():
            parts = line.split("#", 1)[0].split()
            if len(parts) >= 2 and parts[0] == "page_fetch":
                return parts[1].casefold() not in {"no", "off", "false"}
    except OSError:
        return True
    return True
