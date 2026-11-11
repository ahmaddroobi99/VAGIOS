# Voice OS Bridge (Firefox add-on) — not installed

Snap Firefox is outside the desktop accessibility tree, so on web pages Voice
OS reads words off the screen and cannot name icon buttons. This add-on tells
Voice OS which buttons, links and fields the active tab has (role, accessible
name and box; a control's own words, image alt text and title when the page named it otherwise, and the name of
the dialog it is in and of the form it submits, with the path that form or the button sends to), its headings and main text when asked ("read this page"), and for a link where it leads (scheme, host and path; never its
query or fragment, so tokens in addresses stay on the page). It reads only. It never clicks, types, or sends field values:
a text field, editor or list is named only by its label, placeholder or title, never by what is written or offered in
it; and it skips password fields. A control is reported only when some of it is in view, the page shows it (a
parent's display, visibility and opacity count) and nothing covers its centre (a cookie banner, a modal's backdrop);
its box is the part in view. "Read this page" reads only text the page shows, including text laid out in plain
divs. Private windows are never read: the manifest keeps the add-on out of them (`"incognito": "not_allowed"`) and
a private tab is not answered even if Firefox was told to run it there. Clicking stays with Voice OS, which checks the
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

- `GET /v1/poll` (long poll, 20 s) → `{"id", "kind"}` or 204. `kind` is `snapshot` (the controls) or `text`
  (the controls plus the page's headings and main text, for "read this page"). Nothing else is ever asked.
- `POST /v1/result` `{"id", "snapshot": {url, title, screen_x, screen_y, ratio, elements[], tab, reader,
  headings[], text, view_width, view_height}}`. `view_width` and `view_height` are the visible page's size; each
  control's box is its part inside them (add-on 0.2.2; Voice OS clips an older add-on's boxes the same way when it
  sends the size, and keeps them whole when it does not). `tab` is Firefox's own fact about the tab (id, window, index, count,
  loading or complete, and the last few places it went: scheme, host and path only (a local file as
  `file:///path`), kept in memory by the
  add-on, so Voice OS can tell a redirect from a wrong page). `reader` is `tab` when the page itself could not
  answer (Firefox's PDF viewer, a page still loading): then only the address and title are sent, no controls.
- Each control may carry `text` (the words it shows, alt text and title, when they differ from its name; past 200
  characters each further word once; never an editor's or a list's) and `context` (its dialog's name, its form
  owner's name, and the path the form or the button's formaction sends to). aria-labelledby never names a field by
  text inside a field. Voice OS treats both as page text that
  can only make a click need `approve submit`, never pick a control or lower a tier.
- Link destinations (`href`) and history entries never carry a query or fragment; they only help Voice OS check
  where a click led. Voice OS never navigates to them: a click goes to the page's own link.
- Every request needs `Authorization: Bearer <token>` and a loopback `Host`; any
  web-page `Origin` is refused. Reports over 512 kB, 400 controls, unknown roles
  or out-of-range numbers are refused whole (`voice_os.bridge.parse_snapshot`).
