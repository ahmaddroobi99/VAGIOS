# Voice OS Bridge (Firefox add-on) — not installed

Snap Firefox is outside the desktop accessibility tree, so on web pages Voice
OS reads words off the screen and cannot name icon buttons. This add-on tells
Voice OS which buttons, links and fields the active tab has: role, accessible
name and box, and for a link where it leads (scheme, host and path; never its
query or fragment, so tokens in addresses stay on the page). It reads only. It never clicks, types, or sends field values,
and it skips password fields. Clicking stays with Voice OS, which checks the
words you said against its tiers (send, delete, merge… need "approve submit")
and re-reads the page's controls just before it clicks.

Installing an add-on into your browser is your decision; Voice OS never does it.

## Pair and try it (temporary, until Firefox restarts)

1. `./voice-os bridge on` — Voice OS opens 127.0.0.1:47863 from its next start.
2. `./voice-os bridge pair` — prints the pairing line (port and token). Keep it private.
3. Firefox → `about:debugging#/runtime/this-firefox` → *Load Temporary Add-on…* →
   choose `browser-extension/voice-os-bridge/manifest.json`.
4. Open the add-on's options (about:addons → Voice OS Bridge → Preferences), paste the line, Save.
5. Restart Voice OS. On a page, "what can I click" now lists named icon buttons too.

A permanent install needs the add-on signed by Mozilla (AMO, unlisted), which is
a separate decision. `./voice-os bridge off` stops the listener at the next start.

## Protocol (127.0.0.1 only)

- `GET /v1/poll` (long poll, 20 s) → `{"id", "kind": "snapshot"}` or 204.
- `POST /v1/result` `{"id", "snapshot": {url, title, screen_x, screen_y, ratio, elements[]}}`.
- Every request needs `Authorization: Bearer <token>` and a loopback `Host`; any
  web-page `Origin` is refused. Reports over 512 kB, 400 controls, unknown roles
  or out-of-range numbers are refused whole (`voice_os.bridge.parse_snapshot`).
