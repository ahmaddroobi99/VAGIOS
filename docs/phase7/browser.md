# Phase 7 — Browser: Bridge, verification, semantic targets, benchmark

## What changed

| Area | Before (e8fc9a3) | Phase 7 |
|---|---|---|
| Web results | OCR of the results page (two agreeing reads) | The Bridge add-on's report when it covers the window's page: exact link destinations, the link's own box; settled over two agreeing reports; re-located by destination just before the click. OCR when the add-on is absent, silent, or reports another page. |
| Add-on protocol | `snapshot` only: url, title, controls | v2 (add-on 0.2.0, same permissions): `tab` (id, window, index, count, loading, last places without query/fragment), `reader: tab` for pages the content script cannot read (Firefox's PDF viewer), `text` request kind (headings with position and visibility, main text ≤ 40 000 chars). Every field checked in `bridge.parse_snapshot`; one bad field refuses the whole report. |
| Which source acted | Click evidence said "accessibility" for Bridge controls too | `BridgedScreen.last_source` / `last_problem`; click evidence names "the browser bridge" or "accessibility", plus why the add-on was not used. "read this page" evidence names "the browser bridge" or "OCR". |
| Verifying a pick | Title resemblance; address read only when the title failed | `voice_os.pageverify.judge`: address (exact or shown), redirect history, title, tab identity, optional content words, loading → SUCCESS / FAILURE / UNCERTAIN with every signal in the audit evidence. Uncertain is never said as "Opened". |
| Semantic targets | "click the X button/link/tab" | Also "find the search box" (text fields only, never a same-named button), "select the X tab", "read this article". |
| Retries | One immediate retry of a passing failure | One retry after a 2 s wait (`autopilot.RETRY_WAIT_SECONDS`); Stop during the wait ends the run. |

## Decisions (alternatives and reasons)

1. **The add-on still never clicks or types.** Alternative: let it click elements by id (exact, no coordinates).
   Rejected for now: clicking stays with Voice OS, where tiers are checked on the spoken words and the control is
   re-read just before the click; the add-on's coordinates come from the page's own layout, so a click at them is
   not a blind click. Revisit if live trials show coordinate misses.
2. **Link destinations are hints, never targets.** The add-on sends scheme, host and path of each link (no query,
   no fragment, so tokens stay on the page). They are used only to check where a click led; navigation always goes
   through the page's own link. The page's own `url` is sent whole (needed to compare), and everything said or saved
   goes through `pagecontrol.source_link`, which drops credentials and private query parameters.
3. **Page text is sent to Voice OS on request.** It is the same text Voice OS already reads by OCR, over loopback, to
   a process on the same machine; it is data (never instructions), read out and never followed. The README and the
   manifest description say so.
4. **No new add-on permissions.** Navigation history comes from `tabs.onUpdated` (already under `tabs`), kept in the
   add-on's memory only. Server-side redirects that never commit a URL are not seen; the verifier then relies on
   the final address and the title.
5. **Verdict rule.** The address is the strong signal; title and content support; a robot check, nothing changed,
   another tab in front are vetoes. Title matches at another address → UNCERTAIN (a mirror or an ad with a copied
   title must not pass). Title only (address unread, OCR path) → SUCCESS at 0.7 confidence, as before Phase 7, and
   the evidence says "title only". Since 2026-11-11 (tests/T3) a pick the add-on does not report always reads the
   address bar (Ctrl+L, Ctrl+Insert, Escape; never Enter), also when the title agrees, and a title-only SUCCESS
   whose address could not be read is said as "Opened X (I could not check its address)". Whether such a page
   should count as verified at all is left to Ahmad (DECISIONS 2026-11-11).

## Benchmark

- **Simulated, known truth** (`tests/test_browser_trials.py`, `scripts/browser_trials.py --simulated`): 20 trials
  through the real pick path on fakes: 20/20 correct, verified success rate 1.0 (14 of the 14 that should succeed),
  0 false successes, fallback 4/20 (OCR), 0 retries; logic time median 0.006 s, p95 0.306 s, max 0.308 s (the
  0.3 s ones wait `SETTLE_SECONDS`, shortened for tests). These are not browser latencies.
- **Live:** `scripts/browser_trials.py --live --yes-drive-my-desktop` (20 real searches through the window's actor;
  with the Bridge when it is on and paired). **Not run**: it takes over Ahmad's keyboard and mouse for several
  minutes, and the add-on is not paired. The last live figures are Phase 6's: pick-by-meaning median 14.4 s over six
  runs (TESTLOG 2026-11-03).

## Limits

- Live Bridge behaviour is unverified until the add-on is paired (MANUAL-PENDING P7-1–4).
- Firefox's PDF viewer cannot be read by the content script; such pages give address and title only.
- "find the X box" needs the field's accessible name (or placeholder) to contain X.
