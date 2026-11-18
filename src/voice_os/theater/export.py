"""One self-contained HTML player: the static page with its stylesheet and script inlined and the episode embedded.

The episode goes in ``<script type="application/json" id="episode-data">``. JSON is not HTML-safe as it is: the text
is escaped so no ``<``, ``>``, ``&``, U+2028 or U+2029 appears raw (each becomes its ``\\uXXXX`` escape, which JSON
reads back unchanged), so file excerpts that hold ``</script>`` or markup cannot end the element or start one. The
player reads it with ``JSON.parse(textContent)`` and puts every string on the page with ``textContent``. The page
title is HTML-escaped. Nothing is fetched: no fonts, images or libraries.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from voice_os.paths import write_private

STATIC = Path(__file__).resolve().parent / "static"
STYLE_TAG = '<link rel="stylesheet" href="theater.css">'
SCRIPT_TAG = '<script src="player.js"></script>'
CONSOLE_TAG = '<link rel="stylesheet" href="/static/console.css">'
_ESCAPES = str.maketrans({"<": "\\u003c", ">": "\\u003e", "&": "\\u0026", "\u2028": "\\u2028",
                          "\u2029": "\\u2029"})


def embed_json(data: Any) -> str:
    """``data`` as JSON that is safe inside a ``<script type="application/json">`` element."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return text.translate(_ESCAPES)


def render(episode: dict[str, Any]) -> str:
    """The player page with ``episode`` embedded."""
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    style = (STATIC / "theater.css").read_text(encoding="utf-8")
    script = (STATIC / "player.js").read_text(encoding="utf-8")
    if "</style" in style.lower() or "</script" in script.lower():
        raise ValueError("the player's own stylesheet or script would end its element early")
    for tag in (STYLE_TAG, SCRIPT_TAG, CONSOLE_TAG):
        if tag not in page:
            raise ValueError(f"the player page has no {tag}")
    title = html.escape(f"{episode.get('title', 'Episode')} · Theater", quote=True)
    page = page.replace("<title>Theater</title>", f"<title>{title}</title>", 1)
    page = page.replace(CONSOLE_TAG, "", 1)
    page = page.replace(STYLE_TAG, f"<style>\n{style}\n</style>", 1)
    data = f'<script type="application/json" id="episode-data">{embed_json(episode)}</script>'
    return page.replace(SCRIPT_TAG, f"{data}\n<script>\n{script}\n</script>", 1)


def write_export(episode: dict[str, Any], folder: Path) -> Path:
    """Write the self-contained player for ``episode`` to ``folder/<id>.html`` (mode 600) and return the path."""
    path = folder / f"{episode['id']}.html"
    write_private(path, render(episode))
    return path
