# Decisions: AIOS program, CONSOLE (branch aios/console, 2026-11-17)

Per-batch entry file. The workstream of `docs/aios/GENERAL_OS_DESIGN.md` §3: `voice_os.console`, the local, read-only
dashboard and real-time voice → action → effect log, and the interface STUDIO and THEATER plug into.

## 2026-11-17 — the console

- **One sub-package, one concern per module.** `voice_os/console/`: `sources` (the state files of one folder), `follow`
  (tail and follow a file), `live` (records as traces, the feed), `dashboard` (counts), `catalog` (capabilities),
  `apps` (the plug-in interface), `security` (token, Host, Origin, static paths, headers), `server`, `cli`, and
  `static/` (plain HTML, CSS, JS written here; nothing from the network). `__init__` imports nothing so a pack under it
  stays a leaf.
  - Alternatives: one `console.py` module (rejected: §2 asks for one concern per module); a framework (rejected: no
    package installs).
- **Security model, as §3 with three additions.** 127.0.0.1 only; a random token per run in the printed address
  (`/?t=`), kept in the tab's sessionStorage and taken out of the address bar; every `/api/` request needs
  `X-Console-Token` (compared with `hmac.compare_digest`); Host must be `127.0.0.1:<port>` or `localhost:<port>`;
  GET only, every other method 405 (in `parse_request`, so an unknown method is 405, not 501), no CORS headers ever;
  CSP `default-src 'self'` plus `object-src 'none'`, `base-uri 'none'`, `form-action 'none'`, `frame-ancestors 'none'`;
  nosniff, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`. Additions: an `/api/`
  request with a foreign `Origin` or `Sec-Fetch-Site: cross-site` is refused; JSON is written in ASCII with `<`, `>`,
  `&` escaped so a body can never be read as markup; an app's handler result is checked (status, a content type with
  no CR/LF, bytes) before it is sent.
  - Static paths: URL-decoded strictly (bad percent-encoding refused), no `..`, no hidden names, no backslash, NUL or
    absolute path, the resolved file (symlinks followed) must stay inside its folder, and only the types of
    `CONTENT_TYPES` are served.
- **The live stream is SSE read with `fetch`, not `EventSource`.** EventSource cannot send a header, and putting the
  token in the stream's query would put it in more places. `fetch` + a reader parses the same `text/event-stream`.
  The server polls the files every 0.25 s and sends a comment every 15 s; the page reconnects with back-off and a 40 s
  silence watchdog.
- **No record lost between history and stream:** `/api/live/recent` returns cursors (inode:offset after the last
  complete line); the stream starts from them. A file replaced (new inode) is read from its start (`rotated`), one cut
  short (`truncated`) likewise, as `tail -F` does; a line still being written waits for its newline; a NUL-only line
  (what a crash during an append left on line 250 of the live audit log) is dropped.
- **A trace is the record, nothing added.** Private records keep their lengths; the console never looks elsewhere
  for the words. `status` is `voice_os.contracts.classify` (the runtime's own judgement). The C1 keys (`effects`,
  `contract_schema`, `category`, `reversible`, `rollback`, `step_tier`) are shown when present; any other new key is
  shown under `extra`. Records of one request (same task id, one after another) share one card on the Live page.
- **Dashboard definitions** (stated on the page): "ran" excludes dry runs and steps waiting for approval; verified
  rate = verified / ran; approvals asked = `pending` records, granted = a step that ran after an approval (any
  approval but not_required, pending, rejected, expired, cancelled). Days are local days; hours are clock hours.
- **Task store read-only:** SQLite URI `mode=ro`; when that cannot be opened or read (locked, or a WAL file whose
  shared memory cannot be had) a private copy in a temporary folder is read. Tests check that no file appears and the
  store's bytes and mtime do not change.
- **Capability catalogue** from `installcap.browser_capabilities()` and `packs.packs()`, imported on the first request
  and kept; C1 fields shown when the Capability has them.
- **Apps interface exactly as §3**, plus: `NAME` must match `^[a-z][a-z0-9-]{0,31}$` and not be a console segment
  (`apps live dashboard capabilities health info static api`) or another app's; routes match
  `^[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*$`; `STATIC` may be omitted (an app with routes only). Query arguments: the last
  value of each. A failing import (any Exception or SystemExit) or a wrong name is listed with its reason.
- **Look:** a dark, calm palette with the validated dark steps of the dataviz reference palette (series and status
  colours; `node validate_palette.js "#3987e5,#d95926" --mode dark`: all checks pass); status always as icon + word;
  tiers as badges with words; charts in inline SVG with a table view and a tooltip on every mark; no inline script or
  style (the CSP forbids them), styles set through CSSOM only.
- **CLI:** `voice-os console [--port N] [--no-open] [--state DIR]`. `--state` (not in §3) reads another state folder,
  so the console can be run against a copy; SIGTERM and SIGHUP stop it like Ctrl+C. The `__main__` diff is 5 lines.

## 2026-11-17 — the C0.x ratchets, and "open the console" by voice

- **Two C0.x ratchet findings on `97102f8`, fixed in the next commit.** The targeted gate did not run
  `tests/test_c0_ratchets.py` (it imports no console module); the run of the pack's neighbours did.
  - "Names the audit file": `Sources.audit` wrote the literal `"audit.jsonl"`. It now takes the runtime's own name
    (`voice_os.paths.AUDIT.name`, under the state folder it is given), and `AUDIT_FILE_NAMED` gains one entry,
    `console.sources:<module>:paths.AUDIT`, with the reason in the pin: the console reads the file and never writes
    it. Alternatives: `policy.AUDIT_SINKS[0]` (rejected: that tuple means "files a restricted session may write", and
    reusing it to dodge the pin would hide a new reader); spelling the name so the scanner misses it (rejected: evasion).
  - "Reads the mode outside the policy": a false positive, the context manager was named `read_only`; renamed
    `readonly_connection`. The console reads no mode.
- **`open_console`, a pack capability (`voice_os.console.pack`, the last of `packs.MODULES`).** Phrases "open the
  console", "show the console", "open the voice console", "show the voice console" (every word in the small model;
  none meant anything before: `plan()` gave None for each). Tier 1 (§2: opening a local page), `idempotent` false (each
  time another tab), `retry_limit` 0, `method` subprocess, `target_kind` none, `verify_level` effect, timeout 15 s, no
  planner command (the model planner's list is unchanged).
  - Run: starts the console on a daemon thread of the running Voice OS (`voice_os.console.embed`, one per process,
    reused), over `state/`, and hands the address with its token to xdg-open (Firefox when xdg-open is missing). The
    reply names the port, never the token (the reply is kept in the audit log).
  - Verify (reads the effect back): the console answers `/api/health` with its token on 127.0.0.1, and the opener
    started; else not verified, with the reason as evidence.
  - **C1 effect kinds: `{spawn}`** (the opener process). No `network`: the server listens on 127.0.0.1 only and
    nothing leaves the computer; no `file_write`, no `memory`, no `keys`/`pointer`/`type`/`clipboard`, no `signal`,
    no `cloud_send`. Category for C1.2 (proposed): the one EFFECTS gives "open a local app or page"; `reversible`
    "yes" (close the tab; the server ends with Voice OS), `rollback` "" (no undo capability).
  - Pins changed with it: `tests/test_capability_contract.py` 146 → 147 ("the packs' 71"); `docs/CAPABILITIES.md`
    regenerated (`scripts/capability_catalog.py`).
