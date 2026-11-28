# Runbook: the Firefox Bridge is not paired

Written 2026-11-22 against `250b2449`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` does not check the Bridge (at `250b2449` it has no Bridge line). `./voice-os bridge status` prints:

```text
The browser bridge is off (127.0.0.1:47863); not paired yet.
```

(or `… is on …; not paired yet.`). On Firefox pages Voice OS then reads words from the screen (OCR) instead of the
page's named controls: icon buttons cannot be named, and "read this page" has no page text.

## Cause

The Bridge is the optional Firefox add-on `browser-extension/voice-os-bridge`, which reports the active tab's buttons,
links and fields to Voice OS on 127.0.0.1 only. It works when all three hold (`src/voice_os/bridge.py`,
`src/voice_os/__main__.py` `_bridge`):

- `browser_bridge` is true in `state/settings.json` (`./voice-os bridge on`; off by default, because it opens a
  loopback port) and Voice OS was started after that;
- a pairing token exists in `state/browser-bridge.token` (mode 600; "not paired yet" means this file is missing);
- the add-on is loaded in Firefox and its options hold the same port and token.

Voice OS never installs the add-on and never edits a Firefox profile (AGENTS.md section 6).

## Fix

The steps are the add-on's own (`browser-extension/voice-os-bridge/README.md`). Loading an add-on into your Firefox
and turning the Bridge on are **your decisions**; steps 1, 3 and 4 change a setting, so they need Ahmad's word when an
agent proposes them.

1. `./voice-os bridge on`: Voice OS opens 127.0.0.1:47863 from its next start.
2. `./voice-os bridge pair`: prints the pairing line (port and token) and makes the token file. Keep the line private.
3. Firefox → `about:debugging#/runtime/this-firefox` → **Load Temporary Add-on…** → choose
   `browser-extension/voice-os-bridge/manifest.json`. A temporary add-on is gone when Firefox restarts; a permanent
   install needs the add-on signed by Mozilla, a separate decision.
4. about:addons → Voice OS Bridge → Preferences: paste the line, Save.
5. Quit Voice OS (Settings → **Quit Layla** in the details window) and start it again.

To undo: `./voice-os bridge off` (from the next start) and remove the temporary add-on in `about:debugging`.

## The add-on's own state line (add-on 0.3.0)

Added 2026-11-27 against `b1741c3b` (the batch bridge-challenge). Since add-on 0.3.0 the add-on sends nothing to the
port until the program there has proved that it holds the pairing token. Its options page shows, after
"Paired with Voice OS on port N.", what it found. The line changes by itself while the page is open.

| The options page says | What it means | What to do |
|---|---|---|
| "Voice OS proved it has the pairing token, so the add-on answers it." | Paired and working. | Nothing. |
| "Nothing answers on that port: Voice OS is not running, or its bridge is off." | No program listens on the port. | `./voice-os bridge status`; `./voice-os bridge on` if it is off; then start Voice OS again. |
| "The program on that port did not prove it has the pairing token (it answered N), so nothing was sent to it. A Voice OS from before this check cannot prove it: update Voice OS." | This Voice OS is older than the add-on. The check needs both sides. | Run a Voice OS that has this change. |
| "The program on that port gave a wrong proof of the pairing token, so nothing was sent to it. If Voice OS made a new pairing line, save it here again; otherwise another program is using the port." | The token in the add-on is not the one the running Voice OS holds. | `./voice-os bridge pair` and save the line again in the options page. If the pairing line is new, quit Voice OS and start it again: the running Bridge keeps the token it started with. If the line stays, look at what holds the port: `ss -ltnp "sport = :47863"`. |

Reloading the add-on (`about:debugging`, **Reload**) keeps the pairing line; **Save** and **Forget pairing** clear the
state line. The add-on in a Firefox that was not reloaded is still the older one: it works with this Voice OS as
before and shows no state line. The live check is HW-1.1a of the acceptance checklist (MANUAL-PENDING).

## Confirm

`./voice-os bridge status` prints `The browser bridge is on (127.0.0.1:47863); a pairing token exists.` With a page
open in Firefox, "what can I click" names the page's icon buttons too. The live pairing check is HW-1.1 of
[docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) (MANUAL-PENDING).
