"""What keeps the console's server to this computer's own browser and its own files.

- **Token:** a random token per run (``secrets.token_urlsafe(24)``), in the printed address (``/?t=<token>``) and
  kept by the page; every ``/api/`` request sends it in the header TOKEN_HEADER, compared in constant time. A page on
  another site cannot send a custom header to this server without a CORS preflight, which is never answered (only GET
  is served, and no Access-Control header is ever sent), so it cannot read or start anything here.
- **Host:** the Host header must be ``127.0.0.1:<port>`` or ``localhost:<port>``: a name of another site that a DNS
  rebinding attack points at 127.0.0.1 is refused.
- **Origin:** an ``/api/`` request whose Origin header (when sent) is another origin, or whose Sec-Fetch-Site says
  cross-site, is refused.
- **Static paths:** a path is resolved inside its folder only: no ``..``, no hidden names, no backslash or NUL, and the
  resolved file (symlinks followed) must still be inside the folder; only the file types of CONTENT_TYPES are served.
- **Headers:** every response carries the CSP of HEADERS (``default-src 'self'``: no inline script, nothing from
  another site), nosniff, no framing, no referrer, and no caching.
"""

from __future__ import annotations

import hmac
import secrets
from pathlib import Path
from urllib.parse import unquote

TOKEN_HEADER = "X-Console-Token"
CSP = ("default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; "
       "frame-ancestors 'none'")
HEADERS: tuple[tuple[str, str], ...] = (
    ("Content-Security-Policy", CSP),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
    ("Cache-Control", "no-store"),
)
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}
LOOPBACK_NAMES = ("127.0.0.1", "localhost")


def new_token() -> str:
    return secrets.token_urlsafe(24)


def token_ok(expected: str, given: str | None) -> bool:
    """True when ``given`` is the run's token (compared in constant time)."""
    return given is not None and hmac.compare_digest(expected.encode("utf-8"), given.encode("utf-8", "replace"))


def allowed_hosts(port: int) -> frozenset[str]:
    return frozenset(f"{name}:{port}" for name in LOOPBACK_NAMES)


def host_ok(host: str | None, port: int) -> bool:
    """True when the Host header names this server by a loopback name and its port."""
    return host is not None and host.strip().lower() in allowed_hosts(port)


def origin_ok(origin: str | None, fetch_site: str | None, port: int) -> bool:
    """False for a request a page of another origin made: an Origin header that is not this server's, or
    Sec-Fetch-Site cross-site. No header (a tool, or a same-origin GET) is allowed."""
    if fetch_site is not None and fetch_site.strip().lower() == "cross-site":
        return False
    if origin is None:
        return True
    return origin.strip().lower() in {f"http://{host}" for host in allowed_hosts(port)}


def resolve_static(folder: Path, path: str) -> Path | None:
    """The file ``path`` (URL-encoded, relative, "" for the folder's index.html) names inside ``folder``, or None.

    Refused: an encoded or plain ``..``, a hidden name (``.git``), a backslash, a NUL, an absolute path, a file
    type outside CONTENT_TYPES, and anything that resolves (symlinks followed) outside ``folder``."""
    try:
        text = unquote(path, errors="strict")
    except UnicodeDecodeError:
        return None
    if "\x00" in text or "\\" in text or text.startswith("/"):
        return None
    parts = [part for part in text.split("/") if part]
    if any(part in {".", ".."} or part.startswith(".") for part in parts):
        return None
    if not parts or text.endswith("/"):
        parts.append("index.html")
    try:
        root = folder.resolve(strict=True)
        target = root.joinpath(*parts).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None
    if not target.is_relative_to(root) or not target.is_file():
        return None
    if target.suffix.lower() not in CONTENT_TYPES:
        return None
    return target


def content_type(path: Path) -> str:
    return CONTENT_TYPES[path.suffix.lower()]
